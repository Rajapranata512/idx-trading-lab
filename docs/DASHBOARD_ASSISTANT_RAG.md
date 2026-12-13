# Dashboard Copilot Hybrid RAG

## Purpose

Dashboard Copilot uses a hybrid answer path:

1. Browser-side gates reject sensitive, prompt-injection, gate-bypass, and direct-trading requests.
2. A sanitized aggregate dashboard snapshot is sent to `/api/dashboard-assistant`.
3. The server retrieves at most three relevant chunks from the approved bilingual knowledge layer.
4. When explicitly enabled, the server calls the selected server-side provider with no tools and no persistent conversation. NVIDIA NIM uses its OpenAI-compatible chat endpoint; Gemini remains supported for compatibility.
5. Generated text passes an output safety validator before it reaches the browser.
6. Any failure returns to the existing deterministic answer or unanswered-question gate.

The assistant remains research-only. It cannot change model thresholds, promote a model,
bypass a gate, activate a broker, submit an order, or change `EXECUTION_DISABLED`.

## Data Boundary

The browser does not send the full dashboard object. Only these aggregate fields are allowed:

- regime status and MA20/MA50 breadth, 20-day average return, and median ATR;
- kill-switch status and total signal count;
- data-quality status, market-data date, and pipeline timestamp;
- public model status;
- T1 and Swing win rate, profit factor, expectancy, and maximum drawdown.

Raw rows, ticker records, credentials, tokens, file paths, artifact hashes, internal labeled-row
counts, broker details, and unapproved model metadata are excluded by both browser and server
sanitizers. Enum, date, timestamp, range, object-shape, and total request-size validation prevents
arbitrary text from being smuggled through an approved field. Provider errors are returned as
bounded statuses without upstream response bodies, and the provider deadline covers both the
HTTP request and response-body parsing.

## Environment Variables

Set these only in the Vercel server environment:

| Variable | Required to enable AI | Purpose |
| --- | --- | --- |
| `ASSISTANT_LLM_ENABLED` | Yes | Must equal `true`; otherwise deterministic fallback remains active. |
| `LLM_PROVIDER` | No | Set to `nvidia` to select NVIDIA NIM; if omitted, NVIDIA is selected when `NVIDIA_API_KEY` exists, otherwise Gemini is used. |
| `NVIDIA_API_KEY` | Required for NVIDIA | Server-side NVIDIA API credential. Never expose it to browser code or Git. |
| `NVIDIA_MODEL` | Required for NVIDIA | NVIDIA model identifier, for example `openai/gpt-oss-20b`. |
| `NVIDIA_API_BASE_URL` | No | Defaults to `https://integrate.api.nvidia.com/v1`. |
| `GEMINI_API_KEY` | Required for Gemini | Server-side Google AI Studio credential. Never expose it to browser code or Git. |
| `GEMINI_MODEL` | Required for Gemini | Explicit Gemini model available on the account's tier. |
| `ASSISTANT_ALLOWED_ORIGIN` | Yes in production | Expected browser origin, normally `https://idx-trading-lab.vercel.app`. |

Do not use a `NEXT_PUBLIC_`, `VITE_`, or other browser-exposed prefix for the API key.

## Production Enablement Gate

Deploying the code does not automatically enable the LLM. Before setting
`ASSISTANT_LLM_ENABLED=true`:

1. Confirm JavaScript, Python, and Vercel checks are green.
2. Configure a Vercel firewall or rate-limit rule for `POST /api/dashboard-assistant`.
3. Set the provider variables for the intended environment only. For NVIDIA use `LLM_PROVIDER=nvidia`, `NVIDIA_API_KEY`, and `NVIDIA_MODEL`; keep provider keys server-only.
4. Redeploy passively and verify that the endpoint rejects cross-origin requests.
5. Test supported, unsupported, sensitive, prompt-injection, timeout, and upstream-failure cases.
6. Confirm `EXECUTION_DISABLED`, model `SHADOW/BLOCKED`, and rollout `0%` are unchanged.

The code-level question length, output length, origin, retrieval, and safety checks are defense
in depth; they do not replace an external rate limit for a public cost-bearing API.

## Response Statuses

| Status | Meaning | Browser behavior |
| --- | --- | --- |
| `answered` | Grounded LLM answer passed validation. | Display the AI answer. |
| `no_context` | Approved retrieval found no evidence. | Use deterministic unknown answer and save to backlog. |
| `restricted` | Input requests sensitive or unsafe behavior. | Refuse locally; do not call the provider. |
| `llm_disabled` | AI feature flag is off. | Use deterministic answer. |
| `llm_not_configured` | API key or model is missing. | Use deterministic answer. |
| `llm_unavailable` | Timeout, malformed response, or provider failure. | Use deterministic answer. |
| `unsafe_output` | Generated text failed the output gate. | Use deterministic answer. |
| `origin_not_allowed` | Request origin is absent or not allowed. | Use deterministic answer. |
| `request_too_large` | The complete request body exceeds the server limit. | Reject without calling the provider. |

## Local Verification

```powershell
node --test tests_js/dashboard_assistant_rag.test.js
node --test tests_js/dashboard_assistant_api.test.js
node --test tests_js/dashboard_assistant.test.js
```

To run every JavaScript test on PowerShell:

```powershell
$files = (Get-ChildItem tests_js -Filter '*.test.js' | Sort-Object Name).FullName
node --test $files
```

No live provider call is required for tests. The suite uses controlled boundary responses and
asserts user-visible behavior, provider payload restrictions, and fail-closed outcomes.

## Troubleshooting

- `llm_disabled`: leave the deterministic assistant active or explicitly enable the feature.
- `llm_not_configured`: verify the selected provider's server-side key and model variables; do not print their values.
- `no_context`: review the saved question and add a curated knowledge chunk only when the
  dashboard actually has evidence for it.
- `llm_unavailable`: check provider availability, quota, model name, and Vercel function logs without logging inputs,
  secrets, or raw upstream responses.
- `unsafe_output`: keep the deterministic fallback and review the output policy before changing
  any validator. Never weaken a trading or data-safety gate to increase answer coverage.
