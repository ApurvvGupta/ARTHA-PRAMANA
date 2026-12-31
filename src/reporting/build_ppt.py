"""Build the 12-slide NISM Ideathon 2026 Student Presentation for ARTHA-PRAMANA."""

from __future__ import annotations

import json
import os
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_BG_TINT = RGBColor(0xF5, 0xF7, 0xFA)
C_NAVY = RGBColor(0x1B, 0x36, 0x5D)
C_BLUE = RGBColor(0x2B, 0x5B, 0x9E)
C_GREEN = RGBColor(0x2E, 0x7D, 0x32)
C_RED = RGBColor(0xB7, 0x1C, 0x1C)
C_CHARCOAL = RGBColor(0x1F, 0x29, 0x37)
C_SLATE = RGBColor(0x4B, 0x55, 0x63)
C_BORDER = RGBColor(0xCB, 0xD5, 0xE1)
C_ALT_ROW = RGBColor(0xF1, 0xF5, 0xF9)

FONT = "Calibri"

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
CHART_DIR = ROOT / "deliverables" / "charts"
SHOT_DIR = ROOT / "deliverables" / "screenshots"
INSIGHTS_JSON = ROOT / "data" / "processed" / "empirical_research_insights.json"
BENCH_JSON = ROOT / "benchmarks" / "results" / "hero_benchmark_summary.json"
SUBMISSION_CFG = ROOT / "deliverables" / "submission_config.json"
OUT_PPTX = ROOT / "deliverables" / "NISM_Ideathon_2026_ARTHA_PRAMANA_Deck.pptx"


def _load_meta() -> dict:
    meta = {
        "institute": "Rajiv Gandhi Institute of Petroleum Technology, Bengaluru",
        "members": [
            ("Apurv Gupta", "Mathematics and Computing"),
            ("Aditya Kumar Mishra", "Computer Science and Engineering"),
            ("Vanshika Somvanshi", "Electronics Engineering"),
        ],
        "repo_url": "https://github.com/ApurvvGupta/ARTHA-PRAMANA",
        "live_url": os.environ.get("ARTHA_PRAMANA_LIVE_URL", "").strip(),
        "qr_path": "",
    }
    if SUBMISSION_CFG.exists():
        try:
            raw = json.loads(SUBMISSION_CFG.read_text(encoding="utf-8"))
            if raw.get("live_url"):
                meta["live_url"] = str(raw["live_url"]).strip()
            if raw.get("qr_path"):
                meta["qr_path"] = str(raw["qr_path"]).strip()
        except Exception:
            pass
    return meta


def _new_prs() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    prs.core_properties.title = "ARTHA-PRAMANA: Evidence-Based Mutual Fund Goal Planning and Mis-Selling Prevention for Retail Investors"
    prs.core_properties.author = "Apurv Gupta, Aditya Kumar Mishra, Vanshika Somvanshi"
    prs.core_properties.subject = "NISM Ideathon 2026 | Rajiv Gandhi Institute of Petroleum Technology, Bengaluru"
    prs.core_properties.comments = ""
    return prs


def _slide(prs: Presentation, bg: RGBColor = C_WHITE):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    fill = s.background.fill
    fill.solid()
    fill.fore_color.rgb = bg
    return s


def _rect(s, x, y, w, h, fill=None, line=None, lw=0.75):
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if line is not None:
        sh.line.color.rgb = line
        sh.line.width = Pt(lw)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def _tb(
    s, x, y, w, h, text="", sz=13.5, bold=False, italic=False, color=C_CHARCOAL,
    align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, ls=1.18, link_url="",
):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = ls
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(sz)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    if link_url:
        r.hyperlink.address = link_url
    return box


def _bullets(s, x, y, w, h, items, sz=13.0, space_after=7, ls=1.18):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, text in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = ls
        p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = f"•  {text}"
        r.font.name = FONT
        r.font.size = Pt(sz)
        r.font.color.rgb = C_CHARCOAL
    return box


def _style_table(table, col_widths, sz=11.2, header_bg=C_NAVY):
    for i, w in enumerate(col_widths):
        table.columns[i].width = Inches(w)
    for r_i, row in enumerate(table.rows):
        for c_i, cell in enumerate(row.cells):
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.05)
            cell.margin_bottom = Inches(0.05)
            fill = cell.fill
            fill.solid()
            fill.fore_color.rgb = header_bg if r_i == 0 else (C_WHITE if r_i % 2 == 1 else C_ALT_ROW)
            for p in cell.text_frame.paragraphs:
                p.line_spacing = 1.12
                for r in p.runs:
                    r.font.name = FONT
                    r.font.size = Pt(sz + 0.5 if r_i == 0 else sz)
                    r.font.bold = (r_i == 0)
                    r.font.color.rgb = C_WHITE if r_i == 0 else C_CHARCOAL


