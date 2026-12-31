from __future__ import annotations

import json
import re
from pathlib import Path
import httpx
import pymupdf

RAW_DIR = Path(r"D:\NISM_Ideathon_2026_Hero\data\raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

# 1. Fetch & parse AMFI NAVAll.txt with category headers
nav_path = RAW_DIR / "amfi_nav_all.txt"
r = httpx.get("https://www.amfiindia.com/spages/NAVAll.txt", timeout=30, follow_redirects=True)
nav_path.write_text(r.text, encoding="utf-8")

cur_cat = ""
cur_amc = ""
rows = []
categories = set()
for line in r.text.splitlines():
    s = line.strip()
    if not s:
        continue
    if ";" not in s:
        if "Schemes(" in s or "Open Ended" in s or "Close Ended" in s or "Interval" in s:
            cur_cat = s
            categories.add(s)
        else:
            cur_amc = s
        continue
    parts = s.split(";")
    if parts[0].isdigit() and len(parts) >= 6:
        rows.append((parts[0], parts[1], parts[3], parts[4], parts[5], parts[6] if len(parts) > 6 else "", cur_cat, cur_amc))

print(f"Total valid scheme rows: {len(rows)} across {len(categories)} AMFI categories")
for c in sorted(categories)[:20]:
    print("  CAT:", c)

# 2. Probe api.mfapi.in on 2 sample Growth schemes from rows
samples = [x for x in rows if "Nifty 50 Index" in x[2] and "Direct" in x[2] or ("Parag Parikh Flexi Cap" in x[2] and "Direct" in x[2])]
if not samples:
    samples = [x for x in rows if "Direct Plan" in x[2] and "Growth" in x[2]][:3]
print("Sample codes:", [(s[0], s[2]) for s in samples[:3]])
for s in samples[:2]:
    mr = httpx.get(f"https://api.mfapi.in/mf/{s[0]}", timeout=20)
    print("MFAPI", s[0], mr.status_code, "points:", len(mr.json().get("data", [])), "meta:", mr.json().get("meta", {}))

# 3. Extract Table of Contents & key table captions from SEBI_EDS_FY26_Study.pdf
doc = pymupdf.open(r"D:\NISM_Ideathon_2026\docs\references\SEBI_EDS_FY26_Study.pdf")
for pno in range(min(12, len(doc))):
    txt = doc[pno].get_text()
    if any(k in txt for k in ("Table of Contents", "List of Tables", "Executive Summary", "Table ")):
        print(f"\n=== SEBI PDF Page {pno+1} ===")
        print(txt[:1600])
