#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 v2 — Playwright(Chromium) 확장 검증.

  python3 tests/verify_v2.py

검증 범위
  · 첫 화면 Above the Fold: 사용자 순간 한 줄 · 1탭 시작(수저·목표·시작) · 재방문 이유(정직 문구) ·
    insights.json 사실 카드 3장(+4번째 접기) — 분모·기준일·GenRank 원문 링크 · 가드레일
  · 게임 「AI 1위 추리 서바이벌」 10턴 완주(정답/보통/함정 회피/과열 추격) · 타이밍 방어(Space/클릭/건너뛰기) ·
    콤보/승급/연출 · 소리 토글 기본 꺼짐
  · 엔딩 성적표(등급·자산·적중률·최대 콤보·점수·연도별 그래프) + 다음 행동 3종
    (체크리스트 localStorage 유지·복사 / GenRank 원문 링크 / 시드 대결 링크·1080×1350 공유 카드)
  · 20년까지 연장(추가 2선택 + 20년 결산)
  · ?seed= 결정성(같은 시드 = 같은 사건 순서)
  · 오류/빈 결과/느린 응답 Fallback UI (fetch abort · 빈 rankings · 지연) + 재시도
  · 14일 초과 오래된 데이터 배너
  · 1280×800 · 390×844: 가로 넘침 0px · 요소 겹침 0px² · 콘솔 에러 0건, 모바일 10년 완주
  · GenRank 정규 링크 전수(스냅샷 href와 1:1) 검증
  · 스크린샷 7장 → v2_verification/
"""
import argparse
import functools
import http.server
import json
import os
import re
import struct
import sys
import threading
import time
import urllib.request

_CHROMEDEPS = "/workspace/.local/chromedeps"
if os.path.isdir(_CHROMEDEPS):
    _libs = [os.path.join(_CHROMEDEPS, "usr/lib/x86_64-linux-gnu"), os.path.join(_CHROMEDEPS, "lib/x86_64-linux-gnu")]
    _cur = os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["LD_LIBRARY_PATH"] = ":".join(_libs + ([_cur] if _cur else []))
if os.path.isdir("/workspace/.cache/ms-playwright"):
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.cache/ms-playwright")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "v2_verification")
os.makedirs(OUT, exist_ok=True)
REPORT_PATH = os.path.join(OUT, "report_v2.json")
GENRANK = "https://www.genrank.com"

SNAP = json.load(open(os.path.join(ROOT, "data", "snapshot.json"), encoding="utf-8"))
KO = SNAP["langs"]["ko"]
CATS = KO["categories"]
INS = json.load(open(os.path.join(ROOT, "data", "insights.json"), encoding="utf-8"))
INDEX = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
WEEK = KO["week"]

# 스냅샷 href로 만든 정규 URL 집합
SNAP_CAT_URLS = set(GENRANK + CATS[k]["href"] for k in KO["order"])
SNAP_BRAND_URLS = set(GENRANK + r["href"] for k in KO["order"] for r in CATS[k]["rankings"])
SNAP_Q_URLS = set(GENRANK + q["href"] for k in KO["order"] for q in CATS[k].get("questions", []))

report = {"asserts": [], "console": [], "pageerrors": [], "failed_requests": [], "screens": [], "data": {}, "gates": {}}


def check(name, ok, detail=None):
    report["asserts"].append({"name": name, "ok": bool(ok), "detail": detail})
    if not ok:
        print("  [FAIL]", name, "-", str(detail)[:300])
    return bool(ok)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d" % port


def http_get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "spoon-verify-v2/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def png_dims(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", data[16:24])
    return (w, h)


def shot(page, name, full=False):
    path = os.path.join(OUT, name)
    page.screenshot(path=path, full_page=full)
    report["screens"].append(name)
    return path


OVERLAP_JS = """() => {
  const sels = ['.statusbar .wrap > *', '.masthead-row > *', '.hero-meta > *', '.hero .headline', '.hero .deck', '.hero .byline > *',
    '.disclaimer-strip', '.start-panel', '.start-group', '.start-group .seg-btn', '.start-cta > *', '.revisit-line',
    '.sec-head > *', '.insight-card', '.ic-top > *', '.ic-meta > *', '.ic-links > a', '.source-banner', '.calc-topbar', '.qs-btn', '.seg-btn', '.act',
    '.game-topbar', '.game-id > *', '.game-status > *', '.game-distinction', '.turn-head > *', '.case-card', '.case-facts .cf',
    '.case-src', '.choice-row .choice-btn', '.reveal', '.judgment', '.reveal-grid .rv-box', '.reveal-actions > *',
    '.ending-head > *', '.ending-stats .estat', '.ending-actions .action-card', '.checklist li', '.verify-links a',
    '.duel-box > *', '.duel-box .actions > *', '.ending-guard', '.ending-cta-row > *'];
  const els = [];
  for (const s of sels) document.querySelectorAll(s).forEach(e => els.push(e));
  const vis = els.filter(e => {
    const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && cs.visibility !== 'hidden' && cs.display !== 'none' && !e.closest('[hidden]') && !e.closest('#timing-modal') && !e.closest('#game-fx') && !e.closest('details:not([open])');
  });
  const res = []; let total = 0;
  for (let i = 0; i < vis.length; i++) for (let j = i + 1; j < vis.length; j++) {
    const a = vis[i], b = vis[j];
    if (a.contains(b) || b.contains(a)) continue;
    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
    const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
    if (ox > 1 && oy > 1) { const area = Math.round(ox * oy); total += area; res.push({a: (a.className || a.tagName) + ':' + (a.textContent || '').trim().slice(0, 18), b: (b.className || b.tagName) + ':' + (b.textContent || '').trim().slice(0, 18), area}); }
  }
  return {total, pairs: res.slice(0, 8), n: vis.length};
}"""

ELEM_OVERFLOW_JS = """() => {
  let m = document.documentElement.scrollWidth - window.innerWidth;
  document.querySelectorAll('body *').forEach(e => {
    const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    if (r.width > 0 && r.height > 0 && cs.position !== 'fixed' && cs.visibility !== 'hidden' && cs.display !== 'none' && !e.closest('#game-fx') && !e.closest('#timing-modal') && !e.closest('.sr-only')) {
      m = Math.max(m, Math.ceil(r.right - window.innerWidth), Math.ceil(-r.left));
    }
  });
  return m;
}"""


def page_overflow(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def scroll_overflow(page, step=500):
    mx = page.evaluate(ELEM_OVERFLOW_JS)
    sh = page.evaluate("document.documentElement.scrollHeight")
    for y in range(0, sh, step):
        page.evaluate("(y) => window.scrollTo(0, y)", y)
        page.wait_for_timeout(25)
        mx = max(mx, page.evaluate(ELEM_OVERFLOW_JS))
    return mx, sh


def wait_timing_pos(page, lo=0.47, hi=0.53, timeout=6.0):
    """타이밍 바늘이 가운데 근처를 지날 때까지 폴링."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        pos = page.evaluate("() => window.__spoonGame.timing.pos")
        if lo <= pos <= hi:
            return pos
        page.wait_for_timeout(8)
    return None


