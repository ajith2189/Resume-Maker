"""Load, validate, and sanitize the master profile."""

from __future__ import annotations

from pathlib import Path

import yaml

from resume_tailor.config import PROJECT_ROOT
from resume_tailor.models import MasterProfile

PROFILE_PATH = PROJECT_ROOT / "data" / "master_profile.yaml"
EXAMPLE_PROFILE_PATH = PROJECT_ROOT / "data" / "master_profile.example.yaml"


def load_profile(path: Path | str | None = None) -> MasterProfile:
    if path is None:
        path = PROFILE_PATH if PROFILE_PATH.exists() else EXAMPLE_PROFILE_PATH
    path = Path(path)
    with open(path) as f:
        raw = yaml.safe_load(f)
    return MasterProfile.model_validate(raw)


def validate_unique_ids(profile: MasterProfile) -> list[str]:
    """Return a list of error messages for duplicate IDs. Empty = valid."""
    seen: dict[str, str] = {}
    errors: list[str] = []

    def _check(id_val: str, source: str) -> None:
        if id_val in seen:
            errors.append(
                f"Duplicate ID '{id_val}': found in {seen[id_val]} and {source}"
            )
        else:
            seen[id_val] = source

    for sf in profile.summary_facts:
        _check(sf.id, f"summary_facts")

    for exp in profile.experience:
        _check(exp.id, f"experience '{exp.company}'")
        for b in exp.bullets:
            _check(b.id, f"experience '{exp.company}' bullet")

    for proj in profile.projects:
        _check(proj.id, f"project '{proj.name}'")
        for b in proj.bullets:
            _check(b.id, f"project '{proj.name}' bullet")

    for edu in profile.education:
        _check(edu.id, f"education '{edu.institution}'")

    for sk in profile.skills:
        _check(sk.id, f"skill '{sk.name}'")

    for cert in profile.certifications:
        _check(cert.id, f"certification '{cert.name}'")

    for aw in profile.awards:
        _check(aw.id, f"award '{aw.name}'")

    for lang in profile.languages:
        _check(lang.id, f"language '{lang.name}'")

    return errors


def sanitize(profile: MasterProfile) -> dict:
    """Return profile dict with contact block removed (safe to send to AI)."""
    data = profile.model_dump()
    data.pop("contact", None)
    return data


def get_all_ids(profile: MasterProfile) -> dict[str, str]:
    """Return a mapping of every ID to its type (for validation)."""
    ids: dict[str, str] = {}
    for sf in profile.summary_facts:
        ids[sf.id] = "summary_fact"
    for exp in profile.experience:
        ids[exp.id] = "experience"
        for b in exp.bullets:
            ids[b.id] = "bullet"
    for proj in profile.projects:
        ids[proj.id] = "project"
        for b in proj.bullets:
            ids[b.id] = "bullet"
    for edu in profile.education:
        ids[edu.id] = "education"
    for sk in profile.skills:
        ids[sk.id] = "skill"
    for cert in profile.certifications:
        ids[cert.id] = "certification"
    for aw in profile.awards:
        ids[aw.id] = "award"
    for lang in profile.languages:
        ids[lang.id] = "language"
    return ids


def get_bullet_by_id(profile: MasterProfile, bullet_id: str) -> dict | None:
    """Find a bullet by ID across experience and projects."""
    for exp in profile.experience:
        for b in exp.bullets:
            if b.id == bullet_id:
                return b.model_dump()
    for proj in profile.projects:
        for b in proj.bullets:
            if b.id == bullet_id:
                return b.model_dump()
    return None
