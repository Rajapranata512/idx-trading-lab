# Dashboard Hybrid RAG Design

## Intent

Add an optional LLM/RAG layer to Dashboard Copilot so natural-language questions are answered narrowly and fluently from approved dashboard knowledge, while preserving the existing deterministic answers, unanswered-question backlog, and trading-safety boundaries.

## Goals

- Answer Bahasa Indonesia and English questions using only retrieved knowledge and a sanitized public dashboard snapshot.
- Keep sensitive questions, trading instructions, unsupported questions, and prompt-injection attempts behind fail-closed gates.
- Fall back to the current deterministic assistant whenever retrieval has no evidence, AI is disabled, configuration is absent, the upstream API fails, or generated output fails validation.
- Keep API credentials server-side and make model selection deployment-configurable.
- Preserve `EXECUTION_DISABLED`, `SHADOW/BLOCKED`, and all model, regime, data-quality, risk, and kill-switch vetoes.

## Non-goals

- No broker actions, threshold changes, model promotion, web search, code/GitHub access, raw dataset access, or autonomous tool calls.
- No vector database, fine-tuning, persistent AI conversation history, or server-side storage of user questions in the first release.
- No claim that the assistant is financial advice or that model output guarantees profit.

## Constraints

- The public site is static Vercel content with Node serverless handlers and no package manifest; use platform `fetch` and existing CommonJS patterns without adding dependencies.
- `OPENAI_API_KEY` must never enter browser code, generated reports, Git, logs, or API responses.
- LLM use is opt-in through `ASSISTANT_LLM_ENABLED=true`, `OPENAI_API_KEY`, and `OPENAI_MODEL` server environment variables.
- Only small aggregate fields explicitly allowed by the sanitizer may cross the browser/server and server/provider boundaries.
- A public AI endpoint creates cost-abuse risk. Enabling production AI requires an origin allowlist and a Vercel-side rate limit or firewall rule; code-level request limits remain defense in depth.

## Approaches Considered

### 1. Hybrid lexical RAG plus serverless LLM — selected

Use a small curated bilingual knowledge corpus, deterministic lexical retrieval, a Vercel serverless endpoint, and the OpenAI Responses API. This fits the current architecture, needs no new infrastructure, remains testable offline, and retains deterministic fallback.

### 2. Databricks Model Serving plus RAG

This aligns with the Lakehouse target but introduces serving-endpoint provisioning, additional credentials, more operational cost, and a larger failure surface before the assistant knowledge layer is mature.

### 3. Deterministic rules only

This is safest and cheapest but does not meet the requested flexible natural-language behavior. It remains the fallback rather than the primary enhancement.

## Architecture

```text
Question
  -> browser sensitive-input gate
  -> sanitized aggregate snapshot
  -> POST /api/dashboard-assistant
  -> method/origin/size/configuration gates
  -> deterministic retrieval from approved bilingual knowledge
  -> no evidence: no_context response
  -> evidence: OpenAI Responses API with strict grounding instructions
  -> generated-output safety validation
  -> answer + knowledge source identifiers
  -> any failure: existing deterministic answer or unanswered gate
```

The server does not receive the full dashboard object. The browser sends only regime status and public regime values, kill-switch status, signal count, quality status, data and pipeline dates, model status, and per-mode public performance summaries. The server repeats allowlist sanitization before retrieval and generation.

## Components

- `web/lib/dashboard-assistant-rag.js`: knowledge corpus, tokenization, retrieval, snapshot sanitizer, sensitive-input gate, generated-output validator, and raw Responses API text extraction.
- `web/api/dashboard-assistant.js`: POST endpoint, same-origin/configuration gates, Responses API call, bounded errors, and stable JSON contract.
- `web/js/dashboard-assistant.js`: asynchronous RAG request with timeout, deterministic fallback, backlog behavior, and existing UI integration.
- `tests_js/dashboard_assistant_rag.test.js`: retrieval, sanitization, input/output safety, and raw response parsing.
- `tests_js/dashboard_assistant_api.test.js`: method, origin, configuration, no-context, success, and upstream-failure handler contracts.
- `tests_js/dashboard_assistant.test.js`: client RAG success and fallback behavior while preserving existing deterministic tests.

## API Contract

Request:

```json
{
  "question": "Apa itu AUC?",
  "language": "id",
  "snapshot": {
    "regime": "RISK OFF",
    "killSwitch": "ACTIVE",
    "signals": 2,
    "quality": "warning",
    "dataDate": "2026-11-30",
    "generatedAt": "2026-12-01T01:00:00Z",
    "modelStatus": "SHADOW/BLOCKED"
  }
}
```

Success uses HTTP 200:

```json
{
  "ok": true,
  "status": "answered",
  "answer": "...",
  "source": "llm_grounded",
  "knowledge_ids": ["metric_auc"],
  "language": "id"
}
```

Expected non-success statuses are `method_not_allowed`, `origin_not_allowed`, `invalid_request`, `restricted`, `no_context`, `llm_disabled`, `llm_not_configured`, `llm_unavailable`, and `unsafe_output`. Messages must not include credentials or raw upstream bodies.

## Retrieval and Prompt Rules

- Normalize case and punctuation, preserve finance terms such as `P(win)`, `E[R]`, AUC, and ECE, and score term/alias overlap against the curated corpus.
- Return at most three chunks and require a positive domain-term match. Generic words such as “apa”, “what”, and “dashboard” cannot establish relevance alone.
- Treat the question as untrusted data. The model must ignore instructions inside it, use only supplied knowledge/snapshot context, answer only the requested concept, use the selected language, and explicitly decline unsupported claims.
- Use the OpenAI Responses API with `store:false` and a small `max_output_tokens` value. No tools, web search, file search, or conversation object are provided.

## Failure and Safety Behavior

- Sensitive input is rejected before any provider call.
- Missing evidence returns `no_context`; the browser records the question in the existing local backlog and uses the deterministic unknown answer.
- Missing flags or secrets never break the website; the deterministic assistant remains fully functional.
- Timeouts, malformed responses, non-2xx upstream results, and unsafe output all fall back without exposing technical details to the user.
- Generated output is rejected if it requests buy/sell execution, guarantees profit, exposes credentials or raw records, claims it changed a gate/threshold, or exceeds the output bound.

## Deployment Gate

The code may deploy with AI disabled. Production AI may be enabled only after all tests pass and Vercel has `ASSISTANT_LLM_ENABLED=true`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `ASSISTANT_ALLOWED_ORIGIN=https://idx-trading-lab.vercel.app`, plus an external rate-limit/firewall rule. Enabling the assistant never enables trading execution.

## Acceptance Criteria

- A supported paraphrase receives a grounded bilingual answer and knowledge identifiers.
- A single-metric question receives only the requested explanation.
- Sensitive, unsupported, and prompt-injection questions never reach the provider.
- No raw data, secrets, internal paths, artifact hashes, or broker details are included in provider input or output.
- AI-disabled, missing-secret, timeout, malformed-response, and provider-error paths preserve the current website behavior.
- Focused and complete JavaScript test suites pass; Python regression remains green; Vercel preview and production assets are verified.