def validate_genrank_urls(urls):
    """모든 genrank URL이 스냅샷 href로만 만들어졌는지 확인. 반환: (ok, bad list)"""
    bad = []
    for u in sorted(set(urls)):
        if not u.startswith(GENRANK + "/ko-kr/"):
            bad.append(u)
            continue
        if u.startswith(GENRANK + "/ko-kr/c/"):
            if u not in SNAP_CAT_URLS:
                bad.append(u)
        elif u.startswith(GENRANK + "/ko-kr/q/"):
            if u not in SNAP_Q_URLS:
                bad.append(u)
        elif u.startswith(GENRANK + "/ko-kr/e/"):
            if u not in SNAP_BRAND_URLS:
                bad.append(u)
        elif u in (GENRANK + "/ko-kr", GENRANK + "/ko-kr/"):
            pass
        else:
            bad.append(u)
    return (len(bad) == 0), bad


def main():
    srv, base = start_server()
    print("base:", base)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        def new_ctx(w=1280, h=800, mobile=False, extra=None):
            kw = dict(viewport={"width": w, "height": h}, locale="ko-KR", timezone_id="Asia/Seoul",
                      permissions=["clipboard-read", "clipboard-write"])
            if mobile:
                kw.update(device_scale_factor=2, is_mobile=True, has_touch=True)
            if extra:
                kw.update(extra)
            return browser.new_context(**kw)

        def hook(page, tag):
            page.on("console", lambda m: report["console"].append({"tag": tag, "type": m.type, "text": m.text[:300]}) if m.type == "error" else None)
            page.on("pageerror", lambda e: report["pageerrors"].append({"tag": tag, "text": str(e)[:400]}))
            page.on("requestfailed", lambda r: report["failed_requests"].append({"tag": tag, "url": r.url[:200], "failure": str(r.failure)[:200]}))
            page.on("response", lambda r: report["failed_requests"].append({"tag": tag, "url": r.url[:200], "status": r.status}) if r.status >= 400 else None)

        # ============================================================ 1) 데스크톱 1280×800 — 첫 화면
        ctx = new_ctx()
        page = ctx.new_page()
        hook(page, "pc")
        page.goto(base + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(300)

        h1 = page.inner_text("h1")
        check("v2.home.user_moment_h1", "전세 만기" in h1 and "첫 집" in h1 and "AI 6곳" in h1 and "몰빵" in h1, h1)
        check("v2.home.1tap_start_visible", page.locator("#btn-start-game").is_visible() and "10년 추리 서바이벌 시작" in page.inner_text("#btn-start-game"))
        check("v2.home.calc_mode_button", page.locator("#btn-calc-mode").is_visible() and "계산기 모드" in page.inner_text("#btn-calc-mode"))
        check("v2.home.spoon_goal_buttons", page.locator(".game-spoon").count() == 3 and page.locator(".game-goal").count() == 3)
        # 개인 순간 + 새 사실 1개 이상이 첫 800px 안에 (게이트 1)
        h1b = page.locator("h1").bounding_box()
        startb = page.locator("#btn-start-game").bounding_box()
        cards = page.locator("#insight-grid .insight-card")
        c1b = cards.nth(0).bounding_box()
        badge_b = page.locator("#insight-grid .insight-card .ic-badge").nth(0).bounding_box()
        check("v2.gate1.first_viewport_user_moment_and_fact",
              h1b and h1b["y"] < 300 and startb and startb["y"] + startb["height"] <= 800 and badge_b and badge_b["y"] < 800,
              {"h1_y": h1b and round(h1b["y"]), "start_bottom": startb and round(startb["y"] + startb["height"]), "first_badge_y": badge_b and round(badge_b["y"])})
        check("v2.home.insight_cards_3_plus_1", cards.count() == 3 and page.locator("#insight-extra .insight-card").count() == 1)

        # 사실 카드 = insights.json 값과 일치 + 분모·기준일·GenRank 링크
        facts = sorted(INS["facts"], key=lambda x: x["slot"])
        ok_cards = True
        card_detail = []
        for i, f in enumerate(facts[:3]):
            card = cards.nth(i)
            txt = card.inner_text()
            links = card.locator('a[href^="https://www.genrank.com/"]')
            hrefs = [links.nth(j).get_attribute("href") for j in range(links.count())]
            ok = (f["badge"] in txt and f["denominator"][:20] in txt and ("기준일 " + WEEK) in txt and links.count() >= 1 and
                  all(h in (SNAP_CAT_URLS | SNAP_Q_URLS | SNAP_BRAND_URLS) for h in hrefs))
            ok_cards = ok_cards and ok
            card_detail.append({"id": f["id"], "links": hrefs, "ok": ok})
        extra_txt = page.text_content("#insight-extra")
        f4 = facts[3]
        check("v2.home.insight_cards_match_insights_json", ok_cards, card_detail)
        check("v2.home.insight_4th_in_details", f4["badge"] in extra_txt and f4["denominator"][:20] in extra_txt and "기준일 " + WEEK in extra_txt)
        check("v2.home.insight_cards_have_genrank_links", all(c["links"] for c in card_detail), card_detail)
        # 기준일·분모 문구가 정적 HTML에도 박혀 있는지 (크롤러/심사기 JS 없이)
        check("v2.static.insights_in_html", INS["facts"][0]["title"] in INDEX and INS["facts"][0]["denominator"][:20] in INDEX and INS["facts"][0]["links"][0]["url"] in INDEX)
        # 재방문 이유 — 정직 문구 (자동 갱신 약속 금지)
        rv = page.inner_text("#revisit-line")
        check("v2.home.revisit_reason", "주간 함정 판독 시드" in rv and "localStorage" in rv and "14일" in rv and WEEK in rv, rv[:120])
        check("v2.honest.no_weekly_auto_promise", ("매주 월요일 06:00" not in INDEX) and ("매주 월요일 자동 갱신됩니다" not in INDEX) and ("매주 월요일 자동 갱신합니다" not in INDEX) and ("약속하지 않" in INDEX) and ("보류" in INDEX) and ("약속하지 않습니다" in rv), rv[:140])
        check("v2.home.week_badge_and_seed", WEEK in page.inner_text("#week-badge") and "D+" in page.inner_text("#week-badge") and "SEED " + WEEK in page.inner_text("#seed-badge"))
        check("v2.home.best_record_badge", "최고 기록" in page.inner_text("#best-record"))
        # 가드레일 (첫 화면)
        disc = page.inner_text("#first-disclaimer")
        disc_b = page.locator("#first-disclaimer").bounding_box()
        check("v2.guard.first_screen", page.locator("#first-disclaimer").is_visible() and "투자 권유 아님" in disc and "보장하지 않습니다" in disc and disc_b and disc_b["y"] < 800, disc)
        # OG 메타
        og_t = page.get_attribute('meta[property="og:title"]', "content") or ""
        og_d = page.get_attribute('meta[property="og:description"]', "content") or ""
        og_i = page.get_attribute('meta[property="og:image"]', "content") or ""
        tw_c = page.get_attribute('meta[name="twitter:card"]', "content") or ""
        st_img, img = http_get(os.path.join(base, og_i.split("/spoon-simulator/")[-1])) if og_i.startswith("http") else (0, b"")
        check("v2.og.home_meta", "전세 만기" in og_t and "GenRank" in og_d and "투자 권유 아님" in og_d and og_i.endswith("/assets/og/default.png") and tw_c == "summary_large_image" and png_dims(img) == (1200, 630),
              {"og_title": og_t[:60], "og_img": og_i, "dims": png_dims(img)})
        # 첫 화면 링크 수
        home_genrank = page.evaluate("""() => Array.from(document.querySelectorAll('a[href^="https://www.genrank.com/"]')).map(a => ({href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel')}))""")
        check("v2.home.genrank_links_count", len(home_genrank) >= 12, len(home_genrank))
        check("v2.home.genrank_links_attrs", all(x["target"] == "_blank" and "noopener" in (x["rel"] or "") for x in home_genrank))
        ok_u, bad_u = validate_genrank_urls([x["href"] for x in home_genrank])
        check("v2.home.genrank_links_canonical", ok_u, bad_u[:5])
        ov0 = page_overflow(page)
        mx_ov, sh_home = scroll_overflow(page)
        ovl0 = page.evaluate(OVERLAP_JS)
        check("v2.d1280.home_overflow_0", ov0 <= 0 and mx_ov <= 0, {"doc": ov0, "max": mx_ov})
        check("v2.d1280.home_overlap_0px2", ovl0["total"] == 0, ovl0)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(80)
        shot(page, "v2_01_desktop_home.png")

        # ============================================================ 2) 게임 시작 (1탭) — 사실·가정 구분 확인
        # 수저·목표 선택 후 1탭 시작
        page.click(".game-spoon[data-gspoon='bronze']")
        page.click(".game-goal[data-goal='jeonse']")
        page.click("#btn-start-game")
        page.wait_for_timeout(350)
        check("v2.game.starts_in_1tap", page.locator("#game").is_visible() and page.locator("#hero").is_hidden())
        scenes = page.evaluate("window.__spoonGame.scenes.map(s => ({key:s.key, cat:s.catName, brand:s.top.name, score:s.top.score, level:s.level, trap:s.trap, year:s.year, yearNo:s.yearNo, prev:s.top.prev, rank:s.top.rank, qCount:s.qCount, catHref: s.links.cat, brandHref: s.links.brand}))")
        report["data"]["scenes"] = scenes
        check("v2.game.12_scenes_from_16_categories", len(scenes) == 12 and len(set(s["key"] for s in scenes)) == 12 and all(s["key"] in CATS for s in scenes))
        sc0 = scenes[0]
        snap_top = CATS[sc0["key"]]["rankings"][0]
        case_title = page.inner_text("#case-title")
        case_txt = page.inner_text("#case-card")
        check("v2.game.turn1_real_snapshot_data", snap_top["name"] in case_title and ("%.1f" % snap_top["score"]) in case_title and CATS[sc0["key"]]["name"] in case_txt and ("%d" % (CATS[sc0["key"]]["questions_count"])) in case_txt,
              {"title": case_title, "snap": snap_top["name"], "q": CATS[sc0["key"]]["questions_count"]})
        turn1_genrank = page.evaluate("""() => Array.from(document.querySelectorAll('#case-card a[href^="https://www.genrank.com/"]')).map(a => a.getAttribute('href'))""")
        check("v2.game.turn_has_real_genrank_links", set(turn1_genrank) == {GENRANK + CATS[sc0["key"]]["href"], GENRANK + snap_top["href"]}, turn1_genrank)
        check("v2.game.fact_vs_assumption_note", "실제 데이터 사실" in page.inner_text("#game-distinction") and "교육용 수익 연출" in page.inner_text("#game-distinction") and "구분합니다" in page.inner_text("#game-distinction"))
        check("v2.game.three_choices", page.locator("#choice-row .choice-btn").count() == 3 and
              all(k in page.inner_text("#choice-row") for k in ("진입", "분산", "관망")))
        check("v2.game.sound_default_off", page.get_attribute("#btn-sound", "aria-pressed") == "false" and "꺼짐" in page.inner_text("#btn-sound"))
        shot(page, "v2_02_desktop_game_turn.png")
        ov_t1 = page_overflow(page)

        # ============================================================ 3) 10턴 완주 + 타이밍 방어 + 연출 + 콤보
        judgments_seen = []
        timing_seen = []
        fx_seen = {"ring": False, "particles": False}
        combo_hot_seen = False
        judgment_counter = {"정답": 0, "보통": 0, "함정 회피": 0, "과열 추격": 0}
        for i in range(10):
            sc = scenes[i]
            if i == 4:
                choice = "wait"   # 보통 (콤보 리셋 확인)
            elif sc["level"] == "trap":
                choice = "split"  # 함정 회피
            elif sc["level"] == "stable":
                choice = "enter"  # 정답
            else:
                choice = "split"  # 정답
            page.click("#choice-row .choice-btn[data-choice='%s']" % choice)
            page.wait_for_timeout(120)
            jtxt = page.inner_text("#judgment")
            j = jtxt.split("\n")[0].strip()
            judgments_seen.append(j)
            judgment_counter[j] = judgment_counter.get(j, 0) + 1
            if i == 0:
                # 연출: 충격파 링·파티클 (생성 직후 확인)
                fx_seen["ring"] = page.locator("#game-fx .fx-ring").count() >= 1
                fx_seen["particles"] = page.locator("#game-fx .fx-particle").count() >= 1
            if "×1.5" in jtxt or "×2" in jtxt:
                combo_hot_seen = True
            check("v2.game.turn%d_judgment_and_evidence" % (i + 1),
                  bool(j) and page.locator("#rv-evidence").is_visible() and page.locator("#rv-assumption").is_visible() and
                  "실제 데이터 근거" in page.inner_text("#rv-evidence") and "교육용 수익 연출" in page.inner_text("#rv-assumption"),
                  {"judgment": j, "level": sc["level"], "choice": choice})
            if i == 7:
                # 함정 회피 (trap + split)
                check("v2.game.trap_avoid_judgment", j == "함정 회피", j)
            if i == 4:
                check("v2.game.neutral_judgment_and_combo_reset", j == "보통" and "콤보 0" in page.inner_text("#game-combo"), {"j": j, "combo": page.inner_text("#game-combo")})
            page.wait_for_timeout(250)  # 자산 카운트업 종료 대기
            page.click("#btn-next-turn")
            page.wait_for_timeout(120)
            if page.locator("#timing-modal").is_visible():
                t_title = page.inner_text("#timing-title")
                timing_seen.append(t_title)
                if len(timing_seen) == 1:
                    # 실제 타이밍(Space) — 바늘이 가운데 근처일 때 누름
                    pos = wait_timing_pos(page, 0.455, 0.545, 6.0)
                    page.keyboard.press("Space")
                    page.wait_for_timeout(150)
                    res = page.inner_text("#timing-result")
                    check("v2.timing.space_hit_perfect_or_good", any(k in res for k in ("PERFECT", "GOOD")) and pos is not None, {"res": res, "pos": pos})
                    if "timing" not in report["data"]:
                        report["data"]["timing"] = []
                    report["data"]["timing"].append({"event": t_title, "kind": "space", "result": res})
                    shot(page, "v2_03_desktop_timing_action.png")
                    page.wait_for_timeout(1750)
                elif len(timing_seen) == 2:
                    # 건너뛰기 버튼
                    page.click("#timing-skip")
                    page.wait_for_timeout(150)
                    res = page.inner_text("#timing-result")
                    check("v2.timing.skip_button", "건너뜀" in res and "게임은 계속됩니다" in res, res)
                    report["data"]["timing"].append({"event": t_title, "kind": "skip", "result": res})
                    page.wait_for_timeout(900)
                else:
                    # 클릭 히트 (가운데 고정 후)
                    page.evaluate("() => { window.__spoonGame.timing.pos = 0.5; }")
                    page.click("#timing-hit")
                    page.wait_for_timeout(150)
                    res = page.inner_text("#timing-result")
                    check("v2.timing.click_hit_perfect", "PERFECT" in res, res)
                    report["data"]["timing"].append({"event": t_title, "kind": "click", "result": res})
                    page.wait_for_timeout(1750)
                check("v2.timing.%d_modal_closes_loop_continues" % len(timing_seen), page.locator("#timing-modal").is_hidden())
            page.wait_for_timeout(120)

        check("v2.game.3_timing_events", len(timing_seen) == 3 and timing_seen[0] == "금리 쇼크" and timing_seen[1] == "전세 만기" and timing_seen[2] == "과열 조정", timing_seen)
        check("v2.game.judgments_all_types", all(judgment_counter[k] >= 1 for k in ("정답", "보통", "함정 회피")), judgment_counter)
        check("v2.game.combo_multiplier_shown", combo_hot_seen, judgment_counter)
        check("v2.game.fx_ring_and_particles", fx_seen["ring"] and fx_seen["particles"], fx_seen)
        # 소리 토글
        page.click("#btn-sound")
        page.wait_for_timeout(80)
        check("v2.game.sound_toggle_on", page.get_attribute("#btn-sound", "aria-pressed") == "true" and "켜짐" in page.inner_text("#btn-sound"))
        page.click("#btn-sound")
        page.wait_for_timeout(80)
        check("v2.game.sound_toggle_off", page.get_attribute("#btn-sound", "aria-pressed") == "false")

        # ============================================================ 4) 10년 엔딩 + 다음 행동 3종
        page.wait_for_selector("#ending", timeout=5000)
        page.wait_for_timeout(300)
        ending_mode = page.get_attribute("#ending", "data-mode")
        grade = page.inner_text("#ending-grade")
        asset_txt = page.inner_text("#ending-asset")
        hitrate = page.inner_text("#ending-hitrate")
        maxcombo = page.inner_text("#ending-maxcombo")
        score_txt = page.inner_text("#ending-score")
        check("v2.ending.10y_scorecard", ending_mode == "main" and grade in ("동수저", "은수저", "금수저", "다이아 수저", "위기") and "만 원" in asset_txt and " / 10" in hitrate and "연속" in maxcombo and "점" in score_txt,
              {"grade": grade, "asset": asset_txt, "hitrate": hitrate, "combo": maxcombo, "score": score_txt})
        check("v2.ending.hitrate_matches_judgments", hitrate.startswith("%d / 10" % (10 - judgment_counter["보통"])), {"hitrate": hitrate, "judg": judgment_counter})
        check("v2.ending.graph_11_points", page.locator("#ending-chart circle").count() == 11, page.locator("#ending-chart circle").count())
        check("v2.ending.3_next_actions", page.locator("#ending-actions .action-card").count() == 3 and
              page.locator("#action-checklist").count() == 1 and page.locator("#action-verify").count() == 1 and page.locator("#action-duel").count() == 1)
        # 1) 체크리스트 + localStorage
        n_chk = page.locator("#checklist .checklist-item").count()
        check("v2.ending.checklist_items", n_chk >= 3, n_chk)
        first_chk = page.locator("#checklist .checklist-item").first
        first_id = first_chk.get_attribute("data-id")
        first_chk.check()
        page.wait_for_timeout(120)
        store = page.evaluate("() => JSON.parse(localStorage.getItem('spoonGameV2') || '{}')")
        chk_key = WEEK + ":" + first_id
        check("v2.ending.checklist_saved_localstorage", bool(store.get("checklist", {}).get(chk_key)), {"key": chk_key, "store_keys": list(store.get("checklist", {}).keys())})
        check("v2.ending.best_record_saved", bool(store.get("best")) and store["best"].get("seed") == WEEK and "score" in store.get("best", {}), store.get("best"))
        page.click("#btn-copy-checklist")
        page.wait_for_timeout(200)
        clip_chk = page.evaluate("navigator.clipboard.readText()")
        check("v2.ending.checklist_copy", "[x]" in clip_chk and "GenRank" in clip_chk and "투자 권유 아님" in clip_chk and "함정" in clip_chk, clip_chk[:140])
        # 2) GenRank 원문 링크 (공식 법령 외부 링크 없이 GenRank만)
        verify_hrefs = page.evaluate("""() => Array.from(document.querySelectorAll('#verify-links a[href]')).map(a => a.getAttribute('href'))""")
        check("v2.ending.verify_links_genrank_only", len(verify_hrefs) >= 10 and all(h.startswith("https://www.genrank.com/ko-kr/") for h in verify_hrefs), len(verify_hrefs))
        ok_v, bad_v = validate_genrank_urls(verify_hrefs)
        check("v2.ending.verify_links_canonical", ok_v, bad_v[:5])
        check("v2.ending.no_external_legal_links_in_actions", page.locator("#ending-actions a[href^='http']:not([href^='https://www.genrank.com/'])").count() == 0)
        # 3) 시드 대결 링크 + 공유 카드
        duel_link = page.inner_text("#duel-link")
        check("v2.ending.duel_link_has_seed", ("?seed=%s" % WEEK) in duel_link and "duel=1" in duel_link, duel_link)
        page.click("#btn-copy-duel")
        page.wait_for_timeout(200)
        clip_duel = page.evaluate("navigator.clipboard.readText()")
        check("v2.ending.duel_link_copy", clip_duel == duel_link, clip_duel)
        card_name = None
        try:
            with page.expect_download(timeout=8000) as dl_info:
                page.click("#btn-game-card")
            dl = dl_info.value
            card_path = os.path.join(OUT, "v2_share_card_sample.png")
            dl.save_as(card_path)
            data = open(card_path, "rb").read()
            dims = png_dims(data)
            card_name = dl.suggested_filename
            meta = page.evaluate("() => window.__gameCardMeta || null")
            check("v2.ending.share_card_png_1080x1350", dims == (1080, 1350) and len(data) > 30000, {"dims": dims, "size": len(data), "name": card_name})
            check("v2.ending.share_card_meta", bool(meta) and meta.get("disclaimer") == "투자 권유 아님 · 출처: GenRank.com" and meta.get("seed") == WEEK and meta.get("grade") == grade and "score" in meta and "asset" in meta, meta)
            report["screens"].append("v2_share_card_sample.png")
            report["data"]["share_card"] = {"name": card_name, "dims": dims, "meta": meta}
        except Exception as e:
            check("v2.ending.share_card_png_1080x1350", False, str(e)[:200])
        check("v2.ending.guard_text", all(s in page.inner_text("#ending-guard") for s in ("투자 권유 아님", "보장 아님", "가정", "GenRank 스냅샷")))
        # 엔딩 OG/타이틀 메타 갱신
        end_title = page.title()
        end_og = page.get_attribute('meta[property="og:title"]', "content") or ""
        end_ogd = page.get_attribute('meta[property="og:description"]', "content") or ""
        check("v2.ending.meta_title_og_updated", grade in end_title and "결산" in end_title and grade in end_og and "투자 권유 아님" in end_ogd and "출처: GenRank.com" in end_ogd,
              {"title": end_title, "ogd": end_ogd[:80]})
        # 오버플로/겹침 (엔딩)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(60)
        page.locator("#ending-actions").scroll_into_view_if_needed()
        page.wait_for_timeout(120)
        shot(page, "v2_04_desktop_ending_actions.png")
        ovl_end = page.evaluate(OVERLAP_JS)
        mx_end = page.evaluate(ELEM_OVERFLOW_JS)
        check("v2.d1280.ending_overlap_0px2", ovl_end["total"] == 0, ovl_end)
        check("v2.d1280.ending_overflow_0", mx_end <= 0, mx_end)
        page.screenshot(path=os.path.join(OUT, "v2_ending_full.png"), full_page=True)
        report["screens"].append("v2_ending_full.png")

        # ============================================================ 5) 20년 연장
        page.locator("#btn-extend").scroll_into_view_if_needed()
        page.click("#btn-extend")
        page.wait_for_timeout(300)
        ext_label = page.inner_text("#turn-label")
        check("v2.ext.turn11_label", "연장 1" in ext_label and "15년차" in ext_label, ext_label)
        ext_timing = []
        for k in range(2):
            sc = page.evaluate("window.__spoonGame.scenes[window.__spoonGame.state.turnIdx]")
            lvl = sc["level"]
            choice = "split" if lvl in ("trap", "caution") else "enter"
            page.click("#choice-row .choice-btn[data-choice='%s']" % choice)
            page.wait_for_timeout(200)
            page.click("#btn-next-turn")
            page.wait_for_timeout(120)
            if page.locator("#timing-modal").is_visible():
                ext_timing.append(page.inner_text("#timing-title"))
                page.click("#timing-skip")
                page.wait_for_timeout(1000)
            page.wait_for_timeout(120)
        page.wait_for_selector("#ending[data-mode='ext']", timeout=5000)
        page.wait_for_timeout(250)
        check("v2.ext.20y_ending", page.get_attribute("#ending", "data-mode") == "ext" and page.locator("#ending-chart circle").count() == 13 and " / 12" in page.inner_text("#ending-hitrate"),
              {"hit": page.inner_text("#ending-hitrate"), "pts": page.locator("#ending-chart circle").count()})
        check("v2.ext.2nd_timing_event", ext_timing == ["2차 금리 쇼크"], ext_timing)
        check("v2.ext.20y_title", "20년 결산" in page.title() and "20년" in page.inner_text(".ending-kicker"), page.title())
        check("v2.ext.no_extend_button_after_ext", page.locator("#btn-extend").count() == 0)
        check("v2.ext.20y_actions_present", page.locator("#ending-actions .action-card").count() == 3)

        # ============================================================ 6) 시드 결정성 (같은 시드 → 같은 사건 순서) + 대결 링크
        page2 = ctx.new_page()
        hook(page2, "pc2")
        page2.goto(base + "/index.html?seed=" + WEEK + "&duel=1", wait_until="networkidle")
        page2.wait_for_timeout(250)
        check("v2.seed.duel_note_visible", page2.locator("#duel-note").is_visible() and WEEK in page2.inner_text("#duel-note"))
        page2.click("#btn-start-game")
        page2.wait_for_timeout(250)
        scenes2 = page2.evaluate("window.__spoonGame.scenes.map(s => s.key)")
        check("v2.seed.same_seed_same_order", scenes2 == [s["key"] for s in scenes], {"same": scenes2 == [s["key"] for s in scenes]})
        # 다른 시드 → 다른 순서
        page2.goto(base + "/index.html?seed=other-seed-999", wait_until="networkidle")
        page2.wait_for_timeout(200)
        page2.click("#btn-start-game")
        page2.wait_for_timeout(200)
        scenes3 = page2.evaluate("window.__spoonGame.scenes.map(s => s.key)")
        check("v2.seed.different_seed_different_order", scenes3 != scenes2 and len(set(scenes3)) == 12)
        # 과열 추격(진입) UI — trap 장면이 첫 턴인 시드 탐색
        trap_seed = page2.evaluate("""() => {
            for (let i = 0; i < 400; i++) {
                const seed = 'trap-' + i;
                const sc = window.__spoonGame.buildScenes(seed);
                if (sc[0].level === 'trap') return seed;
            }
            return null;
        }""")
        check("v2.seed.found_trap_seed", bool(trap_seed), trap_seed)
        if trap_seed:
            page2.goto(base + "/index.html?seed=" + trap_seed, wait_until="networkidle")
            page2.wait_for_timeout(200)
            page2.click("#btn-start-game")
            page2.wait_for_timeout(200)
            page2.click("#choice-row .choice-btn[data-choice='enter']")
            page2.wait_for_timeout(150)
            j_over = page2.inner_text("#judgment").split("\n")[0]
            delta_over = page2.inner_text("#delta")
            check("v2.game.overheat_chase_judgment", j_over == "과열 추격" and "−" in delta_over, {"j": j_over, "delta": delta_over})
        page2.close()
        ctx.close()

        # ============================================================ 7) 오류/빈 결과/느린 응답 Fallback (게이트 4)
        # 7-1 fetch abort
        ctx = new_ctx()
        p = ctx.new_page()
        hooked_err = {"pageerrors": [], "console": []}
        p.on("pageerror", lambda e: hooked_err["pageerrors"].append(str(e)[:200]))
        p.on("console", lambda m: hooked_err["console"].append(m.text[:200]) if m.type == "error" else None)
        p.route("**/data/snapshot.json", lambda route: route.abort())
        p.goto(base + "/index.html", wait_until="domcontentloaded")
        p.wait_for_timeout(900)
        st_abort = p.evaluate("window.__spoonDataState")
        banner_abort = p.inner_text("#banner")
        check("v2.fallback.abort_state", st_abort == "fallback-error" and "네트워크 오류" in banner_abort and p.locator("#btn-retry").is_visible(), {"state": st_abort, "banner": banner_abort[:90]})
        check("v2.fallback.abort_console_clean", not hooked_err["pageerrors"] and not [c for c in hooked_err["console"] if "Failed to load resource" not in c], hooked_err)
        p.click("#btn-start-game")
        p.wait_for_timeout(250)
        check("v2.fallback.abort_game_playable_with_embedded", p.locator("#game").is_visible() and p.locator("#choice-row .choice-btn").count() == 3 and p.locator("#case-title").count() == 1, p.inner_text("#case-title")[:60])
        p.evaluate("window.scrollTo(0,0)")
        p.wait_for_timeout(80)
        shot(p, "v2_07_error_fallback.png")
        # 다시 시도 → 정상 복귀
        p.unroute("**/data/snapshot.json")
        p.click("#btn-retry")
        p.wait_for_timeout(600)
        check("v2.fallback.retry_recovers", p.evaluate("window.__spoonDataState") == "fetched" and p.locator("#banner").is_hidden() and "데이터 정상" in p.inner_text("#data-state"))
        ctx.close()

        # 7-2 빈 rankings 응답
        ctx = new_ctx()
        p = ctx.new_page()
        p.route("**/data/snapshot.json", lambda route: route.fulfill(status=200, content_type="application/json",
                                                                  body=json.dumps({"langs": {"ko": {"week": WEEK, "categories": {}}}})))
        p.goto(base + "/index.html", wait_until="domcontentloaded")
        p.wait_for_timeout(900)
        st_empty = p.evaluate("window.__spoonDataState")
        banner_empty = p.inner_text("#banner")
        check("v2.fallback.empty_state", st_empty == "fallback-empty" and "빈 결과" in banner_empty and p.locator("#btn-retry").is_visible(), {"state": st_empty, "banner": banner_empty[:90]})
        p.click("#btn-start-game")
        p.wait_for_timeout(250)
        check("v2.fallback.empty_game_playable_with_embedded", p.locator("#game").is_visible() and p.locator("#choice-row .choice-btn").count() == 3)
        ctx.close()

        # 7-3 느린 응답 (브라우저 fetch 2.6초 지연)
        ctx = new_ctx()
        p = ctx.new_page()
        p.add_init_script("""(() => { const orig = window.fetch; window.fetch = function(input, init){ const url = typeof input === 'string' ? input : (input && input.url) || ''; if (url.indexOf('data/snapshot.json') >= 0) { return new Promise((res, rej) => setTimeout(() => orig.apply(window, arguments).then(res, rej), 2600)); } return orig.apply(window, arguments); }; })();""")
        p.goto(base + "/index.html", wait_until="domcontentloaded")
        p.wait_for_timeout(1500)
        st_slow = p.evaluate("window.__spoonDataState")
        banner_slow = p.inner_text("#banner")
        check("v2.fallback.slow_banner", st_slow == "fallback-slow" and "느린 응답" in banner_slow and "불러오는 중" in banner_slow, {"state": st_slow, "banner": banner_slow[:60]})
        p.wait_for_timeout(1900)
        check("v2.fallback.slow_resolves", p.evaluate("window.__spoonDataState") == "fetched" and p.locator("#banner").is_hidden())
        ctx.close()

        # ============================================================ 8) 14일 초과 오래된 데이터 배너
        ctx = new_ctx()
        p = ctx.new_page()
        p.add_init_script("""(() => { const RealDate = Date; const fixed = new RealDate('2027-01-20T10:00:00+09:00').getTime(); class FakeDate extends RealDate { constructor(...a){ if (a.length === 0) super(fixed); else super(...a); } static now(){ return fixed; } } window.Date = FakeDate; })();""")
        p.goto(base + "/index.html", wait_until="networkidle")
        p.wait_for_timeout(300)
        stale_txt = p.inner_text("#stale-banner")
        check("v2.stale.banner_after_14d", p.locator("#stale-banner").is_visible() and "오래된 데이터 안내" in stale_txt and "31일" in stale_txt and "보류" in stale_txt, stale_txt[:120])
        check("v2.stale.week_badge_days", "D+31" in p.inner_text("#week-badge"), p.inner_text("#week-badge"))
        ctx.close()
        # 오늘(2026-12-24) 기준 14일 이내 → 배너 숨김
        ctx = new_ctx()
        p = ctx.new_page()
        p.goto(base + "/index.html", wait_until="networkidle")
        p.wait_for_timeout(200)
        check("v2.stale.hidden_within_14d", p.locator("#stale-banner").is_hidden())
        ctx.close()

        # ============================================================ 9) GenRank 정규 링크 전수 (게이트 3)
        cat_pages = []
        all_genrank = []
        cat_bad = []
        for key in KO["order"]:
            html = open(os.path.join(ROOT, "category", key, "index.html"), encoding="utf-8").read()
            urls = re.findall(r'href="(https://www\.genrank\.com/[^"]+)"', html)
            all_genrank += urls
            n_noop = len(re.findall(r'<a href="https://www\.genrank\.com/[^"]+" target="_blank" rel="noopener"', html))
            if len(urls) < 12 or n_noop < 12:
                cat_bad.append((key, len(urls), n_noop))
            cat_pages.append({"key": key, "links": len(urls)})
        check("v2.genrank.16_category_pages_links", len(cat_bad) == 0 and len(cat_pages) == 16, {"bad": cat_bad[:4], "min": min(c["links"] for c in cat_pages)})
        ok_all, bad_all = validate_genrank_urls(all_genrank + [x["href"] for x in home_genrank] + verify_hrefs)
        check("v2.genrank.all_links_from_snapshot_href", ok_all, bad_all[:8])
        report["data"]["genrank_links"] = {"home_static": len(home_genrank), "categories_total": len(all_genrank), "unique": len(set(all_genrank + [x["href"] for x in home_genrank] + verify_hrefs))}
        # 스냅샷 href 커버리지: 16개 지수 + 160개 브랜드 + 123개 질문 링크가 정적 페이지에 실제로 존재
        static_all = INDEX + "".join(open(os.path.join(ROOT, "category", k, "index.html"), encoding="utf-8").read() for k in KO["order"])
        miss_cat = [u for u in SNAP_CAT_URLS if u not in static_all]
        miss_brand = [u for u in SNAP_BRAND_URLS if u not in static_all]
        miss_q = [u for u in SNAP_Q_URLS if u not in static_all]
        check("v2.genrank.coverage_categories_16", len(miss_cat) == 0, miss_cat[:3])
        check("v2.genrank.coverage_brands_160", len(miss_brand) == 0, {"missing": len(miss_brand), "ex": miss_brand[:3]})
        check("v2.genrank.coverage_questions_123", len(miss_q) == 0, {"missing": len(miss_q), "ex": miss_q[:3]})
        # live HTTP는 429(레이트 리밋)로 불가 → 형식·스냅샷 1:1 검증으로 대체 (정직 보고)
        report["data"]["genrank_live_http"] = "not_verified: genrank.com returned HTTP 429 to automated curl during this run; links are built only from GenRank API v2 snapshot href fields and validated 1:1."

        # ============================================================ 10) 모바일 390×844 — 10년 완주 (게이트 2)
        mctx = new_ctx(w=390, h=844, mobile=True)
        mp = mctx.new_page()
        hook(mp, "m")
        mp.goto(base + "/index.html", wait_until="networkidle")
        mp.wait_for_timeout(300)
        m_ov0 = page_overflow(mp)
        m_mx_home, m_sh = scroll_overflow(mp, 600)
        m_ovl_home = mp.evaluate(OVERLAP_JS)
        mp.evaluate("window.scrollTo(0, 0)")
        mp.wait_for_timeout(60)
        shot(mp, "v2_05_mobile_home.png")
        m_h1 = mp.locator("h1").bounding_box()
        m_start = mp.locator("#btn-start-game").bounding_box()
        check("v2.gate2.mobile_home_overflow_overlap", m_ov0 <= 0 and m_mx_home <= 0 and m_ovl_home["total"] == 0, {"ov": m_ov0, "max": m_mx_home, "ovl": m_ovl_home})
        check("v2.mobile.first_view_has_moment_and_start", "전세 만기" in mp.inner_text("h1") and m_start and m_start["y"] + m_start["height"] <= 844, {"h1_y": m_h1 and round(m_h1["y"]), "start_bottom": m_start and round(m_start["y"] + m_start["height"])})
        mp.tap(".game-spoon[data-gspoon='silver']")
        mp.tap(".game-goal[data-goal='home']")
        mp.tap("#btn-start-game")
        mp.wait_for_timeout(300)
        m_scenes = mp.evaluate("window.__spoonGame.scenes.map(s => ({level:s.level, key:s.key}))")
        m_ovl_turn = mp.evaluate(OVERLAP_JS)
        m_ov_turn = page_overflow(mp)
        shot(mp, "v2_06_mobile_game_turn.png")
        check("v2.gate2.mobile_turn_overflow_overlap", m_ov_turn <= 0 and m_ovl_turn["total"] == 0, {"ov": m_ov_turn, "ovl": m_ovl_turn})
        m_max = 0
        for i in range(10):
            lvl = m_scenes[i]["level"]
            ch = "wait" if i == 4 else ("split" if lvl in ("trap", "caution") else "enter")
            mp.tap("#choice-row .choice-btn[data-choice='%s']" % ch)
            mp.wait_for_timeout(160)
            m_max = max(m_max, mp.evaluate(ELEM_OVERFLOW_JS))
            mp.tap("#btn-next-turn")
            mp.wait_for_timeout(120)
            if mp.locator("#timing-modal").is_visible():
                if i == 2:
                    mp.wait_for_timeout(250)
                    mp.tap("#timing-hit")
                    mp.wait_for_timeout(250)
                else:
                    mp.tap("#timing-skip")
                    mp.wait_for_timeout(200)
                m_max = max(m_max, mp.evaluate(ELEM_OVERFLOW_JS))
                mp.wait_for_timeout(1700)
            mp.wait_for_timeout(100)
        mp.wait_for_selector("#ending", timeout=5000)
        mp.wait_for_timeout(250)
        m_grade = mp.inner_text("#ending-grade")
        m_ovl_end = mp.evaluate(OVERLAP_JS)
        m_max = max(m_max, page_overflow(mp), mp.evaluate(ELEM_OVERFLOW_JS))
        m_mx_end, _ = scroll_overflow(mp, 600)
        mp.evaluate("window.scrollTo(0, document.querySelector('#ending').getBoundingClientRect().top + window.scrollY - 4)")
        mp.wait_for_timeout(120)
        shot(mp, "v2_08_mobile_ending.png")
        check("v2.gate2.mobile_10y_complete_zero_overflow_overlap",
              m_grade in ("동수저", "은수저", "금수저", "다이아 수저", "위기") and m_max <= 0 and m_mx_end <= 0 and m_ovl_end["total"] == 0,
              {"grade": m_grade, "max_ov": m_max, "scroll_ov": m_mx_end, "ovl": m_ovl_end})
        check("v2.mobile.3_actions_visible", mp.locator("#ending-actions .action-card").count() == 3 and mp.locator("#btn-extend").is_visible())
        mctx.close()

        # ============================================================ 11) 계산기 모드 보존 (v1 전환)
        ctx = new_ctx()
        p = ctx.new_page()
        hook(p, "calc")
        p.goto(base + "/index.html", wait_until="networkidle")
        p.wait_for_timeout(200)
        p.click("#btn-calc-mode")
        p.wait_for_timeout(200)
        check("v2.calc.mode_switch_shows_calculator", p.locator("#calc").is_visible() and p.locator("#nw-big").is_visible() and "계산기" in p.inner_text("#calc .calc-topbar"))
        p.click(".qs-btn[data-spoon='gold']")
        p.wait_for_timeout(120)
        check("v2.calc.spoon_button_works", "금수저" in p.inner_text("#class-move"), p.inner_text("#class-move"))
        p.click("#btn-game-mode")
        p.wait_for_timeout(150)
        check("v2.calc.back_to_game_mode", p.locator("#hero").is_visible() and p.locator("#calc").is_hidden())
        ctx.close()

        browser.close()
    srv.shutdown()

    # ------------------------------------------------------------------ 요약 · 게이트
    failed = [a for a in report["asserts"] if not a["ok"]]
    by_name = {a["name"]: a["ok"] for a in report["asserts"]}

    def gate(names):
        return all(by_name.get(n) for n in names)

    report["gates"] = {
        "1_first_screen_5s_user_moment_and_fact": gate(["v2.home.user_moment_h1", "v2.gate1.first_viewport_user_moment_and_fact", "v2.home.insight_cards_match_insights_json", "v2.home.insight_cards_have_genrank_links"]),
        "2_mobile_390x844_10y_complete_zero_overflow_overlap": gate(["v2.gate2.mobile_home_overflow_overlap", "v2.gate2.mobile_turn_overflow_overlap", "v2.gate2.mobile_10y_complete_zero_overflow_overlap", "v2.mobile.3_actions_visible"]),
        "3_genrank_canonical_links_all_valid": gate(["v2.genrank.16_category_pages_links", "v2.genrank.all_links_from_snapshot_href", "v2.genrank.coverage_categories_16", "v2.genrank.coverage_brands_160", "v2.genrank.coverage_questions_123", "v2.home.genrank_links_canonical", "v2.ending.verify_links_canonical"]),
        "4_empty_error_fallback_works": gate(["v2.fallback.abort_state", "v2.fallback.abort_game_playable_with_embedded", "v2.fallback.retry_recovers", "v2.fallback.empty_state", "v2.fallback.empty_game_playable_with_embedded", "v2.fallback.slow_banner", "v2.fallback.slow_resolves"]),
        "5_submit_draft_v2_prepared": os.path.exists(os.path.join(ROOT, "submission", "genrank_submit_draft_v2.md")),
    }
    report["summary"] = {
        "asserts": len(report["asserts"]),
        "passed": len(report["asserts"]) - len(failed),
        "failed": [a for a in failed],
        "console_errors": len(report["console"]),
        "pageerrors": len(report["pageerrors"]),
        "failed_requests": len(report["failed_requests"]),
        "screens": report["screens"],
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    ok = (not failed) and len(report["console"]) == 0 and len(report["pageerrors"]) == 0 and len(report["failed_requests"]) == 0 and all(report["gates"].values())
    print("asserts: %d, passed: %d, failed: %d, console: %d, pageerrors: %d, failed_requests: %d" % (
        len(report["asserts"]), len(report["asserts"]) - len(failed), len(failed), len(report["console"]), len(report["pageerrors"]), len(report["failed_requests"])))
    for a in failed:
        print("  FAIL:", a["name"], "-", str(a["detail"])[:200])
    for c in report["console"][:10]:
        print("  CONSOLE:", c)
    for c in report["pageerrors"][:10]:
        print("  PAGEERROR:", c)
    for c in report["failed_requests"][:10]:
        print("  REQFAIL:", c)
    print("gates:", json.dumps(report["gates"], ensure_ascii=False))
    print("report:", REPORT_PATH)
    print("RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
