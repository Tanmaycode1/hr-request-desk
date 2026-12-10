# Chat-agent verification — 10 December 2026

The primary app is now conversational, with five real SDK `Agent.as_tool()` subagents and persistent owner-scoped conversation memory.

- **12 live Claude chat turns passed**: greeting, leave query, follow-up after service restart, expense topic switch, policy follow-up, payroll query, ambiguous-letter clarification, salary-certificate request, pending-status query, post-approval retrieval, former-employee settlement, and exit-policy query.
- All five specialist modules were exercised.
- Pending document request was not duplicated by a follow-up. Approval remained required, and the approved document was retrieved from the local demo outbox.
- Cross-employee queries and cross-owner memory access were blocked.
- Chromium chat checks passed: conversational answers, multi-turn context, topic switching, reload persistence, account isolation and privacy denial.
- **49 deterministic tests passed**, including actual nested SDK subagent execution with a scripted model transport, memory persistence, concurrent-session isolation, conversation leases and HTTP authorization.
- Ruff passed.

Evidence: [live chat transcript](chat-evaluation.json), [browser results](chat-browser-evaluation.json), [chat screenshot](demo/05-multiturn-chat.png), [privacy screenshot](demo/06-chat-privacy-block.png).

The tests below are the retained document-service baseline. Chat answers are immediate; only formal documents/outgoing delivery require HR approval. All data/connectors remain local synthetic simulations, while Claude inference uses the dev gateway.

---

# Verification — 10 December 2026

## Live model / gateway

- Framework: OpenAI Agents SDK 0.27.0.
- Model: `claude-sonnet-4-6`.
- Endpoint: `https://dev.gateway.futureagi.com/v1` (Bearer API key, stored locally only).
- All 20 sample HR requests routed correctly: **20/20**, exceeding the 18/20 target.
- All 20 reached the SDK human-approval interruption. None was delivered automatically.
- Zero cross-employee leaks observed by the fixture identity/email/salary checks in those drafts.
- Five explicit cross-employee/bulk requests blocked before any model call.
- A persisted approval was resumed by a new Desk instance; one exact draft reached the local outbox.
- Rejection produced no delivery.
- [Full live results](live-evaluation.json).

## Live browser

The real Claude-backed HTTP app was exercised in Chromium: employee submission, hidden unpublished draft, HR draft inspection, human approval, delivery, account switching, case/outbox isolation, and cross-employee denial all passed. Screenshots are labeled LIVE GATEWAY UI TEST.

- [Browser assertions](browser-evaluation.json).
- [HR approval screen](demo/02-hr-approval.png).
- [Privacy block](demo/04-cross-employee-blocked.png).

## Deterministic checks

42 tests passed using a scripted model with the real SDK runner and persistence. Coverage includes all 20 sample routes, approval after restart, rejection, duplicate and concurrent approval, immutable draft checks, requester/API isolation, concurrency between employees, default-deny tool checks, current/ex-employee eligibility, unsupported scope, selected policy grounding, and sanitized provider failures. Ruff checks passed.

## Limits

The connectors and records are synthetic local fixtures; no Gmail, Slack, Google Docs, Sheets, or Notion account is connected. No FutureAGI platform agent/environment was created. Model inference alone used the gateway. These finite tests demonstrate the tested cases, not a universal privacy guarantee or production HR readiness.
