#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 — 정적 정합성 검사 (브라우저 불필요, 빠름).

  python3 tests/verify_consistency.py

검사 항목 (v1.1 뮤즈 리뷰 9건 반영 확인)
  1. 금리 표: 홈 수익률 표·README 표·시나리오 3장·facts.json 이 data/model_params.json과 100% 일치
  2. FAQ 숫자: 8문항의 모든 금액이 Python 모델 실행 결과와 1:1 (허용 집합 검증 + 핵심 문장 대조)
  3. FAQ ↔ JSON-LD FAQPage 문자열 동일
  4. 비교 조건 표: 동일 5개 / 다름 6개, 값이 model_params와 일치
  5. 결과 화면 가까이의 가정 한 줄·가정 표, 물가·강제매각·소수점 ETF 가정
  6. GenRank 스냅샷 vs API v2 구분 문구 (홈·README)
  7. 모바일 하단 고정 바 마크업·CSS
  8. 공유 카드 면책 문구·메타
  9. README 수익률 표·빌드/테스트/데이터 갱신 안내
  10. 취득세 6~9억 구간 공식(가액×2÷3억−3)
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from spoon_model import load_params, simulate, acquisition_rate  # noqa: E402
from build_static import won, pct, r2  # noqa: E402

P = load_params()
SNAP = json.load(open(os.path.join(ROOT, "data", "snapshot.json"), encoding="utf-8"))
FACTS = json.load(open(os.path.join(ROOT, "data", "facts.json"), encoding="utf-8"))
INDEX = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
README = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
APPJS = open(os.path.join(ROOT, "assets", "js", "app.js"), encoding="utf-8").read()
CSS = open(os.path.join(ROOT, "assets", "css", "style.css"), encoding="utf-8").read()
DATAJS = open(os.path.join(ROOT, "assets", "js", "data.js"), encoding="utf-8").read()
SCEN_HTML = {sc: open(os.path.join(ROOT, "scenario", sc, "index.html"), encoding="utf-8").read() for sc in ("down", "flat", "up")}
SPOON_HTML = {sp: open(os.path.join(ROOT, "spoon", sp, "index.html"), encoding="utf-8").read() for sp in ("bronze", "silver", "gold")}
CAT_HTML = {k: open(os.path.join(ROOT, "category", k, "index.html"), encoding="utf-8").read() for k in ("services-financial", "services-financial-loans")}

results = []


def check(name, ok, detail=None):
    results.append({"name": name, "ok": bool(ok), "detail": detail})
    if not ok:
        print("  [FAIL]", name, "-", str(detail)[:400])
    return bool(ok)


