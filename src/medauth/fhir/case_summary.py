"""Normalize the synthetic knee MRI case into traceable evidence."""

import argparse
import base64
import json
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

from .case_loader import FHIRCaseLoader


@dataclass(frozen=True)
class Source:
    resource: str
    field_path: str


@dataclass(frozen=True)
class Evidence[T]:
    value: T
    source: Source


@dataclass(frozen=True)
class Coding:
    system: str | None
    code: str


@dataclass(frozen=True)
class CaseSummary:
    case_id: str
    patient_reference: str
    source_mode: Literal["local_fixture", "fhir_api"]
    requested_service: Evidence[str] | None
    documented_condition: Evidence[str] | None
    service_codes: tuple[Evidence[Coding], ...]
    condition_codes: tuple[Evidence[Coding], ...]
    mobility_score: Evidence[int] | None
    clinical_notes: tuple[Evidence[str], ...]
    missing_evidence: tuple[str, ...]
    condition_onset: Evidence[str] | None = None
    condition_reason_reference: Evidence[str] | None = None
    condition_onset_conflict: tuple[Source, ...] = ()


def _source(resource: dict[str, Any], path: str) -> Source:
    return Source(f"{resource['resourceType']}/{resource['id']}", path)


def _optional_text(value: Any, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _concept_evidence(
    resource: dict[str, Any],
) -> tuple[Evidence[str] | None, tuple[Evidence[Coding], ...]]:
    resource_type = resource["resourceType"]
    concept = resource.get("code", {})
    if not isinstance(concept, dict):
        raise ValueError(f"{resource_type}.code must be an object")

    text = _optional_text(concept.get("text"), f"{resource_type}.code.text")
    description = Evidence(text, _source(resource, "code.text")) if text else None
    codings = concept.get("coding", [])
    if not isinstance(codings, list):
        raise ValueError(f"{resource_type}.code.coding must be a list")

    codes = []
    for index, coding in enumerate(codings):
        path = f"code.coding[{index}]"
        if not isinstance(coding, dict):
            raise ValueError(f"{resource_type}.{path} must be an object")
        code = _optional_text(coding.get("code"), f"{resource_type}.{path}.code")
        system = _optional_text(coding.get("system"), f"{resource_type}.{path}.system")
        if code is not None:
            codes.append(Evidence(Coding(system, code), _source(resource, path)))
    return description, tuple(codes)


def _clinical_notes(document: dict[str, Any]) -> tuple[Evidence[str], ...]:
    content = document.get("content")
    if not isinstance(content, list) or not content:
        raise ValueError("DocumentReference.content must be a non-empty list")

    notes = []
    for index, entry in enumerate(content):
        path = f"content[{index}].attachment"
        attachment = entry.get("attachment") if isinstance(entry, dict) else None
        if not isinstance(attachment, dict) or not attachment:
            raise ValueError(f"DocumentReference.{path} must be a non-empty object")

        media_type = _optional_text(attachment.get("contentType"), f"{path}.contentType")
        data = _optional_text(attachment.get("data"), f"{path}.data")
        if data is None:
            continue
        if media_type is None:
            raise ValueError(f"DocumentReference.{path}.contentType is required with data")
        if media_type.partition(";")[0].strip().lower() != "text/plain":
            continue

        try:
            note = base64.b64decode("".join(data.split()), validate=True).decode("utf-8")
        except ValueError as error:
            raise ValueError(f"DocumentReference.{path}.data must encode UTF-8 text") from error
        if note.strip():
            notes.append(Evidence(note, _source(document, f"{path}.data")))
    return tuple(notes)


def _condition_onset(condition: dict[str, Any]) -> Evidence[str] | None:
    path = "onsetDateTime"
    onset = condition.get(path)
    if not isinstance(onset, str):
        return None

    # A recorded year or month can also document when the condition began.
    try:
        if re.fullmatch(r"\d{4}(-\d{2})?", onset):
            date.fromisoformat(onset + ("-01-01" if len(onset) == 4 else "-01"))
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", onset):
            date.fromisoformat(onset)
        elif re.match(r"\d{4}-\d{2}-\d{2}T", onset):
            if datetime.fromisoformat(onset).tzinfo is None:
                return None
        else:
            return None
    except ValueError:
        return None
    return Evidence(onset, _source(condition, path))


def _condition_onset_conflict(condition: dict[str, Any]) -> tuple[Source, ...]:
    # FHIR R4 permits a single onset[x] choice, including extension-only primitives.
    choices = ("onsetDateTime", "onsetAge", "onsetPeriod", "onsetRange", "onsetString")
    paths = []
    for choice in choices:
        if condition.get(choice) is not None:
            paths.append(choice)
        elif choice in ("onsetDateTime", "onsetString") and condition.get(f"_{choice}") is not None:
            paths.append(f"_{choice}")
    return tuple(_source(condition, path) for path in paths) if len(paths) > 1 else ()


def _condition_reason_reference(
    service_request: dict[str, Any], condition: dict[str, Any],
) -> Evidence[str] | None:
    condition_reference = f"Condition/{condition['id']}"
    references = service_request.get("reasonReference")
    if isinstance(references, list):
        for index, reference in enumerate(references):
            if isinstance(reference, dict) and reference.get("reference") == condition_reference:
                return Evidence(
                    condition_reference,
                    _source(service_request, f"reasonReference[{index}].reference"),
                )
    return None


def summarize_case(case: dict[str, Any], *, case_id: str) -> CaseSummary:
    """Build a typed summary from the output of FHIRCaseLoader."""
    if not case_id.strip():
        raise ValueError("Case ID must not be blank")
    source_mode = case["source_mode"]
    if source_mode not in ("local_fixture", "fhir_api"):
        raise ValueError("Unknown FHIR case source mode")

    service_request = case["service_request"]
    condition = case["condition"]
    requested_service, service_codes = _concept_evidence(service_request)
    documented_condition, condition_codes = _concept_evidence(condition)
    observation = case["observation"]
    score = observation.get("valueInteger")
    if score is not None and type(score) is not int:
        raise ValueError("Observation.valueInteger must be an integer")
    mobility_score = (
        Evidence(score, _source(observation, "valueInteger"))
        if score is not None
        else None
    )
    clinical_notes = _clinical_notes(case["document_reference"])
    onset_conflict = _condition_onset_conflict(condition)

    evidence = {
        "requested_service": requested_service,
        "documented_condition": documented_condition,
        "service_code": service_codes,
        "condition_code": condition_codes,
        "mobility_score": mobility_score,
        "inline_clinical_note": clinical_notes,
    }
    return CaseSummary(
        case_id=case_id,
        patient_reference=f"Patient/{case['patient']['id']}",
        source_mode=source_mode,
        requested_service=requested_service,
        documented_condition=documented_condition,
        service_codes=service_codes,
        condition_codes=condition_codes,
        mobility_score=mobility_score,
        clinical_notes=clinical_notes,
        missing_evidence=tuple(name for name, item in evidence.items() if not item),
        condition_onset=None if onset_conflict else _condition_onset(condition),
        condition_reason_reference=_condition_reason_reference(service_request, condition),
        condition_onset_conflict=onset_conflict,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-dir", type=Path, default=Path("data/synthetic_fhir"))
    parser.add_argument("--patient-id", default="patient-demo-001")
    parser.add_argument("--case-id", default="SYN-AUTH-001")
    args = parser.parse_args()

    try:
        case = FHIRCaseLoader(args.fixture_dir).load_local_case(args.patient_id)
        summary = summarize_case(case, case_id=args.case_id)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(asdict(summary), indent=2))


if __name__ == "__main__":
    main()
