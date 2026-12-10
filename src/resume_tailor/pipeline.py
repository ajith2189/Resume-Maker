"""The resume-tailoring pipeline: Steps 0 through 7."""

from __future__ import annotations

import json
import re
from pathlib import Path

from resume_tailor.config import load_config, PROJECT_ROOT
from resume_tailor.llm import BaseLLMClient, get_llm_client
from resume_tailor.models import (
    ChatEditResult, CoverLetter, CoverLetterEditResult,
    Draft, JobAnalysis, MasterProfile, ReviewResult, RunCost, Selection,
    StepCost, Verification,
)
from resume_tailor.profile import load_profile, sanitize, validate_unique_ids
from resume_tailor.render import build_rendercv_yaml, render_pdf, get_page_count, extract_text
from resume_tailor.storage import create_run_dir, save_step, save_cost

PROMPTS_DIR = PROJECT_ROOT / "prompts"


def _load_prompt(name: str, **kwargs: str) -> str:
    path = PROMPTS_DIR / f"{name}.md"
    template = path.read_text()
    for key, val in kwargs.items():
        template = template.replace(f"{{{key}}}", str(val))
    return template


def _local_hints(jd_text: str, profile: MasterProfile) -> list[str]:
    """Simple keyword overlap between JD and skill names/tags."""
    jd_lower = jd_text.lower()
    jd_words = set(re.findall(r"\b[a-z][a-z0-9+#./-]{1,30}\b", jd_lower))
    hints = []
    for sk in profile.skills:
        if sk.name.lower() in jd_lower:
            hints.append(f"Skill match: {sk.name}")
    for exp in profile.experience:
        for b in exp.bullets:
            matched_tags = [t for t in b.tags if t.lower() in jd_words]
            if matched_tags:
                hints.append(f"Bullet {b.id} tags match: {', '.join(matched_tags)}")
    return hints


def _get_source_items(profile: MasterProfile, draft: Draft) -> dict:
    """Collect full source items for all IDs referenced in the draft."""
    items: dict = {"summary_facts": [], "bullets": [], "skills": []}
    sf_map = {sf.id: sf for sf in profile.summary_facts}
    for sid in draft.summary.source_ids:
        if sid in sf_map:
            items["summary_facts"].append(sf_map[sid].model_dump())

    bullet_map: dict = {}
    for exp in profile.experience:
        for b in exp.bullets:
            bullet_map[b.id] = b
    for proj in profile.projects:
        for b in proj.bullets:
            bullet_map[b.id] = b

    seen_ids: set[str] = set()
    for de in draft.experience:
        for db in de.bullets:
            for sid in db.source_ids:
                if sid in bullet_map and sid not in seen_ids:
                    items["bullets"].append(bullet_map[sid].model_dump())
                    seen_ids.add(sid)
    for dp in draft.projects:
        for db in dp.bullets:
            for sid in db.source_ids:
                if sid in bullet_map and sid not in seen_ids:
                    items["bullets"].append(bullet_map[sid].model_dump())
                    seen_ids.add(sid)

    skill_map = {s.id: s for s in profile.skills}
    for sg in draft.skills:
        for sid in sg.skill_ids:
            if sid in skill_map:
                items["skills"].append(skill_map[sid].model_dump())

    return items


def _get_selection_source_items(profile: MasterProfile, selection: Selection) -> dict:
    """Collect full source items for all IDs referenced in the selection."""
    items: dict = {"summary_facts": [], "experience": [], "projects": [], "skills": []}
    sf_map = {sf.id: sf for sf in profile.summary_facts}
    for sid in selection.summary_fact_ids:
        if sid in sf_map:
            items["summary_facts"].append(sf_map[sid].model_dump())

    exp_map = {e.id: e for e in profile.experience}
    bullet_map: dict = {}
    for exp in profile.experience:
        for b in exp.bullets:
            bullet_map[b.id] = b

    for es in selection.experience:
        exp = exp_map.get(es.job_id)
        if exp:
            exp_data = exp.model_dump()
            exp_data["selected_bullets"] = [
                bullet_map[bid].model_dump() for bid in es.bullet_ids if bid in bullet_map
            ]
            items["experience"].append(exp_data)

    proj_map = {p.id: p for p in profile.projects}
    for pid in selection.project_ids:
        proj = proj_map.get(pid)
        if proj:
            items["projects"].append(proj.model_dump())

    skill_map = {s.id: s for s in profile.skills}
    for sid in selection.skill_ids:
        if sid in skill_map:
            items["skills"].append(skill_map[sid].model_dump())

    return items


