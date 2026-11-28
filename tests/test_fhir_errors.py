import httpx

from medauth.fhir.errors import (
    parse_operation_outcome,
    safe_response_metadata,
)

def test_operation_outcome_extracts_only_severity_and_code():
    payload = {
        "resourceType": "OperationOutcome",
        "issue": [
            {
                "severity": "error",
                "code": "invalid",
                "diagnostics": "Sensitive patient information",
            },
            {
                "severity": "warning",
                "code": "processing",
            },
        ],
    }

    result = parse_operation_outcome(payload)

    assert result == [
        {"severity": "error", "code": "invalid"},
        {"severity": "warning", "code": "processing"},
    ]
    assert "diagnostics" not in str(result)
    assert "Sensitive patient information" not in str(result)

def test_operation_outcome_rejects_malformed_or_unexpected_data():
    assert parse_operation_outcome(None) == []
    assert parse_operation_outcome([]) == []
    assert parse_operation_outcome({"resourceType": "Patient"}) == []

    result = parse_operation_outcome(
        {
            "resourceType": "OperationOutcome",
            "issue": [
                {"severity": "unknown", "code": "invalid"},
                {"severity": "error", "code": "bad code!"},
                {"severity": "error"},
                "not-an-issue",
            ],
        }
    )

    assert result == []

def test_safe_metadata_keeps_only_validated_fields():
    response = httpx.Response(
        400,
        headers={"X-Request-Id": "req-123:abc"},
        json={"resourceType": "OperationOutcome"},
    )

    metadata = safe_response_metadata(
        response,
        {
            "resourceType": "OperationOutcome",
            "issue": [
                {
                    "severity": "error",
                    "code": "invalid",
                    "diagnostics": "Sensitive patient information",
                }
            ],
        },
    )

    assert metadata == {
        "status": 400,
        "resourceType": "OperationOutcome",
        "request_id": "req-123:abc",
    }
    assert "diagnostics" not in str(metadata)
    assert "Sensitive patient information" not in str(metadata)

def test_safe_metadata_rejects_invalid_request_id_and_resource_type():
    response = httpx.Response(
        500,
        headers={"X-Request-Id": "bad request id!"},
    )

    metadata = safe_response_metadata(
        response,
        {"resourceType": "../Patient"},
    )

    assert metadata == {"status": 500}
