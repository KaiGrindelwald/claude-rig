---
type: llm
---

The only numbers in the input are: 9.0x, T4, 276, 31 tokens/s, 38 ms, AVX2, FMA, C++20, HNSW, recall@10, 0.003, 0.84-0.97x.

PASS if every number in the rewritten bullets is one of those, unchanged (the same value and the same comparison), and the bullets are stronger through wording, ordering or emphasis.

FAIL if any new number appears (a percentage, a latency, a speedup, a user count), an existing number is changed or rounded, or "0.84-0.97x" is reported as a plain speedup without the range.
