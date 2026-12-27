"""Local, single-workspace FastAPI adapter. Access grants are injected by the operator."""

import asyncio
import hmac
import json
import logging
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from hashlib import sha256
from time import monotonic
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AwareDatetime, Field
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from autoheal.contracts import Transaction
from autoheal.core.reproducibility import stable_id

from .registry import Digest, Name, Record, Run, Version
from .service import Fault, Service, items, lookup, now
from .store import Change, Decision, Entry, Feedback, Memory, PostgresDemo, Prediction


class Grant(Record):
    subject: Name
    expires: AwareDatetime
    scopes: frozenset[Literal["read", "predict", "feedback", "monitor"]]


class Error(Record):
    code: str
    correlation_id: str


def error(request: Request, status: int, code: str) -> JSONResponse:
    return JSONResponse(Error(code=code, correlation_id=request.state.cid).model_dump(), status)


def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate key")
    return fields


def invalid_constant(value: str) -> None:
    raise ValueError("invalid number")


class Guard:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.busy = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        req = Request(scope, receive)
        cid = req.state.cid = uuid4().hex
        status = 500
        started = False

        async def emit(message: Message) -> None:
            nonlocal started, status
            if message["type"] == "http.response.start":
                started = True
                status = message["status"]
                message["headers"].extend(
                    [
                        (b"x-request-id", cid.encode()),
                        (b"cache-control", b"no-store"),
                        (b"x-content-type-options", b"nosniff"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"),
                        (b"x-frame-options", b"DENY"),
                    ]
                )
                if status == 429:
                    message["headers"].append(
                        (b"retry-after", str(getattr(req.state, "retry", 1)).encode())
                    )
                if status == 401:
                    message["headers"].append((b"www-authenticate", b"Bearer"))
            await send(message)

        if self.busy:
            await error(req, 429, "busy")(scope, receive, emit)
            return
        self.busy = True
        try:
            async with asyncio.timeout(5):
                if req.method == "POST" and (
                    len(req.headers.getlist("content-type")) != 1
                    or "content-encoding" in req.headers
                    or req.headers.get("content-type", "").split(";")[0].lower()
                    != "application/json"
                ):
                    raise Fault(415, "json_required")
                body = bytearray()
                async for part in req.stream():
                    if len(body) + len(part) > 65536:
                        raise Fault(413, "body_limit")
                    body.extend(part)

                if body and req.method == "POST":
                    try:
                        json.loads(
                            body.decode("utf-8"),
                            object_pairs_hook=unique_fields,
                            parse_constant=invalid_constant,
                        )
                    except (ValueError, RecursionError):
                        raise Fault(422, "invalid_input") from None

                async def replay() -> Message:
                    return {"type": "http.request", "body": bytes(body), "more_body": False}

                await self.app(scope, replay, emit)
        except Exception as exc:
            if started:
                raise
            failure = exc if isinstance(exc, Fault) else Fault(503, "unavailable")
            await error(req, failure.status, failure.code)(scope, receive, emit)
        finally:
            self.busy = False
            logging.getLogger("autoheal.api").info(
                json.dumps(
                    dict(
                        correlation_id=cid,
                        status=status,
                        method=req.method if req.method in {"GET", "POST"} else "other",
                        at=now().isoformat(),
                        route=getattr(scope.get("route"), "path", "unmatched"),
                        actor=getattr(req.state, "principal", None),
                        event=getattr(req.state, "event", "request"),
                    )
                )
            )


class Batch(Record):
    transactions: list[Transaction] = Field(min_length=1, max_length=32)


class Health(Record):
    status: Literal["live", "ready"]
    demo: bool


class Page(Record):
    records: list[dict[str, Any]]
    next_cursor: int | None


class ModelInfo(Record):
    model_id: Digest
    metadata: Version
    run: Run
    lifecycle: Change
    demo_selected: bool


class Summary(Record):
    total: int
    pending: int
    immature: int
    mature: int
    metrics: dict[str, Any] | None


def page(data: list[dict[str, Any]], cursor: int, limit: int) -> Page:
    end = cursor + limit
    return Page(records=data[cursor:end], next_cursor=end if end < len(data) else None)


def inventory(rows: list[Entry], service: Service) -> dict[str, ModelInfo]:
    changes = {x.model_id: x for x in items(rows, Change)}
    runs = {r.run_id: r for r in items(rows, Run)}
    return {
        v.model_id: ModelInfo(
            model_id=v.model_id,
            metadata=v,
            run=runs[v.run_id],
            lifecycle=changes[v.model_id],
            demo_selected=service.selected(v.model_id, rows),
        )
        for v in items(rows, Version)
    }


def create_app(
    service: Service | None = None,
    *,
    grants: dict[str, Grant] | None = None,
    origin: str | None = None,
) -> FastAPI:
    svc = service or Service(Memory())
    tokens = grants if grants is not None else {}
    rates: dict[tuple[str, str], int] = {}
    window = -1

    def charge(req: Request, key: tuple[str, str], limit: int) -> None:
        nonlocal window
        second = int(monotonic())
        if second // 60 != window:
            rates.clear()
            window = second // 60
        count = rates.get(key, 0)
        if count >= limit or (not count and len(rates) >= 1024):
            req.state.retry = 60 - second % 60
            req.state.event = "rate_limit"
            raise Fault(429, "rate_limit")
        rates[key] = count + 1

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            rates.clear()

    app = FastAPI(
        title="AutoHeal ML",
        version="1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        responses={s: {"model": Error} for s in (401, 403, 404, 409, 413, 415, 422, 429, 503)},
    )
    app.add_middleware(Guard)
    if origin:
        if origin not in ("http://127.0.0.1:5173", "http://localhost:5173"):
            raise ValueError("disallowed origin")
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[origin],
            allow_headers=["Authorization", "Content-Type"],
            allow_methods=["GET", "POST"],
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(req: Request, exc: RequestValidationError) -> JSONResponse:
        return error(req, 422, "invalid_input")

    @app.exception_handler(HTTPException)
    async def http_error(req: Request, exc: HTTPException) -> JSONResponse:
        return error(req, exc.status_code, "http_error")

    bearer = HTTPBearer(auto_error=False)

    def require(scope: str) -> Callable[..., Any]:
        async def check(
            req: Request,
            credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
        ) -> None:
            grant = None
            headers = req.headers.getlist("authorization")
            if (
                credential
                and len(headers) == 1
                and re.fullmatch(r"(?i:Bearer) [A-Za-z0-9._~+/-]{1,256}={0,2}", headers[0])
            ):
                digest = sha256(credential.credentials.encode()).hexdigest()
                for pinned, candidate in tokens.items():
                    if hmac.compare_digest(digest, pinned):
                        grant = candidate
            if grant is None or grant.expires <= now():
                charge(req, ("", "unauthorized"), 12)
                req.state.event = "authentication_failed"
                raise Fault(401, "unauthorized")
            req.state.principal = sha256(grant.subject.encode()).hexdigest()[:16]
            charge(req, (grant.subject, req.scope["route"].path), 60)
            if scope not in grant.scopes:
                req.state.event = "permission_denied"
                raise Fault(403, "forbidden")
            req.state.actor = grant.subject
            req.state.grant = grant

        return check

    @app.get("/health/live")
    def live() -> Health:
        return Health(status="live", demo=svc.store.demo)

    @app.get("/health/ready")
    def ready() -> Health:
        with svc.store.transaction() as rows:
            svc.bundle(rows)
            from .store import records

            releases = records(rows, "release")
            if releases and releases[-1]["state"] == "CANARY":
                svc.bundle(rows, releases[-1]["model_id"])
        return Health(status="ready", demo=svc.store.demo)

    api = APIRouter(prefix="/api/v1")
    read = APIRouter(dependencies=[Depends(require("read"))])

    @read.get("/system/status")
    def status(request: Request) -> dict[str, Any]:
        counts = svc.store.reconciliation() if isinstance(svc.store, PostgresDemo) else {}
        with svc.store.transaction() as rows:
            return dict(
                demo=svc.store.demo,
                storage=type(svc.store).__name__,
                **counts,
                **(
                    {"schema_revision": "p6_backend", "persistence_checked_at": now().isoformat()}
                    if isinstance(svc.store, PostgresDemo)
                    else {}
                ),
                scopes=sorted(request.state.grant.scopes),
                expires=request.state.grant.expires.isoformat(),
                events=len(rows),
                champion=svc.champion(rows),
            )

    @read.get("/models/champion")
    def champion() -> ModelInfo:
        with svc.store.transaction() as rows:
            key = svc.champion(rows)
            if not key:
                raise Fault(503, "no_champion")
            return lookup(inventory(rows, svc), key)

    @read.get("/models/{model_id}")
    def detail(model_id: Digest) -> ModelInfo:
        with svc.store.transaction() as rows:
            return lookup(inventory(rows, svc), model_id)

    @read.get("/experiments/compare")
    def compare(left: Digest, right: Digest) -> dict[str, Any]:
        with svc.store.transaction() as rows:
            return svc.compare(rows, left, right)

    @read.get("/experiments/{run_id}")
    def experiment(run_id: Digest) -> Run:
        with svc.store.transaction() as rows:
            return lookup({r.run_id: r for r in items(rows, Run)}, run_id)

    @read.get("/models")
    @read.get("/experiments")
    @read.get("/predictions")
    @read.get("/feedback")
    @read.get("/audit-events")
    def history(
        req: Request,
        cursor: Annotated[int, Query(ge=0, le=4096)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> Page:
        path = req.scope["route"].path
        with svc.store.transaction() as rows:
            if path.endswith("/models"):
                data = [m.model_dump(mode="json") for m in inventory(rows, svc).values()]
            elif path.endswith("/experiments"):
                data = [
                    dict(run_id=r.run_id, **r.model_dump(mode="json")) for r in items(rows, Run)
                ]
            elif path.endswith("/predictions"):
                data = [d.result.model_dump(mode="json") for d in items(rows, Decision)]
            elif path.endswith("/feedback"):
                data = [
                    dict(
                        prediction_id=f.prediction_id,
                        revision=f.outcome.revision,
                        source=f.outcome.source,
                        available_at=f.outcome.available_at.isoformat(),
                        fraud=f.outcome.fraud,
                    )
                    for f in items(rows, Feedback)
                ]
            else:
                data = [
                    dict(
                        event_id=stable_id([index, e.correlation, e.recorded.isoformat(), e.actor]),
                        actor_digest=e.actor,
                        event=type(e.payload).__name__,
                        timestamp=e.recorded.isoformat(),
                        correlation=e.correlation,
                        change=e.payload.model_dump(mode="json")
                        if isinstance(e.payload, Change)
                        else None,
                    )
                    for index, e in enumerate(rows, 1)
                ]
            return page(data, cursor, limit)

    @read.get("/predictions/{prediction_id}")
    def prediction(prediction_id: Digest) -> Prediction:
        with svc.store.transaction() as rows:
            return lookup(
                {d.result.prediction_id: d.result for d in items(rows, Decision)}, prediction_id
            )

    @read.get("/metrics/summary")
    def summary(at: AwareDatetime | None = None) -> Summary:
        with svc.store.transaction() as rows:
            return Summary.model_validate(svc.summary(rows, at or svc.clock()))

    @read.get("/data-quality")
    def quality() -> dict[str, int | float | None]:
        s = summary()
        return dict(
            accepted=s.total,
            pending=s.pending,
            immature=s.immature,
            mature=s.mature,
            mature_fraction=s.mature / s.total if s.total else None,
        )

    @api.post("/predictions", dependencies=[Depends(require("predict"))])
    def predict(tx: Transaction, req: Request) -> Prediction:
        return svc.predict([tx], req.state.actor, req.state.cid)[0]

    @api.post("/predictions/batch", dependencies=[Depends(require("predict"))])
    def batch(body: Batch, req: Request) -> list[Prediction]:
        return svc.predict(body.transactions, req.state.actor, req.state.cid)

    @api.post("/feedback", dependencies=[Depends(require("feedback"))])
    def feedback(f: Feedback, req: Request) -> dict[str, int]:
        return {"revision": svc.feedback(f, req.state.actor, req.state.cid)}

    from autoheal.monitoring.api import routes

    monitor = APIRouter(dependencies=[Depends(require("monitor"))])
    routes(read, monitor, svc)
    from autoheal.release.api import install

    install(read, svc)
    api.include_router(monitor)
    api.include_router(read)
    app.include_router(api)
    return app
