from pathlib import Path

from resume_tailor.config import AppConfig, load_config, PROVIDERS

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


def test_load_config():
    cfg = load_config(CONFIG_PATH)
    assert isinstance(cfg, AppConfig)
    assert cfg.model == "claude-opus-5-5"
    assert cfg.page_limit == 1
    assert cfg.paper_size == "a4"
    assert cfg.default_theme == "classic"
    assert cfg.thinking is True
    assert cfg.max_revision_rounds == 2
    assert cfg.limits.bullet_max_chars == 200
    assert cfg.limits.max_skills == 14
    assert "claude-opus-5-5" in cfg.prices_per_million_tokens
    assert cfg.prices_per_million_tokens["claude-opus-5-5"].input == 4.0


def test_providers_registry():
    assert "anthropic" in PROVIDERS
    assert "openai" in PROVIDERS
    assert "mistral" in PROVIDERS
    assert "ollama" in PROVIDERS
    for prov_id, prov in PROVIDERS.items():
        assert "label" in prov
        assert "models" in prov


def test_effective_model():
    cfg = AppConfig(provider="anthropic", model="claude-opus-5-5")
    assert cfg.effective_model() == "claude-opus-5-5"
    cfg2 = AppConfig(provider="custom", custom_model="my-model")
    assert cfg2.effective_model() == "my-model"
