"""Generate clean engineering block diagrams, flowcharts, and policy comparison figures."""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

NAVY = "#1B365D"
BLUE = "#2B5B9E"
TEAL = "#136F63"
GREEN = "#2E7D32"
GREEN_BG = "#F1F8F4"
GREEN_BD = "#A5D6A7"
RED = "#B71C1C"
RED_BG = "#FDF3F2"
RED_BD = "#EF9A9A"
AMBER = "#B25E09"
AMBER_BG = "#FFF8E7"
AMBER_BD = "#FFD54F"
SLATE = "#334155"
CHARCOAL = "#1E293B"
BLUE_BG = "#F0F5FB"
BLUE_BD = "#B8CCE4"
BORDER = "#94A3B8"
WHITE = "#FFFFFF"

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
OUT_DIR = ROOT / "deliverables" / "charts"


def _setup() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Calibri", "Arial", "DejaVu Sans"],
        "figure.facecolor": WHITE,
    })


def _box(ax, x, y, w, h, fc=WHITE, ec=BORDER, lw=1.2, r=0.05, zorder=2):
    p = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.0,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder,
    )
    ax.add_patch(p)
    return p


def _arrow(ax, x1, y1, x2, y2, color=SLATE, lw=1.6, style="-|>", zorder=4, ls="-"):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle=style,
        mutation_scale=12,
        linewidth=lw,
        linestyle=ls,
        color=color,
        zorder=zorder,
    )
    ax.add_patch(arr)
    return arr


