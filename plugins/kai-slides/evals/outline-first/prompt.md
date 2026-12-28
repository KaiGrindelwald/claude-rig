---
description: A talk request without an approved outline must get an outline with claim titles and a slide budget, then a pause for approval, not a finished deck.
tags: [smoke, workflow]
max_turns: 6
allowed_tools: [Skill]
---

I have a 10-minute update at lab meeting on Thursday about tinyserve. Make me slides.

My notes:
- tinyserve: LLM serving engine I wrote from scratch for Qwen2 models.
- Paged KV cache with a block allocator and per-sequence block tables; continuous batching with FCFS admission.
- 9.0x the output throughput of sequential Hugging Face generate on a T4 (276 vs 31 tokens/s), 64 requests with Poisson arrivals.
- 38 ms median time-to-first-token; p99 TTFT 2.78 s.
- One engine-owner loop with a request inbox and abort queue, so no lost tokens or mid-step scheduler mutation.
- Output checked token-exact against generate, including requests joining mid-flight.
- Audience: my lab (ML researchers, not systems people).
