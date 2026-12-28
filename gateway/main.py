"""The web API. Agents ask for actions here, and a human approves or rejects."""
import os
import secrets
from contextlib import asynccontextmanager
from datetime import timezone

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update

from gateway.database import Action, Base, Session, engine
from gateway.rules import ALLOW, ASK_HUMAN, BLOCK, check
from gateway.tools import run_tool

# Two different keys, so an agent can't approve its own actions.
# If one is missing, the gateway refuses to start.
AGENT_KEY = os.environ["AGENT_KEY"]
REVIEWER_KEY = os.environ["REVIEWER_KEY"]
if not AGENT_KEY or not REVIEWER_KEY or AGENT_KEY == REVIEWER_KEY:
    raise RuntimeError("AGENT_KEY and REVIEWER_KEY must be set and different")

FIRST_STATUS = {ALLOW: "running", ASK_HUMAN: "waiting", BLOCK: "blocked"}


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Safe Agent Gateway", lifespan=lifespan)


def key_matches(given, expected):
    return secrets.compare_digest(given.encode(), expected.encode())


def agent_only(x_api_key: str = Header("")):
    if not key_matches(x_api_key, AGENT_KEY):
        raise HTTPException(401, "Wrong agent key")


def reviewer_only(x_api_key: str = Header("")):
    if not key_matches(x_api_key, REVIEWER_KEY):
        raise HTTPException(401, "Wrong reviewer key")


class ActionRequest(BaseModel):
    agent: str
    tool: str
    args: dict


def to_json(action):
    created_at = action.created_at
    if created_at.tzinfo is None:  # SQLite forgets the time zone, we save UTC
        created_at = created_at.replace(tzinfo=timezone.utc)
    return {
        "id": action.id,
        "created_at": created_at.isoformat(),
        "agent": action.agent,
        "tool": action.tool,
        "args": action.args,
        "decision": action.decision,
        "reason": action.reason,
        "status": action.status,
        "result": action.result,
    }


def run_and_save(session, action):
    try:
        action.result = run_tool(action.tool, action.args)
        action.status = "done"
    except Exception:
        action.result = "The tool had an error"
        action.status = "failed"
    session.commit()


@app.post("/actions", dependencies=[Depends(agent_only)])
def request_action(request: ActionRequest):
    decision, reason = check(request.tool, request.args)

    with Session() as session:
        action = Action(
            agent=request.agent,
            tool=request.tool,
            args=request.args,
            decision=decision,
            reason=reason,
            status=FIRST_STATUS[decision],
        )
        # Save first, run second. If the history can't be saved, this line
        # raises an error and the tool never runs.
        session.add(action)
        session.commit()

        if decision == ALLOW:
            run_and_save(session, action)
        return to_json(action)


@app.get("/actions/{action_id}", dependencies=[Depends(agent_only)])
def get_action(action_id: int):
    """An agent calls this to see whether a human has answered yet."""
    with Session() as session:
        action = session.get(Action, action_id)
        if action is None:
            raise HTTPException(404, "No such action")
        return to_json(action)


@app.get("/actions", dependencies=[Depends(reviewer_only)])
def list_actions(status: str = "", limit: int = 100):
    """The history, newest first."""
    query = select(Action).order_by(Action.id.desc()).limit(limit)
    if status:
        query = query.where(Action.status == status)
    with Session() as session:
        return [to_json(action) for action in session.scalars(query)]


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
        # Runs the saved details, so the agent can't change them after approval.
        run_and_save(session, action)
        return to_json(action)


@app.post("/actions/{action_id}/reject", dependencies=[Depends(reviewer_only)])
def reject(action_id: int):
    with Session() as session:
        return to_json(answer(session, action_id, "rejected"))
