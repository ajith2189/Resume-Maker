# Resume Tailor — project rules for Claude Code

## What this project is
A personal app that runs on my own computer. I paste a job description (JD), pick a
template, and it builds a tailored one-page resume PDF from my master profile.

- **Only the AI model is in the cloud** (any LLM provider via LiteLLM). Everything
  else — UI, storage, rendering, checks — runs locally and costs nothing.
- Quality of the resume is the #1 goal. Token cost is not a concern.
- Honesty is non-negotiable: the resume may only contain facts from my master profile.

The full specification is in `docs/SPEC.md`. Read it before starting any phase.
The build order is in `BUILD_GUIDE.md`. Build one phase at a time.

## Tech stack
- Python 3.12+ (required by RenderCV), virtual env in `.venv`, deps in `requirements.txt`
- `litellm` (universal LLM gateway: Anthropic, OpenAI, Mistral, Groq, Ollama, HuggingFace, OpenRouter, custom)
- `anthropic` (kept for Anthropic-specific features), `pydantic` v2, `pyyaml`, `python-dotenv`
- `rendercv[full]` for YAML -> Typst -> PDF rendering
- `streamlit` for the local UI (runs on localhost only)
- `pypdf` for page count and text extraction checks
- `pytest` for tests

## Golden rules (never break these)
1. **No invented facts.** Every bullet, summary sentence and skill in the output must
   point to one or more source IDs in the master profile (`source_ids`). Code must
   reject output with unknown IDs, numbers that are not in the sources, or skills
   that are not in the profile.
2. **Contact details never leave the machine.** The `contact` block of the master
   profile is stripped before any API call. A test must prove this.
3. **AI never touches layout.** The model returns JSON content only. Templates,
   fonts, spacing and page size are handled by RenderCV locally.
4. **Structured outputs only.** Every API call uses a Pydantic model as the output
   schema via LiteLLM's `response_format` parameter. No free-text parsing.
5. **Secrets.** The API key lives only in `.env` (gitignored). Never print, log or
   write the full key to any other file, error message or run folder. The Settings
   page shows only the last 4 characters.
6. **Prompts live in `prompts/*.md`**, not inside Python code, so I can edit them.
7. **No key required.** The app works without an API key. AI features are disabled
   with a clear message and a link to the Settings page. Local features (profile
   validation, rendering, run history, demo mode) always work.
8. **Demo mode.** A `DemoLLMClient` returns prepared sample outputs so the whole UI
   flow can be tested without an API key. Demo results are clearly labeled.

## Check docs, don't guess
LiteLLM and RenderCV change often. Before writing code that uses either,
check the current docs:
- LiteLLM: https://docs.litellm.ai/docs/ (providers, models, structured output)
- Claude API: https://platform.claude.com/docs (Anthropic-specific features)
- RenderCV: https://docs.rendercv.com (YAML schema, themes, CLI / Python API)
If a doc and your memory disagree, follow the doc.

## Commands
- Create env: `python -m venv .venv` then activate it
  (Windows: `.venv\Scripts\activate`, macOS/Linux: `source .venv/bin/activate`)
- Install: `pip install -r requirements.txt`
- Tests: `pytest -q`
- CLI: `python -m resume_tailor --help`
- UI: `streamlit run app.py`

## Code conventions
- Source code in `src/resume_tailor/`, tests in `tests/`.
- Small modules with clear names (see folder layout in `docs/SPEC.md`).
- Type hints everywhere; Pydantic models for all data passed between steps.
- Tests never call any real API: use the DemoLLMClient. One optional live test
  may exist, skipped unless `RUN_LIVE_TESTS=1`.
- Save every run to `runs/<YYYY-MM-DD>-<company>-<role>/` (gitignored) so results can
  be inspected and re-rendered without new API calls.
- Keep the UI simple and functional. No login, no database server, no cloud hosting.

## How I want you to work
- Use plan mode for each phase: show me the plan, wait for my approval, then build.
- After each phase: run the tests, show me how to try it, and make a git commit.
- If something in the spec is unclear or seems wrong, ask me instead of guessing.
- Explain things in simple English — I am still learning.
