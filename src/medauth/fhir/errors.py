import re
from collections.abc import Mapping

import httpx

VALID_SEVERITIES = {
    "fatal",
    "error",
    "warning",
    "information",
}

ISSUE_CODE_PATTERN = re.compile(r"[A-Za-z0-9.-]{1,64}")
RESOURCE_TYPE_PATTERN = re.compile(r"[A-Z][A-Za-z0-9]{0,63}")
REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,128}")

def parse_operation_outcome(payload: object) -> list[dict[str, str]]:
    """Extract only validated severity and code fields from a FHIR outcome."""
    if not isinstance(payload, Mapping):
        return []

    if payload.get("resourceType") != "OperationOutcome":
        return []

    issues = payload.get("issue")
    if not isinstance(issues, list):
        return []

    safe_issues = []

    for issue in issues:
        if not isinstance(issue, Mapping):
            continue

        severity = issue.get("severity")
        code = issue.get("code")

        if not isinstance(severity, str) or severity not in VALID_SEVERITIES:
            continue

        if (
            not isinstance(code, str)
            or re.fullmatch(ISSUE_CODE_PATTERN, code) is None
        ):
            continue

        # Deliberately exclude diagnostics and other potentially sensitive fields.
        safe_issues.append({"severity": severity, "code": code})

    return safe_issues

def safe_response_metadata(
    response: httpx.Response,
    payload: object | None = None,
) -> dict[str, str | int]:
    """Return allowlisted response metadata, never the response body."""
    metadata: dict[str, str | int] = {
        "status": response.status_code,
    }

    if isinstance(payload, Mapping):
        resource_type = payload.get("resourceType")

        if (
            isinstance(resource_type, str)
            and re.fullmatch(RESOURCE_TYPE_PATTERN, resource_type) is not None
        ):
            metadata["resourceType"] = resource_type

    request_id = response.headers.get("X-Request-Id")

    if (
        request_id is not None
        and re.fullmatch(REQUEST_ID_PATTERN, request_id) is not None
    ):
        metadata["request_id"] = request_id

    return metadata
