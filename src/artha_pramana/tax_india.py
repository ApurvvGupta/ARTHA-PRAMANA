"""Indian Tax Engine (FY 2026-27 Budget Slabs, Sec 112A, Sec 111A, Sec 50AA), F&O Friction & 1.25L Tax Harvesting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


# Verified FY 2025-26 / 2026-27 New Tax Regime Slabs
NEW_REGIME_SLABS = (
    (400_000.0, 0.00),
    (800_000.0, 0.05),
    (1_200_000.0, 0.10),
    (1_600_000.0, 0.15),
    (2_000_000.0, 0.20),
    (2_400_000.0, 0.25),
    (float("inf"), 0.30),
)

SEC_112A_LTCG_EXEMPTION_INR = 125_000.0
EQUITY_LTCG_BASE_RATE = 0.125
EQUITY_STCG_BASE_RATE = 0.20
CESS_RATE = 0.04


def compute_income_tax_new_regime(gross_income_inr: float, salaried: bool = True) -> Dict[str, float]:
    std_ded = 75_000.0 if salaried else 0.0
    taxable = max(0.0, gross_income_inr - std_ded)

    tax = 0.0
    prev = 0.0
    marginal_base = 0.0
    for cap, rate in NEW_REGIME_SLABS:
        if taxable > prev:
            slice_amt = min(taxable, cap) - prev
            tax += slice_amt * rate
            marginal_base = rate
        prev = cap

    # Sec 87A rebate (<= ₹12L taxable) + Statutory Marginal Relief cleanly above ₹12L
    marginal_relief_applied = False
    if taxable <= 1_200_000.0:
        tax = max(0.0, tax - 60_000.0)
        if tax == 0.0:
            marginal_base = 0.0
    else:
        excess_over_12l = taxable - 1_200_000.0
        if tax > excess_over_12l:
            tax = excess_over_12l
            marginal_relief_applied = True

    # New Regime surcharge bands (salary up to 25%)
    surcharge_rate = 0.0
    if taxable > 20_000_000.0:
        surcharge_rate = 0.25
    elif taxable > 10_000_000.0:
        surcharge_rate = 0.15
    elif taxable > 5_000_000.0:
        surcharge_rate = 0.10

    tax_with_sur = tax * (1.0 + surcharge_rate)
    total_tax = tax_with_sur * (1.0 + CESS_RATE)
    effective_marginal = marginal_base * (1.0 + surcharge_rate) * (1.0 + CESS_RATE)

    return {
        "gross_income_inr": round(gross_income_inr, 2),
        "taxable_income_inr": round(taxable, 2),
        "total_tax_inr": round(total_tax, 2),
        "effective_avg_rate_pct": round((total_tax / max(gross_income_inr, 1.0)) * 100.0, 2),
        "marginal_rate_pct": round(effective_marginal * 100.0, 2),
        "marginal_rate": effective_marginal,
        "marginal_relief_applied": marginal_relief_applied,
    }


def capital_gains_surcharge_rate(annual_income_inr: float) -> float:
    """Statutory Indian surcharge on equity/MF capital gains (capped at 15% even above ₹2 Cr)."""
    if annual_income_inr > 10_000_000.0:
        return 0.15
    if annual_income_inr > 5_000_000.0:
        return 0.10
    return 0.0


def marginal_slab_rate(annual_income_inr: float, salaried: bool = True) -> float:
    return compute_income_tax_new_regime(annual_income_inr, salaried=salaried)["marginal_rate"]


def post_tax_nominal_cagr(
    gross_cagr: float,
    tax_wrapper: str,
    horizon_years: float,
    marginal_slab: float,
    annual_investment_inr: float = 500_000.0,
    cg_surcharge: float = 0.0,
) -> float:
    """Compute realistic India post-tax CAGR accounting for holding rules, Sec 50AA, FD annual accrual, Sec 112A & CG surcharge."""
    if tax_wrapper in ("EQUITY", "ARBITRAGE", "BALANCED_ADVANTAGE"):
        # Equity-oriented (>=65% domestic equity): >12m -> 12.5% LTCG above ₹1.25L annual exemption (+ capped CG surcharge + 4% cess)
        if horizon_years > 1.05:
            wealth_mult = (1.0 + gross_cagr) ** horizon_years
            total_gain = max(0.0, annual_investment_inr * (wealth_mult - 1.0))
            shielded = min(total_gain, SEC_112A_LTCG_EXEMPTION_INR * max(1.0, min(horizon_years, 3.0) * 0.7))
            taxable_gain = max(0.0, total_gain - shielded)
            eff_tax = (taxable_gain * EQUITY_LTCG_BASE_RATE * (1.0 + cg_surcharge) * (1.0 + CESS_RATE)) / max(total_gain, 1.0)
            net_mult = 1.0 + (wealth_mult - 1.0) * (1.0 - eff_tax)
            return float(net_mult ** (1.0 / horizon_years) - 1.0)
        eff_stcg = EQUITY_STCG_BASE_RATE * (1.0 + cg_surcharge) * (1.0 + CESS_RATE)
        return float((1.0 + gross_cagr * (1.0 - eff_stcg)) - 1.0)

    if tax_wrapper == "DEBT_50AA":
        wealth_mult = (1.0 + gross_cagr) ** horizon_years
        net_mult = 1.0 + (wealth_mult - 1.0) * (1.0 - marginal_slab)
        return float(net_mult ** (1.0 / horizon_years) - 1.0)

    if tax_wrapper == "BANK_FD":
        return float(gross_cagr * (1.0 - marginal_slab))

    if tax_wrapper == "GOLD_ETF":
        wealth_mult = (1.0 + gross_cagr) ** horizon_years
        rate = (EQUITY_LTCG_BASE_RATE * (1.0 + cg_surcharge) * (1.0 + CESS_RATE)) if horizon_years > 1.0 else marginal_slab
        net_mult = 1.0 + (wealth_mult - 1.0) * (1.0 - rate)
        return float(net_mult ** (1.0 / horizon_years) - 1.0)

    if tax_wrapper in ("GOLD", "GOLD_FOF", "OVERSEAS_FOF", "CONSERVATIVE_35_65", "MULTI_ASSET_LT24"):
        wealth_mult = (1.0 + gross_cagr) ** horizon_years
        rate = (EQUITY_LTCG_BASE_RATE * (1.0 + cg_surcharge) * (1.0 + CESS_RATE)) if horizon_years > 2.0 else marginal_slab
        net_mult = 1.0 + (wealth_mult - 1.0) * (1.0 - rate)
        return float(net_mult ** (1.0 / horizon_years) - 1.0)

    if tax_wrapper in ("PPF_EEE", "EPF_PPF_EEE"):
        return float(gross_cagr)

    return float(gross_cagr * (1.0 - marginal_slab))


STAMP_DUTY_RATE = 0.00005  # 0.005% on Indian MF purchases (added to cost basis)


def compute_nps_80ccd2_tax_saved(
    annual_income_inr: float,
    employer_nps_contribution_inr: float,
    salaried: bool = True,
    basic_da_annual_inr: float | None = None,
    employer_epf_annual_inr: float = 0.0,
) -> Dict[str, float]:
    """Compute Sec 80CCD(2) tax saved (14% of Basic+DA under New Regime) capped by Sec 17(2)(vii) ₹7.5L aggregate limit."""
    if not salaried or employer_nps_contribution_inr <= 0:
        return {
            "basic_da_used_inr": 0.0,
            "eligible_deduction_inr": 0.0,
            "tax_saved_inr": 0.0,
            "cap_14pct_inr": 0.0,
            "sec17_headroom_inr": 750_000.0,
        }
    basic_da = float(basic_da_annual_inr) if (basic_da_annual_inr is not None and basic_da_annual_inr > 0) else round(annual_income_inr * 0.50, 0)
    cap_14pct = round(basic_da * 0.14, 0)
    sec17_headroom = max(0.0, 750_000.0 - float(employer_epf_annual_inr))
    eligible = min(float(employer_nps_contribution_inr), cap_14pct, sec17_headroom)
    tax_before = compute_income_tax_new_regime(annual_income_inr, salaried=True)["total_tax_inr"]
    tax_after = compute_income_tax_new_regime(max(0.0, annual_income_inr - eligible), salaried=True)["total_tax_inr"]
    return {
        "basic_da_used_inr": round(basic_da, 0),
        "eligible_deduction_inr": round(eligible, 0),
        "cap_14pct_inr": cap_14pct,
        "sec17_headroom_inr": round(sec17_headroom, 0),
        "tax_saved_inr": round(max(0.0, tax_before - tax_after), 0),
    }


def post_tax_real_cagr(
    gross_cagr: float,
    tax_wrapper: str,
    horizon_years: float,
    marginal_slab: float,
    inflation_rate: float = 0.06,
    annual_investment_inr: float = 500_000.0,
) -> float:
    nom = post_tax_nominal_cagr(gross_cagr, tax_wrapper, horizon_years, marginal_slab, annual_investment_inr)
    return float((1.0 + nom) / (1.0 + inflation_rate) - 1.0)


def sec50aa_arbitrage_advantage_bps(
    annual_income_inr: float,
    arb_gross_cagr: float = 0.0725,
    debt_gross_cagr: float = 0.0720,
    horizon_years: float = 3.0,
) -> float:
    """Quantify post-tax bps/yr edge of Arbitrage Funds over Sec 50AA Debt Funds at user's income slab."""
    slab = marginal_slab_rate(annual_income_inr)
    arb_post = post_tax_nominal_cagr(arb_gross_cagr, "EQUITY", horizon_years, slab, 1_000_000.0)
    debt_post = post_tax_nominal_cagr(debt_gross_cagr, "DEBT_50AA", horizon_years, slab, 1_000_000.0)
    return round((arb_post - debt_post) * 10_000.0, 1)


