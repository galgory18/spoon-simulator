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


def compare_line_html(cur, other, other_label):
    gap = cur["netWorth"] - other["netWorth"]
    if gap >= 0:
        b = '<b class="pos">%s 앞섰습니다</b>' % won(abs(gap))
    else:
        b = '<b class="neg">%s 뒤졌습니다</b>' % won(abs(gap))
    return '같은 조건에서 <b>%s</b>이면 %s — %s' % (
        esc(other_label), esc(won(other["netWorth"])), b)


def ledger_cells_html(cur):
    cells = []
    cells.append(("월 원리금 / 소득", "%.1f<small>%%</small> · %s" % (cur["payRatio0"], esc(won(cur["pay0"]))), "neg" if cur["payRatio0"] >= 30 else ""))
    cells.append(("10년 총 이자", esc(won(cur["interestTotal"])), "neg" if cur["interestTotal"] > 0 else ""))
    cells.append(("총 세금 (취득·보유·금융·양도)", esc(won(cur["taxTotal"])), ""))
    cells.append(("순자산 배수", "×%.2f" % cur["multiple"], "pos" if cur["multiple"] >= 1.25 else ""))
    cells.append(("실질 순자산 (물가 2.4% 보정)", esc(won(cur["realNetWorth"])), ""))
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
    out = ['<table class="data"><thead><tr><th>항목</th><th class="r">이번 선택</th><th class="r">%s (같은 조건)</th></tr></thead><tbody>' % esc(other_label)]
    for k, a, b, c in rows:
        out.append('<tr><td>%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (esc(k), esc(a), esc(b)))
    out.append("</tbody></table>")
    return "".join(out)


def reasons_list(cur, other, other_label, P, spoon, scenario, income, living, weights, tax_on, cur_strategy):
    """숫자로 읽는 이유 — 현재 입력에서 계산된 문장."""
    st = P["strategies"][cur_strategy]
    if income is None:
        income = P["spoons"][spoon]["income"]
    if living is None:
        living = P["living_default"]
    out = []
    # 같은 조건에서 반대 전략(시나리오 'up' 등) 계산
    other_strategy = "div" if cur_strategy == "ai" else "ai"
    othersim = "div" if cur_strategy == "ai" else "ai"

    if cur_strategy == "ai":
        out.append("AI 1위만 고르면 <b>DSR %d%% 한도</b>까지 대출을 받습니다: 대출 %s · 주택 매수가 %s (자기자본 %s + 대출). 월 원리금은 %s으로 소득의 <b>%s%%</b>." % (
            int(st["dsr_cap"] * 100), won(cur["loan0"]), won(cur["price0"]), won(cur["down0"]), won(cur["pay0"]), pct(cur["payRatio0"])))
        if cur["cashZeroYear"]:
            out.append("생활비 %s을 더하면 매달 <b>%.1f만 원 적자</b> — 3개월치 비상금이 <b>%d년 차에 바닥납니다(현금고갈)</b>." % (
                won(living), (living + cur["pay0"] - income) / 1e4, cur["cashZeroYear"]))
        else:
            out.append("생활비 %s을 더해도 매달 흑자 — 비상금 3개월치로 버티며 대출을 갚아 나갑니다." % won(living))
        if cur["forcedSaleYear"]:
            out.append("%d년 차에는 유동자산이 모두 바닥나 <b>주택이 시가의 85%%로 강제 매각</b>됩니다. 대출을 상환하고 남은 돈은 예금으로 들어갑니다." % cur["forcedSaleYear"])
        if cur["finalClass"] != cur["startClass"] or True:
            gap = cur["netWorth"] - other["netWorth"]
            out.append("10년 뒤 순자산은 %s — 같은 조건에서 %s이었다면 %s (%s%s)." % (
                won(cur["netWorth"]), esc(other_label), won(other["netWorth"]),
                "+" if gap >= 0 else "−", won(abs(gap))))
    else:
        out.append("공식 계산 분산은 <b>DSR %d%% 자율 한도</b>로 대출을 조입니다: 대출 %s · 주택 %s · 월 원리금 %s(소득의 %s%%)." % (
            int(st["dsr_cap"] * 100), won(cur["loan0"]), won(cur["price0"]), won(cur["pay0"]), pct(cur["payRatio0"])))
        out.append("비상금 3개월치(%s)를 떼고 <b>부동산 %d%% · 주식 %d%% · 예금 %d%%</b>로 3분산, ISA로 금융소득 200만 원까지 비과세(초과 9.9%%)로 둡니다." % (
            won(P["emergency_months"] * living), round(weights[0]), round(weights[1]), round(weights[2])))
        gap = cur["netWorth"] - other["netWorth"]
        out.append("10년 뒤 순자산은 %s — 같은 조건에서 %s이었다면 %s (%s%s)." % (
            won(cur["netWorth"]), esc(other_label), won(other["netWorth"]),
            "+" if gap >= 0 else "−", won(abs(gap))))

    # 금리 민감도
    up = simulate(P, spoon, "up", cur_strategy, income, living, weights, tax_on)
    if scenario == "up":
        up = cur
        delta = cur["netWorth"] - other["netWorth"]
        out.append("금리 상승(4.50%% · 주담대 5.95%%) 시나리오에서는 월 원리금이 %s(소득의 %s%%)까지 오르고, 10년 뒤 순자산은 %s입니다." % (
            won(cur["pay0"]), pct(cur["payRatio0"]), won(cur["netWorth"])))
    else:
        chg = (up["netWorth"] / cur["netWorth"] - 1) * 100 if cur["netWorth"] > 0 else 0
        out.append("금리를 4.50%%로 올리면(+1.25%%p) 월 원리금이 %s(소득의 %s%%)로 뛰고, 10년 뒤 순자산은 %s — 지금보다 <b>%s%%</b> 변합니다." % (
            won(up["pay0"]), pct(up["payRatio0"]), won(up["netWorth"]), pct(chg).replace("-", "−")))
    return "".join("<li>%s</li>" % s for s in out)


def result_block(cur, other, other_label, P, spoon, scenario, income, living, weights, tax_on, cur_strategy, header_cond):
    cur_col_cls = "brick" if cur_strategy == "ai" else "green"
    cur_label = "AI 1위만" if cur_strategy == "ai" else "공식 계산 분산"
    return """
<div class="result-head">
  <div class="overline">10년 뒤(2036년) 순자산 · <b>%s</b></div>
  <div class="big-number" id="nw-big">%s<span class="unit">%s</span></div>
  <div class="class-move" id="class-move">%s</div>
  <p class="compare-line" id="compare-line">%s</p>
</div>
<div class="chart-wrap">
  <div class="chart-head">
    <div class="overline">10년 순자산 궤적 (2026 → 2036)</div>
    <div class="legend"><span><i class="%s"></i>이번 선택: %s</span><span><i class="dash"></i>비교: %s</span></div>
  </div>
  %s
</div>
<div class="ledger-grid">%s</div>
<div class="subhead"><h3>2036년 결산표</h3><span class="aside">같은 조건, 전략만 바꿔 비교</span></div>
%s
<div class="subhead"><h3>숫자로 읽는 이유</h3><span class="aside">입력값에서 바로 계산</span></div>
<ol class="reasons" id="reasons">%s</ol>
""" % (
        esc(header_cond),
        esc(_won_parts(cur["netWorth"])[0]), esc(_won_parts(cur["netWorth"])[1]),
        class_move_html(cur, P),
        compare_line_html(cur, other, other_label),
        cur_col_cls, esc(cur_label), esc(other_label),
        svg_chart(cur, other, cur_strategy),
        ledger_cells_html(cur),
        breakdown_html(cur, other, other_label),
        reasons_list(cur, other, other_label, P, spoon, scenario, income, living, weights, tax_on, cur_strategy),
    )


# --------------------------------------------------------------------------
# 홈 페이지
# --------------------------------------------------------------------------
def build_index(S, P, F, site_url):
    ko = S["langs"]["ko"]
    cats = ko["categories"]
    week, edition = ko["week"], ko["edition"]
    default = dict(spoon="bronze", scenario="flat", strategy="ai", income=None, living=P["living_default"],
                   weights=P["strategies"]["ai"]["weights"], tax_on=True)
    cur = simulate(P, "bronze", "flat", "ai")
    other = simulate(P, "bronze", "flat", "div")
    header_cond = "동수저 · 금리 보합 3.25% · AI 1위만"

    cat = lambda k: cats[k]
    def leader(k, i=0):
        c = cats[k]
        return c["rankings"][i]

    # AI 1위 자산
    def trow(kind, cat_key, rank_idx, desc, note):
        c = cats[cat_key]
        r = c["rankings"][rank_idx]
        href = GENRANK + c["href"]
        qhref = GENRANK + c["questions"][0]["href"] if c.get("questions") else href
        return """<div class="target-row">
  <div class="kind">%s</div>
  <div class="name">%s<small>%s</small></div>
  <div class="score"><b>%s</b>%s</div>
  <div class="meta">%s · <a href="%s" target="_blank" rel="noopener">GenRank.com %s 지수 ↗</a> · 측정 주 %s (%s 에디션)</div>
</div>""" % (
            esc(kind), esc(r["name"]), esc(desc), ("%.1f" % r["score"]) if r.get("score") is not None else "—",
            "점", note, esc(href), esc(c["name"]), esc(c.get("week", week)), esc(c.get("edition", edition)))

    targets_html = []
    targets_html.append(trow("동네 · 부동산", "places-realestate", 0,
                             "동네 및 주거 지역 1위", "‘%s’ 1위" % cats["places-realestate"]["questions"][0]["text"]))
    targets_html.append(trow("기업 · 주식", "services-financial", 0,
                             "금융 서비스 1위", "주식 버킷의 70% 가정"))
    targets_html.append(trow("핫플 · 주식", "places-cafes", 0,
                             "카페 및 베이커리 1위", "주식 버킷의 30% 가정"))
    targets_html.append(trow("은행 · 예금", "services-financial-banks", 0,
                             "은행 및 뱅킹 1위", "예금 금리는 은행별 비슷 — 안전성 기준"))

    # 16개 지수 표
    idx_links = []
    for key in ko["order"]:
        c = cats[key]
        top = c["rankings"][0]
        idx_links.append('<a href="category/%s/index.html"><span class="nm">%s</span><span class="rk"><b>%s</b> %s점</span></a>' % (
            esc(key), esc(c["name"]), esc(top["name"]), ("%.1f" % top["score"])))

    # 파생 사실 (기본 상태 기준 + 교차 시나리오)
    dd = simulate(P, "bronze", "down", "ai"); dv = simulate(P, "bronze", "down", "div")
    sd_ai = simulate(P, "silver", "down", "ai"); sd_div = simulate(P, "silver", "down", "div")
    su = simulate(P, "silver", "up", "ai"); sv = simulate(P, "silver", "up", "div")
    facts_html = """
<div class="fact-list">
  <div class="fact"><div class="fnum brick">2년 차 현금고갈</div>
    <p>동수저(3,000만)가 AI 1위 동네(세종시)에 DSR 40%%까지 영끌하면 대출 %s, 월 원리금 %s(소득의 %s%%). 생활비를 더하면 매달 %.1f만 원 적자라 3개월 비상금이 %d년 차에 바닥나고, %d년 차에 강제 매각됩니다.</p>
    <div class="src">기본 조건: 동수저 · 금리 보합 3.25%% · AI 1위만 · 월 소득 260만 · 생활비 200만</div></div>
  <div class="fact"><div class="fnum green">하락기 %s</div>
    <p>금리가 2.50%%로 내리면 은수저의 AI 1위 집중은 %s — 같은 조건 분산(%s)보다 %s 앞섭니다. 반대로 4.50%%로 오르면 AI 1위 집중은 %s으로 주저앉아 분산(%s)에 %s 뒤집니다.</p>
    <div class="src">은수저 · 월 소득 350만 · 생활비 200만 기준</div></div>
  <div class="fact"><div class="fnum">52.9%%</div>
    <p>AI 1위 동네 세종시의 아파트 전세가율은 52.9%% — 전국(69.2%%)보다 16.3%%p 낮습니다. 매매가에 ‘기대 프리미엄’이 그만큼 껴 있다는 뜻으로 읽을 수 있습니다.</p>
    <div class="src">KOSIS·한국부동산원 「매매가격 대비 전세가격비」 2026-10 · <a href="https://www.agongmap.co.kr/jeonse-ratio/" target="_blank" rel="noopener">출처 보기 ↗</a></div></div>
  <div class="fact"><div class="fnum">15.4%% vs 9.9%%</div>
    <p>금투세는 폐지됐습니다. 국내 주식 매매차익은 비과세, 대신 배당·이자는 15.4%% 원천징수 — ISA 계좌면 200만 원까지 비과세, 초과분은 9.9%%만 냅니다.</p>
    <div class="src">소득세법 제87조의2 삭제(2024-12-31) · 조세특례제한법 제91조의18</div></div>
</div>""" % (
        won(cur["loan0"]), won(cur["pay0"]), pct(cur["payRatio0"]), (2000000 + cur["pay0"] - 2600000) / 1e4,
        cur["cashZeroYear"] or 0, cur["forcedSaleYear"] or 0,
        ("+" if sd_ai["netWorth"] >= sd_div["netWorth"] else "−") + won(abs(sd_ai["netWorth"] - sd_div["netWorth"])),
        won(sd_ai["netWorth"]), won(sd_div["netWorth"]), won(abs(sd_ai["netWorth"] - sd_div["netWorth"])),
        won(su["netWorth"]), won(sv["netWorth"]), won(abs(su["netWorth"] - sv["netWorth"])),
    )

    # 방법론: 공식 표
    facts_rows = []
    for it in F["items"]:
        facts_rows.append('<tr><td><b>%s</b><br><span style="color:var(--muted)">%s</span></td><td>%s</td><td><a href="%s" target="_blank" rel="noopener">%s ↗</a></td></tr>' % (
            esc(it["title"]), esc(it["note"]), esc(it["value"]), esc(it["url"]), esc(it["source"])))

    # 수익률 가정 표
    ai_ret = P["strategies"]["ai"]["returns"]; div_ret = P["strategies"]["div"]["returns"]
    def r3(d):
        return "%s%% / %s%% / %s%%" % (d["down"]["house"], d["flat"]["house"], d["up"]["house"])
    def r3s(d):
        return "%s%% / %s%% / %s%%" % (d["down"]["stock"], d["flat"]["stock"], d["up"]["stock"])
    dr = P["scenarios"]["down"]["base_rate"] + P["rates"]["deposit_spread"]
    fr = P["scenarios"]["flat"]["base_rate"] + P["rates"]["deposit_spread"]
    ur = P["scenarios"]["up"]["base_rate"] + P["rates"]["deposit_spread"]
    return_rows = """
<tr><td>부동산 (연 명목, 임대 포함)</td><td class="r">%s</td><td class="r">%s</td></tr>
<tr><td>주식 (연 명목, 배당 포함)</td><td class="r">%s</td><td class="r">%s</td></tr>
<tr><td>배당수익률</td><td class="r">%s%%</td><td class="r">%s%%</td></tr>
<tr><td>예금금리 (= 기준금리 − 0.25%%p)</td><td class="r">%s%% / %s%% / %s%%</td><td class="r">%s%% / %s%% / %s%%</td></tr>
<tr><td>주담대 금리 (= 기준금리 + 1.45%%p)</td><td class="r">%s%% / %s%% / %s%%</td><td class="r">%s%% / %s%% / %s%%</td></tr>
""" % (
        r3(ai_ret), r3(div_ret), r3s(ai_ret), r3s(div_ret), P["strategies"]["ai"]["dividend_yield"], P["strategies"]["div"]["dividend_yield"],
        dr, fr, ur, dr, fr, ur,
        dr + P["rates"]["mortgage_spread"], fr + P["rates"]["mortgage_spread"], ur + P["rates"]["mortgage_spread"],
        dr + P["rates"]["mortgage_spread"], fr + P["rates"]["mortgage_spread"], ur + P["rates"]["mortgage_spread"],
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
             "description": "금·은·동수저로 출발해 AI가 1위로 추천한 동네·기업만 10년 따라 샀을 때와, 취득세·스트레스 DSR·금리 변동을 직접 계산해 분산했을 때의 순자산을 비교하는 교육용 시뮬레이터.",
             "featureList": ["10년 순자산 궤적 비교", "DSR·취득세·금리 시나리오 계산", "결과 카드(1080×1350 PNG) 저장", "조건 공유 URL"]},
            {"@type": "Dataset", "name": "수저 시뮬레이터 — GenRank.com 공개 지수 스냅샷 (측정 주 %s)" % week,
             "description": "GenRank.com 공개 지수 16곳의 상위 10개 브랜드·점수·질문과 측정 주. 측정 주 %s · %s 에디션." % (week, edition),
             "temporalCoverage": week, "dateModified": S["meta"].get("generated_at", ""),
             "isBasedOn": GENRANK + "/ko-kr", "license": "https://www.genrank.com/methodology",
             "creator": {"@type": "Organization", "name": SITE_NAME}},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": "AI 1위만 사면 정말 금리 하락기엔 이기나요?",
                 "acceptedAnswer": {"@type": "Answer", "text": "이 시뮬레이터의 가정에서는 그렇습니다. 금리 하락(2.50%%) 시나리오에서 은수저의 AI 1위 집중은 10년 뒤 %s, 공식 계산 분산은 %s로 AI 쪽이 앞섭니다. 반대로 금리 상승(4.50%%) 시나리오에서는 %s 대 %s로 뒤집힙니다. 다만 수익률은 가정이며 실제 예측이 아닙니다." % (won(dd["netWorth"]), won(dv["netWorth"]), won(su["netWorth"]), won(sv["netWorth"]))}},
                {"@type": "Question", "name": "왜 동수저는 금리를 낮춰도 AI 1위만 사면 지나요?",
                 "acceptedAnswer": {"@type": "Answer", "text": "DSR 40%% 한도까지 대출을 받으면 월 원리금이 소득의 %s%%에 이르고, 생활비를 더하면 매달 적자가 나 비상금이 %d년 차에 바닥나기 때문입니다. 같은 조건에서 DSR 20%%로 아끼고 분산하면 10년 뒤 %s입니다." % (pct(cur["payRatio0"]), cur["cashZeroYear"] or 0, won(other["netWorth"]))}},
                {"@type": "Question", "name": "숫자는 어디서 오나요?",
                 "acceptedAnswer": {"@type": "Answer", "text": "순위·점수·측정 주는 GenRank.com 공개 지수 페이지에서 옮긴 스냅샷(측정 주 %s · %s 에디션)이고, 금리·세금·DSR 규칙은 한국은행·금융위원회·지방세법 등 공개 자료를 2026-12-23에 확인해 반영했습니다." % (week, edition)}},
                {"@type": "Question", "name": "실제 투자 조언인가요?",
                 "acceptedAnswer": {"@type": "Answer", "text": "아닙니다. 투자 권유가 아닌 교육용 비교 시뮬레이션입니다. 세금·대출 한도는 간이 계산이므로 실제 계약 전 금융기관·세무 전문가의 확인이 필요합니다."}},
                {"@type": "Question", "name": "수저별 출발 조건과 계급 기준은 무엇인가요?",
                 "acceptedAnswer": {"@type": "Answer", "text": "동수저 3,000만 원·월 260만, 은수저 1억 원·월 350만, 금수저 3억 원·월 550만(세후 소득 가정)으로 출발합니다. 2026년 계급 경계는 금 3억·은 1억, 2036년 경계는 물가 2.4%를 곱한 금 3.8억·은 1.27억입니다."}}
            ]},
        ]
    }

    body = ("""
<div class="statusbar">
  <div class="wrap">
    <span class="state-ok" id="data-state"><span class="dot"></span>데이터 정상</span>
    <span class="state-sub" id="data-sub">GenRank.com 공개 지수 스냅샷 · 측정 주 %s · %s 에디션 · 생성 %s KST</span>
  </div>
  <div class="wrap"><div class="banner" id="banner" role="status" aria-live="polite"></div></div>
</div>
""" % (esc(week), esc(edition), NOW.strftime("%Y-%m-%d %H:%M"))) + page_masthead("", week, edition) + """
<main class="wrap">
  <h1 class="headline">금·은·동수저로 출발해, AI가 1위로 추천한 동네·기업만 사면 10년 뒤 얼마 남을까?</h1>
  <p class="deck">GenRank.com은 AI 서비스 6곳에 매주 묻습니다. <i>가장 살기 좋은 동네</i>, <i>주거래 은행</i>, <i>주식 계좌 만들 증권사</i>는 어디인지. 그 1위만 10년 따라 샀을 때와, 취득세·스트레스 DSR·금리 변동을 직접 계산해 분산했을 때의 순자산을 2026년에서 2036년까지 같은 규칙으로 나란히 굴려 봅니다.</p>
  <div class="byline">
    <span><b>데이터</b> GenRank.com 공개 지수 · 측정 주 %s · %s 에디션</span>
    <span><b>공식</b> 한국은행 기준금리 3.25%%(2026-11-26) · 스트레스 DSR 3단계 · 지방세법 제11조 취득세율</span>
    <span><b>확인일</b> %s</span>
  </div>
  <div class="disclaimer-strip">투자 권유 아님 · 교육용 비교 시뮬레이션 — 수익률과 금리는 설명을 위한 가정이며 미래를 예측하지 않습니다.</div>

  <section class="quickstart" aria-label="1탭 시작">
    <div class="qs-group">
      <div class="overline">1탭으로 바로 시작</div>
      <div class="qs-buttons">%s%s%s</div>
    </div>
    <div class="qs-group" style="flex:0 1 380px">
      <div class="overline">전략</div>
      <div class="seg seg-2" role="group" aria-label="전략">
        <button type="button" class="seg-btn" data-strategy="ai" aria-pressed="true">AI 1위만 <small>DSR 40%% · 몰빵</small></button>
        <button type="button" class="seg-btn" data-strategy="div" aria-pressed="false">공식 계산 분산 <small>DSR 20%% · 3분산</small></button>
      </div>
    </div>
  </section>

  <section class="sim" id="sim" aria-label="시뮬레이터">
    <form class="controls" id="controls" autocomplete="off" onsubmit="return false">
      <fieldset class="ctl-block">
        <legend class="overline">출발 수저</legend>
        <div class="seg" role="group" aria-label="출발 수저">
          <button type="button" class="seg-btn" data-spoon="bronze" aria-pressed="true">동수저 <small>3,000만</small></button>
          <button type="button" class="seg-btn" data-spoon="silver" aria-pressed="false">은수저 <small>1억</small></button>
          <button type="button" class="seg-btn" data-spoon="gold" aria-pressed="false">금수저 <small>3억</small></button>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">월 소득 (세후)</legend>
        <div class="range-row">
          <input type="range" id="income" min="2000000" max="8000000" step="100000" value="2600000" aria-label="월 소득">
          <output id="income-out" for="income">260만 원</output>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">월 생활비</legend>
        <div class="range-row">
          <input type="range" id="living" min="1200000" max="4000000" step="100000" value="2000000" aria-label="월 생활비">
          <output id="living-out" for="living">200만 원</output>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">기준금리 시나리오 <span class="hint">(10년 평균 가정)</span></legend>
        <div class="seg seg-3" role="group" aria-label="기준금리 시나리오">
          <button type="button" class="seg-btn" data-scenario="down" aria-pressed="false">하락 <small>2.50%%</small></button>
          <button type="button" class="seg-btn" data-scenario="flat" aria-pressed="true">보합 <small>3.25%%</small></button>
          <button type="button" class="seg-btn" data-scenario="up" aria-pressed="false">상승 <small>4.50%%</small></button>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">투자 비중 <span class="hint">(합계 100%%, 자동 조정)</span></legend>
        <div class="weights">
          <label>부동산 <input type="range" id="w-house" data-key="house" min="0" max="100" step="5" value="70"><output id="w-house-out">70%%</output></label>
          <label>주식 <input type="range" id="w-stock" data-key="stock" min="0" max="100" step="5" value="25"><output id="w-stock-out">25%%</output></label>
          <label>예금 <input type="range" id="w-deposit" data-key="deposit" min="0" max="100" step="5" value="5"><output id="w-deposit-out">5%%</output></label>
          <div class="sum" id="w-sum">합계 100%%</div>
        </div>
      </fieldset>
      <fieldset class="ctl-block">
        <legend class="overline">세금 옵션</legend>
        <label class="check"><input type="checkbox" id="tax-on" checked> 취득세·보유세·금융소득세·양도세 반영</label>
      </fieldset>
    </form>

    <div class="results" id="result-root" aria-live="polite">
%s
    </div>
  </section>

  <div class="actions">
    <button type="button" class="act primary" id="btn-card">결과 카드 저장 (1080×1350 PNG)</button>
    <button type="button" class="act" id="btn-share">조건 링크 복사</button>
    <button type="button" class="act" id="btn-checklist">대출·세금 체크리스트 복사</button>
  </div>
  <div class="act-status" id="act-status"></div>

  <section class="block" id="ai-targets">
    <div class="overline">AI 6곳이 1위로 찍은 이름</div>
    <h2>AI가 1위로 추천한 동네·핫플·기업만 그대로 샀다면</h2>
    <p class="lead">GenRank.com은 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭 등 AI 서비스 6곳에 같은 질문을 매주 묻고, 답변에 브랜드가 <b>얼마나 자주·얼마나 앞에서</b> 언급됐는지 점수로 합칩니다. 아래는 이 시뮬레이터가 ‘AI 1위’ 전략에 쓰는 1위들입니다. 점수·순위·측정 주는 모두 GenRank.com에서 바로 확인할 수 있습니다.</p>
    <div class="targets">%s</div>
    <p style="font-size:12.5px;color:var(--muted);margin-top:10px">함께 쓰는 1위: 증권사 <b>미래에셋증권</b>(투자 및 증권 1위 · %s점) · 대출 <b>우리은행</b>(대출 서비스 1위 · %s점) · 재무설계 <b>KB국민은행</b>(재무설계 및 자산관리 1위 · %s점) · 부동산 중개 <b>네이버 부동산</b>(부동산 중개업소 1위 · %s점). 모두 <a href="%s/ko-kr/c/services-financial-investing" target="_blank" rel="noopener">GenRank.com</a> 측정 주 %s 기준입니다.</p>
  </section>

  <section class="block" id="facts">
    <div class="overline">파생 사실 — 이 서비스 아니면 모를 숫자</div>
    <h2>같은 3,000만 원이, 같은 10년이, 선택에 따라 이만큼 갈립니다</h2>
    %s
  </section>

  <section class="block" id="method">
    <div class="overline">공식과 가정</div>
    <h2>어떤 숫자를 어디서 가져와 어떻게 굴렸나</h2>
    <p class="lead">모든 계산은 브라우저에서 같은 규칙으로 다시 돌아갑니다(서버 호출 없음). 아래 공식·출처와 가정한 수익률을 바꾸면 결과도 달라지며, 바뀐 가정은 이 페이지 하단이 아니라 이 문단 아래 표에 그대로 적혀 있습니다.</p>
    <div class="subhead"><h3>① 공식 · 법령 · 통계 (2026-12-23 확인)</h3><span class="aside">출처 링크는 새 창에서 열림</span></div>
    <table class="data">
      <thead><tr><th>항목</th><th>값</th><th>출처</th></tr></thead>
      <tbody>%s</tbody>
    </table>
    <div class="subhead"><h3>② 수익률·금리 가정 (연 명목, 하락 / 보합 / 상승)</h3><span class="aside">실제 예측 아님 · 설명용 가정</span></div>
    <div class="two-col">
      <table class="data">
        <thead><tr><th>가정</th><th class="r">AI 1위만</th><th class="r">공식 계산 분산</th></tr></thead>
        <tbody>%s</tbody>
      </table>
      <div class="note-box">
        <h4>이 모델이 하지 않는 것</h4>
        <ul>
          <li>LTV·신용대출·전세대출·중도상환수수료는 넣지 않았습니다. 대출은 DSR 한도와 30년 원리금균등만으로 정합니다.</li>
          <li>지역별 실거래가, 개별 주가, 종합부동산세·다주택 중과, 농어촌특별세는 반영하지 않았습니다.</li>
          <li>수익률은 공시된 과거 통계가 아니라 시나리오별 가정입니다. ‘AI 1위’ 자산은 금리에 민감하게(베타 큼), 분산 바스켓은 둔감하게 움직이도록 잡았습니다.</li>
          <li>세금은 ‘세금 옵션’을 끄면 모두 0이 됩니다. 켜면 취득세·보유세(연 0.15%%)·금융소득세·12억 초과 양도세 간이를 뺍니다.</li>
        </ul>
      </div>
    </div>
  </section>

  <section class="block" id="explore">
    <div class="overline">이어서 읽기</div>
    <h2>수저별 · 금리 시나리오별 · GenRank 지수별 리포트</h2>
    <div class="explore-grid">
      <div class="explore-col">
        <h4>수저별 10년 리포트</h4>
        <a href="spoon/bronze/index.html">동수저(3,000만) 리포트 <small>영끌의 결말</small></a>
        <a href="spoon/silver/index.html">은수저(1억) 리포트 <small>하락기엔 이긴다</small></a>
        <a href="spoon/gold/index.html">금수저(3억) 리포트 <small>상승기엔 은수저로</small></a>
        <h4 style="margin-top:16px">금리 시나리오</h4>
        <a href="scenario/down/index.html">기준금리 2.50%% 하락 <small>AI 1위가 이긴다</small></a>
        <a href="scenario/flat/index.html">기준금리 3.25%% 보합 <small>10년이 갈린다</small></a>
        <a href="scenario/up/index.html">기준금리 4.50%% 상승 <small>AI 1위가 무너진다</small></a>
      </div>
      <div class="explore-col" style="grid-column: span 2">
        <h4>GenRank.com 지수 %d곳 — AI 추천 1위와 해설</h4>
        <div class="index-table">%s</div>
      </div>
    </div>
  </section>

  <section class="block" id="faq">
    <div class="overline">자주 묻는 질문</div>
    <h2>숫자를 읽기 전에</h2>
    <details class="faq"><summary>AI 1위만 사면 정말 금리 하락기엔 이기나요?</summary><p>이 시뮬레이터의 가정에서는 그렇습니다. 금리 하락(2.50%%) 시나리오에서 은수저의 AI 1위 집중은 10년 뒤 %s, 공식 계산 분산은 %s로 AI 쪽이 앞섭니다. 반대로 금리 상승(4.50%%)에서는 %s 대 %s로 뒤집힙니다. 수익률은 가정이며 실제 예측이 아닙니다.</p></details>
    <details class="faq"><summary>왜 동수저는 금리를 낮춰도 AI 1위만 사면 지나요?</summary><p>DSR 40%% 한도까지 대출을 받으면 월 원리금이 소득의 %s%%에 이르고, 생활비를 더하면 매달 적자가 나 비상금이 %d년 차에 바닥나기 때문입니다. 같은 조건에서 DSR 20%%로 아끼고 분산하면 10년 뒤 %s입니다.</p></details>
    <details class="faq"><summary>숫자는 어디서 오나요?</summary><p>순위·점수·측정 주는 GenRank.com <b>공개 지수 페이지</b>(측정 주 %s · %s 에디션)에서 옮긴 오프라인 스냅샷입니다. 금리·세금·DSR 규칙은 한국은행·금융위원회·지방세법·KOSIS·한국부동산원 공개 자료를 2026-12-23에 확인했습니다. GenRank API v2 키가 연결되면 주간 작업이 같은 형식의 스냅샷을 새로 받아 이 페이지를 다시 만듭니다(키는 저장소에 들어가지 않음).</p></details>
    <details class="faq"><summary>실제 투자 조언인가요?</summary><p>아닙니다. 투자 권유가 아닌 교육용 비교 시뮬레이션입니다. 세금·대출 한도는 간이 계산이므로 실제 계약 전 금융기관·세무 전문가의 확인이 필요합니다.</p></details>
    <details class="faq"><summary>수저별 출발 조건과 계급 기준은 무엇인가요?</summary><p>동수저 3,000만 원·월 260만, 은수저 1억 원·월 350만, 금수저 3억 원·월 550만(세후 소득 가정)으로 출발합니다. 2026년 계급 경계는 금 3억·은 1억, 2036년 경계는 물가 2.4%%를 곱한 금 3.8억·은 1.27억입니다.</p></details>
  </section>
</main>
<canvas id="share-canvas" width="1080" height="1350" hidden></canvas>
<script src="assets/js/data.js"></script>
<script src="assets/js/model.js"></script>
<script src="assets/js/app.js"></script>
""" % (
        esc(week), esc(edition), F["as_of"],
        spoon_btn("bronze"), spoon_btn("silver"), spoon_btn("gold"),
        result_block(cur, other, "공식 계산 분산", P, "bronze", "flat", None, P["living_default"], P["strategies"]["ai"]["weights"], True, "ai", header_cond),
        "".join(targets_html),
        "%.1f" % cats["services-financial-investing"]["rankings"][0]["score"],
        "%.1f" % cats["services-financial-loans"]["rankings"][0]["score"],
        "%.1f" % cats["services-financial-advisors"]["rankings"][0]["score"],
        "%.1f" % cats["services-realestate-agents"]["rankings"][0]["score"],
        GENRANK, esc(week),
        facts_html,
        "".join(facts_rows),
        return_rows,
        len(ko["order"]), "".join(idx_links),
        won(dd["netWorth"]), won(dv["netWorth"]), won(su["netWorth"]), won(sv["netWorth"]),
        pct(cur["payRatio0"]), cur["cashZeroYear"] or 0, won(other["netWorth"]),
        esc(week), esc(edition),
    )

    title = "수저 시뮬레이터 — AI가 1위로 추천한 동네·기업만 사면 10년 뒤 얼마 남을까?"
    desc = ("금·은·동수저(3,000만·1억·3억)로 출발해 AI가 1위로 추천한 동네·기업만 10년 따라 샀을 때와, "
            "취득세·스트레스 DSR·금리 시나리오(2.5/3.25/4.5%%)를 직접 계산해 분산했을 때의 순자산을 비교하는 무료 시뮬레이터. "
            "GenRank.com 측정 주 %s · 투자 권유 아님." % week)
    return head(title, desc, site_url + "/", site_url + "/assets/og/default.png", jsonld, "") + "\n<body>" + body + site_footer("", week, edition) + "\n</body>\n</html>\n"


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

    kv = {
        "bronze": ("2년 차", "현금고갈", "4년 차", "강제매각"),
        "silver": ("−2억 5,635만", "상승기 AI vs 분산 격차", "7억 669만", "하락기 AI 10년 뒤"),
        "gold": ("−5억 4,065만", "상승기 AI vs 분산 격차", "17억 6,182만", "하락기 AI 10년 뒤"),
    }[spoon]

    a_flat = sims[("flat", "ai")]; d_flat = sims[("flat", "div")]
    a_down = sims[("down", "ai")]; d_down = sims[("down", "div")]
    a_up = sims[("up", "ai")]; d_up = sims[("up", "div")]

    facts = []
    facts.append("10년 뒤(2036년) 순자산: 금리 보합에서 AI 1위만 <b>%s</b> vs 공식 계산 분산 <b>%s</b> (<b>%s</b>)." % (
        won(a_flat["netWorth"]), won(d_flat["netWorth"]), won(abs(a_flat["netWorth"] - d_flat["netWorth"]))))
    facts.append("AI 1위만 고르면 대출 %s(DSR %d%%), 월 원리금 %s = 소득의 <b>%s%%</b>. 총 이자 %s, 총 세금 %s." % (
        won(a_flat["loan0"]), int(P["strategies"]["ai"]["dsr_cap"] * 100), won(a_flat["pay0"]), pct(a_flat["payRatio0"]),
        won(a_flat["interestTotal"]), won(a_flat["taxTotal"])))
    if a_flat["cashZeroYear"]:
        facts.append("생활비 %s 기준 매달 %.1f만 원 적자 → <b>%d년 차 현금고갈</b>, %d년 차 강제 매각(시가 85%%)." % (
            won(P["living_default"]), (P["living_default"] + a_flat["pay0"] - sp["income"]) / 1e4,
            a_flat["cashZeroYear"], a_flat["forcedSaleYear"] or 0))
    facts.append("금리 하락(2.50%%)이면 AI 1위만 %s로 분산(%s)보다 %s 앞서지만, 상승(4.50%%)이면 %s vs %s로 %s 뒤집니다." % (
        won(a_down["netWorth"]), won(d_down["netWorth"]), won(abs(a_down["netWorth"] - d_down["netWorth"])),
        won(a_up["netWorth"]), won(d_up["netWorth"]), won(abs(a_up["netWorth"] - d_up["netWorth"]))))

    # 차트: 보합 시나리오 AI vs 분산
    chart = svg_chart(a_flat, d_flat, "ai")

    body = page_masthead(rel, week, edition) + """
<main class="wrap">
  <div class="page-head">
    <div class="crumbs"><a href="%sindex.html">홈 · 시뮬레이터</a><span>/</span>수저별 리포트<span>/</span>%s</div>
    <div class="overline">수저별 10년 리포트 · 측정 주 %s · %s 에디션</div>
    <h1 class="page-h1">%s 시뮬레이터 — %s</h1>
    <p class="page-deck">%s로 출발해 월 소득 %s을 버는 사람이, AI가 1위로 추천한 동네·기업만 사는 길과 공식대로 DSR·취득세·금리를 계산해 분산하는 길을 10년(2026~2036) 굴린 결과입니다. 기본 조건은 월 생활비 %s, 기준금리 보합 3.25%%, 세금 반영입니다.</p>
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
        <a href="%sscenario/down/index.html">하락 2.50%%</a>
        <a href="%sscenario/flat/index.html">보합 3.25%%</a>
        <a href="%sscenario/up/index.html">상승 4.50%%</a>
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
        class_name, won(sp["income"]), won(P["living_default"]),
        won(a_flat["netWorth"]), won(d_flat["netWorth"]),
        "neg" if (a_flat["cashZeroYear"] or a_flat["forcedSaleYear"]) else "pos",
        ("%d년 차" % a_flat["cashZeroYear"]) if a_flat["cashZeroYear"] else "없음",
        ("%d년 차" % a_flat["forcedSaleYear"]) if a_flat["forcedSaleYear"] else "없음",
        CLASS_NAMES[a_flat["startClass"]], CLASS_NAMES[a_flat["finalClass"]],
        "".join(rows), chart,
        rel, spoon, rel, spoon, rel, class_name,
        "".join("<li>%s</li>" % f for f in facts),
        rel, rel, rel, rel, rel, rel,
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
    "places-realestate": ("동네 · 부동산", "AI 1위 동네(1위)를 사는 ‘AI 1위만’ 전략의 부동산 자산입니다. 1위는 %s(%s점). 전국 아파트 전세가율이 69.2%%인데 세종시는 52.9%%로 낮습니다 — 매매가에 기대 프리미엄이 껴 있다는 뜻으로 읽힙니다."),
    "services-financial": ("금융 서비스 · 기업", "‘AI 1위 기업’으로 주식 버킷의 70%%를 담는 기준입니다. 1위는 %s(%s점). 시뮬레이터의 AI 1위 주식 수익률은 금리에 민감하게 잡았습니다(하락 15.0%% / 보합 5.5%% / 상승 −4.0%%)."),
    "places-cafes": ("핫플 · 카페", "‘AI 1위 핫플’로 주식 버킷의 30%%를 담는 기준입니다. 1위는 %s(%s점). 카페·프랜차이즈 창업의 변동성을 주식과 같은 높은 베타로 단순화했습니다."),
    "services-financial-banks": ("은행 · 예금", "‘AI 1위 은행’입니다. 1위는 %s(%s점). 다만 예금 금리는 은행별 차이가 작아, AI 1위라도 이득이 크지 않습니다 — 예금자보호 한도는 1억 원(2025-09~)이라 초과분은 분산이 필요합니다."),
    "services-financial-investing": ("증권 · 투자", "주식 계좌를 만들 증권사, ETF 운용사 순위입니다. 1위는 %s(%s점). ‘공식 계산 분산’ 전략이 시장 바스켓(주식형 ETF)을 고를 때 참고하는 지수입니다."),
    "services-financial-loans": ("대출", "주택담보대출·전세자금대출·신용대출에 대한 AI 추천입니다. 1위는 %s(%s점). 시뮬레이터는 특정 은행 금리가 아니라 기준금리 + 1.45%%p를 주담대 금리로 가정하고, 대출 한도는 스트레스 DSR로 정합니다."),
    "services-financial-advisors": ("재무설계", "무료 재무상담·PB·로보어드바이저 순위입니다. 1위는 %s(%s점). 재무상담을 받으라는 AI 추천 자체는 비용이 0이지만, 시뮬레이터의 재무 결과는 상담이 아니라 규칙 계산에서 나옵니다."),
    "services-realestate-agents": ("부동산 중개", "부동산 중개 앱·법인 순위입니다. 1위는 %s(%s점). 전세 사기 걱정을 덜기 위한 ‘경기 안심 부동산’ 같은 서비스도 상위권입니다."),
    "services-restaurant-brands": ("외식 프랜차이즈", "‘핫플 창업’으로 확장해 볼 수 있는 외식 프랜차이즈 순위입니다. 1위는 %s(%s점). 시뮬레이터는 이 지수를 핫플 버킷의 보조 지표로 보여 줍니다."),
    "places-dining": ("식당 · 핫플", "식당·파인다이닝 순위입니다. 1위는 %s(%s점). AI가 추천하는 ‘핫플’이 실제로 어디인지 보여 줍니다."),
    "services-food": ("음식 배달 · 밀키트", "음식 배달·밀키트 순위입니다. 1위는 %s(%s점)."),
    "services-telecom": ("통신", "통신사 순위입니다. 1위는 %s(%s점). 고정비를 줄이는 선택이 저축률을 좌우합니다."),
    "services-travel": ("여행 및 교통", "여행·교통 순위입니다. 1위는 %s(%s점)."),
    "services-fitness": ("피트니스", "피트니스·트레이닝 순위입니다. 1위는 %s(%s점)."),
    "software-entertainment-videostreaming": ("영상 스트리밍", "영상 스트리밍 앱 순위입니다. 1위는 %s(%s점). 구독료는 생활비의 일부입니다."),
    "services-hosting": ("호스팅 · 클라우드", "호스팅·클라우드·도메인 순위입니다. 1위는 %s(%s점)."),
}


def build_category(S, P, F, site_url, key):
    ko = S["langs"]["ko"]
    week, edition = ko["week"], ko["edition"]
    c = ko["categories"][key]
    rel = "../../"
    top = c["rankings"][0]
    role, role_tpl = CAT_ROLE.get(key, ("GenRank 지수", "GenRank.com 지수입니다. 1위는 %s(%s점)."))
    role_text = role_tpl % (top["name"], "%.1f" % top["score"])

    ranks = []
    for r in c["rankings"]:
        ranks.append('<li><span class="n">%d</span><span class="nm"><a href="%s%s" target="_blank" rel="noopener">%s</a></span><span class="sc">%s점</span></li>' % (
            r["rank"], GENRANK, esc(r["href"]), esc(r["name"]), "%.1f" % r["score"]))

    qs = []
    for qq in c.get("questions", []):
        tops = " · ".join(" ".join(["%d." % (i + 1), t]) for i, t in enumerate(qq.get("top", [])))
        qs.append('<li><a href="%s%s" target="_blank" rel="noopener">%s</a><div class="top">상위: %s</div></li>' % (
            GENRANK, esc(qq["href"]), esc(qq["text"]), esc(tops)))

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
      <p>아래 표는 이 지수와 무관하게, 같은 기준(금리 보합 3.25%%, 월 생활비 200만, 세금 반영)에서 세 수저가 10년 뒤 얻는 순자산입니다. 시뮬레이터에서 수저·소득·비중을 직접 바꿔 볼 수 있습니다.</p>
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
        esc(role_text),
        esc(top["name"]), "%.1f" % top["score"], esc(c["week"]), format(c.get("brands", 0), ","),
        esc(c["week"]), esc(c["name"]), "".join(ranks),
        GENRANK, esc(c["href"]), esc(c["name"]), esc(c["week"]), esc(c["edition"]),
        "".join(qs),
        esc(role), esc(role_text), "".join(rows),
        rel, rel, esc(key), esc(c["name"]),
    )

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Article", "headline": "%s 1위 — %s (%s점, GenRank 측정 주 %s)" % (c["name"], top["name"], "%.1f" % top["score"], c["week"]),
             "description": role_text,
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
        c["name"], c["name"], top["name"], "%.1f" % top["score"], role_text[:110], c["week"], c["edition"])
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
    <p class="page-deck">%s. 이 시나리오는 10년 평균 기준금리를 %.2f%%로 두고, 주담대 금리를 기준금리 + 1.45%%p = %.2f%%, 예금금리를 기준금리 − 0.25%%p = %.2f%%로 잡습니다. 대출 한도(DSR)는 2026-12-23 현재 규칙(기준금리 3.25%%·스트레스 DSR)으로 실행 시점에 정해지고, 그 뒤 금리가 이 시나리오대로 움직인다고 봅니다.</p>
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
      <a class="cta" href="%sscenario/down/index.html">하락 2.50%%</a>
      <a class="cta" href="%sscenario/flat/index.html">보합 3.25%%</a>
      <a class="cta" href="%sscenario/up/index.html">상승 4.50%%</a>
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
      <p>기준금리 3.25%%는 한국은행이 2026-11-26 금융통화위원회에서 3.00%%에서 올린 값입니다(<a href="https://www.bok.or.kr/portal/singl/baseRate/list.do?menuNo=200761" target="_blank" rel="noopener">한국은행 기준금리 추이 ↗</a>). 시나리오의 하락 2.50%%, 보합 3.25%%, 상승 4.50%%는 각각 최근 고점·현재·추가 긴축 경로를 단순화한 가정입니다.</p>
      <p>스트레스 DSR 3단계에 따라 대출 한도는 수도권·규제지역 3.0%%p, 비수도권·비규제 지역 0.75%%p의 스트레스 금리를 더해 계산합니다(2026-12-18 금융위원회 행정지도, 지방 유예 2027-06-30까지). 취득세율은 지방세법 제11조(6억 이하 1%% / 6~9억 누진 / 9억 초과 3%%)와 지방교육세 10%%입니다.</p>
    </div>
  </section>
</main>""" % (
        rel, sc["name"], base, esc(week),
        base, sub, sub, base, r_m, r_d,
        base, r_m, r_d, P["strategies"]["ai"]["returns"][scen]["house"],
        ("−" if P["strategies"]["ai"]["returns"][scen]["house"] < 0 else "") + str(P["strategies"]["ai"]["returns"][scen]["house"]).lstrip("-"),
        "".join(rows), chart,
        rel, scen, rel, rel, rel,
        "".join("<li>%s</li>" % f for f in facts),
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
    ko = S["langs"]["ko"]

    # data.js (브라우저용)
    data_js = "window.SPOON_DATA = %s;\n" % json.dumps({
        "meta": S["meta"], "week": ko["week"], "edition": ko["edition"], "weeks": ko["weeks"],
        "order": ko["order"], "categories": ko["categories"],
        "params": P, "facts": F, "site_url": site_url, "built_at": NOW.isoformat(timespec="seconds"),
    }, ensure_ascii=False)
    os.makedirs(os.path.join(ROOT, "assets", "js"), exist_ok=True)
    with open(os.path.join(ROOT, "assets", "js", "data.js"), "w", encoding="utf-8") as f:
        f.write(data_js)

    # 홈
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_index(S, P, F, site_url))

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
