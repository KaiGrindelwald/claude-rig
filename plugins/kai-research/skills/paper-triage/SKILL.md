---
name: paper-triage
description: Triage arXiv papers for a researcher - what the paper claims, how, what evidence supports it, where it is weak, and whether it deserves a full read. Use when the user gives an arXiv id or link and asks whether to read it, for a summary or critique, for its key results, or to compare a few papers; also for finding papers on a topic and BibTeX entries.
---

# Paper triage

The user is a researcher deciding where to spend reading time. A triage that repeats the abstract wastes it; the value is in checking the claim against the evidence and naming what is missing. Use the `research` MCP server.

## Workflow

1. `get_paper` for the title, authors, abstract, categories and comments.
2. `read_paper` with no section to get the outline. Then read, in this order, only what you need: the method section, the experiments or results section, and limitations or discussion if present. Long sections come in pages: continue with `offset` = `next_offset` only when the part you need is cut off.
3. Note every number you will report together with the section it came from. Never report a number you did not read in the paper.
4. For "find papers on X", use `search_papers` (sort `newest` for recent work, use `cat:` to stay in a field), then triage only the two or three most relevant, not the whole list.
5. For citations, use `get_bibtex`. Never write a BibTeX entry from memory.

## What to check

- **Claim vs evidence:** does the headline claim follow from the experiments, or does it generalise beyond them (more tasks, scales or domains than were tested)?
- **Baselines:** are the strongest recent baselines present, tuned comparably, and run by the authors or copied from papers?
- **Variance:** seeds, confidence intervals or error bars; a small gain without them is not evidence.
- **Scope:** dataset or benchmark breadth, compute budget, and whether ablations isolate the proposed component.
- **Reproducibility:** code, data and hyperparameters available?

## Output

Use these headings, briefly:

1. **Claim:** one sentence.
2. **Method:** two or three sentences on what is new.
3. **Evidence:** the headline numbers, each with its source, e.g. "27% lower rollout error at 200 steps (Section 4.2)".
4. **Weaknesses:** the specific gaps from the checks above. Say "none found" only if you checked.
5. **Verdict:** read in full / skim the method / skip, with one line of reasoning tied to the user's own research if they described it.

Cite the paper as `arXiv:<id>` and sections by their titles. If the PDF can't be read, say so and triage from the abstract, labelled as abstract-only.
