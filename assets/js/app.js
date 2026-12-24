/* 수저 시뮬레이터 — 브라우저 UI
 * 상태(수저·소득·생활비·금리 시나리오·전략·비중·세금)를 URL 쿼리에 반영하고,
 * 입력이 바뀔 때마다 SpoonModel.simulate 로 10년 궤적·결산·파생 문장을 다시 그린다.
 */
(function () {
  "use strict";
  var D = window.SPOON_DATA, P = D.params, M = window.SpoonModel;
  var CLASS_NAMES = { gold: "금수저", silver: "은수저", bronze: "동수저" };
  var STRAT_NAME = { ai: "AI 1위만", div: "공식 계산 분산" };
  var SCEN_NAME = { down: "하락", flat: "보합", up: "상승" };
  var WKEYS = ["house", "stock", "deposit"];

  var state = {
    spoon: "bronze", scenario: "flat", strategy: "ai", compareMode: "strategy",
    income: P.spoons.bronze.income, living: P.living_default,
    weights: { house: 70, stock: 25, deposit: 5 }, taxOn: true
  };

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function nfmt(n) { return Math.round(n).toLocaleString("ko-KR"); }

  function wonParts(n) {
    var sign = n < 0 ? "−" : "";
    n = Math.abs(n);
    if (n < 10000000) {
      var m1 = (Math.round(n / 1000) / 10);
      return [sign + m1.toLocaleString("ko-KR", { maximumFractionDigits: 1 }), "만 원"];
    }
    var eok = Math.floor(n / 100000000);
    var man = Math.round((n - eok * 100000000) / 10000);
    if (man >= 10000) { eok += 1; man -= 10000; }
    if (eok > 0 && man > 0) return [sign + nfmt(eok) + "억 " + nfmt(man), "만 원"];
    if (eok > 0 && man === 0) return [sign + nfmt(eok) + "억", "원"];
    return [sign + nfmt(man), "만 원"];
  }
  function won(n) { var p = wonParts(n); return p[0] + p[1]; }
  function wonShort(v) {
    if (Math.abs(v) >= 100000000) {
      var e = v / 100000000;
      return (Math.abs(e - Math.round(e)) < 0.05 ? nfmt(Math.round(e)) : e.toFixed(1)) + "억";
    }
    return nfmt(Math.round(v / 10000)) + "만";
  }
  function pct(x, d) { return Number(x).toFixed(d == null ? 1 : d); }
  function fmt2(x) { return Number(x).toFixed(2); }
  function spreadSign(x) { return (x >= 0 ? "+ " : "− ") + Math.abs(x).toFixed(2); }

  function readURL() {
    var q = new URLSearchParams(location.search);
    if (q.get("spoon") && P.spoons[q.get("spoon")]) {
      state.spoon = q.get("spoon");
      state.income = P.spoons[state.spoon].income;
    }
    if (q.get("scen") && P.scenarios[q.get("scen")]) state.scenario = q.get("scen");
    if (q.get("strat") && P.strategies[q.get("strat")]) state.strategy = q.get("strat");
    if (q.get("income")) state.income = clamp(parseInt(q.get("income"), 10) * 10000, 2000000, 8000000);
    if (q.get("living")) state.living = clamp(parseInt(q.get("living"), 10) * 10000, 1200000, 4000000);
    state.weights = Object.assign({}, P.strategies[state.strategy].weights);
    if (q.get("wh") != null || q.get("ws") != null || q.get("wd") != null) {
      var wh = clamp(parseInt(q.get("wh") || "0", 10), 0, 100);
      var ws = clamp(parseInt(q.get("ws") || "0", 10), 0, 100);
      var wd = clamp(parseInt(q.get("wd") || "0", 10), 0, 100);
      if (wh + ws + wd > 0) state.weights = { house: wh, stock: ws, deposit: wd };
    }
    if (q.get("tax") === "0") state.taxOn = false;
    if (q.get("cm") && P.compare_modes && P.compare_modes.modes && P.compare_modes.modes[q.get("cm")]) state.compareMode = q.get("cm");
  }

  function stateQuery() {
    var w = state.weights;
    return [
      ["spoon", state.spoon], ["scen", state.scenario], ["strat", state.strategy],
      ["income", Math.round(state.income / 10000)], ["living", Math.round(state.living / 10000)],
      ["wh", w.house], ["ws", w.stock], ["wd", w.deposit], ["tax", state.taxOn ? 1 : 0],
      ["cm", state.compareMode]
    ].map(function (kv) { return kv[0] + "=" + kv[1]; }).join("&");
  }

  function writeURL() {
    try {
      var url = location.pathname + "?" + stateQuery() + location.hash;
      history.replaceState(null, "", url);
    } catch (e) { /* file:// 등 */
    }
  }

  function currentSim() {
    return M.simulate(P, {
      spoon: state.spoon, scenario: state.scenario, strategy: state.strategy, compareMode: state.compareMode,
      income: state.income, living: state.living, weights: state.weights, taxOn: state.taxOn
    });
  }

  function otherSim() {
    var os = state.strategy === "ai" ? "div" : "ai";
    return M.simulate(P, {
      spoon: state.spoon, scenario: state.scenario, strategy: os, compareMode: state.compareMode,
      income: state.income, living: state.living, weights: P.strategies[os].weights, taxOn: state.taxOn
    });
  }

  function modeInfo(mode) {
    var ms = (P.compare_modes && P.compare_modes.modes) || {};
    return ms[mode || state.compareMode] || ms.strategy || { name_ko: "전략 차이 비교", desc_ko: "" };
  }

  function pureShared() {
    var ms = (P.compare_modes && P.compare_modes.modes) || {};
    return (ms.pure_weight && ms.pure_weight.shared) || {};
  }

  function pureSharedKo() {
    var sh = pureShared();
    return "공통 DSR " + Math.round((sh.dsr_cap || 0) * 100) + "% · 스트레스 DSR +" + fmt2(sh.stress_add || 0) + "%p · 배당 " + Number(sh.dividend_yield || 0).toFixed(1) + "% · 과세 ISA";
  }

  function modeDesc(mode) {
    var d = modeInfo(mode).desc_ko || "";
    if ((mode || state.compareMode) === "pure_weight") d = d + " (" + pureSharedKo() + ")";
    return d;
  }

  // ---------------------------------------------------------------- chart
  function svgChart(cur, other, curStrategy) {
    var W = 720, H = 300, L = 58, R = 16, T = 16, B = 30;
    var n = cur.yearly.length - 1;
    var vals = cur.yearly.map(function (y) { return y.networth; }).concat(other.yearly.map(function (y) { return y.networth; }));
    var maxV = Math.max.apply(null, vals.concat([1]));
    var exp = Math.pow(10, Math.floor(Math.log10(maxV)));
    var mult = [1, 1.2, 1.6, 2, 2.4, 3.2, 4, 4.8, 6, 8, 10], vmax = 10 * exp;
    for (var i = 0; i < mult.length; i++) { if (maxV <= mult[i] * exp) { vmax = mult[i] * exp; break; } }
    var step = vmax / 4;
    function X(yr) { return L + (W - L - R) * (yr / n); }
    function Y(v) { return T + (H - T - B) * (1 - v / vmax); }
    var curCol = curStrategy === "ai" ? "#B43A2F" : "#1F6E58";
    var othCol = "#6B6558";
    var out = [];
    out.push('<svg id="chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="10년 순자산 궤적" xmlns="http://www.w3.org/2000/svg">');
    for (var g = 0; g <= 4; g++) {
      var gv = step * g, gy = Y(gv);
      out.push('<line x1="' + L + '" y1="' + gy.toFixed(1) + '" x2="' + (W - R) + '" y2="' + gy.toFixed(1) + '" stroke="#D5CEBF" stroke-width="1"/>');
      out.push('<text x="' + (L - 6) + '" y="' + (gy + 4).toFixed(1) + '" font-size="11" fill="#6B6558" text-anchor="end" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">' + esc(wonShort(gv)) + "</text>");
    }
    for (var yr = 0; yr <= n; yr += 2) {
      out.push('<text x="' + X(yr).toFixed(1) + '" y="' + (H - 8) + '" font-size="11" fill="#6B6558" text-anchor="middle" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">' + (2026 + yr) + "</text>");
    }
    function pts(yearly) { return yearly.map(function (y) { return [X(y.year), Y(Math.max(0, y.networth))]; }); }
    function path(p) { return "M" + p.map(function (q) { return q[0].toFixed(1) + "," + q[1].toFixed(1); }).join(" L"); }
    var pc = pts(cur.yearly), po = pts(other.yearly);
    var area = "M" + pc[0][0].toFixed(1) + "," + Y(0).toFixed(1) + " L" + pc.map(function (q) { return q[0].toFixed(1) + "," + q[1].toFixed(1); }).join(" L") + " L" + pc[pc.length - 1][0].toFixed(1) + "," + Y(0).toFixed(1) + " Z";
    out.push('<path d="' + area + '" fill="' + curCol + '" opacity="0.07"/>');
    out.push('<path d="' + path(po) + '" fill="none" stroke="' + othCol + '" stroke-width="2" stroke-dasharray="5 4" opacity="0.9"/>');
    out.push('<path d="' + path(pc) + '" fill="none" stroke="' + curCol + '" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>');
    if (cur.cashZeroYear) {
      var cz = Math.min(cur.cashZeroYear, n), yv = cur.yearly[cz].networth;
      out.push('<line x1="' + X(cz).toFixed(1) + '" y1="' + Y(Math.max(0, yv)).toFixed(1) + '" x2="' + X(cz).toFixed(1) + '" y2="' + (T + 14).toFixed(1) + '" stroke="#B43A2F" stroke-width="1" stroke-dasharray="2 3" opacity="0.55"/>');
      out.push('<circle cx="' + X(cz).toFixed(1) + '" cy="' + Y(Math.max(0, yv)).toFixed(1) + '" r="4.5" fill="#F7F4EE" stroke="#B43A2F" stroke-width="2"/>');
      out.push('<text x="' + (X(cz) - 5).toFixed(1) + '" y="' + (T + 12).toFixed(1) + '" font-size="10.5" fill="#B43A2F" text-anchor="end" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">현금고갈 ' + cur.cashZeroYear + "년 차</text>");
    }
    if (cur.forcedSaleYear) {
      var fs = Math.min(cur.forcedSaleYear, n), fv = cur.yearly[fs].networth;
      out.push('<line x1="' + X(fs).toFixed(1) + '" y1="' + Y(Math.max(0, fv)).toFixed(1) + '" x2="' + X(fs).toFixed(1) + '" y2="' + (T + 14).toFixed(1) + '" stroke="#B43A2F" stroke-width="1" stroke-dasharray="2 3" opacity="0.55"/>');
      out.push('<rect x="' + (X(fs) - 4).toFixed(1) + '" y="' + (Y(Math.max(0, fv)) - 4).toFixed(1) + '" width="8" height="8" fill="#B43A2F" transform="rotate(45 ' + X(fs).toFixed(1) + " " + Y(Math.max(0, fv)).toFixed(1) + ')"/>');
      out.push('<text x="' + (X(fs) + 5).toFixed(1) + '" y="' + (T + 12).toFixed(1) + '" font-size="10.5" fill="#B43A2F" text-anchor="start" font-family="Noto Sans KR, Noto Sans CJK KR, sans-serif">강제매각 ' + cur.forcedSaleYear + "년 차</text>");
    }
    out.push("</svg>");
    return out.join("");
  }

  // ---------------------------------------------------------------- result HTML
  function classMoveHtml(cur) {
    var tag;
    if (cur.classMove > 0) tag = '<span class="tag up">' + cur.classMove + "단계 상승</span>";
    else if (cur.classMove < 0) tag = '<span class="tag down">' + Math.abs(cur.classMove) + "단계 하락</span>";
    else tag = '<span class="tag flat">제자리</span>';
    return "출발 " + CLASS_NAMES[cur.startClass] + " → 2036년 " + CLASS_NAMES[cur.finalClass] + " " + tag;
  }

  function compareLineHtml(cur, other, otherLabel, compareMode) {
    var gap = cur.netWorth - other.netWorth;
    var b = gap >= 0 ? '<b class="pos">' + esc(won(Math.abs(gap))) + " 앞섰습니다</b>" : '<b class="neg">' + esc(won(Math.abs(gap))) + " 뒤졌습니다</b>";
    var lead = compareMode === "pure_weight" ? "입력 조건과 DSR·세금·배당까지 같게 두고 비중만 " : "입력 조건은 같고 전략 가정만 ";
    return lead + "<b>" + esc(otherLabel) + "</b>으로 바꾸면 " + esc(won(other.netWorth)) + " — " + b;
  }

  function ledgerCellsHtml(cur) {
    var cells = [];
    cells.push(["월 원리금 / 소득", pct(cur.payRatio0) + "<small>%</small> · " + esc(won(cur.pay0)), cur.payRatio0 >= 30 ? "neg" : ""]);
    cells.push(["10년 총 이자", esc(won(cur.interestTotal)), cur.interestTotal > 0 ? "neg" : ""]);
    cells.push(["총 세금 (취득·보유·금융·양도)", esc(won(cur.taxTotal)), ""]);
    cells.push(["순자산 배수", "×" + cur.multiple.toFixed(2), cur.multiple >= 1.25 ? "pos" : ""]);
    cells.push(["실질 순자산 (물가 " + pct(P.inflation) + "% 보정)", esc(won(cur.realNetWorth)), ""]);
    if (cur.cashZeroYear || cur.forcedSaleYear) {
      var v = [];
      if (cur.cashZeroYear) v.push(cur.cashZeroYear + "년 차");
      if (cur.forcedSaleYear) v.push(cur.forcedSaleYear + "년 차");
      cells.push(["현금고갈 / 강제매각", v.join(" / "), "neg"]);
    } else {
      cells.push(["현금고갈 / 강제매각", '없음 <small>(버팀)</small>', "pos"]);
    }
    return cells.map(function (c) {
      return '<div class="ledger-cell"><div class="k">' + esc(c[0]) + '</div><div class="v ' + c[2] + '">' + c[1] + "</div></div>";
    }).join("");
  }

  function breakdownHtml(cur, other, otherLabel) {
    function m(n) { return n > 0 ? "−" + won(n) : "0만 원"; }
    var rows = [
      ["10년 뒤 순자산", won(cur.netWorth), won(other.netWorth)],
      ["· 부동산 평가액", won(cur.final.house), won(other.final.house)],
      ["· 주식", won(cur.final.stock), won(other.final.stock)],
      ["· 예금", won(cur.final.deposit), won(other.final.deposit)],
      ["· 대출 잔액", m(cur.final.loan), m(other.final.loan)],
      ["· 양도세 간이 추정", m(cur.final.saleTax), m(other.final.saleTax)],
      ["2036년 계급", CLASS_NAMES[cur.finalClass], CLASS_NAMES[other.finalClass]]
    ];
    var suffix = state.compareMode === "pure_weight" ? " (같은 입력 + DSR·세금·배당 동일 · 비중만 변경)" : " (같은 입력 · 전략 가정만 변경)";
    var html = '<table class="data"><thead><tr><th>항목</th><th class="r">이번 선택</th><th class="r">' + esc(otherLabel) + suffix + '</th></tr></thead><tbody>';
    rows.forEach(function (r) {
      html += "<tr><td>" + esc(r[0]) + '</td><td class="r">' + esc(r[1]) + '</td><td class="r">' + esc(r[2]) + "</td></tr>";
    });
    return html + "</tbody></table>";
  }

  function compareConditionsHtml(cur, other) {
    var ci = cur.input, oi = other.input;
    var cst = P.strategies[ci.strategy], ost = P.strategies[oi.strategy];
    var csp = P.spoons[ci.spoon];
    var sc = P.scenarios[ci.scenario];
    var pure = state.compareMode === "pure_weight";
    var sh = pureShared();
    var mode = modeInfo(state.compareMode);
    function wts(inp) { var w = inp.weights; return Math.round(w.house) + " / " + Math.round(w.stock) + " / " + Math.round(w.deposit); }
    function ret(st) { var r = st.returns[ci.scenario]; return r.house.toFixed(1) + "% / " + r.stock.toFixed(1) + "%"; }
    function stress(add, label) { return "+" + Number(add).toFixed(2) + "%p (" + (label || "가정") + ")"; }
    var same = [
      ["출발 수저 · 초기 자산", CLASS_NAMES[ci.spoon] + " · " + won(csp.initial)],
      ["월 소득 (세후)", won(ci.income)],
      ["월 생활비", won(ci.living)],
      ["기준금리 시나리오", sc.name + " " + sc.base_rate.toFixed(2) + "%"],
      ["세금 옵션", ci.taxOn ? "반영" : "반영 안 함(세금 0)"]
    ];
    var diff;
    if (pure) {
      same = same.concat([
        ["DSR 한도 (공통)", Math.round((sh.dsr_cap || 0) * 100) + "%"],
        ["스트레스 DSR 가산 (공통)", stress(sh.stress_add || 0, sh.stress_label_ko || "공통")],
        ["배당수익률 (공통)", Number(sh.dividend_yield || 0).toFixed(1) + "%"],
        ["금융소득 과세 (공통)", sh.tax_regime_ko || "—"]
      ]);
      diff = [
        ["투자 비중 (부동산 / 주식 / 예금)", wts(ci) + "%", wts(oi) + "%"],
        ["연 수익률 가정 (부동산 / 주식 — 대상 자산)", ret(cst), ret(ost)]
      ];
    } else {
      diff = [
        ["투자 비중 (부동산 / 주식 / 예금)", wts(ci) + "%", wts(oi) + "%"],
        ["DSR 한도", Math.round(cst.dsr_cap * 100) + "%", Math.round(ost.dsr_cap * 100) + "%"],
        ["스트레스 DSR 가산", stress(cst.stress_add, cst.stress_label), stress(ost.stress_add, ost.stress_label)],
        ["연 수익률 가정 (부동산 / 주식)", ret(cst), ret(ost)],
        ["배당수익률", cst.dividend_yield.toFixed(1) + "%", ost.dividend_yield.toFixed(1) + "%"],
        ["금융소득 과세", cst.tax_regime || "—", ost.tax_regime || "—"]
      ];
    }
    var aside = pure ? "입력 5가지 + DSR·과세·배당까지 동일 · 비중만 비교" : "입력 5가지는 동일 · 전략 가정만 교체";
    var note = pure
      ? '<p class="cond-note">비교는 <b>수저·초기 자산·월 소득·월 생활비·기준금리 시나리오·세금 옵션</b>에 더해 <b>DSR ' + Math.round((sh.dsr_cap || 0) * 100) + '%·스트레스 DSR +' + fmt2(sh.stress_add || 0) + '%p·배당 ' + Number(sh.dividend_yield || 0).toFixed(1) + '%·금융소득 과세(ISA)</b>까지 두 전략에 똑같이 두고, <b>투자 비중과 대상 자산(AI 1위 편입 vs 분산 바스켓)의 수익률 가정</b>만 바꿔 추정한 것입니다. 두 열의 차이는 비중과 편입 자산에서만 나옵니다.</p>'
      : '<p class="cond-note">비교는 <b>수저·초기 자산·월 소득·월 생활비·기준금리 시나리오·세금 옵션</b>을 똑같이 두고, <b>전략 가정(투자 비중·DSR 한도·스트레스 DSR·수익률·배당·과세)</b>만 바꿔 추정한 것입니다. 두 열의 차이는 전략 가정에서만 나옵니다.</p>';
    var h = '<div class="compare-conds" id="compare-conds">' +
      '<div class="compare-mode-bar" id="compare-mode-bar"><b>비교 방식</b> <span class="mode-pill" id="compare-mode-name">' + esc(mode.name_ko || "전략 차이 비교") + '</span> <span class="mode-desc" id="compare-mode-inline">' + esc(modeDesc(state.compareMode)) + '</span></div>' +
      '<div class="subhead"><h3>비교 조건 — 무엇이 같고 무엇이 다른가</h3><span class="aside">' + esc(aside) + '</span></div>' +
      '<table class="data cond-table"><thead><tr><th>변수</th><th class="r">이번 선택: ' + esc(cst.name) + '</th><th class="r">비교: ' + esc(ost.name) + '</th><th class="r">구분</th></tr></thead><tbody>';
    same.forEach(function (r) {
      h += '<tr><td>' + esc(r[0]) + '</td><td class="r" colspan="2">' + esc(r[1]) + '</td><td class="r"><span class="cond-same">동일</span></td></tr>';
    });
    diff.forEach(function (r) {
      h += '<tr><td>' + esc(r[0]) + '</td><td class="r">' + esc(r[1]) + '</td><td class="r">' + esc(r[2]) + '</td><td class="r"><span class="cond-diff">다름</span></td></tr>';
    });
    h += '</tbody></table>' + note + '</div>';
    return h;
  }

  function assumptionStripHtml(cur) {
    var pr = cur.params;
    var suffix = state.compareMode === "pure_weight" ? " · 비교 방식: 순수 비중 비교(" + pureSharedKo() + ")" : "";
    return '<div class="assumption-strip" id="assumption-strip"><b>이 결과에 적용한 가정</b> 부동산 ' + fmt2(pr.rH) + '% · 주식 ' + fmt2(pr.rS) + '% · 예금 ' + fmt2(pr.rD) + '% · 주담대 ' + fmt2(pr.rM) + '% · 배당 ' + fmt2(pr.dy) + '% · 물가 ' + fmt2(P.inflation) + '% · 강제매각 시가 ' + Math.round(P.forced_sale_haircut * 100) + '% · DSR ' + Math.round(pr.dsrCap * 100) + '%' + suffix + '</div>';
  }

  function tradeMapHtml() {
    var tm = P.stock_tradeability || {};
    var disc = tm.disclaimer_ko || "교육용 대체 매핑 규칙 — 매수 추천 아님";
    var rows = (tm.items || []).map(function (it) {
      var cls = it.tradeable ? "trade-yes" : "trade-no";
      return '<tr><td><b>' + esc(it.used_ko) + '</b><br><span style="color:var(--muted)">' + esc(it.category_name_ko) + " · " + esc(it.category) + "</span></td>" +
        '<td><b>' + esc(it.brand) + '</b><br><span style="color:var(--muted)">' + esc(it.reason_ko || "") + "</span></td>" +
        '<td><span class="' + cls + '">' + esc(it.status_ko) + "</span></td>" +
        "<td>" + esc(it.rule_ko) + "</td></tr>";
    }).join("");
    return '<div class="trade-map" id="trade-map">' +
      '<div class="subhead"><h3>' + esc(tm.title_ko || "AI 1위 실제 편입 자산") + '</h3><span class="aside">' + esc(disc) + "</span></div>" +
      '<table class="data trade-table"><thead><tr><th>구분 · 사용처</th><th>GenRank 1위 브랜드</th><th>거래 가능 여부</th><th>매수 대체 규칙 (실제 편입 가정)</th></tr></thead><tbody>' + rows + "</tbody></table>" +
      '<p class="cond-note">' + esc(tm.note_ko || "") + " <b>" + esc(disc) + "</b></p></div>";
  }

  function assumptionsHtml(cur) {
    var pr = cur.params, st = P.strategies[cur.input.strategy];
    var mode = modeInfo(state.compareMode);
    var tradeLine = (P.assumptions && P.assumptions.stock_trade_map_ko) || "—";
    var rows = [
      ["부동산 연 수익률 (임대 포함)", fmt2(pr.rH) + "%"],
      ["주식 연 수익률 (배당 포함)", fmt2(pr.rS) + "%"],
      ["배당수익률", fmt2(pr.dy) + "%"],
      ["예금금리 (= 기준금리 " + spreadSign(P.rates.deposit_spread) + "%p)", fmt2(pr.rD) + "%"],
      ["주담대 금리 (= 기준금리 " + spreadSign(P.rates.mortgage_spread) + "%p)", fmt2(pr.rM) + "%"],
      ["스트레스 DSR 적용 금리", fmt2(pr.stressRate) + "% (= 주담대 " + fmt2(pr.r0) + "% + 가산 " + fmt2(pr.stressAdd != null ? pr.stressAdd : st.stress_add) + "%p (" + (pr.stressLabel || st.stress_label || "가정") + "))"],
      ["물가상승률 (2036 계급 경계에 적용)", fmt2(P.inflation) + "%"],
      ["강제 매각 할인", "시가의 " + Math.round(P.forced_sale_haircut * 100) + "% (" + Math.round(100 - P.forced_sale_haircut * 100) + "% 할인)"],
      ["비상금", "생활비 × " + P.emergency_months + "개월"],
      ["주식 버킷 최소 단위", "소수점 ETF 가정 — 최소 매수 단위 없음(1원 단위 배분)"],
      ["AI 1위 주식 버킷 실제 편입 (대체 매핑)", tradeLine],
      ["투자 비중", "부동산 " + Math.round(cur.input.weights.house) + "% · 주식 " + Math.round(cur.input.weights.stock) + "% · 예금 " + Math.round(cur.input.weights.deposit) + "%"],
      ["금융소득 과세", pr.taxRegime || st.tax_regime || "—"],
      ["비교 방식", (mode.name_ko || "전략 차이 비교") + " — " + modeDesc(state.compareMode)]
    ];
    var h = '<div class="assumptions-block" id="assumptions">' +
      '<div class="subhead"><h3>이 결과에 쓰인 가정</h3><span class="aside">data/model_params.json 단일 출처 · 설명용 가정</span></div>' +
      '<table class="data"><thead><tr><th>가정 항목</th><th class="r">값</th></tr></thead><tbody>';
    rows.forEach(function (r) {
      h += '<tr><td>' + esc(r[0]) + '</td><td class="r">' + esc(r[1]) + '</td></tr>';
    });
    h += '</tbody></table><p class="cond-note">수익률·금리·물가·강제매각 할인은 모두 설명을 위한 가정이며 미래를 예측하지 않습니다. 바꾸려면 <code>data/model_params.json</code>을 고치고 <code>python3 scripts/build_static.py</code>로 다시 빌드합니다.</p></div>';
    return h;
  }

  function reasonsHtml(cur, other, otherLabel) {
    var st = P.strategies[state.strategy], out = [];
    var pure = state.compareMode === "pure_weight";
    var effCap = Math.round(cur.params.dsrCap * 100);
    var gapLead = pure ? "입력 조건과 DSR·세금·배당까지 같게 두고 비중만 " : "입력 조건은 같고 전략 가정만 ";
    if (state.strategy === "ai") {
      out.push("AI 1위만 고르면 <b>DSR " + effCap + "% 한도</b>까지 대출을 받습니다: 대출 " + won(cur.loan0) + " · 주택 매수가 " + won(cur.price0) + " (자기자본 " + won(cur.down0) + " + 대출). 월 원리금은 " + won(cur.pay0) + "으로 소득의 <b>" + pct(cur.payRatio0) + "%</b>.");
      if (cur.cashZeroYear) {
        out.push("생활비 " + won(state.living) + "을 더하면 매달 <b>" + pct((state.living + cur.pay0 - state.income) / 1e4) + "만 원 적자</b> — " + P.emergency_months + "개월치 비상금이 <b>" + cur.cashZeroYear + "년 차에 바닥납니다(현금고갈)</b>.");
      } else {
        out.push("생활비 " + won(state.living) + "을 더해도 매달 흑자 — 비상금 " + P.emergency_months + "개월치로 버티며 대출을 갚아 나갑니다.");
      }
      if (cur.forcedSaleYear) {
        out.push(cur.forcedSaleYear + "년 차에는 유동자산이 모두 바닥나 <b>주택이 시가의 " + Math.round(P.forced_sale_haircut * 100) + "%로 강제 매각</b>됩니다. 대출을 상환하고 남은 돈은 예금으로 들어갑니다.");
      }
      var gap = cur.netWorth - other.netWorth;
      out.push("10년 뒤 순자산은 " + won(cur.netWorth) + " — " + gapLead + esc(otherLabel) + "으로 바꾸면 " + won(other.netWorth) + " (" + (gap >= 0 ? "+" : "−") + won(Math.abs(gap)) + ").");
    } else {
      out.push("공식 계산 분산은 <b>DSR " + effCap + "% 자율 한도</b>로 대출을 조입니다: 대출 " + won(cur.loan0) + " · 주택 " + won(cur.price0) + " · 월 원리금 " + won(cur.pay0) + "(소득의 " + pct(cur.payRatio0) + "%).");
      if (pure) {
        out.push("비상금 " + P.emergency_months + "개월치(" + won(P.emergency_months * state.living) + ")를 떼고 <b>부동산 " + Math.round(state.weights.house) + "% · 주식 " + Math.round(state.weights.stock) + "% · 예금 " + Math.round(state.weights.deposit) + "%</b>로 3분산. 순수 비중 비교에서는 과세도 두 전략에 같은 ISA 규칙(금융소득 " + Math.round(P.tax.isa_exempt / 10000).toLocaleString("ko-KR") + "만 원까지 비과세, 초과 " + pct(P.tax.isa_rate * 100) + "%)을 적용합니다.");
      } else {
        out.push("비상금 " + P.emergency_months + "개월치(" + won(P.emergency_months * state.living) + ")를 떼고 <b>부동산 " + Math.round(state.weights.house) + "% · 주식 " + Math.round(state.weights.stock) + "% · 예금 " + Math.round(state.weights.deposit) + "%</b>로 3분산, ISA로 금융소득 " + Math.round(P.tax.isa_exempt / 10000).toLocaleString("ko-KR") + "만 원까지 비과세(초과 " + pct(P.tax.isa_rate * 100) + "%)로 둡니다.");
      }
      var g2 = cur.netWorth - other.netWorth;
      out.push("10년 뒤 순자산은 " + won(cur.netWorth) + " — " + gapLead + esc(otherLabel) + "으로 바꾸면 " + won(other.netWorth) + " (" + (g2 >= 0 ? "+" : "−") + won(Math.abs(g2)) + ").");
    }
    var upBase = P.scenarios.up.base_rate, upMort = upBase + P.rates.mortgage_spread;
    var curBase = P.scenarios[state.scenario].base_rate;
    var up = M.simulate(P, { spoon: state.spoon, scenario: "up", strategy: state.strategy, compareMode: state.compareMode, income: state.income, living: state.living, weights: state.weights, taxOn: state.taxOn });
    if (state.scenario === "up") {
      out.push("금리 상승(" + fmt2(upBase) + "% · 주담대 " + fmt2(upMort) + "%) 시나리오에서는 월 원리금이 " + won(cur.pay0) + "(소득의 " + pct(cur.payRatio0) + "%)까지 오르고, 10년 뒤 순자산은 " + won(cur.netWorth) + "입니다.");
    } else {
      var chg = cur.netWorth > 0 ? (up.netWorth / cur.netWorth - 1) * 100 : 0;
      out.push("같은 입력 조건에서 금리만 " + fmt2(upBase) + "%로 올리면(" + (upBase - curBase >= 0 ? "+" : "−") + fmt2(Math.abs(upBase - curBase)) + "%p) 월 원리금이 " + won(up.pay0) + "(소득의 " + pct(up.payRatio0) + "%)로 뛰고, 10년 뒤 순자산은 " + won(up.netWorth) + " — 지금보다 <b>" + pct(chg).replace("-", "−") + "%</b> 변합니다.");
    }
    return out.map(function (s) { return "<li>" + s + "</li>"; }).join("");
  }

  function condText() {
    var sp = P.spoons[state.spoon].name;
    return sp + " · 금리 " + SCEN_NAME[state.scenario] + " " + P.scenarios[state.scenario].base_rate.toFixed(2) + "% · " + STRAT_NAME[state.strategy] + (state.compareMode === "pure_weight" ? " · 순수 비중 비교" : "");
  }

  function renderResult() {
    var cur = currentSim();
    var other = otherSim();
    var otherLabel = STRAT_NAME[state.strategy === "ai" ? "div" : "ai"];
    var wp = wonParts(cur.netWorth);
    var html = '' +
      '<div class="result-head">' +
      '  <div class="overline">10년 뒤(2036년) 순자산 · <b>' + esc(condText()) + "</b></div>" +
      '  <div class="big-number" id="nw-big">' + esc(wp[0]) + '<span class="unit">' + esc(wp[1]) + "</span></div>" +
      '  <div class="class-move" id="class-move">' + classMoveHtml(cur) + "</div>" +
      '  <p class="compare-line" id="compare-line">' + compareLineHtml(cur, other, otherLabel, state.compareMode) + "</p>" +
      assumptionStripHtml(cur) +
      "</div>" +
      '<div class="chart-wrap">' +
      '  <div class="chart-head"><div class="overline">10년 순자산 궤적 (2026 → 2036)</div>' +
      '  <div class="legend"><span><i class="' + (state.strategy === "ai" ? "brick" : "green") + '"></i>이번 선택: ' + STRAT_NAME[state.strategy] + '</span><span><i class="dash"></i>비교: ' + otherLabel + '</span></div></div>' +
      svgChart(cur, other, state.strategy) +
      "</div>" +
      '<div class="ledger-grid">' + ledgerCellsHtml(cur) + "</div>" +
      '<div class="subhead"><h3>2036년 결산표</h3><span class="aside">' + (state.compareMode === "pure_weight" ? "입력 조건 + DSR·세금·배당 동일 · 비중만 변경" : "입력 조건 동일 · 전략 가정만 변경") + '</span></div>' +
      breakdownHtml(cur, other, otherLabel) +
      compareConditionsHtml(cur, other) +
      '<div class="subhead"><h3>숫자로 읽는 이유</h3><span class="aside">입력값에서 바로 계산</span></div>' +
      '<ol class="reasons" id="reasons">' + reasonsHtml(cur, other, otherLabel) + "</ol>" +
      assumptionsHtml(cur) +
      tradeMapHtml();
    $("#result-root").innerHTML = html;
    window.__spoonLast = { cur: cur, other: other, otherLabel: otherLabel };
    updateSticky(cur, other);
    return cur;
  }

  // ---------------------------------------------------------------- mobile sticky bar
  function updateSticky(cur, other) {
    var n = $("#ms-networth"), c = $("#ms-class"), cmp = $("#ms-compare");
    if (!n) return;
    if (!cur || !other) { n.textContent = "—"; c.textContent = "—"; cmp.textContent = "—"; return; }
    n.textContent = won(cur.netWorth);
    var mv = cur.classMove > 0 ? (cur.classMove + "단계 상승") : (cur.classMove < 0 ? (Math.abs(cur.classMove) + "단계 하락") : "제자리");
    c.textContent = CLASS_NAMES[cur.startClass] + " → " + CLASS_NAMES[cur.finalClass] + " · " + mv;
    var gap = cur.netWorth - other.netWorth;
    cmp.textContent = STRAT_NAME[cur.input.strategy === "ai" ? "div" : "ai"] + " 대비 " + (gap >= 0 ? "+" : "−") + won(Math.abs(gap));
  }

  // ---------------------------------------------------------------- controls sync
  function syncControls() {
    $$(".seg-btn[data-spoon]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.spoon === state.spoon)); });
    $$(".seg-btn[data-strategy]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.strategy === state.strategy)); });
    $$(".seg-btn[data-scenario]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.scenario === state.scenario)); });
    var inc = $("#income"), liv = $("#living");
    if (inc) { inc.value = state.income; $("#income-out").textContent = won(state.income); }
    if (liv) { liv.value = state.living; $("#living-out").textContent = won(state.living); }
    WKEYS.forEach(function (k) {
      var inp = $("#w-" + k);
      if (inp) {
        inp.value = state.weights[k];
        $("#w-" + k + "-out").textContent = Math.round(state.weights[k]) + "%";
      }
    });
    var sum = $("#w-sum");
    if (sum) sum.textContent = "합계 " + Math.round(state.weights.house + state.weights.stock + state.weights.deposit) + "%";
    var tax = $("#tax-on");
    if (tax) tax.checked = state.taxOn;
    $$(".seg-btn[data-compare-mode]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.compareMode === state.compareMode)); });
    var cmd = $("#compare-mode-desc");
    if (cmd) cmd.textContent = modeDesc(state.compareMode);
    var pure = state.compareMode === "pure_weight";
    var commonCap = Math.round((pureShared().dsr_cap || 0) * 100);
    var sai = $("#strat-note-ai"), sdiv = $("#strat-note-div");
    if (sai) sai.textContent = pure ? "공통 DSR " + commonCap + "% · 비중만 비교" : "DSR " + Math.round(P.strategies.ai.dsr_cap * 100) + "% · 몰빵";
    if (sdiv) sdiv.textContent = pure ? "공통 DSR " + commonCap + "% · 비중만 비교" : "DSR " + Math.round(P.strategies.div.dsr_cap * 100) + "% · 3분산";
  }

  function rebalance(key, rawVal) {
    var v = clamp(Math.round(rawVal / 5) * 5, 0, 100);
    var others = WKEYS.filter(function (k) { return k !== key; });
    var rest = 100 - v;
    var oldSum = state.weights[others[0]] + state.weights[others[1]];
    if (oldSum <= 0) {
      state.weights[others[0]] = Math.round(rest / 2 / 5) * 5;
      state.weights[others[1]] = rest - state.weights[others[0]];
    } else {
      var a = Math.round(rest * state.weights[others[0]] / oldSum / 5) * 5;
      a = clamp(a, 0, rest);
      state.weights[others[0]] = a;
      state.weights[others[1]] = rest - a;
    }
    state.weights[key] = v;
  }

  var blocked = false;
  function refresh() {
    syncControls();
    writeURL();
    if (blocked) return;
    renderResult();
  }

  // ---------------------------------------------------------------- actions
  function setStatus(msg, ok) {
    var el = $("#act-status");
    if (!el) return;
    el.textContent = msg;
    el.style.color = ok === false ? "var(--brick)" : "var(--green)";
  }

  function checklistText() {
    var cur = currentSim();
    var tax = P.tax;
    var acqRate = M.acquisitionRate(cur.price0, tax) * (1 + tax.edu_surcharge);
    var lines = [];
    lines.push("[수저 시뮬레이터] 대출·세금 체크리스트");
    lines.push("조건: " + condText() + " · 월 소득 " + won(state.income) + " · 생활비 " + won(state.living) + " · 비중 부동산 " + Math.round(state.weights.house) + "%/주식 " + Math.round(state.weights.stock) + "%/예금 " + Math.round(state.weights.deposit) + "%");
    lines.push("비교 방식: " + (modeInfo(state.compareMode).name_ko || "") + " — " + modeDesc(state.compareMode));
    lines.push("");
    lines.push("1) DSR — 연소득 " + won(state.income * 12) + " × " + Math.round(cur.params.dsrCap * 100) + "% = 월 원리금 한도 " + won(state.income * cur.params.dsrCap));
    lines.push("   · 스트레스 DSR 금리 " + pct(cur.params.stressRate, 2) + "% (= 주담대 " + pct(cur.params.r0, 2) + "% + 스트레스 " + pct(cur.params.stressAdd, 2) + "%p)로 한도 산정 → 대출 " + won(cur.loan0));
    lines.push("   · 실제 주담대 금리 " + pct(cur.params.rM, 2) + "% · " + (P.rates.term_months / 12) + "년 원리금균등 → 월 원리금 " + won(cur.pay0) + " (소득의 " + pct(cur.payRatio0) + "%)");
    lines.push("2) 취득세 — 매매가 " + won(cur.price0) + " → 취득세율 " + pct(acqRate * 100, 2) + "% (취득세 + 지방교육세) " + won(cur.acqTax) + " · 부대비용 " + pct(P.tax.broker_fee * 100, 1) + "% 별도");
    lines.push("3) 비상금 — 생활비 × " + P.emergency_months + "개월 = " + won(P.emergency_months * state.living) + " (투자 전에 확보)");
    lines.push("4) 세금 — 배당·이자 " + pct(P.tax.fin_tax * 100) + "% 원천징수 · ISA는 " + Math.round(P.tax.isa_exempt / 10000).toLocaleString("ko-KR") + "만 원 비과세, 초과분 " + pct(P.tax.isa_rate * 100) + "% · 금투세 폐지(국내 주식 매매차익 비과세)");
    lines.push("5) 양도세 — 1주택 " + (P.tax.sale_tax_cap / 1e8) + "억 원 이하 비과세(2년 이상 보유·거주), 초과분은 간이 추정 반영");
    lines.push("6) 예금자보호 한도 1억 원(2025-09~) — 초과분은 은행별 분산");
    lines.push("7) 가정 — 부동산 " + pct(cur.params.rH) + "% · 주식 " + pct(cur.params.rS) + "% · 예금 " + pct(cur.params.rD, 2) + "% · 주담대 " + pct(cur.params.rM, 2) + "% · 배당 " + pct(cur.params.dy) + "% · 물가 " + pct(P.inflation) + "% · 강제매각 시가 " + Math.round(P.forced_sale_haircut * 100) + "% · 주식 버킷 소수점 ETF 가정");
    lines.push("8) AI 1위 주식 버킷 대체 매핑 — " + ((P.assumptions && P.assumptions.stock_trade_map_ko) || "교육용 대체 매핑 규칙, 매수 추천 아님"));
    lines.push("");
    lines.push("계산 결과: 10년 뒤 순자산 " + won(cur.netWorth) + " · 총 이자 " + won(cur.interestTotal) + " · 총 세금 " + won(cur.taxTotal));
    lines.push("(현금고갈: " + (cur.cashZeroYear ? cur.cashZeroYear + "년 차" : "없음") + " · 강제매각: " + (cur.forcedSaleYear ? cur.forcedSaleYear + "년 차" : "없음") + ")");
    lines.push("");
    lines.push("※ 투자 권유 아님 · 교육용 비교 시뮬레이션. 간이 계산이므로 실제 계약 전 금융기관·세무 전문가 확인 필요.");
    return lines.join("\n");
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      try {
        var ta = document.createElement("textarea");
        ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
        document.body.appendChild(ta); ta.select();
        document.execCommand("copy"); document.body.removeChild(ta); resolve();
      } catch (e) { reject(e); }
    });
  }

  // ---------------------------------------------------------------- share card (1080×1350)
  function drawCard() {
    var cv = $("#share-canvas");
    cv.width = 1080; cv.height = 1350;
    var g = cv.getContext("2d");
    var PAPER = "#F7F4EE", INK = "#14181F", MUTED = "#6B6558", RULE = "#D5CEBF", BRICK = "#B43A2F", GREEN = "#1F6E58";
    var SERIF = '"Noto Serif KR", "Noto Serif CJK KR", Georgia, serif';
    var SANS = '"Noto Sans KR", "Noto Sans CJK KR", "Malgun Gothic", sans-serif';
    var cur = currentSim(), other = otherSim();
    var otherLabel = STRAT_NAME[state.strategy === "ai" ? "div" : "ai"];
    var curCol = state.strategy === "ai" ? BRICK : GREEN;

    g.fillStyle = PAPER; g.fillRect(0, 0, 1080, 1350);
    var M0 = 72;

    // 마스트헤드
    g.fillStyle = INK; g.font = "700 34px " + SERIF; g.textBaseline = "alphabetic"; g.textAlign = "left";
    g.fillText("THE SPOON REPORT", M0, 84);
    g.fillStyle = MUTED; g.font = "20px " + SANS;
    g.fillText("수저 리포트", M0 + 372, 82);
    g.textAlign = "right";
    g.fillText("No. " + D.week + " · 2026.12.23.", 1080 - M0, 82);
    g.fillRect(M0, 104, 1080 - 2 * M0, 3);
    g.fillRect(M0, 112, 1080 - 2 * M0, 1);

    // 조건 + 제목
    g.textAlign = "left"; g.fillStyle = MUTED; g.font = "22px " + SANS;
    g.fillText("10년 자산 결산 · 2036년", M0, 168);
    g.fillStyle = INK; g.font = "700 52px " + SERIF;
    var cond = condText();
    var fsz = 52;
    while (g.measureText(cond).width > 1080 - 2 * M0 && fsz > 30) { fsz -= 2; g.font = "700 " + fsz + "px " + SERIF; }
    g.fillText(cond, M0, 232);

    g.fillStyle = MUTED; g.font = "24px " + SANS;
    g.fillText("10년 뒤 순자산", M0, 292);

    // 큰 숫자
    var wp = wonParts(cur.netWorth);
    var big = wp[0] + wp[1];
    var bsz = 132;
    g.font = "700 " + bsz + "px " + SERIF;
    while (g.measureText(big).width > 1080 - 2 * M0 && bsz > 60) { bsz -= 6; g.font = "700 " + bsz + "px " + SERIF; }
    g.fillStyle = INK;
    g.fillText(big, M0, 292 + bsz * 0.92);

    // 계급 이동
    var y2 = 292 + bsz * 0.92 + 58;
    g.font = "30px " + SANS; g.fillStyle = INK;
    var cmText = "출발 " + CLASS_NAMES[cur.startClass] + " → 2036년 " + CLASS_NAMES[cur.finalClass];
    g.fillText(cmText, M0, y2);
    var cmW = g.measureText(cmText).width;
    var tagText = cur.classMove > 0 ? cur.classMove + "단계 상승" : (cur.classMove < 0 ? Math.abs(cur.classMove) + "단계 하락" : "제자리");
    var tagCol = cur.classMove > 0 ? GREEN : (cur.classMove < 0 ? BRICK : MUTED);
    g.font = "24px " + SANS;
    var tw = g.measureText(tagText).width + 24;
    g.strokeStyle = tagCol; g.lineWidth = 2;
    g.strokeRect(M0 + cmW + 16, y2 - 28, tw, 38);
    g.fillStyle = tagCol; g.fillText(tagText, M0 + cmW + 28, y2);

    // 비교 문단
    var y3 = y2 + 54;
    g.strokeStyle = RULE; g.lineWidth = 1; g.beginPath(); g.moveTo(M0, y3 - 26); g.lineTo(1080 - M0, y3 - 26); g.stroke();
    g.fillStyle = INK; g.font = "28px " + SANS;
    var leadCard = state.compareMode === "pure_weight" ? "입력 조건과 DSR·세금·배당까지 같게 두고 비중만 " : "입력 조건은 같고 전략 가정만 ";
    g.fillText(leadCard + otherLabel + "으로 바꾸면 " + won(other.netWorth), M0, y3 + 12);
    var gap = cur.netWorth - other.netWorth;
    g.fillStyle = gap >= 0 ? GREEN : BRICK; g.font = "700 34px " + SANS;
    g.fillText((gap >= 0 ? "+" : "−") + won(Math.abs(gap)) + (gap >= 0 ? " 앞섬" : " 뒤짐"), M0, y3 + 62);

    // 차트
    var cx0 = M0, cx1 = 1080 - M0, cy0 = y3 + 86, cy1 = cy0 + 236;
    var n = cur.yearly.length - 1;
    var vals = cur.yearly.map(function (y) { return y.networth; }).concat(other.yearly.map(function (y) { return y.networth; }));
    var maxV = Math.max.apply(null, vals.concat([1]));
    var exp = Math.pow(10, Math.floor(Math.log10(maxV)));
    var mult = [1, 1.2, 1.6, 2, 2.4, 3.2, 4, 4.8, 6, 8, 10], vmax = 10 * exp;
    for (var i = 0; i < mult.length; i++) { if (maxV <= mult[i] * exp) { vmax = mult[i] * exp; break; } }
    function X(yr) { return cx0 + (cx1 - cx0) * yr / n; }
    function Y(v) { return cy1 - (cy1 - cy0) * v / vmax; }
    g.strokeStyle = RULE; g.lineWidth = 1; g.fillStyle = MUTED; g.font = "19px " + SANS; g.textAlign = "right";
    for (var gi = 0; gi <= 4; gi++) {
      var gv = vmax * gi / 4, gy = Y(gv);
      g.beginPath(); g.moveTo(cx0 + 96, gy); g.lineTo(cx1, gy); g.stroke();
      if (gi > 0) {
        var lbl = wonShort(gv);
        var lw = g.measureText(lbl).width;
        g.fillStyle = PAPER; g.fillRect(cx0 + 86 - lw - 4, gy - 13, lw + 8, 24);
        g.fillStyle = MUTED; g.fillText(lbl, cx0 + 86, gy + 7);
      }
    }
    g.textAlign = "center";
    for (var yr = 0; yr <= n; yr += 2) {
      g.fillText(String(2026 + yr), X(yr), cy1 + 28);
    }
    function drawLine(yearly, color, width, dash) {
      g.beginPath(); g.setLineDash(dash || []);
      yearly.forEach(function (y, idx) {
        var px = X(y.year), py = Y(Math.max(0, y.networth));
        if (idx === 0) g.moveTo(px, py); else g.lineTo(px, py);
      });
      g.strokeStyle = color; g.lineWidth = width; g.lineJoin = "round"; g.stroke(); g.setLineDash([]);
    }
    drawLine(other.yearly, MUTED, 3, [10, 8]);
    drawLine(cur.yearly, curCol, 6, []);
    if (cur.cashZeroYear) {
      var cz = Math.min(cur.cashZeroYear, n), cyv = Math.max(0, cur.yearly[cz].networth);
      g.beginPath(); g.arc(X(cz), Y(cyv), 9, 0, Math.PI * 2);
      g.fillStyle = PAPER; g.fill(); g.strokeStyle = BRICK; g.lineWidth = 4; g.stroke();
      g.fillStyle = BRICK; g.font = "22px " + SANS; g.textAlign = "left";
      g.fillText("현금고갈 " + cur.cashZeroYear + "년 차", X(cz) + 14, Y(cyv) - 14);
    }
    if (cur.forcedSaleYear) {
      var fz = Math.min(cur.forcedSaleYear, n), fyv = Math.max(0, cur.yearly[fz].networth);
      g.save(); g.translate(X(fz), Y(fyv)); g.rotate(Math.PI / 4); g.fillStyle = BRICK; g.fillRect(-8, -8, 16, 16); g.restore();
      g.fillStyle = BRICK; g.font = "22px " + SANS; g.textAlign = "left";
      g.fillText("강제매각 " + cur.forcedSaleYear + "년 차", X(fz) + 16, Y(fyv) + 30);
    }
    g.textAlign = "left";

    // 결산 지표 2×3
    var ly = cy1 + 58;
    var metrics = [
      ["월 원리금 / 소득", pct(cur.payRatio0) + "% · " + won(cur.pay0)],
      ["10년 총 이자", won(cur.interestTotal)],
      ["총 세금", won(cur.taxTotal)],
      ["순자산 배수", "×" + cur.multiple.toFixed(2)],
      ["실질 순자산(물가 " + pct(P.inflation) + "%)", won(cur.realNetWorth)],
      ["현금고갈 / 강제매각", (cur.cashZeroYear || cur.forcedSaleYear) ? ((cur.cashZeroYear ? cur.cashZeroYear + "년" : "—") + " / " + (cur.forcedSaleYear ? cur.forcedSaleYear + "년" : "—")) : "없음"]
    ];
    var colW = (1080 - 2 * M0) / 2;
    g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.moveTo(M0, ly); g.lineTo(1080 - M0, ly); g.stroke();
    metrics.forEach(function (mt, idx) {
      var col = idx % 2, row = Math.floor(idx / 2);
      var mx = M0 + col * colW, my = ly + 34 + row * 78;
      g.fillStyle = MUTED; g.font = "19px " + SANS; g.fillText(mt[0], mx, my);
      g.fillStyle = INK; g.font = "700 30px " + SANS; g.fillText(mt[1], mx, my + 34);
      g.strokeStyle = RULE; g.lineWidth = 1;
      g.beginPath(); g.moveTo(mx, my + 50); g.lineTo(mx + colW - 30, my + 50); g.stroke();
    });
    g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.moveTo(M0, ly + 34 + 3 * 78 - 22); g.lineTo(1080 - M0, ly + 34 + 3 * 78 - 22); g.stroke();

    // 푸터 — 면책 문구(고정 문구)를 카드 하단에 명시
    g.strokeStyle = INK; g.lineWidth = 3; g.beginPath(); g.moveTo(0, 1234); g.lineTo(1080, 1234); g.stroke();
    g.fillStyle = MUTED; g.font = "17px " + SANS; g.textAlign = "left";
    g.fillText("데이터: GenRank.com 공개 지수 " + D.week + " (" + D.edition + " 에디션) · 공식: 지방세법·스트레스 DSR·한국은행 기준금리", M0, 1262);
    var disc = "투자 권유 아님 · 교육용 비교 시뮬레이션 · 수익률/금리는 가정치 · 출처: GenRank.com + 공식 발표";
    var dsz = 22;
    g.font = "700 " + dsz + "px " + SANS;
    while (g.measureText(disc).width > 1080 - 2 * M0 && dsz > 13) { dsz -= 1; g.font = "700 " + dsz + "px " + SANS; }
    g.fillStyle = BRICK;
    g.fillText(disc, M0, 1300);
    g.fillStyle = MUTED; g.font = "15px " + SANS;
    g.fillText("THE SPOON REPORT 수저 시뮬레이터 · 간이 계산 · 결과 카드", M0, 1330);
    window.__spoonCardMeta = { disclaimer: disc, width: 1080, height: 1350 };
    return cv;
  }

  function downloadCard() {
    var cv = drawCard();
    var name = "수저시뮬레이터_" + P.spoons[state.spoon].name + "_" + STRAT_NAME[state.strategy].replace(/\s/g, "") + "_" + state.scenario + ".png";
    return new Promise(function (resolve) {
      if (cv.toBlob) {
        cv.toBlob(function (blob) {
          var url = URL.createObjectURL(blob);
          var a = document.createElement("a");
          a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
          setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
          resolve(name);
        }, "image/png");
      } else {
        var a2 = document.createElement("a");
        a2.href = cv.toDataURL("image/png"); a2.download = name; document.body.appendChild(a2); a2.click(); a2.remove();
        resolve(name);
      }
    });
  }

  // ---------------------------------------------------------------- status banner
  function setBanner(kind) {
    var b = $("#banner"), sub = $("#data-sub"), st = $("#data-state");
    if (!b) return;
    b.className = "banner";
    if (kind === "error") {
      b.classList.add("show");
      b.innerHTML = '<span><b>데이터 오류</b> — GenRank 스냅샷을 불러오지 못했습니다. 결과를 표시할 수 없습니다.</span><button type="button" class="retry" id="btn-retry">다시 시도</button>';
      if (st) st.innerHTML = '<span class="dot" style="background:var(--brick)"></span>데이터 오류';
      if (sub) sub.textContent = "응답 없음 · " + D.week + " 스냅샷 대기";
    } else if (kind === "empty") {
      b.classList.add("show", "info");
      b.innerHTML = '<span><b>빈 결과</b> — 이번 주 측정 결과가 비어 있어 직전 스냅샷(' + D.week + ")으로 계산합니다.</span><button type=\"button\" class=\"retry\" id=\"btn-retry\">다시 시도</button>";
      if (st) st.innerHTML = '<span class="dot" style="background:var(--gold)"></span>빈 결과';
    } else if (kind === "data-empty") {
      b.classList.add("show", "info");
      b.innerHTML = '<span><b>빈 결과</b> — GenRank 스냅샷 응답의 rankings가 비어 있어 내장 스냅샷(측정 주 ' + esc(String(D.week)) + ")으로 계속합니다. 게임과 계산기는 그대로 동작합니다.</span><button type=\"button\" class=\"retry\" id=\"btn-retry\">다시 시도</button>";
      if (st) st.innerHTML = '<span class="dot" style="background:var(--gold)"></span>빈 결과 · 내장 스냅샷 사용';
    } else if (kind === "network") {
      b.classList.add("show");
      b.innerHTML = '<span><b>네트워크 오류</b> — GenRank 스냅샷(data/snapshot.json)을 불러오지 못해 내장 스냅샷(data.js · 측정 주 ' + esc(String(D.week)) + ")으로 계속합니다. 게임과 계산기는 그대로 동작합니다.</span><button type=\"button\" class=\"retry\" id=\"btn-retry\">다시 시도</button>";
      if (st) st.innerHTML = '<span class="dot" style="background:var(--brick)"></span>네트워크 오류 · 내장 스냅샷 사용';
      if (sub) sub.textContent = "스냅샷 요청 실패 · 내장 data.js 스냅샷 사용 · 스냅샷 기준일 " + D.week;
    } else if (kind === "slow") {
      b.classList.add("show", "info");
      b.innerHTML = '<span><b>느린 응답</b> — GenRank 스냅샷을 불러오는 중입니다…</span><button type="button" class="retry" id="btn-retry">다시 시도</button>';
      if (st) st.innerHTML = '<span class="dot" style="background:var(--gold)"></span>불러오는 중';
    } else {
      b.innerHTML = "";
      if (st) st.innerHTML = '<span class="dot"></span>데이터 정상';
      if (sub) {
        var src = (D.meta && D.meta.source) || "genrank-public-web";
        var kindTxt = src === "genrank-api-v2" ? "GenRank API v2 스냅샷" : "GenRank.com 공개 지수 페이지 오프라인 스냅샷 · 실시간 API 아님";
        sub.textContent = kindTxt + " · meta.source: " + src + " · 스냅샷 기준일 " + D.week + " · " + D.edition + " 에디션 · 생성 " + fmtBuilt() + " KST";
      }
    }
    var rb = $("#btn-retry");
    if (rb) rb.addEventListener("click", function () {
      if (kind === "network" || kind === "data-empty") retryData(); else retry();
    });
  }

  // ---------------------------------------------------------------- data fetch · fallback
  // data.js(내장 스냅샷)로 먼저 그리고, 같은 오리진의 data/snapshot.json 을 fetch 해
  // 네트워크 오류·빈 rankings 응답·느린 응답을 실제로 구분해 안내한다(실패해도 내장 스냅샷으로 계속).
  var dataState = "embedded";
  window.__spoonDataState = dataState;
  var fetching = false;

  function snapshotUsable(snap) {
    try {
      var cats = snap && snap.langs && snap.langs.ko && snap.langs.ko.categories;
      if (!cats) return false;
      var keys = Object.keys(cats);
      if (!keys.length) return false;
      var ranked = 0;
      keys.forEach(function (k) {
        var c = cats[k];
        if (c && Array.isArray(c.rankings) && c.rankings.length && c.questions) ranked++;
      });
      return ranked >= 10;
    } catch (e) { return false; }
  }

  function applyFetchedSnapshot(snap) {
    try {
      var ko = snap.langs.ko;
      D.categories = ko.categories;
      D.order = ko.order;
      D.week = ko.week;
      D.edition = ko.edition;
      D.weeks = ko.weeks;
      if (snap.meta) D.meta = snap.meta;
      window.dispatchEvent(new CustomEvent("spoon:data", { detail: { source: "snapshot.json" } }));
      return true;
    } catch (e) { return false; }
  }

  function refreshData() {
    if (fetching) return Promise.resolve(window.__spoonDataState);
    if (typeof fetch !== "function" || location.protocol === "file:") return Promise.resolve(window.__spoonDataState);
    fetching = true;
    var ctrl = null;
    try { ctrl = new AbortController(); } catch (e) { ctrl = null; }
    var slowTimer = setTimeout(function () {
      if (fetching) { dataState = "fallback-slow"; window.__spoonDataState = dataState; setBanner("slow"); }
    }, 1200);
    var abortTimer = setTimeout(function () { if (ctrl) { try { ctrl.abort(); } catch (e) { } } }, 5000);
    return fetch("data/snapshot.json", { cache: "no-store", signal: ctrl ? ctrl.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (snap) {
        clearTimeout(slowTimer); clearTimeout(abortTimer); fetching = false;
        if (!snapshotUsable(snap)) {
          dataState = "fallback-empty"; window.__spoonDataState = dataState; setBanner("data-empty");
          return dataState;
        }
        if (applyFetchedSnapshot(snap)) {
          dataState = "fetched"; window.__spoonDataState = dataState; setBanner("normal");
          return dataState;
        }
        dataState = "fallback-empty"; window.__spoonDataState = dataState; setBanner("data-empty");
        return dataState;
      })
      .catch(function () {
        clearTimeout(slowTimer); clearTimeout(abortTimer); fetching = false;
        dataState = "fallback-error"; window.__spoonDataState = dataState; setBanner("network");
        return dataState;
      });
  }

  function retryData() {
    setBanner("normal");
    refreshData();
  }

  function fmtBuilt() {
    try {
      var d = new Date(D.meta.generated_at);
      var parts = new Intl.DateTimeFormat("en-CA", {
        timeZone: "Asia/Seoul",
        year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", hour12: false
      }).formatToParts(d);
      var m = {};
      parts.forEach(function (p) { m[p.type] = p.value; });
      return m.year + "-" + m.month + "-" + m.day + " " + m.hour + ":" + m.minute;
    } catch (e) { return (D.meta.generated_at || "").slice(0, 16).replace("T", " "); }
  }

  function retry() {
    try {
      var u = new URL(location.href);
      u.searchParams.delete("sim_state");
      history.replaceState(null, "", u.pathname + u.search + u.hash);
    } catch (e) { }
    boot();
  }

  function showErrorBlock() {
    var r = $("#result-root");
    if (!r) return;
    updateSticky(null);
    r.innerHTML = '<div class="result-head"><div class="overline">데이터 오류</div>' +
      '<div class="big-number">—</div>' +
      '<p class="compare-line">GenRank 스냅샷을 불러오지 못해 10년 결과를 계산할 수 없습니다. <b>다시 시도</b>를 눌러 주세요.</p></div>' +
      '<div class="actions"><button type="button" class="act primary" id="btn-retry-2">다시 시도</button></div>';
    var b2 = $("#btn-retry-2");
    if (b2) b2.addEventListener("click", retry);
  }

  function showSkeleton() {
    var r = $("#result-root");
    if (!r) return;
    updateSticky(null);
    r.innerHTML = '<div class="result-head"><div class="overline">불러오는 중…</div>' +
      '<div class="big-number" style="color:var(--muted)">…<span class="unit">계산 중</span></div>' +
      '<p class="compare-line">GenRank 스냅샷을 기다리고 있습니다. 잠시만요.</p></div>';
  }

  // ---------------------------------------------------------------- boot
  var booted = false;
  function bind() {
    if (booted) return;
    booted = true;
    var ms = $("#mobile-sticky");
    if (ms) {
      var goResult = function () {
        var r = $("#result-root");
        if (r) r.scrollIntoView({ behavior: "smooth", block: "start" });
      };
      ms.addEventListener("click", goResult);
      ms.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); goResult(); }
      });
    }
    $$(".seg-btn[data-spoon], .qs-btn[data-spoon]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.spoon = b.dataset.spoon;
        state.income = P.spoons[state.spoon].income;
        refresh();
      });
    });
    $$(".seg-btn[data-strategy]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.strategy = b.dataset.strategy;
        var w = P.strategies[state.strategy].weights;
        state.weights = { house: w.house, stock: w.stock, deposit: w.deposit };
        refresh();
      });
    });
    $$(".seg-btn[data-compare-mode]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.compareMode = b.dataset.compareMode;
        refresh();
      });
    });
    $$(".seg-btn[data-scenario]").forEach(function (b) {
      b.addEventListener("click", function () { state.scenario = b.dataset.scenario; refresh(); });
    });
    var inc = $("#income");
    if (inc) inc.addEventListener("input", function () {
      state.income = clamp(parseInt(inc.value, 10), 2000000, 8000000);
      refresh();
    });
    var liv = $("#living");
    if (liv) liv.addEventListener("input", function () {
      state.living = clamp(parseInt(liv.value, 10), 1200000, 4000000);
      refresh();
    });
    WKEYS.forEach(function (k) {
      var inp = $("#w-" + k);
      if (inp) inp.addEventListener("input", function () {
        rebalance(k, parseInt(inp.value, 10));
        refresh();
      });
    });
    var tax = $("#tax-on");
    if (tax) tax.addEventListener("change", function () { state.taxOn = !!tax.checked; refresh(); });

    var share = $("#btn-share");
    if (share) share.addEventListener("click", function () {
      var url = location.origin + location.pathname + "?" + stateQuery() + location.hash;
      copyText(url).then(function () { setStatus("조건 링크를 복사했습니다 — " + url); }, function () { setStatus("복사 권한이 없어 링크를 표시했습니다: " + url, false); });
    });
    var chk = $("#btn-checklist");
    if (chk) chk.addEventListener("click", function () {
      copyText(checklistText()).then(function () { setStatus("대출·세금 체크리스트를 복사했습니다."); }, function () { setStatus("복사하지 못했습니다.", false); });
    });
    var card = $("#btn-card");
    if (card) card.addEventListener("click", function () {
      downloadCard().then(function (name) { setStatus("결과 카드(1080×1350 PNG)를 저장했습니다: " + name); });
    });
  }

  function boot() {
    bind();
    var q = new URLSearchParams(location.search);
    var kind = q.get("sim_state");
    blocked = kind === "error";
    if (kind === "error") {
      setBanner("error"); showErrorBlock();
      return;
    }
    if (kind === "empty") {
      setBanner("empty"); syncControls(); renderResult(); writeURL();
      return;
    }
    if (kind === "slow") {
      setBanner("slow"); syncControls(); showSkeleton();
      setTimeout(function () { setBanner("normal"); syncControls(); renderResult(); writeURL(); }, 1400);
      return;
    }
    setBanner("normal");
    syncControls();
    renderResult();
    refreshData();
  }

  // 게임(game.js)과 공유하는 인터페이스
  window.SpoonApp = {
    refreshData: refreshData,
    retryData: retryData,
    setBanner: setBanner,
    onGameStart: function () { /* 계산기는 백그라운드에서 이미 렌더된 상태 유지 */ }
  };

  readURL();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
