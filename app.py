"""Streamlit UI for Resume Tailor."""

import json
from pathlib import Path

import streamlit as st

from resume_tailor.config import (
    has_api_key, masked_api_key, save_api_key, remove_api_key,
    load_config, save_config, AppConfig, Limits,
)
from resume_tailor.profile import load_profile, validate_unique_ids, EXAMPLE_PROFILE_PATH, PROFILE_PATH
from resume_tailor.render import AVAILABLE_THEMES, build_rendercv_yaml, render_pdf, get_page_count
from resume_tailor.storage import list_runs, load_step, is_demo_run
from resume_tailor.pipeline import run_pipeline

st.set_page_config(page_title="Resume Tailor", page_icon="📄", layout="wide")

PAGES = {"Tailor": "tailor", "Settings": "settings", "History": "history"}


def main():
    page = st.sidebar.radio("Page", list(PAGES.keys()), index=0)

    if page == "Tailor":
        tailor_page()
    elif page == "Settings":
        settings_page()
    elif page == "History":
        history_page()


# ── Tailor page ──────────────────────────────────────────────────────────

def tailor_page():
    st.title("Resume Tailor")

    if not has_api_key():
        st.info(
            "No API key found. AI features are disabled. "
            "Go to **Settings** (sidebar) to add your Anthropic API key, "
            "or use **Demo mode** below to test the full workflow."
        )

    cfg = load_config()

    profile_path = PROFILE_PATH if PROFILE_PATH.exists() else EXAMPLE_PROFILE_PATH
    profile = load_profile(profile_path)
    errors = validate_unique_ids(profile)
    if errors:
        st.error("Profile validation errors:\n" + "\n".join(errors))
        return

    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**Profile:** {profile.contact.name}")
    st.sidebar.markdown(f"**Jobs:** {len(profile.experience)}")
    st.sidebar.markdown(f"**Skills:** {len(profile.skills)}")

    # Render full profile
    with st.sidebar.expander("Render full profile"):
        theme_full = st.selectbox("Theme", AVAILABLE_THEMES, key="theme_full")
        if st.button("Render full profile PDF"):
            with st.spinner("Rendering..."):
                import tempfile
                data = build_rendercv_yaml(profile, draft=None, theme=theme_full, paper_size=cfg.paper_size)
                out_dir = Path(tempfile.mkdtemp())
                pdf_path = render_pdf(data, out_dir)
                with open(pdf_path, "rb") as f:
                    st.sidebar.download_button(
                        "Download full profile PDF",
                        f.read(),
                        file_name=f"{profile.contact.name.replace(' ', '_')}_full.pdf",
                        mime="application/pdf",
                    )

    # JD input
    jd_text = st.text_area(
        "Paste the Job Description",
        height=250,
        placeholder="Paste the full job description here...",
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        theme = st.selectbox("Theme", AVAILABLE_THEMES, index=AVAILABLE_THEMES.index(cfg.default_theme))
    with col2:
        demo_mode = st.checkbox("Demo mode (no API key needed)", value=not has_api_key())
    with col3:
        st.write("")

    if st.button("Tailor Resume", type="primary", disabled=not jd_text.strip()):
        if not demo_mode and not has_api_key():
            st.error("No API key. Use demo mode or add a key in Settings.")
            return

        progress_area = st.empty()
        progress_bar = st.progress(0)
        step_count = [0]
        total_steps = 7

        def on_progress(msg: str):
            step_count[0] += 1
            progress_bar.progress(min(step_count[0] / total_steps, 1.0))
            progress_area.info(msg)

        try:
            result = run_pipeline(
                jd_text=jd_text,
                theme=theme,
                demo=demo_mode,
                profile_path=profile_path,
                on_progress=on_progress,
            )
            progress_bar.progress(1.0)
            progress_area.success("Done!")

            if demo_mode:
                st.warning("DEMO - not real AI output. Results are sample data for testing the UI.")

            _show_results(result, demo_mode)

        except Exception as e:
            st.error(f"Pipeline error: {e}")

    # Load example JD
    example_jd_path = Path(__file__).parent / "jobs" / "example_jd.txt"
    if example_jd_path.exists() and not jd_text.strip():
        with st.expander("Load example JD"):
            if st.button("Use example JD"):
                st.session_state["jd_text"] = example_jd_path.read_text()
                st.rerun()


def _show_results(result: dict, demo: bool):
    """Display pipeline results."""
    draft = result["draft"]
    job = result["job_analysis"]
    sel = result["selection"]
    cost = result["cost"]
    ats = result["ats"]

    # PDF download
    with open(result["pdf_path"], "rb") as f:
        label = "Download PDF"
        if demo:
            label = "Download DEMO PDF"
        st.download_button(label, f.read(), file_name="tailored_resume.pdf", mime="application/pdf")

    st.markdown(f"**Pages:** {result['page_count']} | **Run:** `{result['run_dir'].name}`")

    # Tabs for details
    tab_draft, tab_analysis, tab_coverage, tab_ats, tab_cost = st.tabs(
        ["Draft", "Job Analysis", "Coverage", "ATS Check", "Cost"]
    )

    with tab_draft:
        st.subheader("Summary")
        st.write(draft.summary.text)
        st.caption(f"Sources: {', '.join(draft.summary.source_ids)}")

        for de in draft.experience:
            st.subheader(f"Experience: {de.job_id}")
            for db in de.bullets:
                st.markdown(f"- {db.text}")
                st.caption(f"  Sources: {', '.join(db.source_ids)}")

        for dp in draft.projects:
            st.subheader(f"Project: {dp.project_id}")
            for db in dp.bullets:
                st.markdown(f"- {db.text}")

        st.subheader("Skills")
        for sg in draft.skills:
            st.markdown(f"**{sg.group_name}:** {', '.join(sg.skill_ids)}")

    with tab_analysis:
        st.markdown(f"**Company:** {job.company}")
        st.markdown(f"**Role:** {job.role_title} ({job.seniority})")
        st.markdown(f"**Domain:** {job.domain}")
        st.subheader("Must-have")
        for r in job.must_have:
            st.markdown(f"- {r.requirement}")
        st.subheader("Nice-to-have")
        for r in job.nice_to_have:
            st.markdown(f"- {r.requirement}")

    with tab_coverage:
        if sel.coverage:
            for c in sel.coverage:
                icon = {"strong": "✅", "partial": "⚠️", "missing": "❌"}.get(c.status, "❓")
                st.markdown(f"{icon} **{c.requirement}** — {c.status}")
                if c.matched_ids:
                    st.caption(f"  Matched: {', '.join(c.matched_ids)}")
        if sel.missing_requirements:
            st.subheader("Missing requirements")
            for m in sel.missing_requirements:
                st.markdown(f"- {m}")

    with tab_ats:
        st.metric("Keyword coverage", f"{ats['coverage_percent']}%")
        if ats["keywords_missing"]:
            st.warning("Missing keywords: " + ", ".join(ats["keywords_missing"]))
        if ats["keywords_found"]:
            st.success("Found keywords: " + ", ".join(ats["keywords_found"]))

    with tab_cost:
        if demo:
            st.info("Demo mode — no API calls, $0.00 cost.")
        else:
            st.metric("Total cost", f"${cost.total_cost:.4f}")
            for sc in cost.steps:
                st.markdown(
                    f"- **{sc.step}:** {sc.input_tokens:,} in / {sc.output_tokens:,} out "
                    f"= ${sc.total_cost:.4f}"
                )


# ── Settings page ────────────────────────────────────────────────────────

def settings_page():
    st.title("Settings")

    # API Key section
    st.header("API Key")
    current_masked = masked_api_key()
    if current_masked:
        st.success(f"Key configured: {current_masked}")
    else:
        st.warning("No API key configured.")

    new_key = st.text_input("Anthropic API Key", type="password", placeholder="sk-ant-...")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Save key"):
            if new_key.strip():
                save_api_key(new_key.strip())
                st.success("Key saved!")
                st.rerun()
            else:
                st.error("Enter a key first.")
    with col2:
        if st.button("Test key"):
            if has_api_key():
                try:
                    import anthropic
                    from resume_tailor.config import get_api_key
                    client = anthropic.Anthropic(api_key=get_api_key())
                    resp = client.messages.create(
                        model="claude-haiku-5-5",
                        max_tokens=10,
                        messages=[{"role": "user", "content": "Say OK"}],
                    )
                    st.success("Key works!")
                except Exception as e:
                    err_msg = str(e)
                    if "sk-" in err_msg or "key" in err_msg.lower():
                        err_msg = "Authentication failed. Check your key."
                    st.error(f"Key test failed: {err_msg}")
            else:
                st.error("No key to test. Save one first.")
    with col3:
        if st.button("Remove key"):
            remove_api_key()
            st.success("Key removed.")
            st.rerun()

    st.markdown("---")

    # Model & rendering settings
    st.header("Model & Rendering")
    cfg = load_config()

    model_options = ["claude-opus-5-5", "claude-sonnet-5-5"]
    model_idx = model_options.index(cfg.model) if cfg.model in model_options else 0
    model = st.selectbox("Default model", model_options, index=model_idx)

    theme_idx = AVAILABLE_THEMES.index(cfg.default_theme) if cfg.default_theme in AVAILABLE_THEMES else 0
    default_theme = st.selectbox("Default theme", AVAILABLE_THEMES, index=theme_idx)

    paper_options = ["a4", "us-letter"]
    paper_idx = paper_options.index(cfg.paper_size) if cfg.paper_size in paper_options else 0
    paper_size = st.selectbox("Paper size", paper_options, index=paper_idx)

    st.markdown("---")

    # Limits
    st.header("Limits")
    col1, col2 = st.columns(2)
    with col1:
        summary_max = st.number_input("Summary max chars", value=cfg.limits.summary_max_chars, min_value=100, max_value=1000)
        bullet_max = st.number_input("Bullet max chars", value=cfg.limits.bullet_max_chars, min_value=50, max_value=500)
        max_bullets = st.number_input("Max bullets per job", value=cfg.limits.max_bullets_per_job, min_value=1, max_value=10)
    with col2:
        max_older = st.number_input("Max bullets (older jobs)", value=cfg.limits.max_bullets_older_jobs, min_value=1, max_value=10)
        max_proj = st.number_input("Max projects", value=cfg.limits.max_projects, min_value=0, max_value=10)
        max_skills = st.number_input("Max skills", value=cfg.limits.max_skills, min_value=1, max_value=50)

    if st.button("Save settings", type="primary"):
        cfg.model = model
        cfg.default_theme = default_theme
        cfg.paper_size = paper_size
        cfg.limits = Limits(
            summary_max_chars=summary_max,
            bullet_max_chars=bullet_max,
            max_bullets_per_job=max_bullets,
            max_bullets_older_jobs=max_older,
            max_projects=max_proj,
            max_skills=max_skills,
        )
        save_config(cfg)
        st.success("Settings saved!")


# ── History page ─────────────────────────────────────────────────────────

def history_page():
    st.title("Run History")
    runs = list_runs()

    if not runs:
        st.info("No runs yet. Tailor a resume to create a run.")
        return

    # Cost summary across all runs
    total_cost_all = 0.0
    total_runs = 0
    demo_runs = 0
    for rd in runs:
        cost_data = load_step(rd, "cost")
        if cost_data:
            total_cost_all += cost_data.get("total_cost", 0)
            total_runs += 1
        if is_demo_run(rd):
            demo_runs += 1

    col1, col2, col3 = st.columns(3)
    col1.metric("Total runs", total_runs)
    col2.metric("Total cost", f"${total_cost_all:.4f}")
    col3.metric("Demo runs", demo_runs)

    st.markdown("---")

    for run_dir in runs:
        demo = is_demo_run(run_dir)
        label = run_dir.name
        if demo:
            label = f"🧪 {label}"

        with st.expander(label):
            # Show JD
            jd_data = load_step(run_dir, "jd")
            if jd_data:
                st.text_area("Job Description", jd_data.get("text", ""), height=100, disabled=True, key=f"jd_{run_dir.name}")

            # Show analysis
            analysis = load_step(run_dir, "step1_job_analysis")
            if analysis:
                st.markdown(f"**{analysis.get('company', '?')}** — {analysis.get('role_title', '?')}")

            # Show cost
            cost_data = load_step(run_dir, "cost")
            if cost_data:
                st.markdown(f"Cost: **${cost_data.get('total_cost', 0):.4f}**")

            # ATS
            ats = load_step(run_dir, "ats_check")
            if ats:
                st.markdown(f"ATS coverage: **{ats.get('coverage_percent', 0)}%**")

            # PDF download
            pdfs = list(run_dir.glob("*.pdf"))
            if pdfs:
                with open(pdfs[0], "rb") as f:
                    st.download_button(
                        "Download PDF",
                        f.read(),
                        file_name=pdfs[0].name,
                        mime="application/pdf",
                        key=f"dl_{run_dir.name}",
                    )

            # Re-render
            cfg = load_config()
            theme = st.selectbox("Theme", AVAILABLE_THEMES, key=f"theme_{run_dir.name}")
            if st.button("Re-render", key=f"rerender_{run_dir.name}"):
                draft_data = load_step(run_dir, "final_draft")
                if draft_data:
                    from resume_tailor.models import Draft
                    draft = Draft.model_validate(draft_data)
                    profile_path = PROFILE_PATH if PROFILE_PATH.exists() else EXAMPLE_PROFILE_PATH
                    profile = load_profile(profile_path)
                    data = build_rendercv_yaml(profile, draft, theme=theme, paper_size=cfg.paper_size)
                    pdf_path = render_pdf(data, run_dir)
                    with open(pdf_path, "rb") as f:
                        st.download_button(
                            "Download re-rendered PDF",
                            f.read(),
                            file_name="re-rendered.pdf",
                            mime="application/pdf",
                            key=f"redl_{run_dir.name}",
                        )
                else:
                    st.error("No final draft found in this run.")


if __name__ == "__main__":
    main()
