import json
from pathlib import Path
from shutil import copytree

import pytest

from medauth.workflow.graph import build_workflow


REQUEST = {"request_id": "SYN-AUTH-001", "patient_reference": "Patient/patient-demo-001"}


@pytest.fixture
def fixture_dir(tmp_path):
    return copytree(Path("data/synthetic_fhir"), tmp_path / "fixtures")


def test_missing_timing_produces_a_cited_draft_without_clinical_notes():
    graph = build_workflow()
    updates = list(graph.stream(REQUEST, stream_mode="updates"))
    assert [next(iter(update)) for update in updates] == [
        "validate_request", "load_case", "retrieve_policy", "assess_evidence", "needs_more_information",
    ]
    result = updates[-1]["needs_more_information"]["result"]

    assert result.status == "AWAITING_REVIEW"
    assert result.recommendation == "NEEDS_MORE_INFORMATION"
    assert result.errors == ()
    assert "when the knee symptoms started" in result.missing_information[0]
    timing = next(finding for finding in result.findings if finding.policy.criterion_id == "symptom-timing")
    assert timing.status == "INSUFFICIENT_EVIDENCE"
    assert (timing.policy, timing.criterion_text) in {
        (passage.citation, passage.text) for passage in result.retrieved_passages
    }
    assert "The patient reports knee discomfort" not in repr(updates)
    assert "DocumentReference/" not in result.model_dump_json()


def test_documented_timing_produces_a_ready_draft_with_fhir_citation(fixture_dir):
    path = fixture_dir / "condition.json"
    condition = json.loads(path.read_text())
    condition["onsetDateTime"] = "2026-09-15"
    path.write_text(json.dumps(condition))

    result = build_workflow(fixture_dir=fixture_dir).invoke(REQUEST)["result"]

    assert result.status == "AWAITING_REVIEW"
    assert result.recommendation == "READY_FOR_REVIEW"
    assert result.missing_information == ()
    assert len(result.findings) == 3
    timing = next(finding for finding in result.findings if finding.policy.criterion_id == "symptom-timing")
    assert timing.evidence[0].value == "2026-09-15"
    assert timing.evidence[0].source.field_path == "onsetDateTime"
    assert timing.evidence[0].source in result.source_records


@pytest.mark.parametrize(
    ("request_data", "request_id"),
    [(dict(REQUEST, request_id="  "), None), ({}, None), (dict(REQUEST, patient_reference="bad"), "SYN-AUTH-001")],
)
def test_invalid_request_stops_before_loading(request_data, request_id):
    updates = list(build_workflow().stream(request_data, stream_mode="updates"))
    assert [next(iter(update)) for update in updates] == ["validate_request", "failed"]
    result = updates[-1]["failed"]["result"]
    assert result.request_id == request_id
    assert result.status == "FAILED"
    assert result.errors == ("INVALID_REQUEST",)
    assert result.recommendation is None


@pytest.mark.parametrize("stage", ["source", "policy"])
def test_unavailable_inputs_return_the_failing_stage_without_internal_paths(tmp_path, stage):
    missing = tmp_path / "unavailable"
    if stage == "source":
        graph = build_workflow(fixture_dir=missing)
        expected_error = "SOURCE_LOAD_FAILED"
    else:
        graph = build_workflow(policy_paths=(missing,))
        expected_error = "POLICY_RETRIEVAL_FAILED"

    result = graph.invoke(REQUEST)["result"]
    assert result.status == "FAILED"
    assert result.errors == (expected_error,)
    assert result.recommendation is None
    assert str(missing) not in result.model_dump_json()


@pytest.mark.parametrize(
    ("service", "recommendation"),
    [(None, "NEEDS_MORE_INFORMATION"), ("Shoulder MRI", "REFER_FOR_HUMAN_REVIEW")],
)
def test_missing_or_unsupported_service_returns_a_draft_without_policy_findings(
    fixture_dir, service, recommendation
):
    path = fixture_dir / "service_request.json"
    resource = json.loads(path.read_text())
    resource["code"] = {"text": service} if service else {}
    path.write_text(json.dumps(resource))

    result = build_workflow(fixture_dir=fixture_dir).invoke(REQUEST)["result"]
    assert result.recommendation == recommendation
    assert result.retrieved_passages == result.findings == result.errors == ()
    assert bool(result.missing_information) == (service is None)
