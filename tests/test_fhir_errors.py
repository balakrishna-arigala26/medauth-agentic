import httpx
import pytest

from medauth.fhir.client import FHIRClient
from medauth.fhir.errors import (
    FHIRHTTPError,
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


@pytest.mark.parametrize("operation", ["read", "search", "next_page"])
def test_client_exposes_safe_fhir_error_metadata(operation):
    request_paths = []

    def respond(request: httpx.Request) -> httpx.Response:
        request_paths.append(request.url.path)
        if operation == "next_page" and len(request_paths) == 1:
            return httpx.Response(
                200,
                json={
                    "resourceType": "Bundle",
                    "type": "searchset",
                    "link": [{"relation": "next", "url": "/Patient?page=2"}],
                },
            )
        return httpx.Response(
            400,
            headers={"X-Request-Id": "request-123"},
            json={
                "resourceType": "OperationOutcome",
                "issue": [
                    {"severity": "error", "code": "invalid", "diagnostics": "Synthetic detail"}
                ],
            },
        )

    with FHIRClient("https://fhir.example.test", transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(FHIRHTTPError) as caught:
            if operation == "read":
                client.read_resource("Patient", "synthetic-001")
            elif operation == "search":
                client.search("Patient")
            else:
                client.search_all("Patient")

    assert len(request_paths) == (2 if operation == "next_page" else 1)
    error = caught.value
    assert isinstance(error, httpx.HTTPStatusError)
    assert error.response.status_code == 400
    assert error.metadata == {"status": 400, "resourceType": "Patient", "request_id": "request-123"}
    assert error.issues == [{"severity": "error", "code": "invalid"}]
    assert str(error) == "FHIR request failed with HTTP 400"


def test_non_json_http_error_still_exposes_status_and_resource_type():
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="Synthetic upstream failure", headers={"X-Request-Id": "bad id!"})

    with FHIRClient("https://fhir.example.test", transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(FHIRHTTPError) as caught:
            client.read_resource("Patient", "synthetic-001")

    assert caught.value.metadata == {"status": 403, "resourceType": "Patient"}
    assert caught.value.issues == []
    assert str(caught.value) == "FHIR request failed with HTTP 403"
