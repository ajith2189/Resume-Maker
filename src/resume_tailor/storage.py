"""Run folder management and JD hash cache."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from resume_tailor.config import PROJECT_ROOT
from resume_tailor.models import RunCost

RUNS_DIR = PROJECT_ROOT / "runs"


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:40]


def jd_hash(jd_text: str) -> str:
    return hashlib.sha256(jd_text.strip().encode()).hexdigest()[:16]


def create_run_dir(company: str, role: str, demo: bool = False) -> Path:
    slug = f"{date.today().isoformat()}-{_slugify(company)}-{_slugify(role)}"
    if demo:
        slug = f"DEMO-{slug}"
    run_dir = RUNS_DIR / slug

    counter = 0
    base = run_dir
    while run_dir.exists():
        counter += 1
        run_dir = Path(f"{base}-{counter}")

    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def save_step(run_dir: Path, step_name: str, data: dict | list) -> Path:
    path = run_dir / f"{step_name}.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)
    return path


def save_cost(run_dir: Path, cost: RunCost) -> Path:
    path = run_dir / "cost.json"
    with open(path, "w") as f:
        json.dump(cost.model_dump(), f, indent=2)
    return path


def load_step(run_dir: Path, step_name: str) -> dict | None:
    path = run_dir / f"{step_name}.json"
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def list_runs() -> list[Path]:
    if not RUNS_DIR.exists():
        return []
    runs = sorted(RUNS_DIR.iterdir(), reverse=True)
    return [r for r in runs if r.is_dir()]


def is_demo_run(run_dir: Path) -> bool:
    return run_dir.name.startswith("DEMO-")
