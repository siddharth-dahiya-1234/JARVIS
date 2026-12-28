# Central AI brain

## Conversation runtime

- `POST /api/v1/chat/stream` streams provider-native deltas over SSE for OpenAI, Anthropic, Gemini and Ollama.
- Client disconnect cancels the in-flight HTTP stream. Partial output is never persisted as a completed assistant turn.
- The non-streaming `POST /api/v1/chat` endpoint remains available.
- Conversations persist in SQLite. Older turns are incrementally compacted into a bounded summary with a message-count watermark; recent turns remain verbatim.
- Context assembly uses a conservative token estimate, explicit provenance records and trust labels for system prompt, conversation, summary and saved memories.

## Routing and permitted capabilities

- Deterministic intent classification selects conversation, research, coding, workflow or tool-candidate routes.
- `POST /api/v1/brain/route` exposes the route and execution policy.
- Routing never grants permission. Tool execution remains behind the registered tool contract, authorization policy and approval service.
- Agent definitions currently provide bounded model reasoning. The registry does not imply that desktop, coding or communications integrations are implemented.
- The model capability registry reports actual adapter support. Native tool calling and vision are not advertised because those adapters are not implemented.

## Planning

- Plans are strict Pydantic contracts with 1–5 unique step IDs, known agents, dependency DAGs, per-step deadlines, checkpoints, stop conditions and a total execution budget.
- The orchestrator topologically orders dependencies, records checkpoints in SQLite and skips queued work after a failed dependency or exhausted budget.
- Each specialist output and final synthesis must be non-empty and bounded. Completion metadata records which postconditions were checked.
- Planner and specialist calls use bounded provider fallback and do not execute external side effects.

## Provider resilience and idempotency

- Provider health, configured credentials, a bounded cooldown and Ollama availability checks guide fallback.
- Safe generation retries use bounded exponential backoff. Streaming fallback is allowed only before the first emitted delta; switching providers after partial output is prohibited.
- Provider concurrency, local inference concurrency and per-provider rate limits apply to both completion and streaming.
- Chat and tool requests accept persistent idempotency keys. Identical retries replay completed results; key reuse with different arguments is rejected. Stale pending reservations expire and can be reclaimed.

## Output verification

- Model output must be non-empty and within response limits.
- The brain rejects common external-action completion claims when no verified tool result exists.
- Side-effect tool registration requires a postcondition validator; a failed postcondition is not reported as success.
- Tool results must be JSON serializable. Read-only tool results are explicitly marked as not having a side-effect postcondition.

## Usage and pricing

- Responses include provider/model, latency, normalized token counts when the provider reports them, context-token estimates, fallback status and provenance.
- Set `JARVIS_MODEL_PRICING_JSON` to a JSON object keyed by exact model ID (or provider ID), with `input_per_million_usd` and `output_per_million_usd` numeric rates. Example shape: `{"model-id":{"input_per_million_usd":1.0,"output_per_million_usd":2.0}}`.
- Rates are operator-supplied and validated. JARVIS does not hard-code potentially stale vendor prices. Without configured rates or actual token usage, cost is reported as unavailable.
- Streaming responses report estimated token counts because the current streaming adapters do not yet collect provider final usage frames.

## Evaluation coverage and remaining qualification

Automated tests cover deterministic routing, context bounds and provenance, prompt-injection trust boundaries, plan schema and DAG validation, provider fallback, interrupted streams, idempotent retries, output contracts and tool postconditions.

Still required before calling the brain production-qualified:
- provider-specific live contract tests against test accounts and model versions;
- model-graded hallucination, refusal and task-quality benchmark runs;
- load/soak tests for concurrent streams, cancellation and provider cooldown recovery;
- accessibility verification of streaming status announcements with Narrator/NVDA;
- reviewed operator pricing rates for each deployed model.


## Provider-aware context budgets

`ModelRouter.context_limits` exposes context windows from the same model capability registry used by provider routing. `ContextAssembler` applies the stricter of the JARVIS context-token limit and selected provider window, reserves output headroom, retains recent conversation first, and includes summary/memory blocks only if they fit. An oversized latest user turn is rejected instead of silently omitted. The streamed route passes its selected provider/model into the same assembler.
