# Deploying ARTHA-PRAMANA Live (Public Cloud URL for NISM Jury)

`ARTHA-PRAMANA` is container- and cloud-ready (`Dockerfile`, `requirements.txt`, `render.yaml`, `Procfile`, and OS-independent data paths). Because the backend runs FastAPI + SciPy (`HiGHS` CVaR-LP) + scikit-learn + PyMuPDF + SQLite (`~34 MB` curated AMFI data), deploy it to a Python/Docker host:

## Option 1: One-Command Deploy to Hugging Face Spaces (Recommended)
Free 16 GB RAM / 2 vCPU Docker Space, keeps your GitHub repository schedule private:
1. Sign in once from PowerShell:
   ```powershell
   hf auth login
   ```
2. Run our automated deploy and PDF updater script (creates the Space, uploads code + data, stamps the live URL into `deliverables/submission_config.json`, and regenerates your submission PDFs):
   ```powershell
   python D:\NISM_Ideathon_2026_Hero\scripts\publish_hf_space.py
   ```
3. Your live app URL will be `https://<your-hf-username>-artha-pramana.hf.space`.

## Option 2: Render.com (`render.yaml` Blueprint)
1. Push the application code (`src/`, `data/`, `requirements.txt`, `render.yaml`) to GitHub.
2. In Render Dashboard -> **New +** -> **Blueprint** -> connect your GitHub repository (`render.yaml` configures `pip install -r requirements.txt` and `uvicorn` on `$PORT`).
3. Put the deployed `https://...onrender.com` URL into `deliverables/submission_config.json` (`{"live_url": "https://..."}`) and re-run `build_ppt.py` + `render_and_verify.py`.
