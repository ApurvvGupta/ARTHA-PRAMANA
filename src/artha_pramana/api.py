"""FastAPI Industry Financial Advisory, AMFI 14k Search, Tax Optimizer, Time-Machine & Export Gateway."""

from __future__ import annotations

import base64
import csv
import io
import json
import os
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from .amfi_catalog import AMFICatalog
from .constraints_optimizer import GoalConstraintsOptimizer
from .forensics import PitchForensicsEngine
from .localization import SUPPORTED_LANGUAGES, UI_STRINGS
from .models import (
    FinfluencerForensicResult,
    FinfluencerPitchRequest,
    HouseholdProfile,
    OptimizationResponse,
    PortfolioXRayRequest,
    PortfolioXRayResult,
)
from .portfolio_xray import PortfolioXRayAuditor
from .simulator import BehavioralTimeMachine, ClientWorkspaceStore, render_ips_brief_html

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2])
INSIGHTS_JSON = ROOT / "data" / "processed" / "empirical_research_insights.json"
ANALYTICS_CSV = ROOT / "data" / "processed" / "fund_analytics_universe.csv"
STATIC_INDEX = Path(__file__).parent / "static" / "index.html"

app = FastAPI(
    title="ARTHA-PRAMANA v4.0 | Institutional Wealth, Quant CVaR-LP & ML Terminal",
    description="14,492 AMFI 38-Cat Master, Conformal ML Risk/RBSA Engine, CAMS PDF + FIFO Harvester, CVaR-LP & Compliance Vault",
    version="4.0.0",
)

catalog = AMFICatalog()
optimizer = GoalConstraintsOptimizer()
forensics = PitchForensicsEngine()
xray_auditor = PortfolioXRayAuditor(optimizer=optimizer, catalog=catalog, ml_engine=optimizer.ml_engine)
time_machine = BehavioralTimeMachine()
workspace_store = ClientWorkspaceStore()
_ANALYTICS_DF = optimizer.analytics
_INSIGHTS_CACHE: Dict[str, object] = json.loads(INSIGHTS_JSON.read_text(encoding="utf-8")) if INSIGHTS_JSON.exists() else {}


class StatementParseRequest(BaseModel):
    statement_text: str


class CasPdfUploadRequest(BaseModel):
    pdf_base64: str
    password: str = ""


class TimeMachineRequest(BaseModel):
    start_year: str = "2020"
    initial_lump_inr: float = 500_000.0
    monthly_sip_inr: float = 20_000.0
    monthly_fno_budget_inr: float = 15_000.0
    cash_equity_inr: float = 60_000.0
    fno_years: int = 10
    investor_age: int = 28


