"""Run a cited evidence review for the synthetic knee MRI case."""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from .fhir.case_loader import FHIRCaseLoader
from .fhir.case_summary import CaseSummary, Evidence, summarize_case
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


def review_case(summary: CaseSummary, chunks: tuple[PolicyChunk, ...]) -> EvidenceReview:
    """Retrieve the supported policy for the requested service and apply its rules."""
    service = summary.requested_service
    if service is None:
        return EvidenceReview(summary.case_id, "NO_APPLICABLE_POLICY")

    requested_service = " ".join(service.value.casefold().split())
    applicable = [
        hit.chunk
        for hit in search_policies(service.value, chunks)
        if " ".join(hit.chunk.service.casefold().split()) == requested_service
        and (hit.chunk.citation.policy_id, hit.chunk.citation.version) == ("synthetic-knee-mri", "1")
    ]
    if not applicable:
        return EvidenceReview(summary.case_id, "NO_APPLICABLE_POLICY")

    condition = summary.documented_condition
    reason = summary.condition_reason_reference
    onset = summary.condition_onset
    rules = {
        "symptom-timing": (
            (onset, reason) if onset and reason else (),
            "Provide documentation of when the knee symptoms started or how long they lasted.",
        ),
        "clinical-reason": (
            (condition, reason) if condition and reason else (),
            "Provide a diagnosis or clinical reason linked to the service request.",
        ),
        "requested-service": ((service,), None),
    }
    if {chunk.citation.criterion_id for chunk in applicable} != rules.keys():
        raise ValueError("Knee MRI policy criteria do not match the supported version 1 rules")

    findings = []
    for chunk in applicable:
        evidence, missing_information = rules[chunk.citation.criterion_id]
        findings.append(
            CriterionFinding(
                policy=chunk.citation,
                criterion_text=chunk.text,
                status="MET" if evidence else "INSUFFICIENT_EVIDENCE",
                evidence=evidence,
                missing_information=None if evidence else missing_information,
            )
        )

    status = (
        "READY_FOR_REVIEW"
        if all(finding.status == "MET" for finding in findings)
        else "NEEDS_MORE_INFORMATION"
    )
    return EvidenceReview(summary.case_id, status, tuple(findings))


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