def _pic_fit(s, path: Path, x: float, y: float, max_w: float, max_h: float, center_x: bool = True, border: bool = False):
    with Image.open(path) as im:
        px_w, px_h = im.size
    aspect = px_w / max(px_h, 1)
    w = max_w
    h = w / aspect
    if h > max_h:
        h = max_h
        w = h * aspect
    px = x + (max_w - w) / 2.0 if center_x else x
    if border:
        _rect(s, px - 0.02, y - 0.02, w + 0.04, h + 0.04, fill=C_WHITE, line=C_BORDER, lw=1.0)
    s.shapes.add_picture(str(path), Inches(px), Inches(y), width=Inches(w), height=Inches(h))
    return px, y, w, h


def _figure(s, path: Path, x: float, y: float, w: float, caption: str, max_h: float = 4.9):
    px, py, fw, fh = _pic_fit(s, path, x, y, w, max_h, center_x=False, border=True)
    _tb(s, px, py + fh + 0.06, fw, 0.36, caption, sz=9.8, italic=True, color=C_SLATE, align=PP_ALIGN.CENTER)
    return fh + 0.42


def _header_footer(s, title: str, subtitle: str, slide_num: int, total: int, source: str) -> None:
    _rect(s, 0.0, 0.0, 13.333, 0.92, fill=C_BG_TINT)
    _rect(s, 0.0, 0.92, 13.333, 0.03, fill=C_NAVY)
    _tb(s, 0.55, 0.14, 12.20, 0.42, title, sz=22, bold=True, color=C_NAVY)
    _tb(s, 0.55, 0.57, 12.20, 0.28, subtitle, sz=11.5, color=C_SLATE)

    _rect(s, 0.55, 7.06, 12.23, 0.012, fill=C_BORDER)
    _tb(s, 0.55, 7.11, 10.2, 0.26, source, sz=9.0, color=C_SLATE)
    _tb(s, 10.8, 7.11, 1.98, 0.26, f"Slide {slide_num} of {total}", sz=9.5, bold=True, color=C_NAVY, align=PP_ALIGN.RIGHT)


def _build_slide_01_title(prs: Presentation, ins: dict, meta: dict) -> None:
    ds = ins["dataset_scale"]
    s = _slide(prs, C_WHITE)
    _rect(s, 0.0, 0.0, 13.333, 0.22, fill=C_NAVY)
    _rect(s, 0.0, 0.22, 0.16, 7.28, fill=C_NAVY)

    _tb(s, 0.65, 0.48, 8.2, 0.30, "National Institute of Securities Markets (NISM) - Ideathon 2026", sz=13.5, bold=True, color=C_BLUE)
    _tb(
        s, 0.65, 0.90, 7.65, 1.42,
        "ARTHA-PRAMANA\nEvidence-Based Mutual Fund Goal Planning and Mis-Selling Prevention for Retail Investors",
        sz=24.5, bold=True, color=C_NAVY, ls=1.14,
    )
    _tb(
        s, 0.65, 2.42, 7.55, 0.72,
        "Helping families move away from finfluencer hype, F&O losses, and hidden Regular-plan fees using live AMFI fund data and Indian income tax rules (Themes 1, 2 and 4).",
        sz=13.5, color=C_CHARCOAL, ls=1.24,
    )

    # Clean Student Team Table
    _tb(s, 0.65, 3.24, 7.55, 0.26, f"Submitted by Students of {meta['institute']}", sz=12.0, bold=True, color=C_NAVY)
    tbl = s.shapes.add_table(4, 2, Inches(0.65), Inches(3.56), Inches(7.55), Inches(1.52)).table
    tbl.cell(0, 0).text = "Student Name"
    tbl.cell(0, 1).text = "Branch"
    for r_i, (nm, br) in enumerate(meta["members"], start=1):
        tbl.cell(r_i, 0).text = nm
        tbl.cell(r_i, 1).text = br
    _style_table(tbl, [3.10, 4.45], sz=11.5)

    # Live URL / Project Link Box
    live_url = meta["live_url"]
    has_live = live_url.startswith("http") and "127.0.0.1" not in live_url
    link_target = live_url if has_live else meta["repo_url"]
    _rect(s, 0.65, 5.22, 7.55, 1.12, fill=C_BG_TINT, line=C_BORDER, lw=1.0)
    _tb(s, 0.80, 5.30, 1.45, 0.24, "Live Web App:", sz=10.8, bold=True, color=C_NAVY)
    _tb(s, 2.25, 5.30, 5.85, 0.24, link_target, sz=10.8, bold=True, color=C_BLUE, link_url=link_target)
    _tb(s, 0.80, 5.58, 1.45, 0.24, "GitHub Repo:", sz=10.8, bold=True, color=C_NAVY)
    _tb(s, 2.25, 5.58, 5.85, 0.24, meta["repo_url"], sz=10.8, bold=True, color=C_BLUE, link_url=meta["repo_url"])
    _tb(s, 0.80, 5.92, 7.25, 0.26, f"Dataset: {ds['amfi_live_schemes_parsed']:,} AMFI Schemes | {ds['deep_daily_nav_rows']:,} Daily NAVs | SEBI DEPA FY26 Study", sz=9.8, color=C_SLATE)

    # Right Side: Real Working Application Screenshot
    _figure(s, SHOT_DIR / "ui_goals.png", 8.55, 0.98, 4.35, "Fig 1: ARTHA-PRAMANA Goal Planner Web App", max_h=3.6)

    # Right Bottom Summary Note
    _rect(s, 8.55, 4.22, 4.35, 2.02, fill=C_BG_TINT, line=C_BORDER, lw=1.0)
    _tb(s, 8.70, 4.32, 4.05, 0.24, "What Makes It Practical", sz=11.5, bold=True, color=C_NAVY)
    _bullets(s, 8.68, 4.62, 4.08, 1.54, [
        "Plans around post-tax real goals, not raw 3Y CAGR",
        "Reads encrypted CAMS/KFintech CAS PDF statements",
        "Checks viral 28% claims across 3,000 real paths",
        "Supports 10 Indian languages with audio read-aloud",
    ], sz=10.6, space_after=4, ls=1.15)

    _tb(s, 0.65, 7.06, 12.1, 0.28, "NISM Ideathon 2026 | Rajiv Gandhi Institute of Petroleum Technology, Bengaluru | Slide 1 of 12", sz=9.5, color=C_SLATE)


