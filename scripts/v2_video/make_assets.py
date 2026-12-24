#!/usr/bin/env python3
"""Render overlay assets (caption bars, ending card, mobile base plate, callout) with Chromium."""
import json
import os

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OV = os.path.join(ROOT, "overlay")
os.makedirs(OV, exist_ok=True)

# ---- caption cues: (start, end, chapter, main, sub) ----
CUES = [
    (0.40, 3.50, "01", "수저 시뮬레이터 — THE SPOON REPORT",
     "금·은·동수저로 출발해, AI가 1위로 추천한 동네·기업만 사면 10년 뒤 얼마 남을까?"),
    (3.50, 7.85, "01", "실제 라이브 사이트를 직접 조작하는 시연 화면",
     "GenRank API v2 스냅샷 · 측정 주 2026-12-20 · 생성 2026-12-23 16:00 KST"),
    (7.85, 12.35, "02", "동수저(3,000만 원) · AI 1위만 7,643만 원에서 시작",
     "전략과 금리 시나리오를 바꾸면 차트와 결산표가 즉시 다시 계산됩니다"),
    (12.35, 15.75, "02", "「공식 계산 분산」으로 바꾸면 1억 2,040만 원",
     "AI 1위만(7,643만 원)보다 4,397만 원 더 많습니다"),
    (15.75, 19.90, "02", "다시 「AI 1위만」 — 7,643만 원",
     "입력 조건은 같고 전략 가정만 바꾼 비교 · 차트와 결산이 바로 갱신됩니다"),
    (19.90, 21.15, "03", "기준금리 시나리오를 바꿔 봅니다",
     "하락 2.50% · 보합 3.25% · 상승 4.50% — 10년 평균 가정"),
    (21.15, 26.35, "03", "「상승 4.50%」 — AI 1위만 1,941만 원까지 줄어듭니다",
     "같은 조건 공식 계산 분산 8,341만 원 · 6,400만 원 차이 · 이전보다 −74.6%"),
    (26.35, 30.85, "03", "「하락 2.50%」 — AI 1위만 1억 4,622만 원",
     "공식 계산 분산 1억 5,225만 원 · 동수저는 금리 하락에도 602만 원 뒤입니다"),
    (30.85, 32.00, "03", "다시 「보합 3.25%」 — 7,643만 원",
     "이제 「순수 비중 비교」 토글을 켜 보겠습니다"),
    (32.00, 33.25, "04", "비교 조건 표 — 무엇이 같고 무엇이 다른가",
     "기본은 「전략 차이 비교」(OFF) — 11개 항목 중 동일 5 · 다름 6"),
    (33.25, 35.15, "04", "「전략 차이 비교」(OFF) — 동일 5 · 다름 6",
     "DSR 한도·스트레스 DSR·수익률·배당·과세까지 모두 다릅니다"),
    (35.15, 36.55, "04", "「순수 비중 비교」 토글 ON — 왼쪽 사이드바에서 선택",
     "DSR 20%·스트레스 DSR·배당 2.0%·과세 ISA를 두 전략에 똑같이 적용"),
    (36.55, 38.35, "04", "ON 「순수 비중 비교」 — AI 1위만 1억 2,435만 원",
     "비중만 바꾼 비교에서는 AI 1위만이 공식 계산 분산(1억 2,040만 원)보다 395.4만 원 앞섭니다"),
    (38.35, 40.90, "04", "동일 9 · 다름 2 — 투자 비중과 대상 자산 수익률만 다릅니다",
     "DSR 한도 20%·스트레스 DSR +3.00%p·배당 2.0%·과세 ISA를 똑같이 적용한 비교 조건 표"),
    (40.90, 42.40, "04", "토글 OFF 「전략 차이 비교」 — 7,643만 원 · 동일 5 · 다름 6",
     "ON/OFF에 따라 비교 조건 표와 결산이 함께 바뀝니다"),
    (42.40, 45.90, "05", "GenRank API v2 실호출 스냅샷 · 측정 주 2026-12-20 · API 호출 34회",
     "실시간 API 호출 아님 — 주간 워크플로가 받아 빌드한 정적 스냅샷"),
    (45.90, 50.30, "05", "GenRank API v2 실호출 스냅샷 · 측정 주 2026-12-20 · API 호출 34회",
     "KB국민은행(비상장) → KB금융(105560) 또는 국내 금융 ETF · 컴포즈커피 → 국내 소비재/외식 ETF"),
    (50.30, 54.00, "05", "GenRank API v2 실호출 스냅샷 · 측정 주 2026-12-20 · API 호출 34회",
     "교육용 대체 매핑 규칙 — 매수 추천 아님 · 종목 추천이나 수익률 예측이 아닙니다"),
    (54.00, 58.40, "06", "모바일 390×844 — 스크롤 중에도 따라오는 하단 고정 결과 바",
     "10년 뒤 순자산 7,643만 원 · 동수저 → 동수저 · 공식 계산 분산 대비 −4,397만 원"),
    (58.40, 63.00, "06", "「결과 카드 저장」으로 실제 생성되는 1080×1350 공유 카드",
     "방금 화면의 조건 그대로 만든 결과 카드 PNG — 수저시뮬레이터_동수저_AI1위만_flat.png"),
]
with open(os.path.join(ROOT, "cues.json"), "w", encoding="utf-8") as fh:
    json.dump(CUES, fh, ensure_ascii=False, indent=1)

