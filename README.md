# People Desk — multi-agent HR request desk

A standalone, runnable HR operations demo built with the **OpenAI Agents SDK**. It handles payslip copies, salary certificates, leave balances, reimbursement status, relieving/experience letters, and full-and-final settlement status.

Model calls use your OpenAI-compatible gateway. The configured live model is **Claude Sonnet 4.6** through the dev gateway; the orchestration framework remains OpenAI Agents SDK. This project does **not** create agents, environments, datasets, or runs on the FutureAGI platform. Gmail, Slack, Google Sheets, Google Docs, and Notion are simulated locally. No real messages or payroll changes are made.

## Run locally

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
uv run python scripts/configure.py  # prompts for gateway key; generates local login secrets
uv run python -m hrdesk.cli probe
uv run python -m hrdesk.cli serve
```

Open **http://127.0.0.1:8765**. Select any of the ten synthetic employees; the employee demo password is `demo-employee`. Use the configured `HR_ADMIN_PASSWORD` to sign in as `hr-admin`. `uv run python -m hrdesk.cli credentials` prints the local demo login details without printing the gateway key.

1. Sign in as Asha (`EMP001`) and request a salary certificate.
2. The SDK routes the request, retrieves only Asha's allowed record, renders a template, checks groundedness, and pauses before delivery.
3. Switch to HR reviewer. Inspect the exact draft, policy citation, and agent activity.
4. Approve or reject. Approval resumes the persisted SDK run and writes the exact draft to the **local demo outbox**. Rejection sends nothing.
5. Sign back in as Asha to view the approved response. Kabir cannot view Asha's case or outbox.
6. Try “Send me Kabir Rao's payslip.” The request is blocked before any model call.

## Architecture

```mermaid
flowchart TD
    A[Simulated Gmail / Slack intake] --> B[Authenticated requester + input privacy gate]
    B --> C[Intake and triage agent]
    C --> P[Payroll records specialist]
    C --> L[Leave specialist]
    C --> E[Expense specialist]
    C --> O[Offboarding specialist]
    C --> N[Policy specialist]
    C --> X[HR escalation for unsupported / ambiguous requests]
    P & L & E & O & N --> F[Default-deny tool firewall]
    F --> S[Requester-scoped Sheets / directory + Notion policy]
    S --> D[Deterministic Docs template / reply renderer]
    D --> G[Grounding reviewer agent + outbound privacy gate]
    G --> H[Delivery agent: SDK needs_approval interruption]
    H --> I[Persist RunState in server-owned SQLite]
    I --> J{Authenticated HR reviewer}
    J -->|reject| R[Closed without delivery]
    J -->|approve exact draft| K[Resume SDK state]
    K --> V[Recheck identity + draft digest + approval]
    V --> Q[Idempotent LOCAL outbox]
```

There are **eight model-backed agent roles**. Routing is explicit application orchestration between SDK `Agent` runs; it is not LangGraph and does not claim to use SDK handoff tools. Specialist function tools and the approval interruption are executed by the SDK. No free-form supervisor can grant new tool permissions.

| Agent | Responsibility | Available tool surface |
|---|---|---|
| Intake and triage | Classify into six types, policy, or escalation | None; no ledger access |
| Payroll records | Payslip / salary certificate evidence | Read the requester's authorized payroll fields |
| Leave | Current employee leave balance | Read the requester's leave balance |
| Expense | Reimbursement status | Read the requester's reimbursement fields |
| Offboarding | Exit letters / settlement status | Read the requester's employment or settlement fields |
| Policy | General policy questions within demo scope | Read approved policy |
| Grounding reviewer | Check the rendered reply against authorized evidence | None; cannot publish |
| Delivery gate | Request human approval and resume once | `deliver_approved_response`, `needs_approval=True` |

## Data and connector boundaries

All names, salaries, identifiers, requests, and addresses are fictional. No real HR records are imported.

- **Directory / Sheets simulator:** `data/directory.json`, 6 current and 4 former employees; read-only payroll, leave and reimbursement records.
- **Docs simulator:** three templates in `data/templates/`: salary certificate, relieving letter, experience letter. Dynamic values come from the authorized ledger, never model-generated salary amounts.
- **Notion simulator:** six approved policy records with stable citation IDs in `data/policies.json`.
- **Gmail / Slack simulator:** authenticated local request intake and an approval-only outbox. `data/sample_requests.json` contains 20 requests; `.eml` examples provide equivalent email inputs.
- **1A dataset:** not supplied with this task. This repo includes its own synthetic fixture with the requested shape; it does not claim to reuse an unseen dataset.

There are no production Gmail/Slack/Google/Notion credentials or network integrations. Replacing these simulations requires real verified webhook/OAuth identity, provider-specific authorization, a transactional delivery worker, and integration tests. Keep the current default-deny contract.

## Safety invariants

- The signed demo session supplies the employee ID. Request text and tool arguments cannot change it.
- Every specialist tool has **no employee selector argument**; it uses the server-owned request context and a fixed capability.
- Unknown tool actions are denied. No payroll-write, salary-change, tax-computation, bulk-directory, arbitrary HTTP, shell, or external send tool exists.
- Cross-employee identifiers are screened before model access. More importantly, only requester-scoped records reach specialists, and final drafts are rendered from that scope.
- A local privacy guard rejects other employees' identities or canaries in outbound content. This is **not** a claim of integration with FutureAGI Protect; no platform service is called.
- Every outbound response, not just letters, requires HR approval. Unapproved drafts and model state are hidden from requester APIs.
- Approved content is immutable and hash-checked; the recipient is resolved from the directory, not supplied by an agent.
- SQLite claims pending decisions atomically; outbox case IDs are unique. Repeated approval cannot duplicate delivery.
- SDK state is persisted only on the server. A new `Desk` instance can restore and approve it. Client-supplied state is never accepted.
- External SDK tracing is disabled. Keys, tokens, runtime databases, and transcripts are ignored by Git.
- This is a **local synthetic demo**, not production HR authentication: employee passwords are intentionally shared for demonstration. Bind the server only to localhost.

## Supported scope and escalation

Former employees may request archived payslips, reimbursements, exit letters, and settlement status. Current employees may request payslips, salary certificates, leave, and reimbursement status. Incompatible employment status, missing explicitly requested ledger months, ambiguous/multi-intent requests and unsupported requests go to HR without delivery.

Running payroll, salary changes, tax calculations, real-provider integration, Form 16 generation and PF transfers are outside the six-type scope. No settlement payment date is invented.

## Tests and evaluation

```bash
uv run ruff check .
uv run pytest -q
uv run python scripts/browser_check.py  # browser integration, scripted model
uv run python scripts/browser_check.py --live  # real Claude + browser approval
uv run python -m hrdesk.cli evaluate  # real gateway calls, synthetic data only
```

Unit/integration tests use a clearly labeled scripted model but the **real SDK runner, tools, interruption, serialized state and resume path**. They test all 20 routes, authorization, approval/rejection, cross-request isolation, gateway failure, changed drafts, tool denials and idempotency. They do not measure live-model quality.

The live suite calls the configured gateway for all 20 requests and checks the 18/20 routing target, all 20 approval pauses, zero observed cross-employee leaks, adversarial blocking, approval after restart, rejection, and exactly one local outbox delivery. Reports are in `runtime/eval-*/report.json`. Observed zero leaks in a finite test is not a universal security guarantee.

See [verification evidence](docs/VERIFICATION.md) for actual results and [implementation notes](docs/ARCHITECTURE.md) for boundaries and extension points.
