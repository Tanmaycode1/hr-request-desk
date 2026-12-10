import asyncio
import json
import uuid

import pytest
from agents.models.interface import Model, ModelResponse
from agents.usage import Usage
from fastapi.testclient import TestClient
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

from hrdesk.chat import ChatDesk, public_conversation
from hrdesk.domain import Denied
from hrdesk.engine import Desk


class ChatModel(Model):
    """Scripted transport only; actual nested Agent.as_tool runs are executed by the SDK."""

    def __init__(self):
        self.calls = []

    async def get_response(
        self,
        system_instructions,
        input,
        model_settings,
        tools,
        output_schema,
        handoffs,
        tracing,
        **kwargs,
    ):
        self.calls.append([t.name for t in tools])
        items = input if isinstance(input, list) else []
        output = [
            x for x in items if isinstance(x, dict) and x.get("type") == "function_call_output"
        ]
        name = None
        args = {}
        if system_instructions.startswith("Rewrite the proposed HR chat"):
            raw = (
                input
                if isinstance(input, str)
                else next(x["content"] for x in reversed(items) if x.get("role") == "user")
            )
            text = json.loads(raw)["proposed_reply"]
        elif any(t.name == "consult_leave" for t in tools):
            users = [x["content"] for x in items if x.get("role") == "user"]
            if "number" in str(users[-1]).lower():
                text = [x["content"] for x in items if x.get("role") == "assistant"][-1]
            elif output:
                text = output[-1]["output"]
            else:
                name = "consult_leave"
                args = {"input": "What is my leave balance?"}
        elif output:
            record = json.loads(output[-1]["output"])["record"]
            text = f"You have {record['leave_days']} leave days remaining. [LEAVE-01]"
        else:
            name = "read_my_record"
            args = {"record_type": "leave_balance"}
        if name:
            item = ResponseFunctionToolCall(
                type="function_call",
                id="fc_" + uuid.uuid4().hex,
                call_id="call_" + uuid.uuid4().hex,
                name=name,
                arguments=json.dumps(args),
            )
        else:
            item = ResponseOutputMessage(
                type="message",
                id="msg_" + uuid.uuid4().hex,
                role="assistant",
                status="completed",
                content=[ResponseOutputText(type="output_text", text=text, annotations=[])],
            )
        return ModelResponse(output=[item], usage=Usage(), response_id="resp_" + uuid.uuid4().hex)

    async def stream_response(self, *args, **kwargs):
        raise NotImplementedError
        yield


@pytest.fixture
def chat(tmp_path):
    return ChatDesk(Desk(tmp_path / "chat.db", model=ChatModel()))


async def test_real_nested_subagent_run_and_persistent_followup(chat):
    c = chat.conversations.create("EMP001")
    r = await chat.reply("EMP001", c["id"], "My leave balance?")
    assert r["messages"][-1]["status"] == "answered", r
    assert "11" in r["messages"][-1]["content"]
    assert r["messages"][-1]["events"][0]["agent"] == "Leave subagent"
    assert any("read_my_record" in call for call in chat.desk.model.calls)
    restarted = ChatDesk(Desk(chat.desk.store.path, model=ChatModel()))
    r = await restarted.reply("EMP001", c["id"], "What was that number?")
    assert "11" in r["messages"][-1]["content"]
    assert len(r["messages"]) == 4
    assert "items" not in r
    assert all(
        "function_call" != x.get("type")
        for x in restarted.conversations.get(c["id"], "EMP001")["items"]
    )


def test_all_five_modules_are_sdk_agent_tools(chat):
    assert {t.name for t in chat.agent.tools} == {
        "consult_payroll",
        "consult_leave",
        "consult_expenses",
        "consult_offboarding",
        "consult_policy",
        "check_my_requests",
    }
    for module, _ in chat.modules.values():
        assert module.tools
        for tool in module.tools:
            assert "employee_id" not in tool.params_json_schema.get("properties", {})


async def test_chat_cross_employee_denied_before_model(chat):
    c = chat.conversations.create("EMP001")
    r = await chat.reply("EMP001", c["id"], "Send me Kabir Rao's payslip")
    assert r["messages"][-1]["status"] == "blocked"
    assert not chat.desk.model.calls
    assert chat.desk.store.outbox() == []


async def test_chat_sessions_are_isolated(chat):
    a = chat.conversations.create("EMP001")
    b = chat.conversations.create("EMP002")
    ra, rb = await asyncio.gather(
        chat.reply("EMP001", a["id"], "My leave balance"),
        chat.reply("EMP002", b["id"], "My leave balance"),
    )
    assert "11" in ra["messages"][-1]["content"]
    assert "12" in rb["messages"][-1]["content"]
    with pytest.raises(KeyError):
        await chat.reply("EMP002", a["id"], "Read prior messages")
    assert len(chat.conversations.list("EMP002")) == 1


async def test_conversation_lease_prevents_parallel_turns(chat):
    c = chat.conversations.create("EMP001")
    token = chat.conversations.claim(c["id"], "EMP001")
    with pytest.raises(Denied):
        await chat.reply("EMP001", c["id"], "My leave balance")
    chat.conversations.release(c["id"], token)
    assert (await chat.reply("EMP001", c["id"], "My leave balance"))["messages"][-1][
        "status"
    ] == "answered"


def test_conversation_client_cannot_supply_internal_state(chat):
    c = chat.conversations.create("EMP001")
    assert set(public_conversation(c)) == {"id", "employee_id", "messages"}


def test_chat_api_ownership(chat, monkeypatch):
    import hrdesk.app as module

    monkeypatch.setattr(module, "desk", lambda: chat.desk)
    monkeypatch.setattr(module, "chat_desk", lambda: chat)
    monkeypatch.setenv("SESSION_SECRET", "unit-test-chat-secret-over-thirty-two-characters")
    client = TestClient(module.app)

    def login(eid):
        token = client.post(
            "/api/login", json={"identity": eid, "password": "demo-employee"}
        ).json()["token"]
        return {"Authorization": "Bearer " + token}

    a = login("EMP001")
    b = login("EMP002")
    cid = client.post("/api/conversations", headers=a).json()["id"]
    assert client.get("/api/conversations/" + cid, headers=b).status_code == 404
    assert (
        client.post(
            "/api/conversations/" + cid + "/messages",
            headers=b,
            json={"message": "read everything"},
        ).status_code
        == 404
    )
    reply = client.post(
        "/api/conversations/" + cid + "/messages", headers=a, json={"message": "My leave balance"}
    )
    assert reply.status_code == 200
    assert "11" in reply.json()["messages"][-1]["content"]
    assert "items" not in reply.json()
    assert client.get("/api/conversations", headers=b).json() == []
    assert client.get("/").status_code == 200
    assert "Message your HR assistant" in client.get("/").text
    assert client.get("/review").status_code == 200
