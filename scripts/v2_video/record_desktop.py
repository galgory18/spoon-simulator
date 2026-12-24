#!/usr/bin/env python3
"""Record live desktop session of https://galgory18.github.io/spoon-simulator/ via CDP screencast.

Viewport 1920x1080, deviceScaleFactor 1, CSS zoom 1.3 on <html> so the 1440-wide editorial layout
fills the 1080p frame natively (screencast captures at CSS pixels = 1920x1080, 30fps).
Actions are scheduled on a monotonic timeline (t0 = screencast start) so that video time maps 1:1
to recording time in the compositor.
"""
import base64
import json
import math
import os
import shutil
import time

from playwright.sync_api import sync_playwright

URL = "https://galgory18.github.io/spoon-simulator/"
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "desktop")
FRAMES = os.path.join(OUT, "frames")
ZOOM = 1.3

# ---------------- timeline (seconds) ----------------
T_SCROLL_S2 = 8.0
D_SCROLL_S2 = 1.6

T_CLICK_DIV = 12.4
T_CLICK_AI = 15.8

T_CLICK_UP = 21.2
T_CLICK_DOWN = 26.3
T_CLICK_FLAT = 30.8

T_SCROLL_TABLE_1 = 32.0
D_SCROLL_TABLE_1 = 1.1
T_SCROLL_BACK_1 = 35.2
D_SCROLL_BACK_1 = 1.0
T_CLICK_PURE = 36.6
T_SCROLL_TABLE_2 = 38.4
D_SCROLL_TABLE_2 = 0.9
T_SCROLL_BACK_2 = 40.7
D_SCROLL_BACK_2 = 0.8
T_CLICK_OFF = 41.6
T_SCROLL_TOP = 42.5
D_SCROLL_TOP = 1.0
T_SCROLL_TRADE = 45.8
D_SCROLL_TRADE = 1.4
T_END = 54.0


