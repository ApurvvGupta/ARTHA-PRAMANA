"""ARTHA-PRAMANA: Empirical, Tax- & Behavior-Aware Goal Intelligence Engine for Indian Investors & RIAs."""

from .amfi_catalog import AMFICatalog
from .constraints_optimizer import GoalConstraintsOptimizer
from .forensics import PitchForensicsEngine
from .ml_risk_engine import MLRiskAndStyleEngine
from .models import (
    ExistingHolding,
    FinfluencerForensicResult,
    FinfluencerPitchRequest,
    GoalAllocationBucket,
    GoalItem,
    HouseholdProfile,
    OptimizationResponse,
    PortfolioXRayRequest,
    PortfolioXRayResult,
    RiskTolerance,
    TaxRegime,
)
from .portfolio_xray import PortfolioXRayAuditor
from .research import run_all_empirical_research
from .simulator import BehavioralTimeMachine, ClientWorkspaceStore
from .tax_india import (
    compute_income_tax_new_regime,
    marginal_slab_rate,
    post_tax_nominal_cagr,
    post_tax_real_cagr,
    schedule_tax_smart_migration,
    sec50aa_arbitrage_advantage_bps,
)

__all__ = [
    "AMFICatalog",
    "BehavioralTimeMachine",
    "ClientWorkspaceStore",
    "ExistingHolding",
    "FinfluencerForensicResult",
    "FinfluencerPitchRequest",
    "GoalAllocationBucket",
    "GoalConstraintsOptimizer",
    "GoalItem",
    "HouseholdProfile",
    "MLRiskAndStyleEngine",
    "OptimizationResponse",
    "PitchForensicsEngine",
    "PortfolioXRayAuditor",
    "PortfolioXRayRequest",
    "PortfolioXRayResult",
    "RiskTolerance",
    "TaxRegime",
    "compute_income_tax_new_regime",
    "marginal_slab_rate",
    "post_tax_nominal_cagr",
    "post_tax_real_cagr",
    "run_all_empirical_research",
    "schedule_tax_smart_migration",
    "sec50aa_arbitrage_advantage_bps",
]