def run_pipeline(
    jd_text: str,
    theme: str = "classic",
    demo: bool = False,
    profile_path: Path | str | None = None,
    on_progress: callable = None,
) -> dict:
    """Run the full tailoring pipeline. Returns dict with run_dir, pdf_path, cost, etc."""
    cfg = load_config()

    client = get_llm_client(demo=demo)
    if client is None:
        raise RuntimeError("No API key found. Add your key in Settings or use demo mode.")

    def _progress(msg: str) -> None:
        if on_progress:
            on_progress(msg)

    # Step 0: Prepare
    _progress("Step 0: Loading profile...")
    profile = load_profile(profile_path)
    errors = validate_unique_ids(profile)
    if errors:
        raise ValueError(f"Profile validation failed:\n" + "\n".join(errors))

    ai_profile = sanitize(profile)
    hints = _local_hints(jd_text, profile)
    costs: list[StepCost] = []

    # Step 1: Analyze JD
    _progress("Step 1: Analyzing job description...")
    prompt = _load_prompt("analyze_jd", jd_text=jd_text)
    job_analysis, cost1 = client.call("analyze_jd", prompt, JobAnalysis)
    costs.append(cost1)

    run_dir = create_run_dir(job_analysis.company, job_analysis.role_title, demo=demo)
    save_step(run_dir, "jd", {"text": jd_text})
    save_step(run_dir, "step1_job_analysis", job_analysis.model_dump())

    # Step 2: Select
    _progress("Step 2: Selecting content...")
    prompt = _load_prompt(
        "select",
        job_analysis=json.dumps(job_analysis.model_dump(), indent=2),
        ai_profile=json.dumps(ai_profile, indent=2),
        local_hints="\n".join(hints) if hints else "(none)",
        max_bullets_per_job=str(cfg.limits.max_bullets_per_job),
        max_bullets_older_jobs=str(cfg.limits.max_bullets_older_jobs),
        max_projects=str(cfg.limits.max_projects),
        max_skills=str(cfg.limits.max_skills),
    )
    selection, cost2 = client.call("select", prompt, Selection)
    costs.append(cost2)
    save_step(run_dir, "step2_selection", selection.model_dump())

    # Step 3: Write
    _progress("Step 3: Writing resume...")
    source_items = _get_selection_source_items(profile, selection)
    prompt = _load_prompt(
        "write",
        job_analysis=json.dumps(job_analysis.model_dump(), indent=2),
        selection=json.dumps(selection.model_dump(), indent=2),
        source_items=json.dumps(source_items, indent=2),
        voice_samples="\n".join(f"- {v}" for v in profile.style.voice_samples),
        banned_phrases=", ".join(profile.style.banned_phrases),
        bullet_max_chars=str(cfg.limits.bullet_max_chars),
    )
    draft, cost3 = client.call("write", prompt, Draft)
    costs.append(cost3)
    save_step(run_dir, "step3_draft", draft.model_dump())

    # Steps 4-5: Verify and Review loop
    from resume_tailor.checks import run_local_checks

    for round_num in range(cfg.max_revision_rounds):
        _progress(f"Step 4: Verifying (round {round_num + 1})...")
        local_issues = run_local_checks(draft, profile, cfg)

        draft_source_items = _get_source_items(profile, draft)
        prompt = _load_prompt(
            "verify",
            draft=json.dumps(draft.model_dump(), indent=2),
            source_items=json.dumps(draft_source_items, indent=2),
            banned_phrases=", ".join(profile.style.banned_phrases),
            bullet_max_chars=str(cfg.limits.bullet_max_chars),
        )
        verification, cost_v = client.call("verify", prompt, Verification)
        costs.append(cost_v)

        all_issues = local_issues + [i.model_dump() for i in verification.issues]
        save_step(run_dir, f"step4_verify_round{round_num + 1}", {
            "local_issues": local_issues,
            "ai_issues": [i.model_dump() for i in verification.issues],
            "passed": len(all_issues) == 0,
        })

        if not all_issues:
            break

        _progress(f"Step 5: Revising (round {round_num + 1})...")
        prompt = _load_prompt(
            "review",
            draft=json.dumps(draft.model_dump(), indent=2),
            issues=json.dumps(all_issues, indent=2),
            job_analysis=json.dumps(job_analysis.model_dump(), indent=2),
            source_items=json.dumps(draft_source_items, indent=2),
            banned_phrases=", ".join(profile.style.banned_phrases),
            bullet_max_chars=str(cfg.limits.bullet_max_chars),
        )
        review_result, cost_r = client.call("review", prompt, ReviewResult)
        costs.append(cost_r)
        draft = review_result.draft
        save_step(run_dir, f"step5_review_round{round_num + 1}", review_result.model_dump())

    save_step(run_dir, "final_draft", draft.model_dump())

    # Step 6: Render
    _progress("Step 6: Rendering PDF...")
    rendercv_data = build_rendercv_yaml(profile, draft, theme=theme, paper_size=cfg.paper_size)
    pdf_path = render_pdf(rendercv_data, run_dir)

    # Page fit loop
    page_count = get_page_count(pdf_path)
    fit_attempts = 0
    while page_count > cfg.page_limit and fit_attempts < 10:
        _progress(f"Step 6: Trimming to fit ({page_count} pages)...")
        draft = _drop_lowest_bullet(draft, profile)
        rendercv_data = build_rendercv_yaml(profile, draft, theme=theme, paper_size=cfg.paper_size)
        pdf_path = render_pdf(rendercv_data, run_dir)
        page_count = get_page_count(pdf_path)
        fit_attempts += 1

    # ATS check
    pdf_text = extract_text(pdf_path)
    ats_result = _ats_check(pdf_text, job_analysis, draft)
    save_step(run_dir, "ats_check", ats_result)

    # Cost summary
    total_cost = RunCost(
        steps=costs,
        total_input_tokens=sum(c.input_tokens for c in costs),
        total_output_tokens=sum(c.output_tokens for c in costs),
        total_cost=sum(c.total_cost for c in costs),
        model=cfg.model,
    )
    save_cost(run_dir, total_cost)

    save_step(run_dir, "final_draft", draft.model_dump())

    return {
        "run_dir": run_dir,
        "pdf_path": pdf_path,
        "draft": draft,
        "job_analysis": job_analysis,
        "selection": selection,
        "cost": total_cost,
        "ats": ats_result,
        "page_count": page_count,
        "client": client,
        "profile": profile,
    }


