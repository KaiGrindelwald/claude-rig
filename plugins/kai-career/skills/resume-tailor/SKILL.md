---
name: resume-tailor
description: Tailor a resume or CV to a specific job description - map each requirement to evidence in the resume, reorder and reword bullets toward the role, list honest gaps, and edit LaTeX resumes in place. Use when the user shares a resume (text, Markdown or LaTeX) together with a job posting, role or company and asks to tailor, target, adapt or improve it for that role.
---

# Resume tailor

A tailored resume puts the candidate's most relevant real evidence where a screener looks first. It never adds experience the candidate doesn't have: an invented skill fails in the first interview and can cost the offer. Everything below follows from that.

## Hard rules

1. **Nothing new.** Every skill, tool, language, employer, title, date, metric and claim in your output must already appear in the resume or the user's message. If the job asks for something the resume lacks (a language, a certification, years of experience), it goes in the gap list, never into a bullet or the skills line.
2. **Numbers are copied, not improved.** Keep every metric exactly as written: same value, unit and comparison ("9.0x vs sequential generate" stays that). Don't round, combine or extrapolate.
3. **Reword, reorder, cut.** You may lead with the evidence the role cares about, use the posting's terminology where it describes the same thing, merge or drop less relevant bullets, and reorder sections or projects.
4. **Keep the format.** For LaTeX, keep the user's macros (`\resumeItem{...}`, `\resumeProjectHeading{...}{...}`), escape special characters (`%`, `&`, `_`, `$`, `#`), and don't add packages. Return edits the user can paste into the same file.
5. **Page budget.** If the user says one page, every addition needs a cut of similar length; say what you cut.

## Workflow

1. Pull the posting's requirements into a short list: must-haves, nice-to-haves, and the domain words the screener will scan for.
2. For each requirement, find the strongest evidence in the resume, or mark it as a gap.
3. Decide the order: which projects and bullets lead, which shrink, which go.
4. Rewrite the affected bullets: what was built, with what, and the result, in the posting's vocabulary where it is accurate.
5. Re-check every line of your output against rule 1 and rule 2 before answering.

## Output

1. **Requirement map:** a table with the columns requirement, evidence in the resume, and strength (strong, partial, or gap).
2. **Changes:** the rewritten section or bullets (LaTeX in a code block if the input was LaTeX), with one line on what moved or was cut.
3. **Gaps:** each missing requirement, and an honest way to address it outside the resume (a small project, coursework the user can confirm, or a line for the cover letter). Never suggest claiming it.
