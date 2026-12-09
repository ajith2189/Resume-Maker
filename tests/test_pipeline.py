import shutil
from pathlib import Path

from resume_tailor.pipeline import run_pipeline
from resume_tailor.profile import EXAMPLE_PROFILE_PATH


def test_demo_pipeline_end_to_end(tmp_path, monkeypatch):
    """Run the full pipeline in demo mode and check it produces a PDF."""
    import resume_tailor.storage as storage
    monkeypatch.setattr(storage, "RUNS_DIR", tmp_path / "runs")

    jd_path = Path(__file__).parent.parent / "jobs" / "example_jd.txt"
    jd_text = jd_path.read_text()

    result = run_pipeline(
        jd_text=jd_text,
        theme="classic",
        demo=True,
        profile_path=EXAMPLE_PROFILE_PATH,
    )

    assert result["pdf_path"].exists()
    assert result["pdf_path"].suffix == ".pdf"
    assert result["page_count"] >= 1
    assert result["cost"].total_cost == 0.0
    assert result["run_dir"].name.startswith("DEMO-")
    assert (result["run_dir"] / "step1_job_analysis.json").exists()
    assert (result["run_dir"] / "final_draft.json").exists()
    assert (result["run_dir"] / "cost.json").exists()
    assert (result["run_dir"] / "ats_check.json").exists()