def schedule_tax_smart_migration(
    holdings: List[Dict[str, object]],
    marginal_slab: float,
    annual_income_inr: float = 1_800_000.0,
) -> List[Dict[str, object]]:
    """Generate a Sec 112A ₹1.25L/yr tax-free LTCG harvesting migration plan from Regular -> Direct funds."""
    remaining_exemption = SEC_125K = SEC_112A_LTCG_EXEMPTION_INR
    cg_sur = capital_gains_surcharge_rate(annual_income_inr)
    ltcg_rate = EQUITY_LTCG_BASE_RATE * (1.0 + cg_sur) * (1.0 + CESS_RATE)
    plan: List[Dict[str, object]] = []
    year_bucket = 1

    for h in holdings:
        plan_type = str(h.get("plan_type", "Regular"))
        val = float(h["current_value_inr"])
        cost = float(h["cost_basis_inr"])
        months = int(h.get("holding_months", 18))
        cat = str(h.get("sebi_category", "Flexi Cap"))
        name = str(h["scheme_name"])
        gain = max(0.0, val - cost)

        if plan_type == "FD":
            plan.append({
                "scheme_name": name,
                "action": "MATURITY_ROTATE_TO_ARBITRAGE" if marginal_slab >= 0.15 else "HOLD_TO_MATURITY",
                "switch_amount_inr": round(val, 0),
                "estimated_tax_inr": 0.0,
                "rationale": f"Bank FD loses {round(marginal_slab*100,1)}% annually on accrued interest; rotating excess above emergency buffer into Arbitrage leverages Sec 112A.",
            })
            continue

        if plan_type != "Regular":
            plan.append({
                "scheme_name": name,
                "action": "RETAIN_OR_REBALANCE",
                "switch_amount_inr": 0.0,
                "estimated_tax_inr": 0.0,
                "rationale": "Already in low-cost Direct Plan; adjust only via incremental SIP weights.",
            })
            continue

        is_gold_etf = cat == "Gold ETF" or ("gold" in name.lower() and "etf" in name.lower())
        is_24m_fof = cat in ("Gold", "Gold/Silver FoF", "FoF Overseas", "FoF Domestic", "Conservative Hybrid")
        is_debt = cat in ("Liquid", "Overnight", "Ultra Short / Money Market", "Floater / Short Debt", "Short Duration", "Corporate Bond", "Banking & PSU", "Credit Risk", "Dynamic Bond", "Gilt", "Medium/Long Duration", "Close-Ended FMP/Income", "Other Debt/Income")
        is_eq = not is_debt and not is_24m_fof and not is_gold_etf
        extra_ter = 0.0085 if is_eq else 0.0045  # Empirical conservative annual Regular commission drag
        is_elss = cat == "ELSS" or "elss" in name.lower() or "tax saver" in name.lower()

        # Stamp duty (0.005%) increases effective acquisition cost basis per Budget/Finance rules
        eff_cost = cost * (1.0 + STAMP_DUTY_RATE)
        gain = max(0.0, val - eff_cost)

        # True FIFO Lot-Level Split when lot tranches exist!
        lots = h.get("lots")
        if isinstance(lots, list) and len(lots) > 0:
            ltcg_val, ltcg_gain, stcg_val = 0.0, 0.0, 0.0
            thresh_m = 36 if is_elss else (24 if is_24m_fof else 12)
            for lot in lots:
                lm = int(lot.get("holding_months", months))
                lv = float(lot.get("current_value_inr", 0.0))
                lc = float(lot.get("cost_basis_inr", lv)) * (1.0 + STAMP_DUTY_RATE)
                if lm > thresh_m:
                    ltcg_val += lv
                    ltcg_gain += max(0.0, lv - lc)
                else:
                    stcg_val += lv
            if ltcg_val > 0 and stcg_val > 0:
                shielded_g = min(ltcg_gain, remaining_exemption)
                remaining_exemption -= shielded_g
                excess_g = max(0.0, ltcg_gain - shielded_g)
                tax_est = round(excess_g * ltcg_rate, 0)
                plan.append({
                    "scheme_name": name,
                    "action": "FIFO_PARTIAL_LTCG_SWITCH",
                    "switch_amount_inr": round(ltcg_val, 0),
                    "estimated_tax_inr": tax_est,
                    "rationale": f"FIFO lot analysis: ₹{int(round(ltcg_val)):,} in >{thresh_m}m tax-free/LTCG lots switched now; holding back ₹{int(round(stcg_val)):,} in newer locked/STCG SIP tranches.",
                })
                continue
            elif stcg_val > 0 and ltcg_val == 0:
                months = max(int(lot.get("holding_months", months)) for lot in lots)

        if is_elss and months < 36:
            lock_rem = 36 - months
            plan.append({
                "scheme_name": name,
                "action": f"ELSS_LOCKED_{lock_rem}M_WAIT",
                "switch_amount_inr": 0.0,
                "estimated_tax_inr": 0.0,
                "rationale": f"Sec 80C ELSS statutory 36-month lock-in active ({lock_rem}m remaining); redirect new SIPs to Direct Plan immediately while lot unlocks.",
            })
            continue

        if is_eq and months <= 12:
            if gain <= 0:
                free_slice = round(val * 0.10, 0)
                plan.append({
                    "scheme_name": name,
                    "action": "SWITCH_10PCT_EXIT_FREE_NOW",
                    "switch_amount_inr": free_slice,
                    "estimated_tax_inr": 0.0,
                    "rationale": f"Zero capital gain today: use standard 10% exit-load-free annual quota (₹{int(free_slice):,}) to migrate now at ₹0 STCG & ₹0 exit load.",
                })
            else:
                wait_m = 13 - months
                plan.append({
                    "scheme_name": name,
                    "action": f"WAIT_{wait_m}_MONTHS_THEN_SWITCH",
                    "switch_amount_inr": round(val, 0),
                    "estimated_tax_inr": 0.0,
                    "rationale": f"Avoid {round(EQUITY_STCG_BASE_RATE*(1+cg_sur)*104,1)}% STCG + 1% exit load (beyond 10% free annual quota) today; wait {wait_m}m for 12m LTCG eligibility to save ~₹{int(round(val * extra_ter))}/yr.",
                })
            continue

        if is_gold_etf or is_24m_fof:
            ltcg_thresh = 12 if is_gold_etf else 24
            if months <= ltcg_thresh and gain > 0:
                wait_m = ltcg_thresh + 1 - months
                plan.append({
                    "scheme_name": name,
                    "action": f"WAIT_{wait_m}M_FOR_{ltcg_thresh}M_LTCG",
                    "switch_amount_inr": round(val, 0),
                    "estimated_tax_inr": 0.0,
                    "rationale": f"{'Listed Gold ETF' if is_gold_etf else 'Unlisted FoF/Hybrid'} (Finance Act 2024): wait {wait_m}m to qualify for {round(ltcg_rate*100,2)}% LTCG (>{ltcg_thresh}m) instead of slab tax.",
                })
            else:
                tax_est = round(gain * ltcg_rate, 0)
                plan.append({
                    "scheme_name": name,
                    "action": "SWITCH_TO_DIRECT_FOF_OR_ETF",
                    "switch_amount_inr": round(val, 0),
                    "estimated_tax_inr": tax_est,
                    "rationale": f"Qualifies for {round(ltcg_rate*100,2)}% LTCG (>{ltcg_thresh}m = ₹{int(tax_est):,}); switch to lower-TER Direct Gold ETF/FoF.",
                })
            continue

        if is_eq:
            if gain <= remaining_exemption:
                remaining_exemption -= gain
                plan.append({
                    "scheme_name": name,
                    "action": f"FY{year_bucket}_SWITCH_ZERO_TAX",
                    "switch_amount_inr": round(val, 0),
                    "estimated_tax_inr": 0.0,
                    "rationale": f"Full ₹{int(round(gain)):,} gain absorbed within ₹1.25L tax-free Sec 112A quota; eliminates ~₹{int(round(val * extra_ter)):,}/yr commission drag.",
                })
            else:
                # Split across Year 1 tax-free tranche and remaining staggered tranche
                tax_free_ratio = remaining_exemption / max(gain, 1.0)
                tranche1_val = round(val * tax_free_ratio, 0)
                rem_val = round(val - tranche1_val, 0)
                rem_gain = max(0.0, gain - remaining_exemption)
                remaining_exemption = 0.0
                ltcg_tax = round(rem_gain * ltcg_rate, 0)
                breakeven_yrs = round(ltcg_tax / max(rem_val * extra_ter, 1.0), 1)
                plan.append({
                    "scheme_name": name,
                    "action": f"STAGGER_TRANCHE_FY1_AND_FY2" if rem_gain <= SEC_125K else "PARTIAL_HARVEST_PLUS_SWITCH",
                    "switch_amount_inr": round(val, 0),
                    "estimated_tax_inr": ltcg_tax if breakeven_yrs <= 3.5 else 0.0,
                    "rationale": (
                        f"Harvest ₹{int(tranche1_val):,} tax-free in FY1 (₹1.25L exemption); switch balance ₹{int(rem_val):,} "
                        f"in FY2 (LTCG if all switched now = ₹{int(ltcg_tax):,}, fee breakeven {breakeven_yrs} yrs)."
                    ),
                })
                year_bucket += 1
                remaining_exemption = SEC_125K
        else:
            slab_tax = round(gain * marginal_slab, 0)
            breakeven_yrs = round(slab_tax / max(val * extra_ter, 1.0), 1)
            plan.append({
                "scheme_name": name,
                "action": "SWITCH_TO_DIRECT_ARBITRAGE" if breakeven_yrs <= 2.5 else "STOP_NEW_INFLOW_GRANDFATHER",
                "switch_amount_inr": round(val, 0) if breakeven_yrs <= 2.5 else 0.0,
                "estimated_tax_inr": slab_tax if breakeven_yrs <= 2.5 else 0.0,
                "rationale": f"Sec 50AA slab-tax exit = ₹{int(slab_tax):,} (fee breakeven {breakeven_yrs} yrs).",
            })

    return plan
