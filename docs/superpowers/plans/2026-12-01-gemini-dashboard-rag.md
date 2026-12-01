# Gemini Dashboard RAG Provider Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace the optional OpenAI provider with the Gemini Developer API while preserving all existing grounding and trading safety behavior.

**Architecture:** Keep the existing RAG and safety layer provider-neutral. Replace the server transport and response parser with Gemini's native `generateContent` REST contract. The browser remains unaware of provider credentials.

**Tech Stack:** Vercel serverless JavaScript, Gemini REST API, Node test runner, Markdown documentation.

**Spec:** `docs/superpowers/specs/2026-12-01-gemini-dashboard-rag.md`

## Global Constraints

- Use `GEMINI_API_KEY` and `GEMINI_MODEL`; never expose the key to browser code.
- Keep deterministic fallback, unanswered gate, origin check, timeout, request-size limit, and output validator.
- Never change `EXECUTION_DISABLED`, model rollout, broker behavior, or trading gates.
- Do not require a paid OpenAI account or OpenAI environment variable.

## Review Focus

- Gemini candidate text extraction must fail closed for missing or non-text candidates.
- The API key must be sent only in `x-goog-api-key`, never in the URL or response.
- Restricted and no-context questions must not call Gemini.
- Existing snapshot sanitization and output safety tests must remain green.

### Task 1: Gemini transport and parser

**Files:**
- Modify: `web/api/dashboard-assistant.js`
- Test: `tests_js/dashboard_assistant_api.test.js`

- [ ] Write failing tests for Gemini endpoint, header, request shape, parser, and missing configuration.
- [ ] Run the focused API tests and confirm the new assertions fail.
- [ ] Implement native Gemini `generateContent` transport and candidate text parser.
- [ ] Run focused tests and confirm green.

### Task 2: Configuration and documentation

**Files:**
- Modify: `docs/DASHBOARD_ASSISTANT_RAG.md`
- Modify: `PRD.md`

- [ ] Replace OpenAI environment instructions with Gemini instructions and free-tier caveat.
- [ ] Record provider migration and the remaining external Vercel secret configuration gate.
- [ ] Run `git diff --check`.

### Task 3: Full verification and delivery

- [ ] Run all JavaScript tests and all Python tests.
- [ ] Run syntax checks and inspect diff for secrets.
- [ ] Commit, push, open PR, wait for CI/Vercel, merge, and verify production remains fail-safe until Vercel env is configured.
