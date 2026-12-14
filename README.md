# MedAuth-Agentic

**A prior authorization evidence review prototype built with Python, FastAPI, LangGraph and SQLite.**

A reviewer opens a knee MRI request. The order names the scan and links to a condition, but the record says nothing about when symptoms began. Which checklist item needs follow-up, and where did the other findings come from?

MedAuth-Agentic compares seven synthetic FHIR R4 resources with a fictional policy. It cites the supporting fields, flags missing evidence and pauses for a human reviewer. A completed review records the reviewer's response. It has no effect on coverage or care.

[Four-minute demo](docs/demo.md) · [API example](docs/review_example.json) · [Developer guide](docs/guide.md) · [GitHub Actions](https://github.com/balakrishna-arigala26/medauth-agentic/actions/workflows/ci.yml)

## Explore the Streamlit dashboard

Compare missing, documented and conflicting onset dates. Expand the JSON to see the policy and FHIR references, then simulate a review. Each browser session uses a separate in-memory LangGraph checkpoint. Switching scenarios resets the case. The dashboard accepts no uploads and runs independently of the local API database.

```bash
uv run --locked --extra dashboard streamlit run dashboard/app.py
```

## Try the case

From the repository root with [uv](https://docs.astral.sh/uv/) and Python 3.12, run the following command.

```bash
uv run --locked python scripts/demo_review.py
```

The script calls FastAPI in process, reopens a temporary SQLite database, simulates a reviewer requesting more information, and tries a duplicate review. It needs no API key, model download or running server. Add `--json` to inspect the full exchange.

| Policy criterion | Finding | Source or follow-up |
|---|---|---|
| Requested service | `MET` | [ServiceRequest](data/synthetic_fhir/service_request.json) → `code.text` |
| Clinical reason | `MET` | The order’s `reasonReference[0]` points to [Condition](data/synthetic_fhir/condition.json) → `code.text` |
| Symptom timing | `INSUFFICIENT_EVIDENCE` | Ask when symptoms started or how long they lasted. |

Missing timing leaves the criterion unresolved. The software cannot infer a negative finding from an absent date.

## Run the interactive API

With Docker and Compose installed, start the service and open [Swagger UI](http://127.0.0.1:8000/docs).

```bash
docker compose up --build --wait
curl -sS http://127.0.0.1:8000/prior-auth/submit \
  -H 'Content-Type: application/json' \
  -d '{"request_id":"SYN-001","patient_reference":"Patient/patient-demo-001"}'
```

The first submission returns HTTP 201. These fields come from the draft response.

```json
{
  "request_id": "SYN-001",
  "status": "AWAITING_REVIEW",
  "recommendation": "NEEDS_MORE_INFORMATION",
  "missing_information": [
    "Provide documentation of when the knee symptoms started or how long they lasted."
  ]
}
```

Read the draft with `GET /prior-auth/SYN-001/status`. Record a reviewer action with the following command.

```bash
curl -sS http://127.0.0.1:8000/prior-auth/SYN-001/review \
  -H 'Content-Type: application/json' \
  -d '{"decision":"REQUEST_MORE_INFORMATION","comment":"Please document symptom onset."}'
```

The status changes to `COMPLETED`. The original recommendation and citations remain visible. Reusing the same ID or reviewing twice returns HTTP 409. Use a fresh ID for each run. Stop with `docker compose down` to retain the local database volume.

[Run without Docker](docs/guide.md#run-the-day-17-api) · [Test Docker recovery](docs/guide.md#day-20-local-docker-demo) · [Inspect audit events](docs/workflow_audit.md)

## How the review works

```mermaid
flowchart TD
    A[FastAPI submission] --> B[Validate and load synthetic FHIR case]
    F[Seven local FHIR resources] --> B
    B --> C[Select matching policy and version]
    P[Policy JSON] --> C
    C --> D[Apply evidence rules and validate citations]
    D --> E[Cited draft or request for information]
    B -->|Service missing| E
    C -->|No applicable policy| E
    E --> H{Pause for human review}
    R[Reviewer action via FastAPI] --> H
    H -->|Resume saved thread| I[Completed review]
    B -->|Source failure| X[Structured failure]
    E -.-> S[(SQLite checkpoints and audit events)]
    I -.-> S
    X -.-> S
    classDef review fill:#fef3c7,stroke:#a16207,color:#422006
    class H review
```

The [LangGraph workflow](src/medauth/workflow/graph.py) routes cases through a keyword lookup, policy and version checks, and [deterministic evidence rules](src/medauth/evidence_review.py). Pydantic validates each finding against the retrieved policy text. SQLite commits the checkpoint and audit events together so an audit write failure rolls back the action.

## What the tests measure

| Check | Result | Scope |
|---|---|---|
| [Python CI](https://github.com/balakrishna-arigala26/medauth-agentic/actions/runs/49258799777) | Passed on `cf84115` | Locked install, Ruff lint and formatting, synthetic pytest suite |
| Clean Python 3.12 environment | 135 passed, 3 optional tests skipped | FHIR parsing, retrieval, workflow routing, API failures, review and recovery |
| [Docker smoke test](scripts/smoke_docker.py) | Two container replacements passed | Restored a pending draft and then a completed review using the same volume |

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked --extra dashboard python -m pytest -q -rs
```

### Separate retrieval experiment

The [policy search experiment](src/medauth/policy_qa.py) compares keyword, BM25, MiniLM and hybrid retrieval on [13 labeled questions](data/synthetic_policy_evaluation.json) across two fictional policies. The API runs independently of MiniLM.

Hybrid retrieval matched **10 of 13** raw expectations. After service filtering and citation checks, it matched **13 of 13** expected replies, including all **6** required abstentions. For example, a shoulder MRI query initially surfaced knee MRI text. The service check withheld that citation. These small, fixed examples measure behavior on the supplied fixtures only.

[Evaluation method and all four results](docs/guide.md#evaluation-results) · [Optional model setup](docs/guide.md#run-the-day-9-vector-search)

## Scope and next steps

- Use only fictional data on localhost. Anyone with API access can read or review a request. Checkpoints can contain evidence and comments even though audit events omit them.
- The review rules cover one knee MRI policy. The hearing policy is a search example. The workflow does not interpret free-text timing, contact a payer, or connect to a live EHR.
- The single-worker demo has no production authorization or compliance assessment. Next steps include authenticated case assignments, additional policy versions and an independently labeled evaluation set.

[Project roadmap](ROADMAP.md) · [Privacy notes](docs/privacy_and_standards.md) · [Demo and interview notes](docs/demo.md)

**Balakrishna Arigala** · [GitHub](https://github.com/balakrishna-arigala26) · [LinkedIn](https://www.linkedin.com/in/balakrishna-arigala/)
