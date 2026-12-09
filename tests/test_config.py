from pathlib import Path

from resume_tailor.config import AppConfig, load_config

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