def plain(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


def sc_base(k):
    return P["scenarios"][k]["base_rate"]


def rates_of(sc):
    b = sc_base(sc)
    return b, b + P["rates"]["mortgage_spread"], b + P["rates"]["deposit_spread"]


# ------------------------------------------------------------------ 1. 금리 표
ai_ret = P["strategies"]["ai"]["returns"]
div_ret = P["strategies"]["div"]["returns"]


def r3(d, key):
    return " / ".join((("%.2f%%" % d[k][key]).replace("-", "−")) for k in ("down", "flat", "up"))


dep = [sc_base(k) + P["rates"]["deposit_spread"] for k in ("down", "flat", "up")]
mort = [sc_base(k) + P["rates"]["mortgage_spread"] for k in ("down", "flat", "up")]
exp_ret_rows = [
    ("부동산 (연 명목, 임대 포함)", r3(ai_ret, "house"), r3(div_ret, "house")),
    ("주식 (연 명목, 배당 포함)", r3(ai_ret, "stock"), r3(div_ret, "stock")),
    ("배당수익률", "%.2f%%" % P["strategies"]["ai"]["dividend_yield"], "%.2f%%" % P["strategies"]["div"]["dividend_yield"]),
    ("예금금리 (= 기준금리 − 0.25%p)", " / ".join("%.2f%%" % v for v in dep), " / ".join("%.2f%%" % v for v in dep)),
    ("주담대 금리 (= 기준금리 + 1.45%p)", " / ".join("%.2f%%" % v for v in mort), " / ".join("%.2f%%" % v for v in mort)),
]
i0 = INDEX.index("② 수익률·금리 가정")
i1 = INDEX.index("이 모델이 하지 않는 것", i0)
tbl = INDEX[i0:i1]
rows = re.findall(r'<tr><td>(.*?)</td><td class="r">(.*?)</td><td class="r">(.*?)</td></tr>', tbl)
rows = [(html.unescape(a), html.unescape(b), html.unescape(c)) for a, b, c in rows]
ok_tbl = len(rows) == 5
for (lab, a, b), (elab, ea, eb) in zip(rows, exp_ret_rows):
    # 라벨의 %p 표기는 html 이스케이프 없음. 금리 숫자·수익률 문자열을 그대로 비교
    ok_tbl = ok_tbl and (a == ea and b == eb and lab == elab)
check("rates.index_table_matches_params", ok_tbl, {"got": rows, "exp": exp_ret_rows})
check("rates.index_mortgage_fixed", "3.95% / 4.70% / 5.95%" in tbl and "3.70%" not in tbl and "4.45%" not in tbl and "5.70%" not in tbl)
check("rates.index_deposit_2dp", "2.25% / 3.00% / 4.25%" in tbl)

readme_rows = [
    "| 부동산 (임대 포함) | %s | %s |" % (r3(ai_ret, "house").replace("%", " %"), r3(div_ret, "house").replace("%", " %")),
    "| 주식 (배당 포함) | %s | %s |" % (r3(ai_ret, "stock").replace("%", " %"), r3(div_ret, "stock").replace("%", " %")),
    "| 배당수익률 | 1.50 % | 2.00 % |",
    "| 예금금리 (= 기준금리 − 0.25 %p) | " + " / ".join("%.2f %%" % v for v in dep) + " | " + " / ".join("%.2f %%" % v for v in dep) + " |",
    "| 주담대 금리 (= 기준금리 + 1.45 %p) | " + " / ".join("%.2f %%" % v for v in mort) + " | " + " / ".join("%.2f %%" % v for v in mort) + " |",
]
missing_rd = [r for r in readme_rows if r not in README]
check("rates.readme_table_matches_params", not missing_rd, missing_rd)

ok_sc = True
bad_sc = []
for sc, h in SCEN_HTML.items():
    t = plain(h)
    b, m, d = rates_of(sc)
    need = [
        "기준금리 %.2f%%" % b,
        "주담대 금리 %.2f%%" % m,
        "예금금리 %.2f%%" % d,
        "주담대 금리를 기준금리 + 1.45%%p = %.2f%%, 예금금리를 기준금리 − 0.25%%p = %.2f%%" % (m, d),
        "기준금리 %.2f%%·스트레스 DSR" % P["rates"]["base_rate_now"],
        "AI 1위 부동산 수익률 %s%%" % ("%.1f" % ai_ret[sc]["house"]).replace("-", "−"),
    ]
    for n in need:
        if n not in t:
            ok_sc = False
            bad_sc.append((sc, n))
check("rates.scenario_pages_match_params", ok_sc, bad_sc[:4])

facts_txt = json.dumps(FACTS, ensure_ascii=False)
check("rates.facts_json_match_params",
      all(s in facts_txt for s in ("하락 2.50% / 보합 3.25% / 상승 4.50%", "3.0%p", "0.75%p", "40%", "20%", "0.4%")),
      "facts.json values")

# data.js params identical to model_params.json
m = re.search(r"window\.SPOON_DATA = (\{.*\});", DATAJS)
data_obj = json.loads(m.group(1)) if m else {}
check("rates.data_js_params_identical", data_obj.get("params") == P)

# ------------------------------------------------------------------ 2. FAQ ↔ 모델
faq_pairs = [
    (html.unescape(q), html.unescape(a))
    for q, a in re.findall(r'<details class="faq"><summary>(.*?)</summary><p>(.*?)</p></details>', INDEX)
]
check("faq.count_10", len(faq_pairs) == 10, len(faq_pairs))

ld_raw = re.search(r'<script type="application/ld\+json">(.*?)</script>', INDEX, re.S).group(1)
ld = json.loads(ld_raw)
faqpage = [g for g in ld["@graph"] if g.get("@type") == "FAQPage"]
ld_pairs = [(q["name"], q["acceptedAnswer"]["text"]) for q in faqpage[0]["mainEntity"]] if faqpage else []
check("faq.jsonld_equals_html", ld_pairs == faq_pairs, {"ld": len(ld_pairs), "html": len(faq_pairs)})

sd_ai = simulate(P, "silver", "down", "ai"); sd_div = simulate(P, "silver", "down", "div")
su_ai = simulate(P, "silver", "up", "ai"); su_div = simulate(P, "silver", "up", "div")
bd_ai = simulate(P, "bronze", "down", "ai"); bd_div = simulate(P, "bronze", "down", "div")

q1 = faq_pairs[0][1]
q1_need = [won(sd_ai["netWorth"]), won(sd_div["netWorth"]), won(abs(sd_ai["netWorth"] - sd_div["netWorth"])) + " 앞섭니다",
           won(su_ai["netWorth"]), won(su_div["netWorth"]), won(abs(su_ai["netWorth"] - su_div["netWorth"])) + " 뒤집힙니다"]
check("faq.q1_silver_down_up_numbers", all(x in q1 for x in q1_need), [x for x in q1_need if x not in q1])
check("faq.q1_no_mixed_bronze_number", "은수저의 AI 1위 집중은 10년 뒤 1억 4,622만" not in q1 and "원로" not in q1)

q2 = faq_pairs[1][1]
deficit = P["living_default"] + bd_ai["pay0"] - P["spoons"]["bronze"]["income"]
q2_need = [won(bd_ai["loan0"]), won(bd_ai["pay0"]), pct(bd_ai["payRatio0"]) + "%", "%.1f만 원 적자" % (deficit / 1e4),
           "%d년 차에 바닥나고" % bd_ai["cashZeroYear"], "%d년 차에 강제 매각" % bd_ai["forcedSaleYear"],
           won(bd_div["netWorth"]), won(bd_ai["netWorth"]), won(abs(bd_div["netWorth"] - bd_ai["netWorth"])) + " 많습니다"]
check("faq.q2_bronze_down_numbers", all(x in q2 for x in q2_need), [x for x in q2_need if x not in q2])

# FAQ 모든 금액 토큰이 모델 결과·파라미터 허용 집합에 포함되는지 (오기 방지)
allowed = set()
for sp in ("bronze", "silver", "gold"):
    allowed.add(won(P["spoons"][sp]["initial"]))
    allowed.add(won(P["spoons"][sp]["income"]))
    for sc in ("down", "flat", "up"):
        for st in ("ai", "div"):
            r = simulate(P, sp, sc, st)
            for fld in ("netWorth", "loan0", "pay0", "price0", "down0", "interestTotal", "taxTotal", "acqTax"):
                allowed.add(won(r[fld]))
for sp in ("bronze", "silver", "gold"):
    for sc in ("down", "flat", "up"):
        a = simulate(P, sp, sc, "ai"); d = simulate(P, sp, sc, "div")
        allowed.add(won(abs(a["netWorth"] - d["netWorth"])))
allowed.update([won(P["living_default"]), won(P["tax"]["isa_exempt"]), "1만 원"])  # 1만 원 = 소수점 ETF 가정 설명 문구
money_re = re.compile(r"(?<![0-9.,])[0-9][0-9,]*억(?: [0-9,]+만)? 원|(?<![0-9.,])[0-9][0-9,]*만 원")
all_faq_txt = " ".join(a for _, a in faq_pairs)
tokens = sorted(set(money_re.findall(all_faq_txt)))
bad_tokens = [t for t in tokens if t not in allowed]
check("faq.all_money_tokens_in_model_allowed_set", not bad_tokens, {"bad": bad_tokens, "n": len(tokens)})
check("faq.no_won_ro_typo", "원로" not in INDEX and all("원로" not in a for _, a in faq_pairs))

q_joined = " ".join(a for _, a in faq_pairs)
check("faq.mentions_new_assumptions",
      all(s in q_joined for s in ("소수점 ETF", "시가의 85%", "물가상승률 2.4%", "비교 조건", "GENRANK_API_KEY", "실시간 API 아님")))

# ------------------------------------------------------------------ 3. 비교 조건 표
m = re.search(r'<div class="compare-conds" id="compare-conds">(.*?)</div>\s*<div class="subhead"><h3>숫자로 읽는 이유', INDEX, re.S)
cc = m.group(1) if m else ""
same_n = cc.count('cond-same">동일') if cc else 0
diff_n = cc.count('cond-diff">다름') if cc else 0
check("compare.table_same5_diff6", bool(cc) and same_n == 5 and diff_n == 6, {"same": same_n, "diff": diff_n})
cc_plain = plain(cc)
need_cc = ["출발 수저 · 초기 자산", "월 소득 (세후)", "월 생활비", "기준금리 시나리오", "세금 옵션",
           "투자 비중 (부동산 / 주식 / 예금)", "70 / 25 / 5%", "40 / 35 / 25%",
           "DSR 한도", "40%", "20%", "스트레스 DSR 가산", "+0.75%p (지방 비규제)", "+3.00%p (수도권·규제)",
           "4.0% / 5.5%", "3.5% / 6.5%", "1.5%", "2.0%", "15.4%", "ISA 200만 원 비과세"]
miss_cc = [x for x in need_cc if x not in cc_plain]
check("compare.table_values_match_params", not miss_cc, miss_cc)
check("compare.line_wording", "입력 조건은 같고 전략 가정만 <b>공식 계산 분산</b>으로 바꾸면" in INDEX and "같은 조건에서 <b>공식 계산 분산</b>이면" not in INDEX)

# ------------------------------------------------------------------ 4. 가정 표시
strip_exp = ("<b>이 결과에 적용한 가정</b> 부동산 4.00% · 주식 5.50% · 예금 3.00% · 주담대 4.70% · 배당 1.50% · "
             "물가 2.40% · 강제매각 시가 85% · DSR 40%")
check("assume.strip_text", strip_exp in INDEX)
pos_strip = INDEX.find('id="assumption-strip"')
pos_chart = INDEX.find('class="chart-wrap"', pos_strip)
pos_assum = INDEX.find('id="assumptions"')
check("assume.order_near_result", 0 <= pos_strip < pos_chart < pos_assum, {"strip": pos_strip, "chart": pos_chart, "assumptions": pos_assum})
assum_block = INDEX[pos_assum:INDEX.find("숫자로 읽는 이유", pos_assum)] if pos_assum > 0 else ""
ap = plain(assum_block)
need_ap = ["부동산 연 수익률 (임대 포함) 4.00%", "주식 연 수익률 (배당 포함) 5.50%", "배당수익률 1.50%",
           "예금금리 (= 기준금리 − 0.25%p) 3.00%", "주담대 금리 (= 기준금리 + 1.45%p) 4.70%",
           "스트레스 DSR 적용 금리 5.45% (= 주담대 4.70% + 가산 0.75%p (지방 비규제))",
           "물가상승률 (2036 계급 경계에 적용) 2.40%", "강제 매각 할인 시가의 85% (15% 할인)",
           "비상금 생활비 × 3개월", "소수점 ETF 가정 — 최소 매수 단위 없음(1원 단위 배분)",
           "투자 비중 부동산 70% · 주식 25% · 예금 5%"]
miss_ap = [x for x in need_ap if x not in ap]
check("assume.table_values", not miss_ap, miss_ap)

# ------------------------------------------------------------------ 5. 스냅샷 vs API v2 설명
need_src_home = ["실시간 API 아님", "genrank-public-web", "genrank-api-v2", "GENRANK_API_KEY", 'id="source-banner"',
                 'id="source-now"', 'id="source-later"', "오프라인 스냅샷", "meta.source"]
miss_src = [x for x in need_src_home if x not in INDEX]
check("source.home_explanation", not miss_src, miss_src)
need_src_readme = ["genrank-public-web", "genrank-api-v2", "실시간 API 아님", "GENRANK_API_KEY", "Run workflow", "update-genrank.yml"]
miss_sr = [x for x in need_src_readme if x not in README]
check("source.readme_explanation", not miss_sr, miss_sr)
meta_source = SNAP["meta"].get("source")
ko_week = SNAP["langs"]["ko"]["week"]
check("source.meta_is_supported", meta_source in ("genrank-api-v2", "genrank-public-web"), meta_source)
check("source.home_matches_meta", ("meta.source: %s" % meta_source) in INDEX and ("측정 주 %s" % ko_week) in INDEX,
      {"meta_source": meta_source, "week": ko_week})
if meta_source == "genrank-api-v2":
    check("source.api_v2_banner", "GenRank API v2" in INDEX and "genrank-api-v2" in INDEX
          and ("API 호출 %s회" % SNAP["meta"].get("api_calls", "")) in INDEX,
          SNAP["meta"].get("api_calls"))
else:
    check("source.public_web_banner", "genrank-public-web" in INDEX and "오프라인 스냅샷" in INDEX)

# ------------------------------------------------------------------ 6. 모바일 스티키 바
sticky_html = INDEX[INDEX.find('id="mobile-sticky"') - 60: INDEX.find('id="mobile-sticky"') + 500] if 'id="mobile-sticky"' in INDEX else ""
check("sticky.markup",
      all(x in sticky_html for x in ('id="mobile-sticky"', 'id="ms-networth"', 'id="ms-class"', 'id="ms-compare"')) and 'aria-label="10년 뒤 결과 섹션으로 이동"' in sticky_html)
check("sticky.css", ".mobile-sticky" in CSS and "position: fixed" in CSS and "max-width: 760px" in CSS and "padding-bottom: 62px" in CSS)

# ------------------------------------------------------------------ 7. 공유 카드 면책
DISC = "투자 권유 아님 · 교육용 비교 시뮬레이션 · 수익률/금리는 가정치 · 출처: GenRank.com + 공식 발표"
check("card.disclaimer_in_appjs", DISC in APPJS and "__spoonCardMeta" in APPJS and "disclaimer" in APPJS)
check("card.no_old_short_only_footer", "투자 권유 아님 · 교육용 비교 시뮬레이션 · THE SPOON REPORT 수저 시뮬레이터" not in APPJS)

# ------------------------------------------------------------------ 8. README 문서화
need_readme = ["## 2. 빌드 · 테스트 · 데이터 갱신", "python3 tests/verify_consistency.py", "python3 tests/verify_js_py.py",
               "python3 tests/verify.py", "python3 scripts/build_static.py", "python3 scripts/build_seed_snapshot.py",
               "update-genrank.yml", "Run workflow", "Settings → Secrets and variables → Actions", "소수점 ETF", "비교 조건"]
miss_rd = [x for x in need_readme if x not in README]
check("readme.docs_sections", not miss_rd, miss_rd)
check("readme.facts_fixed", "은수저: AI 1위만 **7억 669만 원**" in README and "1억 4,622만 원으로 분산(1억 5,225만 원)보다 602만 원 앞섬" not in README)

# ------------------------------------------------------------------ 9. 취득세 6~9억 구간
tax = P["tax"]
r6 = acquisition_rate(tax["acq_mid_low"], tax)
r7 = acquisition_rate(700000000, tax)
r9 = acquisition_rate(tax["acq_mid_high"], tax)
r10 = acquisition_rate(1000000000, tax)
check("tax.acq_bracket_fixed",
      abs(r6 - 0.01) < 1e-9 and abs(r7 - (700000000 * 2 / tax["acq_mid_divisor"] - 3) / 100) < 1e-9 and abs(r9 - 0.03) < 1e-9 and abs(r10 - 0.03) < 1e-9,
      {"r6": r6, "r7": r7, "r9": r9, "r10": r10})

# ------------------------------------------------------------------ 10. 수저 페이지 방향 문구
check("spoon.bronze_down_direction", "602.3만 원 뒤지지만" in plain(SPOON_HTML["bronze"]))
check("spoon.silver_down_direction", "2억 9,062만 원 앞서지만" in plain(SPOON_HTML["silver"]))
check("category.financial_rates", "하락 15.0% / 보합 5.5% / 상승 −4.0%" in plain(CAT_HTML["services-financial"]))
check("category.loans_spread", "기준금리 + 1.45%p" in plain(CAT_HTML["services-financial-loans"]))

# ------------------------------------------------------------------ 11. 거래 가능 여부 · 대체 매핑 (PR #1 보완)
tm = P.get("stock_tradeability") or {}
tm_items = {it["brand"]: it for it in (tm.get("items") or [])}
check("trade.params_items", all(b in tm_items for b in ("KB국민은행", "컴포즈커피", "미래에셋증권")), sorted(tm_items))
kb, cp, me = tm_items.get("KB국민은행", {}), tm_items.get("컴포즈커피", {}), tm_items.get("미래에셋증권", {})
check("trade.kb_unlisted_proxy", kb.get("tradeable") is False and kb.get("listed") is False and "105560" in (kb.get("proxy_tickers") or []) and "KB금융" in kb.get("proxy_ko", ""), kb.get("rule_ko"))
check("trade.compose_unlisted_proxy", cp.get("tradeable") is False and cp.get("listed") is False and "ETF" in cp.get("proxy_ko", ""), cp.get("rule_ko"))
check("trade.mirae_listed_direct", me.get("tradeable") is True and me.get("listed") is True and "006800" in (me.get("proxy_tickers") or []), me.get("rule_ko"))
check("trade.disclaimer_in_params", "교육용 대체 매핑 규칙" in (tm.get("disclaimer_ko") or "") and "매수 추천 아님" in (tm.get("disclaimer_ko") or ""))

# 결과 화면의 'AI 1위 실제 편입 자산' 표
m_tm = re.search(r'<div class="trade-map" id="trade-map">(.*?)</div>\s*</div>', INDEX, re.S)
tm_html = m_tm.group(1) if m_tm else ""
tm_plain = plain(tm_html)
check("trade.result_table_exists", bool(tm_html) and "AI 1위 실제 편입 자산" in tm_plain and tm_html.count("<tr>") == 4,
      {"found": bool(tm_html), "rows": tm_html.count("<tr>")})
check("trade.result_table_values",
      all(x in tm_plain for x in ("KB국민은행", "비상장 자회사 — 직접 매수 불가", "KB금융(105560)", "국내 금융 ETF",
                                  "컴포즈커피", "비상장 — 직접 매수 불가", "국내 소비재/외식 ETF",
                                  "미래에셋증권", "상장 — 직접 매수 가능", "006800")),
      "trade-map table values")
check("trade.result_table_disclaimer", "교육용 대체 매핑 규칙 — 매수 추천 아님" in tm_plain and tm_plain.count("교육용 대체 매핑 규칙 — 매수 추천 아님") >= 2)
check("trade.method_block", 'id="trade-map-method"' in INDEX and "②-b AI 1위 주식 버킷" in INDEX)
check("trade.assumption_row", "AI 1위 주식 버킷 실제 편입 (대체 매핑)" in INDEX and "KB금융(105560)" in plain(INDEX[INDEX.find('id="assumptions"'):INDEX.find('id="trade-map"')]))
check("trade.targets_badges", "거래 가능 여부:" in INDEX and INDEX.count("trade-no") >= 6 and INDEX.count("trade-yes") >= 2)

# 카테고리 설명에 실제 매수 가능/불가 표기 (services-financial / places-cafes / services-financial-investing)
CAT_ALL = {k: open(os.path.join(ROOT, "category", k, "index.html"), encoding="utf-8").read() for k in ("services-financial", "places-cafes", "services-financial-investing")}
cat_ok = {
    "services-financial": ("KB국민은행" in CAT_ALL["services-financial"] and "직접 매수 불가" in CAT_ALL["services-financial"] and "KB금융(105560)" in CAT_ALL["services-financial"]),
    "places-cafes": ("컴포즈커피" in CAT_ALL["places-cafes"] and "직접 매수 불가" in CAT_ALL["places-cafes"] and "국내 소비재/외식 ETF" in CAT_ALL["places-cafes"]),
    "services-financial-investing": ("미래에셋증권" in CAT_ALL["services-financial-investing"] and "직접 매수 가능" in CAT_ALL["services-financial-investing"] and "006800" in CAT_ALL["services-financial-investing"]),
}
check("trade.category_pages_tradeability", all(cat_ok.values()) and all('id="trade-callout"' in h for h in CAT_ALL.values()), cat_ok)

# KB국민은행·컴포즈커피가 직접 매수 가능하다고 적힌 문구 0건 (홈·카테고리·README·data.js)
ban_sources = {"index": INDEX, "readme": README, "data.js": DATAJS}
ban_sources.update({"category/" + k: h for k, h in CAT_ALL.items()})
ban_re = re.compile(r"(KB국민은행|컴포즈커피)[^<>\n]{0,30}직접 매수 가능")
ban_hits = [(name, m.group(0)) for name, txt in ban_sources.items() for m in ban_re.finditer(txt)]
check("trade.no_direct_buy_claim", not ban_hits, ban_hits[:5])
check("trade.unlisted_phrase_present", "직접 매수 불가" in INDEX and "직접 매수 불가" in README)

# FAQ에 거래 가능 여부·대체 매핑 문답 포함
faq_q = " ".join(q for q, _ in faq_pairs)
faq_a = " ".join(a for _, a in faq_pairs)
check("trade.faq_and_readme",
      "KB국민은행·컴포즈커피 주식을 그대로 살 수 있나요?" in faq_q and "교육용 대체 매핑 규칙" in faq_a
      and "주식 버킷 거래 가능 여부" in README and "KB금융(105560)" in README)

# ------------------------------------------------------------------ 12. 비교 방식 토글 · 순수 비중 비교
check("compare.mode_toggle_in_page",
      'id="compare-mode-block"' in INDEX and 'data-compare-mode="strategy"' in INDEX and 'data-compare-mode="pure_weight"' in INDEX
      and "순수 비중 비교" in INDEX and "동일 DSR 20%" in INDEX and 'id="compare-mode-bar"' in INDEX,
      "compare-mode toggle markup")
check("compare.mode_client_js",
      all(s in APPJS for s in ('data-compare-mode', "compareMode", "pure_weight", "compare-mode-name", "tradeMapHtml")),
      "app.js compare mode hooks")
cm = (P.get("compare_modes") or {}).get("modes") or {}
sh = ((cm.get("pure_weight") or {}).get("shared") or {})
check("compare.pure_params_shared",
      abs(sh.get("dsr_cap", -1) - 0.2) < 1e-9 and abs(sh.get("stress_add", -1) - 3.0) < 1e-9
      and abs(sh.get("dividend_yield", -1) - 2.0) < 1e-9 and sh.get("tax_treatment") == "isa", sh)
p_ai = simulate(P, "bronze", "flat", "ai", compare_mode="pure_weight")
p_div = simulate(P, "bronze", "flat", "div", compare_mode="pure_weight")
s_ai = simulate(P, "bronze", "flat", "ai")
check("compare.pure_model_equal_conditions",
      p_ai["params"]["dsrCap"] == p_div["params"]["dsrCap"] == sh.get("dsr_cap")
      and p_ai["params"]["stressAdd"] == p_div["params"]["stressAdd"] == sh.get("stress_add")
      and p_ai["params"]["dy"] == p_div["params"]["dy"] == sh.get("dividend_yield")
      and p_ai["params"]["taxIsa"] is True and p_div["params"]["taxIsa"] is True
      and p_ai["input"]["weights"] != p_div["input"]["weights"]
      and p_ai["params"]["stressRate"] == p_div["params"]["stressRate"] == 7.7,
      {"ai_dsr": p_ai["params"]["dsrCap"], "div_dsr": p_div["params"]["dsrCap"], "ai_stress": p_ai["params"]["stressAdd"], "stressRate": p_ai["params"]["stressRate"]})
check("compare.pure_model_differs_from_strategy", abs(p_ai["netWorth"] - s_ai["netWorth"]) > 1e6 and s_ai["params"]["dsrCap"] == 0.4,
      {"pure": p_ai["netWorth"], "strategy": s_ai["netWorth"]})
check("compare.pure_faq", "‘전략 차이 비교’와 ‘순수 비중 비교’는 무엇이 다른가요?" in faq_q and "순수 비중 비교" in README)

# ------------------------------------------------------------------ summary
failed = [r for r in results if not r["ok"]]
print("consistency asserts: %d, failed: %d" % (len(results), len(failed)))
for r in failed:
    print("  FAIL:", r["name"], r["detail"])
print("RESULT:", "PASS" if not failed else "FAIL")
sys.exit(0 if not failed else 1)
