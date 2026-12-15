# Resume Tailor

A personal app that runs on your own computer. Paste a job description, pick a
template, and get a tailored one-page resume PDF built from your master profile.

- **Only the AI model is in the cloud** (any provider via LiteLLM: Anthropic, OpenAI,
  Mistral, Groq, Ollama, OpenRouter, ...). UI, storage and PDF rendering are local.
- **No invented facts.** Every bullet, summary line and skill must point to source IDs
  in your master profile. Output with unknown IDs, new numbers or new skills is rejected.
- **Contact details never leave your machine.** The `contact` block is stripped before
  any API call.
- **The AI never touches layout.** It returns JSON content only; [RenderCV](https://docs.rendercv.com)
  handles templates, fonts and spacing.
- **Works without an API key.** Demo mode returns sample outputs so you can try the whole flow.

## Setup

Requires Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

1. Copy `data/master_profile.example.yaml` to `data/master_profile.yaml` and fill in your details.
2. (Optional) Copy `.env.example` to `.env` and add your API key, or enter it on the app's Settings page.

`.env`, `data/master_profile.yaml` and `runs/` are gitignored, so your private data stays local.

## Usage

```bash
streamlit run app.py             # local web UI (localhost only)
python -m resume_tailor --help   # command line
pytest -q                        # tests (never call a real API)
```

Every run is saved to `runs/<date>-<company>-<role>/` so you can inspect or re-render
it without new API calls.

## Project layout

| Path | What it holds |
|---|---|
| `app.py` | Streamlit UI |
| `src/resume_tailor/` | Pipeline, LLM client, checks, rendering, storage |
| `prompts/*.md` | Editable prompts for each step |
| `docs/SPEC.md` | Full specification |
| `BUILD_GUIDE.md` | Phase-by-phase build guide |
| `tests/` | Test suite |
