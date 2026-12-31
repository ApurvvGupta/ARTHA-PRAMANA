"""Portfolio X-Ray v2.0: Live AMFI Scheme-Level Correlation, 5-Factor Biases & ₹1.25L Tax Harvester."""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

from .amfi_catalog import AMFICatalog
from .constraints_optimizer import ASSET_SPECS, GoalConstraintsOptimizer
from .ml_risk_engine import MLRiskAndStyleEngine
from .models import PortfolioXRayRequest, PortfolioXRayResult
from .research import effective_number_of_bets
from .tax_india import (
    marginal_slab_rate,
    schedule_tax_smart_migration,
    sec50aa_arbitrage_advantage_bps,
)


LIQ_MAP = {a[0]: a[2] for a in ASSET_SPECS}
LIQ_MAP.update({
    "Large Cap": 2.0, "ELSS": 4.0, "Multi Cap": 9.0, "FD": 1.0, "Gilt": 3.0,
    "Gold ETF": 1.0, "Gold/Silver FoF": 3.0, "Overnight": 1.0, "Ultra Short / Money Market": 1.5,
    "Banking & PSU": 4.0, "Aggressive Hybrid": 5.0, "Equity Savings": 3.0,
})


class PortfolioXRayAuditor:
    """Audits client portfolios using real scheme-level SQLite daily correlations, ML risk & RBSA drift."""

    def __init__(
        self,
        optimizer: GoalConstraintsOptimizer | None = None,
        catalog: AMFICatalog | None = None,
        ml_engine: MLRiskAndStyleEngine | None = None,
    ) -> None:
        self.opt = optimizer or GoalConstraintsOptimizer()
        self.catalog = catalog or AMFICatalog()
        self.ml_engine = ml_engine or self.opt.ml_engine

    def audit(self, req: PortfolioXRayRequest) -> PortfolioXRayResult:
        slab = marginal_slab_rate(req.annual_income_inr)
        holdings = req.holdings
        total_val = sum(h.current_value_inr for h in holdings) or 1.0

        annual_comm_leak = 0.0
        regular_val = 0.0
        debt_or_fd_val = 0.0
        weighted_liq = 0.0
        smallcap_weight = 0.0

        scheme_items: List[Tuple[Optional[int], str, str]] = []
        weights = []
        resolved_holdings_dicts = []

        for h in holdings:
            frac = h.current_value_inr / total_val
            weights.append(frac)

            # Resolve against all 14,492 AMFI schemes when plan is MF
            resolved = None
            if h.plan_type != "FD":
                resolved = self.catalog.resolve_holding(h.scheme_name, plan_hint=h.plan_type, code_hint=h.scheme_code)
            cat = str(resolved["sebi_category"]) if resolved else h.sebi_category
            code = int(resolved["scheme_code"]) if resolved else h.scheme_code
            fallback_cat = "Large Cap" if cat in ("Large Cap", "ELSS") else ("Corporate Bond" if cat == "FD" else "Flexi Cap")
            scheme_items.append((code, cat, fallback_cat))

            if cat == "Small Cap":
                smallcap_weight += frac
            if h.plan_type == "Regular":
                regular_val += h.current_value_inr
                drag_rate = 0.0085 if cat not in ("Liquid", "Overnight", "Ultra Short / Money Market", "Corporate Bond", "Arbitrage", "FD") else 0.0045
                annual_comm_leak += h.current_value_inr * drag_rate
            if cat in ("Liquid", "Overnight", "Ultra Short / Money Market", "Floater / Short Debt", "Corporate Bond", "Banking & PSU", "Credit Risk", "Dynamic Bond", "Gilt", "Short Duration", "Medium/Long Duration", "Close-Ended FMP/Income", "Other Debt/Income", "FD") or h.plan_type == "FD":
                debt_or_fd_val += h.current_value_inr
            weighted_liq += frac * LIQ_MAP.get(cat, 6.0)

            d_dump = h.model_dump()
            if resolved and resolved.get("direct_twin"):
                d_dump["direct_twin"] = resolved["direct_twin"]
            resolved_holdings_dicts.append(d_dump)

        # ML Forward Risk, RBSA Style-Drift & Aggregate RBSA Style Footprint Decomposition
        rbsa_warnings = []
        ml_warnings = []
        rbsa_accum = {"Large Cap": 0.0, "Mid & Small Cap": 0.0, "Cash & Arbitrage": 0.0, "Gold": 0.0}
        rbsa_cov_weight = 0.0
        cat_bucket_map = {
            "Liquid": "Liquid", "Overnight": "Liquid", "Ultra Short / Money Market": "Liquid",
            "Arbitrage": "Arbitrage",
            "Balanced Advantage": "Balanced Advantage", "Aggressive Hybrid": "Balanced Advantage", "Equity Savings": "Balanced Advantage",
            "Index/ETF": "Index/ETF", "Large Cap": "Index/ETF",
            "Flexi Cap": "Flexi Cap", "ELSS": "Flexi Cap", "Multi Cap": "Flexi Cap", "Large & Mid Cap": "Flexi Cap",
            "Mid Cap": "Mid Cap", "Small Cap": "Small Cap",
            "Gold": "Gold", "Gold ETF": "Gold", "Gold/Silver FoF": "Gold",
        }
        existing_cat_mix: dict[str, float] = {}

        for frac, (_, cat, _), h_item, rdict in zip(weights, scheme_items, holdings, resolved_holdings_dicts):
            opt_cat = cat_bucket_map.get(cat, "Corporate Bond" if (cat == "FD" or h_item.plan_type == "FD" or "Bond" in cat or "Debt" in cat or "Gilt" in cat or "Duration" in cat) else "Flexi Cap")
            existing_cat_mix[opt_cat] = existing_cat_mix.get(opt_cat, 0.0) + frac * 100.0

            lookup_code = rdict.get("scheme_code")
            twin = rdict.get("direct_twin")
            prof = self.ml_engine.get_scheme_ml_profile(lookup_code)
            if prof is None and twin:
                prof = self.ml_engine.get_scheme_ml_profile(twin.get("direct_code"))
            if prof is not None:
                if prof.get("rbsa_style"):
                    st = prof["rbsa_style"]
                    rbsa_cov_weight += frac
                    rbsa_accum["Large Cap"] += frac * float(st.get("large_pct", 0.0))
                    rbsa_accum["Mid & Small Cap"] += frac * float(st.get("mid_small_pct", 0.0))
                    rbsa_accum["Cash & Arbitrage"] += frac * float(st.get("cash_arb_pct", 0.0))
                    rbsa_accum["Gold"] += frac * float(st.get("gold_pct", 0.0))
                    if prof.get("hidden_mid_small_drift"):
                        rbsa_warnings.append({
                            "scheme_name": h_item.scheme_name,
                            "labeled_category": rdict.get("sebi_category"),
                            "effective_mid_small_pct": st["mid_small_pct"],
                            "r2_style_fit": st["r2_style_fit"],
                            "message": f"{h_item.scheme_name}: Labeled '{rdict.get('sebi_category')}', behaves {st['mid_small_pct']}% like Mid/Small Cap (RBSA R²={st['r2_style_fit']}).",
                        })
                ml_warnings.append({
                    "scheme_name": h_item.scheme_name,
                    "ml_pred_vol_12m_pct": prof["ml_pred_fwd_vol_12m_pct"],
                    "ml_pred_fwd_vol_12m_pct": prof["ml_pred_fwd_vol_12m_pct"],
                    "conformal_p90_crash_bound_pct": prof["conformal_p90_crash_bound_pct"],
                })

        existing_cat_mix = {k: round(v, 1) for k, v in existing_cat_mix.items() if v >= 0.1}
        portfolio_rbsa_style = (
            {k: round(v / rbsa_cov_weight, 1) for k, v in rbsa_accum.items() if (v / rbsa_cov_weight) >= 0.5}
            if rbsa_cov_weight > 0.05 else {}
        )

        ten_year_drag = annual_comm_leak * (((1.115 ** 10) - 1.0) / 0.115)

        # True scheme-level correlation & PCA Effective Number of Bets
        w_arr = np.array(weights, dtype=float)
        w_arr = w_arr / max(np.sum(w_arr), 1e-9)
        scheme_cov, mean_corr, exact_cnt = self.catalog.build_portfolio_covariance(scheme_items)
        neff = effective_number_of_bets(scheme_cov, w_arr)
        corr_mat = self.catalog.correlation_matrix_from_cov(scheme_cov)
        corr_labels = [
            (h.scheme_name.split("(")[0].split("-")[0].strip()[:20] or f"Asset {i+1}")
            for i, h in enumerate(holdings)
        ]
        asset_mix: dict[str, float] = {"Equity": 0.0, "Hybrid & Arbitrage": 0.0, "Debt & Bank FD": 0.0, "Gold": 0.0}
        for frac, (_, cat, _) in zip(weights, scheme_items):
            if cat in ("Arbitrage", "Balanced Advantage"):
                asset_mix["Hybrid & Arbitrage"] += frac * 100.0
            elif cat in ("Liquid", "Corporate Bond", "Gilt", "Short Duration", "FD"):
                asset_mix["Debt & Bank FD"] += frac * 100.0
            elif cat == "Gold":
                asset_mix["Gold"] += frac * 100.0
            else:
                asset_mix["Equity"] += frac * 100.0
        asset_mix = {k: round(v, 1) for k, v in asset_mix.items() if v >= 0.1}

        if neff < 1.6 and len(holdings) >= 3:
            overlap_diag = (
                f"Severe Overlap ({exact_cnt}/{len(holdings)} exact AMFI scheme histories; mean pairwise correlation = {mean_corr:.2f}): "
                f"Your {len(holdings)} holdings collapse to only {neff:.2f} independent bets and fall together in market crashes."
            )
        elif neff < 2.2:
            overlap_diag = (
                f"Moderate Concentration (mean correlation = {mean_corr:.2f}; N_eff = {neff:.2f} bets): "
                f"Adding low-correlation Arbitrage/Gold raises diversification above 2.5 bets."
            )
        else:
            overlap_diag = f"Healthy Cross-Asset Diversification (mean corr = {mean_corr:.2f}; N_eff = {neff:.2f} independent bets)."

        reg_share = regular_val / total_val
        recency_score = int(min(100, 18 * req.recent_1y_top_chasing_switches + (25 if smallcap_weight > 0.25 else 0)))
        inertia_score = int(min(100, round(reg_share * 95.0)))
        diworsify_score = int(min(100, max(0, round((2.4 - neff) * 65.0)))) if len(holdings) >= 2 else 20
        spec_score = int(min(100, req.monthly_fno_trades * 4 + (35 if req.fno_annual_net_pnl_inr < 0 else 0)))
        tax_blind_score = int(min(100, round((debt_or_fd_val / total_val) * 90.0 * (1.2 if slab >= 0.20 else 0.4))))

        biases_map = {
            "Recency / Winner Chasing": recency_score,
            "Fee Inertia (Regular Plans)": inertia_score,
            "Illusion of Diversification": diworsify_score,
            "Speculation / Overconfidence": spec_score,
            "Tax & Inflation Blindness": tax_blind_score,
        }
        ranked = sorted(biases_map.items(), key=lambda kv: -kv[1])
        primary_biases = [f"{name} ({sc}/100)" for name, sc in ranked[:3] if sc >= 35]
        if not primary_biases:
            primary_biases = ["Low Behavioral Friction (Strong Discipline)"]

        plan = schedule_tax_smart_migration(resolved_holdings_dicts, slab, annual_income_inr=req.annual_income_inr)
        # Attach matched AMFI Direct Twin code & NAV gap directly onto migration steps when available!
        for step, rdict in zip(plan, resolved_holdings_dicts):
            twin = rdict.get("direct_twin")
            if twin:
                step["direct_twin_code"] = twin["direct_code"]
                step["direct_twin_name"] = f"{twin['direct_name']} (ISIN {twin['direct_isin']})"
                step["rationale"] += f" -> Switch to Direct Code {twin['direct_code']} (+{twin['wealth_premium_pct']}% historical NAV gap)."

        ter_uplift_bps = (annual_comm_leak / total_val) * 10_000.0
        arb_bps = sec50aa_arbitrage_advantage_bps(req.annual_income_inr) * (debt_or_fd_val / total_val)
        uplift_bps = round(ter_uplift_bps + max(0.0, arb_bps), 1)
        annual_tax_ineff = round(total_val * max(0.0, arb_bps) / 10_000.0, 0)
        mean_bias = sum(biases_map.values()) / max(len(biases_map), 1)
        health_score = int(round(np.clip(82.0 - 0.55 * mean_bias + (neff - 1.5) * 8.0, 12.0, 96.0)))
        waterfall = {
            "annual_gross_expected_inr": round(total_val * 0.108, 0),
            "annual_comm_drag_inr": round(-annual_comm_leak, 0),
            "annual_sec50aa_tax_drag_inr": round(-annual_tax_ineff, 0),
            "annual_recoverable_edge_inr": round(annual_comm_leak + annual_tax_ineff, 0),
            "ten_yr_recoverable_wealth_inr": round(ten_year_drag + annual_tax_ineff * (((1.115 ** 10) - 1.0) / 0.115), 0),
        }

        return PortfolioXRayResult(
            total_portfolio_value_inr=round(total_val, 0),
            annual_commission_leak_regular_inr=round(annual_comm_leak, 0),
            ten_year_fee_drag_loss_inr=round(ten_year_drag, 0),
            overlap_effective_bets_neff=round(neff, 2),
            overlap_diagnosis=overlap_diag,
            weighted_liquidity_days=round(weighted_liq, 1),
            behavioral_scores_0_100=biases_map,
            primary_behavioral_biases=primary_biases,
            tax_smart_migration_plan=plan,
            after_tax_real_uplift_bps=uplift_bps,
            correlation_labels=corr_labels,
            correlation_matrix=corr_mat,
            asset_mix_pct=asset_mix,
            portfolio_health_score_0_100=health_score,
            waterfall_components=waterfall,
            rbsa_style_warnings=rbsa_warnings,
            ml_risk_warnings=ml_warnings,
            portfolio_rbsa_style_pct=portfolio_rbsa_style,
            existing_category_mix_pct=existing_cat_mix,
        )
