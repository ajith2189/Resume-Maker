"""Streamlit UI for Resume Tailor."""

import json
from pathlib import Path

import streamlit as st
import yaml

from resume_tailor.config import (
    PROVIDERS, has_api_key, masked_api_key, save_api_key, remove_api_key,
    load_config, save_config, AppConfig, Limits,
)
from resume_tailor.profile import load_profile, validate_unique_ids, EXAMPLE_PROFILE_PATH, PROFILE_PATH
from resume_tailor.render import (
    AVAILABLE_THEMES, build_rendercv_yaml, render_pdf, get_page_count,
    render_cover_letter_pdf,
)
from resume_tailor.storage import list_runs, load_step, is_demo_run
from resume_tailor.pipeline import (
    run_pipeline, generate_cover_letter, chat_edit_draft, chat_edit_cover_letter,
)
from resume_tailor.config import PROJECT_ROOT

SIGNATURE_DIR = PROJECT_ROOT / "data"

st.set_page_config(page_title="Resume Tailor", page_icon=":material/description:", layout="wide")

PAGES = {"Tailor": "tailor", "Profile": "profile", "Settings": "settings", "History": "history"}


def main():
    page = st.sidebar.radio(
        "Navigation",
        list(PAGES.keys()),
        index=0,
        label_visibility="collapsed",
    )

    if page == "Tailor":
        tailor_page()
    elif page == "Profile":
        profile_page()
    elif page == "Settings":
        settings_page()
    elif page == "History":
        history_page()


# ── Tailor page ──────────────────────────────────────────────────────────

def tailor_page():
    st.title("Resume Tailor")
    cfg = load_config()

    if not has_api_key():
        st.info(
            "No API key found. AI features are disabled. "
            "Go to **Settings** (sidebar) to add your API key, "
            "or use **Demo mode** below to test the full workflow.",
            icon=":material/key_off:",
        )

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
    prov_label = PROVIDERS.get(cfg.provider, {}).get("label", cfg.provider)
    st.sidebar.markdown(f"**Provider:** {prov_label}")
    st.sidebar.markdown(f"**Model:** {cfg.effective_model()}")

    with st.sidebar.expander("Render full profile"):
        theme_full = st.selectbox("Theme", AVAILABLE_THEMES, key="theme_full")
        if st.button("Render full profile PDF", icon=":material/picture_as_pdf:"):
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

    # Template preview section
    with st.expander("Preview themes", icon=":material/palette:"):
        st.caption("Render your profile with each theme to see what it looks like before choosing.")
        preview_cols = st.columns(3)
        for i, theme_name in enumerate(AVAILABLE_THEMES):
            with preview_cols[i % 3]:
                st.markdown(f"**{theme_name}**")
                if st.button(f"Preview", key=f"preview_{theme_name}", icon=":material/visibility:"):
                    with st.spinner(f"Rendering {theme_name}..."):
                        import tempfile
                        data = build_rendercv_yaml(profile, draft=None, theme=theme_name, paper_size=cfg.paper_size)
                        out_dir = Path(tempfile.mkdtemp())
                        pdf_path = render_pdf(data, out_dir)
                        with open(pdf_path, "rb") as f:
                            pdf_bytes = f.read()
                        st.download_button(
                            f"Download {theme_name}",
                            pdf_bytes,
                            file_name=f"preview_{theme_name}.pdf",
                            mime="application/pdf",
                            key=f"dl_preview_{theme_name}",
                        )

    jd_text = st.text_area(
        "Paste the job description",
        height=250,
        placeholder="Paste the full job description here...",
    )

    with st.container(horizontal=True, vertical_alignment="bottom"):
        theme = st.selectbox("Theme", AVAILABLE_THEMES, index=AVAILABLE_THEMES.index(cfg.default_theme))
        demo_mode = st.checkbox("Demo mode (no API key needed)", value=not has_api_key())

    if st.button("Tailor resume", type="primary", disabled=not jd_text.strip(), icon=":material/auto_fix_high:"):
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

            st.session_state["pipeline_result"] = result
            st.session_state["demo_mode"] = demo_mode
            st.session_state["theme"] = theme
            st.session_state["chat_history"] = []
            st.session_state["cl_chat_history"] = []

        except Exception as e:
            st.error(f"Pipeline error: {e}")

    example_jd_path = Path(__file__).parent / "jobs" / "example_jd.txt"
    if example_jd_path.exists() and not jd_text.strip():
        with st.expander("Load example JD"):
            if st.button("Use example JD", icon=":material/upload_file:"):
                st.session_state["jd_text"] = example_jd_path.read_text()
                st.rerun()

    # Show results if we have them
    if "pipeline_result" in st.session_state:
        _show_results(st.session_state["pipeline_result"], st.session_state.get("demo_mode", False))


