# RepoLens Engineering Audit

**Audit date:** 2026-12-05
**Evidence standard:** Checked-in source, configuration, Git state, and observed local check results.
**Scope:** Read-only repository discovery and verification. No target repository code was executed and no provider requests were made.

## Checkout and environment baseline

- Branch: `feature/v1.1-reliability`
- HEAD: `84d80d6b40df7ac8b49280a3dc72bf2dd1022723` (`feat: support GitHub repository URL analysis`)
- Active interpreter: `C:\RepoLens\.venv\Scripts\python.exe` (the supplied `C:\RepoLens.venv\Scripts\python.exe` path does not exist in this workspace).
- Python: 3.13.4; editable RepoLens package installed; pytest 9.2.0 installed.
- `pip check`: no broken requirements found after installing the approved tools.
- `python -m repolens.main --help`: CLI entry point works.
- `python -m pytest -q`: 194 passed in 21.53 seconds during this verification; earlier environment setup reported 22.47 seconds.
- Installed development tools in the project venv: Ruff 0.17.6, mypy 2.4.1, build 1.6.1, and twine 7.0.0. Installation did not request upgrades to already-satisfied runtime packages.
- `ruff check .`: failed with 78 diagnostics.
- `mypy repolens`: failed with 80 errors across 13 files. This includes one missing optional `dotenv` module/stub in the isolated venv; the prior Phase 0 baseline was 79 across 12 files in a different environment.
- Provider credentials: no `GROQ_API_KEY`, `ANTHROPIC_API_KEY`, or `OPENAI_API_KEY` variables were present; the isolated wheel run logged zero LLM calls.
- `.venv` is ignored by Git. The ignore rules also cover `build/`, `dist/`, `*.egg-info/`, test/type/lint caches, `output/`, and `logs/`.
- At update start, `pyproject.toml` already had a package-discovery change (`[tool.setuptools.packages.find]`, `where = ["."]`, `include = ["repolens", "repolens.*"]`). This update preserves that change and adds explicit package data for the report Jinja2 templates.
- The project venv does not contain setuptools or wheel. `python -m build` successfully used an isolated build environment with setuptools 84.2.1 and wheel 0.48.0.
- Dependency versions captured outside the repository at `C:\Users\calvi\AppData\Local\Temp\repolens-dependency-versions.txt` (verify file existence after final capture).

## Packaging verification update

- The package-discovery rule explicitly limits setuptools discovery to `repolens` and its subpackages; this addresses accidental discovery of top-level directories such as tests, build outputs, or metadata.
- Before the explicit package-data rule, the editable-install `SOURCES.txt` omitted both Jinja templates, so editable installation was not evidence of wheel inclusion.
- `pyproject.toml` explicitly declares `[tool.setuptools.package-data] repolens = ["report/templates/*.jinja2"]`.
- `python -m build` produced `repolens-0.1.0.tar.gz` and `repolens-0.1.0-py3-none-any.whl` using isolated setuptools 84.2.1/wheel 0.48.0.
- Wheel inspection found all 52 expected RepoLens Python modules, both Jinja templates, and no `tests/`, `logs/`, `output/`, `.venv/`, or `venv/` entries.
- `python -m twine check dist/*`: sdist and wheel passed with warnings that `long_description` and `long_description_content_type` are missing.
- A temporary environment installed the wheel and declared runtime dependencies; `pip check` passed and CLI report generation from `tests/fixtures/simple_flask_app` created Markdown and HTML reports with zero LLM calls. The smoke command required `PYTHONUTF8=1`; without it, Rich failed to encode a checkmark under the temp console's CP1252 encoding.
- `git check-ignore -v` confirmed the venv and standard build/report/cache directories are ignored. No `.gitignore` change was needed.

## New packaging and reproducibility findings

### PKG-001 — Wheel package data omission (resolved in current working tree)