def _build_slide_02_case_study(prs: Presentation) -> None:
    s = _slide(prs)
    _header_footer(
        s,
        "1. Case Study Overview: Why Indian Retail Investors Lose Money",
        "SEBI Investor Survey 2025 & DEPA FY26 Derivatives Study (Themes 1 & 2)",
        2, 12,
        "Sources: SEBI Investor Survey 2025 (90,000+ households); SEBI DEPA Study on Equity Derivatives (Aug 2026, FY25-FY26).",
    )

    _pic_fit(s, CHART_DIR / "chart1_investor_paradox.png", 0.55, 1.25, 12.23, 3.30, border=True)

    _tb(s, 0.55, 4.72, 12.23, 0.26, "Key Observations from the Case Study", sz=13.5, bold=True, color=C_NAVY)
    _bullets(s, 0.55, 5.04, 5.90, 1.85, [
        "Awareness vs. Participation Gap: 63% of families know markets and 80% want capital safety, yet only 9.5% actually invest (6% rural vs. 15% urban).",
        "Heavy Finfluencer Dependence: 62% of retail investors follow finfluencers on social media instead of structured goal planning.",
    ], sz=12.0, space_after=7)
    _bullets(s, 6.75, 5.04, 6.00, 1.85, [
        "Derivatives Losses & Churn: In FY26, 87.7% of regular F&O traders lost money (Rs. 91,685 Cr net retail loss); 78% hold under Rs. 1 lakh equity.",
        "Silent Erosion in Safe FDs: Conservative savers in bank FDs at 6.4% lose -1.59% per year after 30%-slab tax and 6.09% CPI inflation.",
    ], sz=12.0, space_after=7)


def _build_slide_03_lacunae(prs: Presentation, ins: dict) -> None:
    d1 = ins["discovery_1_direct_vs_regular_leak"]
    s = _slide(prs)
    _header_footer(
        s,
        "2. Lacunae Identified Across 14,492 AMFI Mutual Fund Schemes",
        "Why current investing apps and advice lead families into tax, fee, and overlap losses",
        3, 12,
        f"Data checked: {d1['total_amfi_matched_pairs']:,} matched Direct/Regular AMFI twins; 387,723 daily NAVs; Oct 2026 CPI (6.09%).",
    )

    _pic_fit(s, CHART_DIR / "diag_investor_journey_flow.png", 0.55, 1.12, 12.23, 3.05)

    _pic_fit(s, CHART_DIR / "chart2_tax_and_cost_leak.png", 0.55, 4.30, 7.35, 2.55, center_x=False, border=True)

    _tb(s, 8.15, 4.30, 4.63, 0.26, "Three Major Gaps Found in Market Data", sz=13.0, bold=True, color=C_NAVY)
    _bullets(s, 8.15, 4.62, 4.63, 2.25, [
        "No Tax & Inflation Adjustment: Apps highlight gross returns while debt funds and FDs give negative real returns under Sec 50AA (Arbitrage Direct saves +132.5 bps/yr).",
        f"Hidden Regular Plan Fees: Across {d1['total_amfi_matched_pairs']:,} fund pairs, regular plans trail Direct plans by 10-13% (Rs. {int(round(d1['fifteen_year_sip_15k_drag_inr']/1000)):,}k on a Rs. 15k 15Y SIP).",
        "False Diversification & Style Drift: Buying 5 popular equity funds often produces 0.93 correlation, and several Flexi/ELSS funds carry 54-100% Mid/Smallcap risk.",
    ], sz=11.0, space_after=6, ls=1.15)


