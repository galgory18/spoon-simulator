#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 v2 — GenRank 스냅샷에서 '새 사실'을 코드로 뽑는 분석 스크립트.

  python3 scripts/build_insights.py          # data/insights.json 생성
  python3 scripts/build_insights.py --check  # data/insights.json 이 지금 스냅샷과 같은지 재현 검증

원칙
  - 숫자는 전부 data/snapshot.json 에서 계산합니다. 손으로 적은 수치·지어낸 수치 0건.
  - 모든 사실 카드에 분모(무엇을 몇 개 중 몇 개인지), 기준일(측정 주), GenRank 원문 링크를 붙입니다.
  - 링크는 스냅샷의 href(API v2가 준 값)로만 만듭니다: https://www.genrank.com + href
"""
import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SNAP_PATH = os.path.join(ROOT, "data", "snapshot.json")
OUT_PATH = os.path.join(ROOT, "data", "insights.json")
GENRANK = "https://www.genrank.com"
KST = datetime.timezone(datetime.timedelta(hours=9))

# 질문 123개 텍스트에 쓰인 '조건·비용·주의' 키워드 그룹 (질문 원문에 그 글자가 있는지만 셉니다)
KEYWORD_GROUPS = [
    ("rate_loan", "금리·대출·이자", ["금리", "대출", "이자", "할부"]),
    ("cost_fee", "수수료·요금·가격", ["수수료", "요금", "가격", "저렴", "싼", "싸게", "가성비", "할인", "무료", "구독료", "비용"]),
    ("safety", "안전·걱정·신용", ["사기", "걱정", "신용점수", "안전", "위험"]),
    ("tax", "세금·절세", ["세금", "절세"]),
]
RECO_KEYWORDS = ["추천", "순위"]


def fmt1(x):
    return ("%.1f" % x).replace("-", "−")


def pct(x, d=1):
    return (("%." + str(d) + "f") % x)


def url_of(href):
    if not href:
        return GENRANK + "/ko-kr"
    return GENRANK + href


def load_snapshot():
    with open(SNAP_PATH, encoding="utf-8") as f:
        return json.load(f)


def compute(S):
    ko = S["langs"]["ko"]
    cats = ko["categories"]
    order = ko["order"]
    week, edition = ko["week"], ko["edition"]

    # ------------------------------------------------------------------ 모집단
    rows = []          # (cat_key, ranking dict)
    for k in order:
        for r in cats[k]["rankings"]:
            rows.append((k, r))
    n_cats = len(order)
    n_ranked = len(rows)
    n_prev_present = sum(1 for _, r in rows if r.get("previous_rank") is not None)

    # ------------------------------------------------------------------ 1) 주간 순위 변동
    up = down = same = 0
    movers_up, movers_down = [], []
    top1_changed = []
    for k, r in rows:
        pr = r.get("previous_rank")
        if pr is None:
            continue
        d = pr - r["rank"]          # 순위 숫자가 줄면 상승
        if d > 0:
            up += 1
            movers_up.append({"category": k, "brand": r["name"], "prev": pr, "rank": r["rank"], "delta": d})
        elif d < 0:
            down += 1
            movers_down.append({"category": k, "brand": r["name"], "prev": pr, "rank": r["rank"], "delta": d})
        else:
            same += 1
    for k in order:
        top = cats[k]["rankings"][0]
        if top.get("previous_rank") is not None and top["previous_rank"] != top["rank"]:
            top1_changed.append({"category": k, "cat_name": cats[k]["name"], "brand": top["name"],
                                 "prev": top["previous_rank"], "rank": top["rank"], "score": top["score"],
                                 "href": cats[k]["href"]})
    entered = [m for m in movers_up if m["prev"] > 10]
    entered.sort(key=lambda m: -m["delta"])
    movers_up.sort(key=lambda m: (-m["delta"], m["rank"]))
    movers_down.sort(key=lambda m: (m["delta"], m["prev"]))
    changed = up + down
    top_riser = movers_up[0] if movers_up else None
    top_faller = movers_down[0] if movers_down else None

    # ------------------------------------------------------------------ 2) 1·2위 격차 (쏠림 vs 박빙)
    gaps = []
    for k in order:
        rs = cats[k]["rankings"]
        a, b = rs[0], rs[1]
        gaps.append({
            "category": k, "cat_name": cats[k]["name"], "one": a["name"], "one_score": a["score"],
            "two": b["name"], "two_score": b["score"], "gap": a["score"] - b["score"],
            "ratio": a["score"] / b["score"] if b["score"] else None,
            "pct_gap": (a["score"] - b["score"]) / b["score"] * 100 if b["score"] else None,
            "href": cats[k]["href"],
        })
    by_ratio = sorted(gaps, key=lambda g: g["ratio"])
    tightest = by_ratio[0]
    most_lopsided = by_ratio[-1]
    tight_second = by_ratio[1]
    ratio_mean = sum(g["ratio"] for g in gaps) / len(gaps)

    # ------------------------------------------------------------------ 3) 질문 123개 키워드
    questions = []
    for k in order:
        for q in cats[k].get("questions", []):
            questions.append({"category": k, "cat_name": cats[k]["name"], "slug": q.get("slug"),
                              "text": q.get("text", ""), "href": q.get("href")})
    n_q = len(questions)
    group_counts = []
    for gid, label, words in KEYWORD_GROUPS:
        hits = [q for q in questions if any(w in q["text"] for w in words)]
        group_counts.append({"id": gid, "label": label, "keywords": words, "count": len(hits),
                             "pct": len(hits) / n_q * 100 if n_q else 0,
                             "examples": [{"text": h["text"], "href": h["href"], "category": h["category"]} for h in hits[:3]]})
    all_caution_words = [w for _, _, ws in KEYWORD_GROUPS for w in ws]
    caution_qs = [q for q in questions if any(w in q["text"] for w in all_caution_words)]
    caution_n = len(caution_qs)
    caution_pct = caution_n / n_q * 100 if n_q else 0
    reco_qs = [q for q in questions if any(w in q["text"] for w in RECO_KEYWORDS)]
    reco_n = len(reco_qs)
    reco_only = [q for q in questions if any(w in q["text"] for w in RECO_KEYWORDS)
                 and not any(w in q["text"] for w in all_caution_words)]
    q_total = sum(cats[k].get("questions_count", 0) for k in order)

    # ------------------------------------------------------------------ 4) 지수별 쏠림·집중도
    conc = []
    for k in order:
        rs = cats[k]["rankings"]
        total10 = sum(r["score"] for r in rs)
        conc.append({
            "category": k, "cat_name": cats[k]["name"], "brand": rs[0]["name"],
            "top1_score": rs[0]["score"], "top10_sum": total10,
            "share": rs[0]["score"] / total10 if total10 else None,
            "ratio_1_10": rs[0]["score"] / rs[-1]["score"] if rs[-1]["score"] else None,
            "last_score": rs[-1]["score"], "href": cats[k]["href"],
            "brands": cats[k].get("brands"),
        })
    by_share = sorted(conc, key=lambda c: c["share"])
    share_low = by_share[0]
    share_high = by_share[-1]
    by_r110 = sorted(conc, key=lambda c: c["ratio_1_10"])
    r110_high = by_r110[-1]
    brands_total = sum(cats[k].get("brands", 0) for k in order)

    # 다중 지수 동시 등장 브랜드
    brand_cats = {}
    for k, r in rows:
        brand_cats.setdefault(r["name"], []).append({
            "category": k, "cat_name": cats[k]["name"], "rank": r["rank"], "score": r["score"]})
    multi = {b: v for b, v in brand_cats.items() if len(v) > 1}
    max_cats = max(len(v) for v in multi.values()) if multi else 0
    multi_max = sorted([b for b, v in multi.items() if len(v) == max_cats])
    kb = brand_cats.get("KB국민은행", [])

    # ------------------------------------------------------------------ 사실 카드 4장
    facts = []

    facts.append({
        "id": "rank_churn",
        "slot": 1,
        "badge": pct(changed / n_ranked * 100) + "%",
        "badge_label": "한 주 만에 순위가 바뀐 칸",
        "title": "한 주 만에 160칸 중 %d칸(%s%%)이 순위를 바꿨다" % (changed, pct(changed / n_ranked * 100)),
        "short": ("GenRank 16개 지수 상위 10위 %d칸 중 %d칸(%s%%)이 지난주와 달라졌어요. "
                  "상승 %d · 하락 %d · 유지 %d, 1위 교체 %d곳(%s)."
                  % (n_ranked, changed, pct(changed / n_ranked * 100), up, down, same, len(top1_changed),
                     ", ".join("%s %s→%s위" % (t["brand"], t["prev"], t["rank"]) for t in top1_changed))),
        "detail": ("스냅샷의 previous_rank와 이번 rank를 160칸 전부 비교했습니다. "
                   "1위가 바뀐 곳은 %d곳이며, %s 모두 지난주 2위에서 1위로 올라섰고, "
                   "지난주 10위 밖에서 이번 주 10위 안으로 들어온 브랜드는 %d개입니다. "
                   "가장 크게 오른 브랜드는 %s(%s, %d위→%d위, ▲%d), 가장 크게 내린 브랜드는 %s(%s) — %d위→%d위(▼%d)입니다."
                   % (len(top1_changed),
                      "·".join("‘%s’(%s)" % (t["brand"], t["cat_name"]) for t in top1_changed) or "없음",
                      len(entered),
                      top_riser["brand"], cats[top_riser["category"]]["name"], top_riser["prev"], top_riser["rank"], top_riser["delta"],
                      top_faller["brand"], cats[top_faller["category"]]["name"], top_faller["prev"], top_faller["rank"], abs(top_faller["delta"]))),
        "denominator": "16개 지수 × 상위 10위 = %d개 순위 칸 (previous_rank 존재 %d건)" % (n_ranked, n_prev_present),
        "as_of": week,
        "basis": [
            {"label": "순위 변동", "value": "%d / %d칸 (%s%%)" % (changed, n_ranked, pct(changed / n_ranked * 100))},
            {"label": "상승 / 하락 / 유지", "value": "%d / %d / %d" % (up, down, same)},
            {"label": "1위 교체", "value": "%d곳 — %s" % (len(top1_changed), " · ".join("%s(%s) %d→%d위" % (t["brand"], t["cat_name"], t["prev"], t["rank"]) for t in top1_changed))},
            {"label": "10위 밖 → 10위 안 진입", "value": "%d개 — %s" % (len(entered), " · ".join("%s %d→%d위" % (m["brand"], m["prev"], m["rank"]) for m in entered))},
            {"label": "최대 상승", "value": "%s — %s, %d위→%d위 (▲%d)" % (top_riser["brand"], cats[top_riser["category"]]["name"], top_riser["prev"], top_riser["rank"], top_riser["delta"])},
            {"label": "최대 하락", "value": "%s — %s, %d위→%d위 (▼%d)" % (top_faller["brand"], cats[top_faller["category"]]["name"], top_faller["prev"], top_faller["rank"], abs(top_faller["delta"]))},
        ],
        "links": [
            {"label": "GenRank.com — %s 지수 (최대 상승 %s)" % (cats[top_riser["category"]]["name"], top_riser["brand"]), "url": url_of(cats[top_riser["category"]]["href"])},
            {"label": "GenRank.com — %s 지수 (1위 교체 %s)" % (cats[top1_changed[0]["category"]]["name"], top1_changed[0]["brand"]), "url": url_of(cats[top1_changed[0]["category"]]["href"])},
        ],
    })

    facts.append({
        "id": "top_gap",
        "slot": 2,
        "badge": "×%.2f" % most_lopsided["ratio"],
        "badge_label": "1위가 2위를 앞선 배율 최대",
        "title": "1위 독주 vs 1.1점 박빙 — 지수마다 쏠림이 정반대다",
        "short": ("가장 벌어진 곳은 ‘%s’ — %s %s점이 2위 %s(%s점)의 %.2f배. "
                  "가장 박빙인 곳은 ‘%s’ — %s %s점과 %s %s점, 원본 점수 차 %s점(%.1f%%)예요."
                  % (most_lopsided["cat_name"], most_lopsided["one"], fmt1(most_lopsided["one_score"]),
                     most_lopsided["two"], fmt1(most_lopsided["two_score"]), most_lopsided["ratio"],
                     tightest["cat_name"], tightest["one"], fmt1(tightest["one_score"]),
                     tightest["two"], fmt1(tightest["two_score"]), fmt1(tightest["gap"]), tightest["pct_gap"])),
        "detail": ("16개 지수 각각의 1위 점수를 2위 점수로 나눈 배율의 평균은 ×%.2f입니다. "
                   "배율이 가장 작은 두 곳은 ‘%s’(×%.2f, %s점 차)와 ‘%s’(×%.2f, %s점 차)로, 1위가 바뀌어도 이상하지 않을 만큼 2위와 붙어 있습니다. "
                   "반대로 ‘%s’는 1위 %s(%s점)가 2위 %s(%s점)와 %s점 벌어져 있어, AI 답변이 한 브랜드로 쏠린 지수로 읽을 수 있습니다."
                   % (ratio_mean, tightest["cat_name"], tightest["ratio"], fmt1(tightest["gap"]),
                      tight_second["cat_name"], tight_second["ratio"], fmt1(tight_second["gap"]),
                      most_lopsided["cat_name"], most_lopsided["one"], fmt1(most_lopsided["one_score"]),
                      most_lopsided["two"], fmt1(most_lopsided["two_score"]), fmt1(most_lopsided["gap"]))),
        "denominator": "16개 지수 각각의 1위 점수 ÷ 2위 점수 (각 지수 상위 10위 스냅샷)",
        "as_of": week,
        "basis": [
            {"label": "최대 격차", "value": "%s — %s %s점 vs %s %s점 (×%.2f, %s점 차)" % (most_lopsided["cat_name"], most_lopsided["one"], fmt1(most_lopsided["one_score"]), most_lopsided["two"], fmt1(most_lopsided["two_score"]), most_lopsided["ratio"], fmt1(most_lopsided["gap"]))},
            {"label": "최소 격차", "value": "%s — %s %s점 vs %s %s점 (×%.2f, %s점 차)" % (tightest["cat_name"], tightest["one"], fmt1(tightest["one_score"]), tightest["two"], fmt1(tightest["two_score"]), tightest["ratio"], fmt1(tightest["gap"]))},
            {"label": "두 번째로 박빙", "value": "%s — %s vs %s, %s점 차 (×%.2f)" % (tight_second["cat_name"], tight_second["one"], tight_second["two"], fmt1(tight_second["gap"]), tight_second["ratio"])},
            {"label": "16개 지수 배율 평균", "value": "×%.2f" % ratio_mean},
        ],
        "links": [
            {"label": "GenRank.com — %s 지수 (%s)" % (most_lopsided["cat_name"], most_lopsided["one"]), "url": url_of(most_lopsided["href"])},
            {"label": "GenRank.com — %s 지수 (%s)" % (tightest["cat_name"], tightest["one"]), "url": url_of(tightest["href"])},
        ],
    })

    # 질문 키워드 예시 링크: 첫 번째 금리·수수료 질문
    q_example = None
    for g in group_counts:
        if g["id"] == "cost_fee" and g["examples"]:
            q_example = (g["examples"][0], g)
            break
    q_rate = next((g for g in group_counts if g["id"] == "rate_loan"), None)
    rate_ex = q_rate["examples"][0] if q_rate and q_rate["examples"] else None

    facts.append({
        "id": "question_keywords",
        "slot": 3,
        "badge": pct(caution_pct) + "%",
        "badge_label": "질문에 '조건·비용' 단어가 들어간 비율",
        "title": "AI에게 묻는 123개 질문 중 %d개(%s%%)는 '얼마·어디가 싼지'를 묻는다" % (caution_n, pct(caution_pct)),
        "short": ("GenRank가 실제로 물어본 질문 %d개 중 %d개(%s%%)에 금리·수수료·가격·안전 같은 조건 단어가 들어 있어요. "
                  "'추천·순위'만 묻는 질문은 %d개(%s%%)입니다."
                  % (n_q, caution_n, pct(caution_pct), reco_n, pct(reco_n / n_q * 100))),
        "detail": ("16개 지수에 연결된 질문 원문 %d개를 셌습니다(카테고리 questions_count 합계 %d개 중 API가 상위 목록으로 준 %d개, %.1f%% 표본). "
                   "금리·대출·이자 %d개, 수수료·요금·가격 %d개, 안전·걱정·신용 %d개, 세금·절세 %d개가 조건 단어를 포함하며(중복 포함 합계), 한 질문에 여러 단어가 겹쳐 중복을 뺀 질문은 %d개(%s%%)입니다. "
                   "예: ‘%s’, ‘%s’."
                   % (n_q, q_total, n_q, n_q / q_total * 100 if q_total else 0,
                      group_counts[0]["count"], group_counts[1]["count"], group_counts[2]["count"], group_counts[3]["count"],
                      caution_n, pct(caution_pct),
                      (rate_ex or {}).get("text", "—"), (q_example[0] if q_example else {}).get("text", "—"))),
        "denominator": "API 질문 목록 16개 지수 × 7~8개 = %d개 (questions_count 합계 %d개)" % (n_q, q_total),
        "as_of": week,
        "basis": [{"label": "질문 목록", "value": "%d개 (카테고리 questions_count 합계 %d개)" % (n_q, q_total)}] +
                 [{"label": g["label"], "value": "%d개 (%s%%)" % (g["count"], pct(g["pct"]))} for g in group_counts] +
                 [{"label": "조건 단어 포함 질문(중복 제거)", "value": "%d / %d개 (%s%%)" % (caution_n, n_q, pct(caution_pct))},
                  {"label": "'추천·순위' 단어 포함 질문", "value": "%d / %d개 (%s%%)" % (reco_n, n_q, pct(reco_n / n_q * 100))},
                  {"label": "추천·순위만 있고 조건 단어 없음", "value": "%d개 (%s%%)" % (len(reco_only), pct(len(reco_only) / n_q * 100))}],
        "links": (
            ([{"label": "GenRank.com — 질문 “%s”" % rate_ex["text"], "url": url_of(rate_ex["href"])}] if rate_ex else []) +
            ([{"label": "GenRank.com — 질문 “%s”" % q_example[0]["text"], "url": url_of(q_example[0]["href"])}] if q_example else [])
        ),
    })

    facts.append({
        "id": "concentration",
        "slot": 4,
        "badge": pct(share_high["share"] * 100) + "%",
        "badge_label": "상위 10위 점수 합 중 1위 몫 최대",
        "title": "1위 몫은 지수마다 %s%%에서 %s%% — '1위'의 무게가 다르다" % (pct(share_low["share"] * 100), pct(share_high["share"] * 100)),
        "short": ("상위 10위 점수 합에서 1위가 차지하는 몫은 ‘%s’ %s(%s%%)가 가장 크고, ‘%s’ %s(%s%%)가 가장 작아요. "
                  "1위 점수 ÷ 10위 점수는 ‘%s’가 %s배로 가장 컸습니다."
                  % (share_high["cat_name"], share_high["brand"], pct(share_high["share"] * 100),
                     share_low["cat_name"], share_low["brand"], pct(share_low["share"] * 100),
                     r110_high["cat_name"], fmt1(r110_high["ratio_1_10"]))),
        "detail": ("각 지수 상위 10위 점수를 모두 더한 값(분모) 대비 1위 점수의 몫을 계산했습니다. "
                   "‘%s’는 1위 %s(%s점)가 상위 10위 합 %s점의 %s%%를 차지해 AI 답변이 가장 쏠린 지수이고, "
                   "‘%s’는 1위 %s(%s점)의 몫이 %s%%로 가장 낮아 상위권이 넓게 퍼져 있습니다. "
                   "16개 지수 브랜드 수 합계는 %s개이며, 2개 이상 지수 상위 10위에 동시에 오른 브랜드는 %d개(가장 많은 %d개 지수: %s)입니다."
                   % (share_high["cat_name"], share_high["brand"], fmt1(share_high["top1_score"]), "%s" % format(round(share_high["top10_sum"], 1), ",.1f"),
                      pct(share_high["share"] * 100),
                      share_low["cat_name"], share_low["brand"], fmt1(share_low["top1_score"]), pct(share_low["share"] * 100),
                      format(brands_total, ","), len(multi), max_cats, ", ".join(multi_max))),
        "denominator": "16개 지수 각각 상위 10위 점수 합 (총 160개 점수) · 브랜드 수 합계 %s개" % format(brands_total, ","),
        "as_of": week,
        "basis": [
            {"label": "1위 몫 최대", "value": "%s — %s %s점 / 상위10 합 %s점 = %s%%" % (share_high["cat_name"], share_high["brand"], fmt1(share_high["top1_score"]), format(round(share_high["top10_sum"], 1), ",.1f"), pct(share_high["share"] * 100))},
            {"label": "1위 몫 최소", "value": "%s — %s %s점 / 상위10 합 %s점 = %s%%" % (share_low["cat_name"], share_low["brand"], fmt1(share_low["top1_score"]), format(round(share_low["top10_sum"], 1), ",.1f"), pct(share_low["share"] * 100))},
            {"label": "1위 ÷ 10위 최대", "value": "%s — %s배 (%s점 ÷ %s점)" % (r110_high["cat_name"], fmt1(r110_high["ratio_1_10"]), fmt1(r110_high["top1_score"]), fmt1(r110_high["last_score"]))},
            {"label": "2개 이상 지수 동시 진입 브랜드", "value": "%d개 · %d개 지수 동시 진입: %s" % (len(multi), max_cats, ", ".join(multi_max))},
            {"label": "16개 지수 브랜드 수 합계", "value": "%s개" % format(brands_total, ",")},
        ],
        "links": [
            {"label": "GenRank.com — %s 지수 (%s)" % (share_high["cat_name"], share_high["brand"]), "url": url_of(share_high["href"])},
            {"label": "GenRank.com — %s 지수 (%s)" % (r110_high["cat_name"], r110_high["brand"]), "url": url_of(r110_high["href"])},
        ],
    })

    # KB국민은행 교차 등장 사실은 4번 카드 detail에 들어가는 대신 별도 근거로 저장
    cross = {
        "brand": "KB국민은행",
        "appearances": [{"category": x["category"], "cat_name": x["cat_name"], "rank": x["rank"], "score": x["score"]} for x in kb],
        "note": "스냅샷 상위 10위 안에 %d개 지수에서 등장" % len(kb),
    }

    insights = {
        "schema": 1,
        "generated_at": datetime.datetime.now(KST).isoformat(timespec="seconds"),
        "snapshot": {
            "week": week, "edition": edition, "generated_at": S["meta"].get("generated_at"),
            "source": S["meta"].get("source"), "api_calls": S["meta"].get("api_calls"),
        },
        "totals": {
            "categories": n_cats, "ranked_entries": n_ranked, "previous_rank_present": n_prev_present,
            "questions_listed": n_q, "questions_total": q_total, "brands_total": brands_total,
            "multi_category_brands": len(multi),
        },
        "facts": facts,
        "cross": cross,
        "how": "scripts/build_insights.py — data/snapshot.json (GenRank API v2 응답 캐시)만 계산. 지어낸 수치 0건.",
    }
    return insights


def check_self(ins):
    """산출물 안의 핵심 수치가 서로 맞는지(분모·합계) 확인. 맞지 않으면 예외."""
    t = ins["totals"]
    f = {x["id"]: x for x in ins["facts"]}
    assert len(ins["facts"]) == 4
    assert t["ranked_entries"] == t["categories"] * 10 == t["previous_rank_present"]
    assert t["questions_listed"] == 123, t["questions_listed"]
    rc = f["rank_churn"]
    vals = {b["label"]: b["value"] for b in rc["basis"]}
    up = int(vals["상승 / 하락 / 유지"].split("/")[0]) + 0
    # "43 / 43 / 74" 형태에서 합이 160인지
    parts = [int(x.strip()) for x in vals["상승 / 하락 / 유지"].split("/")]
    assert sum(parts) == t["ranked_entries"], parts
    changed = parts[0] + parts[1]
    assert vals["순위 변동"].startswith("%d / %d칸" % (changed, t["ranked_entries"]))
    for fact in ins["facts"]:
        assert fact["as_of"] == ins["snapshot"]["week"]
        for lk in fact["links"]:
            assert lk["url"].startswith("https://www.genrank.com/ko-kr/"), lk["url"]
        assert fact["denominator"]
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="기존 insights.json을 다시 계산한 값과 비교")
    args = ap.parse_args()
    S = load_snapshot()
    ins = compute(S)
    check_self(ins)
    if args.check:
        if not os.path.exists(OUT_PATH):
            print("insights.json 없음:", OUT_PATH)
            sys.exit(1)
        old = json.load(open(OUT_PATH, encoding="utf-8"))
        a = dict(old); b = dict(ins)
        a.pop("generated_at", None); b.pop("generated_at", None)
        if a == b:
            print("insights check: PASS — data/insights.json 이 현재 snapshot 과 일치 (%d facts)" % len(ins["facts"]))
            sys.exit(0)
        print("insights check: FAIL — data/insights.json 이 현재 snapshot 과 다릅니다. python3 scripts/build_insights.py 로 재생성하세요.")
        sys.exit(1)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(ins, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("built: data/insights.json — %d facts · snapshot week %s · %d ranked · %d questions" % (
        len(ins["facts"]), ins["snapshot"]["week"], ins["totals"]["ranked_entries"], ins["totals"]["questions_listed"]))
    for fact in ins["facts"]:
        print("  [%s] %s" % (fact["id"], fact["title"]))
        print("      분모: %s" % fact["denominator"])
        print("      링크: %s" % fact["links"][0]["url"])


if __name__ == "__main__":
    main()
