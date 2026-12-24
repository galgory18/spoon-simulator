#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 — Playwright(Chromium) e2e 검증.

  python3 tests/verify.py                                  # 로컬 정적 서버 자동 기동
  python3 tests/verify.py --base https://galgory18.github.io/spoon-simulator   # 배포 후 스모크

검증 범위
  PC 1366×768: 홈 SEO/JSON-LD/고지 → 기본 결과(동수저·보합·AI) → 동/은/금 1탭 전환 →
    금리 하락/상승 전환 → 비중(자동 합계 100%)·소득·생활비·세금 옵션 조절 →
    JS 모델 == 파이썬 모델(18개 조합) → 차트 갱신 → 조건 링크 복사 · 체크리스트 복사 →
    결과 카드 PNG(1080×1350) 다운로드 → ?sim_state=error|empty|slow 배너·재시도 →
    수저·지수·시나리오 정적 페이지 · sitemap · robots · 내부 링크
  모바일 390×844: 가로 넘침 0px, 탭 조작, 차트 갱신

콘솔 오류 · 페이지 오류 · 실패 요청이 하나라도 있으면 실패로 끝난다.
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
import urllib.parse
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
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from spoon_model import load_params, simulate  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(ROOT, "screenshots"))
ap.add_argument("--base", default="")
ap.add_argument("--report", default="")
args = ap.parse_args()
OUT = args.out
os.makedirs(OUT, exist_ok=True)
REPORT_PATH = args.report or os.path.join(OUT, "report.json")

P = load_params()
SNAP = json.load(open(os.path.join(ROOT, "data", "snapshot.json"), encoding="utf-8"))
KO = SNAP["langs"]["ko"]

report = {"asserts": [], "console": [], "pageerrors": [], "failed_requests": [], "screens": [], "data": {}}


def check(name, ok, detail=None):
    report["asserts"].append({"name": name, "ok": bool(ok), "detail": detail})
    if not ok:
        print("  [FAIL]", name, "-", detail)
    return bool(ok)


def shot(page, name, full=False):
    path = os.path.join(OUT, name)
    page.screenshot(path=path, full_page=full)
    report["screens"].append(name)
    return path


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d" % port


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "spoon-verify/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def png_dims(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", data[16:24])
    return (w, h)


def set_range(page, sel, value):
    page.evaluate("""([sel, v]) => {
        const el = document.querySelector(sel);
        el.value = String(v);
        el.dispatchEvent(new Event('input', {bubbles: true}));
    }""", [sel, value])
    page.wait_for_timeout(40)


def cur(page):
    return page.evaluate("""() => {
        const c = window.__spoonLast.cur;
        return { nw: c.netWorth, tax: c.taxTotal, interest: c.interestTotal, pay: c.pay0, loan: c.loan0,
                 cashZero: c.cashZeroYear, forced: c.forcedSaleYear, cls: c.finalClass, move: c.classMove,
                 mult: c.multiple, yearlies: c.yearly.map(y => Math.round(y.networth)),
                 input: c.input };
    }""")


def nw_text(page):
    return page.inner_text("#nw-big").replace("\n", " ").strip()


def overflow(page):
    return page.evaluate("""() => {
        const d = document.documentElement;
        return { sw: d.scrollWidth, iw: window.innerWidth, x: d.scrollWidth - window.innerWidth };
    }""")


