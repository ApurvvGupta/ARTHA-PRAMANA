"""Comprehensive v2.0 tests covering AMFI 14k Catalog, Monotonic Glidepath, Scheme X-Ray, Time-Machine, Exports & FastAPI."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artha_pramana import (
    AMFICatalog,
    BehavioralTimeMachine,
    ExistingHolding,
    FinfluencerPitchRequest,
    GoalConstraintsOptimizer,
    GoalItem,
    HouseholdProfile,
    PitchForensicsEngine,
    PortfolioXRayAuditor,
    PortfolioXRayRequest,
    RiskTolerance,
    compute_income_tax_new_regime,
    post_tax_nominal_cagr,
    sec50aa_arbitrage_advantage_bps,
)
from artha_pramana.api import app


def test_india_fy26_tax_slabs_and_sec50aa_arbitrage_dominance() -> None:
    mid_inc = compute_income_tax_new_regime(1_250_000.0, salaried=True)
    assert mid_inc["total_tax_inr"] == 0.0

    high_inc = compute_income_tax_new_regime(2_800_000.0, salaried=True)
    assert high_inc["marginal_rate_pct"] == 31.2

    adv_bps = sec50aa_arbitrage_advantage_bps(2_800_000.0)
    assert adv_bps >= 100.0

    arb_pt = post_tax_nominal_cagr(0.0725, "EQUITY", 3.0, 0.312, 3_000_000.0)
    debt_pt = post_tax_nominal_cagr(0.0725, "DEBT_50AA", 3.0, 0.312, 3_000_000.0)
    assert arb_pt > debt_pt + 0.01


def test_monotonic_horizon_scaling_and_constraints() -> None:
    opt = GoalConstraintsOptimizer()
    profile = HouseholdProfile(
        investor_name="Sharma Family",
        annual_taxable_income_inr=2_800_000.0,
        monthly_expenses_inr=75_000.0,
        current_liquid_cash_inr=350_000.0,
        bank_fd_exposure_single_bank_inr=750_000.0,
        monthly_investable_surplus_inr=95_000.0,
        monthly_fno_allocation_inr=12_000.0,
        cash_equity_portfolio_inr=60_000.0,
        risk_tolerance=RiskTolerance.MODERATE,
        max_tolerable_drawdown_pct=16.0,
        max_weighted_liquidity_days=12.0,
        goals=[
            GoalItem(name="Short House", horizon_years=2.5, target_amount_today_inr=600_000.0, inflation_rate_pct=6.0),
            GoalItem(name="Medium College", horizon_years=10.0, target_amount_today_inr=1_500_000.0, inflation_rate_pct=8.0),
            GoalItem(name="Long Retirement", horizon_years=20.0, target_amount_today_inr=5_000_000.0, inflation_rate_pct=6.0),
        ],
    )
    res = opt.optimize(profile)
    assert res.emergency_lock_applied is True
    assert res.dicgc_warning is not None
    assert res.fno_opportunity_cost_alert is not None
    assert 25 <= res.ips_readiness_score_0_100 <= 100
    assert res.ten_yr_projected_net_wealth_inr > res.ten_yr_status_quo_wealth_inr
    assert len(res.executive_commentary) > 40

    short_b = next(b for b in res.goal_buckets if b.goal_name == "Short House")
    med_b = next(b for b in res.goal_buckets if b.goal_name == "Medium College")
    long_b = next(b for b in res.goal_buckets if b.goal_name == "Long Retirement")

    assert short_b.weights_pct.get("Mid Cap", 0.0) == 0.0
    assert short_b.weights_pct.get("Small Cap", 0.0) == 0.0
    assert long_b.pure_equity_pct >= med_b.pure_equity_pct >= short_b.pure_equity_pct
    assert med_b.expected_post_tax_nominal_cagr_pct >= short_b.expected_post_tax_nominal_cagr_pct
    assert long_b.expected_post_tax_nominal_cagr_pct >= med_b.expected_post_tax_nominal_cagr_pct
    assert long_b.funding_probability_pct >= 60.0
    assert long_b.monte_carlo_percentiles_inr["P90"] > long_b.monte_carlo_percentiles_inr["P50"] > long_b.monte_carlo_percentiles_inr["P10"]

    # Step-up SIP stress check raises terminal median wealth!
    profile_step = profile.model_copy(update={"annual_sip_stepup_pct": 10.0})
    res_step = opt.optimize(profile_step)
    long_step = next(b for b in res_step.goal_buckets if b.goal_name == "Long Retirement")
    assert long_step.monte_carlo_percentiles_inr["P50"] > long_b.monte_carlo_percentiles_inr["P50"]


def test_amfi_14k_search_twins_and_cas_statement_parser() -> None:
    cat = AMFICatalog()
    assert len(cat.universe) >= 14000
    hits = cat.search("Nippon India Small Cap", limit=10)
    assert len(hits) >= 1

    cas = """HDFC Top 100 Fund - Regular Plan Growth | Value 450000 | Cost 340000 | 26m
