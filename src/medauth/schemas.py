"""Validated results for the synthetic prior-authorization workflow."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator


NonBlankText = Annotated[str, StringConstraints(strict=True, pattern=r"\S")]
WorkflowStatus = Literal["RECEIVED", "IN_PROGRESS", "AWAITING_REVIEW", "COMPLETED", "FAILED"]
Recommendation = Literal["READY_FOR_REVIEW", "NEEDS_MORE_INFORMATION", "REFER_FOR_HUMAN_REVIEW"]
CriterionStatus = Literal["MET", "NOT_MET", "INSUFFICIENT_EVIDENCE"]
ReviewAction = Literal["APPROVE_DRAFT", "REQUEST_MORE_INFORMATION", "RETURN_FOR_CORRECTION"]
WorkflowErrorCode = Literal[
    "INVALID_REQUEST",
    "SOURCE_LOAD_FAILED",
    "POLICY_RETRIEVAL_FAILED",
    "EVIDENCE_REVIEW_FAILED",
    "INVALID_OUTPUT",
]


class OutputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, frozen=True)


class SourceReference(OutputModel):
    """A resource identifier and field path from the FHIR summary."""

    resource: NonBlankText
    field_path: NonBlankText


class CitedEvidence(OutputModel):
    value: NonBlankText
    source: SourceReference


class PolicyReference(OutputModel):
    policy_id: NonBlankText
    version: NonBlankText
    section: NonBlankText
    criterion_id: NonBlankText


class RetrievedPassage(OutputModel):
    citation: PolicyReference
    service: NonBlankText
    text: NonBlankText


class CriterionAssessment(OutputModel):
    policy: PolicyReference
    criterion_text: NonBlankText
    status: CriterionStatus
    evidence: tuple[CitedEvidence, ...] = ()
    missing_information: NonBlankText | None = None

    @model_validator(mode="after")
    def check_evidence(self) -> Self:
        if self.status == "INSUFFICIENT_EVIDENCE" and self.missing_information is None:
            raise ValueError("An insufficient-evidence assessment must identify what is missing")
        if self.status in ("MET", "NOT_MET") and not self.evidence:
            raise ValueError("A met or unmet criterion must cite supporting evidence")
        if self.status == "MET" and self.missing_information is not None:
            raise ValueError("A met criterion cannot report missing information")
        return self


class ReviewerDecision(OutputModel):
    """The reviewer's disposition of the draft and optional comment."""

    decision: ReviewAction
    comment: NonBlankText | None = None


class WorkflowResult(OutputModel):
    """A status report and optional draft recommendation for human review."""

    request_id: NonBlankText | None
    status: WorkflowStatus
    source_records: tuple[SourceReference, ...] = ()
    retrieved_passages: tuple[RetrievedPassage, ...] = ()
    findings: tuple[CriterionAssessment, ...] = ()
    missing_information: tuple[NonBlankText, ...] = ()
    recommendation: Recommendation | None = None
    errors: tuple[WorkflowErrorCode, ...] = ()
    reviewer_decision: ReviewerDecision | None = None

    @model_validator(mode="after")
    def check_status(self) -> Self:
        if self.request_id is None and (self.status != "FAILED" or "INVALID_REQUEST" not in self.errors):
            raise ValueError("A request ID is required unless request validation failed")
        if self.status == "FAILED":
            if not self.errors or self.recommendation is not None:
                raise ValueError("A failed workflow requires error codes and cannot carry a draft")
        elif self.errors:
            raise ValueError("Only a failed workflow can report error codes")
        if self.status in ("AWAITING_REVIEW", "COMPLETED") and self.recommendation is None:
            raise ValueError("A reviewable or completed workflow requires a draft recommendation")
        if (self.status == "COMPLETED") != (self.reviewer_decision is not None):
            raise ValueError("A reviewer decision is required exactly when the review is completed")
        if self.recommendation == "READY_FOR_REVIEW" and (
            self.missing_information
            or not self.findings
            or any(finding.status != "MET" for finding in self.findings)
        ):
            raise ValueError("A ready-for-review draft requires all criteria to be met")
        if self.recommendation == "NEEDS_MORE_INFORMATION" and not (
            self.missing_information or any(finding.missing_information for finding in self.findings)
        ):
            raise ValueError("A request for more information must identify what is missing")
        return self

    @model_validator(mode="after")
    def check_policy_sources(self) -> Self:
        passages = {(passage.citation, passage.text) for passage in self.retrieved_passages}
        assessments = {(finding.policy, finding.criterion_text) for finding in self.findings}
        if not assessments <= passages:
            raise ValueError("Each assessment must quote its cited retrieved policy passage")
        if self.recommendation == "READY_FOR_REVIEW" and (
            assessments != passages or len(self.findings) != len(passages)
        ):
            raise ValueError("A ready-for-review draft must assess each retrieved criterion exactly once")
        return self