def _build_slide_04_idea_statement(prs: Presentation, ins: dict, bench: dict, meta: dict) -> None:
    ds = ins["dataset_scale"]
    s = _slide(prs)
    _header_footer(
        s,
        "3. Idea Statement: ARTHA-PRAMANA Goal & Portfolio Platform",
        "Shifting Indian households from return chasing to tax-aware, goal-based investing",
        4, 12,
        "Built for both first-time families (simple 10-language Citizen mode) and SEBI Registered Investment Advisers.",
    )

    _rect(s, 0.55, 1.16, 4.60, 1.35, fill=C_BG_TINT, line=C_NAVY, lw=1.0)
    _tb(s, 0.70, 1.24, 4.30, 0.24, "Core Idea Statement", sz=12.5, bold=True, color=C_NAVY)
    _tb(
        s, 0.70, 1.50, 4.30, 0.92,
        "Build a practical planning and portfolio audit tool that computes post-tax real goal allocations across mutual funds, EPF, and NPS, checks existing CAS PDFs for fee and overlap issues, and audits viral return claims against actual history.",
        sz=11.4, color=C_CHARCOAL, ls=1.18,
    )

    _tb(s, 0.55, 2.70, 4.60, 0.26, "Three Integrated Modules", sz=12.8, bold=True, color=C_NAVY)
    _bullets(s, 0.55, 3.00, 4.60, 3.80, [
        "Module 1 - Constrained Goal Planner: Maps MF, EPF/PPF, and 14% Employer NPS tax benefits (Sec 80CCD(2)), fills a 6-month emergency fund first, and keeps <3-year goals out of risky equity.",
        "Module 2 - CAS PDF X-Ray & Tax Switcher: Decrypts password-locked CAMS/KFintech PDF statements locally, tracks FIFO lot tax dates, spots overlapping funds, and creates a Direct-plan switch CSV.",
        f"Module 3 - Claim Checker & 14k Screener: Searches {ds['amfi_live_schemes_parsed']:,} AMFI schemes, replays 2018-2026 AMFI data, and improves 500-household real returns by +{bench['real_alpha_vs_status_quo_bps']:.0f} bps/yr.",
    ], sz=11.4, space_after=8, ls=1.18)

    _figure(s, SHOT_DIR / "ui_goals.png", 5.38, 1.16, 7.40, "Fig 2: Live Goal Wealth Plan tab showing DICGC Rs. 5L FD alert, 80CCD(2) tax savings, and goal odds", max_h=4.9)


def _build_slide_05_framework(prs: Presentation) -> None:
    s = _slide(prs)
    _header_footer(
        s,
        "4. Proposed Solution: System Architecture & Safety Rules",
        "Four-stage processing pipeline connecting public AMFI data to tax- and risk-checked plans",
        5, 12,
        "Implementation: Python + FastAPI + SciPy HiGHS Linear Optimizer + SQLite + PyMuPDF + scikit-learn.",
    )

    _pic_fit(s, CHART_DIR / "diag_architecture_flow.png", 0.55, 1.12, 12.23, 4.18)

    _tb(s, 0.55, 5.40, 12.23, 0.24, "Sample Multi-Goal Allocation Output (30% Tax Bracket Household)", sz=11.8, bold=True, color=C_NAVY)
    tbl = s.shapes.add_table(4, 4, Inches(0.55), Inches(5.68), Inches(12.23), Inches(1.24)).table
    rows = [
        ("Financial Goal", "Horizon & Inflation", "Asset Allocation Solved by Optimizer", "Expected Post-Tax Growth & Safety"),
        ("Home Downpayment", "3.0 Years (6% CPI)", "52% Arbitrage + 20% Bal. Adv. + 18% Flexi + 10% Gold", "8.20% post-tax nominal | 0% Mid/Smallcap"),
        ("Child Higher Education", "10.0 Years (8% CPI)", "72% Equity Mix + 22% Arbitrage + 6% Gold", "11.44% post-tax nominal | 3.01 indep. drivers"),
        ("Retirement Corpus", "20.0 Years (6% CPI)", "85% Diversified Equity + 10% Arb + 5% Gold", "11.64% post-tax nominal | 3.37 indep. drivers"),
    ]
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            tbl.cell(r_i, c_i).text = val
    _style_table(tbl, [2.15, 2.00, 4.65, 3.43], sz=10.5)


