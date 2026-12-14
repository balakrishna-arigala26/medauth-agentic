"""Steps for the synthetic prior-authorization graph."""

import re
from pathlib import Path
from typing import get_args

from langgraph.types import interrupt
from pydantic import ValidationError

from medauth.evidence_review import ReviewEvidence, evaluate_review, retrieve_review_policy
from medauth.fhir.case_loader import FHIRCaseLoader
from medauth.fhir.case_summary import summarize_case
from medauth.policy_search import load_policy_chunks
from medauth.schemas import (
    CriterionAssessment,
    Recommendation,
    ReviewAction,
    ReviewerDecision,
    SourceReference,
    WorkflowResult,
)
from medauth.workflow.state import WorkflowState


def validate_request(state: WorkflowState) -> dict[str, object]:
    request_id = state.get("request_id")
    request_id = (request_id.strip() or None) if isinstance(request_id, str) else None
    patient_reference = state.get("patient_reference")
    if (
        request_id is None
        or not isinstance(patient_reference, str)
        or not re.fullmatch(r"Patient/[A-Za-z0-9.\-]{1,64}", patient_reference)
    ):
        return {"request_id": request_id, "errors": ("INVALID_REQUEST",)}
    return {"request_id": request_id, "status": "IN_PROGRESS"}


def load_case(state: WorkflowState, *, fixture_dir: Path) -> dict[str, object]:
    patient_id = state["patient_reference"].removeprefix("Patient/")
    request_id = state["request_id"]
    assert request_id is not None
    try:
        case = FHIRCaseLoader(fixture_dir).load_local_case(patient_id)
        summary = summarize_case(case, case_id=request_id)
        evidence = ReviewEvidence.from_summary(summary)
        values = (
            evidence.requested_service,
            evidence.documented_condition,
            evidence.condition_onset,
            evidence.condition_reason_reference,
        )
        references = [value.source for value in values if value is not None]
        references.extend(evidence.condition_onset_conflict)
        sources = tuple(SourceReference.model_validate(source) for source in dict.fromkeys(references))
    except (OSError, ValueError):
        # The source exception can include paths or raw values.
        return {"errors": ("SOURCE_LOAD_FAILED",)}

    update: dict[str, object] = {"case_evidence": evidence, "source_records": sources}
    if evidence.requested_service is None:
        update["missing_information"] = ("Provide the requested service.",)
    return update


def retrieve_policy(state: WorkflowState, *, policy_paths: tuple[Path, ...]) -> dict[str, object]:
    service = state["case_evidence"].requested_service
    assert service is not None
    try:
        passages = retrieve_review_policy(service.value, load_policy_chunks(policy_paths))
    except (OSError, ValueError, RuntimeError):
        return {"errors": ("POLICY_RETRIEVAL_FAILED",)}
    return {"retrieved_passages": passages}


def assess_evidence(state: WorkflowState) -> dict[str, object]:
    request_id = state["request_id"]
    assert request_id is not None
    try:
        review = evaluate_review(request_id, state["case_evidence"], state["retrieved_passages"])
        findings = tuple(CriterionAssessment.model_validate(finding) for finding in review.findings)
    except ValueError:
        return {"errors": ("EVIDENCE_REVIEW_FAILED",)}
    return {
        "findings": findings,
        "missing_information": tuple(
            finding.missing_information for finding in findings if finding.missing_information
        ),
    }


def prepare_result(
    state: WorkflowState, *, recommendation: Recommendation | None = None
) -> dict[str, object]:
    request_id = state.get("request_id")
    if errors := state.get("errors"):
        result = WorkflowResult(request_id=request_id, status="FAILED", errors=errors)
    else:
        try:
            result = WorkflowResult.model_validate(
                {
                    "request_id": request_id,
                    "status": "AWAITING_REVIEW",
                    "source_records": state.get("source_records", ()),
                    "retrieved_passages": state.get("retrieved_passages", ()),
                    "findings": state.get("findings", ()),
                    "missing_information": state.get("missing_information", ()),
                    "recommendation": recommendation,
                }
            )
        except ValidationError:
            result = WorkflowResult(request_id=request_id, status="FAILED", errors=("INVALID_OUTPUT",))
    return {
        "result": result,
        "status": result.status,
        "recommendation": result.recommendation,
        "errors": result.errors,
    }


def review_draft(state: WorkflowState) -> dict[str, object]:
    draft = state["result"]
    response = interrupt(
        {
            "request_id": draft.request_id,
            "recommendation": draft.recommendation,
            "allowed_decisions": list(get_args(ReviewAction)),
            "validation_error": state.get("review_error"),
        }
    )
    try:
        review = ReviewerDecision.model_validate(response)
    except ValidationError:
        return {"review_error": "Choose a supported decision and supply a nonblank comment if included."}

    result = WorkflowResult.model_validate(
        {
            **draft.model_dump(),
            "status": "COMPLETED",
            "reviewer_decision": review,
        }
    )
    return {"result": result, "status": result.status, "review_error": None}
