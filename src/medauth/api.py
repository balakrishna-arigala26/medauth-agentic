"""Local, single-process API for the synthetic prior-authorization demo."""

import os
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict, StringConstraints

from medauth.persistence import record_review, record_submission, setup_audit, transaction
from medauth.schemas import ReviewerDecision, WorkflowResult
from medauth.workflow.graph import build_workflow


RequestId = Annotated[str, StringConstraints(pattern=r"^SYN-[A-Za-z0-9][A-Za-z0-9_-]{0,59}$")]


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: RequestId
    patient_reference: Literal["Patient/patient-demo-001"]


class ErrorDetail(BaseModel):
    detail: str


def create_app(
    *, fixture_dir: Path = Path("data/synthetic_fhir"), db_path: Path | None = None
) -> FastAPI:
    path = db_path or Path(os.getenv("MEDAUTH_DB_PATH", "data/medauth.sqlite3"))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, check_same_thread=False, autocommit=True)) as db:
            setup_audit(db)
            app.state.db = db
            app.state.graph = build_workflow(fixture_dir=fixture_dir, db=db)
            yield

    app = FastAPI(
        title="MedAuth-Agentic",
        description="Synthetic data only. Review decisions apply to drafts. Checkpoints persist locally.",
        lifespan=lifespan,
    )
    # Keep the checkpoint check and mutation atomic for this single-worker demo.
    lock = Lock()

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        # Validation errors can contain the submitted values, including free text.
        return JSONResponse(status_code=422, content={"detail": "Invalid request ID or body."})

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        return JSONResponse(status_code=500, content={"detail": "Internal workflow error."})

    @app.get("/health")
    def health() -> dict[str, Literal["ok"]]:
        return {"status": "ok"}

    def config(request_id: str) -> dict:
        return {"configurable": {"thread_id": request_id}}

    def lookup(request_id: str) -> WorkflowResult:
        result = app.state.graph.get_state(config(request_id)).values.get("result")
        if result is None:
            raise HTTPException(404, "Request not found.")
        return WorkflowResult.model_validate(result)

    errors = {422: {"model": ErrorDetail}, 500: {"model": ErrorDetail}}
    existing = {**errors, 404: {"model": ErrorDetail}}
    conflict = {409: {"model": ErrorDetail}}

    @app.post(
        "/prior-auth/submit",
        status_code=201,
        responses={**errors, **conflict, 500: {"model": WorkflowResult | ErrorDetail}},
    )
    def submit(body: Submission, response: Response) -> WorkflowResult:
        """Create a synthetic request and run until review or failure."""
        thread = config(body.request_id)
        with lock, transaction(app.state.db):
            if app.state.graph.get_state(thread).values:
                raise HTTPException(409, "Request ID already exists.")
            output = app.state.graph.invoke(body.model_dump(), config=thread, version="v2")
            result = output.value["result"]
            state = app.state.graph.get_state(thread)
            record_submission(app.state.db, result, retrieved="retrieved_passages" in state.values)
            if result.status == "FAILED":
                response.status_code = 500
            return result

    @app.get("/prior-auth/{request_id}/status", responses=existing)
    def status(request_id: RequestId) -> WorkflowResult:
        """Read the current draft, failure or completed review."""
        with lock:
            return lookup(request_id)

    @app.post("/prior-auth/{request_id}/review", responses={**existing, **conflict})
    def review(request_id: RequestId, decision: ReviewerDecision) -> WorkflowResult:
        """Resume a paused draft exactly once with a reviewer decision."""
        with lock, transaction(app.state.db):
            if lookup(request_id).status != "AWAITING_REVIEW":
                raise HTTPException(409, "Request is not awaiting review.")
            output = app.state.graph.invoke(
                Command(resume=decision.model_dump(mode="json")),
                config=config(request_id),
                version="v2",
            )
            result = output.value["result"]
            record_review(app.state.db, result)
            return result

    return app


app = create_app()
