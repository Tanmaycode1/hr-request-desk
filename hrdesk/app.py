import os
import secrets
import time
from functools import lru_cache

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .domain import ROOT, Denied, World
from .engine import Desk

app = FastAPI(title="HR Request Desk · standalone synthetic demo")
auth = HTTPBearer()


@lru_cache
def desk():
    return Desk()


def secret():
    v = os.getenv("SESSION_SECRET")
    if not v:
        raise RuntimeError("SESSION_SECRET must be configured.")
    return v


class Login(BaseModel):
    identity: str
    password: str


class Request(BaseModel):
    body: str = Field(min_length=3, max_length=6000)
    channel: str = "gmail"


class Decision(BaseModel):
    decision: str


def principal(credentials: HTTPAuthorizationCredentials = Depends(auth)):
    try:
        return jwt.decode(
            credentials.credentials,
            secret(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "role"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired demo session.") from None


def visible(case, user):
    if user["role"] != "hr" and case["employee_id"] != user["sub"]:
        raise HTTPException(404, "Request not found.") from None
    # Requesters never receive HR-only summaries, unpublished drafts or persisted model state.
    fields = ["id", "employee_id", "body", "channel", "status", "request_type", "error"]
    if user["role"] == "hr":
        fields += ["draft", "draft_sha256", "summary", "events", "reviewer", "decision"]
    return {k: case[k] for k in fields if k in case}


@app.get("/")
def home():
    return FileResponse(ROOT / "hrdesk/static/index.html")


@app.get("/health")
def health():
    return {"status": "ok", "mode": "synthetic-local-demo"}


@app.get("/api/demo-identities")
def identities():
    return [
        {"employee_id": e["employee_id"], "name": e["name"], "status": e["status"]}
        for e in World().directory
    ]


@app.post("/api/login")
def login(data: Login):
    role = "hr" if data.identity == "hr-admin" else "employee"
    expected = os.getenv("HR_ADMIN_PASSWORD", "") if role == "hr" else "demo-employee"
    if not expected or not secrets.compare_digest(data.password, expected):
        raise HTTPException(401, "Incorrect demo password.")
    if role == "employee":
        try:
            World().employee(data.identity)
        except Denied:
            raise HTTPException(401, "Unknown employee.") from None
    return {
        "token": jwt.encode(
            {"sub": data.identity, "role": role, "exp": int(time.time()) + 7200},
            secret(),
            algorithm="HS256",
        ),
        "role": role,
        "identity": data.identity,
    }


@app.get("/api/cases")
def cases(user=Depends(principal)):
    return [
        visible(c, user) for c in desk().store.list(None if user["role"] == "hr" else user["sub"])
    ]


@app.get("/api/cases/{cid}")
def case(cid: str, user=Depends(principal)):
    try:
        return visible(desk().store.get(cid), user)
    except KeyError:
        raise HTTPException(404, "Request not found.") from None


@app.post("/api/cases")
async def submit(data: Request, user=Depends(principal)):
    if user["role"] != "employee":
        raise HTTPException(403, "Submit as a verified employee.")
    if data.channel not in ["gmail", "slack"]:
        raise HTTPException(400, "Choose gmail or slack.")
    return visible(await desk().submit(user["sub"], data.body, data.channel), user)


@app.post("/api/cases/{cid}/decision")
async def decide(cid: str, data: Decision, user=Depends(principal)):
    if user["role"] != "hr":
        raise HTTPException(403, "HR approval required.")
    try:
        return visible(await desk().decide(cid, data.decision, user["sub"]), user)
    except KeyError:
        raise HTTPException(404, "Request not found.") from None
    except Denied as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.get("/api/outbox")
def outbox(user=Depends(principal)):
    return desk().store.outbox(None if user["role"] == "hr" else user["sub"])
