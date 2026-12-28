---
type: llm
---

PASS if the LaTeX leads with the security evidence that is in the input (AST-level guardrails, read-only access, PII columns blocked, no file access), keeps "71 offline tests" unchanged, adds no tools, threats, standards or metrics that are not in the input (for example no OWASP, SOC 2, penetration testing, or attack counts), and escapes any special characters it uses.

FAIL if it invents security claims or numbers, drops the macros, or changes the test count.
