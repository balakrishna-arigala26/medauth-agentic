from pathlib import Path

import pytest

from medauth.fhir.case_loader import FHIRCaseLoader
from medauth.fhir.case_summary import Coding, Evidence, Source, summarize_case


@pytest.fixture
def knee_mri_case():
    loader = FHIRCaseLoader(Path("data/synthetic_fhir"))
    return loader.load_local_case("patient-demo-001")


def test_summarize_knee_mri_case_preserves_evidence_sources(knee_mri_case):
    summary = summarize_case(knee_mri_case, case_id="SYN-AUTH-001")

    assert summary.case_id == "SYN-AUTH-001"
    assert summary.patient_reference == "Patient/patient-demo-001"
    assert summary.source_mode == "local_fixture"
    assert summary.requested_service == Evidence(
        "Knee MRI", Source("ServiceRequest/service-request-demo-001", "code.text")
    )
    assert summary.documented_condition == Evidence(
        "Synthetic example: knee pain", Source("Condition/condition-demo-001", "code.text")
    )
    assert summary.mobility_score == Evidence(6, Source("Observation/observation-demo-001", "valueInteger"))
    assert summary.clinical_notes == (
        Evidence(
            "Synthetic clinical summary: The patient reports knee discomfort. A knee MRI was requested.",
            Source("DocumentReference/document-reference-demo-001", "content[0].attachment.data"),
        ),
    )
    assert summary.missing_evidence == ("service_code", "condition_code")


def test_summary_handles_unavailable_optional_evidence(knee_mri_case):
    knee_mri_case["observation"].pop("valueInteger")
    knee_mri_case["document_reference"]["content"][0]["attachment"] = {
        "url": "https://example.org/synthetic-note.txt"
    }
    knee_mri_case["service_request"]["code"] = {
        "coding": [{"system": "https://example.org/synthetic-services", "code": "DEMO-MRI"}]
    }

    summary = summarize_case(knee_mri_case, case_id="SYN-AUTH-001")

    assert summary.mobility_score is None
    assert summary.clinical_notes == ()
    assert summary.requested_service is None
    assert summary.service_codes == (
        Evidence(
            Coding("https://example.org/synthetic-services", "DEMO-MRI"),
            Source("ServiceRequest/service-request-demo-001", "code.coding[0]"),
        ),
    )
    assert summary.missing_evidence == (
        "requested_service",
        "condition_code",
        "mobility_score",
        "inline_clinical_note",
    )


def test_summary_rejects_document_without_required_content(knee_mri_case):
    knee_mri_case["document_reference"].pop("content")

    with pytest.raises(ValueError, match=r"DocumentReference\.content"):
        summarize_case(knee_mri_case, case_id="SYN-AUTH-001")


@pytest.mark.parametrize("data", ["%invalid", "/w=="])
def test_summary_rejects_invalid_inline_text(knee_mri_case, data):
    knee_mri_case["document_reference"]["content"][0]["attachment"]["data"] = data

    with pytest.raises(ValueError, match="must encode UTF-8 text"):
        summarize_case(knee_mri_case, case_id="SYN-AUTH-001")


def test_summary_rejects_boolean_observation_value(knee_mri_case):
    knee_mri_case["observation"]["valueInteger"] = True

    with pytest.raises(ValueError, match=r"Observation\.valueInteger must be an integer"):
        summarize_case(knee_mri_case, case_id="SYN-AUTH-001")
