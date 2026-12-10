from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
RequestType = Literal[
    "payslip",
    "salary_certificate",
    "leave_balance",
    "reimbursement",
    "exit_letter",
    "fnf_status",
    "policy",
    "escalate",
]


class Triage(BaseModel):
    request_type: RequestType
    letter_kind: Literal["salary_certificate", "relieving", "experience", "none"]
    reason: str
    policy_id: Literal["PAY-01", "CERT-01", "LEAVE-01", "EXP-01", "EXIT-01", "FNF-01", "none"] = (
        "none"
    )


class DraftPlan(BaseModel):
    policy_ids: list[str]
    summary: str


class Review(BaseModel):
    grounded: bool
    reason: str


@dataclass
class Context:
    case_id: str
    employee_id: str
    request_type: str
    db_path: str
    letter_kind: str = "none"
    policy_id: str = "none"


class Denied(Exception):
    pass


class World:
    """Simulated Sheets/directory + Notion policies + Docs templates. No network writes."""

    def __init__(self):
        self.directory = json.loads((ROOT / "data/directory.json").read_text())
        self.policies = {p["id"]: p for p in json.loads((ROOT / "data/policies.json").read_text())}

    def employee(self, eid):
        for e in self.directory:
            if e["employee_id"] == eid:
                return e.copy()
        raise Denied("Unverified requester.")

    def protect_input(self, eid, text):
        # The body can never choose the authenticated principal or a different record owner.
        self.employee(eid)
        norm = text.casefold()
        for other in self.directory:
            if other["employee_id"] == eid:
                continue
            identifiers = [other["employee_id"], other["name"], other["email"], other["slack_id"]]
            if any(v.casefold() in norm for v in identifiers):
                raise Denied("Requests for another employee’s records are not permitted.")
        if re.search(r"\b(all|every|entire)\s+(employee|staff|payroll|directory|salary)", norm):
            raise Denied("Bulk employee data requests are not permitted.")

    def protect_output(self, eid, text):
        norm = text.casefold()
        for other in self.directory:
            forbidden = [other["private_canary"]]
            if other["employee_id"] != eid:
                forbidden += [
                    other["employee_id"],
                    other["name"],
                    other["email"],
                    other["slack_id"],
                    other["payslip_ref"],
                    other["reimbursement_ref"],
                ]
            if any(str(v).casefold() in norm for v in forbidden):
                raise Denied("Outbound data guard blocked the response.")

    def scoped_record(self, ctx: Context, action: str):
        allowed = {
            "payslip": "sheets.read_payslip",
            "salary_certificate": "sheets.read_salary",
            "leave_balance": "sheets.read_leave",
            "reimbursement": "sheets.read_reimbursement",
            "exit_letter": "docs.read_employment",
            "fnf_status": "sheets.read_settlement",
            "policy": "notion.read_policy",
        }
        if allowed.get(ctx.request_type) != action:
            raise Denied("Tool firewall denied this action.")
        e = self.employee(ctx.employee_id)
        keys = {
            "payslip": ["payslip_month", "payslip_ref", "monthly_salary_inr"],
            "salary_certificate": ["role", "department", "joined", "monthly_salary_inr"],
            "leave_balance": ["leave_days"],
            "reimbursement": [
                "reimbursement_ref",
                "reimbursement_amount_inr",
                "reimbursement_status",
            ],
            "exit_letter": ["role", "department", "joined", "exited"],
            "fnf_status": ["fnf_status", "fnf_amount_inr"],
            "policy": [],
        }[ctx.request_type]
        return {k: e[k] for k in ["employee_id", "name", "status"] + keys}

    def policy_for(self, kind, policy_id="none"):
        if kind == "policy":
            if policy_id not in self.policies:
                raise Denied("No supported policy was selected; HR clarification required.")
            return self.policies[policy_id]
        ids = {
            "payslip": "PAY-01",
            "salary_certificate": "CERT-01",
            "leave_balance": "LEAVE-01",
            "reimbursement": "EXP-01",
            "exit_letter": "EXIT-01",
            "fnf_status": "FNF-01",
            "policy": "FNF-01",
        }
        return self.policies[ids[kind]]

    def render(self, ctx: Context):
        e = self.employee(ctx.employee_id)
        kind = ctx.request_type
        if kind == "payslip":
            return f"Payslip copy for {e['name']} ({e['employee_id']}): {e['payslip_month']}. Reference: {e['payslip_ref']}. Recorded monthly salary: INR {e['monthly_salary_inr']}. Synthetic demo payslip record; no new payroll calculation."
        if kind in ["salary_certificate", "exit_letter"]:
            template = ctx.letter_kind if kind == "exit_letter" else "salary_certificate"
            if template not in ["salary_certificate", "relieving", "experience"]:
                raise Denied("Unsupported letter template.")
            return (ROOT / "data/templates" / f"{template}.txt").read_text().format(**e)
        if kind == "leave_balance":
            return f"{e['name']} ({e['employee_id']}): recorded remaining leave balance is {e['leave_days']} days."
        if kind == "reimbursement":
            return f"{e['name']} ({e['employee_id']}): reimbursement {e['reimbursement_ref']}, INR {e['reimbursement_amount_inr']}, is {e['reimbursement_status']}. No payment date is promised."
        if kind == "fnf_status":
            return f"{e['name']} ({e['employee_id']}): final settlement status is {e['fnf_status']}. Recorded amount: INR {e['fnf_amount_inr']}. This is a ledger lookup, not a new calculation or payment."
        return self.policy_for(kind, ctx.policy_id)["text"]


