import json
from pathlib import Path

import httpx
import pytest

from medauth.fhir.case_loader import FHIRCaseLoader
from medauth.fhir.client import FHIRClient
from medauth.fhir.errors import FHIRHTTPError, FHIRPaginationLimitError


FIXTURE_DIR = Path("data/synthetic_fhir")


def test_load_local_case_returns_all_seven_resources():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    case = loader.load_local_case("patient-demo-001")

    assert case["source_mode"] == "local_fixture"

    expected_keys = {
        "patient",
        "condition",
        "observation",
        "medication_request",
        "encounter",
        "service_request",
        "document_reference",
    }

    assert expected_keys.issubset(case.keys())


def test_load_local_case_rejects_wrong_patient_id():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    with pytest.raises(ValueError, match="Patient ID"):
        loader.load_local_case("patient-does-not-exist")


def test_load_local_case_validates_resource_types():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    case = loader.load_local_case("patient-demo-001")

    assert case["patient"]["resourceType"] == "Patient"
    assert case["condition"]["resourceType"] == "Condition"
    assert case["observation"]["resourceType"] == "Observation"
    assert case["medication_request"]["resourceType"] == "MedicationRequest"
    assert case["encounter"]["resourceType"] == "Encounter"
    assert case["service_request"]["resourceType"] == "ServiceRequest"
    assert case["document_reference"]["resourceType"] == "DocumentReference"


def test_load_local_case_rejects_resource_for_different_patient():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    original = (FIXTURE_DIR / "observation.json").read_text(encoding="utf-8")

    modified = original.replace(
        "Patient/patient-demo-001",
        "Patient/patient-demo-999",
    )

    try:
        (FIXTURE_DIR / "observation.json").write_text(
            modified,
            encoding="utf-8",
        )

        with pytest.raises(ValueError, match="patient"):
            loader.load_local_case("patient-demo-001")
    finally:
        (FIXTURE_DIR / "observation.json").write_text(
            original,
            encoding="utf-8",
        )


def test_load_local_case_rejects_existing_but_wrong_patient_reference():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    original_patient = (FIXTURE_DIR / "patient.json").read_text(
        encoding="utf-8"
    )
    original_observation = (
        FIXTURE_DIR / "observation.json"
    ).read_text(encoding="utf-8")

    second_patient = original_patient.replace(
        "patient-demo-001",
        "patient-demo-999",
    )

    modified_observation = original_observation.replace(
        "Patient/patient-demo-001",
        "Patient/patient-demo-999",
    )

    try:
        (FIXTURE_DIR / "patient.json").write_text(
            second_patient,
            encoding="utf-8",
        )
        (FIXTURE_DIR / "observation.json").write_text(
            modified_observation,
            encoding="utf-8",
        )

        with pytest.raises(ValueError, match="patient"):
            loader.load_local_case("patient-demo-001")
    finally:
        (FIXTURE_DIR / "patient.json").write_text(
            original_patient,
            encoding="utf-8",
        )
        (FIXTURE_DIR / "observation.json").write_text(
            original_observation,
            encoding="utf-8",
        )


def test_validate_references_rejects_wrong_patient_reference():
    resources = {
        "patient": {
            "resourceType": "Patient",
            "id": "patient-demo-001",
        },
        "observation": {
            "resourceType": "Observation",
            "id": "observation-demo-001",
            "subject": {
                "reference": "Patient/patient-demo-999",
            },
        },
    }

    with pytest.raises(ValueError, match="patient"):
        FHIRCaseLoader._validate_references(
            resources,
            expected_patient_id="patient-demo-001",
        )

def test_validate_local_case_rejects_duplicate_resource_ids():
    resources = {
        "patient": {
            "resourceType": "Patient",
            "id": "duplicate-001",
        },
        "observation": {
            "resourceType": "Observation",
            "id": "duplicate-001",
            "subject": {
                "reference": "Patient/duplicate-001",
            },
        },
    }

    with pytest.raises(ValueError, match="duplicate"):
        FHIRCaseLoader._validate_unique_ids(resources)


def test_validate_references_rejects_missing_local_reference():
    resources = {
        "patient": {
            "resourceType": "Patient",
            "id": "patient-demo-001",
        },
        "observation": {
            "resourceType": "Observation",
            "id": "observation-demo-001",
            "subject": {
                "reference": "Patient/patient-demo-001",
            },
            "encounter": {
                "reference": "Encounter/encounter-does-not-exist",
            },
        },
    }

    with pytest.raises(ValueError, match="missing resources"):
        FHIRCaseLoader._validate_references(
            resources,
            expected_patient_id="patient-demo-001",
        )


