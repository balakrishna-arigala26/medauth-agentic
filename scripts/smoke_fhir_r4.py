"""Exercise MedAuth-Agentic against a disposable local FHIR R4 server."""

import argparse
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from medauth.fhir.case_loader import FHIRCaseLoader
from medauth.fhir.case_summary import summarize_case
from medauth.fhir.client import FHIRClient, FHIR_JSON
from medauth.fhir.errors import FHIRHTTPError, FHIRPaginationLimitError


def seed_case(base_url: str, fixtures: list[dict], controls: list[dict]) -> None:
    entries = [
        {
            "resource": resource,
            "request": {
                "method": "PUT",
                "url": f"{resource['resourceType']}/{resource['id']}",
            },
        }
        for resource in [*fixtures, *controls]
    ]
    with httpx.Client(
        base_url=base_url,
        headers={"Content-Type": FHIR_JSON, "Accept": FHIR_JSON},
        timeout=30,
    ) as seed_client:
        response = seed_client.post(
            "", json={"resourceType": "Bundle", "type": "transaction", "entry": entries}
        )
        response.raise_for_status()

    transaction = response.json()
    assert transaction["type"] == "transaction-response"
    statuses = [entry["response"]["status"] for entry in transaction["entry"]]
    assert len(statuses) == len(entries)
    assert all(status.startswith(("200", "201")) for status in statuses), statuses
    print(
        f"PASS transaction: {len(fixtures)} case resources and "
        f"{len(controls)} synthetic controls; {', '.join(statuses)}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="Disposable local FHIR R4 base URL")
    args = parser.parse_args()
    target = urlsplit(args.base_url)
    if target.scheme not in {"http", "https"} or target.hostname not in {
        "127.0.0.1",
        "localhost",
        "::1",
    }:
        parser.error("Use a disposable loopback server for this smoke test.")

    fixture_dir = Path(__file__).resolve().parents[1] / "data" / "synthetic_fhir"
    loader = FHIRCaseLoader(fixture_dir)
    patient_id = "patient-demo-001"
    case_id = "SYN-AUTH-001"
    local_case = loader.load_local_case(patient_id)
    fixtures = [resource for key, resource in local_case.items() if key != "source_mode"]
    second_patient = {"resourceType": "Patient", "id": "smoke-decoy-patient"}
    second_observation = {
        **local_case["observation"],
        "id": "smoke-decoy-observation",
        "subject": {"reference": f"Patient/{second_patient['id']}"},
    }
    second_observation.pop("encounter", None)

    with FHIRClient(args.base_url) as client:
        response = client.get("/metadata")
        response.raise_for_status()
        metadata = response.json()
        assert metadata["resourceType"] == "CapabilityStatement"
        assert metadata["fhirVersion"] == "4.0.1", metadata["fhirVersion"]
        software = metadata["software"]
        print(
            f"PASS capability statement: {metadata['fhirVersion']} "
            f"({software['name']} {software['version']})"
        )

        seed_case(args.base_url, fixtures, [second_patient, second_observation])
        live_case = loader.load_patient_case(client, patient_id)
        assert live_case["source_mode"] == "fhir_api"
        assert {key: live_case[key]["id"] for key in local_case if key != "source_mode"} == {
            key: resource["id"]
            for key, resource in local_case.items()
            if key != "source_mode"
        }
        print("PASS case loader: all seven resource IDs match, source_mode=fhir_api")

        found = client.search_all("Observation", params={"subject": f"Patient/{patient_id}"})
        assert [resource["id"] for resource in found] == [local_case["observation"]["id"]]
        print("PASS patient-scoped search: returned case Observation and excluded second patient's Observation")

        params = {"_id": f"{patient_id},{second_patient['id']}", "_count": "1"}
        first_page = client.search("Patient", params=params)
        assert len(client.extract_resources(first_page)) == 1
        assert any(link["relation"] == "next" for link in first_page["link"])
        found = client.search_all("Patient", params=params, max_pages=2)
        assert len(found) == 2
        assert {resource["id"] for resource in found} == {patient_id, second_patient["id"]}
        print("PASS pagination: two Patient results over two pages, with one per page")

        try:
            client.search_all("Patient", params=params, max_pages=1)
        except FHIRPaginationLimitError as error:
            assert error.max_pages == 1
        else:
            raise AssertionError("Expected incomplete search to raise FHIRPaginationLimitError")
        print("PASS page limit: an incomplete search raises FHIRPaginationLimitError")

        try:
            client.read_resource("Patient", "smoke-nonexistent-patient")
        except FHIRHTTPError as error:
            assert error.metadata["status"] == 404
            assert error.metadata["resourceType"] == "Patient"
            outcome = error.response.json()
            assert outcome["resourceType"] == "OperationOutcome"
            expected_issues = [
                {"severity": issue["severity"], "code": issue["code"]}
                for issue in outcome["issue"]
            ]
            assert expected_issues and error.issues == expected_issues
            print(f"PASS structured HTTP failure: {error.metadata['status']}, issues={error.issues}")
        else:
            raise AssertionError("Expected missing Patient to raise FHIRHTTPError")

    live_summary = summarize_case(live_case, case_id=case_id)
    local_summary = summarize_case(local_case, case_id=case_id)
    assert replace(live_summary, source_mode=local_summary.source_mode) == local_summary
    service = live_summary.requested_service
    assert service is not None and service.value == "Knee MRI"
    assert service.source.resource == f"ServiceRequest/{live_case['service_request']['id']}"
    assert service.source.field_path == "code.text"
    assert live_summary.missing_evidence == ("service_code", "condition_code")
    print("PASS summary: Knee MRI from ServiceRequest.code.text, same note, expected missing codes")


if __name__ == "__main__":
    main()
