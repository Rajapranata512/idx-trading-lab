# Dashboard Hybrid RAG Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional, grounded LLM/RAG answer path to Dashboard Copilot with deterministic fallback and fail-closed safety controls.

**Architecture:** A dependency-free knowledge module retrieves approved bilingual context and sanitizes the public snapshot. A Vercel serverless handler calls the OpenAI Responses API only when configuration and safety gates pass; browser code falls back to the existing deterministic assistant on every failure.

**Tech Stack:** Browser JavaScript, Node.js CommonJS serverless functions, Node test runner, Vercel, OpenAI Responses API via native `fetch`.

**Spec:** `docs/superpowers/specs/2026-12-01-dashboard-hybrid-rag-design.md`

## Global Constraints

- Do not add runtime dependencies or expose `OPENAI_API_KEY` to browser code, Git, logs, reports, or responses.
- AI is opt-in through `ASSISTANT_LLM_ENABLED=true`, `OPENAI_API_KEY`, and `OPENAI_MODEL`.
- Provider input contains only retrieved approved knowledge and an allowlisted aggregate snapshot.
- `EXECUTION_DISABLED`, `SHADOW/BLOCKED`, risk gates, quality gates, regime gates, and kill switch remain unchanged.
- No AI tools, web search, broker actions, threshold changes, model promotion, raw data access, or persistent conversation storage.
- Every production-code step follows red-green-refactor and ends with focused validation.

## Review Focus

- Prompt injection requesting hidden instructions or gate bypass must be rejected before provider invocation.
- Oversized, empty, malformed, cross-origin, and non-POST requests must receive bounded status responses.
- Unknown questions sharing generic words with the corpus must return `no_context`, not a fabricated answer.
- Provider timeout, non-2xx, malformed JSON, and missing output text must preserve deterministic client behavior.
- Generated text containing trading execution, guarantees, secrets, or raw-data claims must be rejected.

---

### Task 1: Grounded Knowledge and Safety Core

**Files:**
- Create: `web/lib/dashboard-assistant-rag.js`
- Test: `tests_js/dashboard_assistant_rag.test.js`

**Interfaces:**
- Produces: `sanitizeSnapshot(input) -> object`, `isRestrictedQuestion(question) -> boolean`, `retrieveKnowledge(question, language, snapshot) -> { chunks, score }`, `extractResponseText(payload) -> string`, and `validateGeneratedAnswer(text) -> { safe, reason }`.

- [ ] **Step 1: Write failing tests** for allowlisted snapshot output, removal of extra/internal fields, bilingual alias retrieval, generic-word no-match, injection/restricted input, raw Responses API text extraction, and unsafe generated output.
- [ ] **Step 2: Run `node --test tests_js/dashboard_assistant_rag.test.js`** and verify failures are caused by the missing module.
- [ ] **Step 3: Implement the minimal dependency-free module** with a small bilingual corpus, deterministic term scoring, top-three retrieval, explicit snapshot field allowlist, and fail-closed validators.
- [ ] **Step 4: Run `node --test tests_js/dashboard_assistant_rag.test.js`** and verify all Task 1 tests pass.
- [ ] **Step 5: Commit** with `feat: add grounded dashboard knowledge layer`.

### Task 2: Serverless Responses API Boundary

**Files:**
- Create: `web/api/dashboard-assistant.js`
- Test: `tests_js/dashboard_assistant_api.test.js`

**Interfaces:**
- Consumes: all Task 1 exports.
- Produces: Vercel handler `handler(request, response)` and `_internal.createGroundedAnswer({ question, language, snapshot, fetchImpl, env })` for focused boundary tests.

- [ ] **Step 1: Write failing handler tests** for method rejection, origin rejection, malformed/oversized body, restricted input without provider call, disabled/missing configuration, no-context behavior, grounded success, unsafe output, and upstream failure without leaked details.
- [ ] **Step 2: Run `node --test tests_js/dashboard_assistant_api.test.js`** and verify the missing handler causes the expected failure.
- [ ] **Step 3: Implement the handler and provider boundary** using native `fetch` to `https://api.openai.com/v1/responses`, `store:false`, bounded output tokens, strict instructions, no tools, and stable JSON statuses.
- [ ] **Step 4: Run Task 1 and Task 2 tests** and verify both suites pass.
- [ ] **Step 5: Commit** with `feat: add grounded assistant api`.

### Task 3: Browser RAG Path with Deterministic Fallback

**Files:**
- Modify: `web/js/dashboard-assistant.js`
- Test: `tests_js/dashboard_assistant.test.js`

**Interfaces:**
- Consumes: `POST /api/dashboard-assistant` response contract from Task 2.
- Produces: `safeSnapshot(data) -> object` and `answerWithRag(question, data, language, fetchImpl) -> Promise<{ text, source, status }>`; `mount()` uses this path without changing existing UI controls.

- [ ] **Step 1: Write failing client tests** for sanitized request payload, grounded success, AI-disabled fallback, network failure fallback, no-context backlog eligibility, sensitive local rejection without fetch, and single-metric answer preservation.
- [ ] **Step 2: Run `node --test tests_js/dashboard_assistant.test.js`** and verify failures identify the missing asynchronous interface.
- [ ] **Step 3: Implement the minimal async path** with an eight-second timeout, safe payload, local sensitive gate, stable fallback, and existing unanswered-question recording.
- [ ] **Step 4: Run all JavaScript tests** with `node --test tests_js/*.test.js` and verify no regression.
- [ ] **Step 5: Commit** with `feat: connect dashboard copilot to grounded rag`.

### Task 4: Configuration, Documentation, and Release Evidence

**Files:**
- Modify: `README.md`
- Modify: `PRD.md`
- Create: `docs/DASHBOARD_ASSISTANT_RAG.md`

**Interfaces:**
- Consumes: Tasks 1–3 behavior and environment contract.
- Produces: operator setup, enable/disable procedure, safety boundaries, rate-limit prerequisite, troubleshooting, and current verified release state.

- [ ] **Step 1: Document** `ASSISTANT_LLM_ENABLED`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `ASSISTANT_ALLOWED_ORIGIN`, provider data boundary, deterministic fallback, and the Vercel rate-limit prerequisite.
- [ ] **Step 2: Run** `git grep -n "OPENAI_API_KEY"` and verify no value or browser reference exists; run `git diff --check`.
- [ ] **Step 3: Run focused JavaScript tests, the complete JavaScript suite, and repository Python tests**; record exact pass/fail evidence without changing generated reports.
- [ ] **Step 4: Inspect the diff** for secrets, raw data, unrelated changes, unsafe execution changes, and generated churn.
- [ ] **Step 5: Commit** with `docs: document dashboard rag operations`.
- [ ] **Step 6: Push and open a PR**, wait for JavaScript, Python, and Vercel checks, merge only when green, then verify the production API safely reports `llm_disabled` or `llm_not_configured` until deployment secrets and rate limiting are explicitly configured.