def _show_results(result: dict, demo: bool):
    draft = result["draft"]
    job = result["job_analysis"]
    sel = result["selection"]
    cost = result["cost"]
    ats = result["ats"]
    client = result.get("client")
    profile = result.get("profile")

    st.markdown("---")

    with open(result["pdf_path"], "rb") as f:
        label = "Download DEMO PDF" if demo else "Download PDF"
        st.download_button(label, f.read(), file_name="tailored_resume.pdf", mime="application/pdf", icon=":material/download:")

    st.markdown(f"**Pages:** {result['page_count']} | **Run:** `{result['run_dir'].name}`")

    tab_draft, tab_chat, tab_cover, tab_analysis, tab_coverage, tab_ats, tab_cost = st.tabs(
        ["Draft", "Edit with AI", "Cover letter", "Job analysis", "Coverage", "ATS check", "Cost"]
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

    with tab_chat:
        _chat_edit_ui(result, demo)

    with tab_cover:
        _cover_letter_ui(result, demo)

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
                icon = {"strong": ":material/check_circle:", "partial": ":material/warning:", "missing": ":material/cancel:"}.get(c.status, ":material/help:")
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


# ── Chat edit UI ─────────────────────────────────────────────────────────

def _chat_edit_ui(result: dict, demo: bool):
    st.subheader("Edit your resume with AI")
    st.caption(
        "Tell the AI what to change — add/remove skills, reword bullets, "
        "change emphasis, etc. Each edit builds on the previous version."
    )

    client = result.get("client")
    profile = result.get("profile")
    draft = result["draft"]

    if not client:
        st.warning("No AI client available. Add an API key in Settings or enable demo mode.")
        return

    # Show chat history
    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    for msg in st.session_state["chat_history"]:
        if msg["role"] == "user":
            st.chat_message("user").write(msg["content"])
        else:
            with st.chat_message("assistant"):
                st.write(msg["content"])
                if "changes" in msg:
                    for ch in msg["changes"]:
                        st.markdown(f"- {ch}")

    instruction = st.chat_input("What would you like to change? (e.g., 'Make the first bullet focus more on Python')", key="chat_edit_input")

    if instruction:
        st.session_state["chat_history"].append({"role": "user", "content": instruction})
        st.chat_message("user").write(instruction)

        with st.chat_message("assistant"):
            with st.spinner("Applying changes..."):
                try:
                    edit_result, cost = chat_edit_draft(client, draft, instruction, profile)
                    result["draft"] = edit_result.draft
                    st.session_state["pipeline_result"]["draft"] = edit_result.draft

                    st.write(edit_result.explanation)
                    if edit_result.changes_made:
                        for ch in edit_result.changes_made:
                            st.markdown(f"- {ch}")

                    st.session_state["chat_history"].append({
                        "role": "assistant",
                        "content": edit_result.explanation,
                        "changes": edit_result.changes_made,
                    })

                    # Re-render PDF
                    cfg = load_config()
                    theme = st.session_state.get("theme", cfg.default_theme)
                    from resume_tailor.render import build_rendercv_yaml, render_pdf
                    rendercv_data = build_rendercv_yaml(profile, edit_result.draft, theme=theme, paper_size=cfg.paper_size)
                    pdf_path = render_pdf(rendercv_data, result["run_dir"])
                    result["pdf_path"] = pdf_path
                    st.session_state["pipeline_result"]["pdf_path"] = pdf_path

                    with open(pdf_path, "rb") as f:
                        st.download_button(
                            "Download updated PDF",
                            f.read(),
                            file_name="updated_resume.pdf",
                            mime="application/pdf",
                            icon=":material/download:",
                            key=f"chat_dl_{len(st.session_state['chat_history'])}",
                        )
                    st.success("Resume updated and re-rendered!")

                except Exception as e:
                    err_msg = f"Edit failed: {e}"
                    st.error(err_msg)
                    st.session_state["chat_history"].append({"role": "assistant", "content": err_msg})


# ── Cover letter UI ──────────────────────────────────────────────────────

def _cover_letter_ui(result: dict, demo: bool):
    st.subheader("Cover letter")

    client = result.get("client")
    profile = result.get("profile")
    draft = result["draft"]
    job = result["job_analysis"]

    if not client:
        st.warning("No AI client available. Add an API key in Settings or enable demo mode.")
        return

    # Signature upload
    st.markdown("**Signature (optional)**")
    sig_file = st.file_uploader(
        "Upload your signature image",
        type=["png", "jpg", "jpeg"],
        key="sig_upload",
        help="Your signature will be added at the bottom of the cover letter.",
    )

    sig_path = None
    if sig_file:
        sig_path = SIGNATURE_DIR / "signature.png"
        SIGNATURE_DIR.mkdir(parents=True, exist_ok=True)
        sig_path.write_bytes(sig_file.read())
        st.image(str(sig_path), width=200, caption="Your signature")

    # Check for existing signature
    existing_sig = SIGNATURE_DIR / "signature.png"
    if existing_sig.exists() and not sig_file:
        sig_path = existing_sig
        st.image(str(sig_path), width=200, caption="Saved signature")

    # Generate cover letter
    if st.button("Generate cover letter", icon=":material/edit_document:", type="primary"):
        with st.spinner("Writing cover letter..."):
            try:
                cover_letter, cost = generate_cover_letter(client, draft, job, profile)
                st.session_state["cover_letter"] = cover_letter
                st.session_state["cl_chat_history"] = []
                st.success("Cover letter generated!")
            except Exception as e:
                st.error(f"Error: {e}")

    # Display cover letter
    if "cover_letter" in st.session_state:
        cl = st.session_state["cover_letter"]

        with st.container(border=True):
            st.markdown(f"*{cl.greeting}*")
            for para in cl.paragraphs:
                st.write(para)
            st.markdown(f"*{cl.closing}*")
            if profile:
                st.markdown(f"**{profile.contact.name}**")

        # Render cover letter PDF
        if st.button("Download cover letter PDF", icon=":material/download:"):
            with st.spinner("Rendering PDF..."):
                try:
                    cl_pdf = render_cover_letter_pdf(
                        cl,
                        profile.contact.name if profile else "Candidate",
                        result["run_dir"],
                        signature_path=sig_path,
                    )
                    if cl_pdf.exists():
                        with open(cl_pdf, "rb") as f:
                            st.download_button(
                                "Download",
                                f.read(),
                                file_name="cover_letter.pdf",
                                mime="application/pdf",
                                key="cl_pdf_dl",
                            )
                    else:
                        st.warning("PDF rendering failed. Downloaded as text instead.")
                except Exception as e:
                    st.error(f"Render error: {e}")

        # Chat edit for cover letter
        st.markdown("---")
        st.markdown("**Edit cover letter with AI**")

        if "cl_chat_history" not in st.session_state:
            st.session_state["cl_chat_history"] = []

        for msg in st.session_state["cl_chat_history"]:
            if msg["role"] == "user":
                st.chat_message("user").write(msg["content"])
            else:
                with st.chat_message("assistant"):
                    st.write(msg["content"])

        cl_instruction = st.chat_input(
            "What would you like to change in the cover letter?",
            key="cl_chat_input",
        )

        if cl_instruction and "cover_letter" in st.session_state:
            st.session_state["cl_chat_history"].append({"role": "user", "content": cl_instruction})
            st.chat_message("user").write(cl_instruction)

            with st.chat_message("assistant"):
                with st.spinner("Editing cover letter..."):
                    try:
                        edit_result, cost = chat_edit_cover_letter(
                            client, st.session_state["cover_letter"],
                            cl_instruction, draft, job, profile,
                        )
                        st.session_state["cover_letter"] = edit_result.cover_letter
                        st.write(edit_result.explanation)
                        st.session_state["cl_chat_history"].append({
                            "role": "assistant",
                            "content": edit_result.explanation,
                        })
                        st.rerun()
                    except Exception as e:
                        err_msg = f"Edit failed: {e}"
                        st.error(err_msg)
                        st.session_state["cl_chat_history"].append({"role": "assistant", "content": err_msg})


# ── Settings page ────────────────────────────────────────────────────────

def settings_page():
    st.title("Settings")
    cfg = load_config()

    # Provider & API key
    st.header("LLM provider")
    provider_ids = list(PROVIDERS.keys())
    provider_labels = [PROVIDERS[p]["label"] for p in provider_ids]
    current_idx = provider_ids.index(cfg.provider) if cfg.provider in provider_ids else 0
    provider_label = st.selectbox("Provider", provider_labels, index=current_idx)
    provider = provider_ids[provider_labels.index(provider_label)]

    prov_info = PROVIDERS[provider]

    if provider == "ollama":
        st.info("Ollama runs locally — no API key needed. Make sure Ollama is running on your machine.", icon=":material/computer:")
    elif provider == "custom":
        st.info("Enter the base URL and model name for any OpenAI-compatible API.", icon=":material/settings:")
    else:
        current_masked = masked_api_key(provider)
        if current_masked:
            st.success(f"Key configured: {current_masked}", icon=":material/check:")
        else:
            st.warning(f"No {prov_info['label']} API key configured.", icon=":material/key_off:")

        new_key = st.text_input(
            f"{prov_info['label']} API key",
            type="password",
            placeholder=prov_info["placeholder"],
        )

        with st.container(horizontal=True):
            if st.button("Save key", icon=":material/save:"):
                if new_key.strip():
                    save_api_key(new_key.strip(), provider)
                    st.success("Key saved!")
                    st.rerun()
                else:
                    st.error("Enter a key first.")
            if st.button("Test key", icon=":material/science:"):
                if has_api_key(provider):
                    _test_key(provider)
                else:
                    st.error("No key to test. Save one first.")
            if st.button("Remove key", icon=":material/delete:"):
                remove_api_key(provider)
                st.success("Key removed.")
                st.rerun()

    st.markdown("---")

    # Model selection
    st.header("Model")

    if provider == "custom":
        custom_base = st.text_input("Base URL", value=cfg.custom_base_url, placeholder="https://api.example.com/v1")
        custom_model = st.text_input("Model name", value=cfg.custom_model, placeholder="my-model-name")
    else:
        preset_models = prov_info.get("models", [])
        model_options = preset_models if preset_models else ["(enter model name below)"]
        current_model_idx = 0
        if cfg.model in model_options:
            current_model_idx = model_options.index(cfg.model)
        model = st.selectbox("Model", model_options, index=current_model_idx)
        custom_model_input = st.text_input(
            "Or type a model name",
            placeholder=f"e.g. {preset_models[0] if preset_models else 'model-name'}",
            help="Type a model name to use a model not in the dropdown. Leave empty to use the selection above.",
        )

    st.markdown("---")

    # Rendering
    st.header("Rendering")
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

    if st.button("Save settings", type="primary", icon=":material/save:"):
        cfg.provider = provider
        if provider == "custom":
            cfg.custom_base_url = custom_base
            cfg.custom_model = custom_model
        else:
            final_model = custom_model_input.strip() if custom_model_input.strip() else model
            cfg.model = final_model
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


def _test_key(provider: str):
    try:
        import litellm
        from resume_tailor.config import get_api_key
        prov_info = PROVIDERS[provider]
        test_model = prov_info.get("test_model", "")
        if not test_model:
            st.warning("No test model configured for this provider.")
            return
        resp = litellm.completion(
            model=test_model,
            max_tokens=10,
            messages=[{"role": "user", "content": "Say OK"}],
            api_key=get_api_key(provider),
        )
        st.success("Key works! :material/check_circle:")
    except Exception as e:
        err_msg = str(e)
        if any(secret_hint in err_msg for secret_hint in ("sk-", "key", "hf_", "gsk_")):
            err_msg = "Authentication failed. Check your key."
        st.error(f"Key test failed: {err_msg}")


# ── Profile editor page ─────────────────────────────────────────────────

def profile_page():
    st.title("Profile editor")

    profile_path = PROFILE_PATH if PROFILE_PATH.exists() else EXAMPLE_PROFILE_PATH
    using_example = not PROFILE_PATH.exists()
    profile = load_profile(profile_path)

    if using_example:
        st.info(
            "You are editing the **example profile**. Changes will be saved to "
            f"`{PROFILE_PATH.relative_to(PROFILE_PATH.parent.parent)}` as your personal profile.",
            icon=":material/info:",
        )

    errors = validate_unique_ids(profile)
    if errors:
        st.warning("Profile has validation issues:\n" + "\n".join(errors), icon=":material/warning:")

    tab_contact, tab_experience, tab_projects, tab_education, tab_skills, tab_extra, tab_style = st.tabs(
        ["Contact", "Experience", "Projects", "Education", "Skills", "Certifications & Languages", "Style"]
    )

    with tab_contact:
        _edit_contact(profile)

    with tab_experience:
        _edit_experience(profile)

    with tab_projects:
        _edit_projects(profile)

    with tab_education:
        _edit_education(profile)

    with tab_skills:
        _edit_skills(profile)

    with tab_extra:
        _edit_extras(profile)

    with tab_style:
        _edit_style(profile)

    st.markdown("---")

    with st.container(horizontal=True):
        if st.button("Save profile", type="primary", icon=":material/save:"):
            _save_profile(profile)
            st.success(f"Profile saved to `{PROFILE_PATH.name}`!")
            st.rerun()

        if st.button("Validate profile", icon=":material/fact_check:"):
            errors = validate_unique_ids(profile)
            if errors:
                for e in errors:
                    st.error(e)
            else:
                st.success("Profile is valid — no duplicate IDs found.")

    # Raw YAML view
    with st.expander("View raw YAML"):
        raw = yaml.dump(
            profile.model_dump(exclude_none=True),
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
        )
        st.code(raw, language="yaml")


def _edit_contact(profile):
    st.subheader("Contact information")
    st.caption("Contact details are never sent to the AI — they only appear in the final PDF.")
    profile.contact.name = st.text_input("Full name", value=profile.contact.name, key="c_name")
    col1, col2 = st.columns(2)
    with col1:
        profile.contact.email = st.text_input("Email", value=profile.contact.email or "", key="c_email") or None
        profile.contact.phone = st.text_input("Phone", value=profile.contact.phone or "", key="c_phone") or None
        profile.contact.location = st.text_input("Location", value=profile.contact.location or "", key="c_location") or None
    with col2:
        profile.contact.website = st.text_input("Website", value=profile.contact.website or "", key="c_website") or None
        profile.contact.linkedin = st.text_input("LinkedIn username", value=profile.contact.linkedin or "", key="c_linkedin") or None
        profile.contact.github = st.text_input("GitHub username", value=profile.contact.github or "", key="c_github") or None

    # Summary facts
    st.subheader("Summary facts")
    st.caption("Short facts about you used to generate the resume summary.")
    for i, sf in enumerate(profile.summary_facts):
        with st.container(border=True):
            col_id, col_text, col_del = st.columns([1, 4, 0.5])
            with col_id:
                profile.summary_facts[i].id = st.text_input("ID", value=sf.id, key=f"sf_id_{i}")
            with col_text:
                profile.summary_facts[i].text = st.text_input("Text", value=sf.text, key=f"sf_text_{i}")
            with col_del:
                if st.button("", icon=":material/delete:", key=f"sf_del_{i}"):
                    profile.summary_facts.pop(i)
                    st.rerun()

    if st.button("Add summary fact", icon=":material/add:"):
        from resume_tailor.models import SummaryFact
        profile.summary_facts.append(SummaryFact(id=f"sum-{len(profile.summary_facts)+1}", text=""))
        st.rerun()


def _edit_experience(profile):
    st.subheader("Work experience")
    for i, exp in enumerate(profile.experience):
        with st.expander(f":material/work: {exp.company} — {exp.position} ({exp.start_date} to {exp.end_date})", expanded=False):
            col1, col2 = st.columns(2)
            with col1:
                profile.experience[i].id = st.text_input("ID", value=exp.id, key=f"exp_id_{i}")
                profile.experience[i].company = st.text_input("Company", value=exp.company, key=f"exp_company_{i}")
                profile.experience[i].position = st.text_input("Position", value=exp.position, key=f"exp_position_{i}")
            with col2:
                profile.experience[i].location = st.text_input("Location", value=exp.location, key=f"exp_location_{i}")
                profile.experience[i].start_date = st.text_input("Start date", value=exp.start_date, key=f"exp_start_{i}")
                profile.experience[i].end_date = st.text_input("End date", value=exp.end_date, key=f"exp_end_{i}")
            profile.experience[i].context = st.text_input("Context", value=exp.context, key=f"exp_context_{i}")

            st.markdown("**Bullets**")
            for j, bullet in enumerate(exp.bullets):
                with st.container(border=True):
                    bcol1, bcol2 = st.columns([1, 4])
                    with bcol1:
                        profile.experience[i].bullets[j].id = st.text_input("Bullet ID", value=bullet.id, key=f"exp_{i}_b_id_{j}")
                        profile.experience[i].bullets[j].priority = st.number_input("Priority", value=bullet.priority, min_value=1, max_value=5, key=f"exp_{i}_b_prio_{j}")
                    with bcol2:
                        profile.experience[i].bullets[j].text = st.text_area("Text", value=bullet.text, height=68, key=f"exp_{i}_b_text_{j}")
                        profile.experience[i].bullets[j].facts = _edit_list(bullet.facts, f"exp_{i}_b_facts_{j}", "Facts")
                        profile.experience[i].bullets[j].tags = _edit_list(bullet.tags, f"exp_{i}_b_tags_{j}", "Tags")
                    if st.button("Remove bullet", icon=":material/delete:", key=f"exp_{i}_b_del_{j}"):
                        profile.experience[i].bullets.pop(j)
                        st.rerun()

            if st.button("Add bullet", icon=":material/add:", key=f"exp_{i}_add_bullet"):
                from resume_tailor.models import Bullet
                profile.experience[i].bullets.append(Bullet(id=f"{exp.id}-new-{len(exp.bullets)+1}", text=""))
                st.rerun()

            if st.button("Remove this job", icon=":material/delete:", key=f"exp_del_{i}"):
                profile.experience.pop(i)
                st.rerun()

    if st.button("Add job", icon=":material/add:", key="exp_add"):
        from resume_tailor.models import Experience
        profile.experience.append(Experience(id=f"job-{len(profile.experience)+1}", company="", position=""))
        st.rerun()


def _edit_projects(profile):
    st.subheader("Projects")
    for i, proj in enumerate(profile.projects):
        with st.expander(f":material/code: {proj.name} ({proj.id})", expanded=False):
            col1, col2 = st.columns(2)
            with col1:
                profile.projects[i].id = st.text_input("ID", value=proj.id, key=f"proj_id_{i}")
                profile.projects[i].name = st.text_input("Name", value=proj.name, key=f"proj_name_{i}")
            with col2:
                profile.projects[i].start_date = st.text_input("Start date", value=proj.start_date, key=f"proj_start_{i}")
                profile.projects[i].end_date = st.text_input("End date", value=proj.end_date, key=f"proj_end_{i}")
            profile.projects[i].context = st.text_input("Context", value=proj.context, key=f"proj_context_{i}")

            st.markdown("**Bullets**")
            for j, bullet in enumerate(proj.bullets):
                with st.container(border=True):
                    bcol1, bcol2 = st.columns([1, 4])
                    with bcol1:
                        profile.projects[i].bullets[j].id = st.text_input("Bullet ID", value=bullet.id, key=f"proj_{i}_b_id_{j}")
                        profile.projects[i].bullets[j].priority = st.number_input("Priority", value=bullet.priority, min_value=1, max_value=5, key=f"proj_{i}_b_prio_{j}")
                    with bcol2:
                        profile.projects[i].bullets[j].text = st.text_area("Text", value=bullet.text, height=68, key=f"proj_{i}_b_text_{j}")
                        profile.projects[i].bullets[j].facts = _edit_list(bullet.facts, f"proj_{i}_b_facts_{j}", "Facts")
                        profile.projects[i].bullets[j].tags = _edit_list(bullet.tags, f"proj_{i}_b_tags_{j}", "Tags")
                    if st.button("Remove bullet", icon=":material/delete:", key=f"proj_{i}_b_del_{j}"):
                        profile.projects[i].bullets.pop(j)
                        st.rerun()

            if st.button("Add bullet", icon=":material/add:", key=f"proj_{i}_add_bullet"):
                from resume_tailor.models import Bullet
                profile.projects[i].bullets.append(Bullet(id=f"{proj.id}-new-{len(proj.bullets)+1}", text=""))
                st.rerun()

            if st.button("Remove project", icon=":material/delete:", key=f"proj_del_{i}"):
                profile.projects.pop(i)
                st.rerun()

    if st.button("Add project", icon=":material/add:", key="proj_add"):
        from resume_tailor.models import Project
        profile.projects.append(Project(id=f"proj-{len(profile.projects)+1}", name=""))
        st.rerun()


def _edit_education(profile):
    st.subheader("Education")
    for i, edu in enumerate(profile.education):
        with st.expander(f":material/school: {edu.institution} — {edu.degree} {edu.area}", expanded=False):
            col1, col2 = st.columns(2)
            with col1:
                profile.education[i].id = st.text_input("ID", value=edu.id, key=f"edu_id_{i}")
                profile.education[i].institution = st.text_input("Institution", value=edu.institution, key=f"edu_inst_{i}")
                profile.education[i].degree = st.text_input("Degree", value=edu.degree, key=f"edu_degree_{i}")
            with col2:
                profile.education[i].area = st.text_input("Area/Major", value=edu.area, key=f"edu_area_{i}")
                profile.education[i].start_date = st.text_input("Start date", value=edu.start_date, key=f"edu_start_{i}")
                profile.education[i].end_date = st.text_input("End date", value=edu.end_date, key=f"edu_end_{i}")
            profile.education[i].location = st.text_input("Location", value=edu.location, key=f"edu_loc_{i}")

            highlights_str = st.text_area(
                "Highlights (one per line)",
                value="\n".join(edu.highlights),
                height=100,
                key=f"edu_highlights_{i}",
            )
            profile.education[i].highlights = [h.strip() for h in highlights_str.splitlines() if h.strip()]

            if st.button("Remove education", icon=":material/delete:", key=f"edu_del_{i}"):
                profile.education.pop(i)
                st.rerun()

    if st.button("Add education", icon=":material/add:", key="edu_add"):
        from resume_tailor.models import Education
        profile.education.append(Education(id=f"edu-{len(profile.education)+1}", institution=""))
        st.rerun()


def _edit_skills(profile):
    st.subheader("Skills")
    st.caption("Each skill needs a unique ID. The AI uses IDs to reference skills in the resume.")
    for i, sk in enumerate(profile.skills):
        with st.container(border=True):
            col1, col2, col3, col4, col5 = st.columns([1, 2, 1.5, 1, 0.5])
            with col1:
                profile.skills[i].id = st.text_input("ID", value=sk.id, key=f"sk_id_{i}")
            with col2:
                profile.skills[i].name = st.text_input("Name", value=sk.name, key=f"sk_name_{i}")
            with col3:
                profile.skills[i].category = st.text_input("Category", value=sk.category, key=f"sk_cat_{i}")
            with col4:
                profile.skills[i].level = st.selectbox("Level", ["beginner", "intermediate", "advanced", "expert"],
                    index=["beginner", "intermediate", "advanced", "expert"].index(sk.level) if sk.level in ["beginner", "intermediate", "advanced", "expert"] else 1,
                    key=f"sk_level_{i}")
            with col5:
                if st.button("", icon=":material/delete:", key=f"sk_del_{i}"):
                    profile.skills.pop(i)
                    st.rerun()

    if st.button("Add skill", icon=":material/add:", key="sk_add"):
        from resume_tailor.models import Skill
        profile.skills.append(Skill(id=f"sk-new-{len(profile.skills)+1}", name="", category=""))
        st.rerun()


def _edit_extras(profile):
    st.subheader("Certifications")
    for i, cert in enumerate(profile.certifications):
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([1, 3, 1, 0.5])
            with col1:
                profile.certifications[i].id = st.text_input("ID", value=cert.id, key=f"cert_id_{i}")
            with col2:
                profile.certifications[i].name = st.text_input("Name", value=cert.name, key=f"cert_name_{i}")
            with col3:
                profile.certifications[i].date = st.text_input("Date", value=cert.date, key=f"cert_date_{i}")
            with col4:
                if st.button("", icon=":material/delete:", key=f"cert_del_{i}"):
                    profile.certifications.pop(i)
                    st.rerun()

    if st.button("Add certification", icon=":material/add:", key="cert_add"):
        from resume_tailor.models import Certification
        profile.certifications.append(Certification(id=f"cert-{len(profile.certifications)+1}", name=""))
        st.rerun()

    st.subheader("Languages")
    for i, lang in enumerate(profile.languages):
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([1, 2, 2, 0.5])
            with col1:
                profile.languages[i].id = st.text_input("ID", value=lang.id, key=f"lang_id_{i}")
            with col2:
                profile.languages[i].name = st.text_input("Name", value=lang.name, key=f"lang_name_{i}")
            with col3:
                profile.languages[i].level = st.text_input("Level", value=lang.level, key=f"lang_level_{i}")
            with col4:
                if st.button("", icon=":material/delete:", key=f"lang_del_{i}"):
                    profile.languages.pop(i)
                    st.rerun()

    if st.button("Add language", icon=":material/add:", key="lang_add"):
        from resume_tailor.models import Language
        profile.languages.append(Language(id=f"lang-{len(profile.languages)+1}", name=""))
        st.rerun()


def _edit_style(profile):
    st.subheader("Writing style")
    profile.style.spelling = st.selectbox("Spelling", ["en-US", "en-GB", "en-AU", "de-DE"],
        index=["en-US", "en-GB", "en-AU", "de-DE"].index(profile.style.spelling) if profile.style.spelling in ["en-US", "en-GB", "en-AU", "de-DE"] else 0,
        key="style_spelling")

    st.markdown("**Voice samples** — your best bullets; the AI copies this tone")
    voice_str = st.text_area(
        "Voice samples (one per line)",
        value="\n".join(profile.style.voice_samples),
        height=120,
        key="style_voice",
    )
    profile.style.voice_samples = [v.strip() for v in voice_str.splitlines() if v.strip()]

    st.markdown("**Banned phrases** — the AI will never use these")
    banned_str = st.text_area(
        "Banned phrases (one per line)",
        value="\n".join(profile.style.banned_phrases),
        height=120,
        key="style_banned",
    )
    profile.style.banned_phrases = [b.strip() for b in banned_str.splitlines() if b.strip()]


def _edit_list(items: list[str], key: str, label: str) -> list[str]:
    text = st.text_input(label, value=", ".join(items), key=key, help="Comma-separated values")
    return [v.strip() for v in text.split(",") if v.strip()]


def _save_profile(profile):
    data = profile.model_dump(exclude_none=True)
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PROFILE_PATH, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)


