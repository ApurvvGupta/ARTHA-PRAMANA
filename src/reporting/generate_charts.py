"""Generate consulting-grade analytical charts strictly aligned with the Corporate Presentation Design System."""

from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from artha_pramana.forensics import PitchForensicsEngine
from artha_pramana.models import FinfluencerPitchRequest

NAVY = "#17365D"
BLUE = "#4472C4"
CHARCOAL = "#202124"
SLATE = "#5F6368"
LIGHT_GREY = "#F2F4F7"
BORDER = "#D9DEE7"
GREEN = "#548B65"
RED = "#C65D5D"
AMBER = "#C58B36"

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
INSIGHTS_JSON = ROOT / "data" / "processed" / "empirical_research_insights.json"
BENCH_JSON = ROOT / "benchmarks" / "results" / "hero_benchmark_summary.json"
CHART_DIR = ROOT / "deliverables" / "charts"


def _setup() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Calibri", "Arial", "DejaVu Sans"],
            "axes.edgecolor": BORDER,
            "axes.linewidth": 0.8,
            "axes.facecolor": "#FFFFFF",
            "figure.facecolor": "#FFFFFF",
            "text.color": CHARCOAL,
            "axes.labelcolor": CHARCOAL,
            "xtick.color": SLATE,
            "ytick.color": SLATE,
        }
    )


def _clean(ax: plt.Axes, grid_axis: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis=grid_axis, color=BORDER, linestyle="-", linewidth=0.5, alpha=0.6)
    ax.set_axisbelow(True)


