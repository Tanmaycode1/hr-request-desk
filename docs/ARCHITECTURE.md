# Conversational implementation

`hrdesk/chat.py` is the main agent implementation. `ChatDesk.agent` is an SDK Agent with five `Agent.as_tool()` specialist tools and a requester-scoped document-status tool. This is a manager/subagent conversational architecture, not a form that classifies each submission into a fixed pipeline.

## Turn lifecycle

1. The authenticated employee owns a generated conversation ID. APIs do not accept a different employee ID, prior model state, or caller-provided history.
2. SQLite grants one turn a lease. A concurrent turn is rejected; expired leases allow recovery after a crashed process.
3. The privacy gate screens explicit cross-employee requests. The manager receives final prior messages and the new message.
4. The manager answers naturally, asks a question, or invokes one or more specialist subagents. Nested runs share the immutable identity values in server-owned context.
5. Each subagent's tools enforce their record-type allowlist and read only the authenticated employee. The policy subagent reads only the six approved policies.
6. Formal document requests call the existing document service. That service drafts, reviews, and pauses at a real SDK `needs_approval=True` interruption. The subagent receives a request receipt, not the unapproved letter.
7. A response editor checks the proposed answer against the requester's canonical fixture, approved policy and current document statuses. Privacy checks run before and after editing. Unsupported notification/external-email claims fail closed.
8. Only the final employee/assistant messages are stored as next-turn conversation input. Discarded drafts, tool traces and editing prompts are not returned by APIs or replayed as public conversation.

## Modules

- `chat.py`: conversational manager, five SDK subagents, scoped tools, grounded answer editor, private memory, leases.
- `engine.py`: internal formal-document drafting/approval service, using SDK interruption and persisted RunState.
- `domain.py`: synthetic connector fixtures, fixed templates, record firewall, SQLite cases/outbox.
- `app.py`: signed demo sessions, owner-scoped chat APIs, reviewer APIs.
- `static/index.html`: primary multi-turn chat UI.
- `static/review.html`: separate HR approval workspace.

## Supported limits

All connector operations are local simulations; only LLM calls leave the application. Ordinary chat answers are immediate, while documents/outgoing delivery require HR approval. Cross-employee checks are defense in depth; authorization comes from requester-scoped tools and owner-scoped persistence. The finite acceptance suite does not prove universal model groundedness or privacy.

Model history currently grows with the conversation; there is no automatic compaction. Very long chats may hit the configured model's context limit, in which case the turn fails visibly and the user can start a new conversation. Provider failures do not grant approval or deliver documents. Interrupted document work may require HR attention.

Before real HR deployment, replace shared synthetic logins with verified identity/OAuth, implement production retention and transport adapters, and add delivery reconciliation. Do not equate an idempotent local outbox with exactly-once real email delivery.

SDK reference: https://openai.github.io/openai-agents-python/tools/#agents-as-tools
