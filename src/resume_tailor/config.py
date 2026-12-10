from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.yaml"
ENV_PATH = PROJECT_ROOT / ".env"

PROVIDERS = {
    "anthropic": {
        "label": "Anthropic (Claude)",
        "env_var": "ANTHROPIC_API_KEY",
        "placeholder": "sk-ant-...",
        "models": ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"],
        "test_model": "claude-haiku-5-5",
    },
    "openai": {
        "label": "OpenAI (GPT)",
        "env_var": "OPENAI_API_KEY",
        "placeholder": "sk-...",
        "models": ["gpt-4o", "gpt-4o-mini", "o1-mini", "o3-mini"],
        "test_model": "gpt-4o-mini",
    },
    "mistral": {
        "label": "Mistral AI",
        "env_var": "MISTRAL_API_KEY",
        "placeholder": "...",
        "models": ["mistral/mistral-large-latest", "mistral/mistral-medium-latest", "mistral/mistral-small-latest"],
        "test_model": "mistral/mistral-small-latest",
    },
    "groq": {
        "label": "Groq",
        "env_var": "GROQ_API_KEY",
        "placeholder": "gsk_...",
        "models": ["groq/llama-3.3-70b-versatile", "groq/llama-3.1-8b-instant", "groq/mixtral-8x7b-32768"],
        "test_model": "groq/llama-3.1-8b-instant",
    },
    "ollama": {
        "label": "Ollama (local)",
        "env_var": "",
        "placeholder": "",
        "models": ["ollama/llama3", "ollama/mistral", "ollama/codellama", "ollama/phi3"],
        "test_model": "ollama/llama3",
    },
    "huggingface": {
        "label": "Hugging Face",
        "env_var": "HUGGINGFACE_API_KEY",
        "placeholder": "hf_...",
        "models": ["huggingface/meta-llama/Meta-Llama-3-8B-Instruct", "huggingface/mistralai/Mistral-7B-Instruct-v0.2"],
        "test_model": "huggingface/meta-llama/Meta-Llama-3-8B-Instruct",
    },
    "openrouter": {
        "label": "OpenRouter",
        "env_var": "OPENROUTER_API_KEY",
        "placeholder": "sk-or-...",
        "models": ["openrouter/anthropic/claude-3.5-sonnet", "openrouter/openai/gpt-4o", "openrouter/meta-llama/llama-3-70b-instruct"],
        "test_model": "openrouter/meta-llama/llama-3-70b-instruct",
    },
    "custom": {
        "label": "Custom (OpenAI-compatible)",
        "env_var": "CUSTOM_LLM_API_KEY",
        "placeholder": "your-api-key",
        "models": [],
        "test_model": "",
    },
}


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
    provider: str = "anthropic"
    model: str = "claude-opus-5-5"
    custom_model: str = ""
    custom_base_url: str = ""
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
        "gpt-4o": PriceInfo(input=2.5, output=10.0),
        "gpt-4o-mini": PriceInfo(input=0.15, output=0.6),
    }

    def effective_model(self) -> str:
        if self.provider == "custom" and self.custom_model:
            return self.custom_model
        return self.model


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


def _env_var_for_provider(provider: str) -> str:
    return PROVIDERS.get(provider, {}).get("env_var", "")


def has_api_key(provider: str | None = None) -> bool:
    load_env()
    if provider is None:
        cfg = load_config()
        provider = cfg.provider
    if provider == "ollama":
        return True
    env_var = _env_var_for_provider(provider)
    if not env_var:
        return False
    return bool(os.environ.get(env_var))


def get_api_key(provider: str | None = None) -> str | None:
    load_env()
    if provider is None:
        cfg = load_config()
        provider = cfg.provider
    if provider == "ollama":
        return "not-needed"
    env_var = _env_var_for_provider(provider)
    if not env_var:
        return None
    return os.environ.get(env_var) or None


def save_api_key(key: str, provider: str | None = None) -> None:
    if provider is None:
        cfg = load_config()
        provider = cfg.provider
    env_var = _env_var_for_provider(provider)
    if not env_var:
        return
    lines: list[str] = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text().splitlines()
    new_lines = [ln for ln in lines if not ln.startswith(f"{env_var}=") and not ln.startswith(f"{env_var} =")]
    new_lines.append(f"{env_var}={key}")
    ENV_PATH.write_text("\n".join(new_lines) + "\n")
    os.environ[env_var] = key


def remove_api_key(provider: str | None = None) -> None:
    if provider is None:
        cfg = load_config()
        provider = cfg.provider
    env_var = _env_var_for_provider(provider)
    if not env_var:
        return
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text().splitlines()
        lines = [ln for ln in lines if not ln.startswith(f"{env_var}=") and not ln.startswith(f"{env_var} =")]
        ENV_PATH.write_text("\n".join(lines) + "\n")
    os.environ.pop(env_var, None)


def masked_api_key(provider: str | None = None) -> str | None:
    key = get_api_key(provider)
    if not key or key == "not-needed":
        return None
    return f"...{key[-4:]}"
