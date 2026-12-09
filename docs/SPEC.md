# Resume Tailor — Specification

## 1. Goal
Turn **one job description + one chosen template** into the **best possible honest,
one-page resume PDF**, using:
- a rich master profile that I maintain once (`data/master_profile.yaml`),
- a top Claude model for all thinking/writing steps (cloud, paid per use),
- free local tools for everything else (UI, storage, rendering, checks).

### Non-goals
- No hosting online, no user accounts, no multi-user support.
- No AI-generated layout or design.
- No "keyword stuffing" or adding skills I don't have.

## 2. Architecture

```
            ┌──────────────── my computer (free) ─────────────────┐
 JD text ──►│ Streamlit UI ─► pipeline.py                          │
 theme   ──►│                  │                                   │
            │   profile.py: load master_profile.yaml, strip contact│
            │                  │                                   │
            │   llm.py ────────┼──────────► Claude API (cloud)     │
            │                  │            only content as JSON   │
            │   checks.py: IDs, numbers, banned phrases, lengths   │
            │   render.py: RenderCV YAML ─► PDF (Typst, local)     │
            │   storage.py: runs/<date>-<company>-<role>/          │
            └──────────────────────────────────────────────────────┘
```

## 3. Folder layout

```
resume-tailor/
  CLAUDE.md
  BUILD_GUIDE.md
  .env.example            # ANTHROPIC_API_KEY=...
  .env                    # real key, gitignored
  .gitignore
  config.yaml             # model, limits, defaults (see section 8)
  requirements.txt
  app.py                  # Streamlit UI
  docs/SPEC.md
  data/
    master_profile.example.yaml   # fictional example, committed
    master_profile.yaml           # my real profile, gitignored
  jobs/
    example_jd.txt                # fictional JD for testing
  prompts/
    analyze_jd.md
    select.md
    write.md
    verify.md
    review.md
    cover_letter.md       # phase 5
  src/resume_tailor/
    __init__.py
    __main__.py           # CLI entry: python -m resume_tailor
    config.py
    models.py             # all Pydantic models
    profile.py            # load, validate, sanitize master profile
    llm.py                # Anthropic client wrapper
    pipeline.py           # the steps, in order
    checks.py             # deterministic checks (no AI)
    render.py             # build RenderCV YAML, render, page count, text extract
    storage.py            # run folders, JD hash cache
  runs/                   # gitignored
  tests/
```

## 4. Master profile (`data/master_profile.yaml`)
The richer this file, the better every resume. It is my "brag document": it can be
long (5+ pages of facts). Example: `data/master_profile.example.yaml`.

Top-level keys:
- `contact` — name, email, phone, location, website, linkedin, github.
  **Never sent to the API.** Only used by `render.py`.
- `style` — `voice_samples` (5–10 of my best bullets, used as style examples),
  `banned_phrases` (words to never use), `spelling` (`en-US` or `en-GB`).
- `summary_facts` — list of `{id, text}` raw facts for the summary.
- `experience` — list of jobs: `{id, company, position, location, start_date,
  end_date, context, bullets: [...]}`.
- `projects` — same shape as experience (`name` instead of `company`).
- `education` — `{id, institution, degree, area, start_date, end_date, location, highlights}`.
- `skills` — `{id, name, category, level, years, evidence: [bullet ids]}`.
- `certifications`, `awards`, `languages` — simple lists with `id`.

Every bullet: `{id, text, facts: [...], tags: [...], priority: 1-3}`.
- `text`: my own best wording of the achievement.
- `facts`: the hard facts the AI may use (tools, numbers, team sizes, outcomes).
  **Any number in an output bullet must appear in `text` or `facts` of its sources.**
- `tags`: free keywords for matching.
- `priority`: 1 = always strong, 3 = only if relevant.

IDs must be unique across the whole file. `profile.py` validates this and fails with
a clear message.

## 5. The pipeline
All AI steps use the model from `config.yaml` (default `claude-opus-5-5`) with
structured outputs. Each step's prompt is loaded from `prompts/<step>.md` and filled
with the inputs below. Each step's input and output is saved as JSON in the run folder.

### Step 0 — Prepare (local, no AI)
- Load + validate master profile. Build `ai_profile` = profile **without `contact`**.
- Compute a hash of the JD text. If a finished run with the same hash and the same
  profile version exists, offer to reuse it.
- Simple local keyword overlap (JD words vs skill names/tags) → `local_hints`.

### Step 1 — Analyze JD (AI)
Input: JD text.
Output `JobAnalysis`:
- `company`, `role_title`, `seniority`, `domain`
- `must_have`: list of `{requirement, jd_quote}`
- `nice_to_have`: list of `{requirement, jd_quote}`
- `responsibilities`: list of strings
- `keywords`: exact phrases from the JD that an ATS will search for
- `tone`: short description (e.g. "formal enterprise", "startup, hands-on")
Prompt rules: quote the JD exactly in `jd_quote`; do not guess requirements that are
not in the JD.

