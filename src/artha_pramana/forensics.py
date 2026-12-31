"""Finfluencer Credibility Audit, Stationary Block Bootstrap & F&O Speculation Forensics Engine."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .models import FinfluencerForensicResult, FinfluencerPitchRequest
from .tax_india import marginal_slab_rate, post_tax_nominal_cagr, post_tax_real_cagr

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
PROC_DIR = ROOT / "data" / "processed"
DB_PATH = PROC_DIR / "mf_nav_history.sqlite"
ANALYTICS_CSV = PROC_DIR / "fund_analytics_universe.csv"
SEBI_JSON = PROC_DIR / "sebi_depa_fy26_telemetry.json"

ASSURANCE_WORDS = ("guaranteed", "assured", "risk-free", "risk free", "100% safe", "no loss", "fixed profit", "sure shot")

RETURN_PATTERNS = (
    (re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:daily|per\s*day)", re.I), 250.0, "daily"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:weekly|per\s*week)", re.I), 52.0, "weekly"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:monthly|per\s*month)", re.I), 12.0, "monthly"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:cagr|p\.a\.|annual|yearly|return|profit|roi|interest)", re.I), 1.0, "annualized"),
    (re.compile(r"double\s+(?:your\s+)?money", re.I), None, "doubling"),
)


class PitchForensicsEngine:
    """Evaluates finfluencer / advisory claims using 3,000-path AMFI Block Bootstrap & SEBI DEPA FY26 telemetry."""

    def __init__(self) -> None:
        self.analytics = pd.read_csv(ANALYTICS_CSV)
        self.sebi_data = json.loads(SEBI_JSON.read_text(encoding="utf-8"))
        self._category_daily_returns: Dict[str, np.ndarray] = {}
        self._load_category_returns()

    def _load_category_returns(self) -> None:
        conn = sqlite3.connect(str(DB_PATH))
        meta = pd.read_sql_query("SELECT scheme_code, sebi_category, plan_type FROM schemes WHERE plan_type='Direct'", conn)
        nav = pd.read_sql_query("SELECT scheme_code, nav_date, nav FROM daily_nav", conn)
        conn.close()

        nav["dt"] = pd.to_datetime(nav["nav_date"])
        piv = nav.pivot(index="dt", columns="scheme_code", values="nav").sort_index().ffill(limit=2)
        rets = piv.pct_change()

        for cat, grp in meta.groupby("sebi_category"):
            cols = [int(c) for c in grp["scheme_code"].tolist() if c in rets.columns]
            if not cols:
                continue
            cat_mean_daily = rets[cols].mean(axis=1, skipna=True).dropna()
            # Keep clean finite returns bounded below absurd spikes
            arr = cat_mean_daily.to_numpy(dtype=float)
            arr = arr[np.isfinite(arr) & (arr > -0.25) & (arr < 0.25)]
            if len(arr) >= 250:
                self._category_daily_returns[str(cat)] = arr

    def _infer_category_and_claim(self, req: FinfluencerPitchRequest) -> Tuple[str, float, bool]:
        txt = req.pitch_text.lower()
        is_fno = req.is_fno_strategy or any(
            k in txt for k in ("f&o", "option", "intraday", "0dte", "expiry", "nifty call", "banknifty", "future")
        )
        cat = req.asset_category_hint or ""
        if not cat:
            if is_fno:
                cat = "Small Cap"  # Closest equity index risk baseline + SEBI DEPA overlay
            elif "small" in txt:
                cat = "Small Cap"
            elif "mid" in txt:
                cat = "Mid Cap"
            elif "gold" in txt:
                cat = "Gold"
            elif "arbitrage" in txt:
                cat = "Arbitrage"
            elif "liquid" in txt or "fd" in txt or "bond" in txt or "debt" in txt:
                cat = "Corporate Bond"
            elif "flexi" in txt:
                cat = "Flexi Cap"
            else:
                cat = "Index/ETF"

        if cat not in self._category_daily_returns:
            cat = "Flexi Cap"

        claimed = req.claimed_annual_return_pct
        if claimed is None:
            best = 0.0
            for pat, mult, _ in RETURN_PATTERNS:
                m = pat.search(req.pitch_text)
                if m:
                    val = 26.0 if mult is None else float(m.group(1)) * mult
                    if val > best:
                        best = val
            claimed = best if best > 0 else (36.0 if is_fno else 18.0)

        return cat, float(claimed), is_fno

    def _stationary_bootstrap_cagrs(
        self,
        daily_rets: np.ndarray,
        horizon_years: float,
        n_paths: int = 3000,
        mean_block: int = 21,
        seed: int = 42,
    ) -> np.ndarray:
        """Vectorized Politis-Romano circular block bootstrap over real AMFI daily returns."""
        rng = np.random.default_rng(seed)
        n_obs = len(daily_rets)
        n_steps = max(63, int(round(horizon_years * 252)))
        n_blocks = int(np.ceil(n_steps / mean_block))

        starts = rng.integers(0, n_obs, size=(n_paths, n_blocks))
        offsets = np.arange(mean_block)[None, None, :]
        idx = (starts[:, :, None] + offsets) % n_obs
        sampled = daily_rets[idx].reshape(n_paths, -1)[:, :n_steps]

        log_growth = np.sum(np.log1p(sampled), axis=1)
        cagrs = np.expm1(log_growth / max(horizon_years, 0.25))
        return cagrs

    def audit_pitch(self, req: FinfluencerPitchRequest) -> FinfluencerForensicResult:
        cat, claimed_pct, is_fno = self._infer_category_and_claim(req)
        daily_rets = self._category_daily_returns[cat]
        sub_stats = self.analytics[(self.analytics["sebi_category"] == cat) & (self.analytics["plan_type"] == "Direct")]
        worst_1y = float(sub_stats["worst_rolling_1y_pct"].median()) if not sub_stats.empty else -25.0
        max_dd = float(sub_stats["max_drawdown_pct"].median()) if not sub_stats.empty else -22.0

        boot_cagrs = self._stationary_bootstrap_cagrs(daily_rets, req.claimed_horizon_years)
        med_gross = float(np.median(boot_cagrs)) * 100.0
        prob_achieve = float(np.mean(boot_cagrs >= (claimed_pct / 100.0)) * 100.0)

        quantiles = {
            "P10": round(float(np.percentile(boot_cagrs, 10) * 100.0), 2),
            "P25": round(float(np.percentile(boot_cagrs, 25) * 100.0), 2),
            "P50": round(med_gross, 2),
            "P75": round(float(np.percentile(boot_cagrs, 75) * 100.0), 2),
            "P90": round(float(np.percentile(boot_cagrs, 90) * 100.0), 2),
        }

        # Convert empirical median gross return -> True Post-TER, Post-Tax, Post-6.09%-CPI Real Return
        slab = marginal_slab_rate(req.investor_income_inr)
        ter_drag = 0.010 if req.is_regular_plan else 0.0
        adj_gross = max(-0.5, (med_gross / 100.0) - ter_drag)
        if cat in ("Liquid", "Corporate Bond", "Short Duration", "Gilt"):
            wrapper = "DEBT_50AA"
        elif cat == "Gold":
            wrapper = "GOLD"
        else:
            wrapper = "EQUITY"
        net_real = post_tax_real_cagr(
            adj_gross,
            wrapper,
            req.claimed_horizon_years,
            slab,
            inflation_rate=0.0609,
            annual_investment_inr=500_000.0,
        ) * 100.0

        txt_low = req.pitch_text.lower()
        has_assurance = any(w in txt_low for w in ASSURANCE_WORDS)
        red_flags: List[str] = []
        score = 88

        if has_assurance:
            score -= 32
            red_flags.append("Uses 'guaranteed / assured / risk-free' wording prohibited under SEBI Investment Adviser & PFUTP rules.")

        gap_vs_med = claimed_pct - med_gross
        if gap_vs_med > 12.0:
            score -= 30
            red_flags.append(
                f"Cherry-picking bias: Claims {claimed_pct:.1f}% vs. empirical {cat} bootstrap median {med_gross:.1f}% "
                f"(only {prob_achieve:.1f}% historical probability over {req.claimed_horizon_years:g}Y)."
            )
        elif gap_vs_med > 5.0:
            score -= 16
            red_flags.append(
                f"Optimistic return bias: {claimed_pct:.1f}% target exceeds {cat} median ({med_gross:.1f}%); "
                f"hit probability is {prob_achieve:.1f}%."
            )

        if abs(max_dd) >= 15.0 and ("safe" in txt_low or "fd" in txt_low or "no loss" in txt_low):
            score -= 15
            red_flags.append(
                f"Downside omission: {cat} suffered {max_dd:.1f}% median max drawdown (worst 1Y: {worst_1y:.1f}%), invalidating 'FD-like safety'."
            )
        else:
            red_flags.append(f"Reality Check: Historical {cat} worst 1-year drop was {worst_1y:.1f}% (max drawdown {max_dd:.1f}%).")

        if req.is_regular_plan:
            score -= 8
            red_flags.append("Distributed as Regular Plan: ~1.0% annual commission leak silently cuts post-tax real wealth.")

        depa_loss_prob = None
        if is_fno:
            depa_loss_prob = 92.9 if req.monthly_fno_capital_inr < 100_000 else 87.7
            score = min(score - 38, 18)
            red_flags.insert(
                0,
                f"SEBI DEPA FY26 Warning: {depa_loss_prob:.1f}% of retail F&O traders in this capital bracket lost money "
                f"(₹91,685 Cr aggregate FY26 loss; transaction costs consumed 35% of gross losses).",
            )

        score = max(4, min(98, int(score)))
        if is_fno or score < 35:
            verdict = "SPECULATIVE_HIGH_LOSS_RISK"
        elif score < 68 or red_flags and (gap_vs_med > 4.0 or has_assurance):
            verdict = "EXAGGERATED_CHERRY_PICKED"
        else:
            verdict = "CREDIBLE_EVIDENCE_BASED"

        expl = (
            f"Based on 3,000 block-bootstrapped trajectories of real AMFI {cat} Direct funds, "
            f"net post-tax, post-expense purchasing-power return (after {round(slab*100,1)}% marginal slab & 6.09% CPI) "
            f"is {net_real:.2f}%/yr vs. the {claimed_pct:.1f}% headline claim ({prob_achieve:.1f}% chance of hitting target)."
        )

        return FinfluencerForensicResult(
            credibility_score_0_100=score,
            verdict=verdict,
            matched_category=cat,
            claimed_nominal_cagr_pct=round(claimed_pct, 2),
            empirical_median_gross_cagr_pct=round(med_gross, 2),
            bootstrap_probability_achieving_claim_pct=round(prob_achieve, 2),
            worst_historical_1y_pct=round(worst_1y, 2),
            category_max_drawdown_pct=round(max_dd, 2),
            net_post_tax_post_ter_real_cagr_pct=round(net_real, 2),
            sebi_depa_loss_probability_pct=depa_loss_prob,
            red_flags=red_flags,
            plain_english_explanation=expl,
            return_quantiles_pct=quantiles,
        )
