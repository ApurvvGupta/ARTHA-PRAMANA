# ARTHA-PRAMANA (NISM Ideathon 2026)

Tax- and risk-aware mutual fund goal planner and portfolio audit tool for Indian investors and SEBI Registered Investment Advisers (Themes 1, 2 and 4).

- **Live Deployed Web Application:** https://artha-pramana.onrender.com *(first load after idle may take ~45s on Render free tier)*
- **GitHub Repository:** https://github.com/ApurvvGupta/ARTHA-PRAMANA

**Team (Rajiv Gandhi Institute of Petroleum Technology, Bengaluru):**
- Apurv Gupta (Branch - Mathematics and Computing)
- Aditya Kumar Mishra (Branch - Computer Science and Engineering)
- Vanshika Somvanshi (Branch - Electronics Engineering)

## Key Features
- **Real AMFI & Regulatory Data:** Covers 14,492 mutual fund schemes across 38 SEBI categories, 1,571 matched Direct-vs-Regular twins, 387,723 daily historical NAV rows, and SEBI FY26 DEPA telemetry.
- **Constrained Goal Planner:** Uses Black-Litterman + CVaR linear optimization (SciPy HiGHS) across existing MF, EPF/PPF, and Section 80CCD(2) employer NPS balances, filling a 6-month emergency fund first and checking Rs. 5L DICGC bank limits and Sec 50AA tax rules.
- **CAS PDF X-Ray & Tax Harvester:** Locally parses encrypted CAMS/KFintech CAS PDF statements using PyMuPDF, tracks FIFO tax lots, detects overlapping holdings and style drift, and builds a Direct-plan switch `.CSV` inside the Rs. 1.25 lakh Sec 112A limit.
- **Time-Machine, Claim Checker & 10-Language Mode:** Stress-tests viral return claims across 3,000 real AMFI trajectories, replays 2018-2026 history, and translates Citizen mode into English, Hindi, Bengali, Tamil, Telugu, Kannada, Marathi, Gujarati, Malayalam, and Punjabi with audio playback.

## Quick Run Locally
```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe benchmarks\benchmark_hero.py
.\.venv\Scripts\uvicorn.exe artha_pramana.api:app --host 127.0.0.1 --port 8001
```

## Cloud Deployment
See [DEPLOY.md](DEPLOY.md) for Docker, Hugging Face Spaces, and Render setup (`Dockerfile`, `requirements.txt`, `render.yaml`, `Procfile`).