### Step 2 — Select (AI)
Input: `JobAnalysis`, `ai_profile`, `local_hints`, limits from config.
Output `Selection`:
- `summary_fact_ids`
- `experience`: list of `{job_id, bullet_ids (ranked), why}` — all jobs stay on the
  resume (no gaps), but weak ones get fewer bullets
- `project_ids`, `skill_ids` (ranked), `education_ids`, `extra_ids`
- `coverage`: for each must-have/nice-to-have → `{requirement, matched_ids, status:
  strong|partial|missing}`
- `missing_requirements`: list (shown to me only, never put on the resume)
Prompt rules: choose only IDs that exist; prefer bullets with numbers and outcomes;
respect max bullets per job and max skills.

### Step 3 — Write (AI)
Input: `JobAnalysis`, `Selection`, the full source items for the selected IDs,
`style` block.
Output `Draft`:
- `summary`: `{text, source_ids}` (2–3 lines)
- `experience`: list of `{job_id, bullets: [{text, source_ids}]}`
- `projects`: same shape
- `skills`: list of `{group_name, skill_ids}` (skills are rendered from the profile by
  ID, so the AI can't invent skill names)
Prompt rules:
- Rewrite bullets in the JD's language (use its keywords where they are TRUE).
- Pattern: strong verb + what I did + tool/context + measurable result.
- Use only facts from the cited sources. Never add tools, numbers, team sizes or
  outcomes that are not in the sources. If a fact is missing, keep the bullet less
  specific rather than inventing.
- Match my voice using `voice_samples`. Never use `banned_phrases`.
- Max characters per bullet from config (so lines don't wrap badly).

### Step 4 — Verify (local checks + AI audit)
**Local checks (`checks.py`, deterministic, run first):**
- every `source_id` exists and is of the right type
- every number in output text appears in the cited sources' `text`/`facts`
- no banned phrase (case-insensitive)
- bullet length ≤ limit, bullet counts ≤ limits
- no contact details in any API payload (also covered by a test)
**AI audit (separate call, the model acts as a strict fact-checker):**
Input: `Draft` + cited source items. Output `Verification`:
`issues: [{location, claim, problem: unsupported|exaggerated|wrong_number|
banned_phrase|vague|keyword_stuffing|too_long, suggestion}]`, `passed: bool`.

### Step 5 — Review and revise (AI)
Input: `Draft`, `Verification` issues (local + AI), `JobAnalysis`.
The model acts as a demanding recruiter for this exact role: finds weak lines,
missing must-have keywords that ARE supported by my profile, generic phrasing,
repetition. Output: revised `Draft` + `changes` list.
Then run Step 4 again on the revised draft. Loop at most `max_revision_rounds`
(config, default 2). If issues remain, show them in the UI instead of hiding them.

### Step 6 — Render (local)
- Build RenderCV YAML: `contact` from profile + final draft + chosen theme + page
  settings. Skills are rendered from the profile by ID.
- Run RenderCV → PDF. Check page count with `pypdf`.
- **Page fit loop (no AI):** if pages > `page_limit`, drop the lowest-ranked bullet
  from the job with the most bullets, re-render; repeat until it fits.
- **ATS check:** extract text from the PDF with `pypdf`; confirm section headings,
  name, and each `JobAnalysis.keywords` item that is in the draft can be found in the
  extracted text. Report a keyword coverage % (computed in code).

### Step 7 — Human review (UI)
Show each bullet next to its source bullet(s). Buttons per bullet: Accept / Edit /
Regenerate (regenerate = Step 3 for that one bullet + Step 4 checks). Re-render on
change. Show `missing_requirements` and the coverage table on the side.

## 6. LLM wrapper (`llm.py`)
- Defines a `BaseLLMClient` interface (abstract base class) with one method:
  `call(step_name, prompt_vars, output_model) -> output_model instance`.
- **`ClaudeLLMClient`** — the real client. Uses the official `anthropic` SDK; reads
  `ANTHROPIC_API_KEY` from `.env`. Uses structured outputs
  (`client.messages.parse` with `output_format=`). Note from the docs: constraints
  like `maxLength`/`minimum` are not sent to the model but the SDK validates them —
  so also enforce limits in `checks.py`. Uses adaptive thinking
  (`thinking: {type: "adaptive"}`) for Steps 2–5. Retries with backoff on rate
  limit / overload errors (max 3). Records input/output tokens per call and
  estimates cost using prices from `config.yaml`; writes `cost.json` in the run
  folder.
- **`DemoLLMClient`** — a fake client that returns pre-built sample outputs matching
  each step's output model. Used for demo mode and all tests. Never calls any API.
- The real and fake clients share the same `BaseLLMClient` interface so pipeline
  code works identically with both.
- **No-key mode:** if `ANTHROPIC_API_KEY` is not set, `get_llm_client()` returns
  `None` for the real client. The pipeline checks this and refuses to run AI steps,
  but all local features (profile validation, rendering, run history) still work.
  The UI shows a clear message with a link to the Settings page.

## 7. UI (`app.py`, Streamlit, localhost only)
Main page:
- Large text box: paste JD
- Optional fields: company name, role (auto-filled from Step 1 if empty)
- Dropdown: theme (list RenderCV's available themes)
- Dropdown: paper size (A4 / US Letter)
- Button: **Generate** (AI mode, requires API key)
- Button: **Demo (no API key)** — runs the whole pipeline with `DemoLLMClient`,
  clearly labeled "DEMO — not real AI output" in the UI and in the run folder name
- Progress display: Step 1 … Step 6
- Result: PDF preview + Download button, coverage table, missing requirements,
  remaining issues, cost of this run
- Review panel (Step 7)
Sidebar:
- History of past runs (open, re-render with another theme without new API calls)
- Link to open `master_profile.yaml` path, and a "Validate profile" button

**No-key mode:** if there is no API key, the AI features are disabled with a clear
message and a link to the Settings page. Everything else works: profile validation,
theme preview, rendering the full master profile to PDF, run history and re-rendering.
The Demo button always works regardless of API key.

Settings page (separate Streamlit page):
- Masked input to paste the Anthropic API key, a Save button, a "Test key" button
  (one tiny API call that shows OK or the error), and a "Remove key" button.
- The key is saved only in the gitignored `.env` file. If `.env` already has a key,
  show only the last 4 characters. Never show, print or log the full key anywhere,
  including error messages and run folders.
- Model selector, default theme, paper size, and limits (saved to `config.yaml`).

## 8. `config.yaml`
```yaml
model: claude-opus-5-5          # used for all AI steps
step_models: {}                 # optional per-step override, e.g. {analyze_jd: claude-sonnet-5-5}
max_tokens: 8000
thinking: true                  # use extended/adaptive thinking where supported
max_revision_rounds: 2
page_limit: 1
paper_size: a4                  # a4 | us-letter
default_theme: classic
limits:
  summary_max_chars: 350
  bullet_max_chars: 200
  max_bullets_per_job: 5
  max_bullets_older_jobs: 2     # jobs ending > 5 years ago
  max_projects: 2
  max_skills: 14
prices_per_million_tokens:      # update from platform.claude.com/docs pricing page
  claude-opus-5-5: {input: 4.00, output: 20.00}
  claude-sonnet-5-5: {input: 2.00, output: 10.00}
```

## 9. Phases and acceptance criteria

### Phase 0 — Skeleton
Folders, `requirements.txt`, `.venv`, `config.py` loading `config.yaml` + `.env`,
empty modules, one passing test. **Done when:** `pytest -q` passes and
`python -m resume_tailor --help` works.

### Phase 1 — Profile + rendering (no AI)
`models.py` profile models, `profile.py` (load, validate unique IDs, sanitize),
`render.py` (full profile → RenderCV YAML → PDF, page count, text extract).
CLI: `python -m resume_tailor render --theme <name>`.
**Done when:** the example profile renders to a PDF in every available theme, and a
test proves `sanitize()` removes all contact data.

### Phase 2 — AI pipeline (Steps 0–3, 6)
`llm.py`, prompts for Steps 1–3, `pipeline.py`, `storage.py`.
CLI: `python -m resume_tailor tailor <jd.txt> --theme <name>`.
**Done when:** a sample JD produces a tailored PDF and a run folder with all JSON
files and `cost.json`; tests (with mocked client) prove no contact data is sent.

### Phase 3 — Guardrails (Steps 4–5, page fit, ATS check)
`checks.py`, prompts for verify + review, revision loop, page-fit loop, ATS text
check, keyword coverage.
**Done when:** a test with a planted fake number / fake skill / unknown ID is
caught; a too-long draft is cut to one page automatically.

### Phase 4 — Streamlit UI (Step 7)
Everything in section 7.
**Done when:** I can paste a JD, pick a theme, generate, review bullets, and download
the PDF without using the terminal (except `streamlit run app.py`).

### Phase 5 — Extras (optional)
- Cover letter (same honesty rules, `prompts/cover_letter.md`)
- Re-render past runs in a different theme (no API call)
- Cost summary across runs
- A Claude Code skill `/tailor` that runs the same steps inside Claude Code
