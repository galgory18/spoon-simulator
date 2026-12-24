#!/usr/bin/env python3
"""Record live mobile (390x844) session via CDP screencast for the phone-mockup scene."""
import base64
import json
import math
import os
import shutil
import time

from playwright.sync_api import sync_playwright

URL = "https://galgory18.github.io/spoon-simulator/"
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "mobile")
FRAMES = os.path.join(OUT, "frames")

T_END = 13.4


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
        with open(os.path.join(FRAMES, f"f_{idx:05d}.jpg"), "wb") as fh:
            fh.write(base64.b64decode(params["data"]))
        meta = params.get("metadata", {})
        frames.append({"i": idx, "ts": round(ts, 4), "scrollY": round(meta.get("scrollOffsetY", 0), 1)})
        state["cdp"].send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            locale="ko-KR",
            user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36",
        )
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.on("Page.screencastFrame", on_frame)
        state["cdp"] = cdp

        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(400)
        page.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)

        checks = page.evaluate(
            """() => {
            const bb = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top + window.scrollY), Math.round(r.width), Math.round(r.height)]; };
            return {
            w: innerWidth, h: innerHeight, dpr: devicePixelRatio,
            scrollHeight: document.documentElement.scrollHeight,
            has202652: document.body.innerText.includes('2026-52'),
            quickstart: bb('.quickstart'), comparePure: bb("[data-compare-mode='pure_weight']"),
            resultRoot: bb('#result-root'), nwBig: bb('#nw-big'), chart: bb('.chart-wrap'),
            compareConds: bb('#compare-conds'), reasons: bb('#reasons'), sticky: bb('#mobile-sticky'),
            stickyText: document.querySelector('#mobile-sticky').innerText.replace(/\\n/g, ' | '),
            stickyVisible: getComputedStyle(document.querySelector('#mobile-sticky')).display,
        }}"""
        )
        print("MOBILE checks:", json.dumps(checks, ensure_ascii=False), flush=True)
        assert not checks["has202652"]

        t0 = time.monotonic()
        state["t0"] = t0
        cdp.send(
            "Page.startScreencast",
            {"format": "jpeg", "quality": 92, "maxWidth": 780, "maxHeight": 1688, "everyNthFrame": 1},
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
                page.evaluate("(y) => window.scrollTo(0, y)", y0 + (y1 - y0) * e)
                wait_until(t_start + dur * i / n)

        tA = round(el_top("#result-root") - 60)   # results head (nw-big at ~120)
        tB = round(el_top(".chart-wrap") - 150)   # chart + ledger
        tC = round(el_top("#reasons") - 90)       # reasons list
        tD = round(el_top("#compare-conds") - 16)  # compare table
        log("anchors", tA=tA, tB=tB, tC=tC, tD=tD)

        wait_until(0.8)
        scroll_to(0, tA, 0.8, 2.8)
        log("landed_A", y=round(cur_y(), 1))
        wait_until(5.8)
        scroll_to(tA, tB, 5.8, 1.2)
        log("landed_B", y=round(cur_y(), 1))
        wait_until(8.4)
        scroll_to(tB, tC, 8.4, 1.2)
        log("landed_C", y=round(cur_y(), 1))
        wait_until(10.6)
        scroll_to(tC, tD, 10.6, 1.3)
        log("landed_D", y=round(cur_y(), 1))
        wait_until(T_END)
        cdp.send("Page.stopScreencast")
        time.sleep(0.3)
        browser.close()

    meta = {
        "url": URL,
        "viewport": {"width": 390, "height": 844, "deviceScaleFactor": 2, "isMobile": True},
        "frames": len(frames),
        "duration": frames[-1]["ts"] if frames else 0,
        "events": events,
        "checks": checks,
        "anchors": {"tA": tA, "tB": tB, "tC": tC, "tD": tD},
    }
    with open(os.path.join(OUT, "record.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "frames.json"), "w", encoding="utf-8") as fh:
        json.dump(frames, fh)
    print("DONE mobile frames", len(frames), "last ts", meta["duration"], flush=True)


if __name__ == "__main__":
    main()