# ── History page ─────────────────────────────────────────────────────────

def history_page():
    st.title("Run history")
    runs = list_runs()

    if not runs:
        st.info("No runs yet. Tailor a resume to create a run.", icon=":material/history:")
        return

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
            label = f":material/science: {label}"

        with st.expander(label):
            jd_data = load_step(run_dir, "jd")
            if jd_data:
                st.text_area("Job description", jd_data.get("text", ""), height=100, disabled=True, key=f"jd_{run_dir.name}")

            analysis = load_step(run_dir, "step1_job_analysis")
            if analysis:
                st.markdown(f"**{analysis.get('company', '?')}** — {analysis.get('role_title', '?')}")

            cost_data = load_step(run_dir, "cost")
            if cost_data:
                st.markdown(f"Cost: **${cost_data.get('total_cost', 0):.4f}**")

            ats = load_step(run_dir, "ats_check")
            if ats:
                st.markdown(f"ATS coverage: **{ats.get('coverage_percent', 0)}%**")

            pdfs = list(run_dir.glob("*.pdf"))
            if pdfs:
                with open(pdfs[0], "rb") as f:
                    st.download_button("Download PDF", f.read(), file_name=pdfs[0].name, mime="application/pdf", key=f"dl_{run_dir.name}", icon=":material/download:")

            cfg = load_config()
            theme = st.selectbox("Theme", AVAILABLE_THEMES, key=f"theme_{run_dir.name}")
            if st.button("Re-render", key=f"rerender_{run_dir.name}", icon=":material/refresh:"):
                draft_data = load_step(run_dir, "final_draft")
                if draft_data:
                    from resume_tailor.models import Draft
                    draft = Draft.model_validate(draft_data)
                    profile_path = PROFILE_PATH if PROFILE_PATH.exists() else EXAMPLE_PROFILE_PATH
                    profile = load_profile(profile_path)
                    data = build_rendercv_yaml(profile, draft, theme=theme, paper_size=cfg.paper_size)
                    pdf_path = render_pdf(data, run_dir)
                    with open(pdf_path, "rb") as f:
                        st.download_button("Download re-rendered PDF", f.read(), file_name="re-rendered.pdf", mime="application/pdf", key=f"redl_{run_dir.name}", icon=":material/download:")
                else:
                    st.error("No final draft found in this run.")


if __name__ == "__main__":
    main()