def make_chart_1_investor_paradox(ins: dict) -> Path:
    """SEBI Investor Survey 2025 + SEBI DEPA FY26 Experience & F&O Loss Paradox."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.0), dpi=300)
    fig.subplots_adjust(wspace=0.35, bottom=0.19, top=0.81)

    sebi = ins["discovery_5_sebi_depa_fy26_and_survey"]
    surv = sebi["sebi_investor_survey_2025"]
    cats1 = ["Market\nAwareness", "Rely on\nFinfluencers", "Preserve\nCapital First", "Actual Market\nParticipation"]
    vals1 = [
        surv["awareness_pct"],
        surv["finfluencer_following_pct"],
        surv["capital_preservation_priority_pct"],
        surv["participation_pct"],
    ]
    bars1 = ax1.bar(cats1, vals1, color=[NAVY, AMBER, BLUE, RED], width=0.52)
    _clean(ax1)
    ax1.set_ylim(0, 96)
    ax1.set_ylabel("Share of Surveyed Households (%)", fontsize=9.5, fontweight="bold")
    ax1.set_title("80% seek safety, yet 62% follow finfluencers (SEBI Survey)", fontsize=10.3, fontweight="bold", color=NAVY, loc="left", pad=12)
    ax1.tick_params(axis="x", labelsize=8.3)
    for b, v in zip(bars1, vals1):
        ax1.text(b.get_x() + b.get_width() / 2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")

    # Panel B: SEBI Table 24 Experience Paradox + Chart 46 Small Portfolio Loss Rate
    exp = sebi["experience_paradox_table24_fy26"]
    port_sm = sebi["equity_portfolio_vs_loss_chart46_table31"]["small_portfolio_below_1L"]
    cats2 = ["New F&O Traders\n(19.4L FY26)", "Regular Experienced\n(59.2L FY26)", "Portfolio < ₹1L\n(1,665x Churn)"]
    loss_pcts = [exp["new_traders_loss_pct"], exp["regular_traders_loss_pct"], port_sm["loss_rate_pct"]]
    avg_losses_k = [abs(exp["new_traders_avg_loss_inr"]) / 1e3, abs(exp["regular_traders_avg_loss_inr"]) / 1e3, abs(port_sm["avg_net_loss_inr"]) / 1e3]

    x = np.arange(len(cats2))
    bars2 = ax2.bar(x, loss_pcts, color=[AMBER, RED, RED], width=0.46)
    _clean(ax2)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats2, fontsize=8.2)
    ax2.set_ylim(0, 114)
    ax2.set_ylabel("Traders Incurring Net Loss (%)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Experience fails in F&O: 87.7% regular traders still lose", fontsize=10.3, fontweight="bold", color=NAVY, loc="left", pad=12)
    for b, v, lk in zip(bars2, loss_pcts, avg_losses_k):
        ax2.text(b.get_x() + b.get_width() / 2, v + 2.0, f"{v:.1f}%\n(-₹{lk:.0f}k avg)", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=CHARCOAL)

    out = CHART_DIR / "chart1_investor_paradox.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def make_chart_2_tax_and_cost_leak(ins: dict) -> Path:
    """Real AMFI Post-Tax Real Return Matrix (30% Slab vs 6.09% CPI) & Direct-vs-Regular Gap."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.1), dpi=300)
    fig.subplots_adjust(wspace=0.46, bottom=0.18, top=0.82)

    mat = ins["discovery_3_post_tax_real_return_matrix"]
    # Keep 7 cleanly ordered categories (omit Gold spike at 11.3% or keep Flexi/Large/BalAdv/Arb/Liq/FD/CorpBond)
    keep = [
        "Corporate Bond Fund (Direct)",
        "Bank FD (1–3Y Retail)",
        "Liquid Fund (Direct)",
        "Arbitrage Fund (Direct)",
        "Balanced Advantage (Direct)",
        "Large Cap / Nifty 50 (Direct)",
        "Flexi Cap (Direct)",
    ]
    sub = [next(r for r in mat if r["asset_class"] == k) for k in keep]
    names = [s["asset_class"].replace(" Fund (Direct)", "").replace(" (Direct)", "").replace(" (1–3Y Retail)", "").replace(" (1-3Y Retail)", "") for s in sub]
    vals = [s["slab_30_pct_real"] for s in sub]
    cols = [RED if v < 0 else (GREEN if "Arbitrage" in n or "Flexi" in n else BLUE) for n, v in zip(names, vals)]

    y = np.arange(len(names))
    b1 = ax1.barh(y, vals, color=cols, height=0.56)
    _clean(ax1, "x")
    ax1.axvline(0.0, color=CHARCOAL, linewidth=1.0)
    ax1.set_yticks(y)
    ax1.set_yticklabels(names, fontsize=8.6)
    ax1.set_xlim(-2.8, 7.2)
    ax1.set_xlabel("Post-Tax Real CAGR at 30% Slab after 6.09% CPI (%)", fontsize=8.8, fontweight="bold")
    ax1.set_title("Sec 50AA turns Debt/FDs real-negative; Arbitrage stays positive", fontsize=9.8, fontweight="bold", color=NAVY, loc="left", pad=12)
    for b, v in zip(b1, vals):
        xpos = v + 0.16 if v >= 0 else v - 0.16
        ha = "left" if v >= 0 else "right"
        ax1.text(xpos, b.get_y() + b.get_height() / 2, f"{v:+.2f}%", va="center", ha=ha, fontsize=8.2, fontweight="bold", color=RED if v < 0 else CHARCOAL)

    # Panel B: Real AMFI Direct vs Regular Cumulative NAV Gap
    d1 = ins["discovery_1_direct_vs_regular_leak"]
    cats_raw = d1["category_breakdown"]
    wanted = ["Mid Cap", "Small Cap", "Large Cap", "Flexi Cap", "Balanced Advantage", "Arbitrage"]
    pairs_sub = [next(c for c in cats_raw if c["sebi_category"] == w) for w in wanted]
    pairs_sub.reverse()
    pnames = [p["sebi_category"] for p in pairs_sub]
    pvals = [p["median"] for p in pairs_sub]
    y2 = np.arange(len(pnames))
    b2 = ax2.barh(y2, pvals, color=[BLUE, BLUE, NAVY, NAVY, RED, RED], height=0.54)
    _clean(ax2, "x")
    ax2.set_yticks(y2)
    ax2.set_yticklabels(pnames, fontsize=8.8)
    ax2.set_xlim(0, 15.8)
    ax2.set_xlabel("Median Cumulative NAV Premium: Direct vs Regular (%)", fontsize=8.8, fontweight="bold")
    ax2.set_title(f"Commission drag hits 10-13% across {d1['total_amfi_matched_pairs']:,} AMFI pairs", fontsize=9.8, fontweight="bold", color=NAVY, loc="left", pad=12)
    for b, v in zip(b2, pvals):
        ax2.text(v + 0.25, b.get_y() + b.get_height() / 2, f"{v:.1f}%", va="center", ha="left", fontsize=8.5, fontweight="bold")

    out = CHART_DIR / "chart2_tax_and_cost_leak.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def make_chart_3_chasing_and_overlap(ins: dict) -> Path:
    """Empirical Overlap Diworsification (Real 5Y Daily NAVs) + Bootstrap Audit of 28% Hype."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.0), dpi=300)
    fig.subplots_adjust(wspace=0.33, bottom=0.19, top=0.80)

    ov = ins["discovery_4_diworsification_audit"]
    naive = ov["naive_5_equity_bundle"]
    smart = ov["artha_pramana_diversified_bundle"]

    metrics = ["Mean Pairwise\nCorrelation (x100)", "5Y Max\nDrawdown (%)", "Worst-5% Annual\nDownside Risk (%)"]
    v_naive = [naive["mean_pairwise_correlation"] * 100.0, abs(naive["five_year_max_drawdown_pct"]), naive["cvar95_annualized_tail_pct"]]
    v_smart = [smart["mean_pairwise_correlation"] * 100.0, abs(smart["five_year_max_drawdown_pct"]), smart["cvar95_annualized_tail_pct"]]

    x = np.arange(len(metrics))
    w = 0.35
    b1 = ax1.bar(x - w / 2, v_naive, width=w, color=RED, label=f"5-Fund Equity Only ({naive['effective_bets_neff']} indep. drivers)")
    b2 = ax1.bar(x + w / 2, v_smart, width=w, color=GREEN, label=f"ARTHA-PRAMANA Multi-Asset ({smart['effective_bets_neff']} indep. drivers)")
    _clean(ax1)
    ax1.set_xticks(x)
    ax1.set_xticklabels(metrics, fontsize=8.2)
    ax1.set_ylim(0, 118)
    ax1.set_ylabel("Risk / Correlation Magnitude (%)", fontsize=9.2, fontweight="bold")
    ax1.set_title("Cross-asset diversification cuts 5Y drawdown by 46.8%", fontsize=10.2, fontweight="bold", color=NAVY, loc="left", pad=16)
    ax1.legend(loc="upper right", frameon=False, fontsize=7.6)
    for bar, is_corr in zip(b1, [True, False, False]):
        val = bar.get_height()
        lbl = f"0.{int(round(val)):02d}" if is_corr else f"{val:.1f}%"
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 2.0, lbl, ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=RED)
    for bar, is_corr in zip(b2, [True, False, False]):
        val = bar.get_height()
        lbl = f"0.{int(round(val)):02d}" if is_corr else f"{val:.1f}%"
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 2.0, lbl, ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=GREEN)

    # Panel B: 3,000-Path Historical Stress Audit of a "28% Smallcap" Finfluencer Claim
    eng = PitchForensicsEngine()
    boot = eng.audit_pitch(FinfluencerPitchRequest(pitch_text="Smallcap 28% CAGR over 3 years", claimed_horizon_years=3.0))
    qs = boot.return_quantiles_pct
    q_labels = ["P10\n(Bear)", "P25", "P50\n(Median)", "P75", "P90\n(Bull)"]
    q_vals = [qs["P10"], qs["P25"], qs["P50"], qs["P75"], qs["P90"]]
    b_q = ax2.bar(q_labels, q_vals, color=[RED, AMBER, NAVY, BLUE, BLUE], width=0.50)
    _clean(ax2)
    ax2.axhline(28.0, color=RED, linestyle="--", linewidth=1.6, label=f"28% Finfluencer Claim (Hit Prob: {boot.bootstrap_probability_achieving_claim_pct:.1f}%)")
    ax2.set_ylim(0, max(38.0, qs["P90"] + 6.0))
    ax2.set_ylabel("Simulated 3Y Gross CAGR (%)", fontsize=9.2, fontweight="bold")
    ax2.set_title("3,000-path stress audit exposes low odds of '28% Smallcap'", fontsize=10.2, fontweight="bold", color=NAVY, loc="left", pad=16)
    ax2.legend(loc="upper left", frameon=False, fontsize=8.0)
    for b, v in zip(b_q, q_vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.8, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold")

    out = CHART_DIR / "chart3_chasing_and_overlap.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def make_chart_4_benchmark_impact(bench: dict) -> Path:
    """500-Household Risk-Tier Matched Optimization Comparison."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 3.9), dpi=300)
    fig.subplots_adjust(wspace=0.33, bottom=0.23, top=0.80)

    comp = bench["comparison"]
    labels = [
        "Risk-Matched\nRetail Status Quo\n(FD + Reg Equity)",
        "Risk-Matched\nStandard Index + Debt\n(No Sec 50AA)",
        "ARTHA-PRAMANA v4\nCVaR-LP + ML Risk\n(Tax & Liquidity Fit)",
    ]
    real_cagr = [c["post_tax_real_cagr_pct"] for c in comp]
    cvars = [c["mean_cvar95_pct"] for c in comp]
    eff_gain_pct = ((comp[2]["return_to_cvar_efficiency"] / comp[1]["return_to_cvar_efficiency"]) - 1.0) * 100.0

    b1 = ax1.bar(labels, real_cagr, color=[SLATE, BLUE, GREEN], width=0.46)
    _clean(ax1)
    ax1.set_ylim(0, max(real_cagr) + 1.3)
    ax1.set_ylabel("Mean Post-Tax Real CAGR (%/yr)", fontsize=9.2, fontweight="bold")
    ax1.set_title(
        f"+{bench['real_alpha_vs_status_quo_bps']:.0f} bps/yr real gain vs Status Quo at +{eff_gain_pct:.0f}% risk-efficiency",
        fontsize=9.4,
        fontweight="bold",
        color=NAVY,
        loc="left",
        pad=12,
    )
    ax1.tick_params(axis="x", labelsize=8.0)
    notes = [f"{cv:.1f}% Tail Loss" for cv in cvars]
    for b, v, nt in zip(b1, real_cagr, notes):
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.10, f"{v:.2f}%/yr\n({nt})", ha="center", va="bottom", fontsize=7.9, fontweight="bold")

    # Panel B: Post-Tax Real Return per Unit Tail Risk & Independent Risk Drivers
    eff = [c["return_to_cvar_efficiency"] for c in comp]
    neffs = [c["mean_neff_bets"] for c in comp]
    x = np.arange(len(labels))
    w = 0.36
    b2a = ax2.bar(x - w / 2, [e * 10.0 for e in eff], width=w, color=NAVY, label="Post-Tax Return / Tail-Risk Efficiency (x10)")
    b2b = ax2.bar(x + w / 2, neffs, width=w, color=GREEN, label="Independent Risk Drivers (Breadth)")
    _clean(ax2)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8.0)
    ax2.set_ylim(0, max(max(neffs), max(eff) * 10.0) + 1.4)
    ax2.set_ylabel("Efficiency Score / Independent Drivers", fontsize=9.2, fontweight="bold")
    ax2.set_title("Highest risk-adjusted real yield & diversification (0% rule breaches)", fontsize=9.4, fontweight="bold", color=NAVY, loc="left", pad=12)
    ax2.legend(loc="upper left", frameon=False, fontsize=7.6)
    for b, e in zip(b2a, eff):
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08, f"{e:.3f}", ha="center", va="bottom", fontsize=8.1, fontweight="bold", color=NAVY)
    for b, nv in zip(b2b, neffs):
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08, f"{nv:.2f}", ha="center", va="bottom", fontsize=8.1, fontweight="bold", color=GREEN)

    out = CHART_DIR / "chart4_benchmark_impact.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    _setup()
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    ins = json.loads(INSIGHTS_JSON.read_text(encoding="utf-8"))
    bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
    for p in [
        make_chart_1_investor_paradox(ins),
        make_chart_2_tax_and_cost_leak(ins),
        make_chart_3_chasing_and_overlap(ins),
        make_chart_4_benchmark_impact(bench),
    ]:
        print("Generated:", p)


if __name__ == "__main__":
    main()
