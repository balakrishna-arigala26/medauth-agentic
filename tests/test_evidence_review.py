import json
from pathlib import Path

import pytest

from medauth.evidence_review import review_case
from medauth.fhir.case_loader import FHIRCaseLoader
from medauth.fhir.case_summary import Evidence, Source, summarize_case
from medauth.policy_search import PolicyCitation, load_policy_chunks, search_policies


@pytest.fixture
def case():
    return FHIRCaseLoader(Path("data/synthetic_fhir")).load_local_case("patient-demo-001")


@pytest.fixture
def chunks():
    return load_policy_chunks()


LABELED_QUERIES = json.loads(Path("data/synthetic_policy_queries.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("label", LABELED_QUERIES, ids=[item["query"] for item in LABELED_QUERIES])
def test_keyword_search_with_labeled_queries(label, chunks):
    hits = search_policies(label["query"], chunks)
    if label["expected_policy"] is None:
        assert hits == []
        return

    citation = hits[0].chunk.citation
    assert citation.policy_id == label["expected_policy"]
    assert citation.criterion_id in label["acceptable_top_criteria"]


def test_original_case_reports_missing_timing_and_cites_available_evidence(case, chunks):
    summary = summarize_case(case, case_id="SYN-AUTH-001")
    review = review_case(summary, chunks)
    findings = {finding.policy.criterion_id: finding for finding in review.findings}

    assert review.status == "NEEDS_MORE_INFORMATION"
    assert {finding.policy.policy_id for finding in review.findings} == {"synthetic-knee-mri"}
    timing = findings["symptom-timing"]
    assert timing.policy == PolicyCitation("synthetic-knee-mri", "1", "Symptoms", "symptom-timing")
    assert timing.status == "INSUFFICIENT_EVIDENCE"
    assert timing.evidence == ()
    assert "when the knee symptoms started" in timing.missing_information
    assert findings["clinical-reason"].status == "MET"
    assert [item.source for item in findings["clinical-reason"].evidence] == [
        Source("Condition/condition-demo-001", "code.text"),
        Source("ServiceRequest/service-request-demo-001", "reasonReference[0].reference"),
    ]
    assert findings["requested-service"].status == "MET"
    assert findings["requested-service"].evidence == (
        Evidence("Knee MRI", Source("ServiceRequest/service-request-demo-001", "code.text")),
    )


def test_documented_onset_is_cited_and_case_is_ready_for_review(case, chunks):
    case["condition"]["onsetDateTime"] = "2026-09-15"
    summary = summarize_case(case, case_id="SYN-AUTH-001")
    review = review_case(summary, chunks)

    assert review.status == "READY_FOR_REVIEW"
    assert all(finding.status == "MET" for finding in review.findings)
    timing = next(finding for finding in review.findings if finding.policy.criterion_id == "symptom-timing")
    assert timing.evidence[0] == Evidence(
        "2026-09-15", Source("Condition/condition-demo-001", "onsetDateTime")
    )
    assert timing.missing_information is None


@pytest.mark.parametrize("service", ["Hearing test", "Shoulder MRI"])
def test_other_services_do_not_receive_knee_mri_findings(case, chunks, service):
    case["service_request"]["code"]["text"] = service
    summary = summarize_case(case, case_id="SYN-AUTH-001")
    review = review_case(summary, chunks)

    assert review.status == "NO_APPLICABLE_POLICY"
    assert review.findings == ()


def test_unlinked_condition_does_not_satisfy_clinical_reason_or_timing(case, chunks):
    del case["service_request"]["reasonReference"]
    case["condition"]["onsetDateTime"] = "2026-09-15"
    summary = summarize_case(case, case_id="SYN-AUTH-001")
    review = review_case(summary, chunks)

    assert review.status == "NEEDS_MORE_INFORMATION"
    assert {
        finding.policy.criterion_id
        for finding in review.findings
        if finding.status == "INSUFFICIENT_EVIDENCE"
    } == {"clinical-reason", "symptom-timing"}


def test_invalid_onset_does_not_count_as_timing_evidence(case, chunks):
    case["condition"]["onsetDateTime"] = "2026-02-31"
    summary = summarize_case(case, case_id="SYN-AUTH-001")
    review = review_case(summary, chunks)

    assert review.status == "NEEDS_MORE_INFORMATION"
    assert summary.condition_onset is None
