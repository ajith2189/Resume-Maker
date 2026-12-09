"""Local (non-AI) verification checks for resume drafts."""

from __future__ import annotations

import re

from resume_tailor.config import AppConfig
from resume_tailor.models import Draft, MasterProfile
from resume_tailor.profile import get_all_ids


def run_local_checks(draft: Draft, profile: MasterProfile, cfg: AppConfig) -> list[dict]:
    """Run all local checks. Returns list of issue dicts (empty = all passed)."""
    issues: list[dict] = []
    issues.extend(_check_source_ids(draft, profile))
    issues.extend(_check_bullet_length(draft, cfg))
    issues.extend(_check_banned_phrases(draft, profile))
    issues.extend(_check_numbers(draft, profile))
    return issues


def _check_source_ids(draft: Draft, profile: MasterProfile) -> list[dict]:
    known = get_all_ids(profile)
    issues = []

    for sid in draft.summary.source_ids:
        if sid not in known:
            issues.append({
                "location": "summary",
                "problem": "unknown_source_id",
                "detail": f"Source ID '{sid}' not found in profile",
            })

    for de in draft.experience:
        if de.job_id not in known:
            issues.append({
                "location": f"experience/{de.job_id}",
                "problem": "unknown_source_id",
                "detail": f"Job ID '{de.job_id}' not found in profile",
            })
        for db in de.bullets:
            for sid in db.source_ids:
                if sid not in known:
                    issues.append({
                        "location": f"experience/{de.job_id}/bullet",
                        "problem": "unknown_source_id",
                        "detail": f"Source ID '{sid}' not found in profile",
                    })

    for dp in draft.projects:
        if dp.project_id not in known:
            issues.append({
                "location": f"project/{dp.project_id}",
                "problem": "unknown_source_id",
                "detail": f"Project ID '{dp.project_id}' not found in profile",
            })
        for db in dp.bullets:
            for sid in db.source_ids:
                if sid not in known:
                    issues.append({
                        "location": f"project/{dp.project_id}/bullet",
                        "problem": "unknown_source_id",
                        "detail": f"Source ID '{sid}' not found in profile",
                    })

    for sg in draft.skills:
        for sid in sg.skill_ids:
            if sid not in known:
                issues.append({
                    "location": f"skills/{sg.group_name}",
                    "problem": "unknown_source_id",
                    "detail": f"Skill ID '{sid}' not found in profile",
                })

    return issues


def _check_bullet_length(draft: Draft, cfg: AppConfig) -> list[dict]:
    max_len = cfg.limits.bullet_max_chars
    issues = []
    for de in draft.experience:
        for db in de.bullets:
            if len(db.text) > max_len:
                issues.append({
                    "location": f"experience/{de.job_id}/bullet",
                    "problem": "too_long",
                    "detail": f"Bullet is {len(db.text)} chars (max {max_len}): '{db.text[:60]}...'",
                })
    for dp in draft.projects:
        for db in dp.bullets:
            if len(db.text) > max_len:
                issues.append({
                    "location": f"project/{dp.project_id}/bullet",
                    "problem": "too_long",
                    "detail": f"Bullet is {len(db.text)} chars (max {max_len}): '{db.text[:60]}...'",
                })
    return issues


def _check_banned_phrases(draft: Draft, profile: MasterProfile) -> list[dict]:
    banned = [bp.lower() for bp in profile.style.banned_phrases]
    if not banned:
        return []

    issues = []
    all_texts = [draft.summary.text]
    for de in draft.experience:
        for db in de.bullets:
            all_texts.append(db.text)
    for dp in draft.projects:
        for db in dp.bullets:
            all_texts.append(db.text)

    for text in all_texts:
        text_lower = text.lower()
        for bp in banned:
            if bp in text_lower:
                issues.append({
                    "location": "bullet/summary",
                    "problem": "banned_phrase",
                    "detail": f"Contains banned phrase '{bp}': '{text[:60]}...'",
                })
    return issues


def _check_numbers(draft: Draft, profile: MasterProfile) -> list[dict]:
    """Check that numbers in draft bullets appear in the cited source bullets."""
    bullet_map: dict = {}
    for exp in profile.experience:
        for b in exp.bullets:
            bullet_map[b.id] = b
    for proj in profile.projects:
        for b in proj.bullets:
            bullet_map[b.id] = b

    issues = []
    all_draft_bullets = []
    for de in draft.experience:
        for db in de.bullets:
            all_draft_bullets.append((f"experience/{de.job_id}", db))
    for dp in draft.projects:
        for db in dp.bullets:
            all_draft_bullets.append((f"project/{dp.project_id}", db))

    for location, db in all_draft_bullets:
        draft_numbers = set(re.findall(r"\d+(?:\.\d+)?", db.text))
        if not draft_numbers:
            continue
        source_text = ""
        for sid in db.source_ids:
            src = bullet_map.get(sid)
            if src:
                source_text += f" {src.text} {' '.join(src.facts)}"
        source_numbers = set(re.findall(r"\d+(?:\.\d+)?", source_text))
        for num in draft_numbers:
            if num not in source_numbers:
                issues.append({
                    "location": location,
                    "problem": "unsupported_number",
                    "detail": f"Number '{num}' not found in cited sources for bullet: '{db.text[:60]}...'",
                })
    return issues
