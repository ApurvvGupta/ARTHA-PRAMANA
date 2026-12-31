"""Export ARTHA-PRAMANA PPTX & DOCX to PDF via Microsoft Office COM, then render every slide/page to PNG."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pymupdf

ROOT = Path(os.environ.get("ARTHA_PRAMANA_ROOT") or Path(__file__).resolve().parents[2]) / "deliverables"
PPTX_PATH = ROOT / "NISM_Ideathon_2026_ARTHA_PRAMANA_Deck.pptx"
PPT_PDF = ROOT / "NISM_Ideathon_2026_ARTHA_PRAMANA_Deck.pdf"
DOCX_PATH = ROOT / "NISM_Ideathon_2026_ARTHA_PRAMANA_Report.docx"
DOC_PDF = ROOT / "NISM_Ideathon_2026_ARTHA_PRAMANA_Report.pdf"

SLIDE_PNG_DIR = ROOT / "rendered" / "slides"
PAGE_PNG_DIR = ROOT / "rendered" / "report"


def export_via_office_com() -> None:
    ps = f"""
$ErrorActionPreference = 'Stop'
function Invoke-ComRetry([scriptblock]$fn) {{
    for ($i = 0; $i -lt 12; $i++) {{
        try {{ return (& $fn) }}
        catch {{
            $msg = ($_ | Out-String) + $_.Exception.ToString()
            if (($msg -match '80010001|rejected|busy') -and $i -lt 11) {{
                Start-Sleep -Milliseconds 700
                continue
            }}
            throw
        }}
    }}
}}

$pptApp = New-Object -ComObject PowerPoint.Application
$pptApp.DisplayAlerts = 1
$pptApp.Visible = 1
$pres = $null
try {{
    $pres = Invoke-ComRetry {{ $pptApp.Presentations.Open('{PPTX_PATH}', $true, $false, $true) }}
    Invoke-ComRetry {{ $pres.SaveAs('{PPT_PDF}', 32) }} | Out-Null
    Start-Sleep -Milliseconds 600
}} finally {{
    if ($pres) {{ try {{ Invoke-ComRetry {{ $pres.Close() }} }} catch {{}} }}
    try {{ $pptApp.Quit() }} catch {{}}
}}

$wordApp = New-Object -ComObject Word.Application
$wordApp.Visible = $false
$doc = $null
try {{
    $doc = Invoke-ComRetry {{ $wordApp.Documents.Open('{DOCX_PATH}', $false, $true) }}
    Invoke-ComRetry {{ $doc.SaveAs([ref]'{DOC_PDF}', [ref]17) }} | Out-Null
}} finally {{
    if ($doc) {{ try {{ Invoke-ComRetry {{ $doc.Close($false) }} }} catch {{}} }}
    try {{ $wordApp.Quit() }} catch {{}}
}}
"""
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=90)
    if res.returncode != 0:
        raise RuntimeError(f"Office COM export failed:\n{res.stderr}\n{res.stdout}")
    print("Exported PDFs via PowerPoint & Word COM cleanly.")


def render_pdf_pages(pdf_path: Path, out_dir: Path, prefix: str) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()
    doc = pymupdf.open(str(pdf_path))
    for i, page in enumerate(doc, start=1):
        pix = page.get_pixmap(dpi=160)
        out_png = out_dir / f"{prefix}_{i:02d}.png"
        pix.save(str(out_png))
    n = len(doc)
    doc.close()
    print(f"Rendered {n} pages from {pdf_path.name} -> {out_dir}")
    return n


def main() -> None:
    export_via_office_com()
    n_slides = render_pdf_pages(PPT_PDF, SLIDE_PNG_DIR, "slide")
    n_pages = render_pdf_pages(DOC_PDF, PAGE_PNG_DIR, "page")
    print(f"SUMMARY: slides={n_slides}, report_pages={n_pages}")


if __name__ == "__main__":
    main()