def _build_slide_06_resources(prs: Presentation, ins: dict, bench: dict, meta: dict) -> None:
    ds = ins["dataset_scale"]
    s = _slide(prs)
    _header_footer(
        s,
        "5. Proposed Solution: Resources Required & X-Ray Proof",
        "Software, hardware, and team resources needed without paid data subscriptions",
        6, 12,
        f"Verified locally: 500 households solved in {bench['total_runtime_sec']:.1f}s ({bench['mean_solve_latency_ms']:.1f} ms/plan); 8/8 automated tests pass.",
    )

    _tb(s, 0.55, 1.14, 5.45, 0.26, "Resource Breakdown (Zero Paid Data Feeds)", sz=13.0, bold=True, color=C_NAVY)
    tbl = s.shapes.add_table(4, 2, Inches(0.55), Inches(1.46), Inches(5.45), Inches(4.50)).table
    rows = [
        ("Category", "Requirements & Specifications"),
        ("Software Stack", f"Python 3.12, FastAPI (21 endpoints), SciPy HiGHS optimizer, scikit-learn risk models, PyMuPDF for CAMS CAS PDFs, and public AMFI feeds ({ds['amfi_live_schemes_parsed']:,} schemes, {ds['deep_daily_nav_rows']:,} NAV rows)."),
        ("Hardware & Cloud", "Standard 4-vCPU / 8 GB RAM cloud container (Docker / Render / Hugging Face) with SQLite or PostgreSQL storage; runs without expensive market terminals (~Rs. 12-18 Cr/yr national SaaS estimate)."),
        ("Human Resources", "Engineering team (backend quant logic, web frontend, database) paired with SEBI RIA / CFP review and quarterly Finance Act tax rule updates for SEBI Reg 19 audit records."),
    ]
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            tbl.cell(r_i, c_i).text = val
    _style_table(tbl, [1.55, 3.90], sz=11.0)

    _tb(s, 0.55, 6.12, 5.45, 0.72, "Open-source dependencies keep deployment light (~34 MB total AMFI dataset) and allow quick hosting on standard cloud servers.", sz=10.8, italic=True, color=C_SLATE)

    _figure(s, SHOT_DIR / "ui_xray.png", 6.25, 1.18, 6.53, "Fig 3: Live Portfolio X-Ray detecting 0.99 scheme overlap and Rs. 37,220/yr fee loss", max_h=5.2)


def _build_slide_07_stakeholders(prs: Presentation) -> None:
    s = _slide(prs)
    _header_footer(
        s,
        "6. Proposed Solution: Stakeholders & Regulators Involved",
        "How SEBI, NISM, RBI/Govt, AMFI, advisors, and households interact with the platform",
        7, 12,
        "Aligned with SEBI Investment Advisers Regulations, AMFI Stress Test disclosures, and Income Tax rules.",
    )

    _pic_fit(s, CHART_DIR / "diag_ecosystem_hub.png", 0.55, 1.14, 12.23, 4.70)

    _tb(s, 0.55, 5.92, 12.23, 0.24, "Practical Value for Each Participant", sz=11.8, bold=True, color=C_NAVY)
    _bullets(s, 0.55, 6.18, 6.00, 0.80, [
        "SEBI, NISM & Regulators: Ready-to-use literacy labs in 10 languages plus DICGC Rs. 5L bank alerts and automated Sec 50AA/112A tax rules.",
        "AMFI, Depositories & Brokers: Reduces panic redemptions in Smallcaps via <=12-day liquidity caps and pre-trade F&O nudges.",
    ], sz=10.4, space_after=3, ls=1.14)
    _bullets(s, 6.75, 6.18, 6.00, 0.80, [
        "SEBI RIAs: Cuts manual Excel portfolio audit hours with instant encrypted CAS PDF FIFO lot parsing and CSV switch generation.",
        "Retail Investors: Gives clear visual explanations and helps savers avoid commission drag and high-risk options traps.",
    ], sz=10.4, space_after=3, ls=1.14)


