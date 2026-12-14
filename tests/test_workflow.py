import json
from dataclasses import replace
from pathlib import Path
from shutil import copytree

import pytest
from langgraph.types import Command

from medauth.evidence_review import evaluate_review
from medauth.policy_search import load_policy_chunks
from medauth.workflow import nodes
from medauth.workflow.graph import build_workflow

REQUEST = {"request_id": "SYN-AUTH-001", "patient_reference": "Patient/patient-demo-001"}
CONFIG = {"configurable": {"thread_id": "synthetic-review"}}


@pytest.fixture
def fixture_dir(tmp_path):
    return copytree(Path("data/synthetic_fhir"), tmp_path / "fixtures")


def test_missing_timing_produces_a_cited_draft_without_clinical_notes():
    graph = build_workflow()
    updates = list(graph.stream(REQUEST, config=CONFIG, stream_mode="updates"))
    assert [next(iter(update)) for update in updates] == [
        "validate_request",
        "load_case",
        "retrieve_policy",
        "assess_evidence",
        "needs_more_information",
        "__interrupt__",
    ]
    result = updates[-2]["needs_more_information"]["result"]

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

    result = build_workflow(fixture_dir=fixture_dir).invoke(REQUEST, config=CONFIG)["result"]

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
    [
        (dict(REQUEST, request_id="  "), None),
        ({}, None),
        (dict(REQUEST, patient_reference="bad"), "SYN-AUTH-001"),
    ],
)
def test_invalid_request_stops_before_loading(request_data, request_id):
    updates = list(build_workflow().stream(request_data, config=CONFIG, stream_mode="updates"))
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

    output = graph.invoke(REQUEST, config=CONFIG)
    assert "__interrupt__" not in output
    result = output["result"]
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

    graph = build_workflow(fixture_dir=fixture_dir)
    output = graph.invoke(REQUEST, config=CONFIG, version="v2")
    assert graph.get_state(CONFIG).next == ("review_draft",)
    result = output.value["result"]
    assert result.recommendation == recommendation
    assert result.retrieved_passages == result.findings == result.errors == ()
    assert bool(result.missing_information) == (service is None)


@pytest.mark.parametrize(
    "decision",
    [
        "APPROVE_DRAFT",
        "REQUEST_MORE_INFORMATION",
        "RETURN_FOR_CORRECTION",
    ],
)
def test_review_pauses_and_resumes_with_recorded_decision_and_original_evidence(decision, fixture_dir):
    graph = build_workflow(fixture_dir=fixture_dir)
    paused = graph.invoke(REQUEST, config=CONFIG, version="v2")
    draft = paused.value["result"]
    (prompt,) = paused.interrupts

    assert draft.status == "AWAITING_REVIEW"
    assert draft.reviewer_decision is None
    assert prompt.value["request_id"] == draft.request_id
    assert prompt.value["recommendation"] == draft.recommendation
    assert decision in prompt.value["allowed_decisions"]
    assert graph.get_state(CONFIG).next == ("review_draft",)

    # Resuming the checkpoint must not reload the case or rebuild the evidence.
    (fixture_dir / "patient.json").unlink()
    review = {"decision": decision, "comment": "Reviewed the synthetic draft."}
    resumed = graph.invoke(Command(resume=review), config=CONFIG, version="v2")
    result = resumed.value["result"]

    assert not resumed.interrupts
    assert result.status == "COMPLETED"
    assert result.reviewer_decision.model_dump() == review
    assert result.model_dump(exclude={"status", "reviewer_decision"}) == draft.model_dump(
        exclude={"status", "reviewer_decision"}
    )
    saved = graph.get_state(CONFIG)
    assert saved.next == ()
    assert saved.values["result"] == result


def test_invalid_decision_reprompts_without_completing_the_review():
    graph = build_workflow()
    paused = graph.invoke(REQUEST, config=CONFIG, version="v2")

    for invalid_review in ({"decision": "APPROVE"}, {"decision": "APPROVE_DRAFT", "comment": " "}):
        output = graph.invoke(Command(resume=invalid_review), config=CONFIG, version="v2")
        assert output.value["result"] == paused.value["result"]
        assert output.interrupts[0].value["validation_error"]
        assert graph.get_state(CONFIG).next == ("review_draft",)

    output = graph.invoke(Command(resume={"decision": "RETURN_FOR_CORRECTION"}), config=CONFIG)
    assert output["result"].reviewer_decision.decision == "RETURN_FOR_CORRECTION"
    assert output["result"].status == "COMPLETED"