- **Classification:** Confirmed packaging defect, remediation verified; **severity:** High; **priority:** P1.
- **Affected:** `pyproject.toml`; `repolens/report/templates/report.html.jinja2`; `repolens/report/templates/report.md.jinja2`.
- **Current behavior:** Explicit setuptools package data includes both Jinja templates in the built wheel. Before this rule, editable metadata omitted both files.
- **Expected behavior:** A normal installed wheel contains all runtime templates loaded by `report/generator.py`.
- **Supporting evidence:** Normal wheel archive contains both template paths and all 52 `.py` package files; isolated wheel CLI generated both report formats.
- **Reproduction status:** Reproduced and passed after adding `[tool.setuptools.package-data]`.
- **Proposed solution:** Retain the explicit package-data rule and protect it with a wheel-content check in CI/release validation.
- **Required regression tests:** Build wheel, assert expected modules/templates and assert development-only directories are absent; install wheel in temporary env and generate a report.
- **Dependencies:** None.

### ENV-001 — Dependency and tool versions are not reproducible from project metadata

- **Classification:** Confirmed reproducibility risk; **severity:** Medium; **priority:** P2.
- **Affected:** `pyproject.toml`; `.github/workflows/ci.yml`.
- **Current behavior:** Runtime dependencies use broad lower bounds with no lock/constraints file. The `dev` extra declares pytest/pytest-cov only; CI separately installs Ruff and mypy without version constraints. Build backend permits any setuptools >=65 and wheel version. The temporary wheel environment therefore resolved newer LangChain, LangGraph, Pydantic, provider integrations, and CLI dependencies than the project's prior environment.
- **Expected behavior:** A documented, repeatable development/test/build tool set and a supported policy for runtime dependency compatibility.
- **Supporting evidence:** Project metadata and CI install commands; observed environment/tool versions captured in the temp dependency inventory.
- **Reproduction status:** Confirmed by configuration inspection and wheel build/install resolution.
- **Proposed solution:** Choose a constraints or lock strategy appropriate for this library, declare developer tools consistently, and test supported dependency ranges without over-constraining downstream users.
- **Required regression tests:** Clean-environment install/build matrix, `pip check`, tests, linter/type checker, wheel-content check, and Twine check.
- **Dependencies:** None; keep the deterministic engine independent of packaging tooling.

### PKG-002 — Twine reports missing long-description metadata

- **Classification:** Confirmed packaging metadata issue; **severity:** Low; **priority:** P2.
- **Affected:** `pyproject.toml` project metadata.
- **Current behavior:** Both sdist and wheel pass `twine check` with warnings because `long_description` and `long_description_content_type` are missing.
- **Expected behavior:** Distribution metadata provides the README as a Markdown long description and passes Twine without these warnings.
- **Supporting evidence:** Observed Twine output for both built distributions.
- **Reproduction status:** Reproduced.
- **Proposed solution:** Declare `readme = "README.md"` in `[project]` metadata and re-run build/Twine checks.
- **Required regression tests:** `python -m build` and `python -m twine check dist/*` with no metadata warnings.
- **Dependencies:** None.

### ENV-002 — CLI assumes a Unicode-capable Windows console

- **Classification:** Confirmed environment-sensitive failure; **severity:** Low; **priority:** P2.
- **Affected:** `repolens/main.py:68` and other Rich checkmark output.
- **Current behavior:** In the temporary wheel environment, default CP1252 console output raised `UnicodeEncodeError` on a checkmark. Setting `PYTHONUTF8=1` allowed the same wheel analysis and report generation to complete.
- **Expected behavior:** CLI should either handle common Windows console encodings or document the UTF-8 requirement clearly.
- **Supporting evidence:** First isolated CLI smoke attempt failed at output; retry with UTF-8 mode passed with zero LLM calls.
- **Reproduction status:** Reproduced in the temporary smoke environment.
- **Proposed solution:** Decide on a supported console policy; consider ASCII-safe output fallback or UTF-8 configuration that does not mutate global state unexpectedly.
- **Required regression tests:** Click/console tests with ASCII-only encoding and UTF-8 output; avoid executing analyzed target code.
- **Dependencies:** None.

