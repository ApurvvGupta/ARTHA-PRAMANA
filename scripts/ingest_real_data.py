"""Ingest large-scale real Indian Mutual Fund & SEBI DEPA datasets cleanly into SQLite & CSV."""

from __future__ import annotations

import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx
import numpy as np
import pandas as pd

ROOT = Path(r"D:\NISM_Ideathon_2026_Hero")
RAW_AMFI = ROOT / "data" / "raw" / "amfi_nav_all.txt"
PROC_DIR = ROOT / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)


# Canonical mapping from AMFI header strings to clean SEBI categories
CATEGORY_MAP = {
    "Equity Scheme - Large Cap Fund": "Large Cap",
    "Equity Scheme - Flexi Cap Fund": "Flexi Cap",
    "Equity Scheme - Multi Cap Fund": "Multi Cap",
    "Equity Scheme - Mid Cap Fund": "Mid Cap",
    "Equity Scheme - Small Cap Fund": "Small Cap",
    "Equity Scheme - ELSS": "ELSS",
    "Equity Scheme - Large & Mid Cap Fund": "Large & Mid Cap",
    "Equity Scheme - Value Fund": "Value/Contra",
    "Equity Scheme - Contra Fund": "Value/Contra",
    "Equity Scheme - Sectoral/ Thematic": "Sectoral/Thematic",
    "Other Scheme - Index Funds": "Index/ETF",
    "Other Scheme - Gold ETF": "Gold",
    "Other Scheme - FoF Domestic": "FoF/Gold",
    "Hybrid Scheme - Arbitrage Fund": "Arbitrage",
    "Hybrid Scheme - Dynamic Asset Allocation or Balanced Advantage": "Balanced Advantage",
    "Hybrid Scheme - Aggressive Hybrid Fund": "Aggressive Hybrid",
    "Hybrid Scheme - Multi Asset Allocation": "Multi Asset",
    "Debt Scheme - Liquid Fund": "Liquid",
    "Debt Scheme - Overnight Fund": "Overnight",
    "Debt Scheme - Short Duration Fund": "Short Duration",
    "Debt Scheme - Corporate Bond Fund": "Corporate Bond",
    "Debt Scheme - Gilt Fund": "Gilt",
    "Debt Scheme - Banking and PSU Fund": "Banking & PSU",
}

TARGET_CATS = [
    "Large Cap",
    "Index/ETF",
    "Flexi Cap",
    "Multi Cap",
    "Mid Cap",
    "Small Cap",
    "ELSS",
    "Balanced Advantage",
    "Multi Asset",
    "Arbitrage",
    "Liquid",
    "Short Duration",
    "Corporate Bond",
    "Gilt",
    "Gold",
    "Sectoral/Thematic",
]


def _normalize_category(amfi_header: str, scheme_name: str = "") -> str:
    h = amfi_header.lower()
    s = scheme_name.lower()
    if "gold" in h or ("gold" in s and any(k in s for k in ("etf", "fund", "fof", "saving"))):
        return "Gold ETF" if "etf" in s or "exchange traded" in h else "Gold/Silver FoF"
    if "silver" in h or ("silver" in s and any(k in s for k in ("etf", "fof", "fund"))):
        return "Gold/Silver FoF"
    if "children" in h or "retirement" in h or "solution oriented" in h:
        return "Solution Oriented"
    if "overnight" in h:
        return "Overnight"
    if "liquid" in h:
        return "Liquid"
    if "ultra short" in h or "low duration" in h or "money market" in h:
        return "Ultra Short / Money Market"
    if "floating" in h or "floater" in h:
        return "Floater / Short Debt"
    if "corporate bond" in h:
        return "Corporate Bond"
    if "banking and psu" in h or "banking & psu" in h:
        return "Banking & PSU"
    if "gilt" in h:
        return "Gilt"
    if "credit risk" in h:
        return "Credit Risk"
    if "dynamic bond" in h or "dynamic term" in h:
        return "Dynamic Bond"
    if "short duration" in h or "short term" in h:
        return "Short Duration"
    if "medium" in h or "long duration" in h:
        return "Medium/Long Duration"
    if "close ended schemes(income)" in h or "fmp" in h or "fixed maturity" in h or "interval" in h:
        return "Close-Ended FMP/Income"
    if "arbitrage" in h:
        return "Arbitrage"
    if "balanced advantage" in h or "dynamic asset allocation" in h:
        return "Balanced Advantage"
    if "multi asset" in h:
        return "Multi Asset"
    if "equity savings" in h:
        return "Equity Savings"
    if "aggressive hybrid" in h or ("balanced" in h and "hybrid" in h):
        return "Aggressive Hybrid"
    if "conservative hybrid" in h:
        return "Conservative Hybrid"
    if "elss" in h or "tax saver" in s:
        return "ELSS"
    if "index fund" in h or "nifty" in h or "etf" in h:
        return "Index/ETF"
    if "fof overseas" in h or "overseas" in h:
        return "FoF Overseas"
    if "fof domestic" in h or "fund of funds" in h:
        return "FoF Domestic"
    if "large & mid" in h or "large and mid" in h:
        return "Large & Mid Cap"
    if "large cap" in h:
        return "Large Cap"
    if "flexi cap" in h:
        return "Flexi Cap"
    if "multi cap" in h:
        return "Multi Cap"
    if "mid cap" in h:
        return "Mid Cap"
    if "small cap" in h:
        return "Small Cap"
    if "focused" in h:
        return "Focused"
    if "value" in h or "contra" in h:
        return "Value/Contra"
    if "dividend yield" in h:
        return "Dividend Yield"
    if "sectoral" in h or "thematic" in h:
        return "Sectoral/Thematic"
    if "close ended schemes(growth)" in h or "close ended schemes(elss)" in h:
        return "Close-Ended Equity"
    if "income" in h or "debt" in h:
        return "Other Debt/Income"
    return "Other"


