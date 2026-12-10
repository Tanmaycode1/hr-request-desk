# Implementation notes

## Trust boundaries

1. The demo login creates a short-lived signed session. The request API derives identity from that session, not from a JSON employee ID or message body.
2. `World.protect_input` rejects explicit requests for other fixture employees and bulk data. This is defense in depth, not the main authorization boundary.
3. `World.scoped_record` enforces the capability for the classified request. Agent tools have no owner argument and return only the permitted fields.
4. Specialist agents propose a plan and exact policy citation; the application renders a deterministic response. The LLM never authors salary amounts or identity values in the deliverable.
5. The grounding agent checks the rendered response. A negative verdict fails closed for HR attention.
6. The delivery agent requests the SDK approval tool. The server persists SDK `RunState`; no message is sent.
7. The HR decision endpoint authenticates the reviewer, atomically claims the pending case, and approves only the server-owned interruption. The delivery tool rechecks the decision, owner, content hash, and output privacy guard.
8. The outbox is an SQLite simulation with a unique case ID. It is not a real email or Slack sender.

## Source map

- `domain.py`: typed plans, synthetic connectors, capability firewall, scoped rendering, persistent cases/outbox.
- `engine.py`: eight SDK agent roles, application routing, input/output checks, persisted human approval and resume.
- `app.py`: authenticated local demo API; employee views omit drafts, reviewer summaries, and SDK state.
- `static/index.html`: employee request workspace, HR review queue, workflow events, approved outbox.
- `evaluate.py`: real-gateway acceptance run, separate from deterministic tests.
- `tests/fake_model.py`: scripted model only for deterministic tests; never used by normal serving or live evaluation.

## Deliberate limits

The policy agent currently exposes the defined six-policy fixture, not arbitrary document search. Letter requests use three fixed templates. Model prompts are not a substitute for access controls. The cross-identifier input guard is conservative and may block a harmless request that mentions a colleague. Unsupported requests are queued for human handling rather than automatically answered.

A gateway error leaves a failed case with a sanitized error and no delivery. A failed resumed delivery is terminal in the UI to avoid unsafe automatic retries. If a real external transport is later added, implement a durable delivery worker with provider idempotency, reconciliation, expiry, and recovery; do not equate the SQLite simulation with exactly-once remote delivery.

The HTTP server is bound to 127.0.0.1. Synthetic employee login intentionally uses a shared demo password. Replace authentication, employee proofing (especially ex-employees), token storage, audit retention, authorization policies, deployment hardening and observability before any real HR use.

SDK references used for the implementation:
- https://openai.github.io/openai-agents-python/human_in_the_loop/
- https://openai.github.io/openai-agents-python/models/