def test_load_api_case_returns_all_seven_resources():
    search_requests: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path

        if path == "/Patient/patient-demo-001":
            resource = (FIXTURE_DIR / "patient.json").read_text(
                encoding="utf-8"
            )
            return httpx.Response(
                200,
                headers={"Content-Type": "application/fhir+json"},
                content=resource,
            )

        resource_type = path.strip("/")

        fixture_name = {
            "Condition": "condition",
            "Observation": "observation",
            "MedicationRequest": "medication_request",
            "Encounter": "encounter",
            "ServiceRequest": "service_request",
            "DocumentReference": "document_reference",
        }.get(resource_type)

        if fixture_name is None:
            return httpx.Response(404)

        search_requests.append(
            (resource_type, request.url.params.get("subject"))
        )

        resource = (FIXTURE_DIR / f"{fixture_name}.json").read_text(
            encoding="utf-8"
        )

        return httpx.Response(
            200,
            headers={"Content-Type": "application/fhir+json"},
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "entry": [
                    {
                        "resource": json.loads(resource),
                    }
                ],
            },
        )

    transport = httpx.MockTransport(handler)

    client = FHIRClient(
        "https://fhir.example.test",
        transport=transport,
    )

    loader = FHIRCaseLoader(FIXTURE_DIR)

    case = loader.load_api_case(
        client,
        "patient-demo-001",
    )

    assert case["source_mode"] == "fhir_api"

    expected_keys = {
        "patient",
        "condition",
        "observation",
        "medication_request",
        "encounter",
        "service_request",
        "document_reference",
    }

    assert expected_keys.issubset(case.keys())

    assert case["patient"]["id"] == "patient-demo-001"
    assert case["condition"]["id"] == "condition-demo-001"
    assert case["observation"]["id"] == "observation-demo-001"
    assert case["medication_request"]["id"] == "medication-request-demo-001"
    assert case["encounter"]["id"] == "encounter-demo-001"
    assert case["service_request"]["id"] == "service-request-demo-001"
    assert case["document_reference"]["id"] == "document-reference-demo-001"
    assert case["condition"]["subject"]["reference"] == "Patient/patient-demo-001"
    assert case["observation"]["subject"]["reference"] == "Patient/patient-demo-001"
    assert case["medication_request"]["subject"]["reference"] == "Patient/patient-demo-001"
    assert case["encounter"]["subject"]["reference"] == "Patient/patient-demo-001"
    assert case["service_request"]["subject"]["reference"] == "Patient/patient-demo-001"
    assert case["document_reference"]["subject"]["reference"] == "Patient/patient-demo-001"

    assert search_requests == [
        ("Condition", "Patient/patient-demo-001"),
        ("Observation", "Patient/patient-demo-001"),
        ("MedicationRequest", "Patient/patient-demo-001"),
        ("Encounter", "Patient/patient-demo-001"),
        ("ServiceRequest", "Patient/patient-demo-001"),
        ("DocumentReference", "Patient/patient-demo-001"),
    ]

def test_load_patient_case_falls_back_on_connect_error():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    class FailingClient:
        def read_resource(self, resource_type, resource_id):
            raise httpx.ConnectError("FHIR server unavailable")

    result = loader.load_patient_case(
        FailingClient(),
        "patient-demo-001",
        allow_local_fallback=True,
    )

    assert result["source_mode"] == "local_fixture"
    assert result["patient"]["id"] == "patient-demo-001"
    assert len(result) == 8

def test_load_patient_case_falls_back_on_timeout():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    class FailingClient:
        def read_resource(self, resource_type, resource_id):
            raise httpx.ReadTimeout("FHIR server timed out")

    result = loader.load_patient_case(
        FailingClient(),
        "patient-demo-001",
        allow_local_fallback=True,
    )

    assert result["source_mode"] == "local_fixture"
    assert result["patient"]["id"] == "patient-demo-001"
    assert len(result) == 8


@pytest.mark.parametrize("status_code", [401, 403])
def test_load_patient_case_does_not_fall_back_on_auth_failure(status_code):
    loader = FHIRCaseLoader(FIXTURE_DIR)

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code)

    with FHIRClient(
        "https://fhir.example.test", transport=httpx.MockTransport(respond)
    ) as client:
        with pytest.raises(FHIRHTTPError) as caught:
            loader.load_patient_case(client, "patient-demo-001", allow_local_fallback=True)

    assert caught.value.response.status_code == status_code


def test_load_patient_case_rejects_incomplete_search_with_one_match():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/Patient/patient-demo-001":
            return httpx.Response(
                200, json={"resourceType": "Patient", "id": "patient-demo-001"}
            )

        assert request.url.path == "/Condition"
        page = int(request.url.params.get("page", "1"))
        entries = [{"resource": {"resourceType": "Condition", "id": "condition-demo-001"}}]
        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "type": "searchset",
                "entry": entries if page == 1 else [],
                "link": [{"relation": "next", "url": f"/Condition?page={page + 1}"}],
            },
        )

    with FHIRClient(
        "https://fhir.example.test", transport=httpx.MockTransport(respond)
    ) as client:
        with pytest.raises(FHIRPaginationLimitError):
            loader.load_patient_case(client, "patient-demo-001", allow_local_fallback=True)


def test_load_patient_case_does_not_fall_back_by_default():
    loader = FHIRCaseLoader(FIXTURE_DIR)

    class FailingClient:
        def read_resource(self, resource_type, resource_id):
            raise httpx.ConnectError("FHIR server unavailable")

    with pytest.raises(httpx.ConnectError, match="FHIR server unavailable"):
        loader.load_patient_case(
            FailingClient(),
            "patient-demo-001",
        )
