"""Replay a synthetic knee MRI review against an isolated FastAPI app."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from medauth.api import create_app


def run_demo(db_path: Path) -> dict:
    submission = {"request_id": "SYN-DEMO-001", "patient_reference": "Patient/patient-demo-001"}
    review = {"decision": "REQUEST_MORE_INFORMATION", "comment": "Please document symptom onset."}
    path = f"/prior-auth/{submission['request_id']}"

    with TestClient(create_app(db_path=db_path)) as client:
        draft = client.post("/prior-auth/submit", json=submission).raise_for_status().json()
        if draft["status"] != "AWAITING_REVIEW" or draft["recommendation"] != "NEEDS_MORE_INFORMATION":
            raise RuntimeError("Unexpected result for the missing-onset fixture")

    with TestClient(create_app(db_path=db_path)) as client:
        if client.get(f"{path}/status").raise_for_status().json() != draft:
            raise RuntimeError("Draft changed when the API reopened the database")
        completed = client.post(f"{path}/review", json=review).raise_for_status().json()
        if completed != {**draft, "status": "COMPLETED", "reviewer_decision": review}:
            raise RuntimeError("Review did not preserve the original findings")
        duplicate = client.post(f"{path}/review", json=review)
        if duplicate.status_code != 409:
            raise RuntimeError("Expected a conflict for a duplicate review")

    return {"submission": submission, "draft": draft, "review": review, "completed": completed}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print complete request and response bodies")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        result = run_demo(Path(directory) / "demo.sqlite3")

    if args.json:
        print(json.dumps(result, indent=2))
        return

    draft = result["draft"]
    print(f"{draft['request_id']} | Knee MRI | {draft['status']}")
    for finding in draft["findings"]:
        print(f"  {finding['policy']['criterion_id']:<20} {finding['status']}")
        for evidence in finding["evidence"]:
            source = evidence["source"]
            print(f"    {source['resource']} → {source['field_path']}")
    print(draft["recommendation"], *draft["missing_information"], sep="\n")
    print("Reopened SQLite and verified the saved draft.")
    print(f"Simulated reviewer → {result['review']['decision']} → {result['completed']['status']}")
    print("Original citations preserved. Duplicate review rejected (HTTP 409).")


if __name__ == "__main__":
    main()
