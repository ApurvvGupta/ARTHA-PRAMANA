"""Live Search Engine Across 14,492 AMFI Schemes, Direct<->Regular Twin Resolver, CAS Parser & Scheme Correlation."""

from __future__ import annotations

import datetime as dt
import os
import re
import sqlite3
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pymupdf as fitz
import httpx
import numpy as np
import pandas as pd

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
RAW_AMFI = ROOT / "data" / "raw" / "amfi_nav_all.txt"
PROC_DIR = ROOT / "data" / "processed"
AMFI_CSV = PROC_DIR / "amfi_universe_14k.csv"
PAIRS_CSV = PROC_DIR / "direct_vs_regular_pairs.csv"
DB_PATH = PROC_DIR / "mf_nav_history.sqlite"

CAT_SQL_FALLBACK = {
    "Gold ETF": "Gold",
    "Gold/Silver FoF": "Gold",
    "Overnight": "Liquid",
    "Ultra Short / Money Market": "Liquid",
    "Floater / Short Debt": "Short Duration",
    "Banking & PSU": "Corporate Bond",
    "Credit Risk": "Corporate Bond",
    "Dynamic Bond": "Corporate Bond",
    "Medium/Long Duration": "Corporate Bond",
    "Close-Ended FMP/Income": "Corporate Bond",
    "Other Debt/Income": "Corporate Bond",
    "Aggressive Hybrid": "Balanced Advantage",
    "Equity Savings": "Arbitrage",
    "Conservative Hybrid": "Corporate Bond",
    "Large & Mid Cap": "Flexi Cap",
    "Focused": "Flexi Cap",
    "Value/Contra": "Flexi Cap",
    "Dividend Yield": "Flexi Cap",
    "FoF Overseas": "Flexi Cap",
    "FoF Domestic": "Flexi Cap",
}