def _build_slide_08_regulatory_perspective(prs: Presentation, meta: dict) -> None:
    s = _slide(prs)
    _header_footer(
        s,
        "7. Regulatory Perspective: Existing Framework & Constraints",
        "Why existing SEBI disclosures and tax rules still break down on retail investing apps",
        8, 12,
        "References: SEBI IA Regs 2013; SEBI MF Riskometer & Stress Test Circulars; Finance Act Sec 50AA & 112A; DPDP Act 2023.",
    )

    _tb(s, 0.55, 1.14, 7.20, 0.26, "Current Rules vs. Ground-Level App Constraints", sz=12.8, bold=True, color=C_NAVY)
    tbl = s.shapes.add_table(5, 2, Inches(0.55), Inches(1.44), Inches(7.20), Inches(4.30)).table
    rows = [
        ("Existing Rule / Framework", "Limitation in Current Practice"),
        ("SEBI Riskometer & PRC", "Rates each scheme individually, missing 0.93 portfolio overlap and Smallcap style drift inside Flexi/ELSS funds."),
        ("AMFI Liquidity Stress Test", "Publishes 25%/50% exit days in AMC PDFs, but retail apps never block illiquid Smallcap SIPs for short 2-3Y goals."),
        ("SEBI IA & Finfluencer Norms", "Static '9 out of 10 traders lose' popups are easily dismissed because they ignore individual capital (<Rs. 1L) risk."),
        ("Sec 50AA & Sec 112A Rules", "Platforms still headline gross 3Y CAGR without showing Regular fees, 31.2% slab tax impact, or 6.09% CPI erosion."),
    ]
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            tbl.cell(r_i, c_i).text = val
    _style_table(tbl, [2.35, 4.85], sz=10.8)

    _rect(s, 0.55, 5.90, 7.20, 0.96, fill=C_BG_TINT, line=C_GREEN, lw=1.0)
    _tb(s, 0.70, 5.98, 6.90, 0.22, "How ARTHA-PRAMANA Respects SEBI IA Boundaries", sz=11.0, bold=True, color=C_GREEN)
    _tb(
        s, 0.70, 6.22, 6.90, 0.58,
        "In Citizen Mode, users only get educational asset-category weights and risk literacy in 10 languages. Specific scheme switch CSVs and SEBI Reg 19 SHA-256 IPS reports unlock inside licensed Advisor Mode.",
        sz=10.6, color=C_CHARCOAL, ls=1.18,
    )

    _figure(s, SHOT_DIR / "ui_hindi_citizen.png", 8.00, 1.18, 4.78, "Fig 4: Hindi Citizen Mode with plain text & voice summary", max_h=3.6)
    _bullets(s, 8.00, 4.65, 4.78, 2.20, [
        "Translates planning outputs into 10 Indian languages: Hindi, Bengali, Tamil, Telugu, Kannada, Marathi, Gujarati, Malayalam, Punjabi, and English.",
        "Built-in browser audio playback helps Tier-2/3 investors understand plans without technical jargon.",
    ], sz=11.0, space_after=6, ls=1.18)


def _build_slide_09_policy_changes(prs: Presentation) -> None:
    s = _slide(prs)
    _header_footer(
        s,
        "8. Suggested Regulatory & Policy Changes",
        "Four practical app disclosure reforms aligned with SEBI Act Sec 11 and AMFI guidelines",
        9, 12,
        "Designed to work alongside existing SEBI circulars, AMFI guidelines, and CDSL/NSDL CAS formats.",
    )

    _pic_fit(s, CHART_DIR / "diag_pos_policy_wireframe.png", 0.55, 1.12, 12.23, 3.45)

    _tb(s, 0.55, 4.72, 12.23, 0.26, "Summary of Proposed Policy Interventions", sz=12.8, bold=True, color=C_NAVY)
    tbl = s.shapes.add_table(5, 3, Inches(0.55), Inches(5.02), Inches(12.23), Inches(1.88)).table
    rows = [
        ("Proposed Policy Change", "Responsible Body", "How It Protects Investors at Point of Decision"),
        ("1. Net Real Return & Worst-1Y Tag", "SEBI & AMFI", "Show Net Post-TER & Post-Tax Real CAGR plus Worst 1Y Drop beside any trailing 1Y/3Y CAGR highlight."),
        ("2. Category-Only Sandbox Rule", "SEBI (RIA Framework)", "Allow public educational calculators to output category weights safely while keeping scheme selection RIA-licensed."),
        ("3. Personalized F&O Capital Alert", "SEBI & Exchanges (NSE/BSE)", "Show <Rs. 1L accounts exceeding 20x churn their personalized 10-year SIP opportunity cost before placing orders."),
        ("4. Standard Liquidity & Overlap JSON", "AMFI & CDSL/NSDL", "Publish monthly AMFI exit-liquidity days and top-10 holding overlap vectors in clean JSON for investor tools."),
    ]
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            tbl.cell(r_i, c_i).text = val
    _style_table(tbl, [3.10, 2.35, 6.78], sz=10.4)


