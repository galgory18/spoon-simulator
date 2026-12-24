#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 — GenRank.com API v2 로 data/snapshot.json 을 갱신하고 정적 페이지를 다시 만든다.

키는 환경변수 $GENRANK_API_KEY 에서만 읽으며 저장소·화면·로그 어디에도 남기지 않는다.
저장하는 것은 공개 읽기 응답을 줄인 값(지수 이름·상위 10개 브랜드·점수·질문·측정 주)뿐이다.

쓰는 API 경로 (모두 GET, Authorization: Bearer <key>, https://www.genrank.com/api/v2):
  /runs?language=ko&weeks=8                          → 완료된 측정 주
  /categories?language=ko&limit=1000                 → 지수 트리
  /categories/{key}/rankings?language=ko&limit=10    → 지수별 상위 10개
  /categories/{key}/questions?language=ko&limit=12   → 지수별 질문(상위 3개 브랜드 포함)

Run:  GENRANK_API_KEY=grk_... python3 scripts/fetch_genrank.py
      python3 scripts/fetch_genrank.py --api-base http://127.0.0.1:8799/api/v2 --no-build   (로컬 mock 테스트)
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SNAP = os.path.join(ROOT, "data", "snapshot.json")
API = "https://www.genrank.com/api/v2"
KST = datetime.timezone(datetime.timedelta(hours=9))
LOCALE = "ko-kr"

# 이 시뮬레이터가 쓰는 16개 지수 (GenRank.com 공개 지수 키)
CATEGORY_KEYS = [
    "places-realestate",
    "services-financial",
    "services-financial-banks",
    "services-financial-investing",
    "services-financial-loans",
    "services-financial-advisors",
    "services-realestate-agents",
    "places-cafes",
    "places-dining",
    "services-restaurant-brands",
    "services-food",
    "services-telecom",
    "services-travel",
    "services-fitness",
    "software-entertainment-videostreaming",
    "services-hosting",
]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


class Api:
    def __init__(self, key, base=API, min_gap=2.1, timeout=40):
        self.key = key
        self.base = base.rstrip("/")
        self.min_gap = min_gap
        self.timeout = timeout
        self.calls = 0
        self.last = 0.0

    def get(self, path, params, retries=4):
        qs = urllib.parse.urlencode(params)
        url = "%s/%s?%s" % (self.base, path.lstrip("/"), qs)
        for attempt in range(retries + 1):
            wait = self.min_gap - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(url, headers={
                "Authorization": "Bearer " + self.key,
                "Accept": "application/json",
                "User-Agent": "SPOON-SIMULATOR-snapshot-refresh/1.0",
            })
            self.last = time.time()
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    self.calls += 1
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                body = ""
                try:
                    body = e.read().decode("utf-8", "ignore")[:400]
                except Exception:
                    pass
                if e.code == 429 and attempt < retries:
                    ra = 0
                    try:
                        ra = int(json.loads(body).get("retry_after_seconds", 0))
                    except Exception:
                        pass
                    sleep = min(max(ra, 5), 120) if ra else min(30 * (attempt + 1), 120)
                    log("  429 on %s — waiting %ss" % (path, sleep))
                    time.sleep(sleep)
                    continue
                if e.code == 503 and attempt < retries:
                    time.sleep(5 * (attempt + 1))
                    continue
                raise RuntimeError("GenRank API %s %s: %s %s" % (e.code, path, e.reason, body))
            except urllib.error.URLError as e:
                if attempt < retries:
                    time.sleep(4 * (attempt + 1))
                    continue
                raise RuntimeError("GenRank API network error on %s: %s" % (path, e))


def q(s):
    return urllib.parse.quote(str(s), safe="-_.~")


def build(api):
    runs = api.get("runs", {"language": "ko", "weeks": 8})
    run_list = runs.get("runs", [])
    completed = [r for r in run_list if r.get("status") == "completed"]
    week = completed[0]["week_start"] if completed else (run_list[0].get("week_start") if run_list else None)
    weeks = [r["week_start"] for r in completed][:9][::-1] or ([week] if week else [])
    log("[ko] latest completed week: %s (runs checked: %d)" % (week, len(run_list)))

    cats_resp = api.get("categories", {"language": "ko", "limit": 1000})
    by_key = {c.get("key"): c for c in cats_resp.get("categories", [])}
    log("[ko] categories in API: %d (total %s) — using %d" % (len(by_key), cats_resp.get("total"), len(CATEGORY_KEYS)))

    out_cats = {}
    for key in CATEGORY_KEYS:
        c = by_key.get(key)
        if not c:
            log("  missing category %s — skipped" % key)
            continue
        rr = api.get("categories/%s/rankings" % q(key), {"language": "ko", "limit": 10})
        rankings = []
        for r in rr.get("rankings", [])[:10]:
            slug = r.get("slug") or r.get("id") or r.get("name")
            rankings.append({
                "rank": r.get("rank"), "name": r.get("name"), "score": r.get("score"),
                "slug": slug, "href": "/%s/e/%s" % (LOCALE, q(slug)),
                "previous_rank": r.get("previous_rank"),
            })
        if not rankings:
            log("  empty rankings for %s — skipped" % key)
            continue
        qr = api.get("categories/%s/questions" % q(key), {"language": "ko", "limit": 12})
        questions = []
        for qq in qr.get("questions", [])[:8]:
            top = []
            for t in (qq.get("top") or qq.get("top_brands") or [])[:3]:
                if isinstance(t, dict):
                    top.append(t.get("name"))
                else:
                    top.append(str(t))
            questions.append({
                "slug": qq.get("slug"), "text": qq.get("text"), "top": [x for x in top if x],
                "href": "/%s/q/%s" % (LOCALE, q(qq.get("slug"))),
            })
        cweek = rr.get("week_start") or c.get("week_start") or week
        out_cats[key] = {
            "key": key,
            "name": c.get("name_ko") or c.get("name"),
            "name_en": c.get("name_en") or c.get("name_ko") or c.get("name"),
            "root": key.split("-")[0],
            "parent_key": c.get("parent_key"),
            "brands": c.get("brands") or 0,
            "questions_count": c.get("questions") or len(questions),
            "week": cweek,
            "edition": (rr.get("meta") or {}).get("edition") or cweek,
            "href": "/%s/c/%s" % (LOCALE, key),
            "leaders": [[r["name"], r["score"]] for r in rankings[:3]],
            "rankings": rankings,
            "questions": questions,
            "trend_weeks": weeks,
        }
        log("  %-40s %s  (%s)" % (key, "%.1f %s" % (rankings[0]["score"], rankings[0]["name"]), cweek))
    order = sorted(out_cats.keys())
    edition = out_cats[order[0]]["edition"] if order else week
    lang = {"locale": LOCALE, "week": week, "weeks": weeks, "weekly": True, "edition": edition,
            "order": order, "categories": out_cats}
    return lang, api.calls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-base", default=os.environ.get("GENRANK_API_BASE", API))
    ap.add_argument("--min-gap", type=float, default=float(os.environ.get("SPOON_MIN_GAP", "2.1")))
    ap.add_argument("--out", default=SNAP)
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--site-url", default=os.environ.get("SPOON_SITE_URL", "https://galgory18.github.io/spoon-simulator"))
    args = ap.parse_args()

    key = os.environ.get("GENRANK_API_KEY", "").strip()
    local = "127.0.0.1" in args.api_base or "localhost" in args.api_base
    if not key and not local:
        log("ERROR: set GENRANK_API_KEY (a grk_… key from https://www.genrank.com/api-key). It is never stored.")
        sys.exit(2)
    if not key:
        key = "local-test-key"

    api = Api(key, args.api_base, args.min_gap)
    t0 = time.time()
    try:
        lang, calls = build(api)
    except RuntimeError as e:
        log("ERROR: %s" % e)
        sys.exit(3 if (" 401 " in str(e) or " 403 " in str(e)) else 4)
    if not lang["categories"]:
        log("ERROR: GenRank API returned no usable categories — snapshot left untouched.")
        sys.exit(5)

    snap = {"meta": {}, "langs": {"ko": lang}}
    old = {}
    if os.path.exists(args.out):
        try:
            old = json.load(open(args.out, encoding="utf-8"))
        except Exception:
            old = {}
    snap["meta"] = {
        "schema": 1, "site": "수저 시뮬레이터",
        "generated_at": datetime.datetime.now(KST).isoformat(timespec="seconds"),
        "source": "genrank-api-v2",
        "source_label": {"ko": "GenRank API v2 응답 캐시"},
        "refresh": "scripts/fetch_genrank.py · /runs, /categories, /categories/{key}/rankings, /categories/{key}/questions",
        "api_calls": calls,
        "api_paths": [
            "/runs?language=ko&weeks=8",
            "/categories?language=ko&limit=1000",
            "/categories/{key}/rankings?language=ko&limit=10",
            "/categories/{key}/questions?language=ko&limit=12",
        ],
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    tmp = args.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    os.replace(tmp, args.out)
    log("wrote %s (%d bytes, %d API calls, %.1fs) — week %s, %d categories" % (
        args.out, os.path.getsize(args.out), calls, time.time() - t0, lang["week"], len(lang["categories"])))

    if not args.no_build:
        import subprocess
        # 1) 새 스냅샷으로 교차분석 사실 카드 재생성 (data/insights.json)
        rc_ins = subprocess.call([sys.executable, os.path.join(HERE, "build_insights.py")])
        if rc_ins != 0:
            log("build_insights.py failed with exit %d" % rc_ins)
        # 2) 정적 페이지·data.js(insights 포함)·OG 재빌드
        rc = subprocess.call([sys.executable, os.path.join(HERE, "build_static.py"), "--site-url", args.site_url])
        if rc != 0:
            log("build_static.py failed with exit %d" % rc)
            sys.exit(rc)


if __name__ == "__main__":
    main()
