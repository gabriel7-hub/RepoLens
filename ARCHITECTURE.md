# RepoLens Architecture (Verified Implementation)

This document describes the checked-in implementation, reviewed against source on 2026-12-05. Proposed product directions are in [ROADMAP.md](ROADMAP.md). This is a Python static-analysis CLI; several capabilities shown in older architecture plans are not implemented or are only heuristic.

## Product boundary and safety

RepoLens reads Python source and parses it with `ast`. It does not import or execute analyzed target code, install that repository, or apply refactors. For a GitHub URL, the CLI invokes Git to shallow-clone the repository into a temporary directory; analysis still reads source statically. It writes Markdown and HTML reports to the selected output directory.

Deterministic analysis runs before optional LLM reasoning. The LLM receives compact facts and signal models, not source files. Recommendations should remain traceable to those facts. The feasibility result is heuristic: a `safe` label means only that the implemented checks did not find a listed hazard; it is not a guarantee of behavioral equivalence.

## Entry point and repository ingestion

`repolens.main:cli` is the installed command entry point (`repolens analyze <repo_path>`). `repolens.main:analyze` accepts `--output-dir`, `--config`, `--open`, `--verbose`, `--log-file`, `--provider`, `--api-key`, and `--model`.

The CLI validates URL-like repository inputs centrally before output or local-path analysis. Credential-free GitHub HTTP(S) URLs are normalized and shallow-cloned with `git clone --depth=1`, then the temporary checkout is removed in a `finally` block. URLs containing user information (username, password, or token) are rejected before temporary-directory creation or Git invocation. For private repositories, configure Git Credential Manager or another Git credential helper and use a credential-free URL. Embedded URL credentials are intentionally unsupported. Malformed URL-like inputs fail validation instead of falling through to local-path analysis. `is_github_url` returns `False` for local paths and raises `ValueError` for malformed or unsupported URL-like inputs, including credential-bearing URLs. Local paths are read in place. Ingestion validates a directory, discovers `.py` files, detects Flask/FastAPI by scanning import text, and reads Python-version metadata from `.python-version` or `pyproject.toml`. It currently does not collect Git branch, commit, or date metadata; `git_metadata` remains `None`.

The scanner excludes common generated/environment directories including `.git`, `__pycache__`, virtual environments, build outputs, migrations, and `*.egg-info`. It does not run target code. If ingestion reports an error, graph routing ends early; the CLI currently proceeds to generate a report from that partial state rather than stopping before report generation.

## Deterministic analysis pipeline

The analysis node independently discovers the Python files again, then:

1. Reads and parses each file with `ast.parse`; individual `ParseError`s are recorded and skipped.
2. Builds `FileFacts` with module-level function facts, classes, imports, decorators, simplified branch counts, used-import names, global-reference signals, and other heuristics.
3. Builds a repository-local import graph from import facts. Graph nodes are relative `.py` paths; edges represent imports the resolver maps to files in this checkout. External imports are not graph nodes.
4. Computes fan-in, detects strongly connected components with recursive Tarjan traversal, detects oversized files by configured line/function/branch/fan-out thresholds, and detects exact normalized-AST duplicates among module-level functions.
5. Derives deterministic separation-of-concerns signals and creates candidates for files that appear mixed. Import-affinity groups are produced for functions in oversized files.
6. Assembles `DetectedIssues`, `RepositoryMetrics`, `RepositorySummary`, and `RepositoryFacts`.

The current architecture score is an absolute-count penalty:

```text
max(0, round(1 - 0.15 * circular_components
               - 0.08 * oversized_files
               - 0.05 * duplicate_groups, 2))
```

It is not normalized by repository size. Whether this score is useful across differently sized repositories is unresolved and tracked in [AUDIT.md](AUDIT.md).

Known implementation boundaries include approximate import resolution, function-level rather than full symbol relationships, simplified complexity and global-reference heuristics, and exact duplicate detection rather than semantic similarity. The AST import model currently stores whether an import is relative but not its relative level.

## Graph orchestration and state transitions

`GraphState` in `repolens/graph/state.py` carries the repository path and configuration, ingestion metadata, `repository_facts`, SoC results, the refactoring plan and feedback/retry state, feasibility results, report path, and errors. `run_analysis` in `repolens/graph/builder.py` initializes the state and invokes this compiled LangGraph:

```text
START → ingestion ── errors ──→ END
              └─ success → analysis → semantic_classification → planning → validation
                                                                    ↑          │
                                                                    └─ retry ──┘
                                                                               └→ feasibility → END
```

There are six graph nodes. Routing is in `repolens/graph/edges.py`. Ingestion errors end the graph. A valid plan routes from validation to feasibility. The initial state sets `validation_retry_count` to 0, and validation increments it after a failed plan before routing. Thus the first failed validation routes back to planning with count 1, providing one retry after the initial plan. If that retry also fails, count 2 routes to feasibility; the graph does not make a second retry. Invalid plans can therefore reach feasibility. Report generation runs after `run_analysis` returns and is not a graph node.

