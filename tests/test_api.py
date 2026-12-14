"""Day 17 HTTP contract against the actual LangGraph checkpoints."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from shutil import copytree

import pytest
from fastapi.testclient import TestClient

from medauth.api import create_app

SUBMIT = "/prior-auth/submit"
BODY = {"request_id": "SYN-001", "patient_reference": "Patient/patient-demo-001"}
STATUS = "/prior-auth/SYN-001/status"
REVIEW = "/prior-auth/SYN-001/review"
DECISION = {"decision": "REQUEST_MORE_INFORMATION", "comment": "Please document onset."}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(db_path=tmp_path / "test.sqlite3")) as client:
        yield client


def test_health_and_docs(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {
        "/health",
        SUBMIT,
        "/prior-auth/{request_id}/status",
        "/prior-auth/{request_id}/review",
    }


def test_missing_evidence_and_independent_reviews(client):
    submitted = client.post(SUBMIT, json=BODY)
    assert submitted.status_code == 201
    draft = submitted.json()
    assert draft["status"] == "AWAITING_REVIEW"
    assert draft["recommendation"] == "NEEDS_MORE_INFORMATION"
    assert draft["missing_information"]
    assert client.get(STATUS).json() == draft
    assert client.post(SUBMIT, json={**BODY, "request_id": "SYN-002"}).status_code == 201

    reviewed = client.post(REVIEW, json=DECISION)
    assert reviewed.status_code == 200
    assert reviewed.json() == {**draft, "status": "COMPLETED", "reviewer_decision": DECISION}
    assert client.post(SUBMIT, json=BODY).status_code == 409
    assert client.post(REVIEW, json={"decision": "APPROVE_DRAFT"}).status_code == 409
    assert client.get(STATUS).json() == reviewed.json()
    assert client.get("/prior-auth/SYN-002/status").json() == {**draft, "request_id": "SYN-002"}


def test_ready_draft_preserves_citations(tmp_path):
    fixtures = copytree("data/synthetic_fhir", tmp_path / "fixtures")
    condition = fixtures / "condition.json"
    condition.write_text(json.dumps({**json.loads(condition.read_text()), "onsetDateTime": "2026-09-15"}))
    with TestClient(create_app(db_path=tmp_path / "test.sqlite3", fixture_dir=fixtures)) as client:
        draft = client.post(SUBMIT, json=BODY).json()
        assert draft["recommendation"] == "READY_FOR_REVIEW"
        assert len(draft["findings"]) == 3
        assert all(f["evidence"] and f["policy"] for f in draft["findings"])
        reviewed = client.post(REVIEW, json={"decision": "APPROVE_DRAFT"}).json()
        assert reviewed["status"] == "COMPLETED"
        assert reviewed["findings"] == draft["findings"]


def test_unknown_and_invalid_ids(client):
    assert client.get(STATUS).status_code == 404
    assert client.post(REVIEW, json=DECISION).status_code == 404
    assert client.get("/prior-auth/invalid/status").status_code == 422
    for change in ({"request_id": "private"}, {"patient_reference": "Patient/private"}, {"note": "private"}):
        response = client.post(SUBMIT, json={**BODY, **change})
        assert response.status_code == 422
        assert "private" not in response.text
    assert client.get(STATUS).status_code == 404


def test_invalid_review_does_not_consume_checkpoint(client):
    draft = client.post(SUBMIT, json=BODY).json()
    for change in ({"decision": "APPROVE"}, {"comment": " "}, {"extra": "private"}):
        assert client.post(REVIEW, json={**DECISION, **change}).status_code == 422
    assert client.get(STATUS).json() == draft
    assert client.post(REVIEW, json=DECISION).status_code == 200


def test_failed_workflow_cannot_be_reviewed(tmp_path):
    with TestClient(create_app(db_path=tmp_path / "test.sqlite3", fixture_dir=tmp_path)) as client:
        response = client.post(SUBMIT, json=BODY)
        assert response.status_code == 500
        assert str(tmp_path) not in response.text
        assert response.json()["errors"] == ["SOURCE_LOAD_FAILED"]
        assert client.get(STATUS).json() == response.json()
        assert client.post(REVIEW, json=DECISION).status_code == 409


def test_concurrent_writes_have_one_winner(client):
    with ThreadPoolExecutor(max_workers=2) as pool:
        for path, body, expected in ((SUBMIT, BODY, 201), (REVIEW, DECISION, 200)):
            requests = [pool.submit(client.post, path, json=body) for _ in range(2)]
            responses = [request.result() for request in requests]
            assert sorted(r.status_code for r in responses) == [expected, 409]


def audit_rows(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT event, decision, error_code FROM audit_events ORDER BY event_id").fetchall()


def test_restart_resume_and_metadata_only_audit(tmp_path):
    path = tmp_path / "workflow.sqlite3"
    with TestClient(create_app(db_path=path)) as client:
        draft = client.post(SUBMIT, json=BODY).json()
        assert draft["status"] == "AWAITING_REVIEW"

    with TestClient(create_app(db_path=path)) as client:
        assert client.get(STATUS).json() == draft
        assert client.post(SUBMIT, json=BODY).status_code == 409
        completed = client.post(REVIEW, json=DECISION).json()
        assert completed == {**draft, "status": "COMPLETED", "reviewer_decision": DECISION}

    with TestClient(create_app(db_path=path)) as client:
        assert client.get(STATUS).json() == completed
        assert client.post(REVIEW, json=DECISION).status_code == 409

    assert audit_rows(path) == [
        ("SUBMITTED", None, None),
        ("RETRIEVAL_COMPLETED", None, None),
        ("REVIEW_PAUSED", None, None),
        ("REVIEWED", DECISION["decision"], None),
    ]
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute("SELECT * FROM audit_events").fetchall()
        assert all(row[2] == BODY["request_id"] for row in rows)
        assert DECISION["comment"] not in repr(rows)
        assert BODY["patient_reference"] not in repr(rows)


def test_failure_survives_restart(tmp_path):
    path = tmp_path / "workflow.sqlite3"
    with TestClient(create_app(db_path=path, fixture_dir=tmp_path)) as client:
        failed = client.post(SUBMIT, json=BODY).json()
    with TestClient(create_app(db_path=path)) as client:
        assert client.get(STATUS).json() == failed
        assert client.post(REVIEW, json=DECISION).status_code == 409
    assert audit_rows(path) == [("SUBMITTED", None, None), ("FAILED", None, "SOURCE_LOAD_FAILED")]


def test_audit_write_failure_rolls_back_review(tmp_path):
    path = tmp_path / "workflow.sqlite3"
    with TestClient(create_app(db_path=path), raise_server_exceptions=False) as client:
        draft = client.post(SUBMIT, json=BODY).json()
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TRIGGER block_review BEFORE INSERT ON audit_events
                        BEGIN SELECT RAISE(ABORT, 'audit unavailable'); END""")
        response = client.post(REVIEW, json=DECISION)
        assert response.status_code == 500
        assert "audit unavailable" not in response.text
    with closing(sqlite3.connect(path)) as db:
        db.execute("DROP TRIGGER block_review")
    with TestClient(create_app(db_path=path)) as client:
        assert client.get(STATUS).json() == draft
        assert client.post(REVIEW, json=DECISION).status_code == 200


def test_submission_audit_failure_allows_retry_after_restart(tmp_path, monkeypatch):
    path = tmp_path / "nested" / "demo.sqlite3"
    monkeypatch.setenv("MEDAUTH_DB_PATH", str(path))
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TRIGGER block_pause BEFORE INSERT ON audit_events
                        WHEN NEW.event = 'REVIEW_PAUSED'
                        BEGIN SELECT RAISE(ABORT, 'audit unavailable'); END""")
        response = client.post(SUBMIT, json=BODY)
        assert response.status_code == 500
        assert "audit unavailable" not in response.text
        assert client.get(STATUS).status_code == 404
        assert audit_rows(path) == []

    with closing(sqlite3.connect(path)) as db:
        db.execute("DROP TRIGGER block_pause")
    with TestClient(create_app()) as client:
        assert client.post(SUBMIT, json=BODY).status_code == 201
        assert client.get(STATUS).json()["status"] == "AWAITING_REVIEW"
    assert len(audit_rows(path)) == 3
