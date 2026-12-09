import tempfile
from pathlib import Path

import pytest

from resume_tailor.profile import load_profile, EXAMPLE_PROFILE_PATH
from resume_tailor.render import (
    AVAILABLE_THEMES, build_rendercv_yaml, render_pdf, get_page_count, extract_text,
)


@pytest.fixture
def example_profile():
    return load_profile(EXAMPLE_PROFILE_PATH)


def test_build_rendercv_yaml_full(example_profile):
    data = build_rendercv_yaml(example_profile, draft=None, theme="classic")
    assert data["cv"]["name"] == "Alex Example"
    assert "experience" in data["cv"]["sections"]
    assert "skills" in data["cv"]["sections"]
    assert data["design"]["theme"] == "classic"


def test_build_rendercv_yaml_no_contact_leak(example_profile):
    data = build_rendercv_yaml(example_profile, draft=None, theme="classic")
    sections_str = str(data["cv"]["sections"])
    assert example_profile.contact.email not in sections_str
    assert example_profile.contact.phone not in sections_str


@pytest.mark.parametrize("theme", AVAILABLE_THEMES)
def test_render_pdf_all_themes(example_profile, theme, tmp_path):
    data = build_rendercv_yaml(example_profile, draft=None, theme=theme)
    pdf_path = render_pdf(data, tmp_path)
    assert pdf_path.exists()
    assert pdf_path.suffix == ".pdf"
    assert get_page_count(pdf_path) >= 1


def test_extract_text(example_profile, tmp_path):
    data = build_rendercv_yaml(example_profile, draft=None, theme="classic")
    pdf_path = render_pdf(data, tmp_path)
    text = extract_text(pdf_path)
    assert "Alex Example" in text
    assert "Acme Pay" in text
