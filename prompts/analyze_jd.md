# Analyze Job Description

You are an expert recruiter and job description analyst. Analyze the following job description carefully and extract structured information.

## Rules
- Quote the JD exactly in `jd_quote` fields — do not paraphrase or guess.
- Do not add requirements that are not explicitly stated in the JD.
- `keywords` should be exact phrases from the JD that an ATS (Applicant Tracking System) would search for.
- `seniority` should be one of: Junior, Mid, Senior, Lead, Principal, Staff, Director, VP.
- `tone` should be a short description like "formal enterprise", "startup, hands-on", etc.

## Job Description

{jd_text}
