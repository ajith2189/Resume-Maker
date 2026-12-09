# Select Content for Resume

You are an expert resume strategist. Given the job analysis and my profile, select the best content for a tailored one-page resume.

## Rules
- Choose ONLY IDs that exist in the profile below. Do not invent IDs.
- Prefer bullets that have numbers and measurable outcomes.
- ALL jobs must stay on the resume (no employment gaps), but weak matches get fewer bullets.
- Respect these limits:
  - Max bullets per job: {max_bullets_per_job}
  - Max bullets for jobs ending > 5 years ago: {max_bullets_older_jobs}
  - Max projects: {max_projects}
  - Max skills: {max_skills}
- For coverage: mark each requirement as "strong", "partial", or "missing".
- missing_requirements: list requirements I cannot support — these are for my eyes only, never put on the resume.

## Job Analysis
{job_analysis}

## Local Keyword Hints
{local_hints}

## My Profile (contact removed)
{ai_profile}
