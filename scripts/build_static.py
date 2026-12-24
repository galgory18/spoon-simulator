#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 — 정적 사이트 생성기.

읽는 것: data/snapshot.json (GenRank 공개 지수), data/model_params.json, data/facts.json
쓰는 것:
  index.html                          홈 + 인터랙티브 시뮬레이터 (기본 상태 1개는 미리 렌더)
  spoon/{bronze,silver,gold}/index.html   수저별 10년 리포트
  category/{key}/index.html           GenRank 지수별 리포트 (16장)
  scenario/{down,flat,up}/index.html  금리 시나리오별 리포트 (3장)
  assets/js/data.js                   브라우저에 넘기는 스냅샷·파라미터·출처
  assets/og/*.png                     1200×630 공유 이미지
  sitemap.xml, robots.txt, 404.html

Run:  python3 scripts/build_static.py [--site-url https://galgory18.github.io/spoon-simulator]
"""
import argparse
import datetime
import html
import json
import math
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from spoon_model import load_params, simulate  # noqa: E402

SNAP_PATH = os.path.join(ROOT, "data", "snapshot.json")
PARAMS_PATH = os.path.join(ROOT, "data", "model_params.json")
FACTS_PATH = os.path.join(ROOT, "data", "facts.json")
INSIGHTS_PATH = os.path.join(ROOT, "data", "insights.json")
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
SITE_NAME = "수저 시뮬레이터"
GENRANK = "https://www.genrank.com"

CLASS_NAMES = {"gold": "금수저", "silver": "은수저", "bronze": "동수저"}
CLASS_KO = {"gold": "금수저", "silver": "은수저", "bronze": "동수저"}
SCEN_KEYS = ["down", "flat", "up"]
STRAT_KEYS = ["ai", "div"]


# --------------------------------------------------------------------------
# 포맷 도우미
# --------------------------------------------------------------------------
def esc(s):
    return html.escape(str(s), quote=True)


def _won_parts(n):
    sign = "−" if n < 0 else ""
    n = abs(n)
    if n < 10000000:
        man = round(n / 10000.0, 1)
        txt = format(man, ",.1f")
        if txt.endswith(".0"):
            txt = txt[:-2]
        return sign + txt, "만 원"
    eok = int(n // 100000000)
    man = int(round((n - eok * 100000000) / 10000.0))
    if man >= 10000:
        eok += 1
        man -= 10000
    if eok > 0 and man > 0:
        return sign + "%s억 %s" % (format(eok, ","), format(man, ",")), "만 원"
    if eok > 0 and man == 0:
        return sign + "%s억" % format(eok, ","), "원"
    return sign + format(man, ","), "만 원"


def won(n):
    m, u = _won_parts(n)
    return m + u


def won_short(v):
    if abs(v) >= 100000000:
        e = v / 100000000.0
        return ("%s억" % (format(int(round(e)), ",") if abs(e - round(e)) < 0.05 else ("%.1f" % e)))
    return "%s만" % format(int(round(v / 10000.0)), ",")


def pct(x, d=1):
    return ("%." + str(d) + "f") % x


def r2(x):
    """소수 둘째 자리까지, 음수는 유니코드 마이너스(−)."""
    return ("%.2f" % x).replace("-", "−")


def spread_sign(x, d=2):
    """'기준금리 + 1.45%p' 처럼 연산자와 절댓값만 돌려준다."""
    return ("+ " if x >= 0 else "− ") + (("%." + str(d) + "f") % abs(x))


def pctp2(x):
    return ("+%.2f%%p" % x)


def nice_ceil(v):
    if v <= 0:
        return 10000000
    exp = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.6, 2, 2.4, 3.2, 4, 4.8, 6, 8, 10):
        if v <= m * exp:
            return m * exp
    return 10 * exp


# --------------------------------------------------------------------------
# 공용 조각
# --------------------------------------------------------------------------
def load_insights():
    if not os.path.exists(INSIGHTS_PATH):
        raise SystemExit("data/insights.json 이 없습니다. 먼저 `python3 scripts/build_insights.py` 를 실행하세요.")
    with open(INSIGHTS_PATH, encoding="utf-8") as f:
        return json.load(f)


def insight_card_html(fact, extra_class=""):
    """insights.json 사실 카드 1장 — 배지·분자/분모·기준일·산출 근거·GenRank 원문 링크."""
    basis = "".join("<li><b>%s</b> %s</li>" % (esc(b["label"]), esc(b["value"])) for b in fact.get("basis", []))
    links = "".join(
        '<a href="%s" target="_blank" rel="noopener">%s ↗</a>' % (esc(lk["url"]), esc(lk["label"]))
        for lk in fact.get("links", [])[:2]
    )
    return """<article class="insight-card %s" data-insight-id="%s">
  <div class="ic-top"><span class="ic-badge">%s</span><span class="ic-badge-label">%s</span></div>
  <h3 class="ic-title">%s</h3>
  <p class="ic-short">%s</p>
  <div class="ic-meta"><span class="ic-asof">기준일 %s</span><span class="ic-denom"><b>분모</b> %s</span></div>
  <details class="ic-more"><summary>산출 근거 %d개 보기</summary><ul class="ic-basis">%s</ul><p class="ic-how">%s</p></details>
  <div class="ic-links">%s</div>
</article>""" % (
        esc(extra_class), esc(fact["id"]), esc(fact["badge"]), esc(fact["badge_label"]),
        esc(fact["title"]), esc(fact["short"]), esc(fact["as_of"]), esc(fact["denominator"]),
        len(fact.get("basis", [])), basis, esc(fact.get("detail", "")), links)


def favicon():
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'>"
           "<rect width='32' height='32' fill='%2314181F'/>"
           "<text x='16' y='23' font-size='19' text-anchor='middle' fill='%23F7F4EE' font-family='serif'>수</text></svg>")
    return "data:image/svg+xml," + svg.replace("<", "%3C").replace(">", "%3E").replace("#", "%23").replace(" ", "%20")


def head(title, desc, canonical, og_image, jsonld, rel):
    og_abs = og_image if og_image.startswith("http") else None
    ld = json.dumps(jsonld, ensure_ascii=False)
    return "\n".join([
        "<!doctype html>",
        '<html lang="ko">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>%s</title>" % esc(title),
        '<meta name="description" content="%s">' % esc(desc),
        '<link rel="canonical" href="%s">' % esc(canonical),
        '<meta name="theme-color" content="#F7F4EE">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="%s">' % SITE_NAME,
        '<meta property="og:locale" content="ko_KR">',
        '<meta property="og:title" content="%s">' % esc(title),
        '<meta property="og:description" content="%s">' % esc(desc),
        '<meta property="og:url" content="%s">' % esc(canonical),
        '<meta property="og:image" content="%s">' % esc(og_abs or og_image),
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content="%s">' % esc(title),
        '<meta name="twitter:description" content="%s">' % esc(desc),
        '<meta name="twitter:image" content="%s">' % esc(og_abs or og_image),
        '<link rel="icon" href="%s">' % favicon(),
        '<link rel="stylesheet" href="%sassets/css/style.css">' % rel,
        '<script type="application/ld+json">%s</script>' % ld,
        "</head>",
    ])


FOOT_DISC = ("투자 권유 아님 · 교육용 비교 시뮬레이션. 수익률·금리는 설명을 위한 가정이며 미래를 예측하지 않습니다. "
             "세금·대출 한도는 간이 계산이므로 실제 계약 전 금융기관·세무 전문가 확인이 필요합니다.")


def site_footer(rel, week, edition):
    return """
<footer class="site">
  <div class="wrap">
    <div class="frow">
      <div><b>THE SPOON REPORT</b> · 수저 시뮬레이터 — GenRank 개발·영상 공모전 2027 개발 트랙 출품작 (GenRank.com과 무관한 별도 제작물)</div>
      <div>데이터 주: %s주 (%s 에디션) · 생성 %s KST</div>
    </div>
    <p class="disc">%s</p>
    <p class="disc">AI 도구 활용: 기획·코드·문안 작성에 생성형 AI 비서 ‘피클’을 사용했습니다. 데이터 출처: GenRank.com 공개 지수 페이지 · 한국은행 · 금융위원회 · 지방세법 · KOSIS·한국부동산원.</p>
    <p><a href="%sindex.html">홈 · 시뮬레이터</a> · <a href="%sspoon/bronze/index.html">동수저 리포트</a> · <a href="%sspoon/gold/index.html">금수저 리포트</a></p>
  </div>
</footer>""" % (esc(week), esc(edition), NOW.strftime("%Y-%m-%d %H:%M"), FOOT_DISC, rel, rel, rel)


def page_masthead(rel, week, edition):
    return """
<header class="masthead">
  <div class="wrap">
    <div class="masthead-row">
      <div class="brand"><a href="%sindex.html" style="text-decoration:none">THE SPOON REPORT</a><small>수저 리포트</small></div>
      <div class="masthead-meta">No. %s · %s · 교육용 비교 시뮬레이션</div>
    </div>
    <div class="rule-double"></div>
  </div>
</header>""" % (rel, esc(week), esc(edition))


# --------------------------------------------------------------------------
# 차트 (SVG) — 홈·수저·시나리오 페이지 공용
# --------------------------------------------------------------------------
def svg_chart(cur, other, cur_strategy, width=720, height=300, show_labels=True):
    W, H = width, height
    L, R, T, B = 58, 16, 16, 30
    n = len(cur["yearly"]) - 1
    vals = [y["networth"] for y in cur["yearly"]] + [y["networth"] for y in other["yearly"]]
    vmax = nice_ceil(max(vals + [1]))
    step = vmax / 4.0

    def X(yr):
        return L + (W - L - R) * (yr / n)

    def Y(v):
        return T + (H - T - B) * (1 - v / vmax)

    cur_col = "#B43A2F" if cur_strategy == "ai" else "#1F6E58"
    oth_col = "#6B6558"
    parts = []
    parts.append('<svg viewBox="0 0 %d %d" role="img" aria-label="10년 순자산 궤적" xmlns="http://www.w3.org/2000/svg">' % (W, H))
    # 그리드
    for i in range(5):
        gv = step * i
        gy = Y(gv)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#D5CEBF" stroke-width="1"/>' % (L, gy, W - R, gy))
        if show_labels:
            anchor = "start"
            parts.append('<text x="%d" y="%.1f" font-size="11" fill="#6B6558" text-anchor="end" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">%s</text>' % (L - 6, gy + 4, esc(won_short(gv))))
    # x축 라벨
    for yr in range(0, n + 1, 2):
        parts.append('<text x="%.1f" y="%d" font-size="11" fill="#6B6558" text-anchor="middle" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">%d</text>' % (X(yr), H - 8, 2026 + yr))
    # 영역 + 선 (other first)
    def path_of(yearly):
        pts = [(X(y["year"]), Y(max(0, y["networth"]))) for y in yearly]
        return "M" + " L".join("%.1f,%.1f" % (x, yy) for x, yy in pts)

    # area under cur
    pts_cur = [(X(y["year"]), Y(max(0, y["networth"]))) for y in cur["yearly"]]
    area = "M%.1f,%.1f L" % (pts_cur[0][0], Y(0)) + " L".join("%.1f,%.1f" % p for p in pts_cur) + " L%.1f,%.1f Z" % (pts_cur[-1][0], Y(0))
    parts.append('<path d="%s" fill="%s" opacity="0.07"/>' % (area, cur_col))
    parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="2" stroke-dasharray="5 4" opacity="0.9"/>' % (path_of(other["yearly"]), oth_col))
    parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>' % (path_of(cur["yearly"]), cur_col))

    # 이벤트 마커
    cz = cur.get("cashZeroYear")
    fs = cur.get("forcedSaleYear")
    if cz:
        yv = cur["yearly"][min(cz, n)]["networth"]
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#B43A2F" stroke-width="1" stroke-dasharray="2 3" opacity="0.55"/>' % (X(cz), Y(max(0, yv)), X(cz), T + 14))
        parts.append('<circle cx="%.1f" cy="%.1f" r="4.5" fill="#F7F4EE" stroke="#B43A2F" stroke-width="2"/>' % (X(cz), Y(max(0, yv))))
        parts.append('<text x="%.1f" y="%.1f" font-size="10.5" fill="#B43A2F" text-anchor="end" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">현금고갈 %d년 차</text>' % (X(cz) - 5, T + 12, cz))
    if fs:
        yv = cur["yearly"][min(fs, n)]["networth"]
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#B43A2F" stroke-width="1" stroke-dasharray="2 3" opacity="0.55"/>' % (X(fs), Y(max(0, yv)), X(fs), T + 14))
        parts.append('<rect x="%.1f" y="%.1f" width="8" height="8" fill="#B43A2F" transform="rotate(45 %.1f %.1f)"/>' % (X(fs) - 4, Y(max(0, yv)) - 4, X(fs), Y(max(0, yv))))
        parts.append('<text x="%.1f" y="%.1f" font-size="10.5" fill="#B43A2F" text-anchor="start" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">강제매각 %d년 차</text>' % (X(fs) + 5, T + 12, fs))
    parts.append("</svg>")
    return "".join(parts)


# --------------------------------------------------------------------------
# 결과 블록 (서버 미리 렌더 — JS의 render() 와 같은 구조)
# --------------------------------------------------------------------------
def class_move_html(cur, P):
    sc, fc = CLASS_NAMES[cur["startClass"]], CLASS_NAMES[cur["finalClass"]]
    mv = cur["classMove"]
    if mv > 0:
        tag = '<span class="tag up">%d단계 상승</span>' % mv
    elif mv < 0:
        tag = '<span class="tag down">%d단계 하락</span>' % abs(mv)
    else:
        tag = '<span class="tag flat">제자리</span>'
    return "출발 %s → 2036년 %s %s" % (sc, fc, tag)


def compare_line_html(cur, other, other_label, compare_mode="strategy"):
    gap = cur["netWorth"] - other["netWorth"]
    if gap >= 0:
        b = '<b class="pos">%s 앞섰습니다</b>' % won(abs(gap))
    else:
        b = '<b class="neg">%s 뒤졌습니다</b>' % won(abs(gap))
    if compare_mode == "pure_weight":
        return '입력 조건과 DSR·세금·배당까지 같게 두고 비중만 <b>%s</b>으로 바꾸면 %s — %s' % (
            esc(other_label), esc(won(other["netWorth"])), b)
    return '입력 조건은 같고 전략 가정만 <b>%s</b>으로 바꾸면 %s — %s' % (
        esc(other_label), esc(won(other["netWorth"])), b)


def trade_map_items(P):
    return (P.get("stock_tradeability") or {}).get("items") or []


def trade_item_by_brand(P, brand):
    for it in trade_map_items(P):
        if it.get("brand") == brand:
            return it
    return None


def trade_item_by_category(P, key):
    for it in trade_map_items(P):
        if it.get("category") == key:
            return it
    return None


def trade_map_html(P, anchor_id="trade-map", heading=None):
    """AI 1위 실제 편입 자산 — 거래 가능 여부 + 교육용 대체 매핑 규칙 표."""
    tm = P.get("stock_tradeability") or {}
    disc = tm.get("disclaimer_ko", "교육용 대체 매핑 규칙 — 매수 추천 아님")
    rows = []
    for it in tm.get("items") or []:
        cls = "trade-yes" if it.get("tradeable") else "trade-no"
        rows.append(
            '<tr><td><b>%s</b><br><span style="color:var(--muted)">%s · %s</span></td>'
            '<td><b>%s</b><br><span style="color:var(--muted)">%s</span></td>'
            '<td><span class="%s">%s</span></td>'
            '<td>%s</td></tr>' % (
                esc(it["used_ko"]), esc(it["category_name_ko"]), esc(it["category"]),
                esc(it["brand"]), esc(it.get("reason_ko", "")),
                cls, esc(it["status_ko"]), esc(it["rule_ko"])))
    return (
        '<div class="trade-map" id="%s">'
        '<div class="subhead"><h3>%s</h3><span class="aside">%s</span></div>'
        '<table class="data trade-table"><thead><tr><th>구분 · 사용처</th><th>GenRank 1위 브랜드</th><th>거래 가능 여부</th><th>매수 대체 규칙 (실제 편입 가정)</th></tr></thead>'
        '<tbody>%s</tbody></table>'
        '<p class="cond-note">%s <b>%s</b></p></div>' % (
            esc(anchor_id), esc(heading or tm.get("title_ko", "AI 1위 실제 편입 자산")), esc(disc),
            "".join(rows), esc(tm.get("note_ko", "")), esc(disc)))


def pure_shared(P):
    return (((P.get("compare_modes") or {}).get("modes") or {}).get("pure_weight") or {}).get("shared") or {}


def pure_shared_ko(P):
    sh = pure_shared(P)
    return "공통 DSR %d%% · 스트레스 DSR +%.2f%%p · 배당 %.1f%% · 과세 ISA" % (
        int(round(sh.get("dsr_cap", 0) * 100)), sh.get("stress_add", 0), sh.get("dividend_yield", 0))


def compare_mode_desc(P, compare_mode):
    cm = ((P.get("compare_modes") or {}).get("modes") or {}).get(compare_mode or "strategy") or {}
    desc = cm.get("desc_ko", "")
    if compare_mode == "pure_weight":
        desc = "%s (%s)" % (desc, pure_shared_ko(P))
    return desc


def ledger_cells_html(cur, P):
    cells = []
    cells.append(("월 원리금 / 소득", "%.1f<small>%%</small> · %s" % (cur["payRatio0"], esc(won(cur["pay0"]))), "neg" if cur["payRatio0"] >= 30 else ""))
    cells.append(("10년 총 이자", esc(won(cur["interestTotal"])), "neg" if cur["interestTotal"] > 0 else ""))
    cells.append(("총 세금 (취득·보유·금융·양도)", esc(won(cur["taxTotal"])), ""))
    cells.append(("순자산 배수", "×%.2f" % cur["multiple"], "pos" if cur["multiple"] >= 1.25 else ""))
    cells.append(("실질 순자산 (물가 %.1f%% 보정)" % P["inflation"], esc(won(cur["realNetWorth"])), ""))
    if cur["cashZeroYear"] or cur["forcedSaleYear"]:
        v = []
        if cur["cashZeroYear"]:
            v.append("%d년 차" % cur["cashZeroYear"])
        if cur["forcedSaleYear"]:
            v.append("%d년 차" % cur["forcedSaleYear"])
        cells.append(("현금고갈 / 강제매각", " / ".join(v), "neg"))
    else:
        cells.append(("현금고갈 / 강제매각", "없음 <small>(버팀)</small>", "pos"))
    out = []
    for k, v, cls in cells:
        out.append('<div class="ledger-cell"><div class="k">%s</div><div class="v %s">%s</div></div>' % (esc(k), cls, v))
    return "".join(out)


def breakdown_html(cur, other, other_label):
    rows = []
    rows.append(("10년 뒤 순자산", won(cur["netWorth"]), won(other["netWorth"]), "strong"))
    rows.append(("· 부동산 평가액", won(cur["final"]["house"]), won(other["final"]["house"]), ""))
    rows.append(("· 주식", won(cur["final"]["stock"]), won(other["final"]["stock"]), ""))
    rows.append(("· 예금", won(cur["final"]["deposit"]), won(other["final"]["deposit"]), ""))
    rows.append(("· 대출 잔액", "−" + won(cur["final"]["loan"]) if cur["final"]["loan"] > 0 else "0만 원",
                 "−" + won(other["final"]["loan"]) if other["final"]["loan"] > 0 else "0만 원", ""))
    rows.append(("· 양도세 간이 추정", "−" + won(cur["final"]["saleTax"]) if cur["final"]["saleTax"] > 0 else "0만 원",
                 "−" + won(other["final"]["saleTax"]) if other["final"]["saleTax"] > 0 else "0만 원", ""))
    rows.append(("2036년 계급", CLASS_NAMES[cur["finalClass"]], CLASS_NAMES[other["finalClass"]], ""))
    out = ['<table class="data"><thead><tr><th>항목</th><th class="r">이번 선택</th><th class="r">%s (같은 입력 · 전략 가정만 변경)</th></tr></thead><tbody>' % esc(other_label)]
    for k, a, b, c in rows:
        out.append('<tr><td>%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (esc(k), esc(a), esc(b)))
    out.append("</tbody></table>")
    return "".join(out)


def compare_conditions_html(cur, other, other_label, P, compare_mode="strategy"):
    """무엇이 같은 입력이고 무엇이 전략 가정으로 달라지는지 분리한 표."""
    ci, oi = cur["input"], other["input"]
    cst, ost = P["strategies"][ci["strategy"]], P["strategies"][oi["strategy"]]
    csp = P["spoons"][ci["spoon"]]
    sc = P["scenarios"][ci["scenario"]]
    sh = pure_shared(P)
    pure = compare_mode == "pure_weight"
    cmode = (((P.get("compare_modes") or {}).get("modes") or {}).get(compare_mode) or {})
    mname = cmode.get("name_ko", "전략 차이 비교")
    mdesc = compare_mode_desc(P, compare_mode)

    def wts(inp):
        w = inp["weights"]
        return "%d / %d / %d" % (int(round(w["house"])), int(round(w["stock"])), int(round(w["deposit"])))

    def ret(st):
        r = st["returns"][ci["scenario"]]
        return "%.1f%% / %.1f%%" % (r["house"], r["stock"])

    def stress(add, label):
        return "+%.2f%%p (%s)" % (add, label or "가정")

    same_rows = [
        ("출발 수저 · 초기 자산", "%s · %s" % (CLASS_NAMES[ci["spoon"]], won(csp["initial"]))),
        ("월 소득 (세후)", won(ci["income"])),
        ("월 생활비", won(ci["living"])),
        ("기준금리 시나리오", "%s %.2f%%" % (sc["name"], sc["base_rate"])),
        ("세금 옵션", "반영" if ci["taxOn"] else "반영 안 함(세금 0)"),
    ]
    if pure:
        same_rows += [
            ("DSR 한도 (공통)", "%d%%" % int(round(sh.get("dsr_cap", 0) * 100))),
            ("스트레스 DSR 가산 (공통)", stress(sh.get("stress_add", 0), sh.get("stress_label_ko", "공통"))),
            ("배당수익률 (공통)", "%.1f%%" % sh.get("dividend_yield", 0)),
            ("금융소득 과세 (공통)", sh.get("tax_regime_ko", "—")),
        ]
        diff_rows = [
            ("투자 비중 (부동산 / 주식 / 예금)", wts(ci) + "%", wts(oi) + "%"),
            ("연 수익률 가정 (부동산 / 주식 — 대상 자산)", ret(cst), ret(ost)),
        ]
    else:
        diff_rows = [
            ("투자 비중 (부동산 / 주식 / 예금)", wts(ci) + "%", wts(oi) + "%"),
            ("DSR 한도", "%d%%" % int(round(cst["dsr_cap"] * 100)), "%d%%" % int(round(ost["dsr_cap"] * 100))),
            ("스트레스 DSR 가산", stress(cst["stress_add"], cst.get("stress_label")), stress(ost["stress_add"], ost.get("stress_label"))),
            ("연 수익률 가정 (부동산 / 주식)", ret(cst), ret(ost)),
            ("배당수익률", "%.1f%%" % cst["dividend_yield"], "%.1f%%" % ost["dividend_yield"]),
            ("금융소득 과세", cst.get("tax_regime", "—"), ost.get("tax_regime", "—")),
        ]
    aside = "입력 5가지 + DSR·과세·배당까지 동일 · 비중만 비교" if pure else "입력 5가지는 동일 · 전략 가정만 교체"
    note = ('<p class="cond-note">비교는 <b>수저·초기 자산·월 소득·월 생활비·기준금리 시나리오·세금 옵션</b>에 더해 '
            '<b>DSR %d%%·스트레스 DSR +%.2f%%p·배당 %.1f%%·금융소득 과세(ISA)</b>까지 두 전략에 똑같이 두고, '
            '<b>투자 비중과 대상 자산(AI 1위 편입 vs 분산 바스켓)의 수익률 가정</b>만 바꿔 추정한 것입니다. 두 열의 차이는 비중과 편입 자산에서만 나옵니다.</p>' % (
                int(round(sh.get("dsr_cap", 0) * 100)), sh.get("stress_add", 0), sh.get("dividend_yield", 0))) if pure else (
        '<p class="cond-note">비교는 <b>수저·초기 자산·월 소득·월 생활비·기준금리 시나리오·세금 옵션</b>을 똑같이 두고, '
        '<b>전략 가정(투자 비중·DSR 한도·스트레스 DSR·수익률·배당·과세)</b>만 바꿔 추정한 것입니다. 두 열의 차이는 전략 가정에서만 나옵니다.</p>')
    out = ['<div class="compare-conds" id="compare-conds">',
           '<div class="compare-mode-bar" id="compare-mode-bar"><b>비교 방식</b> <span class="mode-pill" id="compare-mode-name">%s</span> <span class="mode-desc" id="compare-mode-inline">%s</span></div>' % (esc(mname), esc(mdesc)),
           '<div class="subhead"><h3>비교 조건 — 무엇이 같고 무엇이 다른가</h3><span class="aside">%s</span></div>' % esc(aside),
           '<table class="data cond-table"><thead><tr><th>변수</th><th class="r">이번 선택: %s</th><th class="r">비교: %s</th><th class="r">구분</th></tr></thead><tbody>' % (esc(cst["name"]), esc(other_label))]
    for k, v in same_rows:
        out.append('<tr><td>%s</td><td class="r" colspan="2">%s</td><td class="r"><span class="cond-same">동일</span></td></tr>' % (esc(k), esc(v)))
    for k, a, b in diff_rows:
        out.append('<tr><td>%s</td><td class="r">%s</td><td class="r">%s</td><td class="r"><span class="cond-diff">다름</span></td></tr>' % (esc(k), esc(a), esc(b)))
    out.append('</tbody></table>')
    out.append(note + '</div>')
    return "".join(out)


def assumption_strip_html(cur, P, compare_mode="strategy"):
    """결과 큰 숫자 바로 아래에 붙는 한 줄 가정 요약."""
    pr = cur["params"]
    suffix = ""
    if compare_mode == "pure_weight":
        suffix = " · 비교 방식: 순수 비중 비교(%s)" % pure_shared_ko(P)
    return ('<div class="assumption-strip" id="assumption-strip"><b>이 결과에 적용한 가정</b>'
            ' 부동산 %s%% · 주식 %s%% · 예금 %s%% · 주담대 %s%% · 배당 %s%% · 물가 %s%% · 강제매각 시가 %s%% · DSR %d%%%s'
            % (r2(pr["rH"]), r2(pr["rS"]), r2(pr["rD"]), r2(pr["rM"]), r2(pr["dy"]),
               r2(P["inflation"]), "%.0f" % (P["forced_sale_haircut"] * 100), int(round(pr["dsrCap"] * 100)), suffix))


def assumptions_html(cur, P, compare_mode="strategy"):
    """결과 화면 안의 '이 결과에 쓰인 가정' 표 — 단일 출처(model_params)의 수치를 그대로 표시."""
    pr = cur["params"]
    st = P["strategies"][cur["input"]["strategy"]]
    cmode = (((P.get("compare_modes") or {}).get("modes") or {}).get(compare_mode) or {})
    trade_line = (P.get("assumptions") or {}).get("stock_trade_map_ko") or ""
    rows = [
        ("부동산 연 수익률 (임대 포함)", "%s%%" % r2(pr["rH"])),
        ("주식 연 수익률 (배당 포함)", "%s%%" % r2(pr["rS"])),
        ("배당수익률", "%s%%" % r2(pr["dy"])),
        ("예금금리 (= 기준금리 %s%%p)" % spread_sign(P["rates"]["deposit_spread"]), "%s%%" % r2(pr["rD"])),
        ("주담대 금리 (= 기준금리 %s%%p)" % spread_sign(P["rates"]["mortgage_spread"]), "%s%%" % r2(pr["rM"])),
        ("스트레스 DSR 적용 금리", "%s%% (= 주담대 %s%% + 가산 %s%%p (%s))" % (r2(pr["stressRate"]), r2(pr["r0"]), r2(pr.get("stressAdd", st["stress_add"])), pr.get("stressLabel") or st.get("stress_label", "가정"))),
        ("물가상승률 (2036 계급 경계에 적용)", "%s%%" % r2(P["inflation"])),
        ("강제 매각 할인", "시가의 %.0f%% (%.0f%% 할인)" % (P["forced_sale_haircut"] * 100, 100 - P["forced_sale_haircut"] * 100)),
        ("비상금", "생활비 × %d개월" % P["emergency_months"]),
        ("주식 버킷 최소 단위", "소수점 ETF 가정 — 최소 매수 단위 없음(1원 단위 배분)"),
        ("AI 1위 주식 버킷 실제 편입 (대체 매핑)", trade_line or "—"),
        ("투자 비중", "부동산 %d%% · 주식 %d%% · 예금 %d%%" % (int(round(cur["input"]["weights"]["house"])), int(round(cur["input"]["weights"]["stock"])), int(round(cur["input"]["weights"]["deposit"])))),
        ("금융소득 과세", pr.get("taxRegime") or st.get("tax_regime", "—")),
        ("비교 방식", "%s — %s" % (cmode.get("name_ko", "전략 차이 비교"), compare_mode_desc(P, compare_mode))),
    ]
    out = ['<div class="assumptions-block" id="assumptions">',
           '<div class="subhead"><h3>이 결과에 쓰인 가정</h3><span class="aside">data/model_params.json 단일 출처 · 설명용 가정</span></div>',
           '<table class="data"><thead><tr><th>가정 항목</th><th class="r">값</th></tr></thead><tbody>']
    for k, v in rows:
        out.append('<tr><td>%s</td><td class="r">%s</td></tr>' % (esc(k), esc(v)))
    out.append('</tbody></table>')
    out.append('<p class="cond-note">수익률·금리·물가·강제매각 할인은 모두 설명을 위한 가정이며 미래를 예측하지 않습니다. '
               '바꾸려면 <code>data/model_params.json</code>을 고치고 <code>python3 scripts/build_static.py</code>로 다시 빌드합니다.</p></div>')
    return "".join(out)


def reasons_list(cur, other, other_label, P, spoon, scenario, income, living, weights, tax_on, cur_strategy, compare_mode="strategy"):
    """숫자로 읽는 이유 — 현재 입력에서 계산된 문장."""
    st = P["strategies"][cur_strategy]
    pure = compare_mode == "pure_weight"
    eff_cap = int(round(cur["params"].get("dsrCap", st["dsr_cap"]) * 100))
    if income is None:
        income = P["spoons"][spoon]["income"]
    if living is None:
        living = P["living_default"]
    out = []
    # 같은 조건에서 반대 전략(시나리오 'up' 등) 계산
    other_strategy = "div" if cur_strategy == "ai" else "ai"
    othersim = "div" if cur_strategy == "ai" else "ai"
    same_gap_words = "입력 조건과 DSR·세금·배당까지 같게 두고 비중만" if pure else "입력 조건은 같고 전략 가정만"

    if cur_strategy == "ai":
        out.append("AI 1위만 고르면 <b>DSR %d%% 한도</b>까지 대출을 받습니다: 대출 %s · 주택 매수가 %s (자기자본 %s + 대출). 월 원리금은 %s으로 소득의 <b>%s%%</b>." % (
            eff_cap, won(cur["loan0"]), won(cur["price0"]), won(cur["down0"]), won(cur["pay0"]), pct(cur["payRatio0"])))
        if cur["cashZeroYear"]:
            out.append("생활비 %s을 더하면 매달 <b>%.1f만 원 적자</b> — 3개월치 비상금이 <b>%d년 차에 바닥납니다(현금고갈)</b>." % (
                won(living), (living + cur["pay0"] - income) / 1e4, cur["cashZeroYear"]))
        else:
            out.append("생활비 %s을 더해도 매달 흑자 — 비상금 3개월치로 버티며 대출을 갚아 나갑니다." % won(living))
        if cur["forcedSaleYear"]:
            out.append("%d년 차에는 유동자산이 모두 바닥나 <b>주택이 시가의 %.0f%%로 강제 매각</b>됩니다. 대출을 상환하고 남은 돈은 예금으로 들어갑니다." % (cur["forcedSaleYear"], P["forced_sale_haircut"] * 100))
        gap = cur["netWorth"] - other["netWorth"]
        out.append("10년 뒤 순자산은 %s — %s %s으로 바꾸면 %s (%s%s)." % (
            won(cur["netWorth"]), same_gap_words, esc(other_label), won(other["netWorth"]),
            "+" if gap >= 0 else "−", won(abs(gap))))
    else:
        out.append("공식 계산 분산은 <b>DSR %d%% 자율 한도</b>로 대출을 조입니다: 대출 %s · 주택 %s · 월 원리금 %s(소득의 %s%%)." % (
            eff_cap, won(cur["loan0"]), won(cur["price0"]), won(cur["pay0"]), pct(cur["payRatio0"])))
        if pure:
            out.append("비상금 %d개월치(%s)를 떼고 <b>부동산 %d%% · 주식 %d%% · 예금 %d%%</b>로 3분산. 순수 비중 비교에서는 과세도 두 전략에 같은 ISA 규칙(금융소득 %s만 원까지 비과세, 초과 %s%%)을 적용합니다." % (
                P["emergency_months"], won(P["emergency_months"] * living), round(weights[0]), round(weights[1]), round(weights[2]),
                format(int(round(P["tax"]["isa_exempt"] / 10000)), ","), pct(P["tax"]["isa_rate"] * 100)))
        else:
            out.append("비상금 %d개월치(%s)를 떼고 <b>부동산 %d%% · 주식 %d%% · 예금 %d%%</b>로 3분산, ISA로 금융소득 %s만 원까지 비과세(초과 %s%%)로 둡니다." % (
                P["emergency_months"], won(P["emergency_months"] * living), round(weights[0]), round(weights[1]), round(weights[2]),
                format(int(round(P["tax"]["isa_exempt"] / 10000)), ","), pct(P["tax"]["isa_rate"] * 100)))
        gap = cur["netWorth"] - other["netWorth"]
        out.append("10년 뒤 순자산은 %s — %s %s으로 바꾸면 %s (%s%s)." % (
            won(cur["netWorth"]), same_gap_words, esc(other_label), won(other["netWorth"]),
            "+" if gap >= 0 else "−", won(abs(gap))))

    # 금리 민감도 — 입력 조건은 그대로 두고 기준금리 시나리오만 '상승'으로 바꾼 것
    up_base = P["scenarios"]["up"]["base_rate"]
    up_mort = up_base + P["rates"]["mortgage_spread"]
    cur_base = P["scenarios"][scenario]["base_rate"]
    up = simulate(P, spoon, "up", cur_strategy, income, living, weights, tax_on, compare_mode)
    if scenario == "up":
        out.append("금리 상승(%.2f%% · 주담대 %.2f%%) 시나리오에서는 월 원리금이 %s(소득의 %s%%)까지 오르고, 10년 뒤 순자산은 %s입니다." % (
            up_base, up_mort, won(cur["pay0"]), pct(cur["payRatio0"]), won(cur["netWorth"])))
    else:
        chg = (up["netWorth"] / cur["netWorth"] - 1) * 100 if cur["netWorth"] > 0 else 0
        out.append("같은 입력 조건에서 금리만 %.2f%%로 올리면(%+.2f%%p) 월 원리금이 %s(소득의 %s%%)로 뛰고, 10년 뒤 순자산은 %s — 지금보다 <b>%s%%</b> 변합니다." % (
            up_base, up_base - cur_base, won(up["pay0"]), pct(up["payRatio0"]), won(up["netWorth"]), pct(chg).replace("-", "−")))
    return "".join("<li>%s</li>" % s for s in out)


def result_block(cur, other, other_label, P, spoon, scenario, income, living, weights, tax_on, cur_strategy, header_cond, compare_mode="strategy"):
    cur_col_cls = "brick" if cur_strategy == "ai" else "green"
    cur_label = "AI 1위만" if cur_strategy == "ai" else "공식 계산 분산"
    aside = "입력 조건 + DSR·세금·배당 동일 · 비중만 변경" if compare_mode == "pure_weight" else "입력 조건 동일 · 전략 가정만 변경"
    return """
<div class="result-head">
  <div class="overline">10년 뒤(2036년) 순자산 · <b>%s</b></div>
  <div class="big-number" id="nw-big">%s<span class="unit">%s</span></div>
  <div class="class-move" id="class-move">%s</div>
  <p class="compare-line" id="compare-line">%s</p>
  %s
</div>
<div class="chart-wrap">
  <div class="chart-head">
    <div class="overline">10년 순자산 궤적 (2026 → 2036)</div>
    <div class="legend"><span><i class="%s"></i>이번 선택: %s</span><span><i class="dash"></i>비교: %s</span></div>
  </div>
  %s
</div>
<div class="ledger-grid">%s</div>
<div class="subhead"><h3>2036년 결산표</h3><span class="aside">%s</span></div>
%s
%s
<div class="subhead"><h3>숫자로 읽는 이유</h3><span class="aside">입력값에서 바로 계산</span></div>
<ol class="reasons" id="reasons">%s</ol>
%s
%s
""" % (
        esc(header_cond),
        esc(_won_parts(cur["netWorth"])[0]), esc(_won_parts(cur["netWorth"])[1]),
        class_move_html(cur, P),
        compare_line_html(cur, other, other_label, compare_mode),
        assumption_strip_html(cur, P, compare_mode),
        cur_col_cls, esc(cur_label), esc(other_label),
        svg_chart(cur, other, cur_strategy),
        ledger_cells_html(cur, P),
        esc(aside),
        breakdown_html(cur, other, other_label),
        compare_conditions_html(cur, other, other_label, P, compare_mode),
        reasons_list(cur, other, other_label, P, spoon, scenario, income, living, weights, tax_on, cur_strategy, compare_mode),
        assumptions_html(cur, P, compare_mode),
        trade_map_html(P),
    )


# --------------------------------------------------------------------------
# 홈 페이지
# --------------------------------------------------------------------------
def faq_pairs(S, P):
    """FAQ 문답 — 모든 숫자를 모델 실행 결과·model_params에서 직접 생성한다(수기 숫자 금지)."""
    ko = S["langs"]["ko"]
    week, edition = ko["week"], ko["edition"]
    sc = P["scenarios"]
    b_down, b_flat, b_up = (sc[k]["base_rate"] for k in ("down", "flat", "up"))
    ai = P["strategies"]["ai"]
    dv = P["strategies"]["div"]
    ai_cap = int(round(ai["dsr_cap"] * 100))
    div_cap = int(round(dv["dsr_cap"] * 100))
    silver, bronze, gold = P["spoons"]["silver"], P["spoons"]["bronze"], P["spoons"]["gold"]
    living = P["living_default"]

    sd_ai = simulate(P, "silver", "down", "ai"); sd_div = simulate(P, "silver", "down", "div")
    su_ai = simulate(P, "silver", "up", "ai"); su_div = simulate(P, "silver", "up", "div")
    bd_ai = simulate(P, "bronze", "down", "ai"); bd_div = simulate(P, "bronze", "down", "div")
    sd_gap = sd_ai["netWorth"] - sd_div["netWorth"]
    su_gap = su_ai["netWorth"] - su_div["netWorth"]
    bd_gap = bd_ai["netWorth"] - bd_div["netWorth"]
    deficit = living + bd_ai["pay0"] - bronze["income"]

    def eok(v):
        return ("%.2f" % (v / 1e8)).rstrip("0").rstrip(".") + "억"

    def rset(st):
        r = st["returns"]
        return " / ".join(("%.1f / %.1f" % (r[k]["house"], r[k]["stock"])).replace("-", "−") for k in ("down", "flat", "up"))

    qa = []
    qa.append(("AI 1위만 사면 정말 금리 하락기엔 이기나요?",
               "이 시뮬레이터의 가정에서는 그렇습니다. 기준금리 하락(%.2f%%) 시나리오에서 은수저(출발 %s·월 소득 %s·생활비 %s, 세금 반영)의 AI 1위 집중은 10년 뒤 %s, 같은 조건의 공식 계산 분산은 %s으로 AI 쪽이 %s %s. 반대로 상승(%.2f%%)에서는 %s 대 %s으로 %s %s. "
               "두 전략은 수저·소득·생활비·금리 시나리오·세금 옵션을 똑같이 두고 DSR 한도·스트레스 DSR·투자 비중·수익률 가정만 바꾼 비교입니다. 수익률은 가정이며 실제 예측이 아닙니다." % (
                   b_down, won(silver["initial"]), won(silver["income"]), won(living),
                   won(sd_ai["netWorth"]), won(sd_div["netWorth"]), won(abs(sd_gap)), "앞섭니다" if sd_gap >= 0 else "뒤집니다",
                   b_up, won(su_ai["netWorth"]), won(su_div["netWorth"]), won(abs(su_gap)), "뒤집힙니다" if su_gap < 0 else "앞섭니다")))
    qa.append(("왜 동수저는 금리를 낮춰도 AI 1위만 사면 지나요?",
               "기준금리 하락(%.2f%%)에서도 AI 1위만은 DSR %d%% 한도까지 대출(%s)을 받아 월 원리금이 %s으로 소득(%s)의 %s%%에 이르고, 생활비 %s을 더하면 매달 %.1f만 원 적자가 납니다. "
               "%d개월치 비상금은 %d년 차에 바닥나고 %d년 차에 강제 매각됩니다. 같은 조건에서 DSR %d%%로 아끼고 분산하면 10년 뒤 %s으로 AI 1위만(%s)보다 %s %s." % (
                   b_down, ai_cap, won(bd_ai["loan0"]), won(bd_ai["pay0"]), won(bronze["income"]), pct(bd_ai["payRatio0"]), won(living), deficit / 1e4,
                   P["emergency_months"], bd_ai["cashZeroYear"] or 0, bd_ai["forcedSaleYear"] or 0,
                   div_cap, won(bd_div["netWorth"]), won(bd_ai["netWorth"]), won(abs(bd_gap)), "많습니다" if bd_gap < 0 else "적습니다")))
    meta_info = S.get("meta") or {}
    if meta_info.get("source") == "genrank-api-v2":
        src_answer = (
            "순위·점수·측정 주는 GenRank API v2 응답으로 주간 워크플로(update-genrank.yml)가 받아 빌드한 스냅샷입니다(측정 주 %s · %s 에디션 · meta.source: genrank-api-v2 · API 호출 %s회). "
            "사이트는 방문 시점에 외부 API를 실시간으로 호출하지 않고 빌드된 정적 스냅샷을 보여 줍니다(실시간 API 아님). "
            "금리·세금·DSR 규칙은 한국은행·금융위원회·지방세법·KOSIS·한국부동산원 공개 자료를 %s에 확인했습니다. "
            "저장소 Secret에 GENRANK_API_KEY를 넣고 주간 워크플로를 실행하면 GenRank API v2가 같은 형식의 스냅샷을 새로 받아 meta.source: genrank-api-v2로 다시 빌드합니다(키는 저장소·화면에 남지 않음)." % (
                week, edition, meta_info.get("api_calls", "—"), P.get("as_of", "2026-12-23")))
    else:
        src_answer = (
            "순위·점수·측정 주는 GenRank.com 공개 지수 페이지(측정 주 %s · %s 에디션)에서 옮긴 오프라인 스냅샷입니다(meta.source: genrank-public-web · 실시간 API 아님). "
            "금리·세금·DSR 규칙은 한국은행·금융위원회·지방세법·KOSIS·한국부동산원 공개 자료를 %s에 확인했습니다. "
            "저장소에 GENRANK_API_KEY를 Secret으로 넣고 주간 워크플로(update-genrank.yml)를 실행하면 GenRank API v2가 같은 형식의 스냅샷을 새로 받아 meta.source: genrank-api-v2로 다시 빌드합니다(키는 저장소·화면에 남지 않음)." % (
                week, edition, P.get("as_of", "2026-12-23")))
    qa.append(("숫자는 어디서 오나요?", src_answer))
    qa.append(("실제 투자 조언인가요?",
               "아닙니다. 투자 권유가 아닌 교육용 비교 시뮬레이션입니다. 수익률(부동산·주식)·금리·물가상승률(%.1f%%)·강제매각 시가 %.0f%%는 모두 설명을 위한 가정이며 미래를 예측하지 않습니다. 세금·대출 한도·양도세는 간이 계산이므로 실제 계약 전 금융기관·세무 전문가의 확인이 필요합니다." % (
                   P["inflation"], P["forced_sale_haircut"] * 100)))
    qa.append(("수저별 출발 조건과 계급 기준은 무엇인가요?",
               "동수저 %s·월 %s, 은수저 %s·월 %s, 금수저 %s·월 %s(세후 소득 가정)으로 출발합니다. 2026년 계급 경계는 금 %s·은 %s, 2036년 경계는 물가 %.1f%%를 10년 적용한 금 %s·은 %s입니다." % (
                   won(bronze["initial"]), won(bronze["income"]), won(silver["initial"]), won(silver["income"]), won(gold["initial"]), won(gold["income"]),
                   eok(P["class_2026"]["gold"]), eok(P["class_2026"]["silver"]), P["inflation"], eok(P["class_2036"]["gold"]), eok(P["class_2036"]["silver"]))))
    qa.append(("두 전략을 비교할 때 무엇이 같고, 무엇이 다른가요?",
               "같은 조건: 출발 수저와 초기 자산, 월 소득, 월 생활비, 기준금리 시나리오(하락 %.2f%%·보합 %.2f%%·상승 %.2f%%), 세금 옵션. "
               "전략 가정으로 달라지는 것: 투자 비중(AI %d/%d/%d%% vs 분산 %d/%d/%d%%), DSR 한도(%d%% vs %d%%), 스트레스 DSR 가산(%.2f%%p %s vs %.2f%%p %s), "
               "연 수익률 가정(부동산·주식, 하락/보합/상승: AI %s%% vs 분산 %s%%), 배당수익률(%.1f%% vs %.1f%%), 금융소득 과세(%s vs %s). "
               "결과 화면의 ‘비교 조건’ 표에서 두 열을 나란히 확인할 수 있고, ‘비교 방식’에서 ‘순수 비중 비교’를 고르면 DSR·세금·배당까지 똑같이 둔 비교로 바꿀 수 있습니다." % (
                   b_down, b_flat, b_up,
                   ai["weights"]["house"], ai["weights"]["stock"], ai["weights"]["deposit"], dv["weights"]["house"], dv["weights"]["stock"], dv["weights"]["deposit"],
                   ai_cap, div_cap, ai["stress_add"], ai["stress_label"], dv["stress_add"], dv["stress_label"],
                   rset(ai), rset(dv), ai["dividend_yield"], dv["dividend_yield"], ai["tax_regime"], dv["tax_regime"])))
    qa.append(("주식은 정수 주로만 살 수 있나요? 소액 잔여금은 어떻게 처리되나요?",
               "이 모델은 주식 버킷을 소수점 ETF(최소 매수 단위 없음)로 가정합니다. 초기 자기자본과 매월 흑자금은 부동산·주식·예금 비중대로 1원 단위까지 배분되며, 1만 원 미만의 잔여금도 정수 주 매수 제약 없이 같은 주식 수익률로 굴러갑니다. "
               "적자가 나면 예금 → 주식 → 주택 강제매각(시가의 %.0f%%) 순으로 충당합니다. 실제 개별 주식의 정수 주 매수·최소 투자 단위 제약이나 거래 수수료를 반영한 결과가 아닙니다." % (
                   P["forced_sale_haircut"] * 100)))
    qa.append(("수익률·물가·강제매각 같은 가정은 어디에 표시되나요?",
               "결과 화면의 큰 숫자 바로 아래 ‘이 결과에 적용한 가정’ 줄과 ‘이 결과에 쓰인 가정’ 표에 모두 표시됩니다. 예: 부동산 연 수익률(보합 AI %.1f%% / 분산 %.1f%%), 주식 연 수익률(보합 %.1f%% / %.1f%%), 물가상승률 %.1f%%, 강제매각은 시가의 %.0f%%(%.0f%% 할인)입니다. "
               "모든 수치는 data/model_params.json 한 곳에 있고, 바꾸면 다시 빌드할 때 모든 페이지가 함께 바뀝니다." % (
                   ai["returns"]["flat"]["house"], dv["returns"]["flat"]["house"], ai["returns"]["flat"]["stock"], dv["returns"]["flat"]["stock"],
                   P["inflation"], P["forced_sale_haircut"] * 100, 100 - P["forced_sale_haircut"] * 100)))
    tm = P.get("stock_tradeability") or {}
    by_brand = {it["brand"]: it for it in (tm.get("items") or [])}
    kb = by_brand.get("KB국민은행") or {}
    cp = by_brand.get("컴포즈커피") or {}
    me = by_brand.get("미래에셋증권") or {}
    tp = tm.get("disclaimer_ko", "교육용 대체 매핑 규칙 — 매수 추천 아님")
    qa.append(("KB국민은행·컴포즈커피 주식을 그대로 살 수 있나요?",
               "아닙니다. GenRank 1위 ‘브랜드 이름’은 그대로 상장 주식으로 살 수 없는 경우가 있습니다. ‘AI 1위만’ 전략의 주식 버킷은 기업·주식 1위 %s(금융 서비스) %d%%와 핫플·주식 1위 %s(카페 및 베이커리) %d%%로 나뉘는데, 둘 다 상장 주식이 없어 직접 매수할 수 없습니다. "
               "그래서 이 시뮬레이터는 교육용 대체 매핑 규칙으로 %s → %s, %s → %s로 편입했다고 가정합니다. 반대로 %s은 상장사(%s)라 직접 매수할 수 있습니다. "
               "이 표는 결과 화면의 ‘AI 1위 실제 편입 자산’·가정 표·방법론 ②-b에 그대로 적혀 있으며, %s." % (
                   kb.get("brand", "KB국민은행"), int(kb.get("bucket_share_pct") or 70), cp.get("brand", "컴포즈커피"), int(cp.get("bucket_share_pct") or 30),
                   kb.get("brand", "KB국민은행"), kb.get("proxy_ko", "KB금융(105560) 또는 국내 금융 ETF"),
                   cp.get("brand", "컴포즈커피"), cp.get("proxy_ko", "국내 소비재/외식 ETF"),
                   me.get("brand", "미래에셋증권"), (me.get("proxy_tickers") or ["006800"])[0], tp)))
    shared = (((P.get("compare_modes") or {}).get("modes") or {}).get("pure_weight") or {}).get("shared") or {}
    qa.append(("‘전략 차이 비교’와 ‘순수 비중 비교’는 무엇이 다른가요?",
               "결과 화면의 ‘비교 방식’에서 고릅니다. 기본값 ‘전략 차이 비교’는 수저·초기 자산·월 소득·월 생활비·기준금리 시나리오·세금 옵션을 똑같이 두고 전략 가정(투자 비중·DSR 한도·스트레스 DSR·수익률·배당·과세)을 함께 비교합니다. "
               "‘순수 비중 비교’는 DSR 한도 %d%%·스트레스 DSR +%.2f%%p·배당수익률 %.1f%%·금융소득 과세(ISA)까지 두 전략에 똑같이 적용하고, 투자 비중(AI 1위 편입 자산 vs 분산 바스켓)과 대상 자산의 수익률 가정만 바꿔 비교합니다. "
               "비교 조건 표와 비교 문장이 선택한 방식에 맞게 바뀝니다." % (
                   int(round(shared.get("dsr_cap", 0) * 100)), shared.get("stress_add", 0), shared.get("dividend_yield", 0))))
    return qa


def build_index(S, P, F, site_url, I=None):
    ko = S["langs"]["ko"]
    if I is None:
        I = load_insights()
    cats = ko["categories"]
    week, edition = ko["week"], ko["edition"]
    default = dict(spoon="bronze", scenario="flat", strategy="ai", income=None, living=P["living_default"],
                   weights=P["strategies"]["ai"]["weights"], tax_on=True)
    cur = simulate(P, "bronze", "flat", "ai")
    other = simulate(P, "bronze", "flat", "div")
    header_cond = "동수저 · 금리 %s %.2f%% · AI 1위만" % (P["scenarios"]["flat"]["name"], P["scenarios"]["flat"]["base_rate"])
    FAQS = faq_pairs(S, P)

    cat = lambda k: cats[k]
    def leader(k, i=0):
        c = cats[k]
        return c["rankings"][i]

    # AI 1위 자산
    def trow(kind, cat_key, rank_idx, desc, note, trade_line=""):
        c = cats[cat_key]
        r = c["rankings"][rank_idx]
        href = GENRANK + c["href"]
        qhref = GENRANK + c["questions"][0]["href"] if c.get("questions") else href
        tline = '<div class="meta trade-meta">%s</div>' % trade_line if trade_line else ""
        return """<div class="target-row">
  <div class="kind">%s</div>
  <div class="name">%s<small>%s</small></div>
  <div class="score"><b>%s</b>%s</div>
  <div class="meta">%s · <a href="%s" target="_blank" rel="noopener">GenRank.com %s 지수 ↗</a> · 측정 주 %s (%s 에디션)</div>%s
</div>""" % (
            esc(kind), esc(r["name"]), esc(desc), ("%.1f" % r["score"]) if r.get("score") is not None else "—",
            "점", note, esc(href), esc(c["name"]), esc(c.get("week", week)), esc(c.get("edition", edition)), tline)

    def trade_line_for(brand):
        it = trade_item_by_brand(P, brand)
        if not it:
            return "거래 대상: 주식 버킷 아님"
        cls = "trade-yes" if it.get("tradeable") else "trade-no"
        return '거래 가능 여부: <span class="%s">%s</span> → 대체 편입 가정: <b>%s</b> · %s' % (
            cls, esc(it["status_ko"]), esc(it["proxy_ko"]), esc((P.get("stock_tradeability") or {}).get("disclaimer_ko", "교육용 대체 매핑 규칙 — 매수 추천 아님")))

    targets_html = []
    targets_html.append(trow("동네 · 부동산", "places-realestate", 0,
                             "동네 및 주거 지역 1위", "‘%s’ 1위" % cats["places-realestate"]["questions"][0]["text"],
                             "거래 대상: 부동산(아파트) — 주식 매수 대상 아님"))
    targets_html.append(trow("기업 · 주식", "services-financial", 0,
                             "금융 서비스 1위", "주식 버킷의 70% 가정",
                             trade_line_for(cats["services-financial"]["rankings"][0]["name"])))
    targets_html.append(trow("핫플 · 주식", "places-cafes", 0,
                             "카페 및 베이커리 1위", "주식 버킷의 30% 가정",
                             trade_line_for(cats["places-cafes"]["rankings"][0]["name"])))
    targets_html.append(trow("은행 · 예금", "services-financial-banks", 0,
                             "은행 및 뱅킹 1위", "예금 금리는 은행별 비슷 — 안전성 기준",
                             "거래 대상: 예금 상품 비교용 은행명 — 주식 매수 대상 아님"))

    # 16개 지수 표
    idx_links = []
    for key in ko["order"]:
        c = cats[key]
        top = c["rankings"][0]
        idx_links.append('<a href="category/%s/index.html"><span class="nm">%s</span><span class="rk"><b>%s</b> %s점</span></a>' % (
            esc(key), esc(c["name"]), esc(top["name"]), ("%.1f" % top["score"])))

    # 파생 사실 (기본 상태 기준 + 교차 시나리오)
    sd_ai = simulate(P, "silver", "down", "ai"); sd_div = simulate(P, "silver", "down", "div")
    su = simulate(P, "silver", "up", "ai"); sv = simulate(P, "silver", "up", "div")
    b_down = P["scenarios"]["down"]["base_rate"]
    b_flat = P["scenarios"]["flat"]["base_rate"]
    b_up = P["scenarios"]["up"]["base_rate"]
    fin_tax_pct = P["tax"]["fin_tax"] * 100
    isa_pct = P["tax"]["isa_rate"] * 100
    isa_exempt_man = won(P["tax"]["isa_exempt"])
    sd_gap = sd_ai["netWorth"] - sd_div["netWorth"]
    su_gap = su["netWorth"] - sv["netWorth"]
    ai_house_name = cats["places-realestate"]["rankings"][0]["name"]
    ai_dsr = int(round(P["strategies"]["ai"]["dsr_cap"] * 100))
    b_income = P["spoons"]["bronze"]["income"]
    s_income = P["spoons"]["silver"]["income"]
    facts_html = f"""
<div class="fact-list">
  <div class="fact"><div class="fnum brick">{cur["cashZeroYear"] or 0}년 차 현금고갈</div>
    <p>동수저({won(P["spoons"]["bronze"]["initial"])})가 AI 1위 동네({ai_house_name})에 DSR {ai_dsr}%까지 영끌하면 대출 {won(cur["loan0"])}, 월 원리금 {won(cur["pay0"])}(소득의 {pct(cur["payRatio0"])}%). 생활비를 더하면 매달 {(P["living_default"] + cur["pay0"] - b_income) / 1e4:.1f}만 원 적자라 {P["emergency_months"]}개월 비상금이 {cur["cashZeroYear"] or 0}년 차에 바닥나고, {cur["forcedSaleYear"] or 0}년 차에 강제 매각됩니다.</p>
    <div class="src">기본 조건: 동수저 · 금리 보합 {b_flat:.2f}% · AI 1위만 · 월 소득 {won(b_income)} · 생활비 {won(P["living_default"])}</div></div>
  <div class="fact"><div class="fnum green">하락기 {'+' if sd_gap >= 0 else '−'}{won(abs(sd_gap))}</div>
    <p>금리가 {b_down:.2f}%로 내리면 은수저의 AI 1위 집중은 {won(sd_ai["netWorth"])} — 같은 입력 조건의 분산({won(sd_div["netWorth"])})보다 {won(abs(sd_gap))} {'앞섭니다' if sd_gap >= 0 else '뒤집니다'}. 반대로 {b_up:.2f}%로 오르면 AI 1위 집중은 {won(su["netWorth"])}으로 주저앉아 분산({won(sv["netWorth"])})에 {won(abs(su_gap))} 뒤집니다.</p>
    <div class="src">은수저 · 월 소득 {won(s_income)} · 생활비 {won(P["living_default"])} 기준</div></div>
  <div class="fact"><div class="fnum">52.9%</div>
    <p>AI 1위 동네 {esc(ai_house_name)}의 아파트 전세가율은 52.9% — 전국(69.2%)보다 16.3%p 낮습니다. 매매가에 ‘기대 프리미엄’이 그만큼 껴 있다는 뜻으로 읽을 수 있습니다.</p>
    <div class="src">KOSIS·한국부동산원 「매매가격 대비 전세가격비」 2026-10 · <a href="https://www.agongmap.co.kr/jeonse-ratio/" target="_blank" rel="noopener">출처 보기 ↗</a></div></div>
  <div class="fact"><div class="fnum">{fin_tax_pct:.1f}% vs {isa_pct:.1f}%</div>
    <p>금투세는 폐지됐습니다. 국내 주식 매매차익은 비과세, 대신 배당·이자는 {fin_tax_pct:.1f}% 원천징수 — ISA 계좌면 {isa_exempt_man}까지 비과세, 초과분은 {isa_pct:.1f}%만 냅니다.</p>
    <div class="src">소득세법 제87조의2 삭제(2024-12-31) · 조세특례제한법 제91조의18</div></div>
</div>"""

    # 방법론: 공식 표
    facts_rows = []
    for it in F["items"]:
        facts_rows.append('<tr><td><b>%s</b><br><span style="color:var(--muted)">%s</span></td><td>%s</td><td><a href="%s" target="_blank" rel="noopener">%s ↗</a></td></tr>' % (
            esc(it["title"]), esc(it["note"]), esc(it["value"]), esc(it["url"]), esc(it["source"])))

    # 수익률 가정 표 — 단일 출처(model_params)에서 표기·값 모두 생성
    ai_ret = P["strategies"]["ai"]["returns"]; div_ret = P["strategies"]["div"]["returns"]

    def rr(vals):
        return " / ".join(("%.2f%%" % v).replace("-", "−") for v in vals)

    def r3(d, key):
        return rr([d[k][key] for k in ("down", "flat", "up")])

    dep_rates = [P["scenarios"][k]["base_rate"] + P["rates"]["deposit_spread"] for k in ("down", "flat", "up")]
    mort_rates = [P["scenarios"][k]["base_rate"] + P["rates"]["mortgage_spread"] for k in ("down", "flat", "up")]
    return_rows = """
<tr><td>부동산 (연 명목, 임대 포함)</td><td class="r">%s</td><td class="r">%s</td></tr>
<tr><td>주식 (연 명목, 배당 포함)</td><td class="r">%s</td><td class="r">%s</td></tr>
<tr><td>배당수익률</td><td class="r">%.2f%%</td><td class="r">%.2f%%</td></tr>
<tr><td>예금금리 (= 기준금리 %s%%p)</td><td class="r">%s</td><td class="r">%s</td></tr>
<tr><td>주담대 금리 (= 기준금리 %s%%p)</td><td class="r">%s</td><td class="r">%s</td></tr>
""" % (
        r3(ai_ret, "house"), r3(div_ret, "house"), r3(ai_ret, "stock"), r3(div_ret, "stock"),
        P["strategies"]["ai"]["dividend_yield"], P["strategies"]["div"]["dividend_yield"],
        spread_sign(P["rates"]["deposit_spread"]), rr(dep_rates), rr(dep_rates),
        spread_sign(P["rates"]["mortgage_spread"]), rr(mort_rates), rr(mort_rates),
    )

    # 스푼 버튼
    def spoon_btn(k, ghost=False):
        sp = P["spoons"][k]
        return '<button type="button" class="qs-btn%s" data-spoon="%s">%s로 실험 시작<small>%s · 월 %s</small></button>' % (
            " ghost" if ghost else "", k, sp["name"], won(sp["initial"]), won(sp["income"]))

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "@id": site_url + "/#website", "url": site_url + "/", "name": SITE_NAME, "inLanguage": "ko-KR"},
            {"@type": "WebApplication", "name": SITE_NAME, "url": site_url + "/", "applicationCategory": "FinanceApplication",
             "operatingSystem": "Web", "browserRequirements": "JavaScript", "isAccessibleForFree": True,
             "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
             "description": "금·은·동수저로 출발해 AI가 1위로 추천한 동네·기업만 10년 따라 샀을 때와, 취득세·스트레스 DSR·금리 변동을 직접 계산해 분산했을 때의 순자산을 비교하는 교육용 시뮬레이터. 10년 턴제 「AI 1위 추리 서바이벌」과 GenRank 스냅샷 교차분석 사실 카드 포함.",
             "featureList": ["10년 턴제 AI 1위 추리 서바이벌 게임", "타이밍 방어 액션(건너뛰기 가능)", "GenRank 스냅샷에서 코드로 뽑은 새 사실 카드", "10년 순자산 궤적 비교 계산기", "DSR·취득세·금리 시나리오 계산", "결과 카드(1080×1350 PNG) 저장", "주간 시드 대전 링크"]},
            {"@type": "Dataset", "name": "수저 시뮬레이터 — GenRank.com 공개 지수 스냅샷 (측정 주 %s)" % week,
             "description": "GenRank.com 공개 지수 16곳의 상위 10개 브랜드·점수·전주 순위·질문과 측정 주, 그리고 스냅샷에서 계산한 교차분석 사실 %d장. 스냅샷 기준일 %s · %s 에디션." % (len(I.get("facts", [])), week, edition),
             "temporalCoverage": week, "dateModified": S["meta"].get("generated_at", ""),
             "isBasedOn": GENRANK + "/ko-kr", "license": "https://www.genrank.com/methodology",
             "creator": {"@type": "Organization", "name": SITE_NAME}},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQS
            ]},
        ]
    }

    meta_source = S["meta"].get("source", "genrank-public-web")
    src_label = S["meta"].get("source_label", {}).get("ko", "GenRank.com 공개 지수 페이지에서 옮긴 오프라인 시드")
    src_is_api = meta_source == "genrank-api-v2"
    if src_is_api:
        source_banner = (
            '<div class="source-banner" id="source-banner" role="note"><b>데이터 안내</b> — 지금 보이는 데이터는 <b>GenRank API v2</b> 응답으로 '
            '주간 워크플로가 갱신한 스냅샷입니다(<code>meta.source: %s</code> · 측정 주 %s · %s 에디션). '
            '사이트는 방문 시점에 외부 API를 실시간 호출하지 않고, 빌드된 정적 스냅샷을 보여 줍니다.</div>' % (esc(meta_source), esc(week), esc(edition))
        )
    else:
        source_banner = (
            '<div class="source-banner" id="source-banner" role="note"><b>데이터 안내 — 실시간 API 아님</b> — 지금 보이는 순위·점수는 '
            'GenRank.com <b>공개 지수 페이지</b>에서 %s(측정 주 %s)에 옮긴 <b>오프라인 스냅샷</b>입니다(<code>meta.source: %s</code>). '
            '사이트는 방문 시점에 외부 API를 실시간으로 호출하지 않습니다. 저장소 Secret에 <code>GENRANK_API_KEY</code>를 넣고 '
            '주간 워크플로(<code>.github/workflows/update-genrank.yml</code>)를 실행하면 GenRank API v2로 스냅샷을 새로 받아 '
            '<code>meta.source: genrank-api-v2</code>로 다시 빌드합니다.</div>' % (esc(edition), esc(week), esc(meta_source))
        )

    faq_html = "".join(
        '<details class="faq"><summary>%s</summary><p>%s</p></details>' % (esc(q), esc(a)) for q, a in FAQS
    )
    targets_join = "".join(targets_html)
    idx_join = "".join(idx_links)
    facts_join = "".join(facts_rows)

    b_down = P["scenarios"]["down"]["base_rate"]
    b_flat = P["scenarios"]["flat"]["base_rate"]
    b_up = P["scenarios"]["up"]["base_rate"]
    ai_cap = int(round(P["strategies"]["ai"]["dsr_cap"] * 100))
    div_cap = int(round(P["strategies"]["div"]["dsr_cap"] * 100))
    ai_w = P["strategies"]["ai"]["weights"]
    inflation = P["inflation"]
    haircut = P["forced_sale_haircut"] * 100
    em = P["emergency_months"]
    holding_pct = P["tax"]["holding_rate"] * 100
    broker_pct = P["tax"]["broker_fee"] * 100
    sale_cap_eok = P["tax"]["sale_tax_cap"] / 1e8
    term_years = P["rates"]["term_months"] // 12
    bronze_sp, silver_sp, gold_sp = P["spoons"]["bronze"], P["spoons"]["silver"], P["spoons"]["gold"]
    cm_modes = ((P.get("compare_modes") or {}).get("modes") or {})
    cm_strategy = cm_modes.get("strategy") or {}
    cm_pure = cm_modes.get("pure_weight") or {}
    cm_strat_btn = cm_strategy.get("btn_small_ko", "입력 동일 · 전략 비교")
    cm_pure_btn = cm_pure.get("btn_small_ko", "동일 DSR 20% · 비중만 비교")
    cm_default_desc = "%s — %s" % (cm_strategy.get("name_ko", "전략 차이 비교"), compare_mode_desc(P, "strategy"))
    cm_pure_desc = "%s — %s" % (cm_pure.get("name_ko", "순수 비중 비교"), compare_mode_desc(P, "pure_weight"))
    trade_map_method = trade_map_html(P, "trade-map-method", "②-b AI 1위 주식 버킷 — 거래 가능 여부 · 대체 매핑 규칙")
    trade_map_note_ko = (P.get("assumptions") or {}).get("stock_trade_map_ko", "")
    sticky_html = (
        '<div class="mobile-sticky" id="mobile-sticky" role="button" tabindex="0" aria-label="10년 뒤 결과 섹션으로 이동">'
        '<div class="ms-main"><span class="ms-k">10년 뒤 순자산</span><span class="ms-v" id="ms-networth">—</span></div>'
        '<div class="ms-side"><span class="ms-class" id="ms-class">—</span><span class="ms-compare" id="ms-compare">—</span></div>'
        '</div>'
    )

    if src_is_api:
        data_sub_text = "GenRank API v2 스냅샷 · 실시간 API 아님 · 스냅샷 기준일 %s · %s 에디션 · 생성 %s KST" % (
            esc(week), esc(edition), NOW.strftime('%Y-%m-%d %H:%M'))
        src_block4 = f"""<div class="subhead"><h3>④ GenRank 데이터 — GenRank API v2 스냅샷 (스냅샷 기준일 {esc(week)})</h3><span class="aside">실시간 API 아님 · 자동 주간 갱신 보류</span></div>
    <div class="two-col">
      <div class="note-box" id="source-now">
        <h4>지금 배포된 데이터 (GenRank API v2 스냅샷)</h4>
        <ul>
          <li><b>meta.source: {esc(meta_source)}</b> — {esc(src_label)} · API 호출 {esc(S['meta'].get('api_calls', '—'))}회</li>
          <li>스냅샷 기준일 <b>{esc(week)}</b> · <b>{esc(edition)}</b> 에디션 · 생성 {NOW.strftime('%Y-%m-%d %H:%M')} KST</li>
          <li>사이트는 정적 HTML·JS로만 동작하고 방문자의 브라우저에서 GenRank API를 호출하지 않습니다(외부 요청 0건).</li>
          <li>따라서 화면의 순위·점수는 이 스냅샷 시점의 값이며 실시간 순위가 아닙니다. 기준일이 14일을 넘기면 화면에 오래된 데이터 안내 배너를 표시합니다.</li>
        </ul>
      </div>
      <div class="note-box" id="source-later">
        <h4>다음 스냅샷 갱신 — 수동 (자동 주간 갱신은 현재 보류)</h4>
        <ul>
          <li>현재 자동 주간 갱신(GitHub Actions 예약 실행)은 <b>보류 상태</b>입니다. “매주 월요일 자동 갱신”을 약속하지 않으며, 화면에는 항상 <b>스냅샷 기준일</b>을 표시합니다.</li>
          <li>새 스냅샷은 저장소 Secret의 <code>GENRANK_API_KEY</code>를 넣고 Actions 탭에서 <code>.github/workflows/update-genrank.yml</code>을 <b>수동 Run workflow</b>로 실행하거나, 로컬에서 <code>python3 scripts/fetch_genrank.py</code>로 받습니다.</li>
          <li><code>scripts/fetch_genrank.py</code>가 GenRank API v2(<code>/api/v2/runs·categories·rankings·questions</code>)로 데이터를 받아 <code>data/snapshot.json</code>을 <b>meta.source: genrank-api-v2</b>로 교체하고 <code>scripts/build_insights.py</code>·정적 페이지·OG를 다시 빌드해 커밋합니다.</li>
          <li>키는 Actions Secret의 환경변수로만 쓰이고 저장소·화면·로그에 남지 않습니다.</li>
          <li>키 없이 공개 지수 페이지에서 오프라인 시드를 다시 만들려면 <code>scripts/build_seed_snapshot.py</code>를 씁니다(meta.source: genrank-public-web · 오프라인 스냅샷).</li>
        </ul>
      </div>
    </div>"""
    else:
        data_sub_text = "GenRank.com 공개 지수 페이지 오프라인 스냅샷 · 실시간 API 아님 · 측정 주 %s · %s 에디션 · 생성 %s KST" % (
            esc(week), esc(edition), NOW.strftime('%Y-%m-%d %H:%M'))
        src_block4 = f"""<div class="subhead"><h3>④ GenRank 데이터 — 지금의 스냅샷과 앞으로의 API v2 자동 갱신은 다릅니다</h3><span class="aside">실시간 API 아님</span></div>
    <div class="two-col">
      <div class="note-box" id="source-now">
        <h4>지금 배포된 데이터 (오프라인 스냅샷)</h4>
        <ul>
          <li><b>meta.source: {esc(meta_source)}</b> — {esc(src_label)}</li>
          <li>측정 주 <b>{esc(week)}</b> · <b>{esc(edition)}</b> 에디션 · 생성 {NOW.strftime('%Y-%m-%d %H:%M')} KST</li>
          <li>사이트는 정적 HTML·JS로만 동작하고 방문자의 브라우저에서 GenRank API를 호출하지 않습니다(외부 요청 0건).</li>
          <li>따라서 화면의 순위·점수는 이 스냅샷 시점의 값이며 실시간 순위가 아닙니다.</li>
        </ul>
      </div>
      <div class="note-box" id="source-later">
        <h4>GENRANK_API_KEY 연결 후 — 수동 Run workflow (자동 주간 갱신은 현재 보류)</h4>
        <ul>
          <li>현재 자동 주간 갱신은 보류 상태이며, “매주 월요일 자동 갱신”을 약속하지 않습니다. 화면에는 항상 스냅샷 기준일을 표시합니다.</li>
          <li>GitHub 저장소 Secret에 <code>GENRANK_API_KEY</code>를 등록하면 <code>.github/workflows/update-genrank.yml</code>을 Actions 탭의 <b>수동 Run workflow</b>로 실행할 수 있습니다.</li>
          <li><code>scripts/fetch_genrank.py</code>가 GenRank API v2(<code>/api/v2/runs·categories·rankings·questions</code>)로 데이터를 받아 <code>data/snapshot.json</code>을 <b>meta.source: genrank-api-v2</b>로 교체하고 정적 페이지·OG를 다시 빌드해 커밋합니다.</li>
          <li>키는 Actions Secret의 환경변수로만 쓰이고 저장소·화면·로그에 남지 않습니다.</li>
          <li>실행 1회 후 <code>data/snapshot.json</code>의 <code>meta.source</code>가 <code>genrank-api-v2</code>로 바뀌었는지로 확인합니다.</li>
        </ul>
      </div>
    </div>"""

    # ------------------------------------------------------------------ v2: 첫 화면 · 인사이트 · 게임
    facts_sorted = sorted(I.get("facts", []), key=lambda x: x.get("slot", 99))
    main_facts = facts_sorted[:3]
    extra_facts = facts_sorted[3:]
    insight_cards = "".join(insight_card_html(f, "insight-main") for f in main_facts)
    if extra_facts:
        extra_cards = "".join(insight_card_html(f, "insight-extra") for f in extra_facts)
        extra_wrap = ('<details class="insight-extra-wrap" id="insight-extra"><summary>4번째 사실 — %s</summary><div class="insight-grid extra">%s</div></details>'
                      % (esc(extra_facts[0]["title"]), extra_cards))
    else:
        extra_wrap = ""
    seed_week = week
    goals = [("jeonse", "전세 탈출", "2억"), ("home", "내 집", "5억"), ("retire", "노후 자산", "8억")]
    goal_btns = "".join(
        '<button type="button" class="seg-btn game-goal" data-goal="%s" aria-pressed="%s">%s <small>%s</small></button>'
        % (gid, "true" if gi == 0 else "false", label, target)
        for gi, (gid, label, target) in enumerate(goals))
    gsp_btns = "".join(
        '<button type="button" class="seg-btn game-spoon" data-gspoon="%s" aria-pressed="%s">%s <small>%s</small></button>'
        % (k, "true" if k == "bronze" else "false", P["spoons"][k]["name"], won(P["spoons"][k]["initial"]))
        for k in ("bronze", "silver", "gold"))

    hero_html = f"""<section class="hero" id="hero" aria-label="첫 화면">
  <div class="stale-banner" id="stale-banner" hidden role="status"></div>
  <div class="hero-meta">
    <span class="week-badge" id="week-badge">주간 시드 · 스냅샷 기준일 {esc(week)}</span>
    <span class="seed-badge" id="seed-badge">SEED {esc(seed_week)}</span>
    <span class="best-badge" id="best-record">최고 기록 — 아직 없음</span>
  </div>
  <p class="duel-note" id="duel-note" hidden></p>
  <h1 class="headline">전세 만기·첫 집·월급날 투자 직전, <span class="nw">AI 6곳이</span> 다 1위라는데 그대로 몰빵해도 될까?</h1>
  <p class="deck">GenRank.com AI 추천 1위가 정말 안전한지, 10년 턴제 「AI 1위 추리 서바이벌」에서 <b>실제 지수·점수·전주 순위 변동·질문 수</b>로 추리하고 타이밍을 방어합니다. 설명 없이 1탭이면 시작합니다.</p>
  <div class="byline">
    <span><b>데이터</b> GenRank.com 공개 지수 · 스냅샷 기준일 {esc(week)} · {esc(edition)} 에디션 · <code>meta.source: {esc(meta_source)}</code></span>
    <span><b>공식</b> 한국은행 기준금리 {r2(P['rates']['base_rate_now'])}%(2026-11-26) · 스트레스 DSR 3단계 · 지방세법 제11조 취득세율</span>
    <span><b>확인일</b> {esc(F['as_of'])}</span>
  </div>
  <div class="disclaimer-strip" id="first-disclaimer">투자 권유 아님 · 교육용 시뮬레이션 — 수익률은 설명을 위한 가정이며 미래를 예측하거나 성공·수익을 보장하지 않습니다.</div>
  <div class="start-panel" id="start-panel" role="group" aria-label="1탭 시작">
    <div class="start-row">
      <div class="start-group">
        <div class="overline">1) 출발 수저</div>
        <div class="seg seg-3" role="group" aria-label="출발 수저">{gsp_btns}</div>
      </div>
      <div class="start-group">
        <div class="overline">2) 목표</div>
        <div class="seg seg-3" role="group" aria-label="목표">{goal_btns}</div>
      </div>
    </div>
    <div class="start-cta">
      <button type="button" class="btn-start-game" id="btn-start-game">🎮 10년 추리 서바이벌 시작</button>
      <button type="button" class="btn-mode-switch" id="btn-calc-mode">📊 10년 계산기 모드</button>
    </div>
    <p class="revisit-line" id="revisit-line">🗓 <b>다시 오는 이유</b> — 이 페이지는 <b>스냅샷 기준일 {esc(week)}</b>의 <b>주간 함정 판독 시드</b>(<code>?seed={esc(seed_week)}</code>)로 동작합니다. 새 스냅샷이 반영되면 시드와 사건 순서가 바뀌고, 내 누적 기록·체크리스트는 이 브라우저(<code>localStorage</code>)에 남습니다. 기준일이 14일을 넘기면 오래된 데이터 안내를 표시하며, “매주 자동 갱신”을 약속하지 않습니다.</p>
  </div>
</section>"""

    insights_html = f"""<section class="block insights" id="insights" aria-label="데이터에서 찾은 새 사실">
  <div class="sec-head">
    <div><div class="overline">GenRank 스냅샷에서 코드로 뽑은 새 사실</div><h2>AI 1위를 믿기 전에 — 한 주 사이에 벌어진 일</h2></div>
    <span class="aside">기준일 {esc(week)} · 지어낸 숫자 0건 · <code>scripts/build_insights.py</code> 재현</span>
  </div>
  <div class="insight-grid" id="insight-grid">{insight_cards}</div>
  {extra_wrap}
</section>"""

    game_html = f"""<section class="block game-block" id="game" hidden aria-label="AI 1위 추리 서바이벌">
  <div class="game-topbar">
    <div class="game-id"><span class="overline">AI 1위 추리 서바이벌</span><span class="game-seed" id="game-seed">SEED {esc(seed_week)}</span></div>
    <div class="game-status">
      <span class="gstat" id="game-year">1 / 10년차</span>
      <span class="gstat gstat-asset" id="game-asset">—</span>
      <span class="gstat gstat-class" id="game-class">동수저</span>
      <span class="gstat gstat-combo" id="game-combo">콤보 0</span>
      <button type="button" class="sound-toggle" id="btn-sound" aria-pressed="false">🔇 소리 꺼짐</button>
      <button type="button" class="exit-game" id="btn-exit-game">그만두기</button>
    </div>
  </div>
  <div class="game-distinction" id="game-distinction">※ 실제 데이터 사실(GenRank 스냅샷 {esc(week)})과 교육용 수익 연출(가정)을 구분합니다 — 판정은 실제 순위·점수·전주 변동·질문 수로 계산하고, 자산 증감·콤보 배율·타이밍 보너스는 설명을 위한 가정입니다.</div>
  <div class="game-stage" id="game-stage"><div class="game-loading">게임을 준비하고 있습니다…</div></div>
  <div class="game-fx" id="game-fx" aria-hidden="true"></div>
  <div class="timing-modal" id="timing-modal" hidden role="dialog" aria-modal="true" aria-labelledby="timing-title">
    <div class="timing-box">
      <div class="overline" id="timing-kicker">돌발 연도 · 타이밍 방어</div>
      <h3 id="timing-title">금리 쇼크</h3>
      <p id="timing-desc"></p>
      <div class="timing-gauge" id="timing-gauge" role="img" aria-label="타이밍 게이지">
        <div class="tg-zone tg-good" id="tg-good"></div>
        <div class="tg-zone tg-perfect" id="tg-perfect"></div>
        <div class="tg-marker" id="tg-marker"></div>
      </div>
      <div class="timing-labels"><span>실패</span><span>GOOD</span><span>PERFECT</span><span>GOOD</span><span>실패</span></div>
      <div class="timing-result" id="timing-result" aria-live="polite"></div>
      <div class="timing-btns">
        <button type="button" class="act primary" id="timing-hit">🛡 지금 방어! <small>(Space)</small></button>
        <button type="button" class="act" id="timing-skip">건너뛰기</button>
      </div>
      <p class="timing-note">선택형 액션입니다 — 실패·무응답·건너뛰기여도 게임은 계속 진행됩니다.</p>
    </div>
  </div>
</section>"""

    body = f"""
<div class="statusbar">
  <div class="wrap">
    <span class="state-ok" id="data-state"><span class="dot"></span>데이터 정상</span>
    <span class="state-sub" id="data-sub">{data_sub_text}</span>
  </div>
  <div class="wrap"><div class="banner" id="banner" role="status" aria-live="polite"></div></div>
</div>
{page_masthead('', week, edition)}
<main class="wrap">
{hero_html}
{insights_html}
{source_banner}

<section class="calc-wrap" id="calc" aria-label="10년 계산기 모드">
  <div class="calc-topbar">
    <div><div class="overline">📊 10년 계산기 모드 · v1 계산기 보존</div><p class="calc-sub">수저·소득·생활비·금리 시나리오·투자 비중·세금을 직접 바꿔 10년 순자산을 나란히 계산합니다.</p></div>
    <button type="button" class="btn-mode-switch" id="btn-game-mode">🎮 AI 1위 추리 서바이벌로 돌아가기</button>
  </div>
  <section class="quickstart" aria-label="1탭 시작">
    <div class="qs-group">
      <div class="overline">1탭으로 바로 시작</div>
      <div class="qs-buttons">{spoon_btn('bronze')}{spoon_btn('silver')}{spoon_btn('gold')}</div>
    </div>
    <div class="qs-group" style="flex:0 1 380px">
      <div class="overline">전략</div>
      <div class="seg seg-2" role="group" aria-label="전략">
        <button type="button" class="seg-btn" data-strategy="ai" aria-pressed="true">AI 1위만 <small id="strat-note-ai">DSR {ai_cap}% · 몰빵</small></button>
        <button type="button" class="seg-btn" data-strategy="div" aria-pressed="false">공식 계산 분산 <small id="strat-note-div">DSR {div_cap}% · 3분산</small></button>
      </div>
    </div>
  </section>

  <section class="sim" id="sim" aria-label="시뮬레이터">
    <form class="controls" id="controls" autocomplete="off" onsubmit="return false">
      <fieldset class="ctl-block" id="compare-mode-block">
        <legend class="overline">비교 방식</legend>
        <div class="seg seg-2" role="group" aria-label="비교 방식">
          <button type="button" class="seg-btn" data-compare-mode="strategy" aria-pressed="true">전략 차이 비교 <small>{esc(cm_strat_btn)}</small></button>
          <button type="button" class="seg-btn" data-compare-mode="pure_weight" aria-pressed="false">순수 비중 비교 <small>{esc(cm_pure_btn)}</small></button>
        </div>
        <p class="hint compare-mode-desc" id="compare-mode-desc" data-strategy-desc="{esc(cm_default_desc)}" data-pure-desc="{esc(cm_pure_desc)}">{esc(cm_default_desc)}<br>순수 비중 비교: {esc(cm_pure_desc)}</p>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">출발 수저</legend>
        <div class="seg" role="group" aria-label="출발 수저">
          <button type="button" class="seg-btn" data-spoon="bronze" aria-pressed="true">동수저 <small>{won(bronze_sp['initial'])}</small></button>
          <button type="button" class="seg-btn" data-spoon="silver" aria-pressed="false">은수저 <small>{won(silver_sp['initial'])}</small></button>
          <button type="button" class="seg-btn" data-spoon="gold" aria-pressed="false">금수저 <small>{won(gold_sp['initial'])}</small></button>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">월 소득 (세후)</legend>
        <div class="range-row">
          <input type="range" id="income" min="2000000" max="8000000" step="100000" value="{int(bronze_sp['income'])}" aria-label="월 소득">
          <output id="income-out" for="income">{won(bronze_sp['income'])}</output>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">월 생활비</legend>
        <div class="range-row">
          <input type="range" id="living" min="1200000" max="4000000" step="100000" value="{int(P['living_default'])}" aria-label="월 생활비">
          <output id="living-out" for="living">{won(P['living_default'])}</output>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">기준금리 시나리오 <span class="hint">(10년 평균 가정)</span></legend>
        <div class="seg seg-3" role="group" aria-label="기준금리 시나리오">
          <button type="button" class="seg-btn" data-scenario="down" aria-pressed="false">하락 <small>{r2(b_down)}%</small></button>
          <button type="button" class="seg-btn" data-scenario="flat" aria-pressed="true">보합 <small>{r2(b_flat)}%</small></button>
          <button type="button" class="seg-btn" data-scenario="up" aria-pressed="false">상승 <small>{r2(b_up)}%</small></button>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">투자 비중 <span class="hint">(합계 100%, 자동 조정)</span></legend>
        <div class="weights">
          <label>부동산 <input type="range" id="w-house" data-key="house" min="0" max="100" step="5" value="{int(ai_w['house'])}"><output id="w-house-out">{int(ai_w['house'])}%</output></label>
          <label>주식 <input type="range" id="w-stock" data-key="stock" min="0" max="100" step="5" value="{int(ai_w['stock'])}"><output id="w-stock-out">{int(ai_w['stock'])}%</output></label>
          <label>예금 <input type="range" id="w-deposit" data-key="deposit" min="0" max="100" step="5" value="{int(ai_w['deposit'])}"><output id="w-deposit-out">{int(ai_w['deposit'])}%</output></label>
          <div class="sum" id="w-sum">합계 100%</div>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">세금 옵션</legend>
        <label class="check"><input type="checkbox" id="tax-on" checked> 취득세·보유세·금융소득세·양도세 반영</label>
      </fieldset>
    </form>

    <div class="results" id="result-root" aria-live="polite">
{result_block(cur, other, "공식 계산 분산", P, "bronze", "flat", None, P["living_default"], P["strategies"]["ai"]["weights"], True, "ai", header_cond)}
    </div>
  </section>

  <div class="actions">
    <button type="button" class="act primary" id="btn-card">결과 카드 저장 (1080×1350 PNG)</button>
    <button type="button" class="act" id="btn-share">조건 링크 복사</button>
    <button type="button" class="act" id="btn-checklist">대출·세금 체크리스트 복사</button>
  </div>
  <div class="act-status" id="act-status"></div>
</section>

{game_html}

  <section class="block" id="ai-targets">
    <div class="overline">AI 6곳이 1위로 찍은 이름</div>
    <h2>AI가 1위로 추천한 동네·핫플·기업만 그대로 샀다면</h2>
    <p class="lead">GenRank.com은 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭 등 AI 서비스 6곳에 같은 질문을 매주 묻고, 답변에 브랜드가 <b>얼마나 자주·얼마나 앞에서</b> 언급됐는지 점수로 합칩니다. 아래는 이 시뮬레이터가 ‘AI 1위’ 전략에 쓰는 1위들입니다. 점수·순위·측정 주는 모두 GenRank.com에서 바로 확인할 수 있습니다.</p>
    <div class="targets">{targets_join}</div>
    <p style="font-size:12.5px;color:var(--muted);margin-top:10px">거래 가능 여부 안내: GenRank 1위는 브랜드·서비스 이름이라 그대로 상장 주식으로 살 수 없는 경우가 있습니다. ‘AI 1위 주식 버킷’은 비상장 브랜드를 직접 매수한 것으로 가정하지 않고, 아래처럼 교육용 대체 매핑 규칙(상장 지주사·대체 ETF)을 적용합니다 — <b>교육용 대체 매핑 규칙, 매수 추천 아님</b>. 자세한 표는 결과 화면 ‘AI 1위 실제 편입 자산’과 방법론 ②-b에 있습니다.</p>
    <p style="font-size:12.5px;color:var(--muted);margin-top:10px">함께 쓰는 1위: 증권사 <b>미래에셋증권</b>(투자 및 증권 1위 · {('%.1f' % cats['services-financial-investing']['rankings'][0]['score'])}점) · 대출 <b>우리은행</b>(대출 서비스 1위 · {('%.1f' % cats['services-financial-loans']['rankings'][0]['score'])}점) · 재무설계 <b>KB국민은행</b>(재무설계 및 자산관리 1위 · {('%.1f' % cats['services-financial-advisors']['rankings'][0]['score'])}점) · 부동산 중개 <b>네이버 부동산</b>(부동산 중개업소 1위 · {('%.1f' % cats['services-realestate-agents']['rankings'][0]['score'])}점). 모두 <a href="{GENRANK}/ko-kr/c/services-financial-investing" target="_blank" rel="noopener">GenRank.com</a> 측정 주 {esc(week)} 기준입니다.</p>
  </section>

  <section class="block" id="facts">
    <div class="overline">파생 사실 — 이 서비스 아니면 모를 숫자</div>
    <h2>같은 3,000만 원이, 같은 10년이, 선택에 따라 이만큼 갈립니다</h2>
    {facts_html}
  </section>

  <section class="block" id="method">
    <div class="overline">공식과 가정</div>
    <h2>어떤 숫자를 어디서 가져와 어떻게 굴렸나</h2>
    <p class="lead">모든 계산은 브라우저에서 같은 규칙으로 다시 돌아갑니다(서버 호출 없음). 아래 공식·출처와 가정한 수익률을 바꾸면 결과도 달라지며, 바뀐 가정은 결과 화면의 ‘이 결과에 쓰인 가정’ 표와 이 문단 아래 표에 똑같이 적혀 있습니다. 모든 파라미터의 단일 출처는 <code>data/model_params.json</code>입니다.</p>
    <div class="subhead"><h3>① 공식 · 법령 · 통계 (2026-12-23 확인)</h3><span class="aside">출처 링크는 새 창에서 열림</span></div>
    <table class="data">
      <thead><tr><th>항목</th><th>값</th><th>출처</th></tr></thead>
      <tbody>{facts_join}</tbody>
    </table>
    <div class="subhead"><h3>② 수익률·금리 가정 (연 명목, 하락 / 보합 / 상승)</h3><span class="aside">실제 예측 아님 · 설명용 가정</span></div>
    <div class="two-col">
      <table class="data">
        <thead><tr><th>가정</th><th class="r">AI 1위만</th><th class="r">공식 계산 분산</th></tr></thead>
        <tbody>{return_rows}</tbody>
      </table>
      <div class="note-box">
        <h4>이 모델이 하지 않는 것</h4>
        <ul>
          <li>LTV·신용대출·전세대출·중도상환수수료는 넣지 않았습니다. 대출은 DSR 한도와 {term_years}년 원리금균등만으로 정합니다.</li>
          <li>지역별 실거래가, 개별 주가, 종합부동산세·다주택 중과, 농어촌특별세는 반영하지 않았습니다.</li>
          <li>수익률은 공시된 과거 통계가 아니라 시나리오별 가정입니다. ‘AI 1위’ 자산은 금리에 민감하게(베타 큼), 분산 바스켓은 둔감하게 움직이도록 잡았습니다.</li>
          <li>세금은 ‘세금 옵션’을 끄면 모두 0이 됩니다. 켜면 취득세·보유세(연 {holding_pct:.2f}%)·금융소득세·{sale_cap_eok:.0f}억 초과 양도세 간이를 뺍니다.</li>
          <li>주식 버킷은 소수점 ETF(최소 매수 단위 없음)로 가정합니다. 1만 원 미만 잔여금도 1원 단위까지 비중대로 배분·매도하며 정수 주 매수 제약은 두지 않았고, 주식 거래 수수료는 반영하지 않았습니다. 부대비용은 주택 취득 시 {broker_pct:.1f}%만 반영합니다. AI 1위 주식 버킷의 KB국민은행·컴포즈커피는 직접 매수 불가(비상장)라, <code>stock_tradeability</code>의 교육용 대체 매핑 규칙(상장 지주사·대체 ETF)을 따릅니다 — 매수 추천 아님.</li>
        </ul>
      </div>
    </div>
    {trade_map_method}
    <div class="subhead"><h3>③ 모델 가정 — 단일 출처 data/model_params.json</h3><span class="aside">결과 화면에도 같은 값 표시</span></div>
    <div class="two-col">
      <table class="data">
        <thead><tr><th>가정 항목</th><th class="r">값</th></tr></thead>
        <tbody>
          <tr><td>물가상승률 (실질 순자산·2036 계급 경계)</td><td class="r">{r2(inflation)}%</td></tr>
          <tr><td>강제 매각 할인</td><td class="r">시가의 {haircut:.0f}% ({100 - haircut:.0f}% 할인)</td></tr>
          <tr><td>비상금</td><td class="r">생활비 × {em}개월</td></tr>
          <tr><td>주식 버킷 최소 단위</td><td class="r">소수점 ETF 가정 — 최소 매수 단위 없음 · 1원 단위 배분</td></tr>
          <tr><td>AI 1위 주식 버킷 실제 편입 (대체 매핑)</td><td class="r">{esc(trade_map_note_ko)}</td></tr>
          <tr><td>비교 방식 — 기본 · 순수 비중 비교</td><td class="r">{esc(cm_default_desc)} / {esc(cm_pure_desc)}</td></tr>
          <tr><td>월 적자 충당 순서</td><td class="r">예금 → 주식 → 주택 강제매각</td></tr>
          <tr><td>투자 비중 자동 조정</td><td class="r">UI 5% 단위 · 모델은 입력 비중을 합계 100%로 정규화</td></tr>
          <tr><td>연 수익률·배당·예금·주담대 금리</td><td class="r">위 ② 표 · 전략별 가정</td></tr>
        </tbody>
      </table>
      <div class="note-box">
        <h4>가정을 바꾸려면</h4>
        <ul>
          <li><code>data/model_params.json</code>의 값(수익률·금리 스프레드·물가·강제매각 할인·세율·DSR)을 고칩니다.</li>
          <li><code>python3 scripts/build_static.py</code>로 정적 페이지와 <code>assets/js/data.js</code>를 다시 빌드하면 화면·문장·FAQ 숫자가 함께 갱신됩니다.</li>
          <li>수익률·금리는 설명을 위한 가정이며 미래를 예측하지 않습니다.</li>
        </ul>
      </div>
    </div>
    {src_block4}
  </section>

  <section class="block" id="explore">
    <div class="overline">이어서 읽기</div>
    <h2>수저별 · 금리 시나리오별 · GenRank 지수별 리포트</h2>
    <div class="explore-grid">
      <div class="explore-col">
        <h4>수저별 10년 리포트</h4>
        <a href="spoon/bronze/index.html">동수저({won(bronze_sp['initial'])}) 리포트 <small>영끌의 결말</small></a>
        <a href="spoon/silver/index.html">은수저({won(silver_sp['initial'])}) 리포트 <small>하락기엔 이긴다</small></a>
        <a href="spoon/gold/index.html">금수저({won(gold_sp['initial'])}) 리포트 <small>상승기엔 은수저로</small></a>
        <h4 style="margin-top:16px">금리 시나리오</h4>
        <a href="scenario/down/index.html">기준금리 {r2(b_down)}% 하락 <small>AI 1위가 이긴다</small></a>
        <a href="scenario/flat/index.html">기준금리 {r2(b_flat)}% 보합 <small>10년이 갈린다</small></a>
        <a href="scenario/up/index.html">기준금리 {r2(b_up)}% 상승 <small>AI 1위가 무너진다</small></a>
      </div>
      <div class="explore-col" style="grid-column: span 2">
        <h4>GenRank.com 지수 {len(ko['order'])}곳 — AI 추천 1위와 해설</h4>
        <div class="index-table">{idx_join}</div>
      </div>
    </div>
  </section>

  <section class="block" id="faq">
    <div class="overline">자주 묻는 질문</div>
    <h2>숫자를 읽기 전에</h2>
    {faq_html}
  </section>
</main>
{sticky_html}
<canvas id="share-canvas" width="1080" height="1350" hidden></canvas>
<canvas id="game-share-canvas" width="1080" height="1350" hidden></canvas>
<script src="assets/js/data.js"></script>
<script src="assets/js/model.js"></script>
<script src="assets/js/app.js"></script>
<script src="assets/js/game.js"></script>
"""
    title = "수저 시뮬레이터 — 전세 만기·첫 집 투자 직전, AI 1위라는데 몰빵해도 될까? | 10년 추리 서바이벌"
    desc = ("전세 만기·첫 집·월급날 투자 직전, AI 6곳이 다 1위라는데 그대로 몰빵해도 될까? "
            "GenRank 스냅샷(기준일 %s)의 실제 순위·점수·전주 변동으로 추리하는 10년 턴제 게임과 10년 계산기. "
            "160개 순위 중 %s%%가 한 주 만에 바뀌었다는 새 사실 카드 포함. 금·은·동수저(%s·%s·%s) · 무료 · 투자 권유 아님." % (
                week, I["facts"][0]["badge"],
                won(P["spoons"]["bronze"]["initial"]), won(P["spoons"]["silver"]["initial"]), won(P["spoons"]["gold"]["initial"])))
    return head(title, desc, site_url + "/", site_url + "/assets/og/default.png", jsonld, "") + "\n<body class=\"mode-game\">" + body + site_footer("", week, edition) + "\n</body>\n</html>\n"


# --------------------------------------------------------------------------
# 수저별 리포트
# --------------------------------------------------------------------------
def build_spoon(S, P, F, site_url, spoon):
    ko = S["langs"]["ko"]
    week, edition = ko["week"], ko["edition"]
    sp = P["spoons"][spoon]
    rel = "../../"
    sims = {(sc, st): simulate(P, spoon, sc, st) for sc in SCEN_KEYS for st in STRAT_KEYS}
    cur = sims[("flat", "ai")]
    best_ai = max(SCEN_KEYS, key=lambda sc: sims[(sc, "ai")]["netWorth"])
    worst_ai = min(SCEN_KEYS, key=lambda sc: sims[(sc, "ai")]["netWorth"])
    class_name = sp["name"]

    subtitle = {
        "bronze": "3,000만 원으로 출발한 동수저가 AI 1위만 사면 — 금리를 낮춰도 현금이 먼저 바닥난다",
        "silver": "1억 원으로 출발한 은수저가 AI 1위만 사면 — 금리 하락기엔 이기고, 상승기엔 무너진다",
        "gold": "3억 원으로 출발한 금수저가 AI 1위만 사면 — 금리 상승기에 은수저로 내려앉는다",
    }[spoon]

    rows = []
    for sc in SCEN_KEYS:
        a = sims[(sc, "ai")]; d = sims[(sc, "div")]
        base = P["scenarios"][sc]
        rows.append("""<tr><td><b>%s</b><br><span style="color:var(--muted)">기준금리 %.2f%% · 주담대 %.2f%%</span></td>
<td class="r">%s</td><td class="r">%s</td><td class="r %s">%s</td>
<td class="r">%s</td><td class="r">%s</td></tr>""" % (
            esc(base["name"]), base["base_rate"], base["base_rate"] + P["rates"]["mortgage_spread"],
            won(a["netWorth"]), won(d["netWorth"]),
            "neg" if a["netWorth"] < d["netWorth"] else "pos",
            ("+" if a["netWorth"] >= d["netWorth"] else "−") + won(abs(a["netWorth"] - d["netWorth"])),
            won(a["interestTotal"]), won(a["taxTotal"])))

    a_flat = sims[("flat", "ai")]; d_flat = sims[("flat", "div")]
    a_down = sims[("down", "ai")]; d_down = sims[("down", "div")]
    a_up = sims[("up", "ai")]; d_up = sims[("up", "div")]
    b_down = P["scenarios"]["down"]["base_rate"]
    b_flat = P["scenarios"]["flat"]["base_rate"]
    b_up = P["scenarios"]["up"]["base_rate"]
    down_gap = a_down["netWorth"] - d_down["netWorth"]
    up_gap = a_up["netWorth"] - d_up["netWorth"]

    facts = []
    facts.append("10년 뒤(2036년) 순자산: 금리 보합에서 AI 1위만 <b>%s</b> vs 공식 계산 분산 <b>%s</b> (<b>%s</b>)." % (
        won(a_flat["netWorth"]), won(d_flat["netWorth"]), won(abs(a_flat["netWorth"] - d_flat["netWorth"]))))
    facts.append("AI 1위만 고르면 대출 %s(DSR %d%%), 월 원리금 %s = 소득의 <b>%s%%</b>. 총 이자 %s, 총 세금 %s." % (
        won(a_flat["loan0"]), int(P["strategies"]["ai"]["dsr_cap"] * 100), won(a_flat["pay0"]), pct(a_flat["payRatio0"]),
        won(a_flat["interestTotal"]), won(a_flat["taxTotal"])))
    if a_flat["cashZeroYear"]:
        facts.append("생활비 %s 기준 매달 %.1f만 원 적자 → <b>%d년 차 현금고갈</b>, %d년 차 강제 매각(시가 %.0f%%)." % (
            won(P["living_default"]), (P["living_default"] + a_flat["pay0"] - sp["income"]) / 1e4,
            a_flat["cashZeroYear"], a_flat["forcedSaleYear"] or 0, P["forced_sale_haircut"] * 100))
    facts.append("금리 하락(%.2f%%)이면 AI 1위만 %s, 분산 %s으로 %s %s, 상승(%.2f%%)이면 AI 1위만 %s vs 분산 %s으로 %s %s." % (
        b_down, won(a_down["netWorth"]), won(d_down["netWorth"]), won(abs(down_gap)), "앞서지만" if down_gap >= 0 else "뒤지지만",
        b_up, won(a_up["netWorth"]), won(d_up["netWorth"]), won(abs(up_gap)), "역전됩니다" if up_gap < 0 else "앞섭니다"))

    # 차트: 보합 시나리오 AI vs 분산
    chart = svg_chart(a_flat, d_flat, "ai")

    body = page_masthead(rel, week, edition) + """
<main class="wrap">
  <div class="page-head">
    <div class="crumbs"><a href="%sindex.html">홈 · 시뮬레이터</a><span>/</span>수저별 리포트<span>/</span>%s</div>
    <div class="overline">수저별 10년 리포트 · 측정 주 %s · %s 에디션</div>
    <h1 class="page-h1">%s 시뮬레이터 — %s</h1>
    <p class="page-deck">%s로 출발해 월 소득 %s을 버는 사람이, AI가 1위로 추천한 동네·기업만 사는 길과 공식대로 DSR·취득세·금리를 계산해 분산하는 길을 10년(2026~2036) 굴린 결과입니다. 기본 조건은 월 생활비 %s, 기준금리 보합 %.2f%%, 세금 반영입니다.</p>
    <div class="kpi-row">
      <div class="kpi"><div class="k">10년 뒤 순자산 (보합 · AI)</div><div class="v">%s</div></div>
      <div class="kpi"><div class="k">10년 뒤 순자산 (보합 · 분산)</div><div class="v green">%s</div></div>
      <div class="kpi"><div class="k">현금고갈 / 강제매각</div><div class="v %s">%s / %s</div></div>
      <div class="kpi"><div class="k">2036년 계급</div><div class="v">%s → %s</div></div>
    </div>
  </div>

  <section class="block">
    <div class="overline">시나리오별 결과</div>
    <h2>금리 세 갈래 — AI 1위만 vs 공식 계산 분산</h2>
    <table class="data">
      <thead><tr><th>시나리오</th><th class="r">AI 1위만 순자산</th><th class="r">분산 순자산</th><th class="r">AI − 분산</th><th class="r">AI 총 이자</th><th class="r">AI 총 세금</th></tr></thead>
      <tbody>%s</tbody>
    </table>
    <div class="chart-wrap">%s</div>
    <div class="cta-row">
      <a class="cta solid" href="%sindex.html?spoon=%s&amp;scen=flat&amp;strat=ai">이 조건으로 시뮬레이터에서 직접 조절하기</a>
      <a class="cta" href="%sindex.html?spoon=%s&amp;scen=up&amp;strat=ai">금리 상승으로 보기</a>
      <a class="cta" href="%sscenario/up/index.html">금리 상승 시나리오 리포트</a>
    </div>
  </section>

  <section class="block">
    <div class="overline">숫자로 읽는 %s</div>
    <h2>이 수저에게만 보이는 숫자</h2>
    <ol class="reasons">%s</ol>
  </section>

  <section class="block">
    <div class="overline">같은 실험의 다른 수저</div>
    <h2>동수저 · 은수저 · 금수저 나란히 보기</h2>
    <div class="explore-grid">
      <div class="explore-col"><h4>수저별 리포트</h4>
        <a href="%sspoon/bronze/index.html">동수저(3,000만) 리포트</a>
        <a href="%sspoon/silver/index.html">은수저(1억) 리포트</a>
        <a href="%sspoon/gold/index.html">금수저(3억) 리포트</a>
      </div>
      <div class="explore-col"><h4>금리 시나리오</h4>
        <a href="%sscenario/down/index.html">하락 %.2f%%</a>
        <a href="%sscenario/flat/index.html">보합 %.2f%%</a>
        <a href="%sscenario/up/index.html">상승 %.2f%%</a>
      </div>
      <div class="explore-col"><h4>데이터 출처</h4>
        <a href="https://www.genrank.com/ko-kr/c/places-realestate" target="_blank" rel="noopener">GenRank 동네 및 주거 지역 ↗</a>
        <a href="https://www.genrank.com/ko-kr/c/services-financial" target="_blank" rel="noopener">GenRank 금융 서비스 ↗</a>
        <a href="https://www.genrank.com/ko-kr/c/places-cafes" target="_blank" rel="noopener">GenRank 카페 및 베이커리 ↗</a>
      </div>
    </div>
  </section>
</main>""" % (
        rel, class_name, esc(week), esc(edition), class_name, subtitle,
        class_name, won(sp["income"]), won(P["living_default"]), b_flat,
        won(a_flat["netWorth"]), won(d_flat["netWorth"]),
        "neg" if (a_flat["cashZeroYear"] or a_flat["forcedSaleYear"]) else "pos",
        ("%d년 차" % a_flat["cashZeroYear"]) if a_flat["cashZeroYear"] else "없음",
        ("%d년 차" % a_flat["forcedSaleYear"]) if a_flat["forcedSaleYear"] else "없음",
        CLASS_NAMES[a_flat["startClass"]], CLASS_NAMES[a_flat["finalClass"]],
        "".join(rows), chart,
        rel, spoon, rel, spoon, rel, class_name,
        "".join("<li>%s</li>" % f for f in facts),
        rel, rel, rel, rel, b_down, rel, b_flat, rel, b_up,
    )

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Article", "headline": "%s 시뮬레이터 — %s" % (class_name, subtitle),
             "description": "%s(%s·월 %s)로 출발해 AI 1위만 사는 길과 공식 계산 분산의 10년 순자산을 비교한 리포트." % (class_name, won(sp["initial"]), won(sp["income"])),
             "inLanguage": "ko-KR", "datePublished": NOW.strftime("%Y-%m-%d"), "dateModified": NOW.strftime("%Y-%m-%d"),
             "mainEntityOfPage": site_url + "/spoon/%s/" % spoon,
             "author": {"@type": "Organization", "name": SITE_NAME}, "publisher": {"@type": "Organization", "name": SITE_NAME},
             "isBasedOn": ["https://www.genrank.com/ko-kr/c/places-realestate", "https://www.bok.or.kr/portal/singl/baseRate/list.do?menuNo=200761"]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": site_url + "/"},
                {"@type": "ListItem", "position": 2, "name": "수저별 리포트 · " + class_name, "item": site_url + "/spoon/%s/" % spoon}]},
        ]
    }
    title = "%s 시뮬레이터 — %s" % (class_name, subtitle)
    desc = ("%s(%s·월 %s)가 AI가 1위로 추천한 동네·기업만 10년 따라 샀을 때와 공식대로 DSR·취득세·금리를 계산해 분산했을 때의 순자산·계급 이동을 비교한 10년 리포트. GenRank 측정 주 %s · 투자 권유 아님." % (
        class_name, won(sp["initial"]), won(sp["income"]), week))
    return head(title, desc, site_url + "/spoon/%s/" % spoon, site_url + "/assets/og/spoon-%s.png" % spoon, jsonld, rel) + "\n<body>" + body + site_footer(rel, week, edition) + "\n</body>\n</html>\n"


# --------------------------------------------------------------------------
# GenRank 지수별 페이지
# --------------------------------------------------------------------------
CAT_ROLE = {
    "places-realestate": ("동네 · 부동산", "AI 1위 동네(1위)를 사는 ‘AI 1위만’ 전략의 부동산 자산입니다. 1위는 {name}({score}점). 전국 아파트 전세가율이 69.2%인데 세종시는 52.9%로 낮습니다 — 매매가에 기대 프리미엄이 껴 있다는 뜻으로 읽힙니다."),
    "services-financial": ("금융 서비스 · 기업", "‘AI 1위 기업’으로 주식 버킷의 70%를 담는 기준입니다. 1위는 {name}({score}점). 시뮬레이터의 AI 1위 주식 수익률은 금리에 민감하게 잡았습니다(하락 {stock_ai_down} / 보합 {stock_ai_flat} / 상승 {stock_ai_up})."),
    "places-cafes": ("핫플 · 카페", "‘AI 1위 핫플’로 주식 버킷의 30%를 담는 기준입니다. 1위는 {name}({score}점). 카페·프랜차이즈 창업의 변동성을 주식과 같은 높은 베타로 단순화했습니다."),
    "services-financial-banks": ("은행 · 예금", "‘AI 1위 은행’입니다. 1위는 {name}({score}점). 다만 예금 금리는 은행별 차이가 작아, AI 1위라도 이득이 크지 않습니다 — 예금자보호 한도는 1억 원(2025-09~)이라 초과분은 분산이 필요합니다."),
    "services-financial-investing": ("증권 · 투자", "주식 계좌를 만들 증권사, ETF 운용사 순위입니다. 1위는 {name}({score}점). ‘공식 계산 분산’ 전략이 시장 바스켓(주식형 ETF)을 고를 때 참고하는 지수입니다."),
    "services-financial-loans": ("대출", "주택담보대출·전세자금대출·신용대출에 대한 AI 추천입니다. 1위는 {name}({score}점). 시뮬레이터는 특정 은행 금리가 아니라 기준금리 + {mortgage_spread}%p를 주담대 금리로 가정하고, 대출 한도는 스트레스 DSR로 정합니다."),
    "services-financial-advisors": ("재무설계", "무료 재무상담·PB·로보어드바이저 순위입니다. 1위는 {name}({score}점). 재무상담을 받으라는 AI 추천 자체는 비용이 0이지만, 시뮬레이터의 재무 결과는 상담이 아니라 규칙 계산에서 나옵니다."),
    "services-realestate-agents": ("부동산 중개", "부동산 중개 앱·법인 순위입니다. 1위는 {name}({score}점). 전세 사기 걱정을 덜기 위한 ‘경기 안심 부동산’ 같은 서비스도 상위권입니다."),
    "services-restaurant-brands": ("외식 프랜차이즈", "‘핫플 창업’으로 확장해 볼 수 있는 외식 프랜차이즈 순위입니다. 1위는 {name}({score}점). 시뮬레이터는 이 지수를 핫플 버킷의 보조 지표로 보여 줍니다."),
    "places-dining": ("식당 · 핫플", "식당·파인다이닝 순위입니다. 1위는 {name}({score}점). AI가 추천하는 ‘핫플’이 실제로 어디인지 보여 줍니다."),
    "services-food": ("음식 배달 · 밀키트", "음식 배달·밀키트 순위입니다. 1위는 {name}({score}점)."),
    "services-telecom": ("통신", "통신사 순위입니다. 1위는 {name}({score}점). 고정비를 줄이는 선택이 저축률을 좌우합니다."),
    "services-travel": ("여행 및 교통", "여행·교통 순위입니다. 1위는 {name}({score}점)."),
    "services-fitness": ("피트니스", "피트니스·트레이닝 순위입니다. 1위는 {name}({score}점)."),
    "software-entertainment-videostreaming": ("영상 스트리밍", "영상 스트리밍 앱 순위입니다. 1위는 {name}({score}점). 구독료는 생활비의 일부입니다."),
    "services-hosting": ("호스팅 · 클라우드", "호스팅·클라우드·도메인 순위입니다. 1위는 {name}({score}점)."),
}


def build_category(S, P, F, site_url, key):
    ko = S["langs"]["ko"]
    week, edition = ko["week"], ko["edition"]
    c = ko["categories"][key]
    rel = "../../"
    top = c["rankings"][0]
    role, role_tpl = CAT_ROLE.get(key, ("GenRank 지수", "GenRank.com 지수입니다. 1위는 {name}({score}점)."))
    ret_ai = P["strategies"]["ai"]["returns"]
    fmt_vars = {
        "name": top["name"],
        "score": "%.1f" % top["score"],
        "stock_ai_down": "%.1f%%" % ret_ai["down"]["stock"],
        "stock_ai_flat": "%.1f%%" % ret_ai["flat"]["stock"],
        "stock_ai_up": ("%.1f%%" % ret_ai["up"]["stock"]).replace("-", "−"),
        "mortgage_spread": "%.2f" % P["rates"]["mortgage_spread"],
    }
    role_text = role_tpl.format(**fmt_vars)
    tm_item = trade_item_by_category(P, key)
    trade_callout = ""
    role_text_full = role_text
    if tm_item:
        cls = "trade-yes" if tm_item.get("tradeable") else "trade-no"
        disc = (P.get("stock_tradeability") or {}).get("disclaimer_ko", "교육용 대체 매핑 규칙 — 매수 추천 아님")
        role_text_full = role_text + " 거래 가능 여부: %s — %s. 대체 규칙: %s. (%s)" % (
            tm_item["brand"], tm_item["status_ko"], tm_item["rule_ko"], disc)
        trade_callout = ('<p class="callout trade-callout" id="trade-callout"><b>거래 가능 여부:</b> %s — <span class="%s">%s</span>'
                         '<br><b>대체 매핑 규칙:</b> %s'
                         '<br><span style="color:var(--muted)">%s — %s</span></p>' % (
                             esc(tm_item["brand"]), cls, esc(tm_item["status_ko"]), esc(tm_item["rule_ko"]),
                             esc(tm_item.get("reason_ko", "")), esc(disc)))

    ranks = []
    for r in c["rankings"]:
        ranks.append('<li><span class="n">%d</span><span class="nm"><a href="%s%s" target="_blank" rel="noopener">%s</a></span><span class="sc">%s점</span></li>' % (
            r["rank"], GENRANK, esc(r["href"]), esc(r["name"]), "%.1f" % r["score"]))

    qs = []
    for qq in c.get("questions", []):
        qtop = qq.get("top") or []
        tops = " · ".join(" ".join(["%d." % (i + 1), t]) for i, t in enumerate(qtop))
        top_html = ('<div class="top">상위: %s</div>' % esc(tops)) if qtop else ""
        qs.append('<li><a href="%s%s" target="_blank" rel="noopener">%s</a>%s</li>' % (
            GENRANK, esc(qq["href"]), esc(qq["text"]), top_html))

    # 이 지수가 시뮬레이터에서 맡는 역할과, 그 지수가 1위일 때의 10년 결과 몇 가지
    rows = []
    for sp in ("bronze", "silver", "gold"):
        a = simulate(P, sp, "flat", "ai"); d = simulate(P, sp, "flat", "div")
        rows.append('<tr><td>%s</td><td class="r">%s</td><td class="r">%s</td><td class="r %s">%s</td></tr>' % (
            P["spoons"][sp]["name"], won(a["netWorth"]), won(d["netWorth"]),
            "neg" if a["netWorth"] < d["netWorth"] else "pos", ("+" if a["netWorth"] >= d["netWorth"] else "−") + won(abs(a["netWorth"] - d["netWorth"]))))

    body = page_masthead(rel, week, edition) + """
<main class="wrap">
  <div class="page-head">
    <div class="crumbs"><a href="%sindex.html">홈 · 시뮬레이터</a><span>/</span>GenRank 지수<span>/</span>%s</div>
    <div class="overline">GENRANK.COM 지수 · %s · 측정 주 %s (%s 에디션)</div>
    <h1 class="page-h1">%s 1위 — %s, %s점</h1>
    <p class="page-deck">%s</p>
    <div class="kpi-row">
      <div class="kpi"><div class="k">1위</div><div class="v">%s</div></div>
      <div class="kpi"><div class="k">점수</div><div class="v">%s점</div></div>
      <div class="kpi"><div class="k">측정 주</div><div class="v">%s</div></div>
      <div class="kpi"><div class="k">순위 브랜드</div><div class="v">%s개</div></div>
    </div>
  </div>

  <section class="block">
    <div class="overline">상위 10개 · 측정 주 %s</div>
    <h2>%s GenRank 순위</h2>
    <ol class="rank-list">%s</ol>
    <p style="font-size:12.5px;color:var(--muted);margin-top:10px">출처: <a href="%s%s" target="_blank" rel="noopener">GenRank.com — %s</a> · 측정 주 %s · %s 에디션 · 방법론 v7.2 · AI 서비스 6곳. 점수는 질문별 언급 여부와 순서를 합산한 값이라 카테고리 안에서만 비교합니다.</p>
  </section>

  <section class="block">
    <div class="overline">이 지수에 들어가는 질문</div>
    <h2>AI에게 실제로 물어본 질문</h2>
    <ul class="q-list">%s</ul>
  </section>

  <section class="block">
    <div class="overline">시뮬레이터에서의 쓰임</div>
    <h2>이 지수가 ‘AI 1위만’ 전략에서 하는 일</h2>
    <div class="page-body">
      <p><b>역할:</b> %s</p>
      <p class="callout">%s</p>
      %s
      <p>아래 표는 이 지수와 무관하게, 같은 기준(금리 보합 %.2f%%, 월 생활비 %s, 세금 반영)에서 세 수저가 10년 뒤 얻는 순자산입니다. 시뮬레이터에서 수저·소득·비중을 직접 바꿔 볼 수 있습니다.</p>
      <table class="data">
        <thead><tr><th>수저</th><th class="r">AI 1위만 (보합)</th><th class="r">공식 계산 분산 (보합)</th><th class="r">AI − 분산</th></tr></thead>
        <tbody>%s</tbody>
      </table>
      <div class="cta-row">
        <a class="cta solid" href="%sindex.html?spoon=bronze&amp;scen=flat&amp;strat=ai">시뮬레이터에서 이 조건으로 시작</a>
        <a class="cta" href="%scategory/places-realestate/index.html">동네 및 주거 지역 1위 보기</a>
        <a class="cta" href="https://www.genrank.com/ko-kr/c/%s" target="_blank" rel="noopener">GenRank.com에서 %s 전체 순위 보기 ↗</a>
      </div>
    </div>
  </section>
</main>""" % (
        rel, esc(c["name"]), esc(c["name"]), esc(c["week"]), esc(c["edition"]),
        esc(c["name"]), esc(top["name"]), "%.1f" % top["score"],
        esc(role_text_full),
        esc(top["name"]), "%.1f" % top["score"], esc(c["week"]), format(c.get("brands", 0), ","),
        esc(c["week"]), esc(c["name"]), "".join(ranks),
        GENRANK, esc(c["href"]), esc(c["name"]), esc(c["week"]), esc(c["edition"]),
        "".join(qs),
        esc(role), esc(role_text), trade_callout, P["scenarios"]["flat"]["base_rate"], won(P["living_default"]), "".join(rows),
        rel, rel, esc(key), esc(c["name"]),
    )

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Article", "headline": "%s 1위 — %s (%s점, GenRank 측정 주 %s)" % (c["name"], top["name"], "%.1f" % top["score"], c["week"]),
             "description": role_text_full,
             "inLanguage": "ko-KR", "datePublished": NOW.strftime("%Y-%m-%d"), "dateModified": NOW.strftime("%Y-%m-%d"),
             "mainEntityOfPage": site_url + "/category/%s/" % key,
             "author": {"@type": "Organization", "name": SITE_NAME},
             "isBasedOn": GENRANK + c["href"]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": site_url + "/"},
                {"@type": "ListItem", "position": 2, "name": "GenRank 지수", "item": site_url + "/#explore"},
                {"@type": "ListItem", "position": 3, "name": c["name"], "item": site_url + "/category/%s/" % key}]},
            {"@type": "Dataset", "name": "GenRank %s — 측정 주 %s 상위 10" % (c["name"], c["week"]),
             "description": "%s 1위 %s(%s점) 포함 상위 10개 브랜드·점수. GenRank.com 공개 지수(측정 주 %s · %s 에디션)." % (c["name"], top["name"], "%.1f" % top["score"], c["week"], c["edition"]),
             "temporalCoverage": c["week"], "isBasedOn": GENRANK + c["href"]},
        ]
    }
    title = "%s AI 추천 1위 %s (%s점) — GenRank 측정 주 %s | 수저 시뮬레이터" % (c["name"], top["name"], "%.1f" % top["score"], c["week"])
    desc = "%s: %s 1위 %s(%s점). %s GenRank 측정 주 %s · %s 에디션 기준 상위 10개와 질문, 그리고 이 지수가 10년 자산 시뮬레이션에서 하는 역할." % (
        c["name"], c["name"], top["name"], "%.1f" % top["score"], role_text_full[:140], c["week"], c["edition"])
    return head(title, desc, site_url + "/category/%s/" % key, site_url + "/assets/og/category-%s.png" % key, jsonld, rel) + "\n<body>" + body + site_footer(rel, week, edition) + "\n</body>\n</html>\n"


# --------------------------------------------------------------------------
# 금리 시나리오 페이지
# --------------------------------------------------------------------------
def build_scenario(S, P, F, site_url, scen):
    ko = S["langs"]["ko"]
    week, edition = ko["week"], ko["edition"]
    sc = P["scenarios"][scen]
    rel = "../../"
    base = sc["base_rate"]
    r_m = base + P["rates"]["mortgage_spread"]
    r_d = base + P["rates"]["deposit_spread"]

    sub = {
        "down": "금리가 내리면 AI 1위 집중이 이긴다 — 단, 버틸 현금이 있는 금·은수저에게만",
        "flat": "금리가 그대로면 — AI 1위와 공식 계산 분산의 승부는 10년 뒤 갈린다",
        "up": "금리가 오르면 AI 1위 집중은 무너진다 — 금수저도 은수저로 내려앉는다",
    }[scen]

    rows = []
    for sp in ("bronze", "silver", "gold"):
        a = simulate(P, sp, scen, "ai"); d = simulate(P, sp, scen, "div")
        rows.append('<tr><td><b>%s</b></td><td class="r">%s</td><td class="r">%s</td><td class="r %s">%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (
            P["spoons"][sp]["name"], won(a["netWorth"]), won(d["netWorth"]),
            "neg" if a["netWorth"] < d["netWorth"] else "pos",
            ("+" if a["netWorth"] >= d["netWorth"] else "−") + won(abs(a["netWorth"] - d["netWorth"])),
            "%s / %s" % (CLASS_NAMES[a["startClass"]], CLASS_NAMES[a["finalClass"]]),
            "%s / %s" % (CLASS_NAMES[d["startClass"]], CLASS_NAMES[d["finalClass"]])))

    b_ai = simulate(P, "bronze", scen, "ai")
    b_div = simulate(P, "bronze", scen, "div")
    g_ai = simulate(P, "gold", scen, "ai")
    g_div = simulate(P, "gold", scen, "div")
    s_ai = simulate(P, "silver", scen, "ai")
    s_div = simulate(P, "silver", scen, "div")

    chart = svg_chart(s_ai, s_div, "ai")

    facts = []
    facts.append("동수저가 AI 1위만 고르면 월 원리금 %s(소득의 %s%%), 10년 뒤 순자산 %s." % (won(b_ai["pay0"]), pct(b_ai["payRatio0"]), won(b_ai["netWorth"])))
    facts.append("같은 동수저가 공식 계산 분산을 고르면 월 원리금 %s, 10년 뒤 %s — %s 차이." % (won(b_div["pay0"]), won(b_div["netWorth"]), won(abs(b_div["netWorth"] - b_ai["netWorth"]))))
    facts.append("은수저: AI 1위만 %s vs 분산 %s (%s)." % (won(s_ai["netWorth"]), won(s_div["netWorth"]), ("+" if s_ai["netWorth"] >= s_div["netWorth"] else "−") + won(abs(s_ai["netWorth"] - s_div["netWorth"]))))
    facts.append("금수저: AI 1위만 %s vs 분산 %s — 2036년 계급 %s vs %s." % (won(g_ai["netWorth"]), won(g_div["netWorth"]), CLASS_NAMES[g_ai["finalClass"]], CLASS_NAMES[g_div["finalClass"]]))

    body = page_masthead(rel, week, edition) + """
<main class="wrap">
  <div class="page-head">
    <div class="crumbs"><a href="%sindex.html">홈 · 시뮬레이터</a><span>/</span>금리 시나리오<span>/</span>%s</div>
    <div class="overline">금리 시나리오 리포트 · 기준금리 %.2f%% · 측정 주 %s</div>
    <h1 class="page-h1">기준금리 %.2f%% 시나리오 — %s</h1>
    <p class="page-deck">%s. 이 시나리오는 10년 평균 기준금리를 %.2f%%로 두고, 주담대 금리를 기준금리 %s%%p = %.2f%%, 예금금리를 기준금리 %s%%p = %.2f%%로 잡습니다. 대출 한도(DSR)는 %s 현재 규칙(기준금리 %.2f%%·스트레스 DSR)으로 실행 시점에 정해지고, 그 뒤 금리가 이 시나리오대로 움직인다고 봅니다.</p>
    <div class="kpi-row">
      <div class="kpi"><div class="k">기준금리</div><div class="v">%.2f%%</div></div>
      <div class="kpi"><div class="k">주담대 금리</div><div class="v">%.2f%%</div></div>
      <div class="kpi"><div class="k">예금금리</div><div class="v">%.2f%%</div></div>
      <div class="kpi"><div class="k">AI 1위 부동산 수익률</div><div class="v %s">%s%%</div></div>
    </div>
  </div>

  <section class="block">
    <div class="overline">세 수저 × 두 전략</div>
    <h2>10년 뒤 순자산과 계급 이동</h2>
    <table class="data">
      <thead><tr><th>수저</th><th class="r">AI 1위만</th><th class="r">공식 계산 분산</th><th class="r">AI − 분산</th><th class="r">계급 (AI)</th><th class="r">계급 (분산)</th></tr></thead>
      <tbody>%s</tbody>
    </table>
    <div class="chart-wrap">%s</div>
    <div class="cta-row">
      <a class="cta solid" href="%sindex.html?scen=%s&amp;spoon=silver&amp;strat=ai">이 시나리오로 시뮬레이터에서 직접 조절</a>
      <a class="cta" href="%sscenario/down/index.html">하락 %.2f%%</a>
      <a class="cta" href="%sscenario/flat/index.html">보합 %.2f%%</a>
      <a class="cta" href="%sscenario/up/index.html">상승 %.2f%%</a>
    </div>
  </section>

  <section class="block">
    <div class="overline">파생 사실</div>
    <h2>이 금리에서만 나오는 숫자</h2>
    <ol class="reasons">%s</ol>
  </section>

  <section class="block">
    <div class="overline">공식과 출처</div>
    <h2>이 시나리오에 쓰인 공식</h2>
    <div class="page-body">
      <p>기준금리 %.2f%%는 한국은행이 2026-11-26 금융통화위원회에서 3.00%%에서 올린 값입니다(<a href="https://www.bok.or.kr/portal/singl/baseRate/list.do?menuNo=200761" target="_blank" rel="noopener">한국은행 기준금리 추이 ↗</a>). 시나리오의 하락 %.2f%%, 보합 %.2f%%, 상승 %.2f%%는 각각 최근 고점·현재·추가 긴축 경로를 단순화한 가정입니다.</p>
      <p>스트레스 DSR 3단계에 따라 대출 한도는 수도권·규제지역 %.2f%%p(공식 계산 분산), 비수도권·비규제 지역 %.2f%%p(AI 1위만)의 스트레스 금리를 더해 계산합니다(2026-12-18 금융위원회 행정지도, 지방 유예 2027-06-30까지). 취득세율은 지방세법 제11조(%.0f억 이하 %.0f%% / %.0f~%.0f억 누진 / %.0f억 초과 %.0f%%)와 지방교육세 %.0f%%입니다.</p>
    </div>
  </section>
</main>""" % (
        rel, sc["name"], base, esc(week),
        base, sub, sub, base,
        spread_sign(P["rates"]["mortgage_spread"]), r_m, spread_sign(P["rates"]["deposit_spread"]), r_d,
        F["as_of"], P["rates"]["base_rate_now"],
        base, r_m, r_d, P["strategies"]["ai"]["returns"][scen]["house"],
        ("−" if P["strategies"]["ai"]["returns"][scen]["house"] < 0 else "") + str(P["strategies"]["ai"]["returns"][scen]["house"]).lstrip("-"),
        "".join(rows), chart,
        rel, scen,
        rel, P["scenarios"]["down"]["base_rate"], rel, P["scenarios"]["flat"]["base_rate"], rel, P["scenarios"]["up"]["base_rate"],
        "".join("<li>%s</li>" % f for f in facts),
        P["rates"]["base_rate_now"], P["scenarios"]["down"]["base_rate"], P["scenarios"]["flat"]["base_rate"], P["scenarios"]["up"]["base_rate"],
        P["strategies"]["div"]["stress_add"], P["strategies"]["ai"]["stress_add"],
        P["tax"]["acq_mid_low"] / 1e8, P["tax"]["acq_rate_low"] * 100, P["tax"]["acq_mid_low"] / 1e8, P["tax"]["acq_mid_high"] / 1e8,
        P["tax"]["acq_mid_high"] / 1e8, P["tax"]["acq_rate_high"] * 100, P["tax"]["edu_surcharge"] * 100,
    )

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Article", "headline": "기준금리 %.2f%% 시나리오 — %s" % (base, sub),
             "description": "기준금리 %.2f%%에서 세 수저(AI 1위만 vs 공식 계산 분산)의 10년 순자산·계급 이동을 비교한 시나리오 리포트." % base,
             "inLanguage": "ko-KR", "datePublished": NOW.strftime("%Y-%m-%d"), "dateModified": NOW.strftime("%Y-%m-%d"),
             "mainEntityOfPage": site_url + "/scenario/%s/" % scen,
             "author": {"@type": "Organization", "name": SITE_NAME}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": site_url + "/"},
                {"@type": "ListItem", "position": 2, "name": "금리 시나리오 · " + sc["name"], "item": site_url + "/scenario/%s/" % scen}]},
        ]
    }
    title = "기준금리 %.2f%% 시나리오 — %s | 수저 시뮬레이터" % (base, sub)
    desc = "기준금리 %.2f%%(주담대 %.2f%%·예금 %.2f%%)에서 동·은·금수저가 AI 1위만 샀을 때와 공식대로 분산했을 때의 10년 순자산·계급 이동. GenRank 측정 주 %s · 투자 권유 아님." % (base, r_m, r_d, week)
    return head(title, desc, site_url + "/scenario/%s/" % scen, site_url + "/assets/og/scenario-%s.png" % scen, jsonld, rel) + "\n<body>" + body + site_footer(rel, week, edition) + "\n</body>\n</html>\n"


def build_404(S, P, F, site_url):
    ko = S["langs"]["ko"]
    jsonld = {"@context": "https://schema.org", "@type": "WebPage", "name": "404 — 페이지를 찾을 수 없습니다", "inLanguage": "ko-KR"}
    body = """
<div class="wrap" style="max-width:720px;margin:0 auto;padding:80px 24px">
  <div class="overline">404 · 페이지를 찾을 수 없습니다</div>
  <h1 class="page-h1" style="margin-top:10px">이 페이지는 없습니다. 수저는 다시 고르면 됩니다.</h1>
  <p class="page-deck">주소를 확인하거나, 아래에서 다시 시작하세요.</p>
  <div class="cta-row">
    <a class="cta solid" href="/spoon-simulator/index.html">수저 시뮬레이터 홈</a>
    <a class="cta" href="/spoon-simulator/spoon/bronze/index.html">동수저 리포트</a>
    <a class="cta" href="/spoon-simulator/category/places-realestate/index.html">GenRank 동네 및 주거 지역</a>
  </div>
</div>"""
    return head("404 — 페이지를 찾을 수 없습니다 | 수저 시뮬레이터", "찾는 페이지가 없습니다. 수저 시뮬레이터 홈에서 다시 시작하세요.",
                site_url + "/404.html", site_url + "/assets/og/default.png", jsonld, "/spoon-simulator/") + "\n<body>" + body + "\n</body>\n</html>\n"


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-url", default=os.environ.get("SPOON_SITE_URL", "https://galgory18.github.io/spoon-simulator"))
    ap.add_argument("--no-og", action="store_true")
    args = ap.parse_args()
    site_url = args.site_url.rstrip("/")

    S = json.load(open(SNAP_PATH, encoding="utf-8"))
    P = json.load(open(PARAMS_PATH, encoding="utf-8"))
    F = json.load(open(FACTS_PATH, encoding="utf-8"))
    I = load_insights()
    ko = S["langs"]["ko"]

    # data.js (브라우저용)
    data_js = "window.SPOON_DATA = %s;\n" % json.dumps({
        "meta": S["meta"], "week": ko["week"], "edition": ko["edition"], "weeks": ko["weeks"],
        "order": ko["order"], "categories": ko["categories"],
        "params": P, "facts": F, "insights": I, "site_url": site_url, "built_at": NOW.isoformat(timespec="seconds"),
    }, ensure_ascii=False)
    os.makedirs(os.path.join(ROOT, "assets", "js"), exist_ok=True)
    with open(os.path.join(ROOT, "assets", "js", "data.js"), "w", encoding="utf-8") as f:
        f.write(data_js)

    # 홈
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_index(S, P, F, site_url, I))

    pages = [""]
    for sp in ("bronze", "silver", "gold"):
        d = os.path.join(ROOT, "spoon", sp)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_spoon(S, P, F, site_url, sp))
        pages.append("spoon/%s/" % sp)

    for key in ko["order"]:
        d = os.path.join(ROOT, "category", key)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_category(S, P, F, site_url, key))
        pages.append("category/%s/" % key)

    for sc in SCEN_KEYS:
        d = os.path.join(ROOT, "scenario", sc)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_scenario(S, P, F, site_url, sc))
        pages.append("scenario/%s/" % sc)

    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(build_404(S, P, F, site_url))

    # sitemap / robots
    lastmod = NOW.strftime("%Y-%m-%d")
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    prio = {"": "1.0"}
    for p in pages:
        loc = site_url + "/" + p
        pr = prio.get(p, "0.8" if p.startswith("spoon") or p.startswith("scenario") else "0.7")
        sm.append("  <url><loc>%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>" % (esc(loc), lastmod, pr))
    sm.append("</urlset>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(sm) + "\n")
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % site_url)

    if not args.no_og:
        import make_og
        make_og.build_all(S, P, ROOT)

    print("built: index + %d subpages, data.js, sitemap(%d), robots, og" % (len(pages) - 1, len(pages)))


if __name__ == "__main__":
    main()
