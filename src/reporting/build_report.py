"""Build the 4-5 page A4 Project Report (Times New Roman 12pt, 1.5 spacing, 1,500-1,800 words) for ARTHA-PRAMANA."""

from __future__ import annotations

import json
import os
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor


NAVY = RGBColor(0x1B, 0x36, 0x5D)
CHARCOAL = RGBColor(0x1F, 0x29, 0x37)
SLATE = RGBColor(0x4B, 0x55, 0x63)

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
INSIGHTS_JSON = ROOT / "data" / "processed" / "empirical_research_insights.json"
BENCH_JSON = ROOT / "benchmarks" / "results" / "hero_benchmark_summary.json"
CHART_4 = ROOT / "deliverables" / "charts" / "chart4_benchmark_impact.png"
OUT_DOCX = ROOT / "deliverables" / "NISM_Ideathon_2026_ARTHA_PRAMANA_Report.docx"


def _set_cell_shading(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=32, bottom=32, left=70, right=70) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_body_p(doc: Document, text: str, bold_prefix: str = "", space_after: float = 2.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(12)
        r0.font.bold = True
        r0.font.color.rgb = CHARCOAL
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r.font.color.rgb = CHARCOAL


def _add_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(4.5)
    p.paragraph_format.space_after = Pt(1.5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12.5)
    r.font.bold = True
    r.font.color.rgb = NAVY


def build_report() -> Path:
    ins = json.loads(INSIGHTS_JSON.read_text(encoding="utf-8"))
    bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))

    ds = ins["dataset_scale"]
    d1 = ins["discovery_1_direct_vs_regular_leak"]
    d2 = ins["discovery_2_performance_chasing_backtest"]
    d4 = ins["discovery_4_diworsification_audit"]
    sq = bench["comparison"][0]
    st = bench["comparison"][1]
    ar = bench["comparison"][2]

    doc = Document()
    doc.core_properties.title = "ARTHA-PRAMANA: Evidence-Based Mutual Fund Goal Planning and Mis-Selling Prevention for Retail Investors"
    doc.core_properties.author = "Apurv Gupta, Aditya Kumar Mishra, Vanshika Somvanshi"
    doc.core_properties.subject = "NISM Ideathon 2026 | Rajiv Gandhi Institute of Petroleum Technology, Bengaluru"
    doc.core_properties.comments = ""

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Inches(0.52)
    sec.bottom_margin = Inches(0.52)
    sec.left_margin = Inches(0.68)
    sec.right_margin = Inches(0.68)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(12)
    normal_style.font.color.rgb = CHARCOAL
    normal_style.paragraph_format.line_spacing = 1.5

    hdr = sec.header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hdr.add_run("NISM Ideathon 2026 | ARTHA-PRAMANA (RGIPT Bengaluru)")
    hr.font.name = "Times New Roman"
    hr.font.size = Pt(9.5)
    hr.font.color.rgb = SLATE

    ftr = sec.footer.paragraphs[0]
    ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = ftr.add_run("Rajiv Gandhi Institute of Petroleum Technology, Bengaluru | Themes 1, 2 and 4")
    fr.font.name = "Times New Roman"
    fr.font.size = Pt(9.5)
    fr.font.color.rgb = SLATE

    p_title = doc.add_paragraph()
    p_title.paragraph_format.line_spacing = 1.15
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(2)
    rt = p_title.add_run("ARTHA-PRAMANA: Evidence-Based Mutual Fund Goal Planning and Mis-Selling Prevention for Retail Investors")
    rt.font.name = "Times New Roman"
    rt.font.size = Pt(14.5)
    rt.font.bold = True
    rt.font.color.rgb = NAVY

    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.line_spacing = 1.15
    p_sub.paragraph_format.space_after = Pt(5)
    rs = p_sub.add_run(
        "Team: Apurv Gupta (Mathematics and Computing), Aditya Kumar Mishra (CSE), Vanshika Somvanshi (Electronics Engineering) | "
        "Rajiv Gandhi Institute of Petroleum Technology, Bengaluru"
    )
    rs.font.name = "Times New Roman"
    rs.font.size = Pt(10.5)
    rs.font.italic = True
    rs.font.color.rgb = SLATE

    _add_heading(doc, "Abstract")
    _add_body_p(
        doc,
        "As reported in the SEBI Investor Survey 2025 (covering over 90,000 households), 63% of Indian families are aware of capital markets and 80% want capital safety first, yet only 9.5% actually invest while 62% rely on finfluencers. At the same time, SEBI's August 2026 DEPA study of 78.6 lakh equity derivatives traders showed that 87.7% lost money, with net losses reaching Rs. 91,685 crore in FY26. Regular traders lost Rs. 1,35,716 on average, more than double the average loss of new entrants. Meanwhile, cautious savers keeping money in bank fixed deposits earn negative real returns (-1.59% per year at the 30% tax slab under 6.09% CPI inflation).",
        bold_prefix="(a) Case Study Summary: ",
    )
    _add_body_p(
        doc,
        f"We built ARTHA-PRAMANA, a practical web application backed by {ds['amfi_live_schemes_parsed']:,} live AMFI mutual fund schemes across 38 SEBI categories, {ds['deep_daily_nav_rows']:,} historical daily NAV records, Finance Act 2024 / Budget FY26-27 tax rules, and SEBI DEPA data. The tool combines three core modules: (1) a downside-risk (CVaR-LP) goal optimizer covering existing MF/EPF/PPF savings and Section 80CCD(2) employer NPS tax savings, inflow-only rebalancing, and -20%/-35% crash checks; (2) a local CAMS/KFintech CAS PDF statement reader with FIFO tax-lot matching, hidden small-cap style drift flags, and .CSV Direct switch schedules inside the Rs. 1.25 lakh Section 112A exemption; and (3) walk-forward risk forecasting, 2018-2026 historical replays, and plain-language support in 10 Indian languages. Across 500 simulated Indian households matched by risk level, our planner improves post-tax real growth by +{bench['real_alpha_vs_status_quo_bps']:.1f} bps/year (+1.97%/yr) over common retail portfolios with zero rule violations.",
        bold_prefix="(b) Solution Summary: ",
    )

    _add_heading(doc, "1. Case Study Overview and Investor Context")
    _add_body_p(
        doc,
        "Retail saving habits in India show a clear imbalance between extreme caution and high-risk speculation, documented by SEBI's 2025 Investor Survey and August 2026 DEPA report. On the conservative side, 80% of households (and 79% of Gen-Z savers) want to protect principal first, so large shares of household savings go into bank fixed deposits or debt funds. With October 2026 CPI inflation at 6.09% and top New Tax Regime slabs reaching 31.2% (including cess), a 6.40% retail bank FD leaves only 4.40% after tax, resulting in a -1.59% annual loss in buying power. On the speculative side, social media pitches pull small retail investors into short-expiry options and high-churn trading. According to SEBI DEPA data, 78% of derivatives traders hold less than Rs. 1 lakh in cash equity yet contribute 70% of total market losses (Rs. 2.03 lakh crore combined across FY25-FY26). These small accounts turn over their capital 1,665 times on average, with brokerage and statutory taxes eating 35% of gross losses.",
    )

    _add_heading(doc, "2. Gaps Identified in Current Fund Data and Apps")
    _add_body_p(
        doc,
        f"Cleaning and analyzing {ds['amfi_live_schemes_parsed']:,} AMFI schemes across 38 SEBI categories and {ds['deep_daily_nav_rows']:,} daily NAV records highlighted five major gaps in retail apps. First, apps ignore tax differences: under Section 50AA, debt mutual funds are taxed at slab rates just like FDs, whereas Arbitrage Direct funds qualify for equity taxation and add +132.5 bps/year after tax for 30% bracket investors. Gold ETFs qualify for 12.5% LTCG at 12 months compared to 24 months for unlisted Gold FoFs. Second, Regular plan fees quietly reduce wealth: across {d1['total_amfi_matched_pairs']:,} matched Direct-vs-Regular twins, regular equity schemes lag by 10-13% cumulatively (costing about Rs. {int(round(d1['fifteen_year_sip_15k_drag_inr'])):,} on a 15-year Rs. 15,000/month SIP). Third, trailing return chasing fails: purged walk-forward testing (with a 370-day gap to prevent data leakage) proves past 1Y winner chasing has weak predictive value (Spearman IC = 0.019) while causing {d2['annual_winner_turnover_churn_pct']:.1f}% portfolio turnover. However, 12-month volatility (OOS R2 = 0.400) and P90 crash limits (88.9% test coverage) can be forecast reliably. Fourth, style drift and fund overlap remain hidden: return-based style checks flagged 13 Direct funds labeled Flexi/ELSS holding 54-100% Mid/Smallcap exposure, and 5 popular equity funds often correlate at {d4['naive_5_equity_bundle']['mean_pairwise_correlation']:.3f} ({d4['naive_5_equity_bundle']['effective_bets_neff']:.2f} effective drivers).",
    )

    _add_heading(doc, "3. Idea Statement and Technical Design")
    _add_body_p(
        doc,
        f"ARTHA-PRAMANA organizes tax rules, risk calculations, and investor education into a 5-tab web application with an Advisor mode (for SEBI RIAs) and a simple Citizen mode supporting 10 Indian languages (English, Hindi, Bengali, Tamil, Telugu, Kannada, Marathi, Gujarati, Malayalam, Punjabi). First, the Goal Planner solves a convex Rockafellar-Uryasev CVaR linear program in about {bench['mean_solve_latency_ms']:.0f} ms using SciPy HiGHS over 220 historical 21-day scenarios and shrunk 5-year covariances. It reads existing mutual funds, EPF/PPF balances, and Section 80CCD(2) employer NPS tax benefits (up to 14% Basic+DA inside the Rs. 7.5 lakh Section 17(2)(vii) cap), fills an 85%/15% Liquid/Arbitrage 6-month emergency fund first, flags bank FDs exceeding the Rs. 5 lakh DICGC limit, applies 24-month target-date STP shifts, and tests -20% / -35% market fall scenarios.",
    )
    _add_body_p(
        doc,
        "For example, when planning simultaneously for a 30%-slab family's 3-year Home Downpayment, 10-year College fund (8% inflation), and 20-year Retirement, the optimizer keeps the 3-year goal in 52.0% Arbitrage, 20.0% Balanced Advantage, 18.0% Flexi Cap, and 10.0% Gold (8.20% post-tax nominal CAGR, 0% Mid/Smallcap), increases 10-year college equity to 72.0% (11.44% post-tax), and sets 20-year retirement to 85.0% equity (11.64% post-tax across 3.37 drivers). Second, the Portfolio X-Ray reads encrypted CAMS/KFintech CAS PDFs locally using PyMuPDF, tracks FIFO lot dates with 0.005% stamp-duty cost adjustments, flags hidden style drift, and builds a .CSV switch plan. Third, the Time-Machine and Claim Auditor test viral social media claims against 3,000 real AMFI trajectories.",
    )

    _add_heading(doc, "4. Resources, Stakeholders, and Policy Alignment")
    _add_body_p(
        doc,
        "Because the platform relies entirely on public AMFI, SEBI, and RBI data rather than paid market terminals, cloud deployment needs only basic commodity servers (about Rs. 12-18 crore estimated annual national operating scale with a six-member engineering, compliance, and literacy team). Our FastAPI backend provides 21 API endpoints for live AMFI master syncing, local CAS PDF parsing, historical simulations, SHA-256 audit hashes (for SEBI Investment Advisers Regulation 19 record-keeping), and printable client briefs across SEBI RIAs, AMCs, depositories, brokers, NISM educators, and households.",
    )
    _add_body_p(
        doc,
        "While SEBI Riskometers, AMFI stress-test disclosures, and Income Tax Sections 50AA and 112A are strong policy steps, retail apps still highlight gross trailing 1Y-3Y returns on purchase screens. We suggest four practical reforms aligned with SEBI Act Section 11: (1) displaying Net Post-Tax Real Return and Worst 1Y Drop directly beside any trailing return figure; (2) separating educational category-level goal calculators (Citizen Mode) from licensed SEBI RIA scheme execution; (3) replacing static F&O popups with personalized 10-year SIP opportunity warnings whenever accounts under Rs. 1 lakh cross 20x turnover; and (4) publishing AMFI stress-test liquidity days and top holdings in standard JSON feeds.",
    )

    _add_heading(doc, "5. Benchmark Testing, Rollout Plan, and Limitations")
    _add_body_p(
        doc,
        f"All tax logic, optimization constraints, encrypted CAS parsing, style-drift detection, 10-language views, and FastAPI routes are verified by 8 automated pytest checks. We benchmarked the planner across {bench['households_solved']} diverse Indian households (seed {bench['seed']}, solving each household and 2,000 goal paths in {bench['mean_solve_latency_ms']:.1f} ms average) against Risk-Matched Retail Status Quo and Risk-Matched Standard Index + Debt portfolios.",
    )

    tbl = doc.add_table(rows=4, cols=5)
    headers = ["Risk-Matched Strategy", "Post-Tax Real CAGR", "Worst-5% Tail Loss", "Indep. Drivers", "Safety Breaches"]
    for c_i, h in enumerate(headers):
        tbl.cell(0, c_i).text = h
    for r_i, item in enumerate([sq, st, ar], start=1):
        tbl.cell(r_i, 0).text = item["regime"]
        tbl.cell(r_i, 1).text = f"{item['post_tax_real_cagr_pct']:.2f}%/yr"
        tbl.cell(r_i, 2).text = f"{item['mean_cvar95_pct']:.2f}%"
        tbl.cell(r_i, 3).text = f"{item['mean_neff_bets']:.2f}"
        tbl.cell(r_i, 4).text = f"{item['horizon_and_risk_violations_pct']:.0f}%"

    widths = [Inches(2.85), Inches(1.15), Inches(1.05), Inches(1.00), Inches(0.95)]
    for r_idx, row in enumerate(tbl.rows):
        for c_idx, cell in enumerate(row.cells):
            cell.width = widths[c_idx]
            _set_cell_margins(cell, top=32, bottom=32, left=65, right=65)
            _set_cell_shading(cell, "1B365D" if r_idx == 0 else ("FFFFFF" if r_idx % 2 == 1 else "F2F4F7"))
            for p in cell.paragraphs:
                p.paragraph_format.line_spacing = 1.12
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(10.0)
                    if r_idx == 0:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                    elif r_idx == 3:
                        run.font.bold = True
                        run.font.color.rgb = NAVY
                    else:
                        run.font.color.rgb = CHARCOAL

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.add_run().add_picture(str(CHART_4), width=Inches(4.45))

    _add_body_p(
        doc,
        f"Across {bench['households_solved']} test households, ARTHA-PRAMANA achieves {ar['post_tax_real_cagr_pct']:.2f}%/yr post-tax real return (+{bench['real_alpha_vs_status_quo_bps']:.1f} bps/yr higher than Retail Status Quo and +{bench['real_alpha_vs_standard_index_debt_bps']:.1f} bps/yr over Standard Index+Debt), {ar['mean_neff_bets']:.2f} independent drivers, and {ar['mean_liquidity_days']:.1f}-day exit liquidity, delivering the highest efficiency score ({ar['return_to_cvar_efficiency']:.3f} vs. {st['return_to_cvar_efficiency']:.3f} and {sq['return_to_cvar_efficiency']:.3f}). Unoptimized baselines fail emergency buffer, Section 50AA, or short-horizon caps across all households, while ARTHA-PRAMANA maintains 0% rule violations.",
    )

    rm_tbl = doc.add_table(rows=4, cols=3)
    rm_headers = ["Rollout Phase", "Timeline & Partners", "Deliverable & Safety Check"]
    for c_i, h in enumerate(rm_headers):
        rm_tbl.cell(0, c_i).text = h
    rm_rows = [
        ("Phase 1: NISM Literacy Tool", "Months 1-4 (NISM, SEBI Lab)", "Citizen Claim Checker & Time-Machine; equilibrium priors limit Gold/Smallcap bias."),
        ("Phase 2: Advisor SaaS Pilot", "Months 5-10 (SEBI RIAs)", "Deploy CAS X-Ray, CSV Switcher, Client SQLite CRM & IPS Brief exclusively to RIAs."),
        ("Phase 3: Broker Integration", "Months 11-18 (Brokers, AMFI)", "Pre-trade F&O nudges + shortfall alerts prompt SIP step-ups when budgets fall short."),
    ]
    for r_i, (c0, c1, c2) in enumerate(rm_rows, start=1):
        rm_tbl.cell(r_i, 0).text = c0
        rm_tbl.cell(r_i, 1).text = c1
        rm_tbl.cell(r_i, 2).text = c2
    rm_widths = [Inches(2.15), Inches(1.85), Inches(3.00)]
    for r_idx, row in enumerate(rm_tbl.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for c_idx, cell in enumerate(row.cells):
            cell.width = rm_widths[c_idx]
            _set_cell_margins(cell, top=32, bottom=32, left=65, right=65)
            _set_cell_shading(cell, "1B365D" if r_idx == 0 else ("FFFFFF" if r_idx % 2 == 1 else "F2F4F7"))
            for p in cell.paragraphs:
                p.paragraph_format.line_spacing = 1.12
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                if r_idx < 3:
                    p.paragraph_format.keep_with_next = True
                for run in p.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(10.0)
                    if r_idx == 0:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                    else:
                        run.font.color.rgb = CHARCOAL

    _add_heading(doc, "6. Limitations and Conclusion")
    _add_body_p(
        doc,
        "Three practical safeguards manage model risk: first, 5-year commodity and mid-cap rallies can overstate expected returns, so 50/50 equilibrium prior blending and hard category caps (Gold <=15%, Small Cap <=18%) keep weights realistic; second, we intentionally omitted raw 1Y return prediction (OOS IC=0.019) and 63-day crash timing (OOS AUC=0.451) after purged validation showed they do not generalize; third, fund-specific trade suggestions stay inside licensed Advisor Mode. Combining CVaR-LP optimization, validated volatility bounds, CAS FIFO tax harvesting, and 10-language literacy tools over 14,492 AMFI schemes and 387,723 daily NAVs makes ARTHA-PRAMANA a practical investor protection tool for India.",
    )

    _add_heading(doc, "References")
    refs = [
        "1. SEBI Investor Survey 2025 (Kantar Nationwide Survey across 90,000+ households) & SEBI IA Regulations 2013.",
        "2. SEBI DEPA Study (Aug 2026): Analysis of Profit & Loss of Individual Traders in Equity Derivatives (FY25-FY26).",
        "3. AMFI Daily NAV Master (14,492 live schemes, 38 SEBI classes, Dec 2026), 387,723 daily NAV rows, SEBI MF Stress Tests.",
        "4. Income Tax Act (Finance Act 2024 & FY26-27): New Regime Slabs, Sec 80CCD(2), Sec 87A, Sec 111A, Sec 112A (Rs. 1.25L), Sec 50AA.",
        "5. RBI CPI Inflation (6.09%, Oct 2026), RBI Repo Rate (5.50%), 10Y G-Sec Yield (7.30%), PPF (7.10%), DICGC (Rs. 5L Cap).",
        "6. Live Application & Source Repository: https://artha-pramana.onrender.com | https://github.com/ApurvvGupta/ARTHA-PRAMANA",
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.0)
        run = p.add_run(r)
        run.font.name = "Times New Roman"
        run.font.size = Pt(10.0)
        run.font.color.rgb = CHARCOAL

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX))
    wc = sum(len(p.text.split()) for p in doc.paragraphs) + sum(
        len(c.text.split()) for t in doc.tables for row in t.rows for c in row.cells
    )
    print(f"Saved {OUT_DOCX} | Total words (incl. tables/refs): {wc}")
    return OUT_DOCX


if __name__ == "__main__":
    build_report()