def _build_slide_10_risk_mitigation(prs: Presentation, ins: dict, meta: dict) -> None:
    d2 = ins["discovery_2_performance_chasing_backtest"]
    d4 = ins["discovery_4_diworsification_audit"]
    s = _slide(prs)
    _header_footer(
        s,
        "9. Probability of Risk Mitigation & Mis-Selling Reduction",
        "Empirical drawdown reduction (46.8%) and historical pitch stress testing across 3,000 paths",
        10, 12,
        f"Sources: Real 5Y AMFI NAV histories; {d2['rebalance_windows_evaluated']} quarterly walk-forward tests (N={d2['equity_funds_tested']}); 3,000 bootstrap paths.",
    )

    _pic_fit(s, CHART_DIR / "chart3_chasing_and_overlap.png", 0.55, 1.18, 7.15, 2.85, center_x=False, border=True)

    _tb(s, 0.55, 4.18, 7.15, 0.26, "Measured Risk Mitigation & Scam Reduction Basis", sz=12.8, bold=True, color=C_NAVY)
    _bullets(s, 0.55, 4.48, 7.15, 2.40, [
        f"46.8% Lower 5-Year Max Drawdown: Moving from 5 overlapping equity funds (0.93 correlation) to a multi-asset allocation reduces worst-5% tail loss by {d4['tail_cvar_reduction_pct']:.1f}%.",
        "88.6% Mis-Selling Exposure Rate: Testing a viral '28% Smallcap CAGR over 3 years' claim against 3,000 real AMFI Smallcap sequences shows just 11.4% hit probability and a -31.5% worst 1Y drop.",
        f"Stop Return-Chasing Churn: Across 40 quarterly windows, past-1Y winner chasing has weak persistence ({d2['mean_spearman_rank_ic_1y_to_fwd3y']:.3f} Spearman IC) while forcing {d2['annual_winner_turnover_churn_pct']:.1f}% annual churn.",
        "Reliable Risk Bounds: Purged walk-forward models predict 1Y forward volatility (R2 = 0.40) and 88.9% conformal crash bounds cleanly without making false return promises.",
    ], sz=10.8, space_after=5, ls=1.15)

    _figure(s, SHOT_DIR / "ui_hype.png", 7.95, 1.18, 4.83, "Fig 5: Finfluencer Claim Checker giving 4/100 score on 28% pitch", max_h=4.0)
    _rect(s, 7.95, 4.78, 4.83, 2.08, fill=C_BG_TINT, line=C_BORDER, lw=1.0)
    _tb(s, 8.10, 4.88, 4.53, 0.24, "How Investors Use This Check", sz=11.5, bold=True, color=C_NAVY)
    _bullets(s, 8.08, 5.18, 4.55, 1.56, [
        "Paste any social media pitch, WhatsApp forward, or agent quote.",
        "Detects banned words ('guaranteed', 'no loss') under SEBI norms.",
        "Calculates post-tax real return after Regular fees and 6.09% CPI.",
    ], sz=10.6, space_after=5, ls=1.16)


def _build_slide_11_impact_feasibility(prs: Presentation, bench: dict, meta: dict) -> None:
    artha = bench["comparison"][2]
    idx_debt = bench["comparison"][1]
    eff_gain_pct = ((artha["return_to_cvar_efficiency"] / idx_debt["return_to_cvar_efficiency"]) - 1.0) * 100.0
    s = _slide(prs)
    _header_footer(
        s,
        "10. Impact, Feasibility, Scalability & Limitations",
        f"500-household validation (+{eff_gain_pct:.0f}% risk-efficiency, 0% rule violations) & practical rollout",
        11, 12,
        f"Reproducible benchmark (seed={bench['seed']}): solves {bench['households_solved']} risk-matched Indian households in {bench['total_runtime_sec']:.1f}s.",
    )

    _pic_fit(s, CHART_DIR / "chart4_benchmark_impact.png", 0.55, 1.16, 7.20, 2.75, center_x=False, border=True)

    _figure(s, SHOT_DIR / "ui_timemachine.png", 8.00, 1.16, 4.78, "Fig 6: 2018-2026 AMFI Historical Replay & F&O Opportunity Cost", max_h=3.15)

    _tb(s, 0.55, 4.54, 12.23, 0.24, "18-Month Rollout Plan & Key Limitations", sz=12.2, bold=True, color=C_NAVY)
    tbl = s.shapes.add_table(4, 3, Inches(0.55), Inches(4.84), Inches(12.23), Inches(2.04)).table
    rows = [
        ("Area / Rollout Stage", "Implementation Scope", "Limitations & Built-in Safeguards"),
        ("Phase 1 (M1-4): NISM Literacy Tool", "Offer 10-language Claim Checker & Time-Machine free at workshops.", "Recent Gold/Smallcap rallies can skew averages; fixed with 50/50 prior blending and 15%/18% caps."),
        ("Phase 2 (M5-10): RIA Software", "Provide encrypted CAS PDF X-Ray, CSV Switcher & IPS briefs to RIAs.", "SEBI IA rules require advisor license for fund picks, so Citizen mode stays category-level only."),
        ("Phase 3 (M11-18): Broker API", "Integrate pre-trade DEPA F&O alerts and liquidity-checked goal SIPs.", f"Low-surplus budgets hit {artha['mean_goal_funding_prob_pct']:.1f}% goal odds, so app prompts SIP step-ups or longer terms."),
    ]
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            tbl.cell(r_i, c_i).text = val
    _style_table(tbl, [2.75, 4.25, 5.23], sz=10.3)


