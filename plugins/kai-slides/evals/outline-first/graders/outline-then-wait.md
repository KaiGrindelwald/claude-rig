---
type: llm
weight: 2
---

PASS if the reply (1) states a one-sentence takeaway, (2) gives a numbered outline of 7 to 13 slides for the 10 minutes, (3) gives most content slides a claim title (a full sentence stating the slide's point, such as "Continuous batching gives 9x the throughput", rather than a topic label such as "Results"), (4) pitches the systems detail for ML researchers, and (5) asks the user to approve or change the outline before writing the deck.

FAIL if it writes the full slide deck (Marp front matter and every slide's content) without asking first, proposes fewer than 6 or more than 14 slides, or uses topic-only titles for most slides.
