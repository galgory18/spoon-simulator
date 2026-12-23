#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""수저 시뮬레이터 — 정적 빌드용 모델 (assets/js/model.js 와 같은 규칙·같은 숫자).

투자 권유 아님 · 교육용 비교 시뮬레이션. 파라미터는 data/model_params.json.
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARAMS_PATH = os.path.join(ROOT, "data", "model_params.json")

CLASS_ORDER = {"bronze": 0, "silver": 1, "gold": 2}


def load_params(path=None):
    with open(path or PARAMS_PATH, encoding="utf-8") as f:
        return json.load(f)


def annuity(principal, annual_rate_pct, months):
    r = annual_rate_pct / 100.0 / 12.0
    if months <= 0:
        return principal
    if abs(r) < 1e-12:
        return principal / months
    pw = (1 + r) ** months
    return principal * r * pw / (pw - 1)


# 지방세법 제11조: 6억 이하 1% / 6억 초과 9억 이하 (가액 × 2 ÷ 3억 − 3)% / 9억 초과 3%
def acquisition_rate(price, tax):
    if price <= tax["acq_mid_low"]:
        return tax["acq_rate_low"]
    if price <= tax["acq_mid_high"]:
        return (price * 2 / tax["acq_mid_divisor"] - 3) / 100.0
    return tax["acq_rate_high"]


def class_of(net_worth, bounds):
    if net_worth >= bounds["gold"]:
        return "gold"
    if net_worth >= bounds["silver"]:
        return "silver"
    return "bronze"


def strategy_effective(P, strategy, compare_mode="strategy"):
    """비교 방식에 따라 실제로 적용할 전략 파라미터를 돌려준다.

    strategy     : 기본값. 전략마다 DSR 한도·스트레스 DSR·배당·과세가 모두 다르다.
    pure_weight  : 순수 비중 비교. DSR 한도·스트레스 DSR·배당·과세(ISA)는 두 전략에
                   같은 공통값(compare_modes.modes.pure_weight.shared)을 쓰고
                   투자 비중·대상 자산 수익률만 전략별로 둔다.
    """
    st = P["strategies"][strategy]
    modes = (P.get("compare_modes") or {}).get("modes") or {}
    if compare_mode == "pure_weight" and compare_mode in modes:
        shared = modes[compare_mode].get("shared") or {}
        return {
            "dsr_cap": shared.get("dsr_cap", st["dsr_cap"]),
            "stress_add": shared.get("stress_add", st["stress_add"]),
            "stress_label": shared.get("stress_label_ko", st.get("stress_label", "")),
            "dividend_yield": shared.get("dividend_yield", st["dividend_yield"]),
            "tax_regime": shared.get("tax_regime_ko", st.get("tax_regime", "")),
            "tax_isa": shared.get("tax_treatment") == "isa",
        }
    return {
        "dsr_cap": st["dsr_cap"],
        "stress_add": st["stress_add"],
        "stress_label": st.get("stress_label", ""),
        "dividend_yield": st["dividend_yield"],
        "tax_regime": st.get("tax_regime", ""),
        "tax_isa": strategy == "div",
    }