def main():
    if os.path.isdir(FRAMES):
        shutil.rmtree(FRAMES)
    os.makedirs(FRAMES, exist_ok=True)

    frames = []
    events = []
    state = {"t0": None, "cdp": None}

    def on_frame(params):
        if state["t0"] is None:
            return
        idx = len(frames)
        ts = time.monotonic() - state["t0"]
        path = os.path.join(FRAMES, f"f_{idx:05d}.jpg")
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(params["data"]))
        meta = params.get("metadata", {})
        frames.append({"i": idx, "ts": round(ts, 4), "scrollY": round(meta.get("scrollOffsetY", 0), 1)})
        state["cdp"].send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            device_scale_factor=1,
            locale="ko-KR",
        )
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.on("Page.screencastFrame", on_frame)
        state["cdp"] = cdp

        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(400)
        page.evaluate(f"document.documentElement.style.zoom = '{ZOOM}'")
        page.wait_for_timeout(250)
        page.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)

        checks = page.evaluate(
            """() => {
            const bb = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top + window.scrollY), Math.round(r.width), Math.round(r.height)]; };
            return {
            title: document.title,
            sub: document.querySelector('#data-sub').innerText,
            has202652: document.body.innerText.includes('2026-52'),
            nw: document.querySelector('#nw-big').innerText,
            scrollHeight: document.documentElement.scrollHeight,
            dpr: devicePixelRatio, w: innerWidth, h: innerHeight,
            statusbar: bb('.statusbar'), h1: bb('h1'), sourceBanner: bb('#source-banner'),
            quickstart: bb('.quickstart'), stratDiv: bb("[data-strategy='div']"),
            comparePure: bb("[data-compare-mode='pure_weight']"), scenUp: bb("[data-scenario='up']"),
            nwBig: bb('#nw-big'), compareLine: bb('#compare-line'), chart: bb('.chart-wrap'),
            compareConds: bb('#compare-conds'), tradeMap: bb('#trade-map'), btnCard: bb('#btn-card'),
            imgSrcs: Array.from(document.images).map(i => i.currentSrc || i.src).filter(Boolean).slice(0, 20),
        }}"""
        )
        print("DOM checks:", json.dumps(checks, ensure_ascii=False), flush=True)
        assert not checks["has202652"], "2026-52 found in live DOM!"

        t0 = time.monotonic()
        state["t0"] = t0
        cdp.send(
            "Page.startScreencast",
            {"format": "jpeg", "quality": 95, "maxWidth": 1920, "maxHeight": 1080, "everyNthFrame": 1},
        )

        def wait_until(t):
            d = (t0 + t) - time.monotonic()
            if d > 0:
                time.sleep(d)

        def log(name, **kw):
            ev = {"name": name, "t": round(time.monotonic() - t0, 3), **kw}
            events.append(ev)
            print("EVENT", ev, flush=True)

        def el_top(sel):
            return page.evaluate(
                "(s) => { const e = document.querySelector(s); return e.getBoundingClientRect().top + window.scrollY; }",
                sel,
            )

        def cur_y():
            return page.evaluate("window.scrollY")

        def scroll_to(y0, y1, t_start, dur):
            n = max(2, int(dur * 30))
            for i in range(1, n + 1):
                k = i / n
                e = 0.5 - 0.5 * math.cos(math.pi * k)
                y = y0 + (y1 - y0) * e
                page.evaluate("(y) => window.scrollTo(0, y)", y)
                wait_until(t_start + dur * i / n)

        def click(sel, label):
            page.locator(sel).first.click()
            page.wait_for_timeout(120)
            info = page.evaluate(
                """() => ({
                nw: document.querySelector('#nw-big').innerText.replace(/\\s+/g,' '),
                over: document.querySelector('#result-root .overline').innerText.replace(/\\s+/g,' '),
                cmp: document.querySelector('#compare-line').innerText.replace(/\\s+/g,' '),
                mode: document.querySelector('#compare-mode-name').innerText,
                same: document.querySelectorAll('#compare-conds .cond-same').length,
                diff: document.querySelectorAll('#compare-conds .cond-diff').length,
                scrollY: Math.round(window.scrollY),
            })"""
            )
            log(label, sel=sel, **info)

        # viewport scroll that shows quickstart (strategy buttons) + big number + chart + scenario buttons
        chart_bottom = page.evaluate(
            "() => { const r = document.querySelector('.chart-wrap').getBoundingClientRect(); return r.bottom + window.scrollY; }"
        )
        Y_LIVE = round(chart_bottom - 935)
        log("layout", chart_bottom=round(chart_bottom, 1), Y_LIVE=Y_LIVE,
            strategy_top=round(el_top("[data-strategy='div']"), 1),
            scen_top=round(el_top("[data-scenario='down']"), 1))

        # ---- S1 0-8s: static hero at scroll 0 ----
        wait_until(T_SCROLL_S2)
        # ---- S2 8-20s ----
        log("scroll_s2", y0=0, y1=Y_LIVE)
        scroll_to(0, Y_LIVE, T_SCROLL_S2, D_SCROLL_S2)
        log("scroll_s2_end", y=round(cur_y(), 1))
        wait_until(T_CLICK_DIV)
        click("[data-strategy='div']", "click_strategy_div")
        wait_until(T_CLICK_AI)
        click("[data-strategy='ai']", "click_strategy_ai")
        # ---- S3 20-32s ----
        wait_until(T_CLICK_UP)
        click("[data-scenario='up']", "click_scenario_up")
        wait_until(T_CLICK_DOWN)
        click("[data-scenario='down']", "click_scenario_down")
        wait_until(T_CLICK_FLAT)
        click("[data-scenario='flat']", "click_scenario_flat")
        # ---- S4 32-42s ----
        wait_until(T_SCROLL_TABLE_1)
        y1 = round(el_top("#compare-conds") - 18)
        log("scroll_table1", y0=round(cur_y(), 1), y1=y1)
        scroll_to(cur_y(), y1, T_SCROLL_TABLE_1, D_SCROLL_TABLE_1)
        log("scroll_table1_end", y=round(cur_y(), 1))
        wait_until(T_SCROLL_BACK_1 - 0.05)
        y_table1 = cur_y()
        log("table_default", y=round(y_table1, 1),
            same=page.locator("#compare-conds .cond-same").count(),
            diff=page.locator("#compare-conds .cond-diff").count())
        scroll_to(y_table1, Y_LIVE, T_SCROLL_BACK_1, D_SCROLL_BACK_1)
        wait_until(T_CLICK_PURE)
        click("[data-compare-mode='pure_weight']", "click_compare_pure")
        wait_until(T_SCROLL_TABLE_2)
        y2 = round(el_top("#compare-conds") - 18)
        log("scroll_table2", y0=round(cur_y(), 1), y1=y2)
        scroll_to(cur_y(), y2, T_SCROLL_TABLE_2, D_SCROLL_TABLE_2)
        wait_until(T_SCROLL_BACK_2 - 0.05)
        y_table2 = cur_y()
        log("table_pure", y=round(y_table2, 1),
            same=page.locator("#compare-conds .cond-same").count(),
            diff=page.locator("#compare-conds .cond-diff").count())
        scroll_to(y_table2, Y_LIVE, T_SCROLL_BACK_2, D_SCROLL_BACK_2)
        wait_until(T_CLICK_OFF)
        click("[data-compare-mode='strategy']", "click_compare_strategy")
        wait_until(T_SCROLL_TOP)
        log("at_ylive_off", y=round(cur_y(), 1))
        # ---- S5 42-54s ----
        scroll_to(cur_y(), 0, T_SCROLL_TOP, D_SCROLL_TOP)
        wait_until(T_SCROLL_TRADE)
        log("at_top", y=round(cur_y(), 1))
        ytr = round(el_top("#trade-map") - 18)
        log("scroll_trade", y0=round(cur_y(), 1), y1=ytr)
        scroll_to(cur_y(), ytr, T_SCROLL_TRADE, D_SCROLL_TRADE)
        wait_until(48.2)
        y = cur_y()
        scroll_to(y, y + 30, 48.2, 3.0)  # subtle drift over the table
        wait_until(T_END)
        cdp.send("Page.stopScreencast")
        time.sleep(0.3)
        browser.close()

    meta = {
        "url": URL,
        "viewport": {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "cssZoom": ZOOM},
        "frames": len(frames),
        "duration": frames[-1]["ts"] if frames else 0,
        "events": events,
        "dom_checks": checks,
        "anchors": {"Y_LIVE": Y_LIVE},
    }
    with open(os.path.join(OUT, "record.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "frames.json"), "w", encoding="utf-8") as fh:
        json.dump(frames, fh)
    print("DONE frames", len(frames), "last ts", meta["duration"], flush=True)


if __name__ == "__main__":
    main()
