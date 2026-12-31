"""Multi-Constraint Tax-, Inflation-, Liquidity- & Tail-Risk Goal Optimizer using Real AMFI Covariance Matrices."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import linprog, minimize
from sklearn.covariance import LedoitWolf

from .localization import format_citizen_commentary
from .ml_risk_engine import MLRiskAndStyleEngine
from .models import (
    GoalAllocationBucket,
    GoalItem,
    HouseholdProfile,
    OptimizationResponse,
    RiskTolerance,
    TaxRegime,
)
from .research import effective_number_of_bets
from .tax_india import (
    capital_gains_surcharge_rate,
    compute_nps_80ccd2_tax_saved,
    marginal_slab_rate,
    post_tax_nominal_cagr,
    post_tax_real_cagr,
    sec50aa_arbitrage_advantage_bps,
)

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
PROC_DIR = ROOT / "data" / "processed"
DB_PATH = PROC_DIR / "mf_nav_history.sqlite"
ANALYTICS_CSV = PROC_DIR / "fund_analytics_universe.csv"
SEBI_JSON = PROC_DIR / "sebi_depa_fy26_telemetry.json"


ASSET_SPECS = [
    # (category_key, tax_wrapper, sebi_liq_days, prior_gross_cagr, max_cap, is_pure_equity)
    ("Liquid", "DEBT_50AA", 1.0, 0.065, 0.90, False),
    ("Arbitrage", "EQUITY", 2.0, 0.071, 0.85, False),
    ("Corporate Bond", "DEBT_50AA", 6.0, 0.069, 0.45, False),
    ("Balanced Advantage", "EQUITY", 4.0, 0.105, 0.40, False),
    ("Index/ETF", "EQUITY", 2.0, 0.120, 0.40, True),
    ("Flexi Cap", "EQUITY", 5.0, 0.130, 0.35, True),
    ("Mid Cap", "EQUITY", 18.0, 0.145, 0.25, True),
    ("Small Cap", "EQUITY", 38.0, 0.155, 0.18, True),
    ("Gold", "GOLD", 3.0, 0.085, 0.15, False),
]


class GoalConstraintsOptimizer:
    """Convex/SLSQP Multi-Constraint Indian Household Portfolio Optimizer backed by Ledoit-Wolf shrinkage."""

    def __init__(self) -> None:
        self.analytics = pd.read_csv(ANALYTICS_CSV)
        self.sebi_data = json.loads(SEBI_JSON.read_text(encoding="utf-8"))
        self.asset_names = [a[0] for a in ASSET_SPECS]
        self.wrappers = [a[1] for a in ASSET_SPECS]
        self.liq_days = np.array([a[2] for a in ASSET_SPECS], dtype=float)
        self.priors = np.array([a[3] for a in ASSET_SPECS], dtype=float)
        self.base_caps = np.array([a[4] for a in ASSET_SPECS], dtype=float)
        self.is_pure_eq = np.array([1.0 if a[5] else 0.0 for a in ASSET_SPECS], dtype=float)
        self.ml_engine = MLRiskAndStyleEngine()
        self._style_drifted_codes = {
            int(x["scheme_code"]) for x in self.ml_engine.hidden_style_drift_alerts if x.get("scheme_code")
        }

        self.daily_cat_returns, self.cov_annual, self.emp_gross, self.monthly_scenarios = self._calibrate_from_amfi()

    def _calibrate_from_amfi(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        conn = sqlite3.connect(str(DB_PATH))
        meta = pd.read_sql_query("SELECT scheme_code, sebi_category, plan_type FROM schemes WHERE plan_type='Direct'", conn)
        nav = pd.read_sql_query("SELECT scheme_code, nav_date, nav FROM daily_nav", conn)
        conn.close()

        nav["dt"] = pd.to_datetime(nav["nav_date"])
        piv = nav.pivot(index="dt", columns="scheme_code", values="nav").sort_index().ffill(limit=2)
        rets = piv.pct_change()

        cat_series = {}
        for cat in self.asset_names:
            cols = [int(c) for c in meta[meta["sebi_category"] == cat]["scheme_code"].tolist() if c in rets.columns]
            if cols:
                s = rets[cols].median(axis=1, skipna=True).clip(-0.15, 0.15)
                cat_series[cat] = s
        full_df = pd.DataFrame(cat_series).dropna()
        cat_df = full_df.iloc[-1260:]  # ~5 years common aligned daily returns
        mat = cat_df[self.asset_names].to_numpy(dtype=float)

        # Build ~220 strided 21-day monthly scenarios across full multi-decade history for Rockafellar-Uryasev CVaR-LP
        full_mat = full_df[self.asset_names].to_numpy(dtype=float)
        blocks = [np.prod(1.0 + full_mat[i : i + 21], axis=0) - 1.0 for i in range(0, max(1, len(full_mat) - 21), 21)]
        monthly_scen = np.array(blocks[-220:], dtype=float) if blocks else mat[:60]

        # Ledoit-Wolf shrinkage covariance blended mildly with walk-forward validated ML volatility ratio
        lw = LedoitWolf().fit(mat)
        cov_annual = lw.covariance_ * 252.0
        vol_scales = np.array([
            float(np.clip(self.ml_engine.category_vol_multipliers.get(c, 1.0), 0.90, 1.18))
            for c in self.asset_names
        ])
        cov_annual = cov_annual * np.sqrt(np.outer(vol_scales, vol_scales))

        # Black-Litterman 50/50 structural prior + empirical historical return blending
        ann_emp = np.expm1(np.mean(np.log1p(mat), axis=0) * 252.0)
        blended_gross = np.clip(0.50 * ann_emp + 0.50 * self.priors, 0.055, 0.165)
        return mat, cov_annual, blended_gross, monthly_scen

    def _horizon_eq_cap(self, horizon: float, tol: RiskTolerance) -> float:
        base = 0.0 if horizon <= 1.5 else (0.18 if horizon <= 3.0 else (0.50 if horizon <= 5.0 else (0.72 if horizon <= 10.0 else 0.85)))
        if tol == RiskTolerance.CONSERVATIVE:
            base *= 0.65
        elif tol == RiskTolerance.GROWTH:
            base = min(0.90, base * 1.12)
        return float(base)

    def _risk_aversion(self, tol: RiskTolerance) -> float:
        return {RiskTolerance.CONSERVATIVE: 7.5, RiskTolerance.MODERATE: 4.0, RiskTolerance.GROWTH: 2.0}[tol]

    def _top_schemes_for_category(self, category: str, k: int = 2, exclude_drifted: bool = True) -> List[Dict[str, object]]:
        sub = self.analytics[(self.analytics["sebi_category"] == category) & (self.analytics["plan_type"] == "Direct")].copy()
        if sub.empty:
            return []
        has_5y = sub[sub["cagr_5y_pct"].notna()].copy()
        if not has_5y.empty:
            sub = has_5y

        if exclude_drifted and category not in ("Mid Cap", "Small Cap") and self._style_drifted_codes:
            clean_drift = sub[~sub["scheme_code"].astype(int).isin(self._style_drifted_codes)]
            if not clean_drift.empty:
                sub = clean_drift

        if category == "Index/ETF":
            smid_idx_kw = ("midcap", "mid cap", "smallcap", "small cap", "microcap", "next 50", "momentum", "alpha", "psu", "defence")
            core_idx = sub[~sub["scheme_name"].str.lower().apply(lambda n: any(kw in n for kw in smid_idx_kw))]
            if not core_idx.empty:
                sub = core_idx
        elif category == "Gold":
            bullion_gold = sub[~sub["scheme_name"].str.lower().apply(lambda n: any(kw in n for kw in ("mining", "world gold", "equity")))]
            if not bullion_gold.empty:
                sub = bullion_gold

        sub["score"] = sub["sortino"].fillna(0.0) - 0.04 * sub["ulcer_index"].fillna(5.0)
        sub = sub.sort_values("score", ascending=False).head(k)
        return [
            {
                "scheme_code": int(r["scheme_code"]),
                "scheme_name": str(r["scheme_name"]),
                "cagr_5y_pct": None if pd.isna(r["cagr_5y_pct"]) else float(r["cagr_5y_pct"]),
                "max_drawdown_pct": float(r["max_drawdown_pct"]),
                "sortino": float(r["sortino"]),
            }
            for _, r in sub.iterrows()
        ]

    def _optimize_cvar_lp(
        self,
        pt_nom: np.ndarray,
        caps: np.ndarray,
        eq_cap: float,
        max_liq_days: float,
        lam_cvar: float,
        cvar_month_limit: float,
    ) -> Optional[np.ndarray]:
        """Rockafellar-Uryasev (2000) Convex CVaR-LP with Piecewise L2 Diversification via HiGHS."""
        R = self.monthly_scenarios
        S, K = R.shape
        if S < 24:
            return None
        alpha = 0.95
        B = 8
        delta = 1.0 / B
        hhi_pen = 0.022
        n_vars = K + K * B + 1 + S

        # Variables: [w_0..w_{K-1}, z_{0,0}..z_{K-1,B-1}, zeta, u_0..u_{S-1}]
        c_obj = np.zeros(n_vars)
        c_obj[:K] = -pt_nom
        for i in range(K):
            for b in range(B):
                c_obj[K + i * B + b] = hhi_pen * (2 * b + 1) * delta
        c_obj[K + K * B] = lam_cvar
        c_obj[K + K * B + 1 :] = lam_cvar / ((1.0 - alpha) * S)

        # S inequalities: -R_s w - zeta - u_s <= 0 + CVaR cap + Liquidity cap + Equity cap
        A_ub = np.zeros((S + 3, n_vars))
        b_ub = np.zeros(S + 3)
        A_ub[:S, :K] = -R
        A_ub[:S, K + K * B] = -1.0
        A_ub[:S, K + K * B + 1 :] = -np.eye(S)

        A_ub[S, K + K * B] = 1.0
        A_ub[S, K + K * B + 1 :] = 1.0 / ((1.0 - alpha) * S)
        b_ub[S] = cvar_month_limit

        A_ub[S + 1, :K] = self.liq_days
        b_ub[S + 1] = max_liq_days

        A_ub[S + 2, :K] = self.is_pure_eq
        b_ub[S + 2] = eq_cap

        A_eq = np.zeros((1 + K, n_vars))
        b_eq = np.zeros(1 + K)
        A_eq[0, :K] = 1.0
        b_eq[0] = 1.0
        for i in range(K):
            A_eq[1 + i, i] = 1.0
            A_eq[1 + i, K + i * B : K + (i + 1) * B] = -1.0

        bounds = [(0.0, float(caps[i])) for i in range(K)] + [(0.0, delta)] * (K * B) + [(None, None)] + [(0.0, None)] * S
        res = linprog(c_obj, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
        if not res.success:
            # Relax hard CVaR cap if user drawdown threshold is tighter than floor while preserving CVaR objective penalty
            res = linprog(c_obj, A_ub=np.delete(A_ub, S, axis=0), b_ub=np.delete(b_ub, S), A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
        if res.success:
            w = np.clip(res.x[:K], 0.0, 1.0)
            if np.sum(w) > 1e-6:
                return w / np.sum(w)
        return None

    def _optimize_single_bucket(
        self,
        horizon_years: float,
        inflation_rate: float,
        marginal_slab: float,
        tol: RiskTolerance,
        max_dd_pct: float,
        max_liq_days: float,
        annual_sip_inr: float,
        is_emergency: bool = False,
        use_cvar_lp: bool = True,
        cg_surcharge: float = 0.0,
    ) -> Tuple[np.ndarray, float, float, float, float, float, float]:
        n = len(self.asset_names)
        if is_emergency:
            # Real-world T+1 IMPS liquidity first: >=85% Liquid Direct (instant ₹50k/day), max 15% Arbitrage (>30d tier avoids exit load)
            w = np.zeros(n)
            w[0] = 0.85 if marginal_slab >= 0.25 else 0.95
            w[1] = 1.0 - w[0]
            pt_nom = np.array([
                post_tax_nominal_cagr(self.emp_gross[i], self.wrappers[i], max(horizon_years, 0.5), marginal_slab, max(annual_sip_inr, 200_000), cg_surcharge=cg_surcharge)
                for i in range(n)
            ])
            pt_real = (1.0 + pt_nom) / (1.0 + inflation_rate) - 1.0
            g_cagr = float(w @ self.emp_gross)
            n_cagr = float(w @ pt_nom)
            r_cagr = float(w @ pt_real)
            port_daily = self.daily_cat_returns @ w
            var5 = np.percentile(port_daily, 5)
            cvar_ann = float(abs(np.mean(port_daily[port_daily <= var5])) * np.sqrt(252.0) * 100.0)
            neff = effective_number_of_bets(self.cov_annual, w)
            liq = float(w @ self.liq_days)
            return w, g_cagr, n_cagr, r_cagr, cvar_ann, neff, liq

        pt_nom = np.array([
            post_tax_nominal_cagr(self.emp_gross[i], self.wrappers[i], horizon_years, marginal_slab, max(annual_sip_inr, 200_000), cg_surcharge=cg_surcharge)
            for i in range(n)
        ])
        pt_real = (1.0 + pt_nom) / (1.0 + inflation_rate) - 1.0

        caps = self.base_caps.copy()
        eq_cap = self._horizon_eq_cap(horizon_years, tol)
        if horizon_years <= 3.0:
            caps[6] = 0.0  # No Mid Cap <= 3y
            caps[7] = 0.0  # No Small Cap <= 3y
            caps[3] = min(caps[3], 0.20)
            caps[8] = min(caps[8], 0.10)
        elif horizon_years <= 5.0:
            caps[7] = min(caps[7], 0.08)
        if tol == RiskTolerance.CONSERVATIVE:
            caps[6] = min(caps[6], 0.16)
            caps[7] = min(caps[7], 0.10)

        # Allow Arbitrage / Liquid up to 1.0 on very short horizons
        if horizon_years <= 2.0:
            caps[0] = 0.80
            caps[1] = 0.85

        bounds = [(0.0, float(c)) for c in caps]
        base_lam = self._risk_aversion(tol)
        # Horizon-scaled risk budget & risk aversion: prevents short goals from borrowing multi-decade risk & lets >=10y goals compound
        if horizon_years <= 3.5:
            h_vol_mult, h_lam_div = 0.65, 0.65
        elif horizon_years <= 5.5:
            h_vol_mult, h_lam_div = 0.85, 0.90
        elif horizon_years <= 12.0:
            h_vol_mult, h_lam_div = 1.15, 1.50
        else:
            h_vol_mult, h_lam_div = 1.35, 2.20

        lam = base_lam / h_lam_div
        vol_budget = max(0.038, ((max_dd_pct / 100.0) * h_vol_mult) / 1.645)

        w = None
        if use_cvar_lp:
            lam_cvar = float(np.clip(0.32 * (base_lam / 4.0) / h_lam_div, 0.08, 0.85))
            cvar_m_cap = float(max(0.025, (max_dd_pct / 100.0) * h_vol_mult / 1.9))
            w = self._optimize_cvar_lp(pt_nom, caps, eq_cap, max_liq_days, lam_cvar, cvar_m_cap)

        if w is None:
            def objective(wv: np.ndarray) -> float:
                port_ret = float(wv @ pt_nom)
                port_var = float(wv @ self.cov_annual @ wv)
                hhi_pen = 0.015 * float(np.sum(wv ** 2))
                return -(port_ret - lam * port_var - hhi_pen)

            cons = [
                {"type": "eq", "fun": lambda wv: float(np.sum(wv)) - 1.0},
                {"type": "ineq", "fun": lambda wv: eq_cap - float(wv @ self.is_pure_eq)},
                {"type": "ineq", "fun": lambda wv: max_liq_days - float(wv @ self.liq_days)},
                {"type": "ineq", "fun": lambda wv: vol_budget ** 2 - float(wv @ self.cov_annual @ wv)},
            ]
            w0 = np.zeros(n)
            w0[1] = 0.50
            w0[0] = 0.50 if eq_cap < 0.25 else 0.10
            if eq_cap >= 0.25:
                w0[4] = min(0.35, eq_cap * 0.6)
                w0[5] = min(0.25, eq_cap - w0[4])
                rem = max(0.0, 1.0 - float(np.sum(w0)))
                w0[1] += rem
            w0 = w0 / np.sum(w0)

            res = minimize(objective, w0, method="SLSQP", bounds=bounds, constraints=cons, options={"maxiter": 250, "ftol": 1e-9})
            w = np.clip(res.x if res.success else w0, 0.0, 1.0)
            if np.sum(w) <= 0:
                w = w0
            w = w / np.sum(w)

        g_cagr = float(w @ self.emp_gross)
        n_cagr = float(w @ pt_nom)
        r_cagr = float(w @ pt_real)
        port_daily = self.daily_cat_returns @ w
        var5 = np.percentile(port_daily, 5)
        cvar_ann = float(abs(np.mean(port_daily[port_daily <= var5])) * np.sqrt(252.0) * 100.0)
        neff = effective_number_of_bets(self.cov_annual, w)
        liq = float(w @ self.liq_days)
        return w, g_cagr, n_cagr, r_cagr, cvar_ann, neff, liq

    def _simulate_goal_paths(
        self,
        monthly_sip: float,
        horizon_years: float,
        future_target_inr: float,
        weights: np.ndarray,
        post_tax_nominal: float,
        annual_stepup_pct: float = 0.0,
        initial_corpus_inr: float = 0.0,
        seed: int = 2026,
    ) -> Tuple[float, Dict[str, float]]:
        """Vectorized 2,000-path Monte Carlo simulating seeded corpus + monthly SIPs with optional step-up."""
        if monthly_sip <= 0 and initial_corpus_inr <= 0:
            return 0.0, {"P10": 0.0, "P50": 0.0, "P90": 0.0, "Principal": 0.0, "Target": round(future_target_inr, 0)}
        rng = np.random.default_rng(seed)
        months = max(3, int(round(horizon_years * 12)))
        ann_vol = float(np.sqrt(max(1e-6, weights @ self.cov_annual @ weights)))
        mu_m = (1.0 + post_tax_nominal) ** (1.0 / 12.0) - 1.0
        sig_m = ann_vol / np.sqrt(12.0)
        stepup_r = max(0.0, annual_stepup_pct / 100.0)

        n_paths = 2000
        shocks = rng.normal(loc=mu_m - 0.5 * sig_m ** 2, scale=sig_m, size=(n_paths, months))
        growth_factors = np.exp(shocks)
        wealth = np.full(n_paths, float(initial_corpus_inr), dtype=float)
        principal = float(initial_corpus_inr)
        for m in range(months):
            cur_sip = monthly_sip * ((1.0 + stepup_r) ** (m // 12))
            principal += cur_sip
            wealth = (wealth + cur_sip) * growth_factors[:, m]
        prob = round(float(np.mean(wealth >= future_target_inr) * 100.0), 1)
        qs = {
            "P10": round(float(np.percentile(wealth, 10)), 0),
            "P50": round(float(np.percentile(wealth, 50)), 0),
            "P90": round(float(np.percentile(wealth, 90)), 0),
            "Principal": round(principal, 0),
            "Target": round(future_target_inr, 0),
        }
        return prob, qs

    def _sip_funding_probability(
        self,
        monthly_sip: float,
        horizon_years: float,
        future_target_inr: float,
        weights: np.ndarray,
        post_tax_nominal: float,
        seed: int = 2026,
    ) -> float:
        prob, _ = self._simulate_goal_paths(
            monthly_sip, horizon_years, future_target_inr, weights, post_tax_nominal, 0.0, seed
        )
        return prob

    def _required_sip(self, future_target: float, horizon_years: float, net_cagr: float) -> float:
        months = max(1, int(round(horizon_years * 12)))
        rm = (1.0 + max(0.01, net_cagr)) ** (1.0 / 12.0) - 1.0
        factor = (((1.0 + rm) ** months - 1.0) / rm) * (1.0 + rm)
        return float(future_target / max(factor, 1.0))

    def optimize(self, profile: HouseholdProfile) -> OptimizationResponse:
        salaried = profile.salaried
        slab = marginal_slab_rate(profile.annual_taxable_income_inr, salaried=salaried)
        sec50_bps = sec50aa_arbitrage_advantage_bps(profile.annual_taxable_income_inr)

        # 1. Hard Emergency Buffer Constraint (6 months expenses)
        emerg_req = float(profile.monthly_expenses_inr * 6.0)
        emerg_gap = max(0.0, emerg_req - profile.current_liquid_cash_inr)
        emerg_lock = emerg_gap > 0.0

        dicgc_warn = None
        if profile.bank_fd_exposure_single_bank_inr > 500_000.0:
            excess = profile.bank_fd_exposure_single_bank_inr - 500_000.0
            dicgc_warn = (
                f"DICGC Concentration Alert: ₹{int(excess):,} above the ₹5,00,000 single-bank insurance ceiling. "
                f"Sweep excess into T+1 Arbitrage/Liquid Mutual Funds."
            )

        # 2. Investing vs. Speculation Ring-Fence (SEBI DEPA FY26 calibration)
        fno_alert = None
        if profile.monthly_fno_allocation_inr > 0:
            loss_prob = 92.9 if profile.cash_equity_portfolio_inr < 100_000 else (87.7 if profile.cash_equity_portfolio_inr < 1_000_000 else 72.3)
            # Compare 10Y SIP compounding of that F&O budget @11.5% post-tax vs -1.17L/yr DEPA expectation
            m = 120
            r_sip = 0.115 / 12.0
            opp_wealth = profile.monthly_fno_allocation_inr * (((1 + r_sip) ** m - 1) / r_sip) * (1 + r_sip)
            fno_alert = {
                "sebi_depa_loss_probability_pct": loss_prob,
                "blocked_before_emergency_complete": emerg_lock,
                "ten_year_sip_opportunity_wealth_inr": round(opp_wealth, 0),
                "message": (
                    f"SEBI DEPA FY26 Warning: Traders with <₹1L equity have a {loss_prob:.1f}% loss rate (1,665x churn). "
                    f"Redirecting ₹{int(profile.monthly_fno_allocation_inr):,}/mo into your core goal SIP models ₹{int(round(opp_wealth)):,} in 10 years."
                ),
            }

        # Allocate surplus cleanly across Emergency Fill (priority) + weighted Goals
        total_surplus = float(profile.monthly_investable_surplus_inr)
        emerg_monthly = min(total_surplus * 0.45, emerg_gap / 6.0) if emerg_lock else 0.0
        goal_budget = max(500.0, total_surplus - emerg_monthly)

        buckets: List[GoalAllocationBucket] = []
        raw_reqs = []

        if emerg_lock:
            w_e, g_e, n_e, r_e, cv_e, ne_e, lq_e = self._optimize_single_bucket(
                0.5, 0.0609, slab, RiskTolerance.CONSERVATIVE, 6.0, 2.0, emerg_monthly * 12.0, is_emergency=True
            )
            w_dict = {self.asset_names[i]: round(float(w_e[i] * 100.0), 1) for i in range(len(self.asset_names)) if w_e[i] >= 0.01}
            rec_schemes = []
            if not profile.citizen_mode:
                for cat, pct in w_dict.items():
                    rec_schemes.extend([dict(s, weight_pct=pct, sebi_category=cat) for s in self._top_schemes_for_category(cat, 1)])
            buckets.append(
                GoalAllocationBucket(
                    goal_name="Emergency Buffer Lock (6-Month Shield)",
                    horizon_years=0.5,
                    future_target_inr=round(emerg_gap, 0),
                    required_monthly_sip_inr=round(emerg_gap / 6.0, 0),
                    allocated_monthly_sip_inr=round(emerg_monthly, 0),
                    funding_probability_pct=round(min(100.0, (emerg_monthly * 6.0 / max(emerg_gap, 1.0)) * 100.0), 1),
                    weights_pct=w_dict,
                    expected_gross_cagr_pct=round(g_e * 100.0, 2),
                    expected_post_tax_nominal_cagr_pct=round(n_e * 100.0, 2),
                    expected_post_tax_real_cagr_pct=round(r_e * 100.0, 2),
                    portfolio_cvar95_annual_pct=round(cv_e, 2),
                    effective_bets_neff=round(ne_e, 2),
                    weighted_liquidity_days=round(lq_e, 1),
                    recommended_schemes=rec_schemes,
                )
            )

        # Unified Balance Sheet: Map existing MF + EPF/PPF corpus across goals BEFORE sizing new monthly SIPs
        mf_pool = float(profile.existing_mf_corpus_inr)
        epf_pool = float(profile.existing_epf_ppf_inr)
        cg_sur = capital_gains_surcharge_rate(profile.annual_taxable_income_inr)
        nps_res = compute_nps_80ccd2_tax_saved(
            profile.annual_taxable_income_inr,
            profile.nps_employer_annual_inr,
            salaried=profile.salaried,
            basic_da_annual_inr=profile.basic_da_annual_inr,
            employer_epf_annual_inr=profile.employer_epf_annual_inr,
        )
        nps_tax_saved = float(nps_res["tax_saved_inr"])

        goal_solutions = []
        inf_shock = profile.inflation_shock_pct / 100.0
        stepup_pct = profile.annual_sip_stepup_pct

        # Precompute goal allocations cleanly, seeding long-term EPF/PPF to >=8y goals first and MF pool across all goals
        indexed_goals = sorted(enumerate(profile.goals), key=lambda x: x[1].horizon_years)
        seeded_by_idx: Dict[int, float] = {i: 0.0 for i in range(len(profile.goals))}
        for idx, g in reversed(indexed_goals):
            if g.horizon_years >= 7.0 and epf_pool > 0:
                take_epf = min(epf_pool, float(g.target_amount_today_inr) * 0.45)
                seeded_by_idx[idx] += take_epf
                epf_pool -= take_epf
        # Remaining EPF (if any) goes to longest goal
        if epf_pool > 0 and indexed_goals:
            seeded_by_idx[indexed_goals[-1][0]] += epf_pool
        # Spread existing MF corpus proportionally across remaining today targets
        tot_today = max(sum(float(g.target_amount_today_inr) for g in profile.goals), 1.0)
        for idx, g in indexed_goals:
            if mf_pool > 0:
                share = mf_pool * (float(g.target_amount_today_inr) / tot_today)
                seeded_by_idx[idx] += share

        for idx, g in enumerate(profile.goals):
            inf = max(0.0, (g.inflation_rate_pct / 100.0) + inf_shock)
            fv_target = float(g.target_amount_today_inr * ((1.0 + inf) ** g.horizon_years))
            w_g, gross_g, nom_g, real_g, cv_g, ne_g, liq_g = self._optimize_single_bucket(
                g.horizon_years,
                inf,
                slab,
                profile.risk_tolerance,
                profile.max_tolerable_drawdown_pct,
                profile.max_weighted_liquidity_days,
                goal_budget * 12.0 / max(len(profile.goals), 1),
                is_emergency=False,
                use_cvar_lp=profile.use_cvar_lp_solver,
                cg_surcharge=cg_sur,
            )
            seeded = round(seeded_by_idx.get(idx, 0.0), 0)
            seeded_fv = seeded * ((1.0 + nom_g) ** g.horizon_years)
            rem_fv = max(10_000.0, fv_target - seeded_fv)
            req_sip = 0.0 if seeded_fv >= fv_target else self._required_sip(rem_fv, g.horizon_years, nom_g)
            raw_reqs.append(max(req_sip, 500.0))
            goal_solutions.append((g, fv_target, w_g, gross_g, nom_g, real_g, cv_g, ne_g, liq_g, req_sip, seeded))

        req_sum = sum(raw_reqs) if raw_reqs else 1.0
        goal_probs = []
        for idx_s, (g, fv_target, w_g, gross_g, nom_g, real_g, cv_g, ne_g, liq_g, req_sip, seeded) in enumerate(goal_solutions):
            alloc_sip = goal_budget * (raw_reqs[idx_s] / req_sum)
            prob, fan_qs = self._simulate_goal_paths(
                alloc_sip,
                g.horizon_years,
                fv_target,
                w_g,
                nom_g,
                annual_stepup_pct=stepup_pct,
                initial_corpus_inr=seeded,
            )
            goal_probs.append(prob)
            pure_eq = round(float(np.dot(w_g, self.is_pure_eq) * 100.0), 1)
            shortfall = round(max(0.0, req_sip - alloc_sip), 0) if prob < 85.0 else 0.0
            w_dict = {self.asset_names[i]: round(float(w_g[i] * 100.0), 1) for i in range(len(self.asset_names)) if w_g[i] >= 0.01}
            rec_schemes = []
            if not profile.citizen_mode:
                for cat, pct in sorted(w_dict.items(), key=lambda kv: -kv[1]):
                    for s in self._top_schemes_for_category(cat, 1):
                        rec_schemes.append(dict(s, weight_pct=pct, sebi_category=cat))
            buckets.append(
                GoalAllocationBucket(
                    goal_name=g.name,
                    horizon_years=g.horizon_years,
                    future_target_inr=round(fv_target, 0),
                    required_monthly_sip_inr=round(req_sip, 0),
                    allocated_monthly_sip_inr=round(alloc_sip, 0),
                    funding_probability_pct=prob,
                    weights_pct=w_dict,
                    expected_gross_cagr_pct=round(gross_g * 100.0, 2),
                    expected_post_tax_nominal_cagr_pct=round(nom_g * 100.0, 2),
                    expected_post_tax_real_cagr_pct=round(real_g * 100.0, 2),
                    portfolio_cvar95_annual_pct=round(cv_g, 2),
                    effective_bets_neff=round(ne_g, 2),
                    weighted_liquidity_days=round(liq_g, 1),
                    pure_equity_pct=pure_eq,
                    shortfall_stepup_sip_inr=shortfall,
                    seeded_existing_corpus_inr=seeded,
                    maturity_glidepath_note=(
                        "Target-Date STP Rule: Automate 24M monthly STP from Equity into Liquid/Arbitrage when <=2.0 yrs remain to goal date."
                        if pure_eq > 20.0 and g.horizon_years > 2.5 else
                        "Capital-Preservation Mode: Already holds low-drawdown liquidity & short-term shields."
                    ),
                    monte_carlo_percentiles_inr=fan_qs,
                    recommended_schemes=rec_schemes,
                )
            )

        # Aggregate household portfolio vector weighted by monthly SIP allocation
        agg_w = np.zeros(len(self.asset_names))
        tot_alloc = max(sum(b.allocated_monthly_sip_inr for b in buckets), 1.0)
        for b in buckets:
            frac = b.allocated_monthly_sip_inr / tot_alloc
            for i, name in enumerate(self.asset_names):
                agg_w[i] += frac * (b.weights_pct.get(name, 0.0) / 100.0)
        agg_w = agg_w / max(np.sum(agg_w), 1e-9)

        overall_gross = float(agg_w @ self.emp_gross) * 100.0
        overall_pt_nom = float(sum(b.expected_post_tax_nominal_cagr_pct * b.allocated_monthly_sip_inr for b in buckets) / tot_alloc)
        overall_pt_real = float(sum(b.expected_post_tax_real_cagr_pct * b.allocated_monthly_sip_inr for b in buckets) / tot_alloc)
        port_daily = self.daily_cat_returns @ agg_w
        var5 = np.percentile(port_daily, 5)
        overall_cvar = float(abs(np.mean(port_daily[port_daily <= var5])) * np.sqrt(252.0) * 100.0)
        cum = np.cumprod(1.0 + port_daily)
        overall_dd_est = float(abs(np.min(cum / np.maximum.accumulate(cum) - 1.0)) * 100.0)
        overall_neff = float(effective_number_of_bets(self.cov_annual, agg_w))
        overall_liq = float(agg_w @ self.liq_days)

        # 10Y compounding contrast vs naive FD + Regular Equity status quo (~6.4% post-tax nominal)
        total_seeded = round(profile.existing_mf_corpus_inr + profile.existing_epf_ppf_inr, 0)

        def _fv10(pmt: float, ann_r: float, init_v: float = 0.0) -> float:
            rm = (1.0 + max(0.01, ann_r)) ** (1.0 / 12.0) - 1.0
            w_tot = float(init_v)
            st = max(0.0, stepup_pct / 100.0)
            for m in range(120):
                w_tot = (w_tot + pmt * ((1.0 + st) ** (m // 12))) * (1.0 + rm)
            return round(w_tot, 0)

        ten_yr_net = _fv10(total_surplus, overall_pt_nom / 100.0, total_seeded)
        ten_yr_sq = _fv10(total_surplus, 0.064, total_seeded)

        # Tomorrow Crash Circuit-Breaker Stress Simulator (-20% Bear & -35% Extreme Crisis)
        pure_eq_share = float(np.dot(agg_w, self.is_pure_eq))
        baf_share = float(agg_w[3])
        gold_share = float(agg_w[8])
        crash_stress = [
            {
                "scenario": "Moderate Bear Market (-20% Nifty Drop)",
                "nifty_drop_pct": -20.0,
                "portfolio_impact_pct": round(-(20.0 * pure_eq_share + 9.0 * baf_share - 2.5 * gold_share), 1),
                "historical_recovery_months": "6–10 months (2018/2022 cycle)",
                "circuit_breaker_advice": "Keep all goal SIPs automated; Arbitrage & Gold absorb >55% of equity shock.",
            },
            {
                "scenario": "Extreme Liquidity Shock (-35% COVID-Scale Drop)",
                "nifty_drop_pct": -35.0,
                "portfolio_impact_pct": round(-(35.0 * pure_eq_share + 16.0 * baf_share - 4.0 * gold_share), 1),
                "historical_recovery_months": "8–14 months (2020 AMFI cycle)",
                "circuit_breaker_advice": "Emergency 6-month buffer stays untouched; zero forced redemptions near market bottom.",
            },
        ]

        # Zero-Sell Cashflow Rebalance guidance using real parsed CAS mix or explicit EPF/MF split (zero placeholder baseline)
        overall_w_dict = {self.asset_names[i]: round(float(agg_w[i] * 100.0), 1) for i in range(len(self.asset_names)) if agg_w[i] >= 0.005}
        if profile.existing_asset_mix_pct:
            tot_m = sum(max(0.0, float(v)) for v in profile.existing_asset_mix_pct.values()) or 1.0
            cur_mix = {k: round((max(0.0, float(v)) / tot_m) * 100.0, 1) for k, v in profile.existing_asset_mix_pct.items() if float(v) > 0}
            mix_src = "PARSED_CAS_HOLDINGS"
        elif total_seeded > 0:
            mf_pct = round((float(profile.existing_mf_corpus_inr) / total_seeded) * 100.0, 1)
            epf_pct = round(100.0 - mf_pct, 1)
            cur_mix = {"Flexi Cap": mf_pct, "Corporate Bond": epf_pct}
            mix_src = "UNIFIED_MF_EPF_SPLIT"
        else:
            cur_mix = overall_w_dict
            mix_src = "ALIGNED_TARGET"
        reb_plan = self.compute_zero_sell_cashflow_rebalance(overall_w_dict, cur_mix, total_surplus)
        reb_plan["baseline_source"] = mix_src

        avg_prob = float(np.mean(goal_probs)) if goal_probs else 85.0
        readiness = 52.0 + 0.35 * avg_prob + min(12.0, (overall_neff - 1.5) * 7.0)
        if emerg_lock:
            readiness -= 6.0
        if dicgc_warn:
            readiness -= 7.0
        if fno_alert:
            readiness -= 12.0
        if nps_tax_saved > 0:
            readiness += 3.0
        readiness_int = int(round(np.clip(readiness, 25, 98)))

        status_flags = []
        if emerg_lock:
            status_flags.append(f"ring-fenced ₹{int(emerg_monthly):,}/mo into Liquid/Arbitrage to close the ₹{int(emerg_gap):,} emergency gap")
        if slab >= 0.15:
            status_flags.append(f"shifted short-term debt into Arbitrage (+{sec50_bps:.0f} bps/yr Sec 50AA tax edge)")
        if nps_tax_saved > 0:
            status_flags.append(
                f"saved ₹{int(nps_tax_saved):,}/yr tax via Sec 80CCD(2) (14% of ₹{int(nps_res['basic_da_used_inr']):,} Basic+DA within ₹7.5L Sec 17(2)(vii) cap)"
            )
        if total_seeded > 0:
            status_flags.append(f"seeded ₹{int(total_seeded):,} existing corpus into goals")
        if fno_alert:
            status_flags.append(f"flagged ₹{int(profile.monthly_fno_allocation_inr):,}/mo speculative F&O drag (DEPA {fno_alert['sebi_depa_loss_probability_pct']:.1f}% loss risk)")
        if dicgc_warn:
            status_flags.append("highlighted ₹5L single-bank DICGC FD excess")

        solver_name = "Black-Litterman + Rockafellar-Uryasev CVaR-LP" if profile.use_cvar_lp_solver else "Black-Litterman + Constrained SLSQP"
        if profile.citizen_mode or (profile.language and profile.language != "en"):
            commentary = format_citizen_commentary(
                profile.language or "en",
                overall_pt_nom,
                overall_pt_real,
                ten_yr_net,
                max(0.0, ten_yr_net - ten_yr_sq),
                emerg_lock,
                emerg_monthly,
                nps_tax_saved,
                total_seeded,
                sec50_bps,
            )
        else:
            commentary = (
                f"Using {solver_name} at {slab*100:.1f}% marginal tax, your plan earns {overall_pt_nom:.2f}% post-tax nominal ({overall_pt_real:.2f}% real above goal inflation) "
                f"across {overall_neff:.2f} independent drivers ({overall_liq:.1f}d exit liquidity) and models ₹{int(ten_yr_net):,} over 10 years "
                f"(+₹{int(max(0, ten_yr_net - ten_yr_sq)):,} ahead of retail status quo). Actions: {'; '.join(status_flags) or 'full compliance achieved'}."
            )

        constraints_audit = [
            {
                "constraint": "6-Month Emergency Reserve Lock",
                "status": "ACTIVE_LOCK" if emerg_lock else "SATISFIED",
                "detail": f"₹{int(emerg_monthly):,}/mo prioritized into T+1 Liquid/Arbitrage" if emerg_lock else "Full 6-month buffer in place.",
            },
            {
                "constraint": "Sec 50AA Debt vs Arbitrage Tax Switch",
                "status": "OPTIMIZED_ARBITRAGE" if slab >= 0.15 else "SLAB_NEUTRAL",
                "detail": f"Arbitrage delivers +{sec50_bps:.0f} bps/yr post-tax over Sec 50AA Debt at {slab*100:.1f}% slab.",
            },
            {
                "constraint": "SEBI Liquidity Stress-Test Days Ceiling",
                "status": "PASS" if overall_liq <= profile.max_weighted_liquidity_days + 0.5 else "BOUNDED",
                "detail": f"Weighted exit liquidity = {overall_liq:.1f} days (ceiling <= {profile.max_weighted_liquidity_days:.1f} days).",
            },
            {
                "constraint": "PCA Effective Diversification Floor",
                "status": "PASS" if overall_neff >= 2.0 else "MODERATE",
                "detail": f"Eigenvalue N_eff = {overall_neff:.2f} independent risk drivers (eliminates equity closet-indexing).",
            },
            {
                "constraint": "F&O Speculation Guardrail (SEBI DEPA FY26)",
                "status": "WARNING_TRIGGERED" if fno_alert else "CLEAN_COMPOUNDING",
                "detail": fno_alert["message"] if fno_alert else "Zero high-churn F&O drag; 100% surplus directed to goals.",
            },
        ]

        return OptimizationResponse(
            marginal_tax_rate_pct=round(slab * 100.0, 2),
            emergency_buffer_required_inr=round(emerg_req, 0),
            emergency_buffer_gap_inr=round(emerg_gap, 0),
            emergency_lock_applied=emerg_lock,
            dicgc_warning=dicgc_warn,
            sec50aa_arbitrage_switch_bps=sec50_bps,
            fno_opportunity_cost_alert=fno_alert,
            overall_portfolio_weights_pct=overall_w_dict,
            overall_post_tax_real_cagr_pct=round(overall_pt_real, 2),
            overall_gross_cagr_pct=round(overall_gross, 2),
            overall_cvar95_pct=round(overall_cvar, 2),
            overall_max_dd_est_pct=round(overall_dd_est, 2),
            overall_effective_bets_neff=round(overall_neff, 2),
            overall_weighted_liquidity_days=round(overall_liq, 1),
            ips_readiness_score_0_100=readiness_int,
            executive_commentary=commentary,
            ten_yr_projected_net_wealth_inr=ten_yr_net,
            ten_yr_status_quo_wealth_inr=ten_yr_sq,
            solver_engine=solver_name,
            nps_tax_saved_inr=nps_tax_saved,
            total_existing_corpus_mapped_inr=total_seeded,
            crash_stress_scenarios=crash_stress,
            rebalance_drift_plan=reb_plan,
            constraints_audit=constraints_audit,
            goal_buckets=buckets,
        )

    @staticmethod
    def compute_zero_sell_cashflow_rebalance(
        target_weights_pct: Dict[str, float],
        current_weights_pct: Dict[str, float],
        monthly_sip_budget_inr: float,
    ) -> Dict[str, object]:
        """Compute zero-sell monthly SIP routing targeting underweight sleeves (> +/-5% drift) without triggering tax."""
        cats = sorted(set(target_weights_pct.keys()) | set(current_weights_pct.keys()))
        underweights = {}
        drifts = []
        for c in cats:
            t_w = float(target_weights_pct.get(c, 0.0))
            c_w = float(current_weights_pct.get(c, 0.0))
            diff = round(t_w - c_w, 1)
            drifts.append({"category": c, "current_pct": c_w, "target_pct": t_w, "drift_pct": round(c_w - t_w, 1)})
            if diff > 0.5:
                underweights[c] = diff
        max_abs_drift = max((abs(d["drift_pct"]) for d in drifts), default=0.0)
        tot_gap = sum(underweights.values()) or 1.0
        sip_routing = {
            c: round(monthly_sip_budget_inr * (gap / tot_gap), 0)
            for c, gap in sorted(underweights.items(), key=lambda kv: -kv[1])
        }
        return {
            "drift_alert_triggered": max_abs_drift >= 5.0,
            "max_drift_pct": round(max_abs_drift, 1),
            "strategy": "ZERO_SELL_INFLOW_REBALANCE" if max_abs_drift >= 5.0 else "WITHIN_5PCT_BAND",
            "monthly_sip_routing_inr": sip_routing,
            "category_drifts": drifts,
        }
