# ARTHA-PRAMANA — NISM Ideathon 2026

**Empirical, Tax- & Behavior-Aware Goal Intelligence Engine for Indian Investors & RIAs**  
*Aligned with NISM Ideathon 2026 Themes 1 (Informed Investing), 2 (Credible Risk/Return Info), and 4 (Financial Inclusion)*

## Core Architecture
- **14,492 Live AMFI Share Classes (38 SEBI Categories)** & **387,723 Daily Historical NAV Observations** (`1,571` matched Direct-vs-Regular twins)
- **Convex Multi-Constraint Goal Optimizer:** Black-Litterman + 8-segment piecewise-regularized Rockafellar-Uryasev `CVaR-LP` (`scipy.optimize.linprog` HiGHS) enforcing 6-month `85/15` Liquid-first emergency lock, Sec `50AA` Arbitrage edge, Sec `87A` Marginal Relief, `80CCD(2)` Basic+DA / `₹7.5L` Sec `17(2)(vii)` limits, `24M` Target-Date STP rules, and `-20% / -35%` crash stress testing
- **Portfolio X-Ray & FIFO Tax Harvester:** Local PyMuPDF AES/RC4 encrypted CAMS/KFintech CAS PDF ingestion with unit-FIFO redemption netting, `₹1.25L` Sec `112A` & Finance Act 2024 (`12m/24m` Gold ETF vs FoF) switch calendars, and **Sharpe RBSA** hidden Mid/Smallcap style-drift detection
- **Walk-Forward ML Risk Engine (370-Day Embargo):** Calibrated 12M forward volatility (`OOS R² = 0.400`) & Conformal `P90` crash bounds (`88.9%` empirical coverage), strictly excluding non-stationary return/crash timing
- **Multilingual Financial Inclusion:** Progressive-disclosure 5-view workstation supporting Advisor Mode & plain-language Citizen Mode across **10 Indian languages** (`English`, `Hindi`, `Bengali`, `Tamil`, `Telugu`, `Kannada`, `Marathi`, `Gujarati`, `Malayalam`, `Punjabi`)

## Quick Commands
```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe benchmarks\benchmark_hero.py
.\.venv\Scripts\uvicorn.exe artha_pramana.api:app --host 127.0.0.1 --port 8001
```
