from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.yaml"
ENV_PATH = PROJECT_ROOT / ".env"


class Limits(BaseModel):
    summary_max_chars: int = 350
    bullet_max_chars: int = 200
    max_bullets_per_job: int = 5
    max_bullets_older_jobs: int = 2
    max_projects: int = 2
    max_skills: int = 14


class PriceInfo(BaseModel):
    input: float
    output: float


class AppConfig(BaseModel):
    model: str = "claude-opus-5-5"
    step_models: dict[str, str] = {}
    max_tokens: int = 8000
    thinking: bool = True
    max_revision_rounds: int = 2
    page_limit: int = 1
    paper_size: str = "a4"
    default_theme: str = "classic"
    limits: Limits = Limits()
    prices_per_million_tokens: dict[str, PriceInfo] = {
        "claude-opus-5-5": PriceInfo(input=4.0, output=20.0),
        "claude-sonnet-5-5": PriceInfo(input=2.0, output=10.0),
    }


def load_config(path: Path | str | None = None) -> AppConfig:
    path = Path(path) if path else CONFIG_PATH
    if not path.exists():
        return AppConfig()
    with open(path) as f:
        raw = yaml.safe_load(f) or {}
    return AppConfig.model_validate(raw)


def save_config(cfg: AppConfig, path: Path | str | None = None) -> None:
    path = Path(path) if path else CONFIG_PATH
    data = cfg.model_dump()
    with open(path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)


def load_env() -> None:
    load_dotenv(ENV_PATH)


def has_api_key() -> bool:
    load_env()
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def get_api_key() -> str | None:
    load_env()
    return os.environ.get("ANTHROPIC_API_KEY") or None


def save_api_key(key: str) -> None:
    lines: list[str] = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text().splitlines()
    new_lines = [ln for ln in lines if not ln.startswith("ANTHROPIC_API_KEY")]
    new_lines.append(f"ANTHROPIC_API_KEY={key}")
    ENV_PATH.write_text("\n".join(new_lines) + "\n")
    os.environ["ANTHROPIC_API_KEY"] = key


def remove_api_key() -> None:
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text().splitlines()
        lines = [ln for ln in lines if not ln.startswith("ANTHROPIC_API_KEY")]
        ENV_PATH.write_text("\n".join(lines) + "\n")
    os.environ.pop("ANTHROPIC_API_KEY", None)


def masked_api_key() -> str | None:
    key = get_api_key()
    if not key:
        return None
    return f"...{key[-4:]}"
