"""The parts of the web API that only a human reviewer may use."""
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from gateway import settings, simulator
from gateway.auth import reviewer_only
from gateway.database import Change, Session, utc_text
from gateway.rules import Rules

REPORT_FILE = Path(__file__).parent.parent / "evaluation" / "report.json"

router = APIRouter(dependencies=[Depends(reviewer_only)])


class StopRequest(BaseModel):
    stopped: bool


@router.get("/settings")
def get_settings():
    with Session() as session:
        changes = session.scalars(select(Change).order_by(Change.id.desc()).limit(20))
        return {
            "stopped": settings.is_stopped(session),
            "rules": settings.get_rules(session).model_dump(),
            "changes": [{"id": c.id, "at": utc_text(c.created_at), "text": c.text} for c in changes],
        }


@router.put("/settings/rules")
def change_rules(rules: Rules):
    with Session() as session:
        settings.save_rules(session, rules)
    return get_settings()


@router.put("/settings/stopped")
def change_stopped(request: StopRequest):
    with Session() as session:
        settings.set_stopped(session, request.stopped)
    return get_settings()


@router.get("/simulator")
def get_simulator():
    return simulator.list_tests()


@router.post("/simulator/{number}")
def run_simulator(number: int):
    if not 0 <= number < len(simulator.TESTS):
        raise HTTPException(404, "No such test")
    with Session() as session:
        rules = settings.get_rules(session)
    return simulator.run_test(number, rules)


@router.get("/report")
def get_report():
    """The last test report, made by evaluation/run_report.py."""
    if not REPORT_FILE.exists():
        raise HTTPException(404, "No test report yet")
    return json.loads(REPORT_FILE.read_text(encoding="utf-8"))
