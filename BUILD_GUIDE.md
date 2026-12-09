# Build guide — Resume Tailor with Claude Code

Follow these steps in order. Each phase is one Claude Code session.
Total time: about 3–6 evenings, depending on how much you test.

---

## Step 1 — Get the accounts (one time)

| What | Why | Cost |
|---|---|---|
| Claude **Pro or Max** plan (claude.ai) | To use Claude Code, which writes the app for you. The free plan does not include Claude Code. | Monthly subscription |
| **Claude Console** account (platform.claude.com) + API key + some credit | The finished app calls the Claude API. This is billed per use, separately from your Pro/Max plan. | Roughly $0.50–1 per resume with Opus 5.5 (all steps + revision rounds) |

Create the API key in the Console under **API keys**. Keep it secret.

## Step 2 — Install tools on your computer (one time)

1. **Python 3.12 or newer** (RenderCV needs 3.12+). Check: `python --version`
2. **Git** (Windows: install "Git for Windows" — Claude Code also uses its Bash). Check: `git --version`
3. **Node.js** (only needed for the optional RenderCV skill in step 4). Check: `node --version`
4. **Claude Code** — open a terminal and run:
   - macOS / Linux / WSL: `curl -fsSL https://claude.ai/install.sh | bash`
   - Windows PowerShell: `irm https://claude.ai/install.ps1 | iex`
   - Then open a NEW terminal and check: `claude --version`

## Step 3 — Create the project

1. Unzip this starter kit into a folder, e.g. `resume-tailor`.
2. Open a terminal in that folder and run:
   ```
   git init
   git add .
   git commit -m "Starter kit"
   ```
3. Copy `.env.example` to `.env` and paste your API key into `.env`.

## Step 4 — (Optional, recommended) Add the RenderCV skill

RenderCV publishes an AI skill that teaches coding agents its exact YAML format.
In the project folder run:
```
npx skills add rendercv/rendercv-skill
```

## Step 5 — Start Claude Code

In the project folder run `claude` and log in with your Pro/Max account when the
browser opens. Claude Code reads `CLAUDE.md` automatically every session.

**How to work each phase:**
1. Press `Shift+Tab` until the status bar shows **plan mode on**.
2. Paste the phase prompt below.
3. Read the plan. Ask questions. Say "approved" when happy (plan mode ends and it builds).
4. When it's done: try it yourself, then ask it to commit.
5. Type `/clear` before starting the next phase (fresh context = better work).

---

## Phase 0 — Skeleton

```
Read CLAUDE.md and docs/SPEC.md fully. Then build Phase 0 from SPEC section 9:
project skeleton, requirements.txt, config.yaml (from SPEC section 8), config loader
for config.yaml and .env, the CLI entry point, and one passing test.
Before you start, tell me anything in the spec that is unclear.
```

## Phase 1 — Profile and rendering (no AI yet)

```
Build Phase 1 from docs/SPEC.md. Check the current RenderCV docs for the YAML schema
and list of themes before writing render.py. The example profile must render to a
PDF in every available theme. Add the test that proves sanitize() removes all
contact data. Show me the command to render the example.
```
Try it: `python -m resume_tailor render --theme classic` and open the PDF.

## Your homework — fill your real master profile

This is the most important step for quality. Put your old resume in
`data/old_resume.pdf`, then (normal mode, not plan mode):
```
Read data/old_resume.pdf and data/master_profile.example.yaml. Create
data/master_profile.yaml with my real data in the same format.
Then interview me one job at a time to add what is missing: team size, context,
tools, and measurable results. Ask short questions. NEVER invent a number or a
fact — if I don't know, leave it out. At the end, run the profile validator.
```
Spend time here. Add every project and result you can remember. Long is good.

## Phase 2 — AI pipeline

```
Build Phase 2 from docs/SPEC.md (Steps 0–3 and Step 6). First check the current
Claude API docs for structured outputs and thinking parameters for the model in
config.yaml. Write the prompts for analyze_jd, select and write in prompts/,
following all prompt rules in the spec. Tests must mock the Anthropic client.
Use jobs/example_jd.txt for a manual test run at the end and show me the cost.
```
Try it: `python -m resume_tailor tailor jobs/example_jd.txt --theme sb2nov`
Then try it with a real job ad you want to apply to.

## Phase 3 — Guardrails

```
Build Phase 3 from docs/SPEC.md: checks.py, the verify and review prompts, the
revision loop, the page-fit loop, the ATS text check and keyword coverage.
Add tests that plant a fake number, a fake skill and an unknown ID in a draft and
prove each one is caught.
```

## Phase 4 — The UI

```
Build Phase 4 from docs/SPEC.md: the Streamlit app with JD box, theme and paper
size dropdowns, progress, PDF preview and download, the bullet review panel,
coverage table, missing requirements, cost, and run history in the sidebar.
Keep it simple and clean.
```
Try it: `streamlit run app.py` — it opens in your browser on localhost.

## Phase 5 — Extras (optional)

```
Build Phase 5 from docs/SPEC.md: cover letter, re-render past runs in another
theme without API calls, and a cost summary across runs.
```

---

## Daily use (after it's built)

1. Open a terminal in the project folder, activate `.venv`
2. `streamlit run app.py`
3. Paste the job description → pick a theme → **Generate**
4. Review the bullets, fix anything, download the PDF

## Improving quality over time

- **Better input beats better prompts.** Keep adding facts and numbers to your profile.
- If you don't like a phrasing, edit `prompts/write.md` or add to `banned_phrases`.
- Compare 2 models on 3 real job ads (change `model` in `config.yaml`) and keep the
  one whose writing you like best.
- Ask Claude Code: "Look at runs/<folder> — why did the resume miss X?" It can read
  every step's JSON and fix the prompt.

## If something breaks

- Paste the full error into Claude Code and ask it to fix it.
- `claude doctor` checks your Claude Code installation.
- API errors 401 = wrong key in `.env`; 429/529 = rate limit or overload, just retry.