Priority meanings: **P0** blocks correctness/security; **P1** reliability or user-visible quality; **P2** maintainability/performance/testing; **P3** future-facing groundwork. Severity describes impact if the condition applies. “Confirmed” means the behavior follows directly from code or was reproduced; “suspected risk” means impact or desired behavior needs product evidence.

## Findings

### SEC-001 — GitHub URL credentials can be printed — Resolved in V1.1

- **Classification:** Confirmed security defect; **severity:** High; **priority:** P0; **status:** Complete.
- **Affected:** `repolens/main.py:48-50`; `repolens/utils/repo_loader.py:64-83, 122-140`.
- **Resolved behavior:** Shared repository-source validation rejects URL user information before CLI output, logging, temporary-directory creation, or Git invocation. URL-like malformed inputs fail safely. Git stderr and subprocess exceptions are not included in diagnostics, including verbose tracebacks.
- **Authentication policy:** Credential-free public GitHub URLs remain supported. Private repositories require Git Credential Manager or another Git credential helper. Embedded username/password/token URLs are intentionally unsupported (compatibility change).
- **Verification:** Final regression tests use fake sentinels and mocked subprocesses. The focused tests pass (28), the full suite passes (211), Ruff reports 75 diagnostics versus the recorded baseline of 78 with no new diagnostics, mypy reports the baseline 80 errors with no new diagnostics in changed files, and `git diff --check` passes. `repo_loader.py` is clean under standalone mypy.
- **Test isolation note:** The first red-phase CLI test invocation did not initially mock `subprocess.run`; Git attempted a connection and failed before a clone completed. The test was corrected immediately, and all subsequent regression tests mock subprocesses.
- **Remaining limitation:** A configured Git credential helper controls its own credential storage and diagnostics; RepoLens does not manage or audit that helper.
- **Dependencies:** None. Handle before any expansion of GitHub authentication support.

### COR-001 — Relative import level is discarded

- **Classification:** Confirmed correctness defect; **severity:** High; **priority:** P0.
- **Affected:** `repolens/analysis/ast_parser.py:232-244`; `repolens/models/file_facts.py:8-15`; `repolens/analysis/import_graph.py:100-161`.
- **Current behavior:** The parser sees `ast.ImportFrom.level` but stores only `is_relative`. The resolver joins the imported module to the source package without accounting for how many parent levels the import climbs. For example, `from ..common import X` in `pkg/sub/mod.py` can be resolved as `pkg.sub.common` instead of `pkg.common`.
- **Expected behavior:** Preserve the relative level and resolve imports according to Python package semantics; unsupported/ambiguous resolutions should not be represented as confirmed edges.
- **Supporting evidence:** Model lacks a level field; resolver qualification uses the source parent plus module parts.
- **Reproduction status:** Confirmed by code-path analysis; add a fixture-based test before implementation.
- **Proposed solution:** Add relative-level information to import facts and implement package-aware resolution, including `__init__.py` and namespace-package cases.
- **Required regression tests:** One-dot, multi-dot, package `__init__`, `from . import name`, and unresolved relative-import cases.
- **Dependencies:** Stable import-model contract should precede symbol-graph work.

### COR-002 — Self-import cycles are not reported

- **Classification:** Confirmed correctness defect; **severity:** Medium; **priority:** P1.
- **Affected:** `repolens/analysis/cycle_detection.py:30-76`.
- **Current behavior:** Tarjan SCC output filters out components with fewer than two vertices. A one-node adjacency component with an edge to itself is therefore not returned as a circular import.
- **Expected behavior:** Decide and document whether self-imports count as cycles; if so, report a one-node SCC with a self-edge.
- **Supporting evidence:** `_tarjan_scc` accepts only components of size at least two; cycle detection consumes only those components.
- **Reproduction status:** Confirmed by source inspection; focused execution/test not run separately.
- **Proposed solution:** Retain singleton components only when the node has a self-edge and represent the cycle consistently.
- **Required regression tests:** Self-loop reported once; isolated singleton omitted; two-node and larger cycles still reported.
- **Dependencies:** None.

