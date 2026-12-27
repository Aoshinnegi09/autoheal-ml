"""Read-only dashboard projections, reconstructed at a synthetic clock cutoff."""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from pydantic import AwareDatetime

from autoheal.backend.registry import Digest, Record
from autoheal.backend.service import Fault, Service, lookup
from autoheal.backend.store import Observation, records
from autoheal.contracts import utc

Report = dict[str, Any]


class Page(Record):
    records: list[Report]
    next_cursor: int | None


class Replay(Record):
    incident_id: Digest
    cutoff: AwareDatetime
    events: list[Report]
    routing: Report | None
    cohorts: list[Report]


def replay(s: Service, incident: str, at: datetime) -> Replay:
    at = utc(at)
    if at > s.clock():
        raise Fault(422, "future_cutoff")
    with s.store.transaction() as rows:
        events = []
        cohorts = []
        route = None
        seen = False
        for entry in rows:
            x = entry.payload
            if not isinstance(x, Observation):
                continue
            data = x.data
            if x.kind == "exposures":
                if not route or data["release_id"] != route["release_id"]:
                    continue
                batch = [
                    r for r in data["observations"] if datetime.fromisoformat(r["predicted"]) <= at
                ]
                if batch:
                    known = [
                        r
                        for r in batch
                        if r["target"] is not None and datetime.fromisoformat(r["eligible"]) <= at
                    ]
                    cohorts.append(
                        dict(
                            revision=data["revision"],
                            predictions=len(batch),
                            mature=len(known),
                            pending=len(batch) - len(known),
                            positives=sum(r["target"] for r in known),
                            child=sum(r["child"] for r in batch),
                            mean_score=sum(r["score"] for r in batch) / len(batch),
                        )
                    )
                continue
            if entry.recorded > at or data.get("incident_id") != incident:
                continue
            if x.kind == "transition":
                seen = True
            if x.kind == "release":
                route = data
            if x.kind in ("evaluation", "candidate", "transition", "release"):
                events.append(
                    dict(event_id=x.key, at=entry.recorded.isoformat(), kind=x.kind, evidence=data)
                )
    if not seen:
        raise Fault(404, "unknown_incident")
    return Replay(incident_id=incident, cutoff=at, events=events, routing=route, cohorts=cohorts)


def install(read: APIRouter, s: Service) -> None:
    def fetch(kind: str = "release") -> list[Report]:
        with s.store.transaction() as rows:
            return records(rows, kind)

    def latest() -> Report:
        data = fetch()
        if not data:
            raise Fault(404, "no_release")
        return data[-1]

    @read.get("/releases")
    @read.get("/releases/history")
    @read.get("/rollback/history")
    @read.get("/deployment/shadow")
    @read.get("/deployment/canary")
    @read.get("/simulations")
    def listing(
        req: Request,
        cursor: Annotated[int, Query(ge=0, le=4096)] = 0,
        limit: Annotated[int, Query(ge=1, le=20)] = 10,
    ) -> Page:
        path = req.scope["route"].path
        data = fetch("simulation" if path.endswith("/simulations") else "release")
        if path.endswith("/releases"):
            data = list({r["release_id"]: r for r in data}.values())
        elif "/deployment/" in path:
            stage = path.split("/")[-1].upper()
            data = [r for r in data if r.get("evidence", {}).get("stage") == stage]
        elif "/rollback/" in path:
            data = [
                r
                for r in data
                if r["state"]
                in (
                    "ROLLBACK_PENDING",
                    "ROLLED_BACK",
                    "ROLLBACK_VERIFIED",
                    "MANUAL_INTERVENTION",
                    "UNRESOLVED",
                )
            ]
        return Page(
            records=data[cursor : cursor + limit],
            next_cursor=cursor + limit if cursor + limit < len(data) else None,
        )

    @read.get("/releases/current")
    @read.get("/deployment/routing")
    @read.get("/deployment/summary")
    @read.get("/rollback/status")
    def status() -> Report:
        return latest()

    @read.get("/releases/{release_id}")
    def detail(release_id: Digest) -> Report:
        return lookup({r["release_id"]: r for r in fetch()}, release_id)

    @read.get("/releases/{release_id}/timeline")
    def timeline(release_id: Digest) -> list[Report]:
        detail(release_id)
        return [r for r in fetch() if r["release_id"] == release_id]

    @read.get("/recovery/replay/{incident_id}")
    def reconstruct(incident_id: Digest, at: AwareDatetime | None = None) -> Replay:
        return replay(s, incident_id, at or s.clock())

    @read.get("/simulations/{simulation_id}/results")
    def results(simulation_id: Digest) -> Report:
        return lookup({r["simulation_id"]: r for r in fetch("simulation")}, simulation_id)

    @read.get("/comparisons/strategies")
    def strategies() -> Report:
        data = fetch("strategy")
        if not data:
            raise Fault(404, "no_comparison")
        return data[-1]