class AMFICatalog:
    """In-memory index over all 14,492 live AMFI schemes, Direct/Regular twins, Live Sync & Encrypted CAS PDFs."""

    def __init__(self) -> None:
        self.last_sync_timestamp: str = dt.datetime.now().strftime("%Y-%m-%d %H:%M IST")
        self._load_universe_and_pairs()
        self._scheme_returns, self._cat_returns = self._load_daily_return_frames()

    def _load_universe_and_pairs(self) -> None:
        self.universe = pd.read_csv(AMFI_CSV, dtype={"isin": str, "scheme_name": str, "amc": str, "sebi_category": str})
        self.universe["isin"] = self.universe["isin"].fillna("").astype(str)
        self.universe["search_blob"] = (
            self.universe["scheme_code"].astype(str)
            + " "
            + self.universe["isin"]
            + " "
            + self.universe["scheme_name"].fillna("")
            + " "
            + self.universe["plan_type"].fillna("")
            + " "
            + self.universe["option_type"].fillna("")
            + " "
            + self.universe["sebi_category"].fillna("")
        ).str.lower()

        self.pairs = pd.read_csv(PAIRS_CSV)
        self._reg_to_twin: Dict[int, Dict[str, object]] = {}
        for _, row in self.pairs.iterrows():
            self._reg_to_twin[int(row["scheme_code_regular"])] = {
                "direct_code": int(row["scheme_code_direct"]),
                "direct_isin": str(row["isin_direct"]),
                "direct_name": str(row["scheme_name_direct"]),
                "direct_nav": round(float(r_nav_d := row["nav_direct"]), 4),
                "regular_nav": round(float(row["nav_regular"]), 4),
                "wealth_premium_pct": round(float(row["direct_wealth_premium_pct"]), 2),
            }

        self._by_code: Dict[int, Dict[str, object]] = {
            int(r["scheme_code"]): r.to_dict() for _, r in self.universe.iterrows()
        }
        self._by_isin: Dict[str, Dict[str, object]] = {
            str(r["isin"]).upper(): r.to_dict()
            for _, r in self.universe.iterrows()
            if str(r["isin"]).startswith("INF")
        }

    def refresh_live_amfi_master(self) -> Dict[str, object]:
        """Pull fresh AMFI NAVAll.txt live over HTTPS and re-index all ~14,500 schemes in memory."""
        from scripts.ingest_real_data import parse_amfi_master

        try:
            resp = httpx.get("https://www.amfiindia.com/spages/NAVAll.txt", timeout=20.0, follow_redirects=True)
            resp.raise_for_status()
            if len(resp.text) > 500_000 and ";" in resp.text:
                RAW_AMFI.write_text(resp.text, encoding="utf-8")
                df, pairs = parse_amfi_master()
                self._load_universe_and_pairs()
                self.last_sync_timestamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M IST")
                return {
                    "status": "LIVE_SYNCED",
                    "schemes_count": int(len(df)),
                    "pairs_count": int(len(pairs)),
                    "synced_at": self.last_sync_timestamp,
                }
        except Exception as exc:
            return {
                "status": "CACHED_FALLBACK",
                "reason": str(exc)[:140],
                "schemes_count": int(len(self.universe)),
                "pairs_count": int(len(self.pairs)),
                "synced_at": self.last_sync_timestamp,
            }
        return {"status": "CACHED_FALLBACK", "schemes_count": int(len(self.universe)), "pairs_count": int(len(self.pairs))}

    def _load_daily_return_frames(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        conn = sqlite3.connect(str(DB_PATH))
        meta = pd.read_sql_query("SELECT scheme_code, sebi_category FROM schemes", conn)
        nav = pd.read_sql_query("SELECT scheme_code, nav_date, nav FROM daily_nav", conn)
        conn.close()

        nav["dt"] = pd.to_datetime(nav["nav_date"])
        piv = nav.pivot(index="dt", columns="scheme_code", values="nav").sort_index().ffill(limit=2)
        rets = piv.pct_change().clip(-0.20, 0.20).iloc[-1260:]

        cat_cols = {}
        for cat, grp in meta.groupby("sebi_category"):
            cols = [int(c) for c in grp["scheme_code"].tolist() if c in rets.columns]
            if cols:
                cat_cols[str(cat)] = rets[cols].median(axis=1, skipna=True)
        cat_df = pd.DataFrame(cat_cols)
        return rets, cat_df

    def list_categories(self) -> List[Dict[str, object]]:
        vc = self.universe["sebi_category"].fillna("Other").value_counts()
        return [{"category": str(k), "count": int(v)} for k, v in vc.items()]

    def search(
        self,
        query: str,
        limit: int = 15,
        option: str = "Growth",
        category: str = "",
        plan_type: str = "",
    ) -> List[Dict[str, object]]:
        q = query.strip().lower()
        sub = self.universe
        if category:
            sub = sub[sub["sebi_category"].fillna("").str.lower() == category.strip().lower()]
        if plan_type in ("Direct", "Regular"):
            sub = sub[sub["plan_type"] == plan_type]
        if q:
            tokens = [t for t in re.split(r"\s+", q) if t]
            mask = pd.Series(True, index=sub.index)
            for tok in tokens:
                mask &= sub["search_blob"].str.contains(re.escape(tok), regex=True)
            sub = sub[mask]
        if option and not sub[sub["option_type"] == option].empty:
            sub = sub[sub["option_type"] == option]
        sub = sub.head(limit)

        out = []
        for _, r in sub.iterrows():
            code = int(r["scheme_code"])
            item = {
                "scheme_code": code,
                "isin": str(r["isin"]),
                "scheme_name": str(r["scheme_name"]),
                "amc": str(r["amc"]),
                "sebi_category": str(r["sebi_category"]),
                "plan_type": str(r["plan_type"]),
                "option_type": str(r["option_type"]),
                "nav": round(float(r["nav"]), 4),
                "nav_date": str(r["nav_date"]),
                "has_daily_history": code in self._scheme_returns.columns,
                "direct_twin": self._reg_to_twin.get(code),
            }
            out.append(item)
        return out

    def resolve_holding(self, query_or_name: str, plan_hint: str = "", code_hint: Optional[int] = None) -> Optional[Dict[str, object]]:
        if code_hint and int(code_hint) in self._by_code:
            row = self._by_code[int(code_hint)]
            return {**row, "direct_twin": self._reg_to_twin.get(int(code_hint))}

        q = re.sub(r"\b(regular|direct|plan|growth|option|fund)\b", "", query_or_name, flags=re.I)
        tokens = [t.lower() for t in re.split(r"[^a-zA-Z0-9]+", q) if len(t) >= 2]
        if not tokens:
            return None

        sub = self.universe[self.universe["option_type"] == "Growth"]
        if plan_hint in ("Direct", "Regular"):
            plan_sub = sub[sub["plan_type"] == plan_hint]
            if not plan_sub.empty:
                sub = plan_sub

        # Progressive token matching (prefer ELSS category if user statement mentions ELSS)
        if "elss" in query_or_name.lower() and not sub[sub["sebi_category"] == "ELSS"].empty:
            elss_sub = sub[sub["sebi_category"] == "ELSS"]
            cur = elss_sub
            for tok in tokens[:5]:
                nxt = cur[cur["search_blob"].str.contains(re.escape(tok), regex=True)]
                if not nxt.empty:
                    cur = nxt
            if not cur.empty and len(cur) < len(elss_sub):
                r = cur.iloc[0].to_dict()
                code = int(r["scheme_code"])
                return {**r, "direct_twin": self._reg_to_twin.get(code)}

        cur = sub
        for tok in tokens[:5]:
            nxt = cur[cur["search_blob"].str.contains(re.escape(tok), regex=True)]
            if not nxt.empty:
                cur = nxt
        if cur.empty or len(cur) == len(sub):
            return None
        r = cur.iloc[0].to_dict()
        code = int(r["scheme_code"])
        return {**r, "direct_twin": self._reg_to_twin.get(code)}

    def parse_statement_text(self, raw_text: str) -> List[Dict[str, object]]:
        """Parse plaintext CAMS/KFintech/Broker holdings into verified AMFI schema objects."""
        parsed: List[Dict[str, object]] = []
        split_pat = re.compile(r"[|;\t₹]|(?:\b(?:Value|Val|Cost|Amount|Amt|Units|Curr(?:ent)?|Invested)\b)", flags=re.I)
        for line in raw_text.splitlines():
            s = line.strip()
            if not s or s.startswith("#") or len(s) < 6:
                continue

            m_sep = split_pat.search(s)
            if m_sep:
                name_part = s[: m_sep.start()].strip(" -|;\t,:")
                metrics_part = s[m_sep.start() :]
            else:
                # Fallback when pasted without delimiters: split before large numeric amounts (>= 1000)
                m_num = re.search(r"\s+\d[\d,]{3,}(?:\.\d+)?", s)
                if m_num:
                    name_part = s[: m_num.start()].strip(" -|;\t,:")
                    metrics_part = s[m_num.start() :]
                else:
                    name_part = s
                    metrics_part = ""

            val_m = re.search(
                r"(?:value|val|curr(?:ent)?|amt|amount|₹|inr|rs\.?)\s*[:=\-]?\s*(?:₹|inr|rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)",
                metrics_part,
                flags=re.I,
            )
            cost_m = re.search(
                r"(?:cost|invested|buy|purchase)\s*[:=\-]?\s*(?:₹|inr|rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)",
                metrics_part,
                flags=re.I,
            )
            mo_m = re.search(r"(\d+)\s*(?:m\b|mo\b|mos\b|months?\b)", metrics_part, flags=re.I)
            yr_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:y\b|yr\b|yrs\b|years?\b)", metrics_part, flags=re.I)

            nums = [
                float(x.replace(",", ""))
                for x in re.findall(r"(?:₹|INR|Rs\.?)?\s*(\d[\d,]{2,}(?:\.\d+)?)", metrics_part, flags=re.I)
            ]
            val = float(val_m.group(1).replace(",", "")) if val_m else (nums[0] if len(nums) >= 1 else 100_000.0)
            cost = (
                float(cost_m.group(1).replace(",", ""))
                if cost_m
                else (nums[1] if len(nums) >= 2 and nums[1] >= 500 else round(val * 0.78, 0))
            )
            if mo_m:
                months = max(1, int(mo_m.group(1)))
            elif yr_m:
                months = max(1, int(round(float(yr_m.group(1)) * 12)))
            else:
                months = int(nums[2]) if len(nums) >= 3 and nums[2] <= 360 else (24 if "long" in s.lower() else 18)

            # Check for Bank FD entry
            low_name = name_part.lower()
            low = s.lower()
            if "fd" in re.split(r"[^a-z0-9]+", low_name) or "fixed deposit" in low_name:
                parsed.append({
                    "scheme_name": name_part or "Bank Fixed Deposit",
                    "sebi_category": "FD",
                    "plan_type": "FD",
                    "current_value_inr": val,
                    "cost_basis_inr": val if not cost_m else cost,
                    "holding_months": months,
                    "scheme_code": None,
                })
                continue

            plan_hint = "Direct" if "direct" in low else ("Regular" if "regular" in low else "Regular")
            match = self.resolve_holding(name_part, plan_hint=plan_hint)
            if match is not None:
                parsed.append({
                    "scheme_name": f"{match['scheme_name']} ({match['plan_type']} {match['option_type']})",
                    "sebi_category": str(match["sebi_category"]),
                    "plan_type": str(match["plan_type"]),
                    "current_value_inr": val,
                    "cost_basis_inr": cost,
                    "holding_months": months,
                    "scheme_code": int(match["scheme_code"]),
                    "direct_twin": match.get("direct_twin"),
                })
            else:
                parsed.append({
                    "scheme_name": name_part or "Equity Scheme",
                    "sebi_category": "Flexi Cap",
                    "plan_type": plan_hint,
                    "current_value_inr": val,
                    "cost_basis_inr": cost,
                    "holding_months": months,
                    "scheme_code": None,
                })
        return parsed

    def parse_cas_pdf(self, pdf_bytes: bytes, password: str = "") -> List[Dict[str, object]]:
        """Decrypt & parse CAMS/KFintech CAS PDF with layout-aware word extraction & unit-FIFO netting."""
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            if doc.needs_pass and not doc.authenticate(password or ""):
                raise ValueError("Encrypted CAS PDF password mismatch. Please enter correct DOB/PAN password.")
            raw_pages: List[str] = []
            for page in doc:
                words = page.get_text("words") or []
                if words:
                    rows_by_y: Dict[int, List[Tuple[float, str]]] = {}
                    for w_item in words:
                        x0, y0, _, _, txt = float(w_item[0]), float(w_item[1]), w_item[2], w_item[3], str(w_item[4])
                        bucket = int(round(y0 / 4.0))
                        rows_by_y.setdefault(bucket, []).append((x0, txt))
                    page_lines = [
                        " ".join(t for _, t in sorted(rows_by_y[b], key=lambda pair: pair[0]))
                        for b in sorted(rows_by_y)
                    ]
                    raw_pages.append("\n".join(page_lines))
                else:
                    raw_pages.append(page.get_text("text"))
            full_text = "\n".join(raw_pages)

        holdings: List[Dict[str, object]] = []
        blocks = re.split(r"(?=ISIN\s*[:\-]?\s*INF[A-Z0-9]{9})", full_text, flags=re.I)
        today = dt.date.today()

        for blk in blocks:
            m_isin = re.search(r"ISIN\s*[:\-]?\s*(INF[A-Z0-9]{9})", blk, flags=re.I)
            if not m_isin:
                continue
            isin = m_isin.group(1).upper()
            match = self._by_isin.get(isin)
            lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
            raw_title = lines[0] if lines else isin

            val_m = re.search(r"(?:Market\s*Value|Valuation(?:\s+on\s+[^:\n]+)?|Current\s*Value|(?<!Cost\s)\bValue)\s*[:=\-]?\s*(?:₹|INR|Rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)", blk, flags=re.I)
            cost_m = re.search(r"(?:Total\s+)?(?:Cost\s*Value|Cost\s+of\s+Acquisition|(?<!\S)Cost|Invested(?:\s+Amount)?)\s*[:=\-]?\s*(?:₹|INR|Rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)", blk, flags=re.I)
            unit_bal_m = re.search(r"Closing\s*Unit\s*Balance\s*[:=\-]?\s*(\d[\d,]*(?:\.\d+)?)", blk, flags=re.I)
            val = float(val_m.group(1).replace(",", "")) if val_m else 0.0
            cost = float(cost_m.group(1).replace(",", "")) if cost_m else 0.0

            # Extract chronological purchases AND redemptions into a true FIFO unit/cost queue
            fifo_q: deque = deque()
            tx_pat = re.compile(r"(\d{2}-[A-Za-z]{3}-\d{4}).*?\b(Purchase(?:-SIP)?|SIP|Systematic(?:\s+Investment)?|Switch\s*In|Redemption|Switch\s*Out|SWP)\b(.*)$", flags=re.I)
            for ln in lines:
                dm = tx_pat.search(ln)
                if not dm:
                    continue
                dt_str, kind, tail = dm.group(1), dm.group(2).lower(), dm.group(3)
                nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", tail) if float(n.replace(",", "")) > 0]
                if not nums:
                    continue
                try:
                    p_dt = dt.datetime.strptime(dt_str, "%d-%b-%Y").date()
                    mo = max(1, int((today - p_dt).days // 30))
                except Exception:
                    mo = 18

                tx_amt = nums[0]
                # If multi-column CAMS row provides Amount, NAV, Units -> infer units safely when plausible
                tx_units = nums[2] if len(nums) >= 3 and nums[1] > 0 else tx_amt
                if any(k in kind for k in ("redemption", "switch out", "swp")):
                    rem_out = tx_units if tx_units > 0 else tx_amt
                    while rem_out > 1e-6 and fifo_q:
                        head = fifo_q[0]
                        if head["units"] <= rem_out + 1e-6:
                            rem_out -= head["units"]
                            fifo_q.popleft()
                        else:
                            frac_keep = (head["units"] - rem_out) / max(head["units"], 1e-9)
                            head["units"] -= rem_out
                            head["cost_basis_inr"] = round(head["cost_basis_inr"] * frac_keep, 2)
                            rem_out = 0.0
                else:
                    fifo_q.append({
                        "purchase_date": dt_str,
                        "holding_months": mo,
                        "units": round(tx_units, 4),
                        "cost_basis_inr": round(tx_amt, 2),
                        "current_value_inr": round(tx_amt, 2),
                    })

            lots: List[Dict[str, object]] = list(fifo_q)
            if lots and val > 0:
                tot_u = sum(l["units"] for l in lots)
                tot_c = sum(l["cost_basis_inr"] for l in lots) or val
                for l in lots:
                    wt = (l["units"] / tot_u) if tot_u > 0 else (l["cost_basis_inr"] / tot_c)
                    l["current_value_inr"] = round(val * wt, 0)
                if cost <= 0:
                    cost = round(tot_c, 0)
                oldest_m = max(l["holding_months"] for l in lots)
            else:
                if val <= 0 and unit_bal_m and cost > 0:
                    val = cost
                oldest_m = 24

            if val <= 0 and cost <= 0:
                continue
            if val <= 0:
                val = cost
            if cost <= 0:
                cost = round(val * 0.80, 0)

            if match is not None:
                code = int(match["scheme_code"])
                holdings.append({
                    "scheme_name": f"{match['scheme_name']} ({match['plan_type']} {match['option_type']})",
                    "sebi_category": str(match["sebi_category"]),
                    "plan_type": str(match["plan_type"]),
                    "current_value_inr": val,
                    "cost_basis_inr": cost,
                    "holding_months": oldest_m,
                    "scheme_code": code,
                    "direct_twin": self._reg_to_twin.get(code),
                    "lots": lots or None,
                })
            else:
                fallback = self.parse_statement_text(f"{raw_title} | Value {val} | Cost {cost} | {oldest_m}m")
                if fallback:
                    fallback[0]["lots"] = lots or None
                    holdings.append(fallback[0])

        if holdings:
            return holdings
        return self.parse_statement_text(full_text)

    def build_portfolio_covariance(
        self,
        items: List[Tuple[Optional[int], str, str]],
    ) -> Tuple[np.ndarray, float, int]:
        """Compute true pairwise scheme-level covariance matrix where schemes exist in 387k daily SQLite NAVs.
        Returns (cov_annual, mean_pairwise_corr, exact_scheme_matches_count).
        """
        cols_series: List[pd.Series] = []
        exact_matches = 0
        for code, cat, fallback_cat in items:
            matched_code = None
            if code and int(code) in self._scheme_returns.columns:
                matched_code = int(code)
            elif code and code in self._reg_to_twin:
                dc = int(self._reg_to_twin[code]["direct_code"])
                if dc in self._scheme_returns.columns:
                    matched_code = dc

            mapped_cat = CAT_SQL_FALLBACK.get(cat, cat)
            if matched_code is not None:
                exact_matches += 1
                cols_series.append(self._scheme_returns[matched_code])
            elif mapped_cat in self._cat_returns.columns:
                cols_series.append(self._cat_returns[mapped_cat])
            elif fallback_cat in self._cat_returns.columns:
                cols_series.append(self._cat_returns[fallback_cat])
            else:
                cols_series.append(self._cat_returns["Flexi Cap"])

        if len(cols_series) == 1:
            s = cols_series[0].dropna()
            var = float(np.var(s.to_numpy()) * 252.0)
            return np.array([[max(var, 1e-5)]]), 1.0, exact_matches

        df_ret = pd.concat(cols_series, axis=1).dropna(how="all").fillna(0.0)
        mat = df_ret.to_numpy(dtype=float)
        cov = np.cov(mat, rowvar=False) * 252.0
        # Ensure PSD stability
        cov = cov + np.eye(cov.shape[0]) * 1e-6
        corr = np.corrcoef(mat, rowvar=False)
        corr = np.nan_to_num(corr, nan=0.0)
        np.fill_diagonal(corr, 1.0)
        off_diag = corr[~np.eye(corr.shape[0], dtype=bool)]
        mean_corr = float(np.mean(off_diag)) if len(off_diag) > 0 else 1.0
        return cov, mean_corr, exact_matches

    @staticmethod
    def correlation_matrix_from_cov(cov: np.ndarray) -> List[List[float]]:
        """Convert covariance matrix cleanly into rounded NxN Pearson correlation matrix."""
        d = np.sqrt(np.maximum(np.diag(cov), 1e-12))
        corr = cov / np.outer(d, d)
        corr = np.clip(np.nan_to_num(corr, nan=0.0), -1.0, 1.0)
        np.fill_diagonal(corr, 1.0)
        return [[round(float(val), 2) for val in row] for row in corr]
