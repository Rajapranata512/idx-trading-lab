# Gemini Dashboard RAG Provider

The dashboard assistant must use the Gemini Developer API instead of OpenAI. The
server-only provider call uses `GEMINI_API_KEY` and `GEMINI_MODEL`, while the browser,
retrieval, sanitization, output validation, unanswered gate, and deterministic fallback
remain unchanged. Gemini failures and missing configuration must fail closed.

The native REST `generateContent` request uses the `x-goog-api-key` header, a system
instruction, one user content part containing approved knowledge and the sanitized
snapshot, and a bounded `generationConfig.maxOutputTokens`. The response parser accepts
only text from the first candidate's content parts.

Safety invariants remain `EXECUTION_DISABLED`, `SHADOW/BLOCKED`, no broker actions, no
raw data, no direct trading instructions, and no provider call for restricted or
no-context questions.