def test_resuming_one_review_leaves_the_other_thread_paused():
    graph = build_workflow()
    other_config = {"configurable": {"thread_id": "other-synthetic-review"}}
    graph.invoke(REQUEST, config=CONFIG)
    graph.invoke(dict(REQUEST, request_id="SYN-AUTH-002"), config=other_config)

    graph.invoke(Command(resume={"decision": "APPROVE_DRAFT"}), config=CONFIG)
    graph.invoke(Command(resume={"decision": "RETURN_FOR_CORRECTION"}), config=CONFIG)

    completed = graph.get_state(CONFIG).values["result"]
    assert completed.reviewer_decision.decision == "APPROVE_DRAFT"

    other = graph.get_state(other_config)
    assert other.next == ("review_draft",)
    assert other.values["result"].request_id == "SYN-AUTH-002"
    assert other.values["result"].reviewer_decision is None


@pytest.mark.parametrize(
    "conflict", [{"onsetPeriod": {"start": "2026-08-01"}}, {"_onsetString": {"id": "other"}}]
)
def test_conflicting_onset_fields_do_not_satisfy_symptom_timing(fixture_dir, conflict):
    path = fixture_dir / "condition.json"
    condition = json.loads(path.read_text())
    condition.update(onsetDateTime="2026-09-15", **conflict)
    path.write_text(json.dumps(condition))

    graph = build_workflow(fixture_dir=fixture_dir)
    result = graph.invoke(REQUEST, config=CONFIG, version="v2").value["result"]
    timing = next(finding for finding in result.findings if finding.policy.criterion_id == "symptom-timing")

    assert result.status == "AWAITING_REVIEW"
    assert result.recommendation == "NEEDS_MORE_INFORMATION"
    assert timing.status == "INSUFFICIENT_EVIDENCE"
    assert timing.evidence == ()
    assert "Reconcile the conflicting onset fields" in timing.missing_information
    assert {"onsetDateTime", *conflict} <= {source.field_path for source in result.source_records}


def test_unsupported_policy_version_leaves_the_case_for_human_review(tmp_path):
    policy = json.loads(Path("knee_mri_policy.json").read_text())
    policy["version"] = "2"
    path = tmp_path / "different_version.json"
    path.write_text(json.dumps(policy))

    output = build_workflow(policy_paths=(path,)).invoke(REQUEST, config=CONFIG, version="v2")
    result = output.value["result"]

    assert result.recommendation == "REFER_FOR_HUMAN_REVIEW"
    assert result.findings == result.retrieved_passages == result.errors == ()


def test_assessment_rejects_irrelevant_retrieval_hits_even_with_expected_criterion_ids(monkeypatch):
    chunks = load_policy_chunks((Path("knee_mri_policy.json"),))
    wrong_service = tuple(replace(chunk, service="Shoulder MRI") for chunk in chunks)
    monkeypatch.setattr(nodes, "retrieve_review_policy", lambda *_: wrong_service)

    output = build_workflow().invoke(REQUEST, config=CONFIG, version="v2")
    result = output.value["result"]

    assert result.status == "FAILED"
    assert result.errors == ("EVIDENCE_REVIEW_FAILED",)
    assert result.findings == result.retrieved_passages == ()
    assert result.recommendation is None
    assert not output.interrupts


def test_retriever_runtime_error_returns_only_a_structured_failure(monkeypatch):
    def unavailable(*_):
        raise RuntimeError("private runtime diagnostic")

    monkeypatch.setattr(nodes, "retrieve_review_policy", unavailable)
    output = build_workflow().invoke(REQUEST, config=CONFIG, version="v2")
    result = output.value["result"]

    assert result.status == "FAILED"
    assert result.errors == ("POLICY_RETRIEVAL_FAILED",)
    assert result.recommendation is None
    assert not output.interrupts
    assert "private runtime diagnostic" not in result.model_dump_json()


@pytest.mark.parametrize("fault", ["missing criterion", "unsupported quote"])
def test_invalid_assessment_output_fails_before_the_review_checkpoint(fixture_dir, monkeypatch, fault):
    path = fixture_dir / "condition.json"
    condition = json.loads(path.read_text())
    condition["onsetDateTime"] = "2026-09-15"
    path.write_text(json.dumps(condition))

    def invalid_output(*args):
        report = evaluate_review(*args)
        first, *remaining = report.findings
        findings = (
            tuple(remaining)
            if fault == "missing criterion"
            else (replace(first, criterion_text="Unverified criterion text"), *remaining)
        )
        return replace(report, findings=findings)

    monkeypatch.setattr(nodes, "evaluate_review", invalid_output)
    graph = build_workflow(fixture_dir=fixture_dir)
    output = graph.invoke(REQUEST, config=CONFIG, version="v2")
    result = output.value["result"]

    assert result.status == "FAILED"
    assert result.errors == ("INVALID_OUTPUT",)
    assert result.findings == ()
    assert result.recommendation is None
    assert not output.interrupts
    assert graph.get_state(CONFIG).next == ()
