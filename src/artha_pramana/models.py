"""Pydantic v2 Domain Models for ARTHA-PRAMANA: Constraints, Goals, Forensics & X-Ray."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class TaxRegime(str, Enum):
    NEW = "NEW"
    OLD = "OLD"


class RiskTolerance(str, Enum):
    CONSERVATIVE = "CONSERVATIVE"  # Max ~8-10% acceptable annual tail drawdown
    MODERATE = "MODERATE"          # Max ~14-18% acceptable annual tail drawdown
    GROWTH = "GROWTH"              # Max ~22-26% acceptable annual tail drawdown


class GoalItem(BaseModel):
    name: str
    horizon_years: float = Field(..., gt=0.1, le=40.0)
    target_amount_today_inr: float = Field(..., gt=0)
    inflation_rate_pct: float = Field(6.0, ge=0.0, le=18.0)  # e.g. 6.0 CPI, 8.0 higher-ed, 9.0 medical
    priority: str = Field("HIGH", description="CORE | HIGH | ASPIRATIONAL")


class HouseholdProfile(BaseModel):
    investor_name: str = "Retail Household"
    age: int = Field(34, ge=18, le=85)
    salaried: bool = True
    annual_taxable_income_inr: float = Field(1_800_000.0, ge=0.0)
    tax_regime: TaxRegime = TaxRegime.NEW
    monthly_expenses_inr: float = Field(60_000.0, ge=5_000.0)
    current_liquid_cash_inr: float = Field(150_000.0, ge=0.0)
    bank_fd_exposure_single_bank_inr: float = Field(0.0, ge=0.0)
    monthly_investable_surplus_inr: float = Field(45_000.0, ge=1_000.0)
    monthly_fno_allocation_inr: float = Field(0.0, ge=0.0)
    cash_equity_portfolio_inr: float = Field(50_000.0, ge=0.0)
    risk_tolerance: RiskTolerance = RiskTolerance.MODERATE
    max_tolerable_drawdown_pct: float = Field(16.0, ge=4.0, le=45.0)
    max_weighted_liquidity_days: float = Field(12.0, ge=1.0, le=60.0)
    annual_sip_stepup_pct: float = Field(0.0, ge=0.0, le=25.0)
    inflation_shock_pct: float = Field(0.0, ge=-3.0, le=6.0)
    existing_mf_corpus_inr: float = Field(0.0, ge=0.0)
    existing_epf_ppf_inr: float = Field(0.0, ge=0.0)
    existing_asset_mix_pct: Optional[Dict[str, float]] = None
    nps_employer_annual_inr: float = Field(0.0, ge=0.0)
    basic_da_annual_inr: Optional[float] = Field(None, ge=0.0)
    employer_epf_annual_inr: float = Field(0.0, ge=0.0)
    citizen_mode: bool = False
    language: str = "en"
    use_cvar_lp_solver: bool = True
    goals: List[GoalItem]


class ExistingHolding(BaseModel):
    scheme_name: str
    sebi_category: str
    plan_type: str = Field("Regular", description="Direct | Regular | FD")
    current_value_inr: float = Field(..., gt=0)
    cost_basis_inr: float = Field(..., ge=0)
    holding_months: int = Field(18, ge=0)
    scheme_code: Optional[int] = None
    lots: Optional[List[Dict[str, object]]] = None


class GoalAllocationBucket(BaseModel):
    goal_name: str
    horizon_years: float
    future_target_inr: float
    required_monthly_sip_inr: float
    allocated_monthly_sip_inr: float
    funding_probability_pct: float
    weights_pct: Dict[str, float]
    expected_gross_cagr_pct: float
    expected_post_tax_nominal_cagr_pct: float
    expected_post_tax_real_cagr_pct: float
    portfolio_cvar95_annual_pct: float
    effective_bets_neff: float
    weighted_liquidity_days: float
    pure_equity_pct: float = 0.0
    shortfall_stepup_sip_inr: float = 0.0
    seeded_existing_corpus_inr: float = 0.0
    maturity_glidepath_note: str = ""
    monte_carlo_percentiles_inr: Dict[str, float] = Field(default_factory=dict)
    recommended_schemes: List[Dict[str, object]]


class OptimizationResponse(BaseModel):
    marginal_tax_rate_pct: float
    emergency_buffer_required_inr: float
    emergency_buffer_gap_inr: float
    emergency_lock_applied: bool
    dicgc_warning: Optional[str]
    sec50aa_arbitrage_switch_bps: float
    fno_opportunity_cost_alert: Optional[Dict[str, object]]
    overall_portfolio_weights_pct: Dict[str, float]
    overall_post_tax_real_cagr_pct: float
    overall_gross_cagr_pct: float
    overall_cvar95_pct: float
    overall_max_dd_est_pct: float
    overall_effective_bets_neff: float
    overall_weighted_liquidity_days: float
    ips_readiness_score_0_100: int = 85
    executive_commentary: str = ""
    ten_yr_projected_net_wealth_inr: float = 0.0
    ten_yr_status_quo_wealth_inr: float = 0.0
    solver_engine: str = "Black-Litterman + Rockafellar-Uryasev CVaR-LP"
    nps_tax_saved_inr: float = 0.0
    total_existing_corpus_mapped_inr: float = 0.0
    crash_stress_scenarios: List[Dict[str, object]] = Field(default_factory=list)
    rebalance_drift_plan: Dict[str, object] = Field(default_factory=dict)
    constraints_audit: List[Dict[str, object]]
    goal_buckets: List[GoalAllocationBucket]


class FinfluencerPitchRequest(BaseModel):
    pitch_text: str
    claimed_annual_return_pct: Optional[float] = None
    claimed_horizon_years: float = Field(3.0, ge=0.25, le=30.0)
    asset_category_hint: Optional[str] = None
    investor_income_inr: float = 1_800_000.0
    is_regular_plan: bool = False
    is_fno_strategy: bool = False
    monthly_fno_capital_inr: float = 100_000.0


class FinfluencerForensicResult(BaseModel):
    credibility_score_0_100: int
    verdict: str  # CREDIBLE_EVIDENCE_BASED | EXAGGERATED_CHERRY_PICKED | SPECULATIVE_HIGH_LOSS_RISK
    matched_category: str
    claimed_nominal_cagr_pct: float
    empirical_median_gross_cagr_pct: float
    bootstrap_probability_achieving_claim_pct: float
    worst_historical_1y_pct: float
    category_max_drawdown_pct: float
    net_post_tax_post_ter_real_cagr_pct: float
    sebi_depa_loss_probability_pct: Optional[float] = None
    red_flags: List[str]
    plain_english_explanation: str
    return_quantiles_pct: Dict[str, float]


class PortfolioXRayRequest(BaseModel):
    investor_age: int = 34
    annual_income_inr: float = 1_800_000.0
    monthly_expenses_inr: float = 60_000.0
    liquid_cash_inr: float = 100_000.0
    holdings: List[ExistingHolding]
    recent_1y_top_chasing_switches: int = 2
    monthly_fno_trades: int = 0
    fno_annual_net_pnl_inr: float = 0.0


class PortfolioXRayResult(BaseModel):
    total_portfolio_value_inr: float
    annual_commission_leak_regular_inr: float
    ten_year_fee_drag_loss_inr: float
    overlap_effective_bets_neff: float
    overlap_diagnosis: str
    weighted_liquidity_days: float
    behavioral_scores_0_100: Dict[str, int]
    primary_behavioral_biases: List[str]
    tax_smart_migration_plan: List[Dict[str, object]]
    after_tax_real_uplift_bps: float
    correlation_labels: List[str] = Field(default_factory=list)
    correlation_matrix: List[List[float]] = Field(default_factory=list)
    asset_mix_pct: Dict[str, float] = Field(default_factory=dict)
    portfolio_health_score_0_100: int = 50
    waterfall_components: Dict[str, float] = Field(default_factory=dict)
    rbsa_style_warnings: List[Dict[str, object]] = Field(default_factory=list)
    ml_risk_warnings: List[Dict[str, object]] = Field(default_factory=list)
    portfolio_rbsa_style_pct: Dict[str, float] = Field(default_factory=dict)
    existing_category_mix_pct: Dict[str, float] = Field(default_factory=dict)