FONT_SANS = '"Noto Sans CJK KR", "Noto Sans KR", sans-serif'
FONT_SERIF = '"Noto Serif CJK KR", "Noto Serif KR", serif'
FONT_MONO = '"Noto Sans Mono CJK KR", monospace'

BAR_CSS = f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ background: transparent; }}
.bar {{
  width: 1840px; height: 106px; display: flex; align-items: center; gap: 22px;
  padding: 0 30px 0 22px; border-radius: 18px;
  background: rgba(20, 24, 31, 0.95);
  border: 1px solid rgba(213, 206, 191, 0.22);
  box-shadow: 0 10px 30px rgba(20, 24, 31, 0.28);
  font-family: {FONT_SANS}; color: #F7F4EE; overflow: hidden;
}}
.tile {{
  flex: 0 0 64px; width: 64px; height: 64px; border-radius: 10px; background: #B43A2F;
  display: flex; align-items: center; justify-content: center;
  font-family: {FONT_SERIF}; font-weight: 700; font-size: 30px; letter-spacing: -0.02em; color: #F7F4EE;
}}
.texts {{ flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: 3px; }}
.main {{ font-size: 40px; font-weight: 700; line-height: 1.16; letter-spacing: -0.02em; white-space: nowrap; overflow: hidden; }}
.sub {{ font-size: 23px; font-weight: 400; line-height: 1.22; letter-spacing: -0.01em; color: #CFC8BA; white-space: nowrap; overflow: hidden; }}
"""

BAR_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>%s</style></head>
<body><div class="bar" id="bar"><div class="tile" id="tile">01</div>
<div class="texts"><div class="main" id="main"></div><div class="sub" id="sub"></div></div></div>
<script>
window.renderCue = function(num, main, sub) {
  document.getElementById('tile').textContent = num;
  const m = document.getElementById('main'), s = document.getElementById('sub');
  m.textContent = main; s.textContent = sub;
  m.style.fontSize = ''; s.style.fontSize = '';
  let fs = 40; m.style.fontSize = fs + 'px';
  while (m.scrollWidth > m.clientWidth && fs > 20) { fs -= 1; m.style.fontSize = fs + 'px'; }
  let fss = 23; s.style.fontSize = fss + 'px';
  while (s.scrollWidth > s.clientWidth && fss > 14) { fss -= 1; s.style.fontSize = fss + 'px'; }
  return {mainFs: fs, subFs: fss, mainW: m.scrollWidth, clientW: m.clientWidth, subW: s.scrollWidth};
};
</script></body></html>""" % BAR_CSS

ENDING_HTML = f"""<!doctype html><html><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: 1920px; height: 1080px; background: #14181F; overflow: hidden; }}
.wrap {{ position: relative; width: 1920px; height: 1080px; padding: 96px 120px 70px;
  font-family: {FONT_SANS}; color: #F7F4EE; display: flex; flex-direction: column;
  background:
    radial-gradient(1100px 620px at 50% 38%, rgba(180, 58, 47, 0.16), rgba(20, 24, 31, 0) 65%),
    #14181F; }}
.top {{ display: flex; justify-content: space-between; align-items: baseline; }}
.brand {{ font-family: {FONT_SERIF}; font-size: 30px; letter-spacing: 0.16em; font-weight: 700; }}
.brand small {{ font-family: {FONT_SANS}; font-size: 16px; letter-spacing: 0.24em; color: #A29B8C; margin-left: 14px; font-weight: 400; }}
.meta {{ font-size: 18px; letter-spacing: 0.08em; color: #A29B8C; }}
.rule {{ height: 4px; background: #F7F4EE; margin-top: 18px; }}
.rule.thin {{ height: 1px; background: rgba(213,206,191,.35); margin-top: 5px; }}
.center {{ flex: 1 1 auto; display: flex; flex-direction: column; justify-content: center; align-items: flex-start; }}
.kicker {{ font-size: 26px; letter-spacing: 0.22em; color: #D8675B; font-weight: 700; margin-bottom: 22px; }}
.title {{ font-family: {FONT_SERIF}; font-weight: 700; font-size: 128px; line-height: 1.08; letter-spacing: -0.03em; }}
.sub {{ font-size: 34px; line-height: 1.5; color: #CFC8BA; margin-top: 26px; max-width: 1500px; }}
.urlbox {{ margin-top: 54px; display: inline-flex; align-items: center; gap: 18px; border: 3px solid #F7F4EE; border-radius: 18px; padding: 20px 40px; }}
.urldot {{ width: 16px; height: 16px; border-radius: 50%; background: #D8675B; }}
.url {{ font-family: {FONT_MONO}; font-size: 56px; font-weight: 700; letter-spacing: -0.01em; }}
.disc {{ margin-top: 34px; font-size: 30px; font-weight: 700; color: #F7F4EE; }}
.disc2 {{ margin-top: 8px; font-size: 23px; color: #A29B8C; }}
.bottom {{ display: flex; justify-content: space-between; align-items: baseline; margin-top: 26px; padding-top: 18px; border-top: 1px solid rgba(213,206,191,.35); font-size: 20px; color: #A29B8C; }}
</style></head><body><div class="wrap">
  <div class="top"><div class="brand">THE SPOON REPORT<small>수저 리포트</small></div><div class="meta">No. 2026-12-20 · 교육용 비교 시뮬레이션</div></div>
  <div class="rule"></div><div class="rule thin"></div>
  <div class="center">
    <div class="kicker">라이브 데모 · 10년 순자산 비교 시뮬레이터</div>
    <div class="title">수저 시뮬레이터</div>
    <div class="sub">금·은·동수저로 출발해, AI가 1위로 추천한 동네·기업만 사면 10년 뒤 얼마 남을까?</div>
    <div class="urlbox"><div class="urldot"></div><div class="url">galgory18.github.io/spoon-simulator</div></div>
    <div class="disc">교육용 비교 시뮬레이션 · 투자 권유 아님</div>
    <div class="disc2">수익률과 금리는 설명을 위한 가정이며 미래를 예측하지 않습니다.</div>
  </div>
  <div class="bottom"><span>GenRank API v2 스냅샷 · 측정 주 2026-12-20 · API 호출 34회</span><span>브라우저에서 바로 실행 — 설치·회원가입 없음</span></div>
</div></body></html>"""

# geometry for mobile scene
G = {"phoneOut": [391, 44, 414, 868], "screen": [403, 56, 390, 844], "card": [889, 112, 640, 800]}
with open(os.path.join(ROOT, "mobile_geom.json"), "w") as fh:
    json.dump(G, fh)

MOBILE_BASE_HTML = f"""<!doctype html><html><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: 1920px; height: 1080px; overflow: hidden; }}
body {{ position: relative; font-family: {FONT_SANS}; color: #14181F;
  background:
    radial-gradient(1200px 700px at 50% 46%, #FBF9F4 0%, #F7F4EE 55%, #EFEAE0 100%); }}
.rule-top {{ position: absolute; left: 0; top: 0; width: 1920px; height: 6px; background: #14181F; }}
.mast {{ position: absolute; left: 40px; top: 22px; font-family: {FONT_SERIF}; font-size: 22px; letter-spacing: .14em; font-weight: 700; color: #14181F; }}
.mast small {{ font-family: {FONT_SANS}; font-size: 13px; letter-spacing: .18em; color: #6B6558; margin-left: 8px; font-weight: 400; }}
.mast-r {{ position: absolute; right: 40px; top: 26px; font-size: 17px; letter-spacing: .06em; color: #6B6558; }}
.phone {{ position: absolute; left: {G['phoneOut'][0]}px; top: {G['phoneOut'][1]}px; width: {G['phoneOut'][2]}px; height: {G['phoneOut'][3]}px;
  border-radius: 58px; background: #10141A;
  box-shadow: 0 26px 60px rgba(20,24,31,.30), 0 4px 14px rgba(20,24,31,.22), inset 0 0 0 2px #2A2F38, inset 0 0 0 6px #0B0E13; }}
.screen-hole {{ position: absolute; left: {G['screen'][0]}px; top: {G['screen'][1]}px; width: {G['screen'][2]}px; height: {G['screen'][3]}px;
  border-radius: 46px; background: #000; }}
.plabel {{ position: absolute; left: {G['phoneOut'][0]}px; top: 8px; width: {G['phoneOut'][2]}px; text-align: center;
  font-size: 22px; font-weight: 700; letter-spacing: -0.01em; color: #14181F; }}
.plabel b {{ color: #B43A2F; }}
.pnote {{ position: absolute; left: {G['phoneOut'][0]}px; top: 918px; width: {G['phoneOut'][2]}px; text-align: center;
  font-size: 18px; font-weight: 700; color: #B43A2F; letter-spacing: -0.01em; white-space: nowrap; }}
.pnote span {{ color: #343A43; font-weight: 500; }}
.clabel {{ position: absolute; left: {G['card'][0]}px; top: 40px; width: {G['card'][2]}px; text-align: left; }}
.clabel .k {{ font-size: 15px; letter-spacing: .14em; color: #B43A2F; font-weight: 700; }}
.clabel .t {{ font-size: 26px; font-weight: 700; margin-top: 4px; letter-spacing: -0.02em; }}
.cardwrap {{ position: absolute; left: {G['card'][0]}px; top: {G['card'][1]}px; width: {G['card'][2]}px; height: {G['card'][3]}px;
  border-radius: 6px; overflow: hidden; box-shadow: 0 22px 50px rgba(20,24,31,.26), 0 3px 10px rgba(20,24,31,.18);
  border: 1px solid #D5CEBF; background: #F7F4EE; }}
.cardwrap img {{ display: block; width: 100%; height: 100%; }}
.cnote {{ position: absolute; left: {G['card'][0]}px; top: 918px; width: {G['card'][2]}px; text-align: left;
  font-size: 18px; color: #343A43; letter-spacing: -0.01em; }}
.cnote b {{ color: #14181F; }}
.axis {{ position: absolute; left: {G['phoneOut'][0] + G['phoneOut'][2] // 2}px; top: 905px; width: 2px; height: 0; }}
</style></head><body>
<div class="rule-top"></div>
<div class="plabel">모바일 라이브 화면 <b>390×844</b> — 실제 스크롤</div>
<div class="cardwrap"><img src="share_card_generated.png" alt="share card"></div>
<div class="clabel"><div class="k">LIVE-GENERATED SHARE CARD</div><div class="t">「결과 카드 저장」으로 실제 생성된 PNG · 1080×1350</div></div>
<div class="phone"></div>
<div class="screen-hole"></div>
<div class="pnote">▲ 하단 고정 결과 바 <span>— 스크롤해도 따라옵니다</span></div>
<div class="cnote"><b>수저시뮬레이터_동수저_AI1위만_flat.png</b> — 버튼 클릭으로 내려받은 실제 파일</div>
</body></html>"""

CALLOUT_HTML = f"""<!doctype html><html><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: 1920px; height: 1080px; background: transparent; }}
.outline {{ position: absolute; left: {G['screen'][0] + 2}px; top: {G['screen'][1] + 788 + 2}px; width: {G['screen'][2] - 4}px; height: {844 - 788 - 4}px;
  border: 4px solid #B43A2F; border-radius: 10px; box-shadow: 0 0 0 3px rgba(180,58,47,.25); }}
.tag {{ position: absolute; left: 0; top: 0; }}
</style></head><body><div class="outline"></div></body></html>"""


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page = ctx.new_page()

        # --- caption bars ---
        page.set_viewport_size({"width": 1840, "height": 200})
        page.set_content(BAR_HTML)
        page.wait_for_timeout(300)
        for i, (cs, ce, ch, main, sub) in enumerate(CUES):
            info = page.evaluate("([n,m,s]) => window.renderCue(n,m,s)", [ch, main, sub])
            page.wait_for_timeout(30)
            page.locator("#bar").screenshot(path=os.path.join(OV, f"cue_{i:02d}.png"), omit_background=True)
            if info["mainFs"] != 40 or info["subFs"] != 23:
                print(f"cue {i:02d} auto-fit main={info['mainFs']} sub={info['subFs']} client={info['clientW']} mW={info['mainW']} sW={info['subW']}")
        print("caption bars:", len(CUES))

        # --- ending card ---
        page.set_viewport_size({"width": 1920, "height": 1080})
        page.set_content(ENDING_HTML)
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(OV, "ending_1920.png"))
        print("ending saved")

        # --- mobile base plate (needs local share card image) ---
        base_path = os.path.join(OV, "mobile_base.html")
        with open(base_path, "w", encoding="utf-8") as fh:
            fh.write(MOBILE_BASE_HTML)
        # image path relative to html file
        import shutil
        shutil.copyfile(os.path.join(ROOT, "share_card_generated.png"), os.path.join(OV, "share_card_generated.png"))
        page.goto("file://" + base_path, wait_until="load")
        page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(OV, "mobile_base.png"))
        print("mobile base saved")

        # --- callout outline RGBA ---
        page.set_content(CALLOUT_HTML)
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(OV, "mobile_callout.png"), omit_background=True)
        print("callout saved")
        b.close()


if __name__ == "__main__":
    main()
