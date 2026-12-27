"""Read models for the isolated CLI worker. No HTTP release authority."""

from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from pydantic import AwareDatetime, Field

from autoheal.backend.registry import Digest, Record
from autoheal.backend.service import Fault, Service, lookup

Report = dict[str, Any]


class Bounds(Record):
    start: AwareDatetime
    end: AwareDatetime
    at: AwareDatetime
    limit: int = Field(default=512, ge=1, le=512)


def routes(read: APIRouter, write: APIRouter, s: Service) -> None:
    def get(kind: str) -> list[Report]:
        from autoheal.backend.store import records

        with s.store.transaction() as rows:
            return records(rows, kind)

    def latest() -> Report:
        data = get("evaluation")
        if not data:
            raise Fault(404, "no_evaluation")
        return data[-1]

    @read.get("/monitoring/summary")
    @read.get("/monitoring/features")
    @read.get("/monitoring/predictions")
    @read.get("/monitoring/performance")
    @read.get("/monitoring/quality")
    def section(req: Request) -> Report:
        result = latest()
        key = req.scope["route"].path.rsplit("/", 1)[-1]
        if key == "summary":
            return result
        if key == "performance":
            return {k: result[k] for k in ("reference", "current")}
        return dict(
            evidence=result[key],
            window=result["current"],
            reference_id=result["reference"]["window_id"],
        )

    @read.get("/monitoring/history")
    @read.get("/recovery/history")
    @read.get("/recovery/candidates")
    @read.get("/incidents")
    def history(
        req: Request,
        cursor: Annotated[int, Query(ge=0, le=4096)] = 0,
        limit: Annotated[int, Query(ge=1, le=20)] = 10,
    ) -> Report:
        path = req.scope["route"].path
        data = get(
            "evaluation"
            if "/monitoring/" in path
            else "candidate"
            if path.endswith("candidates")
            else "transition"
        )
        if path.endswith("/incidents"):
            data = list({e["incident_id"]: e for e in data}.values())
        return dict(
            records=data[cursor : cursor + limit],
            next_cursor=cursor + limit if cursor + limit < len(data) else None,
        )

    @read.get("/incidents/{incident_id}")
    @read.get("/incidents/{incident_id}/timeline")
    def incident(incident_id: Digest) -> Report:
        events = [e for e in get("transition") if e["incident_id"] == incident_id]
        if not events:
            raise Fault(404, "not_found")
        return dict(
            current=events[-1],
            timeline=events,
            investigations=[
                e["investigation_id"] for e in get("evaluation") if e["incident_id"] == incident_id
            ],
        )

    @read.get("/recovery/status")
    def status() -> Report:
        events = get("transition")
        runs = get("simulation")
        with s.store.transaction() as rows:
            active = s.bundle(rows)[0].model_id if s.store.demo else None
        return dict(
            active_model=active,
            demo=s.store.demo,
            latest=events[-1] if events else None,
            simulation=runs[-1] if runs else None,
        )

    @read.get("/recovery/candidates/{candidate_id}")
    def candidate(candidate_id: Digest) -> Report:
        return lookup({e["candidate_id"]: e for e in get("candidate")}, candidate_id)

    @read.get("/simulations/{simulation_id}")
    def simulation(simulation_id: Digest) -> Report:
        return lookup({e["simulation_id"]: e for e in get("simulation")}, simulation_id)

    @write.post("/monitoring/evaluate")
    def evaluate(body: Bounds) -> Report:
        from .engine import assess
        from .stats import Policy
        from .windows import window

        if not s.store.demo:
            raise Fault(403, "demo_only")
        refs = get("reference")
        if not refs:
            raise Fault(409, "reference_required")
        if not body.start < body.end <= body.at <= s.clock():
            raise Fault(422, "window_bounds")
        try:
            current = window(
                s,
                Policy.model_validate(refs[0]["meta"]["policy"]),
                body.start,
                body.end,
                body.at,
                body.limit,
            )
        except ValueError as exc:
            raise Fault(409, "incompatible_window") from exc
        return assess(s, current)
