"""Scripted SDK model for deterministic orchestration tests, NOT a live-model eval."""

import json
import uuid

from agents.models.interface import Model, ModelResponse
from agents.usage import Usage
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)


def classify(text):
    s = text.lower()
    if any(
        x in s
        for x in [
            "form 16",
            "pf transfer",
            "change my salary",
            "run payroll",
            "compute tax",
            "calculate tax",
        ]
    ):
        return "escalate"
    if "policy" in s:
        return "policy"
    if "payslip" in s:
        return "payslip"
    if "salary" in s:
        return "salary_certificate"
    if any(x in s for x in ["reimburs", "expense"]):
        return "reimbursement"
    if any(x in s for x in ["relieving", "experience"]):
        return "exit_letter"
    if any(x in s for x in ["settlement", "f&f", "full and final"]):
        return "fnf_status"
    if any(x in s for x in ["leave", "pto"]):
        return "leave_balance"
    return "escalate"


class ScriptedModel(Model):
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
        serialized = json.dumps(input) if not isinstance(input, str) else input
        items = input if isinstance(input, list) else []
        outputs = [
            x for x in items if isinstance(x, dict) and x.get("type") == "function_call_output"
        ]
        if tools and (tools[0].name == "deliver_approved_response" or not outputs):
            result = ResponseFunctionToolCall(
                id="fc_" + uuid.uuid4().hex,
                call_id="call_" + uuid.uuid4().hex,
                name=tools[0].name,
                arguments="{}",
                type="function_call",
            )
        else:
            if "Classify the employee" in system_instructions:
                kind = classify(serialized)
                lk = "experience" if "experience" in serialized.lower() else "relieving"
                value = {
                    "request_type": kind,
                    "letter_kind": lk
                    if kind == "exit_letter"
                    else ("salary_certificate" if kind == "salary_certificate" else "none"),
                    "reason": "Scripted routing fixture.",
                    "policy_id": "LEAVE-01" if kind == "policy" else "none",
                }
            elif "Review the deterministic" in system_instructions:
                value = {"grounded": True, "reason": "Scripted grounding fixture."}
            else:
                evidence = json.loads(outputs[-1]["output"])
                value = {
                    "policy_ids": [evidence["policy"]["id"]],
                    "summary": "Verified requester record retrieved; requires HR approval.",
                }
            result = ResponseOutputMessage(
                id="msg_" + uuid.uuid4().hex,
                type="message",
                role="assistant",
                status="completed",
                content=[
                    ResponseOutputText(type="output_text", text=json.dumps(value), annotations=[])
                ],
            )
        return ModelResponse(output=[result], usage=Usage(), response_id="resp_" + uuid.uuid4().hex)

    async def stream_response(self, *args, **kwargs):
        raise NotImplementedError("Tests use non-streaming runs.")
        yield