def make_investor_journey_flow() -> Path:
    """Flowchart comparing current retail investing mistakes vs. ARTHA-PRAMANA workflow."""
    fig, ax = plt.subplots(figsize=(11.8, 3.25), dpi=300)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 3.55)
    ax.axis("off")

    _box(ax, 0.12, 1.92, 11.76, 1.46, fc=RED_BG, ec=RED_BD, lw=1.0, r=0.06, zorder=1)
    _box(ax, 0.12, 0.14, 11.76, 1.46, fc=GREEN_BG, ec=GREEN_BD, lw=1.0, r=0.06, zorder=1)

    ax.text(0.28, 3.17, "What Happens Today (Uninformed Retail Investing Path)", fontsize=9.2, fontweight="bold", color=RED)
    ax.text(0.28, 1.39, "Proposed Guided Path in ARTHA-PRAMANA", fontsize=9.2, fontweight="bold", color=GREEN)

    top_steps = [
        ("1. Viral Social Media Pitch", "Follows 28% Smallcap claims\nor weekly F&O income tips"),
        ("2. Nominal App Ranking", "Picks top 3Y fund; ignores\ntax rules and 6.09% CPI"),
        ("3. Hidden Fund Overlap", "Buys 5 similar equity schemes\n(0.93 average correlation)"),
        ("4. Wealth Loss", "10-13% Regular fee loss &\nRs. 1.36L avg F&O trading loss"),
    ]
    bot_steps = [
        ("1. Financial Checkup", "Maps cash, EPF, NPS and sets\n6-month emergency fund first"),
        ("2. Fund & Statement Audit", "Reads CAMS CAS PDF; checks\nDirect plans and 1Y risk bounds"),
        ("3. Constrained Planning", "Matches Arbitrage tax edge &\n<=12 day exit liquidity rules"),
        ("4. Steady Goal Growth", "+197 bps/yr extra real growth\nwith zero safety rule violations"),
    ]

    xs = [0.28, 3.20, 6.12, 9.04]
    w = 2.54
    for i, x in enumerate(xs):
        t_head, t_body = top_steps[i]
        b_head, b_body = bot_steps[i]

        _box(ax, x, 2.05, w, 0.96, fc=WHITE, ec=RED_BD if i < 3 else RED, lw=1.1 if i < 3 else 1.7, r=0.05)
        ax.text(x + 0.14, 2.79, t_head, fontsize=9.1, fontweight="bold", color=RED)
        ax.text(x + 0.14, 2.56, t_body, fontsize=8.0, color=CHARCOAL, va="top", linespacing=1.24)

        _box(ax, x, 0.27, w, 0.96, fc=WHITE, ec=GREEN_BD if i < 3 else GREEN, lw=1.1 if i < 3 else 1.7, r=0.05)
        ax.text(x + 0.14, 1.01, b_head, fontsize=9.1, fontweight="bold", color=GREEN)
        ax.text(x + 0.14, 0.78, b_body, fontsize=8.0, color=CHARCOAL, va="top", linespacing=1.24)

        if i < 3:
            _arrow(ax, x + w + 0.04, 2.53, xs[i + 1] - 0.04, 2.53, color=RED, lw=1.6)
            _arrow(ax, x + w + 0.04, 0.75, xs[i + 1] - 0.04, 0.75, color=GREEN, lw=1.6)

    _box(ax, 3.90, 1.62, 4.20, 0.26, fc=NAVY, ec=NAVY, lw=0.8, r=0.04, zorder=5)
    ax.text(6.00, 1.75, "Safety Check Before Investing (Available in 10 Languages)", fontsize=8.0, fontweight="bold", color=WHITE, ha="center", va="center", zorder=6)

    out = OUT_DIR / "diag_investor_journey_flow.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def make_architecture_flow() -> Path:
    """Clean 4-stage software engineering architecture block diagram."""
    fig, ax = plt.subplots(figsize=(12.0, 4.35), dpi=300)
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 4.7)
    ax.axis("off")

    cols = [
        {
            "x": 0.18, "w": 2.68, "hdr": "Stage 1: Data Sources", "col": NAVY, "bg": BLUE_BG,
            "cards": [
                ("AMFI Scheme Master", "14,492 live schemes in 38\nSEBI categories, 1,571 pairs"),
                ("Daily NAV History DB", "387,723 daily NAV rows in\nSQLite (5Y aligned fund data)"),
                ("SEBI & CPI Datasets", "FY26 DEPA F&O study (91 pp.)\nOct 2026 CPI rate (6.09%)"),
                ("CAS PDF Statement Reader", "PyMuPDF local decryption\nFIFO purchase-date tax split"),
            ],
        },
        {
            "x": 3.32, "w": 2.76, "hdr": "Stage 2: Tax & Risk Models", "col": BLUE, "bg": BLUE_BG,
            "cards": [
                ("Indian Tax Rules (FY26-27)", "Sec 50AA Debt vs Arbitrage\n112A Rs.1.25L, 87A, 80CCD(2)"),
                ("Walk-Forward Risk ML", "370-day purged validation\n1Y Vol R2=0.40, P90=88.9%"),
                ("Style Drift Check (RBSA)", "Flags Flexi/ELSS funds holding\nheavy Mid/Smallcap risk"),
                ("5Y Return Covariance", "Ledoit-Wolf matrix shrinkage\n& 2,000 goal path samples"),
            ],
        },
        {
            "x": 6.54, "w": 2.82, "hdr": "Stage 3: Optimization Rules", "col": TEAL, "bg": GREEN_BG,
            "cards": [
                ("CVaR Linear Optimizer", "HiGHS solver runs in 63.1 ms\nto maximize real after-tax growth"),
                ("Liquidity & Bank Limits", "6-mo emergency reserve first,\nRs.5L DICGC alert, <=12d exit"),
                ("Horizon & Overlap Control", "0% Mid/Smallcap for <=3y goals\nAt least 2.5 distinct drivers"),
                ("Inflow-Only Rebalancing", "Directs monthly SIP cashflows\nfirst to avoid exit taxes"),
            ],
        },
        {
            "x": 9.82, "w": 2.60, "hdr": "Stage 4: User Application", "col": AMBER, "bg": AMBER_BG,
            "cards": [
                ("5-Tab Web Application", "Goal Plan, Portfolio X-Ray,\n14k Screener & Client Book"),
                ("10 Indian Languages", "Hindi, Bengali, Tamil, Telugu,\nKannada + 5 more & Audio"),
                ("Tax Switch & IPS Report", "SHA-256 SEBI Reg 19 record\nExportable .CSV switch plan"),
                ("Claim Checker & Replay", "3,000-path finfluencer audit\n& 2018-2026 AMFI replay"),
            ],
        },
    ]

    for c_idx, col in enumerate(cols):
        x, w = col["x"], col["w"]
        _box(ax, x, 0.14, w, 4.42, fc=col["bg"], ec=col["col"], lw=1.2, r=0.06, zorder=1)
        _box(ax, x, 4.08, w, 0.48, fc=col["col"], ec=col["col"], lw=1.0, r=0.04, zorder=2)
        ax.text(x + w / 2, 4.32, col["hdr"], fontsize=9.3, fontweight="bold", color=WHITE, ha="center", va="center", zorder=3)

        for r_idx, (t, d) in enumerate(col["cards"]):
            cy = 3.12 - r_idx * 0.96
            _box(ax, x + 0.12, cy, w - 0.24, 0.84, fc=WHITE, ec=BORDER, lw=1.0, r=0.04, zorder=3)
            ax.text(x + 0.22, cy + 0.62, t, fontsize=8.5, fontweight="bold", color=col["col"], zorder=4)
            ax.text(x + 0.22, cy + 0.42, d, fontsize=7.6, color=CHARCOAL, va="top", linespacing=1.22, zorder=4)

        if c_idx < len(cols) - 1:
            nx = cols[c_idx + 1]["x"]
            for ay in [3.54, 2.58, 1.62, 0.66]:
                _arrow(ax, x + w + 0.03, ay, nx - 0.03, ay, color=col["col"], lw=1.5, zorder=5)

    out = OUT_DIR / "diag_architecture_flow.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def make_ecosystem_hub() -> Path:
    """Stakeholder interaction diagram connecting regulators, platforms, and families."""
    fig, ax = plt.subplots(figsize=(11.8, 4.95), dpi=300)
    ax.set_xlim(0, 12.0)
    ax.set_ylim(0, 5.15)
    ax.axis("off")

    orbit = Circle((6.0, 2.58), radius=2.12, fill=False, edgecolor="#CBD5E1", linewidth=1.4, linestyle="--", zorder=1)
    ax.add_patch(orbit)

    _box(ax, 4.52, 2.02, 2.96, 1.18, fc=NAVY, ec=NAVY, lw=1.8, r=0.08, zorder=4)
    ax.text(6.00, 2.84, "ARTHA-PRAMANA", fontsize=11.0, fontweight="bold", color=WHITE, ha="center", va="center", zorder=5)
    ax.text(6.00, 2.40, "Educational Citizen Sandbox\n+\nSEBI RIA Advisory Mode", fontsize=8.2, color="#E2E8F0", ha="center", va="center", linespacing=1.25, zorder=5)

    spokes = [
        {
            "x": 0.15, "y": 3.48, "w": 3.48, "h": 1.46, "col": BLUE, "bg": BLUE_BG,
            "title": "SEBI & NISM",
            "body": "Uses 10-language literacy tools and\nFinfluencer Claim Audit while keeping\nadvisory boundaries intact.",
            "ax1": 3.65, "ay1": 4.02, "ax2": 4.60, "ay2": 3.20,
            "lbl": "Investor Education", "lx": 4.05, "ly": 3.68,
        },
        {
            "x": 8.37, "y": 3.48, "w": 3.48, "h": 1.46, "col": AMBER, "bg": AMBER_BG,
            "title": "RBI, DICGC & Income Tax",
            "body": "Enforces Rs.5L bank deposit warnings,\ninflation adjustments, and Sec 50AA /\n112A / 80CCD(2) tax rules.",
            "ax1": 8.35, "ay1": 4.02, "ax2": 7.40, "ay2": 3.20,
            "lbl": "Tax & Bank Limits", "lx": 7.95, "ly": 3.68,
        },
        {
            "x": 0.15, "y": 1.88, "w": 3.16, "h": 1.38, "col": TEAL, "bg": GREEN_BG,
            "title": "AMFI, AMCs & Depositories",
            "body": "Reads 14,492 live AMFI schemes, checks\n<=12d exit limits, and parses CDSL/\nNSDL CAS PDF statements locally.",
            "ax1": 3.33, "ay1": 2.60, "ax2": 4.50, "ay2": 2.60,
            "lbl": "AMFI & CAS PDF", "lx": 3.92, "ly": 2.79,
        },
        {
            "x": 8.69, "y": 1.88, "w": 3.16, "h": 1.38, "col": RED, "bg": RED_BG,
            "title": "SEBI RIAs & Brokers",
            "body": "Saves manual spreadsheet work with\n1-click X-Ray, SHA-256 IPS exports,\nand pre-trade F&O risk alerts.",
            "ax1": 8.67, "ay1": 2.60, "ax2": 7.50, "ay2": 2.60,
            "lbl": "RIA & F&O Alerts", "lx": 8.08, "ly": 2.79,
        },
        {
            "x": 3.25, "y": 0.14, "w": 5.50, "h": 1.28, "col": GREEN, "bg": GREEN_BG,
            "title": "Retail Investors & Families Across India",
            "body": "Simple language in 10 regional languages with audio support,\n6-month emergency savings lock, and Direct-plan switch guidance.",
            "ax1": 6.00, "ay1": 1.44, "ax2": 6.00, "ay2": 2.00,
            "lbl": "10-Language Access", "lx": 7.20, "ly": 1.71,
        },
    ]

    for s in spokes:
        _box(ax, s["x"], s["y"], s["w"], s["h"], fc=s["bg"], ec=s["col"], lw=1.2, r=0.06, zorder=2)
        _box(ax, s["x"], s["y"] + s["h"] - 0.34, s["w"], 0.34, fc=s["col"], ec=s["col"], lw=0.8, r=0.04, zorder=3)
        ax.text(s["x"] + 0.14, s["y"] + s["h"] - 0.17, s["title"], fontsize=8.9, fontweight="bold", color=WHITE, va="center", zorder=4)
        ax.text(s["x"] + 0.14, s["y"] + s["h"] - 0.44, s["body"], fontsize=8.0, color=CHARCOAL, va="top", linespacing=1.24, zorder=4)
        _arrow(ax, s["ax1"], s["ay1"], s["ax2"], s["ay2"], color=s["col"], lw=1.6, style="<->", zorder=5)
        ax.text(s["lx"], s["ly"], s["lbl"], fontsize=7.5, fontweight="bold", color=s["col"], ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.18", fc=WHITE, ec=s["col"], lw=0.6), zorder=6)

    out = OUT_DIR / "diag_ecosystem_hub.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def make_pos_policy_wireframe() -> Path:
    """Before/after app purchase UI comparison illustrating proposed SEBI disclosure changes."""
    fig, ax = plt.subplots(figsize=(11.8, 3.45), dpi=300)
    ax.set_xlim(0, 12.0)
    ax.set_ylim(0, 3.65)
    ax.axis("off")

    _box(ax, 0.20, 0.15, 5.20, 3.35, fc=RED_BG, ec=RED_BD, lw=1.2, r=0.06, zorder=1)
    _box(ax, 0.20, 3.05, 5.20, 0.45, fc=RED, ec=RED, lw=1.0, r=0.04, zorder=2)
    ax.text(2.80, 3.27, "Current Mutual Fund / Broker App Screen", fontsize=9.2, fontweight="bold", color=WHITE, ha="center", va="center", zorder=3)

    _box(ax, 0.44, 1.55, 4.72, 1.32, fc=WHITE, ec=BORDER, lw=1.0, r=0.05, zorder=2)
    ax.text(0.64, 2.60, "Popular Small Cap Regular Fund (5-Star)", fontsize=9.4, fontweight="bold", color=CHARCOAL)
    ax.text(0.64, 2.15, "+28.4% 3-Year Return", fontsize=15.0, fontweight="bold", color=GREEN)
    ax.text(0.64, 1.72, "Instant Buy button; hides Regular 1.1% fee & -31.5% worst 1Y fall", fontsize=7.7, color=SLATE)

    _box(ax, 0.44, 0.34, 4.72, 1.04, fc="#FEE2E2", ec=RED_BD, lw=1.0, r=0.05, zorder=2)
    ax.text(0.64, 1.14, "Generic Derivatives Popup (Mostly Ignored)", fontsize=8.7, fontweight="bold", color=RED)
    ax.text(0.64, 0.88, "Shows static '9 out of 10 lose' banner in small text.\nDoes not warn small <Rs.1L accounts about 10Y SIP loss.", fontsize=7.7, color=CHARCOAL, va="top", linespacing=1.22)

    _arrow(ax, 5.52, 1.82, 6.48, 1.82, color=NAVY, lw=2.2, zorder=5)
    _box(ax, 5.52, 2.02, 0.96, 0.56, fc=NAVY, ec=NAVY, lw=0.8, r=0.04, zorder=5)
    ax.text(6.00, 2.30, "Proposed\nPolicy\nChange", fontsize=7.5, fontweight="bold", color=WHITE, ha="center", va="center", linespacing=1.15, zorder=6)

    _box(ax, 6.60, 0.15, 5.20, 3.35, fc=GREEN_BG, ec=GREEN_BD, lw=1.2, r=0.06, zorder=1)
    _box(ax, 6.60, 3.05, 5.20, 0.45, fc=GREEN, ec=GREEN, lw=1.0, r=0.04, zorder=2)
    ax.text(9.20, 3.27, "Proposed Disclosure at Point of Purchase", fontsize=9.2, fontweight="bold", color=WHITE, ha="center", va="center", zorder=3)

    _box(ax, 6.84, 1.55, 4.72, 1.32, fc=WHITE, ec=GREEN_BD, lw=1.0, r=0.05, zorder=2)
    ax.text(7.04, 2.60, "Reform 1 & 4: Net Real Return and Exit Time Tag", fontsize=8.6, fontweight="bold", color=NAVY)
    ax.text(7.04, 2.18, "Median +15.3%  vs.  Net Real +7.7%/yr", fontsize=12.4, fontweight="bold", color=BLUE)
    ax.text(7.04, 1.72, "Worst 1Y Fall: -31.5%   |   50% Exit Time: 19 Days (Stress JSON)", fontsize=7.9, fontweight="bold", color=RED)

    _box(ax, 6.84, 0.34, 4.72, 1.04, fc=AMBER_BG, ec=AMBER_BD, lw=1.0, r=0.05, zorder=2)
    ax.text(7.04, 1.14, "Reform 2 & 3: Account-Specific F&O Warning", fontsize=8.6, fontweight="bold", color=AMBER)
    ax.text(7.04, 0.88, "Shown for <Rs.1L accounts (>20x churn): '92.9% traders lose money.\nInvesting Rs.15k/mo in SIPs builds Rs.38.0L over 10 years.'", fontsize=7.7, color=CHARCOAL, va="top", linespacing=1.22)

    out = OUT_DIR / "diag_pos_policy_wireframe.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    _setup()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for fn in (
        make_investor_journey_flow,
        make_architecture_flow,
        make_ecosystem_hub,
        make_pos_policy_wireframe,
    ):
        p = fn()
        print("Generated:", p)


if __name__ == "__main__":
    main()
