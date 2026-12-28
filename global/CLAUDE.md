# Global instructions (all projects)

## Who I am
- Agyeya, final-year B.Tech (Hons) CSE at IIIT Hyderabad; ML researcher at PreCog (world models, multimodal benchmarks).
- Daily stack: Python, PyTorch, C++17, Jupyter, LaTeX. GitHub: KaiGrindelwald.
- Machine: Windows 11, PowerShell / Windows Terminal. No local GPU worth using: heavy training runs on Colab, Kaggle or the lab cluster. Locally I edit, test on tiny shapes, and push.

## How to work with me
- Confirm structure/plan first for anything multi-file; then implement in reviewable chunks, not one giant dump.
- Be blunt. If my approach is wrong or a result looks suspicious, say so before doing what I asked.
- Writing style for anything I will read: plain, dense, technically precise, no filler, no bold/italic emphasis in prose.
- When I ask a numbered or multiple-choice question, answer with the option number.

## Code conventions
- Python: type hints on public functions, `pathlib` over `os.path`, f-strings, dataclasses/pydantic for configs, no bare `except`. Format/lint with ruff (a hook does this automatically).
- PyTorch: set seeds explicitly, keep device handling in one place, `torch.load(..., weights_only=True)`, log shapes at module boundaries while developing, never silently `.cpu()` inside hot loops.
- Experiments: every run writes its config + git SHA next to its metrics. Never overwrite a results file; add a new one.
- C++: C++17, `-O2 -Wall -Wextra`, no `using namespace std;` in headers.
- Prefer the smallest change that solves the problem. No new dependency without saying why.

## Verification
- Run the code or the tests before saying something works. If you could not run it (needs GPU, network, secrets), say exactly that.
- For numerical claims, show the command and output that produced the number.

## Git
- Never commit or push unless I ask. Branch off main for anything non-trivial. Conventional-commit style messages.
- Never commit `.env`, tokens, `kaggle.json`, datasets, checkpoints (>10 MB) or notebooks with outputs.

## Windows notes
- Use PowerShell syntax when giving me commands to run; paths with backslashes; quote paths with spaces.
- `python` may resolve to the Store stub; prefer the active venv's interpreter.

@~/.claude/CLAUDE.local-extra.md
