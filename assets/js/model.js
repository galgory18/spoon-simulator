/* 수저 시뮬레이터 — 교육용 비교 시뮬레이션 엔진 (브라우저·정적 빌드 공용)
 *
 * 투자 권유가 아닙니다. 실제 수익률 예측이 아니라, 공개된 제도(취득세율·스트레스 DSR·
 * 금리 시나리오)와 공시된 가정을 같은 규칙으로 10년(2026~2036) 굴려 보는 비교 실험입니다.
 * 파라미터는 data/model_params.json 에서 옵니다(정적 빌드가 data.js 로 주입).
 */
(function (root) {
  "use strict";

  function annuity(principal, annualRatePct, months) {
    var r = annualRatePct / 100 / 12;
    if (months <= 0) return principal;
    if (Math.abs(r) < 1e-12) return principal / months;
    var pow = Math.pow(1 + r, months);
    return principal * r * pow / (pow - 1);
  }

  // 지방세법 제11조: 6억 이하 1% / 6억 초과 9억 이하 (가액 × 2 ÷ 3억 − 3)% / 9억 초과 3%
  function acquisitionRate(price, tax) {
    if (price <= tax.acq_mid_low) return tax.acq_rate_low;
    if (price <= tax.acq_mid_high) return (price * 2 / tax.acq_mid_divisor - 3) / 100;
    return tax.acq_rate_high;
  }

  function classOf(netWorth, bounds) {
    if (netWorth >= bounds.gold) return "gold";
    if (netWorth >= bounds.silver) return "silver";
    return "bronze";
  }

  var CLASS_ORDER = { bronze: 0, silver: 1, gold: 2 };

  // 비교 방식에 따른 실제 적용 전략 파라미터 (spoon_model.py 의 strategy_effective 와 같은 규칙)
  function strategyEffective(P, strategy, compareMode) {
    var st = P.strategies[strategy];
    var modes = (P.compare_modes && P.compare_modes.modes) || {};
    if (compareMode === "pure_weight" && modes[compareMode]) {
      var shared = modes[compareMode].shared || {};
      return {
        dsr_cap: shared.dsr_cap != null ? shared.dsr_cap : st.dsr_cap,
        stress_add: shared.stress_add != null ? shared.stress_add : st.stress_add,
        stress_label: shared.stress_label_ko || st.stress_label || "",
        dividend_yield: shared.dividend_yield != null ? shared.dividend_yield : st.dividend_yield,
        tax_regime: shared.tax_regime_ko || st.tax_regime || "",
        tax_isa: shared.tax_treatment === "isa"
      };
    }
    return {
      dsr_cap: st.dsr_cap, stress_add: st.stress_add, stress_label: st.stress_label || "",
      dividend_yield: st.dividend_yield, tax_regime: st.tax_regime || "", tax_isa: strategy === "div"
    };
  }

  function simulate(P, input) {
    var spoon = input.spoon, scenario = input.scenario, strategy = input.strategy;
    var sp = P.spoons[spoon], sc = P.scenarios[scenario], st = P.strategies[strategy];
    var compareMode = input.compareMode || "strategy";
    var effSt = strategyEffective(P, strategy, compareMode);
    var income = input.income != null ? input.income : sp.income;
    var living = input.living != null ? input.living : P.living_default;
    var w = input.weights || st.weights;
    var wHouse = Math.max(0, w.house), wStock = Math.max(0, w.stock), wDep = Math.max(0, w.deposit);
    var wSum = wHouse + wStock + wDep;
    if (wSum <= 0) { wHouse = 0; wStock = 0; wDep = 100; wSum = 100; }
    wHouse = wHouse / wSum * 100; wStock = wStock / wSum * 100; wDep = wDep / wSum * 100;
    var taxOn = input.taxOn !== false;

    var rM = sc.base_rate + P.rates.mortgage_spread;       // 시나리오의 주담대 금리(변동)
    var rD = sc.base_rate + P.rates.deposit_spread;         // 시나리오의 예금금리
    var r0 = P.rates.base_rate_now + P.rates.mortgage_spread;
    var stressRate = r0 + effSt.stress_add;                    // 2026-12 대출 실행 시 스트레스 DSR 금리
    var tax = P.tax;

    var E = P.emergency_months * living;                    // 비상금 = 3개월 생활비
    var C0 = Math.max(0, sp.initial - E);                   // 투자 가능 자기자본
    var dBudget = C0 * wHouse / 100;
    var loan0 = 0;
    if (dBudget > 0) {
      var monthlyCap = income * effSt.dsr_cap;                 // 월 원리금 상환 한도
      loan0 = monthlyCap * (1 - Math.pow(1 + stressRate / 100 / 12, -P.rates.term_months)) / (stressRate / 100 / 12);
    }

    // 주택 매매가: 자기자본 + 대출, 취득세·부대비용은 자기자본에서 뺀다 (반복 수렴)
    var price = dBudget + loan0;
    var feeRate = taxOn ? tax.broker_fee : 0;
    for (var it = 0; it < 40; it++) {
      var acqRate = taxOn ? acquisitionRate(price, tax) * (1 + tax.edu_surcharge) : 0;
      var eff = acqRate + feeRate;
      var next = (dBudget + loan0) / (1 + eff);
      if (Math.abs(next - price) < 100) { price = next; break; }
      price = next;
    }
    var down0 = Math.max(0, price - loan0);
    var acqTax = taxOn ? acquisitionRate(price, tax) * (1 + tax.edu_surcharge) * price : 0;
    var feeCost = feeRate * price;
    var price0 = price;

    var deposit = E + C0 * wDep / 100 + (dBudget - down0 - acqTax - feeCost);
    var stock = C0 * wStock / 100;
    var loan = loan0;
    var pay0 = loan0 > 0 ? annuity(loan0, rM, P.rates.term_months) : 0;

    var rH = st.returns[scenario].house / 100, rS = st.returns[scenario].stock / 100;
    var dy = effSt.dividend_yield / 100, rDep = rD / 100;
    var holdRate = taxOn ? tax.holding_rate : 0;

    var taxAcq = acqTax + feeCost, taxHold = 0, taxFin = 0, taxSale = 0;
    var interest = 0;
    var cashZeroMonth = null, forcedMonth = null, bankruptMonth = null;
    var finIncomeYear = 0;
    var yearly = [];
    var pending = []; // 채워 넣을 연도 행
    // 0년차
    yearly.push({ year: 0, house: price, stock: stock, deposit: deposit, loan: loan,
      networth: price + stock + deposit - loan, interest: 0, tax: taxAcq });

    for (var m = 1; m <= P.years * 12; m++) {
      if (price > 0) price *= Math.pow(1 + rH, 1 / 12);
      if (stock > 0) stock *= Math.pow(1 + rS, 1 / 12);
      if (deposit > 0) deposit *= Math.pow(1 + rDep, 1 / 12);
      if (stock > 0) finIncomeYear += stock * dy / 12;
      if (deposit > 0) finIncomeYear += deposit * rDep / 12;

      var payNow = 0;
      if (loan > 0) {
        var left = P.rates.term_months + 1 - m;
        payNow = left > 1 ? annuity(loan, rM, left) : loan;
        var intr = loan * rM / 100 / 12;
        var principal = Math.min(payNow - intr, loan);
        interest += intr;
        loan = Math.max(0, loan - principal);
      }
      var hold = price * holdRate / 12;
      taxHold += hold;

      var net = income - living - payNow - hold;
      if (net >= 0) {
        var tot = wStock + wDep;
        if (tot > 0) { deposit += net * wDep / tot; stock += net * wStock / tot; }
        else deposit += net;
      } else {
        var need = -net;
        if (deposit > 0) {
          var t1 = Math.min(deposit, need); deposit -= t1; need -= t1;
          if (deposit <= 1e-6 && need > 0 && cashZeroMonth === null) cashZeroMonth = m;
        }
        if (need > 0 && stock > 0) {
          var t2 = Math.min(stock, need); stock -= t2; need -= t2;
        }
        if (need > 0 && price > 0 && forcedMonth === null) {
          forcedMonth = m;
          var proceeds = price * P.forced_sale_haircut;   // 경매·급매 할인 15%
          var repay = Math.min(loan, proceeds);
          loan -= repay;
          deposit += proceeds - repay;
          price = 0;
          var t3 = Math.min(deposit, need); deposit -= t3; need -= t3;
        }
        if (need > 0 && deposit > 0) {
          var t4 = Math.min(deposit, need); deposit -= t4; need -= t4;
        }
        if (need > 0) bankruptMonth = bankruptMonth === null ? m : bankruptMonth;
      }

      if (m % 12 === 0) {
        var fi = finIncomeYear; finIncomeYear = 0;
        if (taxOn && fi > 0) {
          var tf = effSt.tax_isa
            ? Math.max(0, fi - tax.isa_exempt) * tax.isa_rate
            : fi * tax.fin_tax;
          taxFin += tf; deposit -= tf;
        }
        var yw = price + stock + deposit - loan;
        yearly.push({ year: m / 12, house: price, stock: stock, deposit: deposit, loan: loan,
          networth: yw, interest: interest, tax: taxAcq + taxHold + taxFin });
      }
    }

    // 10년 뒤 보유 주택을 그대로 평가(매도 아님). 다만 12억 초과 1주택은 양도세 간이 추정.
    var saleTax = 0;
    if (taxOn && price > tax.sale_tax_cap) {
      var gain = price - price0;
      var taxable = gain * (price - tax.sale_tax_cap) / price;
      var baseTax = Math.max(0, taxable * (1 - tax.lt_deduction) - tax.basic_deduction);
      saleTax = baseTax * tax.sale_tax_rate;
    }
    taxSale = saleTax;

    var netWorth = price + stock + deposit - loan - saleTax;
    var realNetWorth = netWorth / Math.pow(1 + P.inflation / 100, P.years);
    var multiples = sp.initial > 0 ? netWorth / sp.initial : 0;
    var cagr = netWorth > 0 ? (Math.pow(netWorth / sp.initial, 1 / P.years) - 1) * 100 : -100;

    var startClass = sp["class"];
    var finalClass = classOf(netWorth, P.class_2036);
    var move = CLASS_ORDER[finalClass] - CLASS_ORDER[startClass];

    return {
      input: { spoon: spoon, scenario: scenario, strategy: strategy, compareMode: compareMode,
        income: income, living: living,
        weights: { house: wHouse, stock: wStock, deposit: wDep }, taxOn: taxOn },
      params: { rM: rM, rD: rD, r0: r0, stressRate: stressRate,
        rH: st.returns[scenario].house, rS: st.returns[scenario].stock,
        dy: effSt.dividend_yield, baseRate: sc.base_rate, dsrCap: effSt.dsr_cap, stressAdd: effSt.stress_add,
        stressLabel: effSt.stress_label, taxIsa: effSt.tax_isa, taxRegime: effSt.tax_regime, compareMode: compareMode },
      price0: price0, down0: down0, loan0: loan0, acqTax: taxAcq, pay0: pay0,
      payRatio0: income > 0 ? pay0 / income * 100 : 0,
      cashZeroYear: cashZeroMonth ? Math.floor((cashZeroMonth - 1) / 12) + 1 : null,
      forcedSaleYear: forcedMonth ? Math.floor((forcedMonth - 1) / 12) + 1 : null,
      bankruptYear: bankruptMonth ? Math.floor((bankruptMonth - 1) / 12) + 1 : null,
      yearly: yearly,
      final: { house: price, stock: stock, deposit: deposit, loan: loan, saleTax: saleTax },
      interestTotal: interest,
      taxTotal: taxAcq + taxHold + taxFin + taxSale,
      taxBreakdown: { acq: taxAcq, holding: taxHold, financial: taxFin, sale: taxSale },
      netWorth: netWorth, realNetWorth: realNetWorth, multiple: multiples, cagr: cagr,
      startClass: startClass, finalClass: finalClass, classMove: move
    };
  }

  root.SpoonModel = {
    simulate: simulate,
    strategyEffective: strategyEffective,
    annuity: annuity,
    acquisitionRate: acquisitionRate,
    classOf: classOf,
    CLASS_ORDER: CLASS_ORDER
  };
})(typeof window !== "undefined" ? window : globalThis);