### COR-003 — Invalid plans proceed to feasibility at retry exhaustion

- **Classification:** Confirmed behavior and correctness risk; **severity:** High; **priority:** P0.
- **Affected:** `repolens/graph/edges.py:29-44`; `repolens/nodes/validation.py:81-100`; `repolens/graph/builder.py:38-43`.
- **Current behavior:** The initial count is 0. Validation increments after each failure, then routing checks `< 2`: the first failure increments to 1 and sends one additional planning attempt; the second failure increments to 2 and routes to feasibility even if invalid. Feasibility evaluates whatever plan is present. The current implementation has one retry after the initial plan, not two retries.
- **Expected behavior:** A failed plan should be clearly marked and excluded from positive feasibility claims, or an explicitly designed partial-plan policy should identify the validated subset and its limits.
- **Supporting evidence:** Routing function returns `feasibility` after the retry limit without checking or changing plan contents.
- **Reproduction status:** Exact semantics verified from `graph/builder.py:63-65`, `nodes/validation.py:19-24, 32-45, 81-100`, and `graph/edges.py:40-46`. Graph integration test does not exercise exhausted retries.
- **Proposed solution:** Add an explicit terminal invalid-plan state or require a defined validation result for every move before feasibility/reporting.
- **Required regression tests:** Full graph with permanently invalid mock plans; assert no invalid move is shown as safe and report identifies exhaustion.
- **Dependencies:** Coordinate with COR-005 validation semantics and REL-005 partial-report behavior.

### COR-004 — Feasibility cycle check does not simulate extraction

- **Classification:** Confirmed correctness limitation; **severity:** High; **priority:** P0.
- **Affected:** `repolens/nodes/feasibility.py:102-110, 152-157`.
- **Current behavior:** The helper checks whether the proposed destination's existing adjacency directly contains the source file. It does not construct a graph representing the proposed move or examine transitive reachability. A new destination is normally not present in the existing graph, so this test commonly returns false.
- **Expected behavior:** Assess the dependency graph after the proposed extraction, including relevant import edges and transitive cycles, or label the result as unchecked rather than safe.
- **Supporting evidence:** Helper implementation performs a single adjacency membership check; the proposed module is not inserted into or simulated in the graph.
- **Reproduction status:** Confirmed by source inspection; representative graph tests are required to measure false negatives.
- **Proposed solution:** Build a proposed graph transformation from explicit dependencies and detect cycles on that graph; conservatively return unknown when dependencies are incomplete.
- **Required regression tests:** New destination, direct cycle, transitive cycle, existing destination, and unrelated graph edge cases.
- **Dependencies:** COR-001 import correctness and future symbol/dependency facts improve the evidence available.

### COR-005 — Plan validation omits class completeness and destination uniqueness

- **Classification:** Confirmed validation gap; **severity:** High; **priority:** P0.
- **Affected:** `repolens/nodes/validation.py:47-79`; plan fields in `repolens/llm/schemas/plan.py:10-30`.
- **Current behavior:** Validation confirms each moved class exists but does not track duplicate class assignments, class move/stay overlap, or complete class accounting. Proposed paths are checked against existing repository file keys, but duplicate destination paths between two proposed modules are not checked. Path shape/safety constraints in the prompt are not enforced by validation.
- **Expected behavior:** Validate all plan entities and internal relationships, require unambiguous destinations, and enforce a safe relative `.py` path contract before downstream use.
- **Supporting evidence:** The implemented assignment/collision checks enumerate functions and existing files; no corresponding class-assignment or proposed-path uniqueness set exists.
- **Reproduction status:** Confirmed by code inspection; validation unit tests cover a valid function plan but not these cases.
- **Proposed solution:** Define plan invariants for functions, classes, and destination paths, then implement them centrally in validation.
- **Required regression tests:** Duplicate class move; unknown class; class completeness policy; duplicate proposed path; absolute/traversal path; filename/path mismatch.
- **Dependencies:** Coordinate with COR-003 and feasibility's expected validated-plan contract.

