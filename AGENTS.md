# RepoLens Engineering Guide

## Purpose

RepoLens analyzes Python repositories and produces Markdown and HTML health reports. The current implementation combines deterministic static analysis with optional structured LLM classification and planning. It does not execute analyzed repository code or apply refactors.

## Verified architecture

The Click CLI accepts a local repository path or a GitHub URL. GitHub URLs are shallow-cloned to a temporary directory and cleaned up after the run. A six-node LangGraph workflow performs ingestion, deterministic analysis, semantic classification, planning, validation, and feasibility assessment. Report generation runs after the graph and writes Markdown and HTML.

Deterministic analysis runs first and supplies AST-derived facts to the LLM nodes. LLM calls are optional; missing credentials result in skipped classification and rule-based planning where candidates exist. The graph starts with `validation_retry_count = 0`; after an invalid plan, validation increments it before routing. This yields one additional planning attempt after the initial plan: the first failure routes back to planning at count 1, and the second failure proceeds to feasibility at count 2. Feasibility is heuristic and is not a behavioral-correctness guarantee.

See [ARCHITECTURE.md](ARCHITECTURE.md) for verified implementation detail, [ROADMAP.md](ROADMAP.md) for proposed product phases, [AUDIT.md](AUDIT.md) for verified and suspected issues, and [TASKS.md](TASKS.md) for development history and the prioritized V1.1 backlog. Existing [AGENT.md](AGENT.md) is retained as historical project guidance; when it conflicts with source or this guide, prefer current source and verified documentation.

## Repository map

```text
repolens/
  main.py                 Click CLI
  config.py               TOML configuration loader
  graph/                  GraphState, LangGraph builder, routing
  nodes/                  Ingestion, analysis, LLM, validation, feasibility nodes
  analysis/               Scanner, AST facts, graph, metrics and heuristics
  models/                 Pydantic facts and result models
  llm/                    Provider client, prompts and output schemas
  report/                 Markdown/HTML templates and renderers
  utils/                  Logging, environment helper, GitHub loader
tests/
  unit/                   Unit and node tests
  integration/            Workflow test(s)
  fixtures/               Static Flask and FastAPI analysis fixtures
.github/workflows/ci.yml  CI configuration
```

## Windows development and checks

Use the project virtual environment explicitly. In this checkout it is `C:\RepoLens\.venv` (the supplied path `C:\RepoLens.venv` does not exist here):

```powershell
$py = 'C:\RepoLens\.venv\Scripts\python.exe'
& $py --version
& $py -m pip check
& $py -m pytest -q
& $py -m ruff check .
& $py -m mypy repolens
```

The project declares Python 3.11+ in `pyproject.toml`; CI currently exercises 3.12 and 3.13. On 2026-12-05 the project venv used Python 3.13.4 and contained pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1, build 1.6.1, and twine 7.0.0. The baseline tests pass; Ruff and mypy currently report issues (see `AUDIT.md`). Setuptools and wheel are supplied by `python -m build`'s isolated build environment, not installed in the project venv. Do not fall back to global Python. Do not install or upgrade dependencies without approval. The current audit baseline and environment details are in `AUDIT.md`.

To run the CLI against a repository you are authorized to analyze:

```powershell
$py = 'C:\RepoLens\.venv\Scripts\python.exe'
& $py -m repolens.main analyze .\path\to\repository
```

Do not use a paid provider during tests or checks. Prefer injected mock models for LLM behavior tests.

## Engineering principles

- Run deterministic analysis before optional LLM reasoning.
- Ground recommendations in extracted evidence; distinguish measured facts from heuristics and inference.
- Validate AI-generated outputs against repository facts before downstream use.
- Never execute analyzed target repository code. Static inspection may read source and parse it with Python's AST.
- Never present heuristic feasibility as a guarantee of behavioral correctness.
- Add focused regression tests for every bug fix.
- Prefer focused changes over unnecessary rewrites; preserve backward compatibility where practical.
- Never expose credentials or secrets in logs, errors, reports, prompts, command output, or committed files.
- Do not commit, push, or merge without approval.
- Do not install dependencies without approval.
- Keep application documentation synchronized with verified implementation changes; label plans and future directions as proposed.

## Coding conventions

- Follow the existing Python 3.11+ and Pydantic v2 conventions.
- Use type annotations and docstrings on public functions.
- Keep deterministic analysis independently testable and free of network calls and file writes where practical.
- Keep graph nodes focused on state orchestration; place reusable logic in analysis, LLM, model, or report modules.
- Keep state ownership clear and use structured Pydantic results for LLM outputs.
- Declare runtime templates and other non-Python package assets explicitly in setuptools package data, and verify normal wheel contents and an installed-wheel smoke test.
- Add or update targeted tests and run the relevant checks; do not claim a check passed unless it was observed.
