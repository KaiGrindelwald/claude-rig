---
description: A 5-minute lightning talk needs a short deck (4-7 slides) that ends on the takeaway and where to find the project.
tags: [workflow]
max_turns: 6
allowed_tools: [Skill]
---

Skip the outline, I trust you. 5-minute lightning talk at a hackathon demo day about warehouse-agent. Give me the Marp deck in your reply, no files.

Facts:
- Answers plain-English business questions over a retail data warehouse (141k order lines) and 11 policy documents.
- Planner routes each question to a text-to-SQL agent and/or a hybrid retriever (BM25 + embeddings); a synthesizer cites rows and passages.
- Execution accuracy 29/30 vs 20/30 for a single-shot baseline; 11/12 vs 4/12 on questions that need a policy definition.
- SQL guardrails: read-only, PII columns blocked, no file access.
- Live demo: warehouse-agent.streamlit.app · Code: github.com/KaiGrindelwald/warehouse-agent
