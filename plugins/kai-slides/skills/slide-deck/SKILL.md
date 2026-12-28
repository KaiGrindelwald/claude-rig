---
name: slide-deck
description: Make a presentation or slide deck - research talks, lab-meeting updates, paper presentations, project demos, class presentations, interview or pitch decks. Plans the talk first (audience, time, one takeaway, outline for approval), then writes Marp Markdown that builds to HTML, PDF or PPTX, or a Beamer deck for LaTeX, checks it with a slide linter, and can export an editable PowerPoint/Google Slides file. Use when the user asks for slides, a deck, a presentation or a talk, or to turn a paper, repo, report or notes into one.
---

# Slide deck

A talk is a story told in a fixed number of minutes to a specific audience. Slides support the speaker; they are not the speaker's script. Every rule below serves that.

## 1. Brief (ask only what you can't infer)

- **Audience:** who, and what they already know (lab mates, a course, recruiters, a conference).
- **Time:** minutes. Budget about one content slide per minute: 5 min -> 4-6 slides, 10 -> 8-12, 15 -> 12-16, 20 -> 15-20, 30+ -> about 0.8 per minute.
- **Takeaway:** the one sentence the audience should remember. Write it down; every slide must serve it.
- **Format:** Marp (default). Beamer if they ask for LaTeX/Beamer or the talk is math-heavy and they use Overleaf. An editable `.pptx` if collaborators will edit in PowerPoint or Google Slides (built from the Marp source, step 5).
- **Sources:** the paper, repo, report or notes the talk is about. Read them. For an arXiv paper and the `research` MCP server is available (kai-research), use `read_paper` and keep the section each number comes from.

## 2. Outline first

Unless the user says to skip it, reply with an outline and wait for approval before writing the deck:

1. The takeaway sentence and the slide budget for the time given.
2. A numbered list of slides: each with its **claim title** (a full sentence stating that slide's point, e.g. "Continuous batching gives 9x the throughput of one-at-a-time generation", not "Results") and one line on its content or figure.
3. Arc: problem -> why it is hard or matters -> approach -> evidence -> limits -> takeaway. A demo talk can be problem -> demo -> how it works -> what's next.

## 3. Write the deck

Start from [templates/talk.md](templates/talk.md) (Marp) or [templates/talk.tex](templates/talk.tex) (Beamer). Rules:

- **One idea per slide**, stated in the title as a claim. Title slide and section dividers are the only topic-only titles.
- **Numbers are copied, never improved.** Every number, metric, date and name comes from the sources or the user. Same value, unit and comparison. If a number you want doesn't exist, say so in the speaker notes; never estimate one onto a slide.
- **At most 6 bullets per slide, at most 12 words per bullet** (the linter errors above 20). Prefer a figure, table or diagram to bullets when the point is visual.
- **Figures:** reuse real figures from the source (repo `results/`, paper figures the user has), with a one-line caption saying what to look at. Use relative paths that exist.
- **Code:** at most 12 lines, only the lines that make the point.
- **Speaker notes on every content slide:** what to say, in 2-4 sentences, as an HTML comment at the end of the slide (`<!-- ... -->`; Marp shows these as presenter notes). In Beamer use `\note{...}`.
- **Credit** results that aren't the user's with a short citation on the slide.
- **End** on the takeaway, plus where to find more (repo, paper, contact), not on "Thank you / Questions?" alone.
- Math: `$...$` and `$$...$$` (Marp renders it with MathJax).

## 4. Check

Run the linter on Marp decks and fix every error before showing the deck:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/slidecheck.py" deck.md --minutes 10
```

It checks: Marp front matter, a title on every slide, bullet count and length, code length, images that exist on disk, speaker notes on content slides, and slide count against the time. Warnings are judgment calls; mention any you keep.

## 5. Build

Marp (needs Node; Chrome or Edge for PDF/PPTX):

```bash
npx -y @marp-team/marp-cli@latest deck.md --theme-set "${CLAUDE_SKILL_DIR}/themes/kai.css" --allow-local-files -o deck.html
npx -y @marp-team/marp-cli@latest deck.md --theme-set "${CLAUDE_SKILL_DIR}/themes/kai.css" --allow-local-files --pdf -o deck.pdf
npx -y @marp-team/marp-cli@latest deck.md --theme-set "${CLAUDE_SKILL_DIR}/themes/kai.css" --allow-local-files --pptx -o deck.pptx   # slides as images
```

Editable PowerPoint / Google Slides (titles, bullets, images, code and notes as real objects):

```bash
pip install python-pptx   # once
python "${CLAUDE_SKILL_DIR}/scripts/md2pptx.py" deck.md -o deck-editable.pptx
```

Beamer: `latexmk -pdf talk.tex` locally, or upload to Overleaf. Notes: `\setbeameroption{show notes on second screen=right}`.

## 6. Report

Say where the files are, the slide count against the time budget, the linter result, and anything left for the user (a figure to export, a number you couldn't source). Keep the summary short.
