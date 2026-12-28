"""The web API. Agents ask for actions here, and a human approves or rejects."""
import json
import os
import secrets
from contextlib import asynccontextmanager
from datetime import timedelta, timezone
from pathlib import Path
from threading import Lock

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update

from gateway import demo
from gateway.database import Action, Session, create_tables, now
from gateway.private_data import hide_private_data
from gateway.rules import (
    ALLOW, ASK_HUMAN, BLOCK, LIMITS_PER_MINUTE, check, never, safe_copy,
)
from gateway.tools import run_tool

# Every agent has its own key, and the key decides its role. An agent can't
# just say "I am a finance agent". If a key is missing, the gateway won't start.
AGENTS = {
    os.environ["SUPPORT_AGENT_KEY"]: ("support-bot", "support"),
    os.environ["FINANCE_AGENT_KEY"]: ("finance-bot", "finance"),
}
# Only this key can approve, so an agent can't approve its own actions.
REVIEWER_KEY = os.environ["REVIEWER_KEY"]
if len({*AGENTS, REVIEWER_KEY, ""}) != 4:
    raise RuntimeError("The three keys must be set, and must all be different")

REPORT_FILE = Path(__file__).parent.parent / "evaluation" / "report.json"
NEXT_STATUS = {ALLOW: "running", ASK_HUMAN: "waiting", BLOCK: "blocked"}

# Only one request at a time may count and save, so that many requests sent
# together can't all slip under the rate limit.
counting = Lock()


@asynccontextmanager
async def lifespan(app):
    create_tables()
    yield


app = FastAPI(title="Safe Agent Gateway", lifespan=lifespan)
app.include_router(demo.router)


def key_matches(given, expected):
    return secrets.compare_digest(given.encode(), expected.encode())


def current_agent(x_api_key: str = Header("")):
    """Finds out which agent is calling: returns its name and role."""
    for key, agent in AGENTS.items():
        if key_matches(x_api_key, key):
            return agent
    raise HTTPException(401, "Wrong agent key")


def reviewer_only(x_api_key: str = Header("")):
    if not key_matches(x_api_key, REVIEWER_KEY):
        raise HTTPException(401, "Wrong reviewer key")


class ActionRequest(BaseModel):
    tool: str
    args: dict
    # The text the agent was reading, such as a customer's email.
    context: str = Field("", max_length=20000)


def to_json(action):
    created_at = action.created_at
    if created_at.tzinfo is None:  # SQLite forgets the time zone, we save UTC
        created_at = created_at.replace(tzinfo=timezone.utc)
    return {
        "id": action.id,
        "created_at": created_at.isoformat(),
        "agent": action.agent,
        "role": action.role,
        "tool": action.tool,
        "args": action.args,
        "context": action.context,
        "decision": action.decision,
        "score": action.score,
        "reason": action.reason,
        "status": action.status,
        "result": action.result,
    }


def too_many(session, agent, tool):
    """Has this agent used this tool too often in the last minute?"""
    if tool not in LIMITS_PER_MINUTE:
        return False
    recent = session.scalar(
        select(func.count())
        .select_from(Action)
        .where(
            Action.agent == agent,
            Action.tool == tool,
            Action.status != "blocked",
            Action.created_at > now() - timedelta(minutes=1),
        )
    )
    return recent >= LIMITS_PER_MINUTE[tool]


def run_and_save(session, action, args):
    try:
        action.result, _ = hide_private_data(run_tool(action.tool, args))
        action.status = "done"
    except Exception:
        action.result = "The tool had an error"
        action.status = "failed"
    session.commit()


@app.post("/actions")
def request_action(request: ActionRequest, agent=Depends(current_agent)):
    name, role = agent
    with Session() as session:
        # Save first, run later. If the history can't be saved, this part
        # raises an error and the tool never runs.
        action = Action(
            agent=name,
            role=role,
            tool=request.tool,
            args=safe_copy(request.tool, request.args),
            context=hide_private_data(request.context)[0],
            decision=BLOCK,
            score=100,
            reason="The check has not finished",
            status="checking",
        )
        with counting:
            limited = too_many(session, name, request.tool)
            if limited:
                action.status = "blocked"
            session.add(action)
            session.commit()

        if limited:
            verdict = never("Too many of these actions in one minute")
        else:
            verdict = check(role, request.tool, request.args, request.context)

        action.decision = verdict.decision
        action.score = verdict.score
        action.reason = verdict.reason
        action.status = NEXT_STATUS[verdict.decision]
        session.commit()

        if verdict.decision == ALLOW:
            run_and_save(session, action, verdict.args)
        return to_json(action)


@app.get("/actions/{action_id}")
def get_action(action_id: int, agent=Depends(current_agent)):
    """An agent calls this to see whether a human has answered yet."""
    with Session() as session:
        action = session.get(Action, action_id)
        if action is None or action.agent != agent[0]:
            raise HTTPException(404, "You have no such action")
        return to_json(action)


@app.get("/actions", dependencies=[Depends(reviewer_only)])
def list_actions(status: str = "", limit: int = 100):
    """The history, newest first."""
    query = select(Action).order_by(Action.id.desc()).limit(limit)
    if status:
        query = query.where(Action.status == status)
    with Session() as session:
        return [to_json(action) for action in session.scalars(query)]


@app.get("/report", dependencies=[Depends(reviewer_only)])
def get_report():
    """The last test report, made by evaluation/run_report.py."""
    if not REPORT_FILE.exists():
        raise HTTPException(404, "No test report yet")
    return json.loads(REPORT_FILE.read_text(encoding="utf-8"))


def answer(session, action_id, new_status):
    """Changes a waiting action, and only a waiting one. The database does the
    check and the change in one step, so two quick clicks can't run it twice."""
    changed = session.execute(
        update(Action)
        .where(Action.id == action_id, Action.status == "waiting")
        .values(status=new_status)
    )
    session.commit()
    if changed.rowcount == 0:
        raise HTTPException(409, "This action is not waiting for approval")
    return session.get(Action, action_id)


@app.post("/actions/{action_id}/approve", dependencies=[Depends(reviewer_only)])
def approve(action_id: int):
    with Session() as session:
        action = answer(session, action_id, "running")
        # Runs exactly the saved details that the reviewer saw on the page.
        run_and_save(session, action, action.args)
        return to_json(action)


@app.post("/actions/{action_id}/reject", dependencies=[Depends(reviewer_only)])
def reject(action_id: int):
    with Session() as session:
        return to_json(answer(session, action_id, "rejected"))
