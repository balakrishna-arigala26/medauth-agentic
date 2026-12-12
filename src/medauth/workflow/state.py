"""State channels for LangGraph nodes to populate with partial updates."""

from typing import Required, TypedDict

from medauth.evidence_review import ReviewEvidence
from medauth.policy_search import PolicyChunk
from medauth.schemas import (
    CriterionAssessment,
    Recommendation,
    SourceReference,
    WorkflowErrorCode,
    WorkflowResult,
    WorkflowStatus,
)


class WorkflowInput(TypedDict, total=False):
    request_id: Required[str | None]
    patient_reference: str


class WorkflowOutput(TypedDict):
    result: WorkflowResult


class WorkflowState(WorkflowInput, total=False):
    """Carry references and selected evidence without retaining raw case records."""

    status: WorkflowStatus
    source_records: tuple[SourceReference, ...]
    case_evidence: ReviewEvidence
    retrieved_passages: tuple[PolicyChunk, ...]
    findings: tuple[CriterionAssessment, ...]
    missing_information: tuple[str, ...]
    recommendation: Recommendation | None
    errors: tuple[WorkflowErrorCode, ...]
    result: WorkflowResult
    review_error: str | None