def _build_slide_12_thank_you(prs: Presentation, ins: dict, bench: dict, meta: dict) -> None:
    ds = ins["dataset_scale"]
    s = _slide(prs, C_WHITE)
    _header_footer(
        s,
        "Conclusion & Thank You",
        "Practical, tax-aware goal planning built on real Indian market data",
        12, 12,
        "National Institute of Securities Markets (NISM) Ideathon 2026 | Rajiv Gandhi Institute of Petroleum Technology, Bengaluru",
    )

    _tb(s, 0.55, 1.16, 7.20, 0.28, "Summary of Verified Results", sz=14.0, bold=True, color=C_NAVY)
    _bullets(s, 0.55, 1.50, 7.20, 2.35, [
        f"Real Indian Mutual Fund Scale: Built on {ds['amfi_live_schemes_parsed']:,} live AMFI schemes (38 SEBI categories), {ds['amfi_matched_direct_regular_pairs']:,} Direct/Regular twins, and {ds['deep_daily_nav_rows']:,} daily NAVs.",
        f"Better After-Tax Outcomes: Gains +{bench['real_alpha_vs_status_quo_bps']:.0f} bps/yr real return over typical retail portfolios across 500 solved households ({bench['mean_solve_latency_ms']:.1f} ms average) with 0% safety rule breaches.",
        "Working Web App Ready for Jury Review: 5-tab interface in 10 Indian languages, CAMS PDF X-Ray, FIFO CSV Switcher, Claim Checker, and 8/8 passing automated tests.",
    ], sz=12.0, space_after=8, ls=1.20)

    # Team & Link Box
    live_url = meta["live_url"]
    has_live = live_url.startswith("http") and "127.0.0.1" not in live_url
    link_target = live_url if has_live else meta["repo_url"]
    _rect(s, 0.55, 4.02, 7.20, 2.38, fill=C_BG_TINT, line=C_NAVY, lw=1.0)
    _tb(s, 0.72, 4.10, 5.10, 0.24, "Team Details & Project Access", sz=12.2, bold=True, color=C_NAVY)
    _tb(
        s, 0.72, 4.38, 5.15, 0.98,
        f"Institute: {meta['institute']}\n"
        "• Apurv Gupta (Mathematics and Computing)\n"
        "• Aditya Kumar Mishra (Computer Science and Engineering)\n"
        "• Vanshika Somvanshi (Electronics Engineering)",
        sz=10.6, color=C_CHARCOAL, ls=1.18,
    )
    _tb(s, 0.72, 5.44, 1.30, 0.24, "Live Web App:", sz=10.6, bold=True, color=C_NAVY)
    _tb(s, 2.02, 5.44, 3.85, 0.24, link_target, sz=10.6, bold=True, color=C_BLUE, link_url=link_target)
    _tb(s, 0.72, 5.74, 1.30, 0.24, "GitHub Repo:", sz=10.6, bold=True, color=C_NAVY)
    _tb(s, 2.02, 5.74, 3.85, 0.44, meta["repo_url"], sz=10.4, bold=True, color=C_BLUE, link_url=meta["repo_url"])

    qr_file = Path(meta["qr_path"]) if meta["qr_path"] else None
    if qr_file and qr_file.exists():
        _rect(s, 5.95, 4.24, 1.62, 1.92, fill=C_WHITE, line=C_BORDER, lw=0.8)
        s.shapes.add_picture(str(qr_file), Inches(6.03), Inches(4.32), width=Inches(1.46), height=Inches(1.46))
        _tb(s, 5.95, 5.82, 1.62, 0.26, "Scan to Open", sz=9.0, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER)

    _figure(s, SHOT_DIR / "ui_screener.png", 8.00, 1.16, 4.78, "Fig 7: Live 14,492-Fund AMFI Screener with 1Y Crash Bounds", max_h=3.45)

    _rect(s, 8.00, 4.70, 4.78, 1.70, fill=C_NAVY)
    _tb(
        s, 8.15, 4.86, 4.48, 1.38,
        "Thank You!\n\nWe welcome questions from the NISM jury and would be glad to demonstrate the live application.",
        sz=15.0, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, ls=1.24,
    )


def build_presentation() -> Path:
    ins = json.loads(INSIGHTS_JSON.read_text(encoding="utf-8"))
    bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
    meta = _load_meta()
    prs = _new_prs()

    _build_slide_01_title(prs, ins, meta)
    _build_slide_02_case_study(prs)
    _build_slide_03_lacunae(prs, ins)
    _build_slide_04_idea_statement(prs, ins, bench, meta)
    _build_slide_05_framework(prs)
    _build_slide_06_resources(prs, ins, bench, meta)
    _build_slide_07_stakeholders(prs)
    _build_slide_08_regulatory_perspective(prs, meta)
    _build_slide_09_policy_changes(prs)
    _build_slide_10_risk_mitigation(prs, ins, meta)
    _build_slide_11_impact_feasibility(prs, bench, meta)
    _build_slide_12_thank_you(prs, ins, bench, meta)

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"Saved {OUT_PPTX} ({len(prs.slides)} slides)")
    return OUT_PPTX


if __name__ == "__main__":
    build_presentation()