class SaveWorkspaceRequest(BaseModel):
    profile: HouseholdProfile


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    if STATIC_INDEX.exists():
        return HTMLResponse(STATIC_INDEX.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>ARTHA-PRAMANA v2.0 Workstation</h1><p>API Docs at /docs</p>")


@app.get("/health")
def health() -> Dict[str, object]:
    return {
        "status": "ok",
        "service": "artha-pramana",
        "version": "4.0.0",
        "amfi_schemes_master": int(len(catalog.universe)),
        "amfi_direct_regular_twins": int(len(catalog.pairs)),
        "deep_history_schemes": int(len(optimizer.analytics)),
        "last_amfi_sync": catalog.last_sync_timestamp,
    }


@app.get("/api/ml/insights")
def get_ml_insights() -> Dict[str, object]:
    return {
        "validation_metrics": optimizer.ml_engine.validation_metrics,
        "hidden_style_drift_alerts": optimizer.ml_engine.hidden_style_drift_alerts,
        "category_vol_multipliers": optimizer.ml_engine.category_vol_multipliers,
    }


@app.get("/api/i18n/pack")
def get_i18n_pack() -> Dict[str, object]:
    return {"languages": SUPPORTED_LANGUAGES, "strings": UI_STRINGS}


@app.post("/api/amfi/sync-live")
def sync_live_amfi() -> Dict[str, object]:
    return catalog.refresh_live_amfi_master()


@app.get("/api/amfi/categories")
def get_amfi_categories() -> List[Dict[str, object]]:
    return catalog.list_categories()


@app.get("/api/amfi/search")
def search_amfi(
    q: str = Query("", description="Scheme name, AMC, ISIN, or scheme code"),
    category: str = Query("", description="Optional SEBI category filter"),
    plan_type: str = Query("", description="Optional Direct or Regular filter"),
    limit: int = Query(20, ge=1, le=100),
) -> List[Dict[str, object]]:
    return catalog.search(q, limit=limit, category=category, plan_type=plan_type)


@app.get("/api/analytics/screener")
def get_analytics_screener(
    category: str = Query("", description="Optional SEBI category filter"),
    plan_type: str = Query("Direct", description="Direct or Regular or ALL"),
    limit: int = Query(50, ge=1, le=150),
) -> List[Dict[str, object]]:
    df = _ANALYTICS_DF
    if category:
        df = df[df["sebi_category"] == category]
    if plan_type in ("Direct", "Regular"):
        df = df[df["plan_type"] == plan_type]
    df = df.copy()
    df["sort_score"] = df["sortino"].fillna(0.0) - 0.04 * df["ulcer_index"].fillna(5.0)
    df = df.sort_values("sort_score", ascending=False).head(limit)
    records = df.where(pd.notnull(df), None).to_dict(orient="records")
    for r in records:
        prof = optimizer.ml_engine.get_scheme_ml_profile(r.get("scheme_code"))
        if prof:
            r["ml_pred_fwd_vol_12m_pct"] = prof["ml_pred_fwd_vol_12m_pct"]
            r["conformal_p90_crash_bound_pct"] = prof["conformal_p90_crash_bound_pct"]
            r["rbsa_mid_small_pct"] = (prof.get("rbsa_style") or {}).get("mid_small_pct")
            r["hidden_mid_small_drift"] = prof.get("hidden_mid_small_drift", False)
    return records


@app.post("/api/portfolio/parse-statement")
def parse_cas_statement(req: StatementParseRequest) -> Dict[str, object]:
    holdings = catalog.parse_statement_text(req.statement_text)
    return {"count": len(holdings), "holdings": holdings}


@app.post("/api/portfolio/upload-cas-pdf")
async def upload_cas_pdf(request: Request) -> Dict[str, object]:
    ctype = (request.headers.get("content-type") or "").lower()
    try:
        if "application/pdf" in ctype or "application/octet-stream" in ctype:
            pdf_bytes = await request.body()
            pwd = request.headers.get("x-cas-password", "")
        else:
            payload = await request.json()
            b64 = str(payload.get("pdf_base64", "")).split(",")[-1]
            pdf_bytes = base64.b64decode(b64)
            pwd = str(payload.get("password", ""))
        holdings = await run_in_threadpool(catalog.parse_cas_pdf, pdf_bytes, pwd)
        return {"count": len(holdings), "holdings": holdings}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse CAS PDF: {exc}") from exc


@app.get("/api/research/insights")
def get_research_insights() -> Dict[str, object]:
    return _INSIGHTS_CACHE


@app.get("/api/schemes/top")
def get_top_schemes(
    category: str = Query("Flexi Cap"),
    limit: int = Query(10, ge=1, le=30),
) -> List[Dict[str, object]]:
    df = _ANALYTICS_DF
    sub = df[(df["sebi_category"] == category) & (df["plan_type"] == "Direct")].copy()
    sub["score"] = sub["sortino"].fillna(0.0) - 0.04 * sub["ulcer_index"].fillna(5.0)
    sub = sub.sort_values("score", ascending=False).head(limit)
    return sub.where(pd.notnull(sub), None).to_dict(orient="records")


@app.post("/api/optimize/goals", response_model=OptimizationResponse)
def optimize_goals(profile: HouseholdProfile) -> OptimizationResponse:
    return optimizer.optimize(profile)


@app.post("/api/forensics/audit-pitch", response_model=FinfluencerForensicResult)
def audit_pitch(req: FinfluencerPitchRequest) -> FinfluencerForensicResult:
    return forensics.audit_pitch(req)


@app.post("/api/portfolio/xray", response_model=PortfolioXRayResult)
def audit_portfolio(req: PortfolioXRayRequest) -> PortfolioXRayResult:
    return xray_auditor.audit(req)


@app.post("/api/simulator/time-machine")
def run_time_machine(req: TimeMachineRequest) -> Dict[str, object]:
    market_replay = time_machine.replay_historical_market(
        start_year=req.start_year,
        initial_lump_inr=req.initial_lump_inr,
        monthly_sip_inr=req.monthly_sip_inr,
    )
    fno_vs_sip = time_machine.simulate_fno_vs_sip(
        monthly_budget_inr=req.monthly_fno_budget_inr,
        cash_equity_inr=req.cash_equity_inr,
        years=req.fno_years,
        investor_age=req.investor_age,
    )
    return {"market_replay": market_replay, "fno_vs_sip": fno_vs_sip}


@app.post("/api/workspace/save")
def save_client_workspace(req: SaveWorkspaceRequest) -> Dict[str, object]:
    opt_res = optimizer.optimize(req.profile)
    cid = workspace_store.save_plan(req.profile.investor_name, req.profile.model_dump(), opt_res.model_dump())
    return {"client_id": cid, "status": "saved"}


@app.get("/api/workspace/list")
def list_client_workspaces() -> List[Dict[str, object]]:
    return workspace_store.list_plans()


@app.get("/api/workspace/load/{client_id}")
def load_client_workspace(client_id: int) -> Dict[str, object]:
    res = workspace_store.load_plan(client_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Client workspace not found")
    return res


@app.post("/api/export/ips-html", response_class=HTMLResponse)
def export_ips_html(profile: HouseholdProfile) -> HTMLResponse:
    opt_res = optimizer.optimize(profile)
    return HTMLResponse(render_ips_brief_html(profile.model_dump(), opt_res.model_dump()))


@app.post("/api/export/migration-csv", response_class=PlainTextResponse)
def export_migration_csv(req: PortfolioXRayRequest) -> PlainTextResponse:
    res = xray_auditor.audit(req)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Scheme / Instrument", "Action", "Switch Amount (INR)", "Est. Tax (INR)", "Direct Twin Code", "Rationale"])
    for step in res.tax_smart_migration_plan:
        writer.writerow([
            step.get("scheme_name", ""),
            step.get("action", ""),
            step.get("switch_amount_inr", 0),
            step.get("estimated_tax_inr", 0),
            step.get("direct_twin_code", ""),
            step.get("rationale", ""),
        ])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")
