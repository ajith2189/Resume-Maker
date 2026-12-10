"""Pydantic models for profile, pipeline inputs/outputs, and API schemas."""

from __future__ import annotations

from pydantic import BaseModel


# ── Profile models ──────────────────────────────────────────────────────

class Contact(BaseModel):
    name: str
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    website: str | None = None
    linkedin: str | None = None
    github: str | None = None


class Style(BaseModel):
    spelling: str = "en-US"
    voice_samples: list[str] = []
    banned_phrases: list[str] = []


class SummaryFact(BaseModel):
    id: str
    text: str


class Bullet(BaseModel):
    id: str
    text: str
    facts: list[str] = []
    tags: list[str] = []
    priority: int = 2


class Experience(BaseModel):
    id: str
    company: str
    position: str
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    context: str = ""
    bullets: list[Bullet] = []


class Project(BaseModel):
    id: str
    name: str
    start_date: str = ""
    end_date: str = ""
    context: str = ""
    bullets: list[Bullet] = []


class Education(BaseModel):
    id: str
    institution: str
    degree: str = ""
    area: str = ""
    start_date: str = ""
    end_date: str = ""
    location: str = ""
    highlights: list[str] = []


class Skill(BaseModel):
    id: str
    name: str
    category: str = ""
    level: str = ""
    years: int | None = None
    evidence: list[str] = []


class Certification(BaseModel):
    id: str
    name: str
    date: str = ""


class Award(BaseModel):
    id: str
    name: str
    date: str = ""


class Language(BaseModel):
    id: str
    name: str
    level: str = ""


class MasterProfile(BaseModel):
    contact: Contact
    style: Style = Style()
    summary_facts: list[SummaryFact] = []
    experience: list[Experience] = []
    projects: list[Project] = []
    education: list[Education] = []
    skills: list[Skill] = []
    certifications: list[Certification] = []
    awards: list[Award] = []
    languages: list[Language] = []


# ── Pipeline output models (used as structured output schemas) ──────────

class Requirement(BaseModel):
    requirement: str
    jd_quote: str


class JobAnalysis(BaseModel):
    company: str
    role_title: str
    seniority: str
    domain: str
    must_have: list[Requirement] = []
    nice_to_have: list[Requirement] = []
    responsibilities: list[str] = []
    keywords: list[str] = []
    tone: str = ""


class ExperienceSelection(BaseModel):
    job_id: str
    bullet_ids: list[str] = []
    why: str = ""


class CoverageItem(BaseModel):
    requirement: str
    matched_ids: list[str] = []
    status: str = ""  # strong | partial | missing


class Selection(BaseModel):
    summary_fact_ids: list[str] = []
    experience: list[ExperienceSelection] = []
    project_ids: list[str] = []
    skill_ids: list[str] = []
    education_ids: list[str] = []
    extra_ids: list[str] = []
    coverage: list[CoverageItem] = []
    missing_requirements: list[str] = []


class DraftBullet(BaseModel):
    text: str
    source_ids: list[str] = []


class DraftExperience(BaseModel):
    job_id: str
    bullets: list[DraftBullet] = []


class DraftProject(BaseModel):
    project_id: str
    bullets: list[DraftBullet] = []


class SkillGroup(BaseModel):
    group_name: str
    skill_ids: list[str] = []


class DraftSummary(BaseModel):
    text: str
    source_ids: list[str] = []


class Draft(BaseModel):
    summary: DraftSummary
    experience: list[DraftExperience] = []
    projects: list[DraftProject] = []
    skills: list[SkillGroup] = []


class VerificationIssue(BaseModel):
    location: str
    claim: str
    problem: str  # unsupported|exaggerated|wrong_number|banned_phrase|vague|keyword_stuffing|too_long
    suggestion: str = ""


class Verification(BaseModel):
    issues: list[VerificationIssue] = []
    passed: bool = True


class ReviewChange(BaseModel):
    location: str
    before: str
    after: str
    reason: str


class ReviewResult(BaseModel):
    draft: Draft
    changes: list[ReviewChange] = []


# ── Cover letter ──────────────────────────────────────────────────────

class CoverLetter(BaseModel):
    greeting: str = "Dear Hiring Manager,"
    paragraphs: list[str] = []
    closing: str = "Sincerely,"
    source_ids: list[str] = []


# ── Chat edit ─────────────────────────────────────────────────────────

class ChatEditResult(BaseModel):
    draft: Draft
    explanation: str = ""
    changes_made: list[str] = []


class CoverLetterEditResult(BaseModel):
    cover_letter: CoverLetter
    explanation: str = ""
    changes_made: list[str] = []


# ── Cost tracking ───────────────────────────────────────────────────────

class StepCost(BaseModel):
    step: str
    input_tokens: int = 0
    output_tokens: int = 0
    input_cost: float = 0.0
    output_cost: float = 0.0
    total_cost: float = 0.0


class RunCost(BaseModel):
    steps: list[StepCost] = []
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost: float = 0.0
    model: str = ""
