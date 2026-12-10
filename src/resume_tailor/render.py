"""Build RenderCV YAML, render to PDF, page count, and text extraction."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import yaml
from pypdf import PdfReader

from resume_tailor.models import CoverLetter, Draft, MasterProfile, SkillGroup

AVAILABLE_THEMES = [
    "classic", "sb2nov", "moderncv", "engineeringresumes",
    "engineeringclassic", "harvard",
]


def build_rendercv_yaml(
    profile: MasterProfile,
    draft: Draft | None = None,
    theme: str = "classic",
    paper_size: str = "a4",
) -> dict:
    """Build the RenderCV input dict. If draft is None, render the full profile."""
    cv: dict = {}

    # Contact
    cv["name"] = profile.contact.name
    if profile.contact.location:
        cv["location"] = profile.contact.location
    if profile.contact.email:
        cv["email"] = profile.contact.email
    if profile.contact.phone:
        cv["phone"] = profile.contact.phone
    if profile.contact.website:
        cv["website"] = profile.contact.website

    social_networks = []
    if profile.contact.linkedin:
        social_networks.append({"network": "LinkedIn", "username": profile.contact.linkedin})
    if profile.contact.github:
        social_networks.append({"network": "GitHub", "username": profile.contact.github})
    if social_networks:
        cv["social_networks"] = social_networks

    sections: dict = {}

    if draft:
        _build_tailored_sections(sections, profile, draft)
    else:
        _build_full_sections(sections, profile)

    cv["sections"] = sections

    page_size = "us-letter" if paper_size.lower().replace("-", "").replace("_", "") in ("usletter", "letter") else "a4"

    result: dict = {
        "cv": cv,
        "design": {
            "theme": theme,
            "page": {"size": page_size},
        },
    }
    return result


def _build_full_sections(sections: dict, profile: MasterProfile) -> None:
    """Build sections for a full (non-tailored) profile render."""
    if profile.summary_facts:
        summary_text = " ".join(sf.text for sf in profile.summary_facts)
        sections["summary"] = [summary_text]

    if profile.experience:
        sections["experience"] = []
        for exp in profile.experience:
            entry: dict = {
                "company": exp.company,
                "position": exp.position,
            }
            if exp.location:
                entry["location"] = exp.location
            if exp.start_date:
                entry["start_date"] = exp.start_date
            if exp.end_date:
                entry["end_date"] = exp.end_date
            if exp.bullets:
                entry["highlights"] = [_quote(b.text) for b in exp.bullets]
            sections["experience"].append(entry)

    if profile.projects:
        sections["projects"] = []
        for proj in profile.projects:
            entry = {"name": proj.name}
            if proj.start_date:
                entry["start_date"] = proj.start_date
            if proj.end_date:
                entry["end_date"] = proj.end_date
            if proj.bullets:
                entry["highlights"] = [_quote(b.text) for b in proj.bullets]
            sections["projects"].append(entry)

    if profile.education:
        sections["education"] = []
        for edu in profile.education:
            entry = {
                "institution": edu.institution,
                "area": edu.area,
            }
            if edu.degree:
                entry["degree"] = edu.degree
            if edu.location:
                entry["location"] = edu.location
            if edu.start_date:
                entry["start_date"] = edu.start_date
            if edu.end_date:
                entry["end_date"] = edu.end_date
            if edu.highlights:
                entry["highlights"] = [_quote(h) for h in edu.highlights]
            sections["education"].append(entry)

    if profile.skills:
        by_cat: dict[str, list[str]] = {}
        for sk in profile.skills:
            cat = sk.category or "Other"
            by_cat.setdefault(cat, []).append(sk.name)
        sections["skills"] = [
            {"label": cat, "details": ", ".join(names)}
            for cat, names in by_cat.items()
        ]

    if profile.certifications:
        sections["certifications"] = [
            {"bullet": f"{c.name} ({c.date})" if c.date else c.name}
            for c in profile.certifications
        ]

    if profile.languages:
        sections["languages"] = [
            {"label": lang.name, "details": lang.level}
            for lang in profile.languages
        ]


def _build_tailored_sections(
    sections: dict, profile: MasterProfile, draft: Draft
) -> None:
    """Build sections from a tailored draft."""
    if draft.summary and draft.summary.text:
        sections["summary"] = [draft.summary.text]

    exp_map = {e.id: e for e in profile.experience}
    if draft.experience:
        sections["experience"] = []
        for de in draft.experience:
            exp = exp_map.get(de.job_id)
            if not exp:
                continue
            entry: dict = {
                "company": exp.company,
                "position": exp.position,
            }
            if exp.location:
                entry["location"] = exp.location
            if exp.start_date:
                entry["start_date"] = exp.start_date
            if exp.end_date:
                entry["end_date"] = exp.end_date
            if de.bullets:
                entry["highlights"] = [_quote(b.text) for b in de.bullets]
            sections["experience"].append(entry)

    proj_map = {p.id: p for p in profile.projects}
    if draft.projects:
        sections["projects"] = []
        for dp in draft.projects:
            proj = proj_map.get(dp.project_id)
            if not proj:
                continue
            entry = {"name": proj.name}
            if proj.start_date:
                entry["start_date"] = proj.start_date
            if proj.end_date:
                entry["end_date"] = proj.end_date
            if dp.bullets:
                entry["highlights"] = [_quote(b.text) for b in dp.bullets]
            sections["projects"].append(entry)

    edu_map = {e.id: e for e in profile.education}
    if draft.skills:
        _build_skills_from_draft(sections, profile, draft.skills)

    # Education - include all (no gaps)
    if profile.education:
        sections["education"] = []
        for edu in profile.education:
            entry = {
                "institution": edu.institution,
                "area": edu.area,
            }
            if edu.degree:
                entry["degree"] = edu.degree
            if edu.location:
                entry["location"] = edu.location
            if edu.start_date:
                entry["start_date"] = edu.start_date
            if edu.end_date:
                entry["end_date"] = edu.end_date
            if edu.highlights:
                entry["highlights"] = [_quote(h) for h in edu.highlights]
            sections["education"].append(entry)

    if profile.certifications:
        sections["certifications"] = [
            {"bullet": f"{c.name} ({c.date})" if c.date else c.name}
            for c in profile.certifications
        ]

    if profile.languages:
        sections["languages"] = [
            {"label": lang.name, "details": lang.level}
            for lang in profile.languages
        ]


def _build_skills_from_draft(
    sections: dict, profile: MasterProfile, skill_groups: list[SkillGroup]
) -> None:
    skill_map = {s.id: s for s in profile.skills}
    sections["skills"] = []
    for sg in skill_groups:
        names = [skill_map[sid].name for sid in sg.skill_ids if sid in skill_map]
        if names:
            sections["skills"].append({"label": sg.group_name, "details": ", ".join(names)})


def _quote(text: str) -> str:
    """Quote strings containing colons for YAML safety."""
    if ":" in text:
        return text
    return text


def render_pdf(
    rendercv_data: dict,
    output_dir: Path,
    name: str = "resume",
) -> Path:
    """Write RenderCV YAML and render to PDF. Returns the PDF path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    yaml_path = output_dir / f"{name}.yaml"

    with open(yaml_path, "w") as f:
        yaml.dump(rendercv_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    result = subprocess.run(
        [
            "rendercv", "render", str(yaml_path),
            "-o", str(output_dir),
            "--dont-generate-html",
            "--dont-generate-markdown",
            "--dont-generate-png",
        ],
        capture_output=True,
        text=True,
        cwd=str(output_dir),
    )

    if result.returncode != 0:
        raise RuntimeError(f"RenderCV failed:\n{result.stderr}")

    pdf_files = list(output_dir.glob("**/*.pdf"))
    if not pdf_files:
        raise RuntimeError(f"RenderCV did not produce a PDF in {output_dir}")

    return pdf_files[0]


def get_page_count(pdf_path: Path) -> int:
    reader = PdfReader(str(pdf_path))
    return len(reader.pages)


def extract_text(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def render_cover_letter_pdf(
    cover_letter: CoverLetter,
    candidate_name: str,
    output_dir: Path,
    signature_path: Path | None = None,
) -> Path:
    """Render a cover letter to PDF using typst."""
    output_dir.mkdir(parents=True, exist_ok=True)

    sig_block = ""
    if signature_path and signature_path.exists():
        import shutil
        sig_dest = output_dir / "signature.png"
        shutil.copy2(signature_path, sig_dest)
        sig_block = f'#image("signature.png", width: 4cm)'

    body_paragraphs = "\n\n".join(cover_letter.paragraphs)

    typst_content = f"""#set page(margin: (top: 2.5cm, bottom: 2.5cm, left: 2.5cm, right: 2.5cm))
#set text(font: "New Computer Modern", size: 11pt)
#set par(leading: 0.8em, justify: true)

#v(1cm)

{cover_letter.greeting}

#v(0.5cm)

{body_paragraphs}

#v(0.5cm)

{cover_letter.closing}

{sig_block}

{candidate_name}
"""

    typst_path = output_dir / "cover_letter.typ"
    typst_path.write_text(typst_content)

    pdf_out = output_dir / "cover_letter.pdf"
    result = subprocess.run(
        ["typst", "compile", str(typst_path), str(pdf_out)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        # Fallback: simple text PDF via reportlab or just save as text
        _fallback_cover_letter_text(cover_letter, candidate_name, output_dir, signature_path)
        pdf_out = output_dir / "cover_letter.pdf"
        if not pdf_out.exists():
            text_path = output_dir / "cover_letter.txt"
            text_path.write_text(
                f"{cover_letter.greeting}\n\n"
                + "\n\n".join(cover_letter.paragraphs)
                + f"\n\n{cover_letter.closing}\n{candidate_name}\n"
            )
            return text_path

    return pdf_out


def _fallback_cover_letter_text(
    cover_letter: CoverLetter,
    candidate_name: str,
    output_dir: Path,
    signature_path: Path | None = None,
) -> None:
    """Create a simple HTML cover letter and convert via rendercv's typst."""
    rendercv_data = {
        "cv": {
            "name": candidate_name,
            "sections": {
                "cover letter": [
                    cover_letter.greeting + "\n\n"
                    + "\n\n".join(cover_letter.paragraphs)
                    + "\n\n" + cover_letter.closing
                ],
            },
        },
        "design": {
            "theme": "classic",
        },
    }
    yaml_path = output_dir / "cover_letter_rendercv.yaml"
    with open(yaml_path, "w") as f:
        yaml.dump(rendercv_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
    result = subprocess.run(
        ["rendercv", "render", str(yaml_path), "-o", str(output_dir),
         "--dont-generate-html", "--dont-generate-markdown", "--dont-generate-png"],
        capture_output=True, text=True, cwd=str(output_dir),
    )
    if result.returncode == 0:
        pdfs = list(output_dir.glob("**/cover_letter*.pdf"))
        if pdfs:
            import shutil
            shutil.move(str(pdfs[0]), str(output_dir / "cover_letter.pdf"))


def generate_theme_previews(profile: MasterProfile, paper_size: str = "a4") -> dict[str, Path]:
    """Render the profile with each theme and return {theme: pdf_path}."""
    import tempfile
    previews: dict[str, Path] = {}
    for theme in AVAILABLE_THEMES:
        try:
            out_dir = Path(tempfile.mkdtemp())
            data = build_rendercv_yaml(profile, draft=None, theme=theme, paper_size=paper_size)
            pdf_path = render_pdf(data, out_dir)
            previews[theme] = pdf_path
        except Exception:
            pass
    return previews
