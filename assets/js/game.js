/* 수저 시뮬레이터 v2 — 「AI 1위 추리 서바이벌」 (10년 턴제 + 20년 연장)
 *
 * 실제 데이터 사실: GenRank 스냅샷(지수·브랜드·점수·전주 순위 변동·질문 수)에서 계산.
 * 교육용 수익 연출(가정): 자산 증감·콤보 배율·타이밍 보너스·계급 승급 — 미래 예측 아님.
 * 상태: localStorage(spoonGameV2) — 최고 기록·소리 설정·체크리스트.
 * 시드: URL ?seed=... (기본 = 스냅샷 측정 주 2026-12-20) — 같은 시드는 같은 사건 순서.
 */
(function () {
  "use strict";

  var D = window.SPOON_DATA || {};
  var GENRANK = "https://www.genrank.com";
  var STORE_KEY = "spoonGameV2";
  var SPOON_NAMES = { bronze: "동수저", silver: "은수저", gold: "금수저" };
  var GOALS = {
    jeonse: { label: "전세 탈출", target: 200000000, desc: "전세 보증금 마련" },
    home: { label: "내 집", target: 500000000, desc: "내 집 마련" },
    retire: { label: "노후 자산", target: 800000000, desc: "노후 자산 만들기" }
  };
  var START_LEVEL = { bronze: 0, silver: 1, gold: 2 };
  var GRADE_BY_LEVEL = {
    "-1": { name: "위기", cls: "grade-crisis" },
    "0": { name: "동수저", cls: "grade-bronze" },
    "1": { name: "은수저", cls: "grade-silver" },
    "2": { name: "금수저", cls: "grade-gold" },
    "3": { name: "다이아 수저", cls: "grade-diamond" }
  };
  var CHOICES = {
    enter: { label: "진입", sub: "1위에 몰빵", cls: "choice-enter" },
    split: { label: "분산", sub: "3분할로 나누기", cls: "choice-split" },
    wait: { label: "관망", sub: "현금 대기", cls: "choice-hold" }
  };
  // 타이밍 방어 이벤트 — 완료 턴 번호(1-based, 0=없음) 뒤에 발생. 선택형(건너뛰기·무응답 자동 스킵).
  var TIMING_EVENTS = [
    { key: "rate_shock", turn: 3, title: "금리 쇼크", desc: "기준금리가 갑자기 뛰었습니다. 대출 이자 부담이 커지기 전에 움직이는 바늘이 가운데 초록 구간을 지날 때 방어하세요." },
    { key: "jeonse", turn: 6, title: "전세 만기", desc: "전세 만기일이 돌아왔습니다. 보증금을 지킬 타이밍을 노리세요." },
    { key: "overheat", turn: 9, title: "과열 조정", desc: "AI 1위에 쏠렸던 자금이 흔들립니다. 충격을 막아낼 타이밍을 노리세요." },
    { key: "rate_shock2", turn: 11, title: "2차 금리 쇼크", desc: "연장전 — 다시 금리가 흔들립니다. 선택형 타이밍 방어." }
  ];
  var TIMING = {
    perfect: { label: "PERFECT", bonus: 0.06, cls: "perfect", text: "PERFECT! 완벽 방어 — 교육용 보너스 +6.0%" },
    good: { label: "GOOD", bonus: 0.03, cls: "good", text: "GOOD — 방어 성공, 교육용 보너스 +3.0%" },
    miss: { label: "MISS", bonus: -0.04, cls: "miss", text: "MISS — 충격을 맞았습니다. 교육용 −4.0% (게임은 계속됩니다)" },
    skip: { label: "건너뜀", bonus: 0, cls: "skip", text: "건너뜀 — 보너스 없음 (게임은 계속됩니다)" }
  };
  var CAUTION_WORDS = ["금리", "대출", "이자", "할부", "수수료", "요금", "가격", "저렴", "싼", "싸게", "가성비", "할인", "무료", "구독료", "비용", "사기", "걱정", "신용점수", "안전", "위험"];

  // ------------------------------------------------------------------ 유틸
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function nfmt(n) { return Math.round(n).toLocaleString("ko-KR"); }
  function wonParts(n) {
    var sign = n < 0 ? "−" : "";
    n = Math.abs(n);
    if (n < 10000000) {
      var m1 = Math.round(n / 1000) / 10;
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
  function signedWon(n) { return (n >= 0 ? "+" : "−") + won(Math.abs(n)); }
  function wonShort(v) {
    if (Math.abs(v) >= 100000000) {
      var e = v / 100000000;
      return (Math.abs(e - Math.round(e)) < 0.05 ? nfmt(Math.round(e)) : e.toFixed(1)) + "억";
    }
    return nfmt(Math.round(v / 10000)) + "만";
  }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  // ------------------------------------------------------------------ 저장소
  function loadStore() {
    try { return JSON.parse(localStorage.getItem(STORE_KEY) || "{}") || {}; } catch (e) { return {}; }
  }
  function saveStore(s) {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(s)); } catch (e) { /* 저장 불가 환경 */ }
  }

  // ------------------------------------------------------------------ 시드 · 무작위
  function hashSeed(str) {
    var h = 2166136261 >>> 0;
    for (var i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function mulberry32(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      var t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function shuffle(arr, rnd) {
    var a = arr.slice();
    for (var i = a.length - 1; i > 0; i--) {
      var j = Math.floor(rnd() * (i + 1));
      var t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }

  // ------------------------------------------------------------------ 상태
  var state = {
    seed: "",
    spoon: "bronze",
    goal: "jeonse",
    mode: "main",        // main | ext
    turnIdx: 0,
    asset: 0,
    initial: 0,
    combo: 0,
    maxCombo: 0,
    hits: 0,
    turns: 0,
    history: [],         // {turnNo, yearNo, year, catKey, catName, brand, choice, judgment, delta, asset, level}
    doneEvents: {},
    phase: "idle",       // idle | choice | reveal | ending
    scenes: [],
    sound: false,
    store: {}
  };

  function usableData() {
    if (!D || !D.categories || !D.order || !D.order.length) return false;
    var ok = 0;
    for (var i = 0; i < D.order.length; i++) {
      var c = D.categories[D.order[i]];
      if (c && c.rankings && c.rankings.length >= 2) ok++;
    }
    return ok >= 10;
  }

  // ------------------------------------------------------------------ 장면(사건 카드) 생성 — 전부 스냅샷 실제 값
  function analyzeCategory(key) {
    var c = D.categories[key];
    var rs = c.rankings;
    var top = rs[0], second = rs[1], last = rs[rs.length - 1];
    var total10 = 0;
    for (var i = 0; i < rs.length; i++) total10 += rs[i].score;
    var gap = top.score - second.score;
    var gapPct = second.score ? gap / second.score * 100 : 0;
    var share = total10 ? top.score / total10 : 0;
    var r110 = last && last.score ? top.score / last.score : 0;
    var topPrev = top.previous_rank != null ? top.previous_rank : top.rank;
    var newLeader = topPrev !== top.rank;
    var jumped = rs.filter(function (r) { return ((r.previous_rank != null ? r.previous_rank : r.rank) - r.rank) >= 3; })
      .map(function (r) { return { name: r.name, prev: r.previous_rank, rank: r.rank, delta: (r.previous_rank - r.rank) }; });
    var fell = rs.filter(function (r) { return (r.rank - (r.previous_rank != null ? r.previous_rank : r.rank)) >= 2; })
      .map(function (r) { return { name: r.name, prev: r.previous_rank, rank: r.rank, delta: (r.previous_rank - r.rank) }; });
    var qs = c.questions || [];
    var cautionQ = qs.filter(function (q) {
      return CAUTION_WORDS.some(function (w) { return (q.text || "").indexOf(w) >= 0; });
    });

    // 위험(함정) 점수 — 실제 데이터 신호만으로 계산
    var trap = 0;
    var signals = [];
    if (newLeader) { trap += 3; signals.push("1위 교체 (전주 " + topPrev + "위 → 이번 주 " + top.rank + "위)"); }
    if (gapPct >= 30) { trap += 2; signals.push("1·2위 격차 " + gapPct.toFixed(1) + "% — 1위 " + top.score.toFixed(1) + "점 vs 2위 " + second.score.toFixed(1) + "점"); }
    if (jumped.length) { trap += 2; signals.push("상위 10위 안 급등 — " + jumped[0].name + " " + jumped[0].prev + "위→" + jumped[0].rank + "위 (▲" + jumped[0].delta + ")"); }
    if (share >= 0.20) { trap += 2; signals.push("상위 10위 점수 합의 " + (share * 100).toFixed(1) + "%를 1위 한 곳이 차지"); }
    if (r110 >= 4) { trap += 1; signals.push("1위 점수 ÷ 10위 점수 = " + r110.toFixed(1) + "배"); }
    if (qs.length && (cautionQ.length / qs.length) >= 0.4) { trap += 1; signals.push("질문 목록 " + qs.length + "개 중 " + cautionQ.length + "개가 금리·수수료·가격 등 조건 질문"); }
    if (fell.length) { signals.push("하락 — " + fell[0].name + " " + fell[0].prev + "위→" + fell[0].rank + "위"); }

    var level = trap >= 4 ? "trap" : (trap >= 2 ? "caution" : "stable");
    return {
      key: key,
      catName: c.name,
      week: c.week || D.week,
      edition: c.edition || D.edition,
      brandsCount: c.brands || 0,
      qCount: c.questions_count != null ? c.questions_count : qs.length,
      qListed: qs.length,
      cautionCount: cautionQ.length,
      top: { name: top.name, score: top.score, rank: top.rank, prev: topPrev, href: top.href, slug: top.slug },
      second: { name: second.name, score: second.score, rank: second.rank, prev: second.previous_rank },
      last: last ? { name: last.name, score: last.score } : null,
      gap: gap, gapPct: gapPct, share: share, r110: r110, newLeader: newLeader,
      jumped: jumped, fell: fell,
      trap: trap, signals: signals, level: level,
      sampleQuestion: qs.length ? { text: qs[0].text, href: qs[0].href } : null,
      links: {
        cat: GENRANK + (c.href || ("/ko-kr/c/" + key)),
        brand: GENRANK + (top.href || ("/ko-kr/e/" + encodeURIComponent(top.slug || top.name)))
      }
    };
  }

  function buildScenes(seed) {
    var order = D.order.slice();
    var rnd = mulberry32(hashSeed("spoon-v2|" + seed + "|" + (D.week || "")));
    var shuffled = shuffle(order, rnd);
    var picked = shuffled.slice(0, 12);
    var mainYears = [2027, 2028, 2029, 2030, 2031, 2032, 2033, 2034, 2035, 2036];
    var extYears = [2041, 2046];
    return picked.map(function (key, idx) {
      var sc = analyzeCategory(key);
      sc.idx = idx;
      sc.turnNo = idx + 1;
      sc.yearNo = idx < 10 ? idx + 1 : (idx === 10 ? 15 : 20);
      sc.year = idx < 10 ? mainYears[idx] : extYears[idx - 10];
      sc.ext = idx >= 10;
      sc.slotLabel = idx < 10 ? ((idx + 1) + "년차 · " + sc.year + "년") : ("연장 " + (idx - 9) + " · " + sc.yearNo + "년차(" + sc.year + "년)");
      return sc;
    });
  }

  // ------------------------------------------------------------------ 판정 규칙 (실제 데이터 → 판정)
  function judge(sc, choice) {
    if (sc.level === "trap") {
      if (choice === "enter") return { judgment: "과열 추격", hit: false, rate: -0.10 };
      return { judgment: "함정 회피", hit: true, rate: choice === "split" ? 0.06 : 0.02 };
    }
    if (sc.level === "caution") {
      if (choice === "split") return { judgment: "정답", hit: true, rate: 0.07 };
      return { judgment: "보통", hit: false, rate: choice === "enter" ? 0.04 : 0.02 };
    }
    if (choice === "enter") return { judgment: "정답", hit: true, rate: 0.12 };
    return { judgment: "보통", hit: false, rate: choice === "split" ? 0.04 : 0.02 };
  }

  function levelName(sc) {
    return sc.level === "trap" ? "함정 신호" : (sc.level === "caution" ? "주의 신호" : "안정");
  }

  // ------------------------------------------------------------------ 등급(계급)
  function gradeOf(asset) {
    var initial = state.initial || 1;
    var m = asset / initial;
    var delta = m >= 6 ? 3 : (m >= 3 ? 2 : (m >= 1.5 ? 1 : (m >= 0.8 ? 0 : (m >= 0.6 ? -1 : -2))));
    var lv = clamp((START_LEVEL[state.spoon] || 0) + delta, -1, 3);
    return GRADE_BY_LEVEL[String(lv)];
  }
  function levelOf(asset) {
    var initial = state.initial || 1;
    var m = asset / initial;
    var delta = m >= 6 ? 3 : (m >= 3 ? 2 : (m >= 1.5 ? 1 : (m >= 0.8 ? 0 : (m >= 0.6 ? -1 : -2))));
    return clamp((START_LEVEL[state.spoon] || 0) + delta, -1, 3);
  }

  // ------------------------------------------------------------------ 효과음 (Web Audio, 기본 꺼짐)
  var audioCtx = null;
  function sfx(kind) {
    if (!state.sound) return;
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!audioCtx) audioCtx = new AC();
      var now = audioCtx.currentTime;
      var notes = kind === "hit" ? [523.25, 783.99] : kind === "perfect" ? [659.25, 987.77, 1318.5] : kind === "good" ? [587.33, 880] : kind === "over" ? [196, 130.81] : [329.63, 246.94];
      notes.forEach(function (f, i) {
        var o = audioCtx.createOscillator(), g = audioCtx.createGain();
        o.type = kind === "over" || kind === "miss" ? "sawtooth" : "sine";
        o.frequency.value = f;
        g.gain.setValueAtTime(0.0001, now + i * 0.09);
        g.gain.exponentialRampToValueAtTime(0.09, now + i * 0.09 + 0.015);
        g.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.09 + 0.18);
        o.connect(g); g.connect(audioCtx.destination);
        o.start(now + i * 0.09); o.stop(now + i * 0.09 + 0.2);
      });
    } catch (e) { /* 소리 실패는 게임을 막지 않음 */ }
  }

  // ------------------------------------------------------------------ 연출
  function fxRing(good) {
    var fx = $("#game-fx"); if (!fx) return;
    var el = document.createElement("div");
    el.className = "fx-ring" + (good ? " good" : "");
    fx.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 650);
  }
  function fxParticles(good, n) {
    var fx = $("#game-fx"); if (!fx) return;
    var count = n || 12;
    for (var i = 0; i < count; i++) {
      var el = document.createElement("span");
      el.className = "fx-particle" + (good ? " green" : (i % 2 ? " brick" : ""));
      el.style.left = (44 + Math.random() * 12) + "%";
      el.style.top = (34 + Math.random() * 14) + "%";
      el.style.setProperty("--dx", Math.round((Math.random() - 0.5) * 220) + "px");
      el.style.setProperty("--dy", Math.round(-40 - Math.random() * 140) + "px");
      fx.appendChild(el);
      (function (node) { setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, 760); })(el);
    }
  }
  function shake() {
    var g = $("#game"); if (!g) return;
    g.classList.remove("shake");
    void g.offsetWidth;
    g.classList.add("shake");
    setTimeout(function () { g.classList.remove("shake"); }, 340);
  }

  // ------------------------------------------------------------------ 자산 표시(카운트업)
  function setAssetText(v) {
    var el = $("#game-asset"); if (el) el.textContent = won(v);
  }
  function animateAsset(from, to, cb) {
    var el = $("#game-asset");
    var start = null, dur = 650;
    state.asset = to;
    if (!el) { if (cb) cb(); return; }
    var done = false;
    function finish() { if (done) return; done = true; el.textContent = won(to); if (cb) cb(); }
    function step(ts) {
      if (done) return;
      if (start === null) start = ts;
      var t = clamp((ts - start) / dur, 0, 1);
      var eased = 1 - Math.pow(1 - t, 3);
      el.textContent = won(from + (to - from) * eased);
      if (t < 1) requestAnimationFrame(step); else finish();
    }
    try { requestAnimationFrame(step); } catch (e) { finish(); }
    setTimeout(finish, dur + 120);
  }

  function updateTopbar() {
    var sc = state.scenes[state.turnIdx];
    var ye = $("#game-year");
    if (ye) {
      if (state.phase === "ending") ye.textContent = state.mode === "ext" ? "20년 결산" : "10년 결산";
      else ye.textContent = state.mode === "ext" ? ("연장 " + (state.turnIdx - 9) + " / 2") : ((state.turnIdx + 1) + " / 10년차");
    }
    var cl = $("#game-class");
    if (cl) cl.textContent = gradeOf(state.asset).name;
    var cb = $("#game-combo");
    if (cb) {
      cb.textContent = "콤보 " + state.combo + (state.combo >= 4 ? " ×2" : (state.combo >= 2 ? " ×1.5" : ""));
      cb.classList.toggle("hot", state.combo >= 2);
    }
    setAssetText(state.asset);
    var gs = $("#game-seed");
    if (gs) gs.textContent = "SEED " + state.seed;
  }

  // ------------------------------------------------------------------ 턴 렌더
  function factBox(k, v, cls) {
    return '<div class="cf"><div class="k">' + esc(k) + '</div><div class="v ' + (cls || "") + '">' + v + "</div></div>";
  }
  function prevRankHtml(sc) {
    var d = sc.top.prev - sc.top.rank;
    if (d > 0) return '<span class="up">▲ ' + sc.top.prev + "→" + sc.top.rank + "위 상승</span>";
    if (d < 0) return '<span class="down">▼ ' + sc.top.prev + "→" + sc.top.rank + "위 하락</span>";
    return "유지 · " + sc.top.rank + "위";
  }
  function dotsHtml() {
    var out = [];
    for (var i = 0; i < state.scenes.length; i++) {
      var h = state.history[i];
      var cls = "turn-dot";
      if (h) cls += h.hit ? " hit" : " done";
      else if (i === state.turnIdx && state.phase !== "ending") cls += " now";
      out.push('<span class="' + cls + '"></span>');
    }
    return '<div class="turn-dots" aria-hidden="true">' + out.join("") + "</div>";
  }

  function renderTurn() {
    if (!state.scenes.length) { renderDataFallback(); return; }
    var sc = state.scenes[state.turnIdx];
    updateTopbar();
    var ask = sc.level === "trap"
      ? "AI 6곳이 이 지수의 1위로 꼽은 이름입니다. 지금 진입할까요, 나눠 담을까요, 지켜볼까요?"
      : (sc.level === "caution" ? "순위가 움직이는 지수입니다. 어떻게 대응할까요?"
        : "AI 6곳이 꼽은 1위입니다. 어떻게 움직일까요?");
    var headline = sc.top.name + " — " + sc.catName + " 1위 (" + sc.top.score.toFixed(1) + "점)";
    var html = "" +
      '<div class="turn-head"><span class="turn-label" id="turn-label">' + esc(sc.slotLabel) + '</span>' + dotsHtml() + "</div>" +
      '<div class="case-card" id="case-card" data-cat="' + esc(sc.key) + '">' +
        '<div class="case-year">사건 카드 · ' + esc(sc.catName) + " · GenRank 측정 주 " + esc(sc.week) + "</div>" +
        '<h3 class="case-title" id="case-title">' + esc(headline) + "</h3>" +
        '<div class="case-facts">' +
          factBox("AI 6곳 1위", "<b>" + esc(sc.top.name) + "</b><br>" + sc.top.score.toFixed(1) + "점") +
          factBox("전주 → 이번 주", prevRankHtml(sc)) +
          factBox("2위와 격차", esc(sc.second.name) + " " + sc.second.score.toFixed(1) + "점<br>차이 " + sc.gap.toFixed(1) + "점 (" + sc.gapPct.toFixed(1) + "%)") +
          factBox("AI 질문 수", sc.qCount + "개<br><small>목록 " + sc.qListed + "개 중 조건 " + sc.cautionCount + "개</small>") +
        "</div>" +
        '<p class="case-ask">' + esc(ask) + "</p>" +
        '<p class="case-src">실제 데이터 사실: <a href="' + esc(sc.links.cat) + '" target="_blank" rel="noopener">GenRank.com — ' + esc(sc.catName) + " 지수 ↗</a> · <a href=\"" + esc(sc.links.brand) + '" target="_blank" rel="noopener">' + esc(sc.top.name) + " 원문 ↗</a> · 측정 주 " + esc(sc.week) + " (" + esc(sc.edition) + " 에디션)" +
        (sc.sampleQuestion ? " · 질문 “" + esc(sc.sampleQuestion.text) + "”" : "") + "</p>" +
      "</div>" +
      '<div class="choice-row" id="choice-row">' +
        choiceBtn("enter", sc) + choiceBtn("split", sc) + choiceBtn("wait", sc) +
      "</div>";
    $("#game-stage").innerHTML = html;
    $$("#choice-row .choice-btn").forEach(function (b) {
      b.addEventListener("click", function () { choose(b.dataset.choice); });
    });
    state.phase = "choice";
  }
  function choiceBtn(key, sc) {
    var c = CHOICES[key];
    var sub = c.sub;
    if (key === "enter") sub = sc.top.name + "에 몰빵";
    if (key === "split") sub = "1위·예금·현금 3분할";
    if (key === "wait") sub = "현금으로 대기";
    return '<button type="button" class="choice-btn ' + c.cls + '" data-choice="' + key + '">' + esc(c.label) + "<small>" + esc(sub) + "</small></button>";
  }

  function dataLink(sc) {
    return '<a href="' + esc(sc.links.cat) + '" target="_blank" rel="noopener">GenRank.com — ' + esc(sc.catName) + " 지수 ↗</a> · <a href=\"" + esc(sc.links.brand) + '" target="_blank" rel="noopener">' + esc(sc.top.name) + " 원문 ↗</a>";
  }

  // ------------------------------------------------------------------ 선택 → 판정 공개
  function choose(choice) {
    if (state.phase !== "choice") return;
    var sc = state.scenes[state.turnIdx];
    var res = judge(sc, choice);
    var newCombo = res.hit ? state.combo + 1 : 0;
    var mult = newCombo >= 4 ? 2 : (newCombo >= 2 ? 1.5 : 1);
    var prevLevel = levelOf(state.asset);
    var from = state.asset;
    var gain = res.rate < 0 ? from * res.rate : from * res.rate * mult;
    var to = Math.max(0, from + gain);
    state.combo = newCombo;
    if (res.hit) { state.hits++; if (newCombo > state.maxCombo) state.maxCombo = newCombo; }
    var newLevel = levelOf(to);
    state.turns++;
    state.history.push({
      turnNo: sc.turnNo, yearNo: sc.yearNo, year: sc.year, idx: state.turnIdx,
      catKey: sc.key, catName: sc.catName, brand: sc.top.name, score: sc.top.score,
      prev: sc.top.prev, rank: sc.top.rank, level: sc.level, signals: sc.signals, trap: sc.trap,
      choice: choice, judgment: res.judgment, hit: res.hit, rate: res.rate, mult: mult,
      delta: gain, asset: to, timing: null
    });
    state.phase = "reveal";
    var jcls = res.judgment === "정답" ? "j-correct" : res.judgment === "함정 회피" ? "j-trap" : res.judgment === "과열 추격" ? "j-over" : "j-ok";
    var evidence;
    if (sc.level === "trap") {
      evidence = "과열 신호 " + sc.trap + "개 — " + sc.signals.join(" · ") + ". 이 지수의 1위는 추격보다 분산·관망이 안전한 구간으로 판정했습니다.";
    } else if (sc.level === "caution") {
      evidence = "주의 신호 " + sc.trap + "개 — " + (sc.signals.length ? sc.signals.join(" · ") : "순위 변동") + ". 분산이 균형 잡힌 선택으로 판정했습니다.";
    } else {
      evidence = "위험 신호 " + sc.trap + "개로 상대적으로 안정 — 1위 유지·낮은 쏠림·질문 조건 비중 낮음. 진입이 정답으로 판정했습니다.";
    }
    var promote = "";
    if (newLevel > prevLevel) promote = '<div class="promote-toast" id="promote-toast">승급! ' + esc(GRADE_BY_LEVEL[String(newLevel)].name) + "</div>";
    else if (newLevel < prevLevel) promote = '<div class="promote-toast" id="promote-toast" style="color:var(--brick);border-color:var(--brick);background:#FBEDEA">등급 하락 — ' + esc(GRADE_BY_LEVEL[String(newLevel)].name) + "</div>";

    var nextLabel = state.turnIdx >= 11 ? "20년 결산 보기 →" : (state.turnIdx === 9 && state.mode === "main" ? "10년 결산 보기 →" : (state.turnIdx === 9 ? "연장 1년차로 →" : "다음 해로 →"));
    var html = "" +
      '<div class="turn-head"><span class="turn-label">' + esc(sc.slotLabel) + "</span>" + dotsHtml() + "</div>" +
      '<div class="case-card" id="case-card" data-cat="' + esc(sc.key) + '">' +
        '<div class="case-year">사건 카드 · ' + esc(sc.catName) + " · GenRank 측정 주 " + esc(sc.week) + "</div>" +
        '<h3 class="case-title">' + esc(sc.top.name + " — " + sc.catName + " 1위 (" + sc.top.score.toFixed(1) + "점)") + "</h3>" +
        '<p class="case-src">실제 데이터 사실: ' + dataLink(sc) + " · 측정 주 " + esc(sc.week) + "</p>" +
      "</div>" +
      '<div class="reveal" id="reveal" data-judgment="' + esc(res.judgment) + '" data-level="' + esc(sc.level) + '">' +
        '<div class="judgment ' + jcls + '" id="judgment">' + esc(res.judgment) + (res.hit ? '<span class="combo-tag">콤보 ' + state.combo + (mult > 1 ? " · ×" + mult : "") + "</span>" : "") + "</div>" +
        '<div class="reveal-grid">' +
          '<div class="rv-box" id="rv-evidence"><h4>실제 데이터 근거 (GenRank 스냅샷 ' + esc(sc.week) + ")</h4><p>" + esc(evidence) + "</p><p>전주 " + sc.top.prev + "위 → 이번 주 " + sc.top.rank + "위 · 2위 " + esc(sc.second.name) + " " + sc.second.score.toFixed(1) + "점과 " + sc.gap.toFixed(1) + "점 차 · AI 질문 " + sc.qCount + "개</p></div>" +
          '<div class="rv-box" id="rv-assumption"><h4>교육용 수익 연출 (가정 — 실제 데이터 아님)</h4>' +
            "<p>선택: <b>" + esc(CHOICES[choice].label) + "</b> · 판정: <b>" + esc(res.judgment) + "</b></p>" +
            '<p>자산 × ' + (res.rate >= 0 ? "+" : "−") + Math.abs(res.rate * 100).toFixed(1) + "%" + (res.rate >= 0 && mult > 1 ? " × 콤보 " + mult : "") + ' = <span class="delta ' + (gain >= 0 ? "pos" : "neg") + '" id="delta">' + esc(signedWon(gain)) + "</span></p>" +
            "<p>자산 " + esc(won(from)) + " → <b>" + esc(won(to)) + "</b> " + promote + "</p></div>" +
        "</div>" +
        '<div class="reveal-actions">' +
          '<button type="button" class="act primary" id="btn-next-turn">' + esc(nextLabel) + "</button>" +
          '<span class="hint">판정은 실제 데이터, 자산 증감은 가정입니다.</span>' +
        "</div>" +
      "</div>";
    $("#game-stage").innerHTML = html;

    animateAsset(from, to);
    if (res.hit) { fxRing(true); fxParticles(true, res.judgment === "정답" ? 14 : 8); sfx(res.judgment === "정답" ? "hit" : "good"); }
    else if (res.judgment === "과열 추격") { shake(); fxRing(false); sfx("over"); }
    else { sfx("neutral"); }
    if (newLevel !== prevLevel) { setTimeout(function () { fxParticles(newLevel > prevLevel, 16); }, 120); }
    updateTopbar();
    var nb = $("#btn-next-turn");
    if (nb) nb.addEventListener("click", advance);
  }

  // ------------------------------------------------------------------ 타이밍 방어 (선택형 — 실패/무응답/건너뛰기도 루프 계속)
  var timing = { active: false, event: null, cb: null, pos: 0, dir: 1, raf: null, startTs: 0, resolved: false, autoTimer: null, closeTimer: null };

  function timingEventFor(completedTurnNo) {
    for (var i = 0; i < TIMING_EVENTS.length; i++) {
      var ev = TIMING_EVENTS[i];
      if (ev.turn === completedTurnNo && !state.doneEvents[ev.key]) return ev;
    }
    return null;
  }

  function openTiming(ev, cb) {
    timing.active = true; timing.event = ev; timing.cb = cb; timing.resolved = false;
    timing.pos = 0.12; timing.dir = 1; timing.startTs = 0;
    var modal = $("#timing-modal");
    $("#timing-title").textContent = ev.title;
    $("#timing-desc").textContent = ev.desc;
    var r = $("#timing-result");
    r.textContent = ""; r.className = "timing-result";
    $("#timing-hit").disabled = false; $("#timing-skip").disabled = false;
    modal.hidden = false;
    var last = 0;
    function frame(ts) {
      if (!timing.active || timing.resolved) return;
      if (!timing.startTs) timing.startTs = ts;
      var dt = Math.min(60, ts - last || 16); last = ts;
      var speed = 0.00062; // 1초에 약 0.62 왕복(약 3.2초에 한 번 왕복)
      timing.pos += timing.dir * speed * dt;
      if (timing.pos >= 1) { timing.pos = 1; timing.dir = -1; }
      if (timing.pos <= 0) { timing.pos = 0; timing.dir = 1; }
      var m = $("#tg-marker");
      if (m) m.style.left = (timing.pos * 100) + "%";
      timing.raf = requestAnimationFrame(frame);
    }
    timing.raf = requestAnimationFrame(frame);
    // 무응답 12초 → 자동 스킵(게임은 절대 막히지 않음)
    timing.autoTimer = setTimeout(function () { if (timing.active && !timing.resolved) resolveTiming("skip"); }, 12000);
  }

  function resolveTiming(kind) {
    if (!timing.active || timing.resolved) return;
    timing.resolved = true;
    timing.active = false;
    if (timing.raf) cancelAnimationFrame(timing.raf);
    if (timing.autoTimer) clearTimeout(timing.autoTimer);
    var t = TIMING[kind];
    var r = $("#timing-result");
    r.textContent = t.text;
    r.className = "timing-result " + t.cls;
    $("#timing-hit").disabled = true; $("#timing-skip").disabled = true;
    state.doneEvents[timing.event.key] = { kind: kind, bonus: t.bonus, title: timing.event.title };
    var from = state.asset;
    var bonus = from * t.bonus;
    var to = Math.max(0, from + bonus);
    state.history.push({
      timingEvent: timing.event.key, title: timing.event.title, kind: kind, bonusRate: t.bonus, delta: bonus, asset: to
    });
    if (kind === "perfect" || kind === "good") { fxRing(true); fxParticles(true, 12); sfx(kind === "perfect" ? "perfect" : "good"); }
    else if (kind === "miss") { shake(); fxRing(false); sfx("miss"); }
    setTimeout(function () { animateAsset(from, to); updateTopbar(); }, 60);
    timing.closeTimer = setTimeout(closeTiming, kind === "skip" ? 700 : 1500);
  }

  function closeTiming() {
    if (timing.closeTimer) { clearTimeout(timing.closeTimer); timing.closeTimer = null; }
    var modal = $("#timing-modal");
    if (modal) modal.hidden = true;
    var cb = timing.cb; timing.cb = null; timing.active = false; timing.event = null;
    if (typeof cb === "function") cb();
  }
  function timingHit() {
    if (!timing.active || timing.resolved) return;
    var dist = Math.abs(timing.pos - 0.5);
    resolveTiming(dist <= 0.035 ? "perfect" : (dist <= 0.11 ? "good" : "miss"));
  }
  function timingSkip() {
    if (!timing.active || timing.resolved) return;
    resolveTiming("skip");
  }

  function advance() {
    if (state.phase !== "reveal") return;
    var completedTurnNo = state.turnIdx + 1;
    var ev = timingEventFor(completedTurnNo);
    if (ev && state.history.some(function (h) { return h.turnNo === completedTurnNo && !h.timingEvent; })) {
      state.phase = "timing";
      openTiming(ev, nextTurn);
    } else {
      nextTurn();
    }
  }

  function nextTurn() {
    if (state.mode === "main" && state.turnIdx >= 9) { renderEnding("main"); return; }
    if (state.turnIdx >= 11) { renderEnding("ext"); return; }
    state.turnIdx++;
    renderTurn();
    scrollToGame();
  }

  function scrollToGame() {
    var g = $("#game");
    if (!g) return;
    try {
      var y = g.getBoundingClientRect().top + window.scrollY - 8;
      window.scrollTo({ top: Math.max(0, y), behavior: "auto" });
    } catch (e) { }
  }

  // ------------------------------------------------------------------ 엔딩
  function endingChartSvg(history, mode) {
    var pts = [state.initial];
    var labels = ["시작"];
    for (var i = 0; i < history.length; i++) {
      var h = history[i];
      if (h.timingEvent) { continue; }
      pts.push(h.asset);
      labels.push(h.yearNo + "년");
    }
    // 타이밍 보너스로 바뀐 자산도 연도 점에 반영: 연도별 마지막 자산으로 다시 계산
    var yearly = [state.initial];
    var yl = ["시작"];
    var lastByTurn = {};
    for (var j = 0; j < history.length; j++) {
      var x = history[j];
      if (x.timingEvent) { lastByTurn["__last"] = x.asset; continue; }
      lastByTurn[x.turnNo] = x.asset;
    }
    var turnNos = Object.keys(lastByTurn).filter(function (k) { return k !== "__last"; }).map(Number).sort(function (a, b) { return a - b; });
    for (var k = 0; k < turnNos.length; k++) {
      // 해당 턴 뒤에 타이밍 보너스가 있었으면 그 후 자산을 연도 값으로
      var tn = turnNos[k];
      var val = lastByTurn[tn];
      var nextTn = turnNos[k + 1];
      for (var m = 0; m < history.length; m++) {
        var e = history[m];
        if (e.timingEvent && m > 0) {
          // 직전 비-타이밍 기록의 turnNo 확인
          var prev = history[m - 1];
          if (!prev.timingEvent && prev.turnNo === tn) val = e.asset;
        }
      }
      yearly.push(val);
      var rec = history.filter(function (q) { return q.turnNo === tn && !q.timingEvent; })[0];
      yl.push(rec ? (rec.yearNo + "년") : "");
    }
    var W = 720, H = 240, L = 56, R = 14, T = 14, B = 28;
    var n = yearly.length - 1;
    var maxV = Math.max.apply(null, yearly.concat([1]));
    var exp = Math.pow(10, Math.floor(Math.log10(maxV)));
    var mult = [1, 1.2, 1.6, 2, 2.4, 3.2, 4, 4.8, 6, 8, 10], vmax = 10 * exp;
    for (var q = 0; q < mult.length; q++) { if (maxV <= mult[q] * exp) { vmax = mult[q] * exp; break; } }
    function X(yr) { return L + (W - L - R) * (n ? yr / n : 0); }
    function Y(v) { return T + (H - T - B) * (1 - v / vmax); }
    var out = ['<svg class="ending-chart" id="ending-chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="연도별 자산 그래프 (교육용 가정)" xmlns="http://www.w3.org/2000/svg">'];
    for (var g = 0; g <= 4; g++) {
      var gv = vmax * g / 4, gy = Y(gv);
      out.push('<line x1="' + L + '" y1="' + gy.toFixed(1) + '" x2="' + (W - R) + '" y2="' + gy.toFixed(1) + '" stroke="#D5CEBF" stroke-width="1"/>');
      out.push('<text x="' + (L - 6) + '" y="' + (gy + 4).toFixed(1) + '" font-size="11" fill="#6B6558" text-anchor="end" font-family="Noto Sans KR, sans-serif">' + esc(wonShort(gv)) + "</text>");
    }
    var stepX = n <= 10 ? 2 : 2;
    for (var s = 0; s <= n; s += stepX) {
      out.push('<text x="' + X(s).toFixed(1) + '" y="' + (H - 8) + '" font-size="10.5" fill="#6B6558" text-anchor="middle" font-family="Noto Sans KR, sans-serif">' + esc(yl[s] || "") + "</text>");
    }
    var path = "M" + yearly.map(function (v, idx) { return X(idx).toFixed(1) + "," + Y(Math.max(0, v)).toFixed(1); }).join(" L");
    out.push('<path d="' + path + '" fill="none" stroke="#1F6E58" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>');
    yearly.forEach(function (v, idx) {
      out.push('<circle cx="' + X(idx).toFixed(1) + '" cy="' + Y(Math.max(0, v)).toFixed(1) + '" r="' + (idx === n ? 5 : 3) + '" fill="#F7F4EE" stroke="#1F6E58" stroke-width="2"/>');
    });
    out.push("</svg>");
    var lastVal = yearly[yearly.length - 1];
    return { svg: out.join(""), points: yearly, labels: yl, last: lastVal };
  }

  function computeScore() {
    return Math.round(state.asset / 10000) + state.hits * 100 + state.maxCombo * 50;
  }

  function buildChecklist() {
    // 이번 게임에서 만난 지수·과열 함정 기반 체크 항목 (실제 데이터 신호)
    var items = [];
    var seen = {};
    state.history.filter(function (h) { return !h.timingEvent; }).forEach(function (h) {
      if (seen[h.catKey]) return;
      seen[h.catKey] = true;
      if (h.level === "trap") {
        items.push({ id: "trap-" + h.catKey, cat: h.catKey, level: "trap", text: "[함정] " + h.catName + " · " + h.brand + " — " + h.signals.slice(0, 2).join(" / ") + " → 1위 추격 전에 2위와 격차·질문 조건부터 확인" });
      } else if (h.level === "caution") {
        items.push({ id: "caution-" + h.catKey, cat: h.catKey, level: "caution", text: "[주의] " + h.catName + " · " + h.brand + " — " + (h.signals[0] || "순위 변동") + " → 한 곳에 몰지 말고 분산·조건 확인" });
      }
    });
    // 안정 지수에서도 최소 2개 항목이 남도록 실제 스냅샷 사실 기반 일반 점검 추가
    var top = items.slice(0, 6);
    if (top.length < 4) {
      var facts = (D.insights && D.insights.facts) || [];
      facts.slice(0, 2).forEach(function (f) {
        top.push({ id: "fact-" + f.id, cat: "", level: "fact", text: "[스냅샷] " + f.title + " — " + f.denominator });
      });
    }
    if (!top.length) top.push({ id: "generic-1", cat: "", level: "fact", text: "[스냅샷] GenRank 1위는 AI 답변 언급 순위입니다 — 투자 권유·매수 추천 아님" });
    return top;
  }

  function renderEnding(mode) {
    state.phase = "ending";
    state.mode = mode;
    var grade = gradeOf(state.asset);
    var initial = state.initial;
    var mult = initial > 0 ? state.asset / initial : 0;
    var goal = GOALS[state.goal] || GOALS.jeonse;
    var target = Math.max(goal.target, initial * 1.2);
    var goalPct = target > 0 ? state.asset / target * 100 : 0;
    var turns = state.turns || 1;
    var hitPct = state.hits / turns * 100;
    var score = computeScore();
    var chart = endingChartSvg(state.history, mode);
    var checklist = buildChecklist();
    var seedKey = state.seed;
    var saved = state.store.checklist || {};

    // 실제 데이터 원문 링크 (GenRank 만) — 이번 게임에서 만난 지수·브랜드
    var linkSeen = {}, verifyItems = [];
    state.scenes.slice(0, 12).forEach(function (sc) {
      if (linkSeen[sc.key]) return;
      linkSeen[sc.key] = true;
      verifyItems.push(sc);
    });
    var verifyHtml = verifyItems.slice(0, 8).map(function (sc) {
      var trap = sc.level === "trap";
      return '<a href="' + esc(sc.links.cat) + '" target="_blank" rel="noopener">' + (trap ? "⚠ " : "") + "GenRank — " + esc(sc.catName) + " 지수 (" + esc(sc.top.name) + " " + sc.top.score.toFixed(1) + "점) ↗</a>" +
        '<a href="' + esc(sc.links.brand) + '" target="_blank" rel="noopener">↳ ' + esc(sc.top.name) + " 원문 ↗</a>";
    }).join("");

    var checkHtml = checklist.map(function (it) {
      var key = seedKey + ":" + it.id;
      var on = !!saved[key];
      return '<li><label><input type="checkbox" class="checklist-item" data-id="' + esc(it.id) + '"' + (on ? " checked" : "") + "> <span>" + esc(it.text) + "</span></label></li>";
    }).join("");

    var duelUrl = location.origin + location.pathname + "?seed=" + encodeURIComponent(state.seed) + "&duel=1";
    var historyItems = state.history.map(function (h) {
      if (h.timingEvent) {
        return "<li>🛡 " + esc(h.title) + " — " + esc(TIMING[h.kind].label) + " (" + (h.delta >= 0 ? "+" : "−") + Math.abs(h.bonusRate * 100).toFixed(1) + "% 가정)</li>";
      }
      return "<li>" + h.yearNo + "년차 · " + esc(h.catName) + " (" + esc(h.brand) + ") — " + esc(CHOICES[h.choice].label) + " → <b>" + esc(h.judgment) + "</b> · " + esc(signedWon(h.delta)) + " (→ " + esc(won(h.asset)) + ")</li>";
    }).join("");

    var title = (mode === "ext" ? "20년 결산" : "10년 결산") + " · " + (mode === "ext" ? "2046년" : "2036년");
    var extendBtn = mode === "main"
      ? '<button type="button" class="btn-extend" id="btn-extend">20년까지 연장 (추가 2선택 + 20년 결산)</button>'
      : "";

    var html = "" +
      '<div class="ending" id="ending" data-mode="' + mode + '" data-grade="' + esc(grade.name) + '">' +
        '<div class="ending-head">' +
          '<div><div class="ending-kicker">' + esc(title) + " · 시드 " + esc(state.seed) + " · 스냅샷 기준일 " + esc(D.week) + '</div><div class="grade-badge ' + grade.cls + '" id="ending-grade">' + esc(grade.name) + "</div></div>" +
          '<div><div class="ending-kicker">최종 자산 (교육용 가정)</div><div class="ending-asset" id="ending-asset">' + esc(won(state.asset)) + '</div><div class="ending-goal" id="ending-goal">목표 ' + esc(goal.label) + " " + esc(won(target)) + " · 달성률 " + goalPct.toFixed(1) + "% (" + (state.asset >= target ? "달성" : "미달성") + ") · 출발 대비 ×" + mult.toFixed(2) + "</div></div>" +
        "</div>" +
        '<div class="ending-stats">' +
          '<div class="estat"><div class="k">적중률 (정답+함정 회피)</div><div class="v" id="ending-hitrate">' + state.hits + " / " + turns + " · " + hitPct.toFixed(1) + "%</div></div>" +
          '<div class="estat"><div class="k">최대 콤보</div><div class="v" id="ending-maxcombo">' + state.maxCombo + "연속</div></div>" +
          '<div class="estat"><div class="k">종합 점수</div><div class="v" id="ending-score">' + nfmt(score) + "점</div></div>" +
          '<div class="estat"><div class="k">출발 수저</div><div class="v">' + esc(SPOON_NAMES[state.spoon] || "") + "</div></div>" +
        "</div>" +
        '<p class="case-src">종합 점수 = 최종 자산(만 원 환산) + 적중 1회 100점 + 최대 콤보 1연속 50점 · 시드 <b>' + esc(state.seed) + "</b> · 같은 시드면 같은 사건 순서로 다시 도전할 수 있습니다.</p>" +
        '<div class="ending-chart-wrap"><div class="overline">연도별 자산 그래프 (교육용 가정)</div>' + chart.svg + "</div>" +
        '<details class="ic-more" style="margin-top:4px"><summary>연도별 선택 기록 ' + state.history.length + "건 보기</summary><ol class=\"history-list\" id=\"history-list\">" + historyItems + "</ol></details>" +
        '<div class="ending-actions" id="ending-actions">' +
          '<div class="action-card" id="action-checklist"><h3>1. 내 위험·함정 체크리스트</h3><div class="ac-sub">이번 게임에서 만난 실제 지수·과열 함정 기준 · 체크 상태는 이 브라우저에 저장(localStorage)됩니다.</div><ul class="checklist" id="checklist">' + checkHtml + '</ul><div class="actions" style="margin:6px 0 0"><button type="button" class="act" id="btn-copy-checklist">체크리스트 복사</button></div></div>' +
          '<div class="action-card" id="action-verify"><h3>2. GenRank 원문·공식 기준 검증 링크</h3><div class="ac-sub">이번 게임에 나온 지수·브랜드의 GenRank 원문만 연결했습니다(측정 주 ' + esc(D.week) + ").</div><div class=\"verify-links\" id=\"verify-links\">" + verifyHtml + '</div><div class="actions" style="margin:4px 0 0"><button type="button" class="act" id="btn-copy-links">링크 목록 복사</button></div></div>' +
          '<div class="action-card" id="action-duel"><h3>3. 주간 시드 친구 대결 · 공유 카드</h3><div class="ac-sub">같은 시드 링크를 받은 친구는 같은 사건 순서로 도전합니다. 공유 카드(1080×1350)에는 점수·계급·시드와 “투자 권유 아님 · 출처: GenRank.com”이 고정됩니다.</div><div class="duel-box"><div class="duel-link" id="duel-link">' + esc(duelUrl) + '</div><div class="actions" style="margin:0"><button type="button" class="act primary" id="btn-copy-duel">주간 시드 대결 링크 복사</button><button type="button" class="act" id="btn-game-card">공유 카드 저장 (1080×1350 PNG)</button></div></div></div>' +
        "</div>" +
        '<div class="ending-guard" id="ending-guard">투자 권유 아님 · 성공·수익 보장 아님 — 교육용 시뮬레이션입니다. 판정은 GenRank 스냅샷(' + esc(D.week) + ')의 실제 순위·점수·질문 수로 계산했고, 자산 증감·콤보 배율·타이밍 보너스·계급은 설명을 위한 가정이며 미래를 예측하지 않습니다.</div>' +
        '<div class="ending-cta-row">' + extendBtn +
          '<button type="button" class="act" id="btn-retry-same">이 시드로 다시 도전</button>' +
          '<button type="button" class="act" id="btn-retry-new">새 시드로 다시 도전</button>' +
          '<button type="button" class="act" id="btn-back-home">첫 화면으로</button>' +
        "</div>" +
        '<div class="act-status" id="game-act-status"></div>' +
      "</div>";

    $("#game-stage").innerHTML = html;
    updateTopbar();
    fxRing(true); fxParticles(true, 18); sfx("perfect");
    bindEnding(score, grade, checklist, duelUrl, mode, goal, target, goalPct, mult, hitPct, turns);
    updateBestRecord({ score: score, asset: state.asset, grade: grade.name, seed: state.seed, date: new Date().toISOString().slice(0, 10), hits: state.hits, maxCombo: state.maxCombo, mode: mode });
    setEndingMeta(score, state.asset, grade.name, mode);
    scrollToGame();
  }

  function bindEnding(score, grade, checklist, duelUrl, mode, goal, target, goalPct, mult, hitPct, turns) {
    $$(".checklist-item").forEach(function (cb) {
      cb.addEventListener("change", function () {
        var k = state.seed + ":" + cb.dataset.id;
        state.store.checklist = state.store.checklist || {};
        if (cb.checked) state.store.checklist[k] = true; else delete state.store.checklist[k];
        saveStore(state.store);
      });
    });
    var st = function (msg, ok) { var el = $("#game-act-status"); if (el) { el.textContent = msg; el.style.color = ok === false ? "var(--brick)" : "var(--green)"; } };
    var cc = $("#btn-copy-checklist");
    if (cc) cc.addEventListener("click", function () {
      var lines = ["[수저 시뮬레이터 · AI 1위 추리 서바이벌] 내 위험·함정 체크리스트", "시드 " + state.seed + " · GenRank 스냅샷 기준일 " + D.week + " · " + grade.name + " · 최종 자산 " + won(state.asset) + " · " + score + "점"];
      $$("#checklist .checklist-item").forEach(function (cb) {
        var txt = cb.parentNode.querySelector("span").textContent;
        lines.push((cb.checked ? "[x] " : "[ ] ") + txt);
      });
      lines.push("※ 실제 데이터 사실(GenRank 스냅샷)과 교육용 수익 연출(가정)을 구분합니다. 투자 권유 아님 · 출처: GenRank.com");
      copyText(lines.join("\n")).then(function () { st("체크리스트를 복사했습니다."); }, function () { st("복사 권한이 없습니다.", false); });
    });
    var cl = $("#btn-copy-links");
    if (cl) cl.addEventListener("click", function () {
      var lines = ["GenRank 원문 링크 (측정 주 " + D.week + ")"];
      $$("#verify-links a").forEach(function (a) { if (a.getAttribute("href")) lines.push(a.textContent.trim() + " — " + a.href); });
      lines.push("출처: GenRank.com");
      copyText(lines.join("\n")).then(function () { st("링크 목록을 복사했습니다."); }, function () { st("복사 권한이 없습니다.", false); });
    });
    var cd = $("#btn-copy-duel");
    if (cd) cd.addEventListener("click", function () {
      copyText(duelUrl).then(function () { st("주간 시드 대결 링크를 복사했습니다 — " + duelUrl); }, function () { st("복사 권한이 없습니다. 링크: " + duelUrl, false); });
    });
    var cg = $("#btn-game-card");
    if (cg) cg.addEventListener("click", function () {
      downloadGameCard(score, grade, goal, target, goalPct, mult, hitPct, turns).then(function (name) { st("공유 카드(1080×1350 PNG)를 저장했습니다: " + name); });
    });
    var ext = $("#btn-extend");
    if (ext) ext.addEventListener("click", function () {
      state.mode = "ext";
      state.turnIdx = 10;
      state.phase = "choice";
      renderTurn();
      scrollToGame();
    });
    var rs = $("#btn-retry-same");
    if (rs) rs.addEventListener("click", function () { startGame(state.spoon, state.goal, state.seed); });
    var rn = $("#btn-retry-new");
    if (rn) rn.addEventListener("click", function () {
      var ns = "seed-" + Date.now().toString(36);
      setSeed(ns);
      startGame(state.spoon, state.goal, ns);
    });
    var bh = $("#btn-back-home");
    if (bh) bh.addEventListener("click", exitGame);
  }

  function setEndingMeta(score, asset, gradeName, mode) {
    try {
      var t = gradeName + " · 최종 자산 " + won(asset) + " · " + nfmt(score) + "점 — " + (mode === "ext" ? "20년" : "10년") + " 결산 | 수저 시뮬레이터";
      document.title = t;
      var og = document.querySelector('meta[property="og:title"]'); if (og) og.setAttribute("content", t);
      var ogd = document.querySelector('meta[property="og:description"]');
      if (ogd) ogd.setAttribute("content", "AI 1위 추리 서바이벌 " + (mode === "ext" ? "20년" : "10년") + " 결산 — " + gradeName + " · 최종 자산 " + won(asset) + " · 적중률 " + (state.hits / Math.max(1, state.turns) * 100).toFixed(1) + "% · 시드 " + state.seed + " · 투자 권유 아님 · 출처: GenRank.com");
      var tw = document.querySelector('meta[name="twitter:title"]'); if (tw) tw.setAttribute("content", t);
    } catch (e) { }
  }
  function restoreHomeMeta() {
    try {
      document.title = (D.insights && D.insights._homeTitle) || "수저 시뮬레이터 — 전세 만기·첫 집 투자 직전, AI 1위라는데 몰빵해도 될까? | 10년 추리 서바이벌";
      var og = document.querySelector('meta[property="og:title"]'); if (og) og.setAttribute("content", document.title);
    } catch (e) { }
  }

  // ------------------------------------------------------------------ 공유 카드 (1080×1350)
  function drawGameCard(score, grade, goal, target, goalPct, mult, hitPct, turns) {
    var cv = $("#game-share-canvas");
    if (!cv) return null;
    cv.width = 1080; cv.height = 1350;
    var g = cv.getContext("2d");
    var PAPER = "#F7F4EE", INK = "#14181F", MUTED = "#6B6558", RULE = "#D5CEBF", BRICK = "#B43A2F", GREEN = "#1F6E58", GOLD = "#8A6A1F";
    var SERIF = '"Noto Serif KR", "Noto Serif CJK KR", Georgia, serif';
    var SANS = '"Noto Sans KR", "Noto Sans CJK KR", "Malgun Gothic", sans-serif';
    var M0 = 72;
    g.fillStyle = PAPER; g.fillRect(0, 0, 1080, 1350);
    g.textBaseline = "alphabetic"; g.textAlign = "left";
    g.fillStyle = INK; g.font = "700 34px " + SERIF; g.fillText("THE SPOON REPORT", M0, 84);
    g.fillStyle = MUTED; g.font = "20px " + SANS; g.fillText("AI 1위 추리 서바이벌", M0 + 372, 82);
    g.textAlign = "right"; g.fillText("SEED " + state.seed, 1080 - M0, 82);
    g.fillRect(M0, 104, 1080 - 2 * M0, 3); g.fillRect(M0, 112, 1080 - 2 * M0, 1);

    g.textAlign = "left"; g.fillStyle = MUTED; g.font = "22px " + SANS;
    g.fillText((state.mode === "ext" ? "20년 결산 · 2046년" : "10년 결산 · 2036년") + " · 스냅샷 기준일 " + D.week, M0, 168);
    g.fillStyle = BRICK; g.font = "700 96px " + SERIF; g.fillText(grade.name, M0, 272);
    g.fillStyle = MUTED; g.font = "22px " + SANS;
    g.fillText("최종 자산 (교육용 가정)", M0, 318);
    var big = won(state.asset);
    var bsz = 104; g.font = "700 " + bsz + "px " + SERIF;
    while (g.measureText(big).width > 1080 - 2 * M0 && bsz > 56) { bsz -= 6; g.font = "700 " + bsz + "px " + SERIF; }
    g.fillStyle = INK; g.fillText(big, M0, 318 + bsz * 0.94);

    var y = 318 + bsz * 0.94 + 44;
    g.strokeStyle = RULE; g.lineWidth = 1; g.beginPath(); g.moveTo(M0, y); g.lineTo(1080 - M0, y); g.stroke();
    var metrics = [
      ["종합 점수", nfmt(score) + "점"],
      ["적중률", state.hits + " / " + turns + " · " + hitPct.toFixed(1) + "%"],
      ["최대 콤보", state.maxCombo + "연속"],
      ["목표", goal.label + " " + goalPct.toFixed(0) + "%"],
      ["출발 대비", "×" + mult.toFixed(2) + " · " + SPOON_NAMES[state.spoon]],
      ["스냅샷 기준일", D.week]
    ];
    var colW = (1080 - 2 * M0) / 2;
    metrics.forEach(function (m, i) {
      var col = i % 2, row = Math.floor(i / 2);
      var mx = M0 + col * colW, my = y + 38 + row * 78;
      g.fillStyle = MUTED; g.font = "19px " + SANS; g.fillText(m[0], mx, my);
      g.fillStyle = INK; g.font = "700 30px " + SANS; g.fillText(m[1], mx, my + 34);
      g.strokeStyle = RULE; g.lineWidth = 1; g.beginPath(); g.moveTo(mx, my + 50); g.lineTo(mx + colW - 30, my + 50); g.stroke();
    });
    var footY = 1234;
    g.strokeStyle = INK; g.lineWidth = 3; g.beginPath(); g.moveTo(0, footY); g.lineTo(1080, footY); g.stroke();
    g.fillStyle = MUTED; g.font = "17px " + SANS; g.textAlign = "left";
    g.fillText("데이터: GenRank.com 공개 지수 " + D.week + " (" + D.edition + " 에디션) · 실제 데이터 사실과 교육용 가정을 구분합니다", M0, footY + 28);
    var disc = "투자 권유 아님 · 출처: GenRank.com";
    g.fillStyle = BRICK; g.font = "700 30px " + SANS; g.fillText(disc, M0, footY + 68);
    g.fillStyle = MUTED; g.font = "15px " + SANS; g.fillText("성공·수익 보장 아님 · 교육용 시뮬레이션 · 점수·계급·스냅샷 시드 " + state.seed, M0, footY + 96);
    window.__gameCardMeta = { disclaimer: disc, width: 1080, height: 1350, score: score, grade: grade.name, seed: state.seed, asset: state.asset };
    return cv;
  }

  function downloadGameCard(score, grade, goal, target, goalPct, mult, hitPct, turns) {
    var cv = drawGameCard(score, grade, goal, target, goalPct, mult, hitPct, turns);
    if (!cv) return Promise.reject(new Error("no canvas"));
    var name = "수저시뮬레이터_추리_" + grade.name.replace(/\s/g, "") + "_" + state.seed + ".png";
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

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      try {
        var ta = document.createElement("textarea");
        ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
        document.body.appendChild(ta); ta.select(); document.execCommand("copy"); document.body.removeChild(ta); resolve();
      } catch (e) { reject(e); }
    });
  }

  // ------------------------------------------------------------------ 최고 기록 · 신선도 · 모드
  function updateBestRecord(rec) {
    var s = state.store;
    if (!s.best || (rec && rec.score > s.best.score)) {
      if (rec) { s.best = rec; saveStore(s); }
    }
    var el = $("#best-record");
    if (el && s.best) {
      el.textContent = "최고 기록 — " + s.best.grade + " · " + won(s.best.asset) + " · " + nfmt(s.best.score) + "점 (" + s.best.date + ")";
    }
  }

  function daysSinceWeek() {
    try {
      var w = String(D.week || "").split("-").map(Number);
      if (w.length !== 3 || !w[0]) return 0;
      var now = new Date();
      var todayUtc = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
      var weekUtc = Date.UTC(w[0], w[1] - 1, w[2]);
      return Math.floor((todayUtc - weekUtc) / 86400000);
    } catch (e) { return 0; }
  }

  function updateFreshness() {
    var days = daysSinceWeek();
    var wb = $("#week-badge");
    if (wb) wb.textContent = "주간 시드 · 스냅샷 기준일 " + D.week + " · D+" + Math.max(0, days);
    var sb = $("#stale-banner");
    if (sb) {
      if (days > 14) {
        sb.hidden = false;
        sb.innerHTML = "<b>오래된 데이터 안내</b> — 이 스냅샷의 기준일은 " + esc(D.week) + "이며 오늘 기준 <b>" + days + "일</b> 지났습니다. 최신 GenRank 순위가 아닐 수 있습니다. 새 스냅샷이 반영되면 주간 시드로 다시 도전해 보세요. (자동 주간 갱신은 현재 보류 — 수동 갱신 시 새 시드가 됩니다.)";
      } else {
        sb.hidden = true;
      }
    }
  }

  function setSeed(seed) {
    state.seed = String(seed || D.week || "2026-12-20").replace(/[^\w가-힣.-]/g, "").slice(0, 32) || "2026-12-20";
    var el = $("#seed-badge"); if (el) el.textContent = "SEED " + state.seed;
    var gs = $("#game-seed"); if (gs) gs.textContent = "SEED " + state.seed;
    try {
      var u = new URL(location.href);
      if (u.searchParams.get("seed") !== state.seed) { u.searchParams.set("seed", state.seed); history.replaceState(null, "", u.pathname + u.search + u.hash); }
    } catch (e) { }
  }

  function setMode(mode) {
    var m = mode === "calc" ? "calc" : "game";
    document.body.classList.toggle("mode-calc", m === "calc");
    document.body.classList.toggle("mode-game", m === "game");
    if (m === "calc") document.body.classList.remove("playing");
    try {
      var u = new URL(location.href);
      if (m === "calc") u.searchParams.set("mode", "calc"); else u.searchParams.delete("mode");
      history.replaceState(null, "", u.pathname + u.search + u.hash);
    } catch (e) { }
  }

  function exitGame() {
    document.body.classList.remove("playing");
    var g = $("#game"); if (g) g.hidden = true;
    state.phase = "idle";
    restoreHomeMeta();
    setMode("game");
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  function renderDataFallback() {
    var stage = $("#game-stage");
    if (!stage) return;
    stage.innerHTML = '<div class="case-card"><div class="case-year">데이터 오류</div><h3 class="case-title">게임용 GenRank 스냅샷을 읽을 수 없습니다</h3><p>빈 결과이거나 네트워크 오류일 수 있습니다. <b>다시 시도</b>를 눌러 주세요 — 내장 스냅샷(data.js)으로도 다시 시도합니다.</p><div class="actions"><button type="button" class="act primary" id="btn-game-retry">다시 시도</button><button type="button" class="act" id="btn-game-back">첫 화면으로</button></div></div>';
    var r = $("#btn-game-retry");
    if (r) r.addEventListener("click", function () {
      if (window.SpoonApp && window.SpoonApp.refreshData) window.SpoonApp.refreshData();
      if (usableData()) startGame(state.spoon, state.goal, state.seed); else renderDataFallback();
    });
    var b = $("#btn-game-back");
    if (b) b.addEventListener("click", exitGame);
  }

  // ------------------------------------------------------------------ 시작 · 초기화
  function startGame(spoon, goal, seed) {
    state.spoon = SPOON_NAMES[spoon] ? spoon : "bronze";
    state.goal = GOALS[goal] ? goal : "jeonse";
    if (seed) setSeed(seed);
    if (!usableData()) { document.body.classList.add("playing"); var g = $("#game"); if (g) g.hidden = false; renderDataFallback(); scrollToGame(); return; }
    state.scenes = buildScenes(state.seed);
    state.initial = (D.params && D.params.spoons && D.params.spoons[state.spoon]) ? D.params.spoons[state.spoon].initial : 30000000;
    state.asset = state.initial;
    state.mode = "main";
    state.turnIdx = 0;
    state.combo = 0; state.maxCombo = 0; state.hits = 0; state.turns = 0;
    state.history = [];
    state.doneEvents = {};
    state.phase = "choice";
    document.body.classList.remove("mode-calc");
    document.body.classList.add("mode-game", "playing");
    var g = $("#game"); if (g) g.hidden = false;
    restoreHomeMetaIfNeeded();
    renderTurn();
    scrollToGame();
    if (window.SpoonApp && window.SpoonApp.onGameStart) window.SpoonApp.onGameStart();
  }
  function restoreHomeMetaIfNeeded() { /* 첫 화면 OG 메타는 HTML 기본값 유지 — 엔딩에서만 갱신 */ }

  function setSound(on) {
    state.sound = !!on;
    state.store.sound = state.sound;
    saveStore(state.store);
    var b = $("#btn-sound");
    if (b) {
      b.setAttribute("aria-pressed", state.sound ? "true" : "false");
      b.textContent = state.sound ? "🔊 소리 켜짐" : "🔇 소리 꺼짐";
    }
    if (state.sound) sfx("good");
  }

  // ------------------------------------------------------------------ 초기화
  var inited = false;
  function init() {
    if (inited) return;
    inited = true;
    state.store = loadStore();
    state.sound = !!state.store.sound;

    var q = new URLSearchParams(location.search);
    var seed = q.get("seed") ? q.get("seed").replace(/[^\w가-힣.-]/g, "").slice(0, 32) : "";
    setSeed(seed || D.week || "2026-12-20");
    updateFreshness();
    updateBestRecord(null);

    // 소리 토글 (기본 꺼짐)
    var sb = $("#btn-sound");
    if (sb) {
      sb.setAttribute("aria-pressed", state.sound ? "true" : "false");
      sb.textContent = state.sound ? "🔊 소리 켜짐" : "🔇 소리 꺼짐";
      sb.addEventListener("click", function () { setSound(!state.sound); });
    }
    // 첫 화면: 수저·목표 선택
    $$(".game-spoon").forEach(function (b) {
      b.addEventListener("click", function () {
        $$(".game-spoon").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      });
    });
    $$(".game-goal").forEach(function (b) {
      b.addEventListener("click", function () {
        $$(".game-goal").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      });
    });
    var start = $("#btn-start-game");
    if (start) start.addEventListener("click", function () {
      var sp = ($(".game-spoon[aria-pressed='true']") || {}).dataset ? $(".game-spoon[aria-pressed='true']").dataset.gspoon : "bronze";
      var gl = ($(".game-goal[aria-pressed='true']") || {}).dataset ? $(".game-goal[aria-pressed='true']").dataset.goal : "jeonse";
      startGame(sp, gl, state.seed);
    });
    var calc = $("#btn-calc-mode");
    if (calc) calc.addEventListener("click", function () {
      setMode("calc");
      var c = $("#calc"); if (c && c.scrollIntoView) c.scrollIntoView({ behavior: "auto", block: "start" });
    });
    var gm = $("#btn-game-mode");
    if (gm) gm.addEventListener("click", function () {
      setMode("game");
      window.scrollTo({ top: 0, behavior: "auto" });
    });
    var exit = $("#btn-exit-game");
    if (exit) exit.addEventListener("click", exitGame);

    // 타이밍 모달 버튼·키보드
    var th = $("#timing-hit"), ts = $("#timing-skip");
    if (th) th.addEventListener("click", timingHit);
    if (ts) ts.addEventListener("click", timingSkip);
    document.addEventListener("keydown", function (e) {
      if (!timing.active) return;
      if (e.code === "Space" || e.key === " " || e.key === "Enter") { e.preventDefault(); timingHit(); }
      else if (e.key === "Escape") { e.preventDefault(); timingSkip(); }
    });
    // 모달 바깥 클릭은 건너뛰기 (막히지 않게)
    var modal = $("#timing-modal");
    if (modal) modal.addEventListener("click", function (e) { if (e.target === modal) timingSkip(); });

    // 친구 대결 링크(?seed=...&duel=1) 안내
    if (q.get("duel") === "1") {
      var dn = $("#duel-note");
      if (dn) { dn.hidden = false; dn.textContent = "🔗 친구가 보낸 주간 시드 대전 링크로 들어왔습니다 — 시드 " + state.seed + " · 같은 사건 순서로 도전합니다."; }
    }
    // URL mode=calc
    if (q.get("mode") === "calc") {
      document.body.classList.remove("mode-game");
      document.body.classList.add("mode-calc");
    } else {
      document.body.classList.add("mode-game");
      document.body.classList.remove("mode-calc");
    }
    var g = $("#game"); if (g) g.hidden = true;

    // 데이터 갱신 이벤트(선택) — 진행 중이 아니면 다음 시작 때 새 데이터로 장면을 만든다
    window.addEventListener("spoon:data", function () { updateFreshness(); });
  }

  window.__spoonGame = {
    get state() { return state; },
    get scenes() { return state.scenes; },
    startGame: startGame,
    analyzeCategory: analyzeCategory,
    buildScenes: buildScenes,
    judge: judge,
    setMode: setMode,
    exitGame: exitGame,
    timing: timing
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