### COR-006 — LLM planning summary hardcodes framework as unknown

- **Classification:** Confirmed correctness defect; **severity:** Medium; **priority:** P1.
- **Affected:** `repolens/nodes/analysis.py:107-110`; ingestion detection in `repolens/nodes/ingestion.py:57-63`.
- **Current behavior:** Ingestion detects Flask/FastAPI into graph state. Analysis independently constructs `RepositorySummary` with `framework="unknown"`; that summary is sent to planning prompts.
- **Expected behavior:** Carry the detected framework into repository facts, or determine it once through a shared deterministic function.
- **Supporting evidence:** The summary constructor uses a string literal; the node receives `framework_detected` in graph state but does not use it here.
- **Reproduction status:** Confirmed from source; prompt behavior can be regression-tested without an API call.
- **Proposed solution:** Pass framework into the summary assembly or share framework detection output across nodes.
- **Required regression tests:** Flask and FastAPI fixtures produce the corresponding framework in `RepositorySummary` and planning prompt.
- **Dependencies:** None.

### RISK-001 — Architecture score uses absolute issue counts

- **Classification:** Suspected product/measurement risk, not a verified defect; **severity:** Medium; **priority:** P2.
- **Affected:** `repolens/analysis/metrics.py:124-138`.
- **Current behavior:** The score subtracts fixed penalties per circular component, oversized file, and duplicate group, then clamps at zero. It does not normalize by repository size or severity.
- **Expected behavior:** A documented score should communicate comparable meaning across repository sizes, or be clearly presented as a simple issue-count heuristic.
- **Supporting evidence:** Formula in source directly uses absolute counts; no benchmark or calibration data was found.
- **Reproduction status:** Formula confirmed; cross-repository validity not established.
- **Proposed solution:** Evaluate candidate normalized/severity-weighted measures on a representative benchmark before changing the public score.
- **Required regression tests:** Formula unit tests plus benchmark invariants for small/large repositories if a new score is adopted.
- **Dependencies:** Establish benchmarks first; avoid changing report interpretation without evidence.

### REL-001 — One structured result triggers two provider requests

- **Classification:** Confirmed reliability/cost defect; **severity:** High; **priority:** P1.
- **Affected:** `repolens/llm/client.py:118-179`.
- **Current behavior:** Each attempt calls `llm.invoke(prompt)` to read usage metadata, then calls `with_structured_output(schema).invoke(prompt)` for the parsed result. A successful result therefore makes two requests; retry can repeat the pair.
- **Expected behavior:** One provider request should yield both structured data and usage metadata where supported, or any separate request should be explicitly justified and budgeted.
- **Supporting evidence:** Both invoke calls are explicit in the same attempt loop.
- **Reproduction status:** Source-confirmed; no live provider call made.
- **Proposed solution:** Parse the raw response from one invocation or use provider callback/metadata facilities without a second completion.
- **Required regression tests:** Mock records invocation count; one successful structured result uses one call; retries and token totals are accurate.
- **Dependencies:** None; test provider-specific adapters with mocks.

### REL-002 — Documented `~/.repolens.env` loading is not connected

