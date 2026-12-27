"""Operator-selected, single-workspace synthetic demo. No automatic provisioning."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta

from fastapi import FastAPI

from autoheal.core.config import Settings
from autoheal.core.reproducibility import stable_id
from autoheal.db import database, sessions
from autoheal.monitoring.recovery import admit
from autoheal.release.controller import TRANSITIONS, valid

from .http import Grant, create_app
from .registry import Run, Version, load
from .service import Fault, Service, items, now
from .store import Decision, Entry, Feedback, Memory, PostgresDemo, Workspace, records


def checkpoint(source: Service) -> list[Entry]:
    """Capture a complete synthetic journal, never the grant or a Python object."""
    if not isinstance(source.store, Memory) or not source.store.demo:
        raise ValueError("synthetic source required")
    with source.store.transaction() as rows:
        sims = records(rows, "simulation")
        selected = next(
            (v.model_id for v in items(rows, Version) if source.selected(v.model_id, rows)), None
        )
        marker = Workspace(
            format="demo-v1",
            selected=selected,
            scenario=sims[-1]["scenario"] if sims else None,
            maturity_seconds=int(source.maturity.total_seconds()),
        )
        first = Entry(
            actor=stable_id("demo-bootstrap"),
            correlation="initialize",
            recorded=now(),
            payload=marker,
        )
        return [first, *rows]


def validate(service: Service, rows: list[Entry]) -> Workspace:
    if not rows or not isinstance(rows[0].payload, Workspace) or len(items(rows, Workspace)) != 1:
        raise ValueError("missing workspace")
    header = rows[0].payload
    sims = records(rows, "simulation")
    if (sims[-1]["scenario"] if sims else None) != header.scenario:
        raise ValueError("scenario mismatch")
    runs = {r.run_id: r for r in items(rows, Run)}
    versions = items(rows, Version)
    if len(runs) != len(items(rows, Run)) or len(versions) != len({v.model_id for v in versions}):
        raise ValueError("duplicate registry identity")
    known = set()
    for index, v in enumerate(versions, 1):
        if (
            not v.demo
            or v.version != index
            or any(k and k not in known for k in (v.parent, v.rollback_to))
        ):
            raise ValueError("model lineage")
        load(service.artifact(rows, v), v, runs[v.run_id])
        known.add(v.model_id)
    by_model = {v.model_id: v for v in versions}
    predictions = {}
    events = set()
    revisions = set()
    for row in rows:
        d = row.payload
        if isinstance(d, Decision):
            v = by_model[d.result.model_id]
            if (
                d.tx.event_id in events
                or d.result.prediction_id in predictions
                or not d.result.demo
                or d.result.version != v.version
                or d.result.threshold != v.threshold
                or (d.result.risk == "flag") != (d.result.score >= v.threshold)
                or d.fingerprint != stable_id(d.tx.model_dump(mode="json"))
            ):
                raise ValueError("decision lineage")
            events.add(d.tx.event_id)
            predictions[d.result.prediction_id] = d.tx
        if isinstance(d, Feedback):
            ref = (d.prediction_id, d.outcome.revision)
            if (
                ref in revisions
                or d.prediction_id not in predictions
                or predictions[d.prediction_id].event_id != d.outcome.event_id
            ):
                raise ValueError("feedback lineage")
            d.outcome.visible(predictions[d.prediction_id], row.recorded)
            if d.outcome.available_at > row.recorded:
                raise ValueError("future feedback")
            revisions.add(ref)
    routes = records(rows, "release")
    if routes:
        first = routes[0]
        for i, r in enumerate(routes):
            if (
                r["revision"] != i + 1
                or r["event_id"] != stable_id([first["release_id"], i + 1])
                or any(
                    r[k] != first[k]
                    for k in ("release_id", "previous", "model_id", "incumbent", "candidate")
                )
                or (i == 0 and r["state"] != "SHADOW")
                or (
                    i
                    and (
                        r["state"] not in TRANSITIONS.get(routes[i - 1]["state"], set())
                        or r["at"] < routes[i - 1]["at"]
                    )
                )
            ):
                raise ValueError("release history")
        last = routes[-1]
        if (
            not header.scenario
            or not sims
            or sims[-1]["state"] != last["state"]
            or last["active"] != header.selected
            or not valid(service, rows, last["incumbent"])
            or not valid(service, rows, last["candidate"])
        ):
            raise ValueError("release identity")
        if last["state"] == "ROLLBACK_VERIFIED" and (
            last["active"] != last["previous"] or last["evidence"].get("passed") is not True
        ):
            raise ValueError("unverified rollback")
    elif header.selected is None:
        raise ValueError("no selection")
    return header


def reopen(store: PostgresDemo, *, initialize: Service | None = None) -> tuple[Service, Workspace]:
    """Initialization is explicit and atomic. Reopening never seeds missing rows."""
    service = Service(store)
    seed = checkpoint(initialize) if initialize is not None else None
    with store.transaction(seed is not None) as rows:
        if seed is not None:
            if rows:
                raise Fault(409, "workspace_exists")
            rows.extend(seed)
        header = validate(service, rows)
        if not records(rows, "release") and header.selected:
            service.restore_selection(rows, header.selected)
        marker = rows[0]
    store.pinned = marker
    service.maturity = timedelta(seconds=header.maturity_seconds)
    return service, header


@contextmanager
def postgres_demo(
    settings: Settings,
    grants: dict[str, Grant],
    *,
    windows_ram_mib: int,
    windows_disk_mib: int,
    ingestion_run: str | None = None,
    initialize: Service | None = None,
) -> Iterator[FastAPI]:
    """Only for a separately approved operator with an injected in-memory secret."""
    admit(windows_ram_mib, windows_disk_mib)
    if (
        (
            settings.environment,
            settings.mode,
            settings.db_host,
            settings.db_port,
            settings.db_name,
            settings.db_user,
        )
        != ("local", "manual-approval", "127.0.0.1", 55432, "autoheal", "autoheal")
        or any(k.startswith("PG") for k in os.environ)
        or settings.db_pool_size > 2
    ):
        raise PermissionError("unsafe target")
    with database(settings) as engine:
        store = PostgresDemo(sessions(engine), "autoheal", 16384, ingestion_run=ingestion_run)
        service, header = reopen(store, initialize=initialize)
        if header.scenario:
            grants = {
                key: g.model_copy(update={"scopes": g.scopes & {"read"}})
                for key, g in grants.items()
            }
        yield create_app(service, grants=grants)


def fingerprint(service: Service) -> dict[str, object]:
    """Compare non-secret ordered state after a clean shutdown."""
    with service.store.transaction() as rows:
        header = validate(service, rows)
        decisions = items(rows, Decision)
        feedback = items(rows, Feedback)
        releases = records(rows, "release")
        return dict(
            entries=len(rows),
            digest=stable_id([r.model_dump(mode="json") for r in rows]),
            selected=header.selected,
            models=[v.model_id for v in items(rows, Version)],
            thresholds=[v.threshold for v in items(rows, Version)],
            predictions=len(decisions),
            prediction_digest=stable_id([d.result.model_dump(mode="json") for d in decisions]),
            feedback=len(feedback),
            revisions=[f.outcome.revision for f in feedback],
            releases=len(releases),
            state=releases[-1]["state"] if releases else None,
            incidents=stable_id(records(rows, "transition")),
        )
