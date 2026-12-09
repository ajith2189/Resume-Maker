from resume_tailor.llm import DemoLLMClient, get_llm_client
from resume_tailor.models import JobAnalysis, Selection, Draft, Verification, ReviewResult


def test_demo_client_returns_job_analysis():
    client = DemoLLMClient()
    result, cost = client.call("analyze_jd", "dummy prompt", JobAnalysis)
    assert isinstance(result, JobAnalysis)
    assert result.company == "NovaLedger"
    assert cost.step == "analyze_jd"
    assert cost.total_cost == 0.0


def test_demo_client_returns_selection():
    client = DemoLLMClient()
    result, cost = client.call("select", "dummy prompt", Selection)
    assert isinstance(result, Selection)
    assert len(result.experience) > 0


def test_demo_client_returns_draft():
    client = DemoLLMClient()
    result, cost = client.call("write", "dummy prompt", Draft)
    assert isinstance(result, Draft)
    assert result.summary.text
    assert len(result.experience) > 0


def test_demo_client_returns_verification():
    client = DemoLLMClient()
    result, cost = client.call("verify", "dummy prompt", Verification)
    assert isinstance(result, Verification)
    assert result.passed is True


def test_demo_client_returns_review():
    client = DemoLLMClient()
    result, cost = client.call("review", "dummy prompt", ReviewResult)
    assert isinstance(result, ReviewResult)
    assert isinstance(result.draft, Draft)


def test_get_llm_client_demo():
    client = get_llm_client(demo=True)
    assert isinstance(client, DemoLLMClient)


def test_get_llm_client_no_key():
    import os
    old = os.environ.pop("ANTHROPIC_API_KEY", None)
    try:
        client = get_llm_client(demo=False)
        assert client is None
    finally:
        if old:
            os.environ["ANTHROPIC_API_KEY"] = old