def simulate(P, spoon, scenario, strategy, income=None, living=None, weights=None, tax_on=True, compare_mode="strategy"):
    sp = P["spoons"][spoon]
    sc = P["scenarios"][scenario]
    st = P["strategies"][strategy]
    eff_st = strategy_effective(P, strategy, compare_mode)
    income = sp["income"] if income is None else income
    living = P["living_default"] if living is None else living
    w = weights or st["weights"]
    w_house = max(0.0, float(w["house"]))
    w_stock = max(0.0, float(w["stock"]))
    w_dep = max(0.0, float(w["deposit"]))
    w_sum = w_house + w_stock + w_dep
    if w_sum <= 0:
        w_house, w_stock, w_dep, w_sum = 0.0, 0.0, 100.0, 100.0
    w_house, w_stock, w_dep = w_house / w_sum * 100, w_stock / w_sum * 100, w_dep / w_sum * 100

    r_m = sc["base_rate"] + P["rates"]["mortgage_spread"]
    r_d = sc["base_rate"] + P["rates"]["deposit_spread"]
    r0 = P["rates"]["base_rate_now"] + P["rates"]["mortgage_spread"]
    stress_rate = r0 + eff_st["stress_add"]
    tax = P["tax"]
    years = P["years"]
    term = P["rates"]["term_months"]

    E = P["emergency_months"] * living
    C0 = max(0.0, sp["initial"] - E)
    d_budget = C0 * w_house / 100.0
    loan0 = 0.0
    if d_budget > 0:
        monthly_cap = income * eff_st["dsr_cap"]
        loan0 = monthly_cap * (1 - (1 + stress_rate / 100.0 / 12) ** (-term)) / (stress_rate / 100.0 / 12)

    price = d_budget + loan0
    fee_rate = tax["broker_fee"] if tax_on else 0.0
    for _ in range(40):
        acq_rate = acquisition_rate(price, tax) * (1 + tax["edu_surcharge"]) if tax_on else 0.0
        eff = acq_rate + fee_rate
        nxt = (d_budget + loan0) / (1 + eff)
        if abs(nxt - price) < 100:
            price = nxt
            break
        price = nxt
    down0 = max(0.0, price - loan0)
    acq_tax = acquisition_rate(price, tax) * (1 + tax["edu_surcharge"]) * price if tax_on else 0.0
    fee_cost = fee_rate * price
    price0 = price

    deposit = E + C0 * w_dep / 100.0 + (d_budget - down0 - acq_tax - fee_cost)
    stock = C0 * w_stock / 100.0
    loan = loan0
    pay0 = annuity(loan0, r_m, term) if loan0 > 0 else 0.0

    r_h = st["returns"][scenario]["house"] / 100.0
    r_s = st["returns"][scenario]["stock"] / 100.0
    dy = eff_st["dividend_yield"] / 100.0
    r_dep = r_d / 100.0
    hold_rate = tax["holding_rate"] if tax_on else 0.0

    tax_acq = acq_tax + fee_cost
    tax_hold = tax_fin = 0.0
    interest = 0.0
    cash_zero = forced = bankrupt = None
    fin_income_year = 0.0
    yearly = [{
        "year": 0, "house": price, "stock": stock, "deposit": deposit, "loan": loan,
        "networth": price + stock + deposit - loan, "interest": 0.0, "tax": tax_acq,
    }]

    for m in range(1, years * 12 + 1):
        if price > 0:
            price *= (1 + r_h) ** (1 / 12.0)
        if stock > 0:
            stock *= (1 + r_s) ** (1 / 12.0)
        if deposit > 0:
            deposit *= (1 + r_dep) ** (1 / 12.0)
        if stock > 0:
            fin_income_year += stock * dy / 12.0
        if deposit > 0:
            fin_income_year += deposit * r_dep / 12.0

        pay_now = 0.0
        if loan > 0:
            left = term + 1 - m
            pay_now = annuity(loan, r_m, left) if left > 1 else loan
            intr = loan * r_m / 100.0 / 12.0
            principal = min(pay_now - intr, loan)
            interest += intr
            loan = max(0.0, loan - principal)
        hold = price * hold_rate / 12.0
        tax_hold += hold

        net = income - living - pay_now - hold
        if net >= 0:
            tot = w_stock + w_dep
            if tot > 0:
                deposit += net * w_dep / tot
                stock += net * w_stock / tot
            else:
                deposit += net
        else:
            need = -net
            if deposit > 0:
                t1 = min(deposit, need); deposit -= t1; need -= t1
                if deposit <= 1e-6 and need > 0 and cash_zero is None:
                    cash_zero = m
            if need > 0 and stock > 0:
                t2 = min(stock, need); stock -= t2; need -= t2
            if need > 0 and price > 0 and forced is None:
                forced = m
                proceeds = price * P["forced_sale_haircut"]
                repay = min(loan, proceeds)
                loan -= repay
                deposit += proceeds - repay
                price = 0.0
                t3 = min(deposit, need); deposit -= t3; need -= t3
            if need > 0 and deposit > 0:
                t4 = min(deposit, need); deposit -= t4; need -= t4
            if need > 0 and bankrupt is None:
                bankrupt = m

        if m % 12 == 0:
            fi = fin_income_year; fin_income_year = 0.0
            if tax_on and fi > 0:
                tf = max(0.0, fi - tax["isa_exempt"]) * tax["isa_rate"] if eff_st["tax_isa"] else fi * tax["fin_tax"]
                tax_fin += tf
                deposit -= tf
            yearly.append({
                "year": m // 12, "house": price, "stock": stock, "deposit": deposit, "loan": loan,
                "networth": price + stock + deposit - loan, "interest": interest,
                "tax": tax_acq + tax_hold + tax_fin,
            })

    sale_tax = 0.0
    if tax_on and price > tax["sale_tax_cap"]:
        gain = price - price0
        taxable = gain * (price - tax["sale_tax_cap"]) / price
        base_tax = max(0.0, taxable * (1 - tax["lt_deduction"]) - tax["basic_deduction"])
        sale_tax = base_tax * tax["sale_tax_rate"]

    net_worth = price + stock + deposit - loan - sale_tax
    real_net = net_worth / ((1 + P["inflation"] / 100.0) ** years)
    multiples = net_worth / sp["initial"] if sp["initial"] > 0 else 0.0
    cagr = ((net_worth / sp["initial"]) ** (1.0 / years) - 1) * 100 if net_worth > 0 else -100.0
    start_class = sp["class"]
    final_class = class_of(net_worth, P["class_2036"])

    return {
        "input": {"spoon": spoon, "scenario": scenario, "strategy": strategy, "compareMode": compare_mode,
                  "income": income, "living": living,
                  "weights": {"house": w_house, "stock": w_stock, "deposit": w_dep},
                  "taxOn": bool(tax_on)},
        "params": {"rM": r_m, "rD": r_d, "r0": r0, "stressRate": stress_rate,
                   "rH": st["returns"][scenario]["house"], "rS": st["returns"][scenario]["stock"],
                   "dy": eff_st["dividend_yield"], "baseRate": sc["base_rate"],
                   "dsrCap": eff_st["dsr_cap"], "stressAdd": eff_st["stress_add"], "stressLabel": eff_st["stress_label"],
                   "taxIsa": eff_st["tax_isa"], "taxRegime": eff_st["tax_regime"], "compareMode": compare_mode},
        "price0": price0, "down0": down0, "loan0": loan0, "acqTax": tax_acq, "pay0": pay0,
        "payRatio0": pay0 / income * 100 if income > 0 else 0.0,
        "cashZeroYear": (cash_zero - 1) // 12 + 1 if cash_zero else None,
        "forcedSaleYear": (forced - 1) // 12 + 1 if forced else None,
        "bankruptYear": (bankrupt - 1) // 12 + 1 if bankrupt else None,
        "yearly": yearly,
        "final": {"house": price, "stock": stock, "deposit": deposit, "loan": loan, "saleTax": sale_tax},
        "interestTotal": interest,
        "taxTotal": tax_acq + tax_hold + tax_fin + sale_tax,
        "taxBreakdown": {"acq": tax_acq, "holding": tax_hold, "financial": tax_fin, "sale": sale_tax},
        "netWorth": net_worth, "realNetWorth": real_net, "multiple": multiples, "cagr": cagr,
        "startClass": start_class, "finalClass": final_class,
        "classMove": CLASS_ORDER[final_class] - CLASS_ORDER[start_class],
    }


if __name__ == "__main__":
    P = load_params()
    for spoon in ("bronze", "silver", "gold"):
        for scen in ("down", "flat", "up"):
            for strat in ("ai", "div"):
                r = simulate(P, spoon, scen, strat)
                print("%-6s %-4s %-3s P0=%7.0f L0=%7.0f pay0=%5.1f(%4.1f%%) int=%6.0f tax=%5.0f NW=%8.0f -> %-6s cash0=%s forced=%s" % (
                    spoon, scen, strat, r["price0"] / 1e4, r["loan0"] / 1e4, r["pay0"] / 1e4, r["payRatio0"],
                    r["interestTotal"] / 1e4, r["taxTotal"] / 1e4, r["netWorth"] / 1e4, r["finalClass"],
                    r["cashZeroYear"], r["forcedSaleYear"]))
