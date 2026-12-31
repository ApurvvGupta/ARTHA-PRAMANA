"""One-command Hugging Face Docker Space deployer + automatic PPT Live URL/PDF updater."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
CFG_PATH = ROOT / "deliverables" / "submission_config.json"


def _make_space_readme(orig_readme: str) -> str:
    frontmatter = (
        "---\n"
        "title: ARTHA-PRAMANA\n"
        "emoji: 📊\n"
        "colorFrom: blue\n"
        "colorTo: green\n"
        "sdk: docker\n"
        "app_port: 7860\n"
        "pinned: false\n"
        "---\n\n"
    )
    return frontmatter + orig_readme


def main() -> None:
    try:
        from huggingface_hub import HfApi
    except ImportError as exc:
        raise SystemExit(f"Install huggingface_hub in your Python environment first: {exc}")

    api = HfApi()
    try:
        info = api.whoami()
    except Exception as exc:
        raise SystemExit(f"Not logged into Hugging Face. Run 'hf auth login' first.\nDetails: {exc}")

    user = info.get("name")
    if not user:
        raise SystemExit("Could not resolve Hugging Face username from whoami().")

    space_id = f"{user}/artha-pramana"
    live_url = f"https://{user.lower().replace('_', '-')}-artha-pramana.hf.space"
    print(f"Creating/updating Hugging Face Docker Space: {space_id}")
    api.create_repo(repo_id=space_id, repo_type="space", space_sdk="docker", exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "space_bundle"
        stage.mkdir(parents=True, exist_ok=True)
        for item in ["Dockerfile", "requirements.txt", "pyproject.toml"]:
            shutil.copy2(ROOT / item, stage / item)
        orig_readme = (ROOT / "README.md").read_text(encoding="utf-8")
        (stage / "README.md").write_text(_make_space_readme(orig_readme), encoding="utf-8")

        shutil.copytree(
            ROOT / "src",
            stage / "src",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "reporting"),
        )
        shutil.copytree(
            ROOT / "data",
            stage / "data",
            ignore=shutil.ignore_patterns("ria_clients.sqlite*"),
        )

        print("Uploading application bundle to Hugging Face Space...")
        api.upload_folder(
            folder_path=str(stage),
            repo_id=space_id,
            repo_type="space",
            commit_message="Deploy ARTHA-PRAMANA FastAPI web app",
        )

    qr_out = ""
    try:
        import qrcode  # type: ignore

        qr_path = ROOT / "deliverables" / "charts" / "live_qr.png"
        qr_img = qrcode.make(live_url)
        qr_img.save(str(qr_path))
        qr_out = str(qr_path)
    except Exception:
        pass

    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CFG_PATH.write_text(
        json.dumps({"live_url": live_url, "qr_path": qr_out}, indent=2),
        encoding="utf-8",
    )
    print(f"Updated {CFG_PATH} with live_url={live_url}")

    py_exec = str(VENV_PY if VENV_PY.exists() else Path(sys.executable))
    subprocess.run([py_exec, str(ROOT / "src" / "reporting" / "build_ppt.py")], check=True)
    subprocess.run([py_exec, str(ROOT / "src" / "reporting" / "render_and_verify.py")], check=True)
    print(f"DONE! Live Space URL: https://huggingface.co/spaces/{space_id} | App URL: {live_url}")


if __name__ == "__main__":
    main()
