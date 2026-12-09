from resume_tailor.checks import run_local_checks
from resume_tailor.config import load_config
from resume_tailor.llm import DemoLLMClient
from resume_tailor.models import Draft, DraftBullet, DraftExperience, DraftSummary, SkillGroup
from resume_tailor.profile import load_profile, EXAMPLE_PROFILE_PATH


def test_demo_draft_passes_checks():
    """The demo draft should pass all local checks with the example profile."""
    client = DemoLLMClient()
    draft, _ = client.call("write", "", Draft)
    profile = load_profile(EXAMPLE_PROFILE_PATH)
    cfg = load_config()
    issues = run_local_checks(draft, profile, cfg)
    assert issues == [], f"Issues found: {issues}"


def test_unknown_source_id_detected():
    profile = load_profile(EXAMPLE_PROFILE_PATH)
    cfg = load_config()
    draft = Draft(
        summary=DraftSummary(text="Test", source_ids=["FAKE-ID"]),
        experience=[],
        projects=[],
        skills=[],
    )
    issues = run_local_checks(draft, profile, cfg)
    id_issues = [i for i in issues if i["problem"] == "unknown_source_id"]
    assert len(id_issues) >= 1


def test_too_long_bullet_detected():
    profile = load_profile(EXAMPLE_PROFILE_PATH)
    cfg = load_config()
    long_text = "x" * 300
    draft = Draft(
        summary=DraftSummary(text="Test", source_ids=["sum-years"]),
        experience=[
            DraftExperience(job_id="acme", bullets=[
                DraftBullet(text=long_text, source_ids=["acme-retry"]),
            ]),
        ],
        projects=[],
        skills=[],
    )
    issues = run_local_checks(draft, profile, cfg)
    long_issues = [i for i in issues if i["problem"] == "too_long"]
    assert len(long_issues) >= 1