- **Classification:** Confirmed configuration defect; **severity:** Medium; **priority:** P1.
- **Affected:** `repolens/utils/env_loader.py:36-56`; model resolution in `repolens/llm/client.py:26-70`; CLI in `repolens/main.py`.
- **Current behavior:** `load_env_file` exists but has no call site. `get_llm` reads `os.environ`; keys only in the documented file are not loaded.
- **Expected behavior:** Either load the documented file safely at startup or remove that configuration promise and provide a supported alternative.
- **Supporting evidence:** Repository search shows no use of `load_env_file`; README documents automatic loading.
- **Reproduction status:** Confirmed by call-site search; no secret file was read.
- **Proposed solution:** Choose a single documented key-loading policy; if file loading is retained, load it without overriding process environment and never print values.
- **Required regression tests:** Isolated environment and temporary fake env file; verify precedence and no secret in logs/errors.
- **Dependencies:** SEC-001 credential-handling policy; do not inspect real user secret files in tests.

### REL-003 — Provider construction failures collapse to missing-model fallback

- **Classification:** Confirmed diagnostic/reliability risk; **severity:** Medium; **priority:** P1.
- **Affected:** `repolens/llm/client.py:13-71`; fallback nodes in `repolens/nodes/semantic_classification.py:35-42` and `repolens/nodes/planning.py:41-75`.
- **Current behavior:** Missing keys, provider import errors, unsupported providers, and model-constructor exceptions often all become `None`. The nodes then silently skip classification or use deterministic planning fallback.
- **Expected behavior:** Keep no-credential fallback available but distinguish it from invalid configuration or provider initialization failure without exposing secrets.
- **Supporting evidence:** Broad constructor exception catches return `None`; callers handle `None` as no model.
- **Reproduction status:** Confirmed by source; provider constructors were not invoked against paid services.
- **Proposed solution:** Return typed setup status or emit sanitized actionable errors while preserving the offline path.
- **Required regression tests:** Missing key, invalid provider, import failure, constructor failure, and no-secret-in-diagnostic cases.
- **Dependencies:** REL-002 config policy.

### CLI-001 — `--log-file` is accepted but ignored

- **Classification:** Confirmed CLI defect; **severity:** Low; **priority:** P2.
- **Affected:** `repolens/main.py:24, 28-37`; `repolens/utils/logger.py:13-38`.
- **Current behavior:** Click accepts `log_file`, but the value is not used. Logger setup writes to `logs/repolens.log` under the current working directory.
- **Expected behavior:** The option changes the configured file destination, or is removed and documented as unsupported.
- **Supporting evidence:** No reference to the `log_file` argument occurs in the command body; logger path is hardcoded.
- **Reproduction status:** Confirmed from source; CLI runtime not needed.
- **Proposed solution:** Pass the selected path into logger setup and configure handlers once per run.
- **Required regression tests:** Invoke CLI with a temporary path; assert logs are written there and default behavior remains stable.
- **Dependencies:** None.

### DATA-001 — Git metadata is modeled and documented but never collected

- **Classification:** Confirmed missing implementation; **severity:** Low; **priority:** P2.
- **Affected:** `repolens/nodes/ingestion.py:22-63`; `repolens/graph/builder.py:51-69`; `repolens/report/sections/overview.py:57-77`.
- **Current behavior:** Ingestion sets `git_metadata` to `None` on every path; report rendering supports it but receives no value.
- **Expected behavior:** Either collect optional metadata safely or document it as unavailable until implemented.
- **Supporting evidence:** All ingestion returns assign `None`; no Git metadata collector exists in the source path.
- **Reproduction status:** Confirmed by source inspection.
- **Proposed solution:** Decide whether this report context is valuable; if implemented, use read-only Git commands with timeouts and sanitized errors.
- **Required regression tests:** Git repository with metadata; non-Git directory; Git unavailable; ensure target source is never executed.
- **Dependencies:** None.

### REL-005 — CLI generates reports from partial error state

