from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from .client import FHIRClient


FHIR_RESOURCE_TYPES = {
    "patient": "Patient",
    "condition": "Condition",
    "observation": "Observation",
    "medication_request": "MedicationRequest",
    "encounter": "Encounter",
    "service_request": "ServiceRequest",
    "document_reference": "DocumentReference",
}


class FHIRCaseLoader:
    """Loads a seven-resource synthetic FHIR patient case."""

    def __init__(self, fixture_dir: str | Path) -> None:
        self.fixture_dir = Path(fixture_dir)

    def load_api_case(
        self,
        client: FHIRClient,
        patient_id: str,
    ) -> dict[str, Any]:
        """Load and validate the seven-resource case from the FHIR API."""
        resources: dict[str, Any] = {}

        resources["patient"] = client.read_resource(
            "Patient",
            patient_id,
        )

        for name, resource_type in FHIR_RESOURCE_TYPES.items():
            if resource_type == "Patient":
                continue

            matches = client.search_all(
                resource_type,
                params={"subject": f"Patient/{patient_id}"},
                max_pages=10,
            )

            resources[name] = self._require_single_resource(
                resource_type,
                matches,
            )

        self._validate_resource_case(
            resources,
            patient_id=patient_id,
        )

        return {
            "source_mode": "fhir_api",
            **resources,
        }

    @staticmethod
    def _require_single_resource(
        resource_type: str,
        resources: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Require exactly one resource for the synthetic case."""
        if len(resources) != 1:
            raise ValueError(
                f"Expected exactly one {resource_type} resource, "
                f"found {len(resources)}"
            )

        return resources[0]

    def load_patient_case(
        self,
        client: FHIRClient,
        patient_id: str,
        *,
        allow_local_fallback: bool = False,
    ) -> dict[str, Any]:
        """Load a patient case from the API with an explicit local fallback."""
        try:
            return self.load_api_case(client, patient_id)
        except (httpx.ConnectError, httpx.TimeoutException):
            if not allow_local_fallback:
                raise
            return self.load_local_case(patient_id)

    def load_local_case(self, patient_id: str) -> dict[str, Any]:
        """Load and validate the synthetic case from local JSON fixtures."""
        resources: dict[str, Any] = {}

        for name, expected_type in FHIR_RESOURCE_TYPES.items():
            path = self.fixture_dir / f"{name}.json"

            with path.open("r", encoding="utf-8") as file:
                resource = json.load(file)

            self._validate_resource(resource, expected_type)

            resources[name] = resource

        patient = resources["patient"]

        if patient["id"] != patient_id:
            raise ValueError("Patient ID does not match requested patient")

        self._validate_references(
            resources,
            expected_patient_id=patient_id,
        )
        self._validate_unique_ids(resources)

        return {
            "source_mode": "local_fixture",
            **resources,
        }

    def _validate_resource_case(
        self,
        resources: dict[str, Any],
        *,
        patient_id: str,
    ) -> None:
        """Validate the complete seven-resource FHIR case."""
        for name, expected_type in FHIR_RESOURCE_TYPES.items():
            resource = resources.get(name)

            if resource is None:
                raise ValueError(
                    f"FHIR case is missing required resource: {name}"
                )

            self._validate_resource(resource, expected_type)

        patient = resources["patient"]

        if patient["id"] != patient_id:
            raise ValueError("Patient ID does not match requested patient")

        self._validate_references(
            resources,
            expected_patient_id=patient_id,
        )
        self._validate_unique_ids(resources)

    @staticmethod
    def _validate_resource(
        resource: Any,
        expected_resource_type: str,
    ) -> None:
        if not isinstance(resource, dict):
            raise ValueError("FHIR resource must be a JSON object")

        if resource.get("resourceType") != expected_resource_type:
            raise ValueError(
                f"Expected resourceType {expected_resource_type!r}"
            )

        resource_id = resource.get("id")

        if not isinstance(resource_id, str) or not resource_id:
            raise ValueError("FHIR resource must have a non-empty id")

    @staticmethod
    def _validate_unique_ids(resources: dict[str, Any]) -> None:
        resource_ids = [
            resource["id"]
            for resource in resources.values()
        ]

        if len(resource_ids) != len(set(resource_ids)):
            duplicates = sorted(
                resource_id
                for resource_id in set(resource_ids)
                if resource_ids.count(resource_id) > 1
            )
            raise ValueError(
                f"FHIR case contains duplicate resource IDs: {duplicates}"
            )

    @staticmethod
    def _validate_references(
        resources: dict[str, Any],
        *,
        expected_patient_id: str,
    ) -> None:
        resource_ids = {
            f"{resource['resourceType']}/{resource['id']}"
            for resource in resources.values()
        }

        references = FHIRCaseLoader._collect_references(resources)

        missing = sorted(
            reference
            for reference in references
            if reference.startswith(("Patient/", "Encounter/", "Condition/"))
            and reference not in resource_ids
        )

        if missing:
            raise ValueError(
                f"FHIR case contains references to missing resources: {missing}"
            )

        expected_patient_reference = f"Patient/{expected_patient_id}"

        wrong_patient_references = sorted(
            reference
            for reference in references
            if reference.startswith("Patient/")
            and reference != expected_patient_reference
        )

        if wrong_patient_references:
            raise ValueError(
                "FHIR case contains references to a different patient: "
                f"{wrong_patient_references}"
            )

    @staticmethod
    def _collect_references(resources: dict[str, Any]) -> list[str]:
        references: list[str] = []

        def walk(value: Any) -> None:
            if isinstance(value, dict):
                reference = value.get("reference")
                if isinstance(reference, str):
                    references.append(reference)

                for child in value.values():
                    walk(child)

            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(resources)

        return references