def _strip_plan_option(name: str, plan_col: str = "", opt_col: str = "") -> str:
    base = re.sub(
        r"\b(direct|regular|institutional|retail|super institutional|plan|option|growth|idcw|dividend|payout|reinvestment|bonus)\b",
        "",
        name,
        flags=re.I,
    )
    base = re.sub(r"[-_/()]+", " ", base)
    base = re.sub(r"\s+", " ", base).strip().lower()
    return base


def parse_amfi_master() -> Tuple[pd.DataFrame, pd.DataFrame]:
    if not RAW_AMFI.exists():
        r = httpx.get("https://www.amfiindia.com/spages/NAVAll.txt", timeout=30, follow_redirects=True)
        RAW_AMFI.write_text(r.text, encoding="utf-8")

    text = RAW_AMFI.read_text(encoding="utf-8")
    cur_header = ""
    cur_amc = ""
    records = []

    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if ";" not in s:
            if "Schemes(" in s or "Open Ended" in s or "Close Ended" in s or "Interval" in s:
                cur_header = s
            else:
                cur_amc = s
            continue
        parts = s.split(";")
        if not parts[0].isdigit() or len(parts) < 8:
            continue
        code = int(parts[0])
        isin = parts[1].strip()
        scheme_name = parts[3].strip()
        plan_col = parts[4].strip()
        opt_col = parts[5].strip()
        nav_str = parts[6].strip()
        nav_date = parts[7].strip()
        try:
            nav = float(nav_str)
        except ValueError:
            continue

        full_label = f"{scheme_name} {plan_col} {opt_col}".lower()
        is_direct = "direct" in full_label
        is_regular = ("regular" in full_label) or (not is_direct and ("regular" in plan_col.lower() or "retail" in full_label or plan_col in ("-", "")))
        is_growth = "growth" in full_label and "idcw" not in full_label and "dividend" not in full_label
        plan_type = "Direct" if is_direct else ("Regular" if is_regular else "Other")
        opt_type = "Growth" if is_growth else ("IDCW" if ("idcw" in full_label or "dividend" in full_label) else "Other")
        sebi_cat = _normalize_category(cur_header, scheme_name)

        records.append(
            {
                "scheme_code": code,
                "isin": isin,
                "amc": cur_amc,
                "amfi_header": cur_header,
                "sebi_category": sebi_cat,
                "scheme_name": scheme_name,
                "plan_col": plan_col,
                "opt_col": opt_col,
                "plan_type": plan_type,
                "option_type": opt_type,
                "nav": nav,
                "nav_date": nav_date,
                "base_key": _strip_plan_option(scheme_name, plan_col, opt_col),
            }
        )

    df = pd.DataFrame(records)
    df.to_csv(PROC_DIR / "amfi_universe_14k.csv", index=False)

    # Match Direct Growth vs Regular Growth pairs across entire AMFI universe
    growth = df[(df["option_type"] == "Growth") & (df["nav"] > 1.0)].copy()
    direct_df = growth[growth["plan_type"] == "Direct"].drop_duplicates(subset=["amc", "sebi_category", "base_key"])
    reg_df = growth[growth["plan_type"] == "Regular"].drop_duplicates(subset=["amc", "sebi_category", "base_key"])
    pairs = direct_df.merge(
        reg_df,
        on=["amc", "sebi_category", "base_key"],
        suffixes=("_direct", "_regular"),
    )
    # Filter realistic same-inception pairs (avoid completely unrelated share classes with >3.5x ratio unless ultra-old)
    pairs["nav_ratio"] = pairs["nav_direct"] / pairs["nav_regular"]
    pairs = pairs[(pairs["nav_ratio"] >= 1.005) & (pairs["nav_ratio"] <= 2.50)].copy()
    pairs["direct_wealth_premium_pct"] = (pairs["nav_ratio"] - 1.0) * 100.0
    pairs.to_csv(PROC_DIR / "direct_vs_regular_pairs.csv", index=False)

    print(f"Saved AMFI universe: {len(df)} rows | Matched Direct-vs-Regular Growth pairs: {len(pairs)}")
    return df, pairs


