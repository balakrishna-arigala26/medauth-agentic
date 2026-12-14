"""Day 16 end-to-end cases through the synthetic workflow CLI."""

import json
import subprocess
import sys
from pathlib import Path
from shutil import copytree


def run_workflow(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "medauth.workflow.graph", *arguments],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_sufficient_evidence_preserves_the_draft_when_the_reviewer_approves(tmp_path):
    fixture_dir = copytree(Path("data/synthetic_fhir"), tmp_path / "fixtures")
    condition_path = fixture_dir / "condition.json"
    condition = json.loads(condition_path.read_text())
    condition["onsetDateTime"] = "2026-09-15"
    condition_path.write_text(json.dumps(condition))
    arguments = ("--request-id", "SYN-E2E-READY", "--fixture-dir", str(fixture_dir))

    preview = run_workflow(*arguments)
    assert preview.returncode == 0, preview.stderr
    draft = json.loads(preview.stdout)
    assert draft["status"] == "AWAITING_REVIEW"
    assert draft["recommendation"] == "READY_FOR_REVIEW"
    assert draft["reviewer_decision"] is None
    assert len(draft["findings"]) == 3
    assert all(finding["status"] == "MET" for finding in draft["findings"])
    timing = next(
        finding for finding in draft["findings"] if finding["policy"]["criterion_id"] == "symptom-timing"
    )
    assert timing["evidence"][0] == {
        "value": "2026-09-15",
        "source": {"resource": "Condition/condition-demo-001", "field_path": "onsetDateTime"},
    }

    comment = "Reviewed the three cited criteria."
    completed = run_workflow(*arguments, "--review-decision", "APPROVE_DRAFT", "--review-comment", comment)
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout) == {
        **draft,
        "status": "COMPLETED",
        "reviewer_decision": {"decision": "APPROVE_DRAFT", "comment": comment},
    }


def test_missing_timing_produces_a_cited_request_for_more_information():
    run = run_workflow("--request-id", "SYN-E2E-MISSING")
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)

    assert result["request_id"] == "SYN-E2E-MISSING"
    assert result["status"] == "AWAITING_REVIEW"
    assert result["recommendation"] == "NEEDS_MORE_INFORMATION"
    assert result["reviewer_decision"] is None
    timing = next(
        finding for finding in result["findings"] if finding["policy"]["criterion_id"] == "symptom-timing"
    )
    assert timing["status"] == "INSUFFICIENT_EVIDENCE"
    assert "when the knee symptoms started" in timing["missing_information"]
    assert timing["missing_information"] in result["missing_information"]
    assert any(
        passage["citation"] == timing["policy"] and passage["text"] == timing["criterion_text"]
        for passage in result["retrieved_passages"]
    )


def test_an_invalid_request_exits_before_human_review():
    run = run_workflow(
        "--request-id",
        "SYN-E2E-INVALID",
        "--patient-reference",
        "invalid-reference",
        "--review-decision",
        "APPROVE_DRAFT",
    )
    assert run.returncode == 1, run.stderr
    result = json.loads(run.stdout)

    assert result["request_id"] == "SYN-E2E-INVALID"
    assert result["status"] == "FAILED"
    assert result["errors"] == ["INVALID_REQUEST"]
    assert result["recommendation"] is result["reviewer_decision"] is None
    assert result["retrieved_passages"] == result["findings"] == []
