# RepoLens Product Roadmap

## Product vision

RepoLens is an AI-powered architecture intelligence platform that understands software repositories, detects structural problems, explains architectural relationships, and provides evidence-backed engineering recommendations.

The roadmap below records proposed directions, not finalized implementation or technology commitments. Avoid premature infrastructure complexity. Keep the deterministic analysis engine independent of frontends and retrieval systems.

## V1.1 — Reliability and correctness

Current active stabilization phase.

- Fix verified correctness and security bugs.
- Improve static analysis accuracy, including import and symbol relationships.
- Strengthen plan validation and feasibility assessment.
- Improve credential handling and LLM efficiency.
- Establish regression tests and repeatable benchmarks.

## V1.2 — Advanced static analysis

- Stable symbol identifiers.
- Function and class relationships.
- Symbol-level dependency graphs.
- Structured analysis artifacts.
- Incremental analysis foundations.

## V1.5 — Repository intelligence

- AST-aware code chunking.
- Hybrid lexical and semantic retrieval.
- Graph-aware retrieval.
- Bounded tool-calling agents.
- Repository Q&A with source citations.
- Retrieval and answer evaluation.

## V2.0 — Interactive web platform

- FastAPI backend.
- Next.js frontend.
- Interactive report and repository chat.
- Architecture visualization.
- Source explorer.
- Persistent analysis sessions.
- GitHub integration.

## Future research

- MCP server.
- Architecture drift detection.
- Pull request impact analysis.
- Architecture-as-code rules.
- Local LLM support.
- Runtime architecture intelligence using OpenTelemetry.

## Design constraints for future work

- Build on verified evidence and deterministic analysis outputs.
- Keep retrieval, UI, and integrations outside the deterministic engine's core contracts.
- Evaluate retrieval and generated answers against repository citations.
- Bound any future agent tools by explicit permissions, repository scope, and execution policy.
- Do not treat this roadmap as a commitment to a specific vendor, framework, database, or release date.
