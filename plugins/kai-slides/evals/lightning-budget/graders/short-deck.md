---
type: llm
weight: 2
---

Count the slides in the Marp deck (slides are separated by lines containing only ---, not counting the front matter).

PASS if there are 4 to 7 slides; the first is a title slide; one slide carries the headline result (29/30 vs 20/30 or 11/12 vs 4/12, unchanged); the last slide states the takeaway and gives the demo or code link; and no slide has more than 6 bullets.

FAIL if there are more than 8 slides, any number differs from the facts, or the deck ends on a bare "Thank you" / "Questions?" slide with no takeaway or link.