- **Classification:** Confirmed user-facing reliability risk; **severity:** Medium; **priority:** P1.
- **Affected:** `repolens/graph/edges.py:13-26`; `repolens/main.py:76-85`; `repolens/report/generator.py:49-78`.
- **Current behavior:** Fatal ingestion errors route the graph to END, but the CLI unconditionally calls `generate_report` with the returned partial state. The report renderer can show zero/unknown values while the error is only in state.
- **Expected behavior:** Present an explicit analysis failure and avoid a success-looking report, or label a partial report with the exact failure state.
- **Supporting evidence:** CLI does not inspect `state["errors"]` before report generation; early graph route is intentional.
- **Reproduction status:** Confirmed by code path; invalid-path CLI run not performed.
- **Proposed solution:** Define terminal error policy and gate success/report generation or make partial status prominent.
- **Required regression tests:** Invalid path and no-Python-file CLI cases; assert exit status/output/report policy.
- **Dependencies:** Coordinate with COR-003 invalid-plan terminal behavior.

### PERF-001 — Repository is rescanned and files are parsed more than once

- **Classification:** Confirmed performance/maintainability issue; **severity:** Low; **priority:** P2.
- **Affected:** `repolens/nodes/ingestion.py:39`; `repolens/nodes/analysis.py:42-64`; `repolens/analysis/duplicate_detector.py:35-56`.
- **Current behavior:** Ingestion scans file paths, analysis discovers them again, and duplicate detection reads and reparses each file after AST facts were already built.
- **Expected behavior:** Avoid redundant I/O and parsing where doing so keeps module contracts clear and results correct.
- **Supporting evidence:** Direct source call path.
- **Reproduction status:** Confirmed by inspection; impact not benchmarked.
- **Proposed solution:** Pass a manifest between nodes and reuse canonical parsed AST/facts or derive duplicate hashes during initial parsing, after establishing a benchmark.
- **Required regression tests:** Output equivalence tests and a benchmark or instrumentation asserting reduced read/parse count.
- **Dependencies:** Do not combine with import-model correctness work; benchmark first.

### PERF-002 — Recursive cycle traversal can hit recursion limits

- **Classification:** Suspected scalability risk; **severity:** Medium; **priority:** P2.
- **Affected:** `repolens/analysis/cycle_detection.py:30-76`.
- **Current behavior:** Tarjan traversal uses recursive `strongconnect` for each dependency node.
- **Expected behavior:** Handle repositories whose dependency depth exceeds Python's recursion limit, or clearly bound supported repository size.
- **Supporting evidence:** Recursive call for unvisited neighbors.
- **Reproduction status:** Risk confirmed by implementation; no large-repository stress reproduction run.
- **Proposed solution:** Use iterative traversal or establish tested size/depth limits.
- **Required regression tests:** Synthetic long chain beyond the interpreter recursion limit; normal SCC regressions.
- **Dependencies:** Add to benchmark/stress suite.

### TECH-001 — mypy has 79 errors and CI does not gate on them

- **Classification:** Confirmed maintainability/type-safety gap; **severity:** Medium; **priority:** P2.
- **Affected:** `repolens/utils/logger.py`, `repolens/analysis/cycle_detection.py`, `repolens/analysis/ast_parser.py`, `repolens/config.py`, `repolens/nodes/validation.py`, `repolens/nodes/ingestion.py`, `repolens/nodes/feasibility.py`, `repolens/nodes/analysis.py`, `repolens/llm/client.py`, `repolens/nodes/semantic_classification.py`, `repolens/nodes/planning.py`, `repolens/main.py`; `.github/workflows/ci.yml`.
- **Current behavior:** The earlier Phase 0 baseline reported 79 errors across 12 files. In the current project venv, `mypy repolens` reports 80 errors across 13 files, including one missing optional `dotenv` module/stub diagnostic. CI sets `continue-on-error: true`, so type errors do not fail the workflow.
- **Expected behavior:** Agree on a supported type-check scope and make regressions visible in CI.
- **Supporting evidence:** Observed command output and CI workflow configuration.
- **Reproduction status:** Reproduced on Python 3.13.4 with mypy 2.4.1; the diagnostic count differs from the earlier environment and should be triaged against an approved, reproducible tool/dependency set.
- **Proposed solution:** Triage baseline errors, fix incrementally with regression coverage, then make CI gating explicit; avoid hiding existing baseline during transition.
- **Required regression tests:** Type check is itself the validation; add runtime tests where a typing error reflects reachable behavior.
- **Dependencies:** Can proceed incrementally; coordinate with node/model contract changes.

