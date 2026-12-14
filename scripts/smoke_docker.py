"""Build and verify the local demo in a disposable Compose project."""

import json
import os
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    project = f"medauth-smoke-{uuid4().hex[:12]}"

    def compose(*args: str) -> str:
        return subprocess.run(
            ["docker", "compose", "-f", "compose.yaml", "-p", project, *args],
            cwd=ROOT,
            env={**os.environ, "MEDAUTH_PORT": "0"},
            stdout=subprocess.PIPE,
            text=True,
            check=True,
        ).stdout.strip()

    def start() -> str:
        compose("up", "-d", "--no-build", "--force-recreate", "--wait", "--wait-timeout", "90")
        address = compose("port", "api", "8000")
        if not address.startswith("127.0.0.1:"):
            raise RuntimeError("Expected a loopback-only port")
        return f"http://{address}"

    def request(path: str, payload: dict | None = None) -> dict:
        body = json.dumps(payload).encode() if payload else None
        req = Request(base + path, data=body, headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=15) as response:
            return json.load(response)

    compose("build", "api")
    try:
        base = start()
        assert request("/health") == {"status": "ok"}
        assert compose("exec", "-T", "api", "id", "-u") == "10001"
        draft = request(
            "/prior-auth/submit",
            {"request_id": "SYN-DOCKER", "patient_reference": "Patient/patient-demo-001"},
        )
        assert draft["status"] == "AWAITING_REVIEW"
        assert draft["recommendation"] == "NEEDS_MORE_INFORMATION"
        assert draft["findings"]

        base = start()
        assert request("/prior-auth/SYN-DOCKER/status") == draft
        decision = {"decision": "REQUEST_MORE_INFORMATION", "comment": "Please document onset."}
        result = request("/prior-auth/SYN-DOCKER/review", decision)
        assert result == {**draft, "status": "COMPLETED", "reviewer_decision": decision}

        base = start()
        assert request("/prior-auth/SYN-DOCKER/status") == result
        print("Verified non-root API, pending draft and completed review across two replacements.")
    finally:
        compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