Nodes generally return partial dictionaries of state updates. Analysis owns `repository_facts`; classification owns `soc_classifications`; planning owns the plan and reasoning; validation owns validity, retry count, and planner feedback; feasibility owns `feasibility_result`.

## LLM classification and planning

The semantic-classification node processes each deterministic SoC candidate using `build_soc_prompt` and the `SoCResult` schema. The planning node builds a prompt from repository summary, detected issues, candidate groups, SoC classifications, and optional validation feedback, and requests a `RefactoringPlan`.

Providers supported in `get_llm` are Anthropic, OpenAI, and Groq, with default models in `repolens/llm/client.py`. A provider API key may come from `AnalysisConfig.api_key`, the provider environment variable, or the CLI option. The helper for `~/.repolens.env` exists but is not invoked by the CLI. Missing credentials or failed provider construction returns no model. Classification then returns no classifications; planning uses a low-confidence rule-based plan if candidate groups exist, otherwise it may return no plan. LLM failures are caught by the nodes and recorded in state.

The structured invocation helper currently makes a raw request and a second structured-output request for one successful result, and can retry the pair. This is verified behavior, not a desired design. See the LLM efficiency issue in [AUDIT.md](AUDIT.md).

## Validation and feasibility

Validation confirms that the named source file exists, moved function/class names appear in its extracted facts, function assignments are not duplicated, a function is not both moved and staying, proposed paths do not equal existing file keys, and the union of moved and staying functions covers the source file's module-level function names. It does not provide full class accounting, destination uniqueness across proposed modules, destination path safety/shape checks, or a complete semantic validation of dependencies.

Feasibility checks route/lifecycle decorators, detected references to module globals, a direct lookup for an existing destination-to-source edge, and `__all__` membership. Other moves are labeled `safe` when these checks do not find a hazard. The cycle check does not simulate graph changes caused by extraction, and a proposed new destination is usually absent from the current graph. The node also does not establish that moved functions' imports, call relationships, or module side effects will remain correct. These results are triage signals for human review, not executable refactor proofs.

## Reporting

After graph completion, `repolens/report/generator.py` renders overview, metrics, issues, SoC, plan, and feasibility sections, then writes `{repo_name}_report.md` and `{repo_name}_report.html`. The templates include a dependency-graph Mermaid snippet. The snippet selects up to ten nodes and at most three outgoing edges per selected source. The HTML template loads Mermaid from a CDN, so diagram rendering requires network access in the browser.

The CLI prints a summary and optionally opens the HTML file with `--open`. Its ingestion/analysis progress indicators are cosmetic around empty status blocks; the graph itself runs under a single status display. The `--log-file` option is accepted but is currently not wired into logger setup. Reports can also be generated from partial/error graph state.

## Configuration and dependencies

`pyproject.toml` declares Python 3.11+, LangChain provider integrations, LangGraph, Pydantic v2, Rich, Jinja2, and Click. The `dev` extra declares pytest and pytest-cov. CI currently uses Python 3.12 and 3.13, runs Ruff, mypy, and pytest; mypy is explicitly non-blocking (`continue-on-error: true`). Ruff targets Python 3.12 and mypy is configured for Python 3.12.

The optional TOML config has `[thresholds]` keys for `max_file_lines`, `max_function_count`, `max_branch_complexity`, and `max_import_fan_out`, and `[llm]` keys for provider and model. Missing config paths silently produce defaults. CLI provider/model/key options override the loaded model settings for that run. API keys are not intended to be persisted.

## Packaging and current verified baseline

Setuptools package discovery is explicit in `pyproject.toml` (`repolens` and `repolens.*`) to avoid accidental discovery of unrelated top-level packages. Package data explicitly includes `repolens/report/templates/*.jinja2`, required because the report generator loads templates from the installed package at runtime. A normal wheel was built and inspected on 2026-12-05: it contains all 52 RepoLens Python modules and both templates, with no tests, logs, output, or virtual-environment files. An installed-wheel CLI smoke test generated Markdown and HTML reports from the simple Flask fixture without LLM calls. The smoke command needed `PYTHONUTF8=1` in a CP1252 temporary console. `twine check` passed the sdist and wheel with missing-long-description warnings.

On 2026-12-05, the active environment is `C:\RepoLens\.venv\Scripts\python.exe` (the supplied path `C:\RepoLens.venv\Scripts\python.exe` was not present in this workspace). Python is 3.13.4; pytest 9.2.0 passes all 194 tests, and `pip check` passes. Ruff 0.17.6 reports 78 diagnostics; mypy 2.4.1 reports 80 errors across 13 files, including a missing optional `dotenv` module/stub in this venv. Build 1.6.1 and twine 7.0.0 are installed. Setuptools 84.2.1 and wheel 0.48.0 were provided by the isolated build environment. The full baseline and packaging evidence are in [AUDIT.md](AUDIT.md).