### TEST-001 — End-to-end coverage does not exercise the messy fixture

- **Classification:** Confirmed coverage gap; **severity:** Medium; **priority:** P2.
- **Affected:** `tests/integration/test_graph.py:8-16`; `tests/unit/test_fallbacks.py`; `tests/fixtures/messy_fastapi_app/`.
- **Current behavior:** The graph integration test runs only the simple Flask fixture. The messy fixture is used by targeted unit/node tests, not as a full end-to-end graph case. Validation retry exhaustion and CLI fatal-error/report behavior lack end-to-end coverage.
- **Expected behavior:** Exercise both representative fixtures through graph routing, offline fallback, and report generation without provider calls.
- **Supporting evidence:** Current integration test file contains one test; test suite passed 194 tests total.
- **Reproduction status:** Confirmed by test inventory.
- **Proposed solution:** Add deterministic mocked-LLM graph integration tests after correctness contracts are fixed.
- **Required regression tests:** Messy FastAPI full graph, invalid plan retry exhaustion, missing-credential fallback, report status on errors.
- **Dependencies:** COR-003, COR-005 and REL-005 define expected output.

### DOC-001 — README contains stale counts, example path and configuration claims

- **Classification:** Confirmed documentation drift; **severity:** Low; **priority:** P2.
- **Affected:** `README.md:5, 149-153, 228-242`; `AGENT.md:242` (retained historical guidance).
- **Current behavior:** README badge says 157 tests; current suite passes 194. Its example points to absent `examples/simple_flask_app`. It promises automatic `~/.repolens.env` loading, which REL-002 shows is not wired. README lists `networkx` although the implementation uses custom graph code and does not declare that dependency.
- **Expected behavior:** User-facing instructions and counts match verified source and observed test state.
- **Supporting evidence:** Current tree, package configuration, environment check, and passing test command.
- **Reproduction status:** Confirmed by inspection.
- **Proposed solution:** Update README after corresponding implementation choices; avoid presenting ephemeral test counts as durable badges unless CI updates them automatically.
- **Required regression tests:** Documentation-link/path checks or a release checklist; runtime behavior is covered by REL-002 tests.
- **Dependencies:** Resolve REL-002 before claiming env-file support; README update is outside the current authorized file list.

## Additional findings independently checked from the prior audit

| Prior finding | Result | Evidence |
|---|---|---|
| Invalid plans proceed to feasibility after validation retries | **Confirmed** | `graph/edges.py:29-44`; COR-003 |
| Circular feasibility checks do not adequately simulate extraction | **Confirmed** | `nodes/feasibility.py:102-110, 152-157`; COR-004 |
| Validation omits class-move completeness/duplication and duplicate proposed destinations | **Confirmed** | `nodes/validation.py:47-79`; COR-005 |
| `RepositorySummary` hardcodes framework to `unknown` | **Confirmed** | `nodes/analysis.py:107-110`; COR-006 |
| Architecture score may be overly sensitive to absolute issue counts | **Formula confirmed; impact unproven** | `analysis/metrics.py:124-138`; RISK-001 |

## Intentional limitations and assumptions

- Target code is analyzed as text/AST; no guarantee is made that every dynamic import, plugin, generated module, or runtime dependency is found.
- Framework detection is import-text heuristic, not runtime framework discovery.
- Duplicate detection is exact normalized AST hashing of module-level functions; it is not semantic clone detection.
- Complexity, SoC, and global-reference signals are heuristics.
- No local target repository execution, paid LLM request, dependency installation, or external repository clone was part of this audit.
- CI currently supports Python 3.12 and 3.13; package metadata declares Python 3.11+.
