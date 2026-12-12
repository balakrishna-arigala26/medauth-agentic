"""Run a cited evidence review for the synthetic knee MRI case."""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from .fhir.case_loader import FHIRCaseLoader
from .fhir.case_summary import CaseSummary, Evidence, Source, summarize_case
from .policy_search import PolicyChunk, PolicyCitation, load_policy_chunks, search_policies


@dataclass(frozen=True)
class CriterionFinding:
    policy: PolicyCitation
    criterion_text: str
    status: Literal["MET", "INSUFFICIENT_EVIDENCE"]
    evidence: tuple[Evidence[str], ...]
    missing_information: str | None


@dataclass(frozen=True)
class EvidenceReview:
    case_id: str
    status: Literal["READY_FOR_REVIEW", "NEEDS_MORE_INFORMATION", "NO_APPLICABLE_POLICY"]
    findings: tuple[CriterionFinding, ...] = ()


@dataclass(frozen=True)
class ReviewEvidence:
    requested_service: Evidence[str] | None
    documented_condition: Evidence[str] | None
    condition_onset: Evidence[str] | None
    condition_reason_reference: Evidence[str] | None
    condition_onset_conflict: tuple[Source, ...] = ()

    @classmethod
    def from_summary(cls, summary: CaseSummary) -> "ReviewEvidence":
        return cls(
            summary.requested_service, summary.documented_condition,
            summary.condition_onset, summary.condition_reason_reference,
            summary.condition_onset_conflict,
        )


def _policy_applies(service: str, chunk: PolicyChunk) -> bool:
    return (
        " ".join(chunk.service.casefold().split()) == " ".join(service.casefold().split())
        and (chunk.citation.policy_id, chunk.citation.version) == ("synthetic-knee-mri", "1")
    )


def retrieve_review_policy(service: str, chunks: tuple[PolicyChunk, ...]) -> tuple[PolicyChunk, ...]:
    """Select the policy version supported by the evidence rules."""
    return tuple(
        hit.chunk
        for hit in search_policies(service, chunks)
        if _policy_applies(service, hit.chunk)
    )


def evaluate_review(
    case_id: str, evidence: ReviewEvidence, applicable: tuple[PolicyChunk, ...]
) -> EvidenceReview:
    """Apply the rules to the selected policy and the cited case evidence."""
    service = evidence.requested_service
    if service is None or not applicable:
        return EvidenceReview(case_id, "NO_APPLICABLE_POLICY")
    if not all(_policy_applies(service.value, chunk) for chunk in applicable):
        raise ValueError("Retrieved policy does not match the requested service or supported version")

    condition = evidence.documented_condition
    reason = evidence.condition_reason_reference
    onset = evidence.condition_onset
    timing_evidence = (onset, reason) if onset and reason and not evidence.condition_onset_conflict else ()
    timing_request = "Provide documentation of when the knee symptoms started or how long they lasted."
    if evidence.condition_onset_conflict and reason:
        timing_request = "Reconcile the conflicting onset fields and document when the symptoms started."
    rules = {
        "symptom-timing": (timing_evidence, timing_request),
        "clinical-reason": (
            (condition, reason) if condition and reason else (),
            "Provide a diagnosis or clinical reason linked to the service request.",
        ),
        "requested-service": ((service,), None),
    }
    if len(applicable) != len(rules) or {chunk.citation.criterion_id for chunk in applicable} != rules.keys():
        raise ValueError("Knee MRI policy criteria do not match the supported version 1 rules")

    findings = []
    for chunk in applicable:
        cited_evidence, missing_information = rules[chunk.citation.criterion_id]
        findings.append(
            CriterionFinding(
                policy=chunk.citation,
                criterion_text=chunk.text,
                status="MET" if cited_evidence else "INSUFFICIENT_EVIDENCE",
                evidence=cited_evidence,
                missing_information=None if cited_evidence else missing_information,
            )
        )

    status = (
        "READY_FOR_REVIEW"
        if all(finding.status == "MET" for finding in findings)
        else "NEEDS_MORE_INFORMATION"
    )
    return EvidenceReview(case_id, status, tuple(findings))


def review_case(summary: CaseSummary, chunks: tuple[PolicyChunk, ...]) -> EvidenceReview:
    """Retrieve the supported policy for the requested service and apply its rules."""
    service = summary.requested_service
    applicable = retrieve_review_policy(service.value, chunks) if service else ()
    return evaluate_review(summary.case_id, ReviewEvidence.from_summary(summary), applicable)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-dir", type=Path, default=Path("data/synthetic_fhir"))
    parser.add_argument("--patient-id", default="patient-demo-001")
    parser.add_argument("--case-id", default="SYN-AUTH-001")
    args = parser.parse_args()

    try:
        case = FHIRCaseLoader(args.fixture_dir).load_local_case(args.patient_id)
        summary = summarize_case(case, case_id=args.case_id)
        review = review_case(summary, load_policy_chunks())
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(asdict(review), indent=2))


if __name__ == "__main__":
    main()
