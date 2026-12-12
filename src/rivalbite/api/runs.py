"""Start a Run, poll its progress, read its Action Brief."""
from __future__ import annotations

import psycopg
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from rivalbite.api.deps import current_owner_id, get_db, get_run_context
from rivalbite.api.setup import load_business
from rivalbite.models import ActionBrief, CompetitorProgress, RunOut
from rivalbite.runs.orchestrator import MIN_COMPETITORS, RunContext, execute_run

router = APIRouter()
_RUN = "r.id, r.business_id, r.status, r.started_at, r.finished_at, r.credits_used, r.message"


def _run_out(conn: psycopg.Connection, row) -> RunOut:
    progress = conn.execute(
        "SELECT p.competitor_name, p.status, p.error FROM run_progress p "
        "LEFT JOIN competitors c ON c.business_id = %s AND c.name = p.competitor_name "
        "WHERE p.run_id = %s ORDER BY coalesce(c.id, 0), p.competitor_name", (row[1], row[0]),
    ).fetchall()
    return RunOut(id=row[0], business_id=row[1], status=row[2], started_at=row[3], finished_at=row[4],
                  credits_used=row[5], message=row[6],
                  progress=[CompetitorProgress(name=p[0], status=p[1], error=p[2]) for p in progress])


def _owned_run(conn: psycopg.Connection, owner_id: int, run_id: int):
    row = conn.execute(f"SELECT {_RUN} FROM runs r JOIN businesses b ON b.id = r.business_id "
                       "WHERE r.id = %s AND b.owner_id = %s", (run_id, owner_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Run not found")
    return row


@router.post("/businesses/{business_id}/runs", response_model=RunOut, status_code=202)
def start_run(
    business_id: int, background: BackgroundTasks,
    owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db),
    ctx: RunContext = Depends(get_run_context),
):
    load_business(conn, owner_id, business_id)
    competitors = conn.execute("SELECT name FROM competitors WHERE business_id = %s AND included ORDER BY id",
                               (business_id,)).fetchall()
    if len(competitors) < MIN_COMPETITORS:
        raise HTTPException(409, f"Add at least {MIN_COMPETITORS} competitors before starting a run.")
    if conn.execute("SELECT 1 FROM runs WHERE business_id = %s AND status IN ('queued', 'running')", (business_id,)).fetchone():
        raise HTTPException(409, "A run is already in progress for this business.")
    with conn.transaction():
        run_id = conn.execute("INSERT INTO runs (business_id, status) VALUES (%s, 'queued') RETURNING id",
                              (business_id,)).fetchone()[0]
        for (name,) in competitors:
            conn.execute("INSERT INTO run_progress (run_id, competitor_name) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                         (run_id, name))
    out = _run_out(conn, _owned_run(conn, owner_id, run_id))
    background.add_task(execute_run, ctx, run_id)
    return out


@router.get("/businesses/{business_id}/runs", response_model=list[RunOut])
def list_runs(business_id: int, owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    load_business(conn, owner_id, business_id)
    rows = conn.execute(f"SELECT {_RUN} FROM runs r WHERE r.business_id = %s ORDER BY r.id DESC", (business_id,)).fetchall()
    return [_run_out(conn, r) for r in rows]


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: int, owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    return _run_out(conn, _owned_run(conn, owner_id, run_id))


@router.get("/runs/{run_id}/brief", response_model=ActionBrief)
def get_brief(run_id: int, owner_id: int = Depends(current_owner_id), conn: psycopg.Connection = Depends(get_db)):
    row = _owned_run(conn, owner_id, run_id)
    if row[2] in {"insufficient_data", "failed"}:
        raise HTTPException(409, row[6] or "Not enough data to produce an Action Brief.")
    stored = conn.execute("SELECT brief FROM action_briefs WHERE run_id = %s", (run_id,)).fetchone()
    if row[2] != "completed" or stored is None:
        raise HTTPException(404, "The Action Brief is not ready yet.")
    return ActionBrief.model_validate(stored[0])
