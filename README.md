<div align="center">

# 📄 Resume Tailor

**Paste a job description. Pick a template. Get a tailored one-page resume PDF.**

Built from *your own* master profile, using only facts you wrote.

![Python](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![LiteLLM](https://img.shields.io/badge/LLM-LiteLLM-8A2BE2)
![RenderCV](https://img.shields.io/badge/PDF-RenderCV-2E8B57)
![Runs locally](https://img.shields.io/badge/runs-locally-success)

</div>

---

## ✨ Features

- 🎯 **Tailored to each job**: analyzes the JD, selects your most relevant experience, and writes it up
- 🔒 **Honest by design**: every bullet, summary line and skill must point to source IDs in your profile. Unknown IDs, invented numbers and new skills are rejected
- 🛡️ **Private**: your contact details are stripped before any API call
- 🎨 **Layout is never AI's job**: the model returns JSON only; [RenderCV](https://docs.rendercv.com) handles templates, fonts and spacing
- 🤖 **Any LLM**: Anthropic, OpenAI, Mistral, Groq, Ollama, OpenRouter and more, via LiteLLM
- 💬 **Chat editing** for resumes and cover letters, plus ✉️ **cover letter** generation
- 🧪 **Demo mode**: try the whole flow with no API key
- 🗂️ **Run history**: every run is saved locally, so you can re-render without new API calls
- 💸 **Cost summary** across runs

## 🔄 How it works

```
Job description ──► Analyze ──► Select facts ──► Write ──► Verify ──► Review ──► PDF
                                      ▲                        │
                              master profile          rejects anything not in it
```

Only the AI steps touch the cloud. Everything else (UI, storage, checks, rendering) runs on your machine for free.

## 🚀 Quick start

Requires **Python 3.12+**.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

1. Copy `data/master_profile.example.yaml` to `data/master_profile.yaml` and fill in your details.
2. *(Optional)* Copy `.env.example` to `.env` and add your API key, or set it on the app's Settings page.

> 🔐 `.env`, `data/master_profile.yaml` and `runs/` are gitignored, so your private data stays on your computer.

## 🕹️ Usage

```bash
streamlit run app.py             # local web UI (localhost only)
python -m resume_tailor --help   # command line
pytest -q                        # tests (never call a real API)
```

## 🗺️ Project layout

| Path | What it holds |
|---|---|
| `app.py` | Streamlit UI |
| `src/resume_tailor/` | Pipeline, LLM client, checks, rendering, storage |
| `prompts/*.md` | Editable prompts for every step |
| `docs/SPEC.md` | Full specification |
| `BUILD_GUIDE.md` | Phase-by-phase build guide |
| `tests/` | Test suite |

## 🧭 Golden rules

1. **No invented facts.** Output is checked against your profile.
2. **Contact details never leave your machine.**
3. **AI never touches layout.**
4. **Structured outputs only.** Every call is validated by a Pydantic schema.
5. **Secrets stay in `.env`.** The Settings page shows only the last 4 characters of your key.
6. **Prompts are plain Markdown** in `prompts/`, so you can edit them.
