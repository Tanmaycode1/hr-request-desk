# People Desk — conversational multi-agent HR assistant

A **chat-based agent built with OpenAI Agents SDK**, backed by Claude Sonnet 4.6 through an OpenAI-compatible gateway. Employees ask questions naturally, continue with follow-ups, switch topics, and request documents within the same conversation.

The main conversation agent delegates to **five specialist subagents using the SDK's `Agent.as_tool()` API**: payroll, leave, expenses, offboarding, and policy. It chooses which specialists to consult for each turn. Conversation history is stored per authenticated employee in SQLite and survives reloads and restarts.

![Conversational HR agent](docs/demo/05-multiturn-chat.png)

## Try it

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
uv run python scripts/configure.py  # hidden gateway-key prompt, generates local auth secrets
uv run python -m hrdesk.cli probe
uv run python -m hrdesk.cli serve
```

Open **http://127.0.0.1:8765**. Choose a synthetic employee; password: **`demo-employee`**.

Try this conversation as Asha (`EMP001`):

> **You:** How much leave do I have left?  
> **Assistant:** You have 11 leave days remaining.  
> **You:** What was that number again?  
> **Assistant:** 11 days.  
> **You:** And what is my reimbursement status?  
> **Assistant:** Your claim for ₹1,373 is under review.  
> **You:** I need a letter.  
> **Assistant:** What type of letter do you need?  
> **You:** A salary certificate for my bank.  
> **Assistant:** Your request has been submitted for HR approval.

Exact phrasing varies because these are real model responses, not canned reply rules.

- **Chat:** `/` — multi-turn conversations, new conversations, restored history, topic changes, and document-status follow-ups.
- **HR approval desk:** `/review` — reviewer inspects and approves/rejects the exact draft. Sign in as `hr-admin` using the locally configured password; `uv run python -m hrdesk.cli credentials` prints it without exposing your gateway key.
- **Your documents:** shows pending requests and approved responses. After HR approval, ask “Is my certificate approved now?” and the agent checks the actual status.

## Architecture

```mermaid
flowchart TD
    U[Employee chat message] --> A[Authenticated employee + privacy gate]
    M[(Private SQLite conversation memory)] <--> C[People Desk conversation agent]
    A --> C
    C -->|Agent.as_tool| P[Payroll subagent]
    C -->|Agent.as_tool| L[Leave subagent]
    C -->|Agent.as_tool| E[Expenses subagent]
    C -->|Agent.as_tool| O[Offboarding subagent]
    C -->|Agent.as_tool| N[Policy subagent]
    P & L & E & O --> F[Default-deny scoped record tools]
    N --> Q[Approved policy lookup]
    F --> D[Synthetic requester-only records]
    D & Q --> C
    C --> G[Grounded response editor + privacy check]
    G --> R[Conversational answer]
    P & O -->|Explicit document request| H[Document drafting + SDK approval interruption]
    H --> I[Authenticated HR review]
    I -->|Approve exact draft| B[Local demo outbox]
    B -->|Status lookup| C
```

| Subagent | Answers / actions |
|---|---|
| Payroll | Own payslip facts and salary questions; queue payslip copies or salary certificates for HR approval |
| Leave | Own leave/PTO balance and relevant policy |
| Expenses | Own reimbursement amount/status; no claim approval or payment promises |
| Offboarding | Former employee settlement status; queue relieving or experience letters |
| Policy | Approved HR policy answers with source IDs; explain when policy does not specify an answer |

The conversation agent receives the complete final conversation on each turn. Nested subagents receive the task the manager delegates and the same server-owned requester context. The response editor removes unsupported procedural guesses and distinguishes the local outbox from real delivery. User-facing activity chips show which specialists actually accessed evidence.

## Chat answers versus document approval

**Ordinary chat answers** about the employee's own data and policy are returned immediately. Greetings and clarification questions do not create HR cases.

**Formal documents and outgoing delivery** require explicit user intent, a draft, and human HR approval. A pending draft is not exposed to the employee. Approval resumes a persisted SDK `RunState`; recipient, employee identity, and draft hash are rechecked. Rejection delivers nothing. Follow-ups reuse an existing pending request rather than creating another one. The agent can show an approved document from the local outbox after approval.

The original request-processing service remains an internal document-approval backend and supports the reviewer screen. It is not the primary employee interaction anymore.

## Demo data and boundaries

- 10 fictional employees: 6 current, 4 former; payroll, leave, reimbursements and settlement records.
- Six policy records, three letter templates, 20 sample requests and 20 equivalent `.eml` files.
- Gmail, Slack, Google Sheets, Google Docs and Notion are **local simulations**, not connected production apps.
- Only model inference uses the gateway. No FutureAGI platform agents, environments or datasets are created.
- The 1A source dataset was not supplied; the included fixtures match the requested shape but are independently synthetic.
- Running payroll, changing salaries, tax computation, Form 16 generation, PF transfer and real payroll-provider integration are out of scope.

## Access controls

- Authenticated transport identity selects the employee; request text and tool arguments cannot change it.
- Specialist tools accept a permitted record type, **never another employee ID**. Each module has its own allowed record types.
- Explicit cross-employee/bulk requests are screened before model access. Record access remains requester-scoped even for unrecognized wording.
- Other employees cannot list, read or append to a conversation. Client APIs never expose internal model inputs or pending SDK approval state.
- Conversation turns acquire a database lease to prevent overlapping updates; the final conversation is persisted only under the acquired lease.
- Outbound privacy checks reject cross-employee identifiers, canaries and distinct salary/settlement values from the fixture.
- Formal documents require HR authorization and immutable draft checks; unique outbox case IDs prevent duplicate delivery.
- External SDK tracing is disabled. Keys, login secrets and runtime databases are excluded from Git.
- This is a localhost-only **synthetic demo** with shared employee demo passwords. It is not production HR authentication.

## Validation

```bash
uv run ruff check .
uv run pytest -q
uv run python -m scripts.check_chat_live   # real Claude, conversational acceptance
uv run python scripts/browser_chat.py      # real Claude + browser chat / reload / isolation
uv run python -m hrdesk.cli evaluate       # six-type document workflow regression
uv run python scripts/browser_check.py --live  # reviewer UI regression
```

See [verification](docs/VERIFICATION.md) and [chat results](docs/chat-evaluation.json). Live acceptance covers all five subagents, multi-turn follow-ups, restored memory, clarification, document creation, approval-status refresh, deduplication and privacy denial. Deterministic tests execute real SDK nested agent calls with a scripted transport; they are explicitly separate from live-model evaluations.