def won(n):
    # 파이썬 모델 값과 화면 텍스트를 비교하기 위한 같은 포맷
    sign = "−" if n < 0 else ""
    n = abs(n)
    if n < 10000000:
        man = round(n / 10000.0, 1)
        t = format(man, ",.1f")
        if t.endswith(".0"):
            t = t[:-2]
        return sign + t + "만 원"
    eok = int(n // 100000000)
    man = int(round((n - eok * 100000000) / 10000.0))
    if man >= 10000:
        eok += 1; man -= 10000
    if eok > 0 and man > 0:
        return sign + "%s억 %s만 원" % (format(eok, ","), format(man, ","))
    if eok > 0:
        return sign + "%s억 원" % format(eok, ",")
    return sign + format(man, ",") + "만 원"


def main():
    srv = None
    base = args.base.rstrip("/")
    if not base:
        srv, base = start_server()
    report["base"] = base
    print("base:", base)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ------------------------------------------------------------ PC
        ctx = browser.new_context(viewport={"width": 1366, "height": 768}, device_scale_factor=1,
                                  locale="ko-KR", timezone_id="Asia/Seoul",
                                  permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        page.on("console", lambda m: report["console"].append({"tag": "pc", "type": m.type, "text": m.text[:300]}) if m.type == "error" else None)
        page.on("pageerror", lambda e: report["pageerrors"].append({"tag": "pc", "text": str(e)[:400]}))
        page.on("requestfailed", lambda r: report["failed_requests"].append({"tag": "pc", "url": r.url[:200], "failure": str(r.failure)[:200]}))
        page.on("response", lambda r: report["failed_requests"].append({"tag": "pc", "url": r.url[:200], "status": r.status}) if r.status >= 400 else None)

        page.goto(base + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(200)

        # ---- A. 홈 SEO / 첫 화면 (v2: 게임 모드가 기본 — 계산기 모드로 전환해 v1 검증 계속)
        title = page.title()
        h1 = page.inner_text("h1")
        desc = page.get_attribute('meta[name="description"]', "content") or ""
        canon = page.get_attribute('link[rel="canonical"]', "href") or ""
        ogimg = page.get_attribute('meta[property="og:image"]', "content") or ""
        check("pc.home.title", "수저 시뮬레이터" in title and "AI 1위" in title, title)
        check("pc.home.h1", "전세 만기" in h1 and "AI 6곳" in h1 and "몰빵" in h1, h1[:80])
        check("pc.home.v2_game_default", page.locator("#game").is_hidden() and page.locator("#hero").is_visible() and page.locator("#btn-start-game").is_visible() and page.locator("#insights .insight-card").count() == 4)
        page.click("#btn-calc-mode")
        page.wait_for_timeout(150)
        check("pc.home.calc_mode_switch", page.locator("#calc").is_visible() and "mode=calc" in page.url, page.url)
        check("pc.home.meta_description", len(desc) >= 60 and "GenRank" in desc, desc[:120])
        check("pc.home.canonical", canon.startswith("http") and canon.rstrip("/").endswith("spoon-simulator"), canon)
        check("pc.home.og_image", ogimg.endswith("/assets/og/default.png"), ogimg)
        ld = json.loads(page.evaluate("""() => document.querySelector('script[type="application/ld+json"]').textContent"""))
        ltypes = [x.get("@type") for x in ld.get("@graph", [])]
        check("pc.home.jsonld", all(t in ltypes for t in ("WebSite", "WebApplication", "Dataset", "FAQPage")), ltypes)
        check("pc.home.disclaimer_first_screen", page.locator(".disclaimer-strip").is_visible() and "투자 권유 아님" in page.inner_text(".disclaimer-strip"))
        check("pc.home.1tap_buttons", page.locator(".qs-btn[data-spoon]").count() == 3)
        check("pc.home.data_state", "데이터 정상" in page.inner_text("#data-state") and KO["week"] in page.inner_text("#data-sub"), page.inner_text("#data-sub"))
        # OG 이미지 실제 크기
        st, img = http_get(urllib.parse.urljoin(base + "/", "assets/og/default.png")) if base.startswith("http") else (0, b"")
        check("pc.home.og_image_1200x630", st == 200 and png_dims(img) == (1200, 630), {"status": st, "dims": png_dims(img)})
        shot(page, "01_home.png")
        shot(page, "pr_01_home.png")

        # ---- B. 기본 결과 (동수저 · 보합 · AI 1위만)
        exp = simulate(P, "bronze", "flat", "ai")
        c0 = cur(page)
        check("pc.default.model_parity", abs(c0["nw"] - exp["netWorth"]) < 1, {"js": c0["nw"], "py": exp["netWorth"]})
        check("pc.default.nw_text", nw_text(page) == won(exp["netWorth"]), nw_text(page))
        check("pc.default.class_move", "동수저" in page.inner_text("#class-move") and "제자리" in page.inner_text("#class-move"), page.inner_text("#class-move"))
        check("pc.default.ledger_6", page.locator(".ledger-cell").count() == 6)
        check("pc.default.reasons", page.locator("#reasons li").count() == 5, page.locator("#reasons li").count())
        check("pc.default.chart_svg", page.locator("#chart path").count() >= 3)
        check("pc.default.cashzero_shown", "현금고갈 2년 차" in page.inner_text("#result-root") and "강제매각 4년 차" in page.inner_text("#result-root"))

        # ---- B2. v1.1: 결과 가까이의 가정·비교 조건·FAQ·스냅샷 안내
        strip_txt = page.inner_text("#assumption-strip")
        check("pc.v11.assumption_strip", "부동산 4.00%" in strip_txt and "주식 5.50%" in strip_txt and "물가 2.40%" in strip_txt and "강제매각 시가 85%" in strip_txt and "DSR 40%" in strip_txt, strip_txt)
        check("pc.v11.assumption_strip_visible_in_head", page.locator(".result-head #assumption-strip").is_visible())
        ass_txt = page.inner_text("#assumptions")
        check("pc.v11.assumptions_table", page.locator("#assumptions tbody tr").count() == 14 and "소수점 ETF" in ass_txt and "시가의 85% (15% 할인)" in ass_txt and "물가상승률" in ass_txt and "AI 1위 주식 버킷 실제 편입 (대체 매핑)" in ass_txt and "비교 방식" in ass_txt, page.locator("#assumptions tbody tr").count())
        cc_txt = page.inner_text("#compare-conds")
        check("pc.v11.compare_conditions", page.locator("#compare-conds .cond-same").count() == 5 and page.locator("#compare-conds .cond-diff").count() == 6 and "70 / 25 / 5%" in cc_txt and "40 / 35 / 25%" in cc_txt and "+0.75%p (지방 비규제)" in cc_txt and "+3.00%p (수도권·규제)" in cc_txt, cc_txt[:120])
        check("pc.v11.compare_line_wording", "입력 조건은 같고 전략 가정만" in page.inner_text("#compare-line"))
        inp_pair = page.evaluate("() => [window.__spoonLast.cur.input, window.__spoonLast.other.input]")
        ci0, oi0 = inp_pair[0], inp_pair[1]
        same_in = all(ci0[k] == oi0[k] for k in ("spoon", "scenario", "income", "living", "taxOn"))
        check("pc.v11.compare_same_inputs", same_in and ci0["weights"] != oi0["weights"], {"cur": ci0, "other": oi0})
        check("pc.v11.faq_10", page.locator("details.faq").count() == 10, page.locator("details.faq").count())
        faq_txt = page.text_content("#faq") or ""
        check("pc.v11.faq_numbers", "7억 669만 원" in faq_txt and "4억 1,607만 원" in faq_txt and "2억 9,062만 원 앞섭니다" in faq_txt and "33.6%" in faq_txt and "602.3만 원 많습니다" in faq_txt and "원로" not in faq_txt)
        check("pc.pr1.faq_new", "KB국민은행·컴포즈커피 주식을 그대로 살 수 있나요?" in faq_txt and "교육용 대체 매핑 규칙" in faq_txt and "순수 비중 비교" in faq_txt and "KB금융(105560)" in faq_txt)
        sb_txt = page.inner_text("#source-banner")
        if SNAP["meta"].get("source") == "genrank-api-v2":
            check("pc.v11.source_banner", "GenRank API v2" in sb_txt and "genrank-api-v2" in sb_txt and "실시간 호출하지 않고" in sb_txt and KO["week"] in sb_txt, sb_txt[:160])
        else:
            check("pc.v11.source_banner", "실시간 API 아님" in sb_txt and "genrank-public-web" in sb_txt and "genrank-api-v2" in sb_txt and "GENRANK_API_KEY" in sb_txt)
        check("pc.v11.desktop_sticky_hidden", not page.locator("#mobile-sticky").is_visible())

        # ---- B3. PR #1 보완: 주식 버킷 대체 매핑 표 · 비교 방식(순수 비중 비교) 토글
        tm_txt = page.inner_text("#trade-map")
        check("pc.pr1.trade_map_table", page.locator("#trade-map tbody tr").count() == 3 and "KB금융(105560)" in tm_txt and "직접 매수 불가" in tm_txt and "국내 소비재/외식 ETF" in tm_txt and "미래에셋증권" in tm_txt and "교육용 대체 매핑 규칙 — 매수 추천 아님" in tm_txt, tm_txt[:120])
        check("pc.pr1.trade_map_method", page.locator("#trade-map-method tbody tr").count() == 3 and "상장 — 직접 매수 가능" in page.inner_text("#trade-map-method"))
        check("pc.pr1.targets_trade_badge", "거래 가능 여부" in page.inner_text("#ai-targets") and "비상장 자회사 — 직접 매수 불가" in page.inner_text("#ai-targets") and "비상장 — 직접 매수 불가" in page.inner_text("#ai-targets"))
        check("pc.pr1.compare_mode_toggle", page.locator(".seg-btn[data-compare-mode='pure_weight']").is_visible() and page.locator(".seg-btn[data-compare-mode='strategy']").get_attribute("aria-pressed") == "true" and "순수 비중 비교" in page.inner_text("#compare-mode-block"))
        page.click(".seg-btn[data-compare-mode='pure_weight']")
        page.wait_for_timeout(150)
        pure_ai = simulate(P, "bronze", "flat", "ai", compare_mode="pure_weight")
        pure_div = simulate(P, "bronze", "flat", "div", compare_mode="pure_weight")
        cp_ = cur(page)
        pair = page.evaluate("() => [window.__spoonLast.cur, window.__spoonLast.other].map(x => ({dsrCap: x.params.dsrCap, stressAdd: x.params.stressAdd, dy: x.params.dy, taxIsa: x.params.taxIsa, weights: x.input.weights, mode: x.input.compareMode}))")
        check("pc.pr1.pure_mode_values", abs(cp_["nw"] - pure_ai["netWorth"]) < 1 and nw_text(page) == won(pure_ai["netWorth"]), {"js": cp_["nw"], "py": pure_ai["netWorth"]})
        check("pc.pr1.pure_mode_same_conditions", pair[0]["dsrCap"] == pair[1]["dsrCap"] == 0.2 and pair[0]["stressAdd"] == pair[1]["stressAdd"] == 3.0 and pair[0]["dy"] == pair[1]["dy"] == 2.0 and pair[0]["taxIsa"] is True and pair[1]["taxIsa"] is True and pair[0]["weights"] != pair[1]["weights"] and pair[0]["mode"] == "pure_weight", pair)
        cc_pure = page.inner_text("#compare-conds")
        check("pc.pr1.pure_mode_compare_table", page.locator("#compare-conds .cond-same").count() == 9 and page.locator("#compare-conds .cond-diff").count() == 2 and "순수 비중 비교" in page.inner_text("#compare-mode-bar") and "DSR 한도 (공통)" in cc_pure and "+3.00%p" in cc_pure and "20%" in cc_pure, cc_pure[:160])
        check("pc.pr1.pure_mode_reasons_card", "순수 비중 비교" in page.inner_text("#assumptions") and ("비중만" in page.inner_text("#compare-line")) and "순수 비중 비교" in page.inner_text("#assumption-strip"))
        check("pc.pr1.pure_mode_url", "cm=pure_weight" in page.url, page.url)
        check("pc.pr1.pure_mode_other", abs(pure_ai["netWorth"] - pure_div["netWorth"]) > 1000 and abs(cp_["nw"] - exp["netWorth"]) > 1e6, [pure_ai["netWorth"], pure_div["netWorth"]])
        page.locator("#compare-conds").scroll_into_view_if_needed()
        page.wait_for_timeout(120)
        shot(page, "pr1_fix_desktop.png")
        page.locator("#trade-map").scroll_into_view_if_needed()
        page.wait_for_timeout(120)
        shot(page, "pr1_fix_desktop_trade.png")
        page.click(".seg-btn[data-compare-mode='strategy']")
        page.wait_for_timeout(120)
        check("pc.pr1.back_to_strategy", abs(cur(page)["nw"] - exp["netWorth"]) < 1 and page.locator("#compare-conds .cond-same").count() == 5 and page.locator("#compare-conds .cond-diff").count() == 6 and "cm=strategy" in page.url, page.url)
        page.locator("#sim").scroll_into_view_if_needed()
        page.wait_for_timeout(150)
        shot(page, "02_sim_bronze.png")

        d_before = page.get_attribute("#chart path:nth-of-type(3)", "d") if page.locator("#chart path").count() >= 3 else ""
        y_before = c0["yearlies"]

        # ---- C. 1탭 전환: 동 → 은 → 금
        page.click(".qs-btn[data-spoon='silver']")
        page.wait_for_timeout(80)
        exp_s = simulate(P, "silver", "flat", "ai")
        cs = cur(page)
        check("pc.spoon.silver", abs(cs["nw"] - exp_s["netWorth"]) < 1 and nw_text(page) == won(exp_s["netWorth"]), nw_text(page))
        check("pc.spoon.silver_income_slider", page.input_value("#income") == "3500000" and "350만 원" in page.inner_text("#income-out"), page.inner_text("#income-out"))
        page.click(".qs-btn[data-spoon='gold']")
        page.wait_for_timeout(80)
        exp_g = simulate(P, "gold", "flat", "ai")
        cg = cur(page)
        check("pc.spoon.gold", abs(cg["nw"] - exp_g["netWorth"]) < 1 and nw_text(page) == won(exp_g["netWorth"]), nw_text(page))
        check("pc.spoon.gold_class", "금수저" in page.inner_text("#class-move"))
        page.locator("#sim").scroll_into_view_if_needed()
        page.wait_for_timeout(120)
        shot(page, "03_sim_gold_compare.png")
        page.click(".qs-btn[data-spoon='bronze']")
        page.wait_for_timeout(80)
        check("pc.spoon.back_bronze", abs(cur(page)["nw"] - exp["netWorth"]) < 1)

        # ---- D. 금리 시나리오
        page.click(".seg-btn[data-scenario='up']")
        page.wait_for_timeout(80)
        exp_up = simulate(P, "bronze", "up", "ai")
        cu = cur(page)
        check("pc.scenario.up", abs(cu["nw"] - exp_up["netWorth"]) < 1 and nw_text(page) == won(exp_up["netWorth"]), nw_text(page))
        check("pc.scenario.up_payratio", "42.2" in page.inner_text("#result-root"), "42.2%")
        page.click(".seg-btn[data-scenario='down']")
        page.wait_for_timeout(80)
        exp_dn = simulate(P, "bronze", "down", "ai")
        check("pc.scenario.down", abs(cur(page)["nw"] - exp_dn["netWorth"]) < 1, nw_text(page))
        d_after = page.get_attribute("#chart path:nth-of-type(3)", "d")
        check("pc.chart.changes_with_scenario", bool(d_after) and d_after != d_before)
        check("pc.chart.data_changes", cur(page)["yearlies"] != y_before)
        page.click(".seg-btn[data-scenario='flat']")
        page.wait_for_timeout(80)

        # ---- E. 전략 전환
        page.click(".seg-btn[data-strategy='div']")
        page.wait_for_timeout(80)
        exp_div = simulate(P, "bronze", "flat", "div")
        cd = cur(page)
        check("pc.strategy.div", abs(cd["nw"] - exp_div["netWorth"]) < 1 and nw_text(page) == won(exp_div["netWorth"]), nw_text(page))
        check("pc.strategy.div_weights", page.input_value("#w-house") == "40" and page.input_value("#w-stock") == "35" and page.input_value("#w-deposit") == "25",
              [page.input_value("#w-house"), page.input_value("#w-stock"), page.input_value("#w-deposit")])
        check("pc.strategy.div_reason", "DSR 20%" in page.inner_text("#reasons") and "ISA" in page.inner_text("#reasons"))
        check("pc.strategy.div_no_cashzero", "현금고갈" not in page.inner_text("#reasons") or cur(page)["cashZero"] is None)
        page.click(".seg-btn[data-strategy='ai']")
        page.wait_for_timeout(80)
        check("pc.strategy.back_ai", abs(cur(page)["nw"] - exp["netWorth"]) < 1)

        # ---- F. 소득·생활비
        set_range(page, "#income", 4000000)
        page.wait_for_timeout(80)
        exp_i = simulate(P, "bronze", "flat", "ai", income=4000000)
        check("pc.income.changes", abs(cur(page)["nw"] - exp_i["netWorth"]) < 1, {"js": cur(page)["nw"], "py": exp_i["netWorth"]})
        check("pc.income.output", "400만 원" in page.inner_text("#income-out"))
        set_range(page, "#living", 1500000)
        page.wait_for_timeout(80)
        exp_l = simulate(P, "bronze", "flat", "ai", income=4000000, living=1500000)
        check("pc.living.changes", abs(cur(page)["nw"] - exp_l["netWorth"]) < 1, nw_text(page))
        set_range(page, "#income", 2600000)
        set_range(page, "#living", 2000000)
        page.wait_for_timeout(80)

        # ---- G. 비중 슬라이더 (자동 합계 100%)
        set_range(page, "#w-house", 50)
        page.wait_for_timeout(80)
        ws = [int(page.input_value("#w-house")), int(page.input_value("#w-stock")), int(page.input_value("#w-deposit"))]
        check("pc.weights.sum_100", sum(ws) == 100 and ws[0] == 50, ws)
        exp_w = simulate(P, "bronze", "flat", "ai", weights={"house": ws[0], "stock": ws[1], "deposit": ws[2]})
        check("pc.weights.changes", abs(cur(page)["nw"] - exp_w["netWorth"]) < 1, {"js": cur(page)["nw"], "py": exp_w["netWorth"]})
        check("pc.weights.sum_text", "합계 100%" in page.inner_text("#w-sum"), page.inner_text("#w-sum"))
        # 실제 포인터로 슬라이더 조작 (키보드)
        page.focus("#w-deposit")
        before_dep = page.input_value("#w-deposit")
        for _ in range(3):
            page.keyboard.press("ArrowRight")
        page.wait_for_timeout(80)
        ws2 = [int(page.input_value("#w-house")), int(page.input_value("#w-stock")), int(page.input_value("#w-deposit"))]
        check("pc.weights.keyboard", sum(ws2) == 100 and str(ws2[2]) != before_dep, ws2)
        page.click(".seg-btn[data-strategy='div']")
        page.click(".seg-btn[data-strategy='ai']")
        page.wait_for_timeout(60)

        # ---- H. 세금 옵션
        nw_tax_on = cur(page)["nw"]
        page.uncheck("#tax-on")
        page.wait_for_timeout(80)
        c_notax = cur(page)
        exp_nt = simulate(P, "bronze", "flat", "ai", tax_on=False)
        check("pc.tax.toggle", abs(c_notax["nw"] - exp_nt["netWorth"]) < 1 and c_notax["nw"] != nw_tax_on, {"on": nw_tax_on, "off": c_notax["nw"]})
        check("pc.tax.zero_text", "0만 원" in page.inner_text("#result-root"))
        page.check("#tax-on")
        page.wait_for_timeout(80)
        check("pc.tax.toggle_back", abs(cur(page)["nw"] - exp["netWorth"]) < 1)

        # ---- I. 모델 동등성: 3 수저 × 3 시나리오 × 2 전략 = 18
        grid = page.evaluate("""() => {
            const P = window.SPOON_DATA.params, M = window.SpoonModel, out = [];
            for (const sp of ['bronze','silver','gold']) for (const sc of ['down','flat','up']) for (const st of ['ai','div']) {
                const r = M.simulate(P, {spoon: sp, scenario: sc, strategy: st});
                out.push({spoon: sp, scen: sc, strat: st, nw: r.netWorth, tax: r.taxTotal, interest: r.interestTotal,
                          cashZero: r.cashZeroYear, forced: r.forcedSaleYear, cls: r.finalClass});
            }
            return out;
        }""")
        mism = []
        for row in grid:
            py = simulate(P, row["spoon"], row["scen"], row["strat"])
            if abs(row["nw"] - py["netWorth"]) > 1 or abs(row["tax"] - py["taxTotal"]) > 1 or row["cashZero"] != py["cashZeroYear"] or row["forced"] != py["forcedSaleYear"]:
                mism.append((row, py["netWorth"], py["cashZeroYear"], py["forcedSaleYear"]))
        check("pc.model.js_eq_py_18", len(grid) == 18 and not mism, mism[:3])
        report["data"]["grid"] = grid

        # ---- J. 조건 링크 · URL 상태
        page.click(".qs-btn[data-spoon='silver']")
        page.click(".seg-btn[data-scenario='up']")
        page.wait_for_timeout(80)
        url_now = page.url
        check("pc.url.state", "spoon=silver" in url_now and "scen=up" in url_now and "strat=ai" in url_now, url_now)
        page.click("#btn-share")
        page.wait_for_timeout(150)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        check("pc.share.clipboard", clip == url_now and "spoon=silver" in clip, clip)
        check("pc.share.status", "복사" in page.inner_text("#act-status"), page.inner_text("#act-status"))
        # 새 페이지에서 공유 URL 열기 → 같은 결과
        page2 = ctx.new_page()
        page2.goto(clip, wait_until="networkidle")
        page2.wait_for_timeout(100)
        check("pc.share.url_restores", abs(cur(page2)["nw"] - simulate(P, "silver", "up", "ai")["netWorth"]) < 1 and page2.input_value("#w-house") == "70")
        page2.close()

        # ---- K. 체크리스트 복사
        page.click("#btn-checklist")
        page.wait_for_timeout(150)
        chk = page.evaluate("() => navigator.clipboard.readText()")
        check("pc.checklist.copy", all(s in chk for s in ("DSR", "취득세", "비상금", "양도세", "투자 권유 아님")), chk[:120])
        report["data"]["checklist"] = chk

        # ---- L. 결과 카드 PNG (1080×1350)
        try:
            with page.expect_download(timeout=8000) as dl_info:
                page.click("#btn-card")
            dl = dl_info.value
            card_path = os.path.join(OUT, "share_card_sample.png")
            dl.save_as(card_path)
            data = open(card_path, "rb").read()
            dims = png_dims(data)
            check("pc.card.png_1080x1350", dims == (1080, 1350) and len(data) > 30000, {"dims": dims, "size": len(data), "name": dl.suggested_filename})
            report["data"]["card"] = {"name": dl.suggested_filename, "size": len(data), "dims": dims}
            meta = page.evaluate("() => window.__spoonCardMeta || null")
            req_disc = "투자 권유 아님 · 교육용 비교 시뮬레이션 · 수익률/금리는 가정치 · 출처: GenRank.com + 공식 발표"
            check("pc.v11.card_disclaimer_meta", bool(meta) and meta.get("disclaimer") == req_disc, meta)
            with open(os.path.join(OUT, "pr_03_share_card.png"), "wb") as f:
                f.write(data)
            report["screens"].append("pr_03_share_card.png")
            try:
                from PIL import Image
                im = Image.open(card_path)
                im.crop((0, 1220, 1080, 1350)).save(os.path.join(OUT, "pr_03_share_card_footer.png"))
                report["screens"].append("pr_03_share_card_footer.png")
                # 면책 영역에 잉크(굵은 벽돌색) 픽셀이 실제로 찍혔는지 확인
                raw = im.convert("RGB").crop((60, 1270, 1020, 1315)).tobytes()
                dark = sum(1 for i in range(0, len(raw), 3) if raw[i] < 200 and (raw[i] - raw[i + 2]) > 40)
                check("pc.v11.card_disclaimer_pixels", dark > 1500, dark)
            except Exception as e:  # noqa
                check("pc.v11.card_disclaimer_pixels", False, str(e)[:160])
        except Exception as e:  # noqa
            check("pc.card.png_1080x1350", False, str(e)[:200])

        # ---- M. 상태 배너 (?sim_state=)
        page.goto(base + "/index.html?sim_state=error", wait_until="networkidle")
        page.wait_for_timeout(120)
        b = page.inner_text("#banner")
        check("pc.state.error_banner", "데이터 오류" in b and page.locator("#btn-retry").is_visible(), b[:80])
        check("pc.state.error_block", "계산할 수 없습니다" in page.inner_text("#result-root"))
        shot(page, "09_state_error.png")
        page.click("#btn-retry")
        page.wait_for_timeout(200)
        check("pc.state.retry_ok", "sim_state" not in page.url and abs(cur(page)["nw"] - exp["netWorth"]) < 1, page.url)

        page.goto(base + "/index.html?sim_state=empty", wait_until="networkidle")
        page.wait_for_timeout(120)
        check("pc.state.empty_banner", "빈 결과" in page.inner_text("#banner"), page.inner_text("#banner")[:80])
        check("pc.state.empty_result", abs(cur(page)["nw"] - exp["netWorth"]) < 1, nw_text(page))

        page.goto(base + "/index.html?sim_state=slow", wait_until="networkidle")
        page.wait_for_timeout(120)
        slow_txt = page.inner_text("#banner")
        skel = page.inner_text("#result-root")
        check("pc.state.slow_banner", "느린 응답" in slow_txt and "불러오는 중" in skel, slow_txt[:60])
        page.wait_for_timeout(1700)
        check("pc.state.slow_resolves", "느린 응답" not in page.inner_text("#banner") and abs(cur(page)["nw"] - exp["netWorth"]) < 1, nw_text(page))

        # ---- N. 정적 SEO 페이지 · sitemap · robots · 내부 링크
        page.goto(base + "/index.html", wait_until="networkidle")
        home_ld = page.evaluate("""() => document.querySelector('script[type="application/ld+json"]').textContent.length""")
        # sitemap
        st_sm, sm = http_get(base + "/sitemap.xml") if base.startswith("http") else (0, b"")
        locs = re.findall(rb"<loc>(.*?)</loc>", sm)
        check("pc.seo.sitemap", st_sm == 200 and len(locs) == 23, {"status": st_sm, "urls": len(locs)})
        st_rb, rb = http_get(base + "/robots.txt")
        rst = rb.decode("utf-8", "ignore")
        check("pc.seo.robots", st_rb == 200 and "Allow: /" in rst and "Sitemap:" in rst and "Disallow: /\n" not in rst, rst.replace("\n", " | ")[:120])
        # 페이지별 고유 메타
        sub_paths = ["spoon/bronze/", "spoon/silver/", "spoon/gold/", "scenario/down/", "scenario/flat/", "scenario/up/",
                     "category/places-realestate/", "category/services-financial-banks/", "category/places-cafes/"]
        seen_titles, seen_desc, seen_og = set(), set(), set()
        sub_ok = True
        for pth in sub_paths:
            resp = page.goto(base + "/" + pth, wait_until="networkidle")
            if resp is None or resp.status != 200:
                sub_ok = False
                break
            t = page.title(); d = page.get_attribute('meta[name="description"]', "content") or ""
            og = page.get_attribute('meta[property="og:image"]', "content") or ""
            hh = page.inner_text("h1")
            cn = page.get_attribute('link[rel="canonical"]', "href") or ""
            ldtxt = page.locator('script[type="application/ld+json"]').first.text_content()
            if not (t and d and og and hh and cn.endswith(pth) and len(ldtxt) > 100 and pth.rstrip("/") in cn):
                sub_ok = False
                print("   sub fail:", pth, t[:40], cn, len(ldtxt))
            seen_titles.add(t); seen_desc.add(d); seen_og.add(og)
        check("pc.seo.subpages_meta", sub_ok)
        check("pc.seo.unique_titles_desc_og", len(seen_titles) == len(sub_paths) and len(seen_desc) == len(sub_paths) and len(seen_og) == len(sub_paths),
              {"titles": len(seen_titles), "desc": len(seen_desc), "og": len(seen_og)})
        # 카테고리 페이지 스크린샷 (대표)
        page.goto(base + "/category/places-realestate/", wait_until="networkidle")
        page.wait_for_timeout(100)
        shot(page, "05_category_seo.png")
        check("pc.category.genrank_link", page.locator('a[href*="genrank.com/ko-kr/c/places-realestate"]').count() >= 1 and "세종시" in page.inner_text("h1"))
        check("pc.category.rank10", page.locator(".rank-list li").count() == 10)
        check("pc.category.questions", page.locator(".q-list li").count() == 6)
        # 수저·시나리오 페이지 스크린샷
        page.goto(base + "/spoon/gold/", wait_until="networkidle")
        page.wait_for_timeout(100)
        shot(page, "06_spoon_gold.png")
        check("pc.spoon_page.h1", "금수저" in page.inner_text("h1") and "금수저" in page.inner_text(".kpi-row"))
        page.goto(base + "/scenario/up/", wait_until="networkidle")
        page.wait_for_timeout(100)
        shot(page, "07_scenario_up.png")
        check("pc.scenario_page.h1", "4.50%" in page.inner_text("h1"))
        # 모든 sitemap URL 200
        bad = []
        for loc in locs:
            u = loc.decode("utf-8")
            if u.startswith(base):
                path = u[len(base):]
            else:
                path = urllib.parse.urlparse(u).path
                if path.startswith("/spoon-simulator"):
                    path = path[len("/spoon-simulator"):]
            if not path.endswith("/") and not path.endswith(".html"):
                path += "/"
            try:
                stx, _ = http_get(base + "/" + path.lstrip("/")) if path != "/" else http_get(base + "/index.html")
                if stx != 200:
                    bad.append((path, stx))
            except Exception as e:
                bad.append((path, str(e)[:60]))
        check("pc.seo.all_sitemap_200", not bad, bad[:4])
        # 404
        st404, body404 = http_get(base + "/404.html")
        check("pc.seo.404", st404 == 200 and "404" in body404.decode("utf-8", "ignore"))
        # 내부 링크 크롤 (홈)
        page.goto(base + "/index.html", wait_until="networkidle")
        hrefs = page.evaluate("""() => Array.from(document.querySelectorAll('a[href]')).map(a => a.getAttribute('href'))""")
        internal = sorted(set(h for h in hrefs if h and not h.startswith("http") and not h.startswith("#") and not h.startswith("mailto")))
        badl = []
        for h in internal:
            target = urllib.parse.urljoin(base + "/index.html", h.split("#")[0])
            try:
                stx, _ = http_get(target)
                if stx != 200:
                    badl.append((h, stx))
            except Exception as e:
                badl.append((h, str(e)[:50]))
        check("pc.links.internal_ok", not badl and len(internal) >= 8, {"count": len(internal), "bad": badl[:4]})
        report["data"]["internal_links"] = len(internal)
        ctx.close()

        # ------------------------------------------------------------ 모바일 390×844
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                   is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
        mp = mctx.new_page()
        mp.on("console", lambda m: report["console"].append({"tag": "m", "type": m.type, "text": m.text[:300]}) if m.type == "error" else None)
        mp.on("pageerror", lambda e: report["pageerrors"].append({"tag": "m", "text": str(e)[:400]}))
        mp.on("requestfailed", lambda r: report["failed_requests"].append({"tag": "m", "url": r.url[:200], "failure": str(r.failure)[:200]}))
        mp.on("response", lambda r: report["failed_requests"].append({"tag": "m", "url": r.url[:200], "status": r.status}) if r.status >= 400 else None)
        mp.goto(base + "/index.html", wait_until="networkidle")
        mp.wait_for_timeout(150)
        o0 = overflow(mp)
        check("m.overflow.0px_top", o0["x"] <= 0, o0)
        shot(mp, "04_mobile.png")
        # 전체 페이지를 훑으며 가로 넘침 확인
        max_x = 0
        sh = mp.evaluate("document.documentElement.scrollHeight")
        for y in range(0, sh, 600):
            mp.evaluate("(y) => window.scrollTo(0, y)", y)
            mp.wait_for_timeout(30)
            max_x = max(max_x, overflow(mp)["x"])
        check("m.overflow.0px_all", max_x <= 0, {"max_x": max_x, "height": sh})
        # v2: 기본 게임 모드 → 계산기 모드로 전환해 v1 모바일 검증 계속
        mp.tap("#btn-calc-mode")
        mp.wait_for_timeout(200)
        check("m.v2_calc_mode", mp.locator("#calc").is_visible(), mp.url)
        mp.evaluate("() => window.scrollTo(0, document.querySelector('#sim').offsetTop - 20)")
        mp.wait_for_timeout(60)
        shot(mp, "04b_mobile_sim.png")
        # 탭 조작
        mp.tap(".qs-btn[data-spoon='gold']")
        mp.wait_for_timeout(100)
        check("m.tap.spoon_gold", abs(cur(mp)["nw"] - simulate(P, "gold", "flat", "ai")["netWorth"]) < 1, nw_text(mp))
        mp.tap(".seg-btn[data-scenario='up']")
        mp.wait_for_timeout(100)
        check("m.tap.scenario_up", abs(cur(mp)["nw"] - simulate(P, "gold", "up", "ai")["netWorth"]) < 1, nw_text(mp))
        mp.tap(".seg-btn[data-strategy='div']")
        mp.wait_for_timeout(100)
        check("m.tap.strategy_div", abs(cur(mp)["nw"] - simulate(P, "gold", "up", "div")["netWorth"]) < 1, nw_text(mp))
        check("m.overflow.after_taps", overflow(mp)["x"] <= 0, overflow(mp))
        check("m.chart_visible", mp.locator("#chart").is_visible())
        mp.screenshot(path=os.path.join(OUT, "04c_mobile_gold_div.png"), full_page=False)
        report["screens"].append("04c_mobile_gold_div.png")
        # ---- v1.1 모바일 하단 고정 미니 결과 바
        sb = mp.locator("#mobile-sticky").bounding_box() or {}
        check("m.sticky.visible_at_top", mp.locator("#mobile-sticky").is_visible() and sb.get("height", 0) <= 90 and abs((sb.get("y", 0) + sb.get("height", 0)) - 844) <= 2, sb)
        check("m.sticky.within_viewport", mp.evaluate("() => { const r = document.getElementById('mobile-sticky').getBoundingClientRect(); return r.left >= 0 && r.right <= window.innerWidth + 0.5; }"))
        pb = mp.evaluate("parseFloat(getComputedStyle(document.body).paddingBottom) || 0")
        check("m.sticky.body_padding", pb >= 54, pb)
        exp_gud = simulate(P, "gold", "up", "div")
        st1 = mp.inner_text("#mobile-sticky")
        check("m.sticky.values_update", won(exp_gud["netWorth"]) in st1 and "금수저 → 금수저" in st1 and "제자리" in st1 and "AI 1위만 대비" in st1, st1)
        check("m.sticky.no_overflow", overflow(mp)["x"] <= 0, overflow(mp))
        mp.evaluate("() => window.scrollTo(0, 0)")
        mp.wait_for_timeout(100)
        y_before = mp.evaluate("window.scrollY")
        mp.tap("#mobile-sticky")
        mp.wait_for_timeout(800)
        after = mp.evaluate("() => { const r = document.getElementById('result-root').getBoundingClientRect(); return {top: r.top, y: window.scrollY}; }")
        check("m.sticky.tap_scrolls_to_result", after["y"] > y_before + 100 and -10 <= after["top"] <= 150, {"y_before": y_before, "after": after})
        mp.evaluate("() => window.scrollTo(0, document.getElementById('sim').offsetTop - 8)")
        mp.wait_for_timeout(200)
        mp.screenshot(path=os.path.join(OUT, "pr_02_mobile_sticky.png"), full_page=False)
        report["screens"].append("pr_02_mobile_sticky.png")
        # ---- PR #1 보완: 모바일에서 비교 방식 토글 · 대체 매핑 표 · 가로 넘침 0px
        mp.evaluate("() => window.scrollTo(0, 0)")
        mp.wait_for_timeout(80)
        mp.tap(".seg-btn[data-compare-mode='pure_weight']")
        mp.wait_for_timeout(150)
        check("m.pr1.pure_mode", mp.evaluate("() => window.__spoonLast.cur.input.compareMode") == "pure_weight" and abs(cur(mp)["nw"] - simulate(P, "gold", "up", "div", compare_mode="pure_weight")["netWorth"]) < 1, nw_text(mp))
        max_x2 = 0
        sh2 = mp.evaluate("document.documentElement.scrollHeight")
        for y in range(0, sh2, 600):
            mp.evaluate("(y) => window.scrollTo(0, y)", y)
            mp.wait_for_timeout(25)
            max_x2 = max(max_x2, overflow(mp)["x"])
        check("m.pr1.overflow_pure_mode", max_x2 <= 0, {"max_x": max_x2, "height": sh2})
        mp.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; const el = document.getElementById('compare-conds'); const y = el.getBoundingClientRect().top + window.scrollY - 12; window.scrollTo(0, y); }")
        mp.wait_for_timeout(150)
        mp.screenshot(path=os.path.join(OUT, "pr1_fix_mobile.png"), full_page=False)
        report["screens"].append("pr1_fix_mobile.png")
        mp.evaluate("() => { const el = document.getElementById('trade-map'); const y = el.getBoundingClientRect().top + window.scrollY - 12; window.scrollTo(0, y); }")
        mp.wait_for_timeout(150)
        check("m.pr1.trade_map_visible", mp.locator("#trade-map tbody tr").count() == 3 and "KB금융(105560)" in mp.inner_text("#trade-map"), mp.inner_text("#trade-map")[:100])
        mp.screenshot(path=os.path.join(OUT, "pr1_fix_mobile_trade.png"), full_page=False)
        report["screens"].append("pr1_fix_mobile_trade.png")
        mp.tap(".seg-btn[data-compare-mode='strategy']")
        mp.wait_for_timeout(100)
        # 모바일에서도 SEO 페이지 넘침 없음
        mp.goto(base + "/category/places-realestate/", wait_until="networkidle")
        check("m.category_overflow", overflow(mp)["x"] <= 0, overflow(mp))
        mctx.close()
        browser.close()

    if srv:
        srv.shutdown()

    report["summary"] = {
        "asserts": len(report["asserts"]),
        "failed": [a for a in report["asserts"] if not a["ok"]],
        "console_errors": len(report["console"]),
        "pageerrors": len(report["pageerrors"]),
        "failed_requests": len(report["failed_requests"]),
        "screens": report["screens"],
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    ok = (not report["summary"]["failed"]) and len(report["console"]) == 0 and len(report["pageerrors"]) == 0 and len(report["failed_requests"]) == 0
    print("asserts: %d, failed: %d, console: %d, pageerrors: %d, failed_requests: %d" % (
        report["summary"]["asserts"], len(report["summary"]["failed"]), len(report["console"]), len(report["pageerrors"]), len(report["failed_requests"])))
    for a in report["summary"]["failed"]:
        print("  FAIL:", a["name"], a["detail"])
    for c in report["console"][:10]:
        print("  CONSOLE:", c)
    for c in report["pageerrors"][:10]:
        print("  PAGEERROR:", c)
    for c in report["failed_requests"][:10]:
        print("  REQFAIL:", c)
    print("report:", REPORT_PATH)
    print("RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