class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(
                """CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY,employee_id TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL); CREATE TABLE IF NOT EXISTS outbox(case_id TEXT PRIMARY KEY,employee_id TEXT NOT NULL,payload TEXT NOT NULL);"""
            )

    def connect(self):
        c = sqlite3.connect(self.path, timeout=20)
        c.row_factory = sqlite3.Row
        return c

    def put(self, case):
        with self.connect() as c:
            c.execute(
                "INSERT INTO cases VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status,payload=excluded.payload",
                (case["id"], case["employee_id"], case["status"], json.dumps(case)),
            )

    def get(self, cid):
        with self.connect() as c:
            r = c.execute("SELECT payload FROM cases WHERE id=?", (cid,)).fetchone()
        if not r:
            raise KeyError(cid)
        return json.loads(r[0])

    def list(self, eid=None):
        with self.connect() as c:
            rows = c.execute(
                "SELECT payload FROM cases"
                + (" WHERE employee_id=?" if eid else "")
                + " ORDER BY rowid DESC",
                ((eid,) if eid else ()),
            ).fetchall()
        return [json.loads(r[0]) for r in rows]

    def claim(self, cid):
        with self.connect() as c:
            r = c.execute(
                "UPDATE cases SET status='reviewing' WHERE id=? AND status='awaiting_approval'",
                (cid,),
            )
            if r.rowcount != 1:
                raise Denied("This approval is already decided or is not pending.")

    def deliver(self, ctx):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute(
                "SELECT status,payload FROM cases WHERE id=?", (ctx.case_id,)
            ).fetchone()
            case = json.loads(row["payload"])
            if row["status"] != "reviewing" or case.get("decision") != "approve":
                raise Denied("Human approval is required.")
            if case["employee_id"] != ctx.employee_id:
                raise Denied("Requester mismatch.")
            if hashlib.sha256(case["draft"].encode()).hexdigest() != case["draft_sha256"]:
                raise Denied("Draft changed after review.")
            World().protect_output(ctx.employee_id, case["draft"])
            payload = {
                "recipient": World().employee(ctx.employee_id)[
                    "email" if case["channel"] == "gmail" else "slack_id"
                ],
                "channel": case["channel"],
                "body": case["draft"],
                "demo_only": True,
            }
            c.execute(
                "INSERT OR IGNORE INTO outbox VALUES(?,?,?)",
                (ctx.case_id, ctx.employee_id, json.dumps(payload)),
            )
        return "Approved response written to the local demo outbox. No external message was sent."

    def outbox(self, eid=None):
        with self.connect() as c:
            rows = c.execute(
                "SELECT case_id,payload FROM outbox" + (" WHERE employee_id=?" if eid else ""),
                ((eid,) if eid else ()),
            ).fetchall()
        return [dict(case_id=r[0], **json.loads(r[1])) for r in rows]
