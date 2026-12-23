#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 — JS ↔ Python 모델 자동 비교.

  python3 tests/verify_js_py.py

assets/js/model.js 를 Chromium(Playwright)에서 실제로 실행해 scripts/spoon_model.py 와
48개 조합(기본 18 + 사용자 조건 12 + 순수 비중 비교 18)의 모든 주요 출력을 비교한다.
각 조합: 순자산·총세금·총이자·월 원리금·초기 대출·매수가·취득세·현금고갈/강제매각 연도·
계급·실질 순자산·배수·CAGR·양도세·스트레스 금리·DSR 한도·10년 차 순자산.
취득세율 구간(5억~10억)도 함께 비교한다.
"""
import os
import sys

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
from spoon_model import load_params, simulate, acquisition_rate  # noqa: E402

P = load_params()

carp = ["bronze", "silver", "gold"]


def grid():
    combos = []
    for sp in carp:
        for sc in ("down", "flat", "up"):
            for st in ("ai", "div"):
                combos.append({"spoon": sp, "scenario": sc, "strategy": st})
    combos += [
        {"spoon": "bronze", "scenario": "flat", "strategy": "ai", "income": 4000000},
        {"spoon": "bronze", "scenario": "flat", "strategy": "ai", "income": 4000000, "living": 1500000},
        {"spoon": "bronze", "scenario": "flat", "strategy": "ai", "income": 8000000},
        {"spoon": "gold", "scenario": "flat", "strategy": "ai", "income": 8000000},
        {"spoon": "gold", "scenario": "flat", "strategy": "ai", "income": 8000000, "living": 4000000},
        {"spoon": "silver", "scenario": "up", "strategy": "div", "weights": {"house": 10, "stock": 10, "deposit": 80}},
        {"spoon": "silver", "scenario": "down", "strategy": "ai", "weights": {"house": 0, "stock": 0, "deposit": 100}},
        {"spoon": "silver", "scenario": "down", "strategy": "ai", "weights": {"house": 100, "stock": 0, "deposit": 0}},
        {"spoon": "bronze", "scenario": "flat", "strategy": "div", "weights": {"house": 34, "stock": 33, "deposit": 33}},
        {"spoon": "bronze", "scenario": "up", "strategy": "ai", "weights": {"house": 0, "stock": 100, "deposit": 0}},
        {"spoon": "silver", "scenario": "flat", "strategy": "ai", "taxOn": False},
        {"spoon": "gold", "scenario": "down", "strategy": "div", "income": 6200000, "living": 3100000,
         "weights": {"house": 55, "stock": 30, "deposit": 15}},
    ]
    # 순수 비중 비교 모드 (compareMode: pure_weight) — 3 수저 × 3 시나리오 × 2 전략 = 18
    for sp in carp:
        for sc in ("down", "flat", "up"):
            for st in ("ai", "div"):
                combos.append({"spoon": sp, "scenario": sc, "strategy": st, "compareMode": "pure_weight"})
    return combos


COMBOS = grid()
PRICES = [500000000, 600000000, 650000000, 700000000, 800000000, 900000000, 1000000000]
FIELDS = ["netWorth", "taxTotal", "interestTotal", "pay0", "loan0", "price0", "acqTax", "realNetWorth",
          "multiple", "cagr", "stressRate", "dsrCap"]
INT_FIELDS = ["cashZeroYear", "forcedSaleYear", "bankruptYear", "finalClass"]


def py_sim(c):
    return simulate(P, c["spoon"], c["scenario"], c["strategy"], income=c.get("income"), living=c.get("living"),
                    weights=c.get("weights"), tax_on=c.get("taxOn", True), compare_mode=c.get("compareMode", "strategy"))


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_content("<!doctype html><html><body></body></html>")
        page.add_script_tag(path=os.path.join(ROOT, "assets", "js", "data.js"))
        page.add_script_tag(path=os.path.join(ROOT, "assets", "js", "model.js"))
        js_out = page.evaluate("""(combos) => {
            const P = window.SPOON_DATA.params, M = window.SpoonModel;
            return combos.map(c => {
                const r = M.simulate(P, c);
                return { netWorth: r.netWorth, taxTotal: r.taxTotal, interestTotal: r.interestTotal, pay0: r.pay0,
                         loan0: r.loan0, price0: r.price0, acqTax: r.acqTax, realNetWorth: r.realNetWorth,
                         multiple: r.multiple, cagr: r.cagr, stressRate: r.params.stressRate, dsrCap: r.params.dsrCap,
                         cashZeroYear: r.cashZeroYear, forcedSaleYear: r.forcedSaleYear, bankruptYear: r.bankruptYear,
                         finalClass: r.finalClass,
                         saleTax: r.final.saleTax, lastYear: r.yearly[r.yearly.length - 1].networth };
            });
        }""", COMBOS)
        js_rates = page.evaluate("""(prices) => {
            const P = window.SPOON_DATA.params, M = window.SpoonModel;
            return prices.map(p => M.acquisitionRate(p, P.tax));
        }""", PRICES)
        browser.close()

    fails = []
    field_count = 0
    for i, (c, js) in enumerate(zip(COMBOS, js_out)):
        py = py_sim(c)
        py_vals = {f: py[f] for f in FIELDS if f not in ("stressRate", "dsrCap")}
        py_vals["stressRate"] = py["params"]["stressRate"]
        py_vals["dsrCap"] = py["params"]["dsrCap"]
        py_vals["saleTax"] = py["final"]["saleTax"]
        py_vals["lastYear"] = py["yearly"][-1]["networth"]
        for f in FIELDS + ["saleTax", "lastYear"]:
            field_count += 1
            if abs(float(js[f]) - float(py_vals[f])) > 0.5:
                fails.append((i, c, f, js[f], py_vals[f]))
        for f in INT_FIELDS:
            field_count += 1
            if js[f] != py[f]:
                fails.append((i, c, f, js[f], py[f]))

    rate_fails = []
    for p, jr in zip(PRICES, js_rates):
        pr = acquisition_rate(p, P["tax"])
        if abs(jr - pr) > 1e-12:
            rate_fails.append((p, jr, pr))

    print("combos: %d · fields compared: %d · mismatches: %d · acq-rate checks: %d (mismatch %d)" % (
        len(COMBOS), field_count, len(fails), len(PRICES), len(rate_fails)))
    for f in (fails + rate_fails)[:12]:
        print("  MISMATCH:", f)
    ok = not fails and not rate_fails
    print("RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