SBI Bluechip Fund Regular Plan Growth | Value 380000 | Cost 310000 | 22m
SBI 2-Year Bank FD | Value 800000 | Cost 800000 | 14m"""
    parsed = cat.parse_statement_text(cas)
    assert len(parsed) == 3
    assert parsed[0]["current_value_inr"] == 450_000.0
    assert parsed[2]["plan_type"] == "FD"


def test_portfolio_xray_scheme_level_correlation_and_twins() -> None:
    auditor = PortfolioXRayAuditor()
    res = auditor.audit(
        PortfolioXRayRequest(
            annual_income_inr=2_400_000.0,
            recent_1y_top_chasing_switches=3,
            monthly_fno_trades=10,
            fno_annual_net_pnl_inr=-80_000.0,
            holdings=[
                ExistingHolding(scheme_name="Bandhan Large Cap Fund Regular Growth", sebi_category="Large Cap", plan_type="Regular", current_value_inr=500_000, cost_basis_inr=410_000, holding_months=24),
                ExistingHolding(scheme_name="Bandhan Flexi Cap Fund Regular Growth", sebi_category="Flexi Cap", plan_type="Regular", current_value_inr=450_000, cost_basis_inr=400_000, holding_months=18),
                ExistingHolding(scheme_name="Nippon India Small Cap Fund Regular Growth", sebi_category="Small Cap", plan_type="Regular", current_value_inr=400_000, cost_basis_inr=300_000, holding_months=8),
                ExistingHolding(scheme_name="SBI Long Term Equity Fund Regular ELSS", sebi_category="ELSS", plan_type="Regular", current_value_inr=250_000, cost_basis_inr=200_000, holding_months=18),
                ExistingHolding(scheme_name="Bank FD", sebi_category="FD", plan_type="FD", current_value_inr=700_000, cost_basis_inr=700_000, holding_months=14),
            ],
        )
    )
    assert res.annual_commission_leak_regular_inr > 10_000.0
    assert res.after_tax_real_uplift_bps > 100.0
    assert len(res.tax_smart_migration_plan) == 5
    assert any("ELSS_LOCKED" in str(step["action"]) for step in res.tax_smart_migration_plan)
    assert len(res.correlation_matrix) == 5 and len(res.correlation_matrix[0]) == 5
    assert sum(res.asset_mix_pct.values()) >= 99.0
    assert res.waterfall_components["annual_recoverable_edge_inr"] > 0


def test_finfluencer_bootstrap_and_historical_time_machine() -> None:
    eng = PitchForensicsEngine()
    hype = eng.audit_pitch(FinfluencerPitchRequest(pitch_text="Smallcap SIP gives guaranteed 28% CAGR over 3 years!", claimed_horizon_years=3.0))
    assert hype.verdict in ("EXAGGERATED_CHERRY_PICKED", "SPECULATIVE_HIGH_LOSS_RISK")
    assert hype.bootstrap_probability_achieving_claim_pct < 35.0

    tm = BehavioralTimeMachine()
    fno = tm.simulate_fno_vs_sip(monthly_budget_inr=15_000.0, cash_equity_inr=60_000.0, years=10, investor_age=28)
    assert fno["sebi_depa_loss_probability_pct"] == 92.9
    assert fno["wealth_opportunity_gap_inr"] > 2_000_000.0

    replay = tm.replay_historical_market(start_year="2020", initial_lump_inr=500_000.0, monthly_sip_inr=20_000.0)
    assert len(replay["dates"]) >= 12
    assert replay["terminal_artha_inr"] > replay["terminal_fd_inr"]
    assert len(replay["artha_drawdown_series_pct"]) == len(replay["dates"])


def test_fastapi_v4_workstation_persistence_ml_and_cas_pdf() -> None:
    client = TestClient(app)
    h = client.get("/health").json()
    assert h["version"] == "4.0.0"
    assert h["amfi_schemes_master"] >= 14000
    assert client.get("/").status_code == 200
    assert len(client.get("/api/amfi/search?q=Parag%20Parikh&limit=5").json()) >= 1
    assert len(client.get("/api/amfi/categories").json()) >= 30

    ml_ins = client.get("/api/ml/insights").json()
    val = ml_ins["validation_metrics"]
    assert val["vol_12m_ensemble_oos_r2"] > 0.30
    assert val["conformal_p90_coverage_pct"] >= 80.0
    assert len(ml_ins["hidden_style_drift_alerts"]) >= 3

    scr = client.get("/api/analytics/screener?category=Flexi%20Cap&limit=5").json()
    assert len(scr) >= 1 and "ml_pred_fwd_vol_12m_pct" in scr[0]

    prof_json = {
        "investor_name": "Pytest v4 Client IPS",
        "annual_taxable_income_inr": 2400000,
        "monthly_expenses_inr": 65000,
        "current_liquid_cash_inr": 400000,
        "monthly_investable_surplus_inr": 80000,
        "existing_mf_corpus_inr": 600000,
        "existing_epf_ppf_inr": 400000,
        "nps_employer_annual_inr": 200000,
        "use_cvar_lp_solver": True,
        "goals": [
            {"name": "Near Goal", "horizon_years": 3, "target_amount_today_inr": 600000, "inflation_rate_pct": 6.0},
            {"name": "College", "horizon_years": 12, "target_amount_today_inr": 1500000, "inflation_rate_pct": 8.0},
        ],
    }
    opt_r = client.post("/api/optimize/goals", json=prof_json).json()
    assert "CVaR-LP" in opt_r["solver_engine"]
    assert opt_r["nps_tax_saved_inr"] > 40000.0
    assert opt_r["total_existing_corpus_mapped_inr"] == 1000000.0
    assert len(opt_r["crash_stress_scenarios"]) == 2
    assert opt_r["rebalance_drift_plan"]["strategy"] == "ZERO_SELL_INFLOW_REBALANCE"

    save_r = client.post("/api/workspace/save", json={"profile": prof_json})
    assert save_r.status_code == 200
    cid = save_r.json()["client_id"]
    assert client.get(f"/api/workspace/load/{cid}").status_code == 200
    bk = client.get("/api/workspace/list").json()
    assert any(row["client_id"] == cid and len(str(row.get("compliance_sha256", ""))) >= 16 and row.get("compliance_sha256") != "LEGACY-PLAN" for row in bk)

    ips_r = client.post("/api/export/ips-html", json=prof_json)
    assert ips_r.status_code == 200 and "Investment Policy Statement" in ips_r.text

    csv_r = client.post(
        "/api/export/migration-csv",
        json={"annual_income_inr": 2000000, "holdings": [{"scheme_name": "Bank FD", "sebi_category": "FD", "plan_type": "FD", "current_value_inr": 500000, "cost_basis_inr": 500000, "holding_months": 14}]},
    )
    assert csv_r.status_code == 200 and "Scheme / Instrument" in csv_r.text


def test_v4_finance_act_2024_lots_ml_rbsa_and_encrypted_cas_pdf() -> None:
    import base64
    import datetime as dt
    import pymupdf
    from artha_pramana.ml_risk_engine import MLRiskAndStyleEngine
    from artha_pramana.tax_india import (
        capital_gains_surcharge_rate,
        compute_nps_80ccd2_tax_saved,
        schedule_tax_smart_migration,
    )

    # 1. Sec 87A Marginal Relief, HNI CG Surcharge (15% cap), Basic+DA 80CCD(2) & Sec 17(2)(vii) 7.5L cap
    mr = compute_income_tax_new_regime(1_285_000.0, salaried=True)  # taxable = 12,10,000
    assert mr["marginal_relief_applied"] is True
    assert mr["total_tax_inr"] == 10_400.0
    assert capital_gains_surcharge_rate(25_000_000.0) == 0.15

    nps_default = compute_nps_80ccd2_tax_saved(2_800_000.0, 300_000.0, salaried=True)  # 50% Basic = 14L -> 14% = 1.96L
    assert nps_default["eligible_deduction_inr"] == 196_000.0 and nps_default["tax_saved_inr"] == 61_152.0
    nps_high_basic = compute_nps_80ccd2_tax_saved(2_800_000.0, 300_000.0, salaried=True, basic_da_annual_inr=2_200_000.0)
    assert nps_high_basic["tax_saved_inr"] >= 85_000.0
    nps_sec17 = compute_nps_80ccd2_tax_saved(2_800_000.0, 300_000.0, salaried=True, basic_da_annual_inr=2_200_000.0, employer_epf_annual_inr=600_000.0)
    assert nps_sec17["eligible_deduction_inr"] == 150_000.0

    mig = schedule_tax_smart_migration(
        [
            {"scheme_name": "Nippon Gold ETF Regular", "sebi_category": "Gold ETF", "plan_type": "Regular", "current_value_inr": 300_000, "cost_basis_inr": 220_000, "holding_months": 15},
            {"scheme_name": "SBI Gold FoF Regular", "sebi_category": "Gold/Silver FoF", "plan_type": "Regular", "current_value_inr": 300_000, "cost_basis_inr": 240_000, "holding_months": 18},
            {"scheme_name": "Flat New Equity Regular", "sebi_category": "Flexi Cap", "plan_type": "Regular", "current_value_inr": 200_000, "cost_basis_inr": 205_000, "holding_months": 6},
            {
                "scheme_name": "Split SIP Flexi Cap Regular",
                "sebi_category": "Flexi Cap",
                "plan_type": "Regular",
                "current_value_inr": 400_000,
                "cost_basis_inr": 300_000,
                "holding_months": 24,
                "lots": [
                    {"purchase_date": "01-Jan-2023", "holding_months": 30, "cost_basis_inr": 150_000, "current_value_inr": 220_000},
                    {"purchase_date": "01-May-2026", "holding_months": 7, "cost_basis_inr": 150_000, "current_value_inr": 180_000},
                ],
            },
        ],
        marginal_slab=0.312,
    )
    assert mig[0]["action"] == "SWITCH_TO_DIRECT_FOF_OR_ETF"
    assert "WAIT_" in mig[1]["action"] and "24M_LTCG" in mig[1]["action"]
    assert mig[2]["action"] == "SWITCH_10PCT_EXIT_FREE_NOW"
    assert mig[3]["action"] == "FIFO_PARTIAL_LTCG_SWITCH"

    # 2. Emergency 85/15 Liquid-First Split + Maturity STP Note + Pure Direct Scheme Selection
    opt = GoalConstraintsOptimizer()
    idx_picks = opt._top_schemes_for_category("Index/ETF", 3)
    assert all("midcap" not in str(p["scheme_name"]).lower() for p in idx_picks)
    mig_young_fifo = schedule_tax_smart_migration(
        [
            {
                "scheme_name": "Young SIP Flexi Regular",
                "sebi_category": "Flexi Cap",
                "plan_type": "Regular",
                "current_value_inr": 150_000,
                "cost_basis_inr": 120_000,
                "holding_months": 24,  # Deliberate fallback trap: all real SIP lots are only 7m old
                "lots": [{"purchase_date": "01-May-2026", "holding_months": 7, "cost_basis_inr": 120_000, "current_value_inr": 150_000}],
            }
        ],
        marginal_slab=0.312,
    )
    assert "WAIT_6_MONTHS" in str(mig_young_fifo[0]["action"])
    opt_res = opt.optimize(
        HouseholdProfile(
            annual_taxable_income_inr=2_800_000,
            monthly_expenses_inr=75_000,
            current_liquid_cash_inr=200_000,
            monthly_investable_surplus_inr=90_000,
            goals=[GoalItem(name="Retire", horizon_years=20.0, target_amount_today_inr=5_000_000)],
        )
    )
    em_b = next(b for b in opt_res.goal_buckets if "Emergency" in b.goal_name)
    ret_b = next(b for b in opt_res.goal_buckets if b.goal_name == "Retire")
    assert em_b.weights_pct.get("Liquid", 0.0) >= 85.0
    assert "24M" in ret_b.maturity_glidepath_note

    # 3. ML Risk & RBSA Style-Drift Auditor
    ml = MLRiskAndStyleEngine()
    assert len(ml.scheme_profiles) >= 120
    drift_code = int(ml.hidden_style_drift_alerts[0]["scheme_code"])
    drift_prof = ml.get_scheme_ml_profile(drift_code)
    assert drift_prof is not None and drift_prof["hidden_mid_small_drift"] is True

    aud = PortfolioXRayAuditor()
    xray = aud.audit(
        PortfolioXRayRequest(
            holdings=[
                ExistingHolding(
                    scheme_name=str(drift_prof["scheme_name"]),
                    sebi_category=str(drift_prof["sebi_category"]),
                    plan_type=str(drift_prof["plan_type"]),
                    current_value_inr=500_000,
                    cost_basis_inr=400_000,
                    holding_months=24,
                    scheme_code=drift_code,
                )
            ]
        )
    )
    assert len(xray.rbsa_style_warnings) == 1
    assert len(xray.ml_risk_warnings) >= 1 and "ml_pred_fwd_vol_12m_pct" in xray.ml_risk_warnings[0]

    # 4. Encrypted CAMS CAS PDF Decryption + Partial Redemption Unit-FIFO Netting + Raw Binary Upload
    cat = AMFICatalog()
    sample_row = cat.search("HDFC Flexi Cap", plan_type="Regular", limit=1)[0]
    old_dt = (dt.date.today() - dt.timedelta(days=600)).strftime("%d-%b-%Y")
    new_dt = (dt.date.today() - dt.timedelta(days=120)).strftime("%d-%b-%Y")
    red_dt = (dt.date.today() - dt.timedelta(days=30)).strftime("%d-%b-%Y")
    cas_body = (
        f"{sample_row['scheme_name']} (Regular Plan)\n"
        f"ISIN: {sample_row['isin']}\n"
        f"{old_dt} Purchase-SIP 100000 100.0 1000.0\n"
        f"{new_dt} Systematic Investment 100000 100.0 1000.0\n"
        f"{red_dt} Redemption 50000 100.0 500.0\n"
        f"Closing Unit Balance: 1500.000\n"
        f"Valuation on 04-Dec-2026: Rs. 200,000  Total Cost Value: Rs. 150,000\n"
    )
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 60), cas_body)
    enc_bytes = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_128, user_pw="PAN1990", owner_pw="OWNER123")
    doc.close()

    client = TestClient(app)
    b64 = base64.b64encode(enc_bytes).decode("ascii")
    bad_r = client.post("/api/portfolio/upload-cas-pdf", json={"pdf_base64": b64, "password": "WRONG"})
    assert bad_r.status_code == 400
    # Verify BOTH raw binary application/pdf stream AND legacy JSON base64
    raw_r = client.post("/api/portfolio/upload-cas-pdf", content=enc_bytes, headers={"Content-Type": "application/pdf", "X-Cas-Password": "PAN1990"})
    assert raw_r.status_code == 200
    parsed = raw_r.json()["holdings"]
    assert len(parsed) == 1 and parsed[0]["scheme_code"] == sample_row["scheme_code"]
    assert parsed[0]["current_value_inr"] == 200_000.0 and parsed[0]["cost_basis_inr"] == 150_000.0
    assert parsed[0]["lots"] is not None and len(parsed[0]["lots"]) == 2
    assert parsed[0]["lots"][0]["units"] == 500.0  # Oldest lot consumed 500 units via FIFO redemption!


def test_v4_multilingual_citizen_and_closed_loop_cas_to_goal() -> None:
    client = TestClient(app)
    i18n = client.get("/api/i18n/pack").json()
    expected_langs = {"en", "hi", "bn", "ta", "te", "kn", "mr", "gu", "ml", "pa"}
    assert expected_langs.issubset(set(i18n["languages"].keys()))
    for code in expected_langs:
        assert len(i18n["strings"][code]["nav_goals"]) >= 4
        assert len(i18n["strings"][code].get("btn_listen", "")) >= 2
        assert len(i18n["strings"][code].get("rbsa_title_cit", "")) >= 6

    # Check Portfolio X-Ray RBSA Footprint + Category Mix export for Closed-Loop Optimization
    aud = PortfolioXRayAuditor()
    cat = AMFICatalog()
    drift_code = int(aud.ml_engine.hidden_style_drift_alerts[0]["scheme_code"])
    drift_row = cat._by_code[drift_code]
    xray = aud.audit(
        PortfolioXRayRequest(
            holdings=[
                ExistingHolding(
                    scheme_name=str(drift_row["scheme_name"]),
                    sebi_category=str(drift_row["sebi_category"]),
                    plan_type=str(drift_row["plan_type"]),
                    current_value_inr=600_000,
                    cost_basis_inr=450_000,
                    holding_months=24,
                    scheme_code=drift_code,
                )
            ]
        )
    )
    assert xray.portfolio_rbsa_style_pct.get("Mid & Small Cap", 0.0) >= 35.0
    assert len(xray.existing_category_mix_pct) >= 1

    # Pass X-Ray mix + Citizen Hindi mode into Goal Optimizer
    r = client.post(
        "/api/optimize/goals",
        json={
            "investor_name": "Vernacular Family",
            "annual_taxable_income_inr": 1_800_000,
            "monthly_expenses_inr": 60_000,
            "current_liquid_cash_inr": 400_000,
            "monthly_investable_surplus_inr": 65_000,
            "existing_mf_corpus_inr": 600_000,
            "existing_asset_mix_pct": xray.existing_category_mix_pct,
            "citizen_mode": True,
            "language": "hi",
            "goals": [{"name": "Child Edu", "horizon_years": 10.0, "target_amount_today_inr": 1_500_000}],
        },
    ).json()
    assert r["rebalance_drift_plan"]["baseline_source"] == "PARSED_CAS_HOLDINGS"
    assert "CVaR-LP" not in r["executive_commentary"]
    assert "सरल सारांश" in r["executive_commentary"]
    assert all(len(b["recommended_schemes"]) == 0 for b in r["goal_buckets"])

    # Spot-check Bengali, Tamil, Telugu, Kannada Citizen summaries
    for code, marker in [("bn", "সহজ সারসংক্ষেপ"), ("ta", "எளிய சுருக்கம்"), ("te", "సరళ సారాంశం"), ("kn", "ಸರಳ ಸಾರಾಂಶ")]:
        resp = client.post(
            "/api/optimize/goals",
            json={
                "annual_taxable_income_inr": 1_500_000,
                "monthly_expenses_inr": 50_000,
                "current_liquid_cash_inr": 350_000,
                "monthly_investable_surplus_inr": 50_000,
                "citizen_mode": True,
                "language": code,
                "goals": [{"name": "Goal", "horizon_years": 8.0, "target_amount_today_inr": 1_000_000}],
            },
        ).json()
        assert marker in resp["executive_commentary"]