def _drop_lowest_bullet(draft: Draft, profile: MasterProfile) -> Draft:
    """Drop the lowest-priority bullet from the job with the most bullets."""
    bullet_map: dict = {}
    for exp in profile.experience:
        for b in exp.bullets:
            bullet_map[b.id] = b
    for proj in profile.projects:
        for b in proj.bullets:
            bullet_map[b.id] = b

    max_bullets = 0
    max_idx = -1
    for i, de in enumerate(draft.experience):
        if len(de.bullets) > max_bullets:
            max_bullets = len(de.bullets)
            max_idx = i

    if max_idx >= 0 and draft.experience[max_idx].bullets:
        worst_idx = 0
        worst_prio = 0
        for j, db in enumerate(draft.experience[max_idx].bullets):
            for sid in db.source_ids:
                src = bullet_map.get(sid)
                if src and src.priority > worst_prio:
                    worst_prio = src.priority
                    worst_idx = j
        draft.experience[max_idx].bullets.pop(worst_idx)

    return draft


def _ats_check(pdf_text: str, job_analysis: JobAnalysis, draft: Draft) -> dict:
    """Check keyword coverage in the extracted PDF text."""
    pdf_lower = pdf_text.lower()
    found = []
    missing = []
    for kw in job_analysis.keywords:
        if kw.lower() in pdf_lower:
            found.append(kw)
        else:
            missing.append(kw)
    total = len(job_analysis.keywords)
    coverage = len(found) / total * 100 if total else 100
    return {
        "keywords_found": found,
        "keywords_missing": missing,
        "coverage_percent": round(coverage, 1),
    }


def generate_cover_letter(
    client: BaseLLMClient,
    draft: Draft,
    job_analysis: JobAnalysis,
    profile: MasterProfile,
) -> tuple[CoverLetter, StepCost]:
    ai_profile = sanitize(profile)
    prompt = _load_prompt(
        "cover_letter",
        job_analysis=json.dumps(job_analysis.model_dump(), indent=2),
        draft=json.dumps(draft.model_dump(), indent=2),
        ai_profile=json.dumps(ai_profile, indent=2),
        banned_phrases=", ".join(profile.style.banned_phrases),
    )
    return client.call("cover_letter", prompt, CoverLetter)


def chat_edit_draft(
    client: BaseLLMClient,
    draft: Draft,
    instruction: str,
    profile: MasterProfile,
) -> tuple[ChatEditResult, StepCost]:
    cfg = load_config()
    source_items = _get_source_items(profile, draft)
    skill_ids = [s.id + " (" + s.name + ")" for s in profile.skills]
    prompt = _load_prompt(
        "chat_edit",
        instruction=instruction,
        draft=json.dumps(draft.model_dump(), indent=2),
        source_items=json.dumps(source_items, indent=2),
        skill_ids=", ".join(skill_ids),
        banned_phrases=", ".join(profile.style.banned_phrases),
        bullet_max_chars=str(cfg.limits.bullet_max_chars),
    )
    return client.call("chat_edit", prompt, ChatEditResult)


def chat_edit_cover_letter(
    client: BaseLLMClient,
    cover_letter: CoverLetter,
    instruction: str,
    draft: Draft,
    job_analysis: JobAnalysis,
    profile: MasterProfile,
) -> tuple[CoverLetterEditResult, StepCost]:
    prompt = _load_prompt(
        "chat_edit_cover_letter",
        instruction=instruction,
        cover_letter=json.dumps(cover_letter.model_dump(), indent=2),
        draft=json.dumps(draft.model_dump(), indent=2),
        job_analysis=json.dumps(job_analysis.model_dump(), indent=2),
        banned_phrases=", ".join(profile.style.banned_phrases),
    )
    return client.call("chat_edit_cl", prompt, CoverLetterEditResult)
