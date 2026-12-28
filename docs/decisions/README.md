# Architecture Decision Records

Use an ADR for a material architecture or technology decision.

## Naming

`NNNN-short-decision-title.md`, for example:
- `0001-modular-monolith.md`
- `0002-local-database.md`

## Required structure

```markdown
# ADR NNNN: Title

- Status: Proposed | Accepted | Superseded | Rejected
- Date: YYYY-MM-DD
- Decision owners: Project maintainers

## Context
What problem are we solving and what constraints matter?

## Decision
What did we choose?

## Alternatives considered
What else was considered and why not?

## Consequences
Benefits, trade-offs, risks and operational impacts.

## Validation
What test, benchmark or prototype must confirm this decision?

## References
Official documentation and relevant issues.
```

## Initial ADR backlog

1. Modular monolith with isolated workers.
2. Tauri 2 + React desktop shell.
3. Python backend and .NET Windows UI Automation helper.
4. SQLite WAL + FTS5 for local persistence.
5. Model/provider adapter contract.
6. Realtime voice transport and fallback.
7. Wake-word and offline speech stack.
8. Local vector retrieval implementation.
9. Task/event persistence and scheduler.
10. Windows secrets and installer/update signing.

Do not turn a proposed choice into an accepted ADR until its validation criteria have been met.