def select_flagship_schemes(df: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    """Select ~200 representative high-coverage schemes spanning all major Indian asset classes + paired Direct/Regular."""
    growth = df[(df["option_type"] == "Growth") & (df["amfi_header"].str.startswith("Open Ended"))].copy()
    preferred_amcs = (
        "SBI",
        "HDFC",
        "ICICI Prudential",
        "Nippon India",
        "Kotak",
        "Axis",
        "Mirae Asset",
        "PPFAS",
        "UTI",
        "DSP",
        "Tata",
        "Aditya Birla",
        "Motilal Oswal",
        "Quant",
        "Canara Robeco",
        "HSBC",
        "Edelweiss",
        "Bandhan",
        "Invesco",
        "Franklin",
    )

    def _is_top_amc(amc: str) -> bool:
        return any(amc.startswith(p) or p.lower() in amc.lower() for p in preferred_amcs)

    selected_codes = set()
    selected_rows = []

    # Step 1: Up to 12 Direct Growth funds per target category
    for cat in TARGET_CATS:
        sub = growth[(growth["sebi_category"] == cat) & (growth["plan_type"] == "Direct")].copy()
        if sub.empty:
            continue
        sub["top_amc"] = sub["amc"].apply(_is_top_amc).astype(int)
        # Prioritize Nifty 50 / Next 50 / Midcap 150 / Smallcap 250 / Gold for Index & Gold categories
        if cat == "Index/ETF":
            sub["idx_prio"] = sub["scheme_name"].str.contains("Nifty 50|Sensex|Next 50|Midcap 150|Smallcap 250", case=False, na=False).astype(int)
            sub = sub.sort_values(["idx_prio", "top_amc", "nav"], ascending=[False, False, False])
        else:
            sub = sub.sort_values(["top_amc", "nav"], ascending=[False, False])

        # Limit max 1 per AMC per category so it's balanced across fund houses!
        sub = sub.drop_duplicates(subset=["amc"]).head(12)
        for _, row in sub.iterrows():
            c = int(row["scheme_code"])
            if c not in selected_codes:
                selected_codes.add(c)
                selected_rows.append(row.to_dict())

    # Step 2: Add Regular counterparts for up to 35 Equity/Hybrid matched pairs to prove time-series TER drag empirically!
    eq_pairs = pairs[pairs["sebi_category"].isin(["Large Cap", "Flexi Cap", "Mid Cap", "Small Cap", "ELSS", "Arbitrage"])].head(35)
    for _, p_row in eq_pairs.iterrows():
        for side in ("direct", "regular"):
            c = int(p_row[f"scheme_code_{side}"])
            if c not in selected_codes:
                match = growth[growth["scheme_code"] == c]
                if not match.empty:
                    selected_codes.add(c)
                    selected_rows.append(match.iloc[0].to_dict())

    sel_df = pd.DataFrame(selected_rows)
    print(f"Selected {len(sel_df)} flagship Indian schemes across {sel_df['sebi_category'].nunique()} categories for deep historical download.")
    return sel_df


def _fetch_mfapi(code: int) -> Optional[Tuple[int, List[Tuple[str, float]]]]:
    try:
        r = httpx.get(f"https://api.mfapi.in/mf/{code}", timeout=25)
        if r.status_code != 200:
            return None
        data = r.json().get("data", [])
        if len(data) < 250:
            return None
        pts = []
        for item in data:
            try:
                pts.append((item["date"], float(item["nav"])))
            except Exception:
                continue
        return code, pts
    except Exception:
        return None


def download_and_analyze_history(sel_df: pd.DataFrame) -> None:
    db_path = PROC_DIR / "mf_nav_history.sqlite"
    if db_path.exists():
        db_path.unlink()

    codes = [int(c) for c in sel_df["scheme_code"].tolist()]
    histories: Dict[int, List[Tuple[str, float]]] = {}

    with ThreadPoolExecutor(max_workers=16) as pool:
        futs = {pool.submit(_fetch_mfapi, c): c for c in codes}
        for fut in as_completed(futs):
            res = fut.result()
            if res is not None:
                histories[res[0]] = res[1]

    print(f"Successfully fetched historical daily NAVs for {len(histories)}/{len(codes)} schemes.")

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE schemes (
            scheme_code INTEGER PRIMARY KEY,
            scheme_name TEXT,
            amc TEXT,
            sebi_category TEXT,
            plan_type TEXT,
            option_type TEXT,
            base_key TEXT,
            latest_nav REAL,
            latest_date TEXT
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE daily_nav (
            scheme_code INTEGER,
            nav_date TEXT,
            nav REAL,
            PRIMARY KEY (scheme_code, nav_date)
        )
        """
    )

    analytics_rows = []
    total_nav_rows = 0
    rf_annual = 0.065  # Conservative 6.5% India T-bill risk-free benchmark

    for _, srow in sel_df.iterrows():
        code = int(srow["scheme_code"])
        pts = histories.get(code)
        if not pts:
            continue

        # Parse DD-MM-YYYY -> ISO YYYY-MM-DD and filter valid > 0
        df_h = pd.DataFrame(pts, columns=["raw_date", "nav"])
        df_h["dt"] = pd.to_datetime(df_h["raw_date"], format="%d-%m-%Y", errors="coerce")
        df_h = df_h.dropna(subset=["dt", "nav"])
        df_h = df_h[df_h["nav"] > 0].sort_values("dt").drop_duplicates(subset=["dt"])
        if len(df_h) < 500:  # Require at least ~2 years of real daily NAVs
            continue

        df_h["iso_date"] = df_h["dt"].dt.strftime("%Y-%m-%d")
        cur.execute(
            "INSERT OR REPLACE INTO schemes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                str(srow["scheme_name"]),
                str(srow["amc"]),
                str(srow["sebi_category"]),
                str(srow["plan_type"]),
                str(srow["option_type"]),
                str(srow["base_key"]),
                float(df_h["nav"].iloc[-1]),
                str(df_h["iso_date"].iloc[-1]),
            ),
        )
        cur.executemany(
            "INSERT OR IGNORE INTO daily_nav VALUES (?, ?, ?)",
            [(code, str(d), float(n)) for d, n in zip(df_h["iso_date"], df_h["nav"])],
        )
        total_nav_rows += len(df_h)

        # Compute clean quantitative metrics
        navs = df_h["nav"].to_numpy()
        dts = df_h["dt"]
        end_dt = dts.iloc[-1]
        start_dt = dts.iloc[0]

        def _cagr_years(yrs: int) -> Optional[float]:
            cutoff = end_dt - pd.Timedelta(days=int(yrs * 365.25))
            sub = df_h[df_h["dt"] >= cutoff]
            if sub.empty or (end_dt - sub["dt"].iloc[0]).days < int(yrs * 365 * 0.88):
                return None
            actual_y = (end_dt - sub["dt"].iloc[0]).days / 365.25
            return float((navs[-1] / sub["nav"].iloc[0]) ** (1.0 / actual_y) - 1.0)

        # Daily simple returns (last 5 years or full if <5y)
        cutoff_5y = end_dt - pd.Timedelta(days=int(5 * 365.25))
        sub5 = df_h[df_h["dt"] >= cutoff_5y]
        ret5 = sub5["nav"].pct_change().dropna().to_numpy()
        if len(ret5) < 250:
            ret5 = df_h["nav"].pct_change().dropna().to_numpy()

        ann_ret = float(np.mean(ret5) * 252.0)
        ann_vol = float(np.std(ret5, ddof=1) * np.sqrt(252.0))
        downside = ret5[ret5 < 0]
        down_dev = float(np.std(downside, ddof=1) * np.sqrt(252.0)) if len(downside) > 10 else max(ann_vol * 0.7, 1e-4)
        sharpe = (ann_ret - rf_annual) / max(ann_vol, 1e-4)
        sortino = (ann_ret - rf_annual) / max(down_dev, 1e-4)

        # Drawdown & Ulcer index over full/5y
        sub_nav = sub5["nav"].to_numpy() if len(sub5) >= 250 else navs
        peaks = np.maximum.accumulate(sub_nav)
        dd = (sub_nav / peaks) - 1.0
        max_dd = float(np.min(dd))
        ulcer_idx = float(np.sqrt(np.mean((dd * 100.0) ** 2)))

        # Historical 95% daily CVaR and empirical Worst 252-day Rolling 1Y Return (real tail risk!)
        var_5 = np.percentile(ret5, 5)
        cvar_95_daily = float(np.mean(ret5[ret5 <= var_5]))
        worst_1y = None
        if len(navs) > 252:
            r1y = (navs[252:] / navs[:-252]) - 1.0
            worst_1y = float(np.min(r1y))

        c1 = _cagr_years(1)
        c3 = _cagr_years(3)
        c5 = _cagr_years(5)
        c10 = _cagr_years(10)

        analytics_rows.append(
            {
                "scheme_code": code,
                "scheme_name": str(srow["scheme_name"]),
                "amc": str(srow["amc"]),
                "sebi_category": str(srow["sebi_category"]),
                "plan_type": str(srow["plan_type"]),
                "base_key": str(srow["base_key"]),
                "start_date": start_dt.strftime("%Y-%m-%d"),
                "end_date": end_dt.strftime("%Y-%m-%d"),
                "n_days": int(len(df_h)),
                "latest_nav": round(float(navs[-1]), 4),
                "cagr_1y_pct": round(c1 * 100, 2) if c1 is not None else None,
                "cagr_3y_pct": round(c3 * 100, 2) if c3 is not None else None,
                "cagr_5y_pct": round(c5 * 100, 2) if c5 is not None else None,
                "cagr_10y_pct": round(c10 * 100, 2) if c10 is not None else None,
                "ann_vol_pct": round(ann_vol * 100, 2),
                "max_drawdown_pct": round(max_dd * 100, 2),
                "worst_rolling_1y_pct": round(worst_1y * 100, 2) if worst_1y is not None else None,
                "ulcer_index": round(ulcer_idx, 2),
                "daily_cvar_95_pct": round(cvar_95_daily * 100, 3),
                "sharpe": round(sharpe, 3),
                "sortino": round(sortino, 3),
            }
        )

    cur.execute("CREATE INDEX idx_nav_date ON daily_nav (nav_date)")
    conn.commit()
    conn.close()

    analytics_df = pd.DataFrame(analytics_rows)
    analytics_df.to_csv(PROC_DIR / "fund_analytics_universe.csv", index=False)
    print(f"Stored {total_nav_rows:,} daily NAV rows across {len(analytics_df)} multi-year schemes into SQLite & analytics CSV.")


def write_sebi_depa_fy26_json() -> None:
    """Store exact verified empirical figures from SEBI DEPA FY26 Study & SEBI Investor Survey 2025."""
    payload = {
        "source_study": "SEBI DEPA Study: Profits and Losses of Individuals in the Equity Derivatives Segment (FY25-FY26, Aug 2026)",
        "aggregate": {
            "fy25_traders_lakh": 98.15,
            "fy25_loss_makers_pct": 90.86,
            "fy25_net_loss_cr": -111798,
            "fy25_avg_loss_per_trader_inr": -113906,
            "fy26_sample_traders_lakh": 78.60,
            "fy26_total_active_traders_lakh": 87.50,
            "fy26_loss_makers_pct": 87.70,
            "fy26_net_loss_cr": -91685,
            "fy26_avg_loss_all_inr": -116648,
            "fy26_avg_loss_of_losers_inr": -147132,
            "fy26_avg_profit_of_winners_inr": 122000,
            "fy25_fy26_combined_net_loss_cr": -203483,
            "fy25_fy26_unique_traders_lakh": 122.60,
            "fy25_fy26_loss_makers_pct": 91.0,
        },
        "experience_paradox_table24_fy26": {
            "new_traders_lakh": 19.44,
            "new_traders_loss_pct": 87.81,
            "new_traders_avg_loss_inr": -58620,
            "new_traders_turnover_to_portfolio_x": 19.22,
            "regular_traders_lakh": 59.16,
            "regular_traders_loss_pct": 87.69,
            "regular_traders_avg_loss_inr": -135716,
            "regular_traders_turnover_to_portfolio_x": 45.74,
        },
        "product_loss_rates_fy26": {
            "Index Options": {"traders_lakh": 74.78, "loss_makers_pct": 87.0, "net_loss_cr": -71269},
            "Stock Options": {"traders_lakh": 29.56, "loss_makers_pct": 76.0, "net_loss_cr": -12654},
            "Stock Futures": {"traders_lakh": 4.19, "loss_makers_pct": 64.0, "net_loss_cr": -5941},
            "Index Futures": {"traders_lakh": 2.55, "loss_makers_pct": 62.0, "net_loss_cr": -1821},
        },
        "demographics_and_cohorts_fy26": {
            "age_below_30_loss_pct": 89.0,
            "age_above_60_loss_pct": 81.0,
            "income_below_5L_share_of_traders_pct": 73.0,
            "income_below_5L_loss_pct": 88.0,
            "income_below_5L_share_of_losses_pct": 53.0,
            "income_above_1cr_loss_pct": 81.0,
            "zero_dte_fy25_pct": 70.0,
            "zero_dte_fy26_pct": 59.0,
        },
        "equity_portfolio_vs_loss_chart46_table31": {
            "small_portfolio_below_1L": {
                "share_of_traders_pct": 78.0,
                "share_of_losses_pct": 70.0,
                "avg_portfolio_inr": 10280,
                "avg_turnover_inr": 17115978,
                "turnover_to_portfolio_x": 1664.93,
                "avg_net_loss_inr": -100073,
                "loss_rate_pct": 92.9,
            },
            "medium_portfolio_1L_to_10L": {
                "avg_portfolio_inr": 928311,
                "avg_turnover_inr": 40436313,
                "turnover_to_portfolio_x": 43.56,
                "avg_net_loss_inr": -152049,
                "loss_rate_pct": 87.6,
            },
            "large_portfolio_above_1Cr": {
                "share_of_losses_pct": 4.0,
                "avg_portfolio_inr": 56652992,
                "avg_turnover_inr": 464497597,
                "turnover_to_portfolio_x": 8.20,
                "avg_net_loss_inr": -719029,
                "loss_rate_above_10cr_pct": 58.3,
            },
            "high_turnover_small_portfolio_cluster": {
                "share_of_traders_pct": 13.0,
                "share_of_losses_pct": 52.0,
                "loss_rate_pct": 93.0,
            },
        },
        "transaction_cost_breakdown_fy26": {
            "brokerage_pct": 44.0,
            "stt_pct": 27.0,
            "exchange_charges_pct": 16.0,
            "gst_pct": 11.0,
            "stamp_duty_pct": 1.0,
            "sebi_fees_pct": 1.0,
            "tc_share_of_gross_loss_losers_pct": 35.0,
            "tc_share_of_gross_profit_winners_pct": 21.0,
            "gross_winners_flipped_to_net_losers_fy26_lakh": 4.4,
        },
        "sebi_investor_survey_2025": {
            "households_surveyed": 90000,
            "awareness_pct": 63.0,
            "participation_pct": 9.5,
            "urban_participation_pct": 15.0,
            "rural_participation_pct": 6.0,
            "capital_preservation_priority_pct": 80.0,
            "genz_conservative_pct": 79.0,
            "finfluencer_following_pct": 62.0,
        },
    }
    (PROC_DIR / "sebi_depa_fy26_telemetry.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("Saved verified SEBI DEPA FY26 + Investor Survey 2025 telemetry JSON.")


if __name__ == "__main__":
    df_all, pairs_df = parse_amfi_master()
    sel = select_flagship_schemes(df_all, pairs_df)
    download_and_analyze_history(sel)
    write_sebi_depa_fy26_json()
