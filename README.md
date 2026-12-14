# MedAuth-Agentic 🏥🤖

**An AI-assisted healthcare prior-authorization evidence-review copilot — a learning project in development.**

MedAuth-Agentic explores how healthcare domain knowledge, structured healthcare data, information retrieval, and agentic workflows can support the review of prior-authorization documentation.

The project is being developed incrementally using **synthetic healthcare data only**.

> **Current status (14 December 2026)** — [Day 20 Docker packaging](#day-20-local-docker-demo) passed local recovery tests. The [local FastAPI demo](#run-the-day-17-api) supports submission, status checks and human review. SQLite saves [checkpoints and audit events](docs/workflow_audit.md). [Run the quality checks](#day-19-quality-checks). [Project roadmap](ROADMAP.md)

---

## 🎯 Project Objectives

- Represent healthcare information using structured FHIR R4 resources.
- Identify evidence requirements from synthetic prior-authorization policies.
- Compare available case documentation against individual policy criteria.
- Preserve source references so findings can be traced to supporting evidence.
- Flag missing information and use `INSUFFICIENT_EVIDENCE` when available documentation does not support a conclusion.
- Design human-review checkpoints for consequential determinations.
- Evaluate retrieval quality, correctness, and safe handling of uncertainty.

---

## 🧰 Current and Planned Technology Stack

| Technology | Intended purpose |
|---|---|
| **Python** | Core application development and type hints |
| **FHIR R4** | Structured healthcare data representation and exchange |
| **`httpx`** | FHIR reads and search, tested with mocked HTTP responses |
| **Python dataclasses** | Typed internal case summary with FHIR source references |
| **`fhir.resources`** | Planned option for FHIR resource validation, subject to R4 compatibility |
| **Pydantic v2** | Input validation and data normalization |
| **SQLite** | Local SQL exercise with the knee MRI summary. The local API persists checkpoints and audit metadata. |
| **Microsoft Presidio** | Demonstrate sensitive-information detection and redaction on synthetic text |
| **Hybrid RAG** | Combine `rank-bm25` keyword search with `ChromaDB` vector retrieval |
| **LangGraph** | Orchestrate workflow steps and human-review checkpoints |
| **FastAPI** | Expose application functionality through REST API endpoints |
| **Pytest** | Automated unit, retrieval, and API testing |

**Implemented for the local demo** — Python 3.12, dataclasses, `httpx`, pytest, and the SQLite practice database.

---

## 🏗️ Planned Core Workflow

1. **Load case:** Load a synthetic prior-authorization request and associated healthcare resources.
2. **Validate and normalize:** Validate inputs and normalize case data.
3. **Privacy demonstration:** Run synthetic text through a sensitive-information detection and redaction demonstration.
4. **Hybrid retrieval:** Retrieve relevant sections from synthetic payer-policy documents using keyword search and dense-vector retrieval.
5. **Evaluate criteria:** Compare case documentation against policy requirements.
6. **Structured output:** Classify each criterion as `MET`, `NOT_MET`, or `INSUFFICIENT_EVIDENCE`, with source references where available.
7. **Human review:** Design a workflow checkpoint for human review of uncertain or consequential findings.
8. **Audit and persistence:** Store case state and appropriately minimized metadata, subject to implementation and testing.

> **Safety principles:** The system is designed not to invent clinical facts, coding information, policy requirements, or supporting evidence. These principles must be verified through implementation and testing; they are not a guarantee of error-free behavior.

---

## 📚 Learning Roadmap and Status

| Phase | Focus area | Status |
|---|---|---|
| **Phase 1** | Healthcare domain, privacy, terminology, and standards | **Completed — learning and documentation** |
| **Phase 2** | FHIR resources, APIs, validation, SQL, and HL7 v2/X12 orientation | **Complete — Days 4–7** |
| **Phase 3** | Retrieval-Augmented Generation (RAG) and retrieval evaluation | **Complete — Days 8–11** |
| **Phase 4** | LangGraph workflow and human review | **Complete — Days 12–16** |
| **Phase 5** | API, persistence, quality, and delivery | **In progress — Day 20 complete locally** |


---

## 🩺 Day 4: Synthetic FHIR R4 Resources

**Status: Completed — basic structural and reference checks passed.**

The following fictional FHIR R4 resource examples are available in
`data/synthetic_fhir/`:

| File | Resource type | Purpose |
|---|---|---|
| `patient.json` | `Patient` | Basic synthetic patient details |
| `encounter.json` | `Encounter` | A healthcare encounter |
| `condition.json` | `Condition` | A documented condition |
| `observation.json` | `Observation` | A clinical observation or measurement |
| `medication_request.json` | `MedicationRequest` | A medication order/request |
| `service_request.json` | `ServiceRequest` | A requested service or procedure |
| `document_reference.json` | `DocumentReference` | A reference to supporting documentation |

The integrated basic check confirmed that all seven files load, expected resource
types and unique IDs are present, and local resource references resolve.

**Validation scope:** These checks are introductory structural/reference checks.
They do not establish full conformance with the official FHIR R4 specification.

---

## Run the Day 6 knee MRI example

This demo shows how a reviewer can trace a knee MRI request back to its source record and see which information is missing.

In the fictional case, the summary found “Knee MRI” in the original service request and flagged two gaps for follow-up. The record described the scan and the patient's knee pain in words, but it was missing the codes that identify the requested service and the condition.

From the repository root, use [uv](https://docs.astral.sh/uv/) with Python 3.12 or later.

```bash
uv sync --locked
uv run --locked python -m medauth.fhir.case_summary
uv run --locked python -m pytest -q
```

The demo loads Alex Example's synthetic case `SYN-AUTH-001` from the local fixtures and prints JSON. Each observed value carries a resource ID and field path. For example, `Knee MRI` comes from `ServiceRequest/service-request-demo-001` at `code.text`. The inline note comes from `DocumentReference/document-reference-demo-001` at `content[0].attachment.data`. The summary lists the absent service and condition codes under `missing_evidence`.

The fictional policy also calls for documentation of when the knee symptoms began or how long they have lasted. The Day 8 evidence review checks this policy criterion. [Case and evidence checklist](docs/prior_authorization_criteria_checklist.md)

### Practice SQL with the same case

From the repository root, create a temporary database and run the queries with Python's built-in SQLite shell.

```bash
practice_dir=$(mktemp -d)
uv run --locked python scripts/seed_sql_practice.py "$practice_dir/case.db"
uv run --locked python -m sqlite3 "$practice_dir/case.db" < docs/sql_practice.sql
```

The seed script reads the current typed summary into `cases` and `missing_evidence`. The case ID links the tables, and the composite primary key keeps each evidence flag unique per case. Rerunning the seed refreshes that case and its flags in one transaction.

In [the SQL exercise](docs/sql_practice.sql), `SELECT` shows the stored case, `WHERE` and `ORDER BY` list its flags alphabetically, `GROUP BY` counts two flags, and `LEFT JOIN` attaches them to the `Knee MRI` row. Expect `condition_code` and `service_code`.

### Validate the fixtures against FHIR R4

Download `validator_cli.jar` from the HL7 Validator 6.9.12 release and set `FHIR_VALIDATOR_JAR` to its local path. Run the validator from the repository root. [HL7 Validator release](https://github.com/hapifhir/org.hl7.fhir.core/releases/tag/6.9.12)

```bash
java -jar "$FHIR_VALIDATOR_JAR" data/synthetic_fhir -version 4.0.1 -tx n/a
```

The validator loads the base R4 definitions and checks the instance structure, field types, cardinalities, and computable rules. `-tx n/a` disables the remote terminology service. The first run may need to fetch definition packages if they are absent from the local cache. [FHIR R4 validation](https://hl7.org/fhir/R4/validation.html)

All seven fixtures passed both the base R4 JSON Schema check and the HL7 CLI with **zero errors**. The CLI reported nine best-practice warnings for missing narratives and for the observation's optional performer and effective time. It also reported that the attachment's MIME type could not be checked without a terminology server. The CLI rejected the patient's `example.org` identifier namespace on the first run. The fixture now uses a stable synthetic `urn:uuid` namespace.

### Live FHIR R4 smoke-test results

On 29 November 2026, Alex Example's synthetic knee MRI case passed a smoke test over HTTP against a disposable local HAPI FHIR 8.8.0 server (`hapiproject/hapi:v8.8.0-1`). The server was bound to localhost and stopped after the test. [HAPI FHIR server documentation](https://hapifhir.io/hapi-fhir/docs/server_jpa/get_started.html)

#### Rerun the live smoke test

From the repository root, use Bash with Docker, curl, and uv installed. The commands start a fresh HAPI server on an available localhost port, wait for it to respond, run the [smoke-test script](scripts/smoke_fhir_r4.py), and stop the container on exit.

```bash
uv sync --locked
```

```bash
(
  set -eu
  docker_cmd=(docker)
  hapi_id=$("${docker_cmd[@]}" run --detach --rm \
    --publish 127.0.0.1::8080 hapiproject/hapi:v8.8.0-1)
  trap '"${docker_cmd[@]}" stop "$hapi_id" >/dev/null' EXIT

  hapi_address=$("${docker_cmd[@]}" port "$hapi_id" 8080/tcp)
  fhir_url="http://${hapi_address}/fhir"
  printf 'Waiting for HAPI FHIR at %s\n' "$fhir_url"

  if ! curl --fail --silent --show-error --output /dev/null \
    --connect-timeout 2 --max-time 5 \
    --retry 60 --retry-all-errors --retry-delay 2 --retry-max-time 180 \
    "$fhir_url/metadata"; then
    "${docker_cmd[@]}" logs --tail 60 "$hapi_id"
    exit 1
  fi

  uv run --locked python scripts/smoke_fhir_r4.py "$fhir_url"
)
```

If Docker reports a socket permission error and your setup normally uses `sudo docker`, change `docker_cmd=(docker)` to `docker_cmd=(sudo docker)`.

Expect these eight `PASS` lines. Individual transaction entries may show `200 OK` or `201 Created`. The script verifies that the client preserves the issue details returned by the server. HAPI returned `processing` for the deliberately missing patient in the recorded run.

```text
PASS capability statement: 4.0.1 (HAPI FHIR Server 8.8.0)
PASS transaction: 7 case resources and 2 synthetic controls; 200 OK, 200 OK, 200 OK, 200 OK, 200 OK, 200 OK, 200 OK, 200 OK, 200 OK
PASS case loader: all seven resource IDs match, source_mode=fhir_api
PASS patient-scoped search: returned case Observation and excluded second patient's Observation
PASS pagination: two Patient results over two pages, with one per page
PASS page limit: an incomplete search raises FHIRPaginationLimitError
PASS structured HTTP failure: 404, issues=[{'severity': 'error', 'code': 'processing'}]
PASS summary: Knee MRI from ServiceRequest.code.text, same note, expected missing codes
```

#### What the live test verified

| Check | Observed result |
|---|---|
| Server capabilities | `GET /metadata` returned a `CapabilityStatement` advertising FHIR `4.0.1`. |
| Seed and retrieve the case | One FHIR transaction loaded all seven case resources and two synthetic controls. The case loader retrieved all seven expected IDs with `source_mode=fhir_api`. |
| Patient-scoped search | The observation search returned Alex's observation and excluded the second patient's observation. |
| Pagination and page limit | Two matching patients were returned across two pages. A one-page limit raised `FHIRPaginationLimitError`. |
| Structured HTTP error | A missing patient returned HTTP `404`. The client preserved the FHIR issue code `processing` sent by the server. |
| Summary parity | The live and fixture summaries agreed on evidence values, source fields, and missing evidence. Both traced `Knee MRI` to `ServiceRequest.code.text` and reported the missing service and condition codes. |

The Python test suite also passed all 49 tests. This smoke test covered local synthetic reads and searches. Deployment against an EHR or payer endpoint requires environment-specific integration testing.

---

## Run the Day 8 evidence review

From the repository root, try the policy search and enter `knee` or `hearing` when prompted.

```bash
python3 read_policy.py
```

Each checklist item is a search result with a policy ID, version, section, and criterion ID. The search ranks items by the number of different words they share with the query.

Run the full review against Alex Example's local FHIR case.

```bash
uv run --locked python -m medauth.evidence_review
```

1. The review reads the requested service from the typed case summary and searches for that service in the policy files.
2. It checks that the policy matches the requested service and has implemented review rules. The hearing test policy is included for search practice.
3. It checks each knee MRI criterion and records the policy citation and any supporting FHIR resource and field path. Alex's service and linked clinical reason are documented. The symptom-timing finding is `INSUFFICIENT_EVIDENCE`, so the case status is `NEEDS_MORE_INFORMATION`.

The timing rule recognizes a structured FHIR `Condition.onsetDateTime` on the linked condition. If timing is available only in a clinical note, a reviewer must read the note. The review reports documentation findings for the fictional checklist. `READY_FOR_REVIEW` means all three checklist items have evidence for a reviewer to inspect.

Run the automated checks, including the labeled search examples and a test case with a documented onset date.

```bash
uv run --locked python -m pytest -q tests/test_evidence_review.py
```

---

## Run the Day 9 vector search

From the repository root, use the project's `.venv`. If you need to set up the Day 9 runtime on another Linux machine, install the verified CPU packages once.

```bash
uv sync --locked
uv pip install --python .venv/bin/python --index https://download.pytorch.org/whl/cpu \
  'torch==2.15.0' 'sentence-transformers==5.7.0'
```

The model runs on your computer. If its files are missing from your Hugging Face cache, add `--download-model` to the first search. Later searches use the cached model by default. [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

```bash
.venv/bin/python -m medauth.vector_search --query "When did the knee symptoms start?"
.venv/bin/python -m medauth.vector_search --compare
MEDAUTH_TEST_LOCAL_MODEL=1 .venv/bin/python -m pytest -q tests/test_vector_search.py
```

1. Both search methods read the same four policy cards. Day 8 counts shared words. Day 9 turns each card and the question into a list of numbers called an embedding.
2. The Day 9 index stores the cards in memory and ranks them by cosine similarity, which measures how closely the number lists point in the same direction.
3. Each match includes the policy text and citation. If nothing reaches the demo's `0.50` cosine cutoff, the command prints `NO_RELEVANT_POLICY` with an empty list.
4. The comparison runs the six existing labeled queries through both methods. A query passes if the first result matches the label, or if the search returns no results when the label expects none. The Day 8 clinical evidence review continues to use its own keyword-based selection and deterministic rules.

| Query | Day 8 keyword search | Day 9 vector search |
|---|---|---|
| When did the knee symptoms start? | Symptom timing | Symptom timing (0.562) |
| MRI | Symptom timing | Clinical reason (0.577) |
| What clinical reason supports the knee MRI request? | Clinical reason | Clinical reason (0.858) |
| hearing test | Hearing symptoms | Hearing symptoms (0.706) |
| shoulder | No match | No match |
| Blank query | No match | No match |
| **Shared test results** | **6/6** | **6/6** |

The `MRI` label accepts any knee MRI criterion because the query names the service without specifying a checklist item. In an extra example, `Auditory assessment` returned hearing symptoms (0.544) in vector search and no match in keyword search. `How long has it hurt?` matched symptom timing in keyword search and fell below the vector cutoff. The cutoff was chosen using this tiny demo, so its performance on new policies and questions is still unknown.

---

## Run the Day 10 BM25 and hybrid searches

From the repository root, use the project's `.venv`. Hybrid search and the comparison use the local MiniLM model from Day 9. BM25 runs with Python's standard library.

```bash
.venv/bin/python -m medauth.hybrid_search --method bm25 --query "MRI"
.venv/bin/python -m medauth.hybrid_search --query "Auditory assessment"
.venv/bin/python -m medauth.hybrid_search --compare
MEDAUTH_TEST_LOCAL_MODEL=1 .venv/bin/python -m pytest -q tests/test_hybrid_search.py
```

1. **BM25** counts matches and gives rare words more weight. It limits the benefit of repeating a word and adjusts for the length of each policy card. Its tokenizer keeps codes with internal hyphens or dots together. [Lucene BM25 formula](https://lucene.apache.org/__root/docs.lucene.apache.org/core/9_12_0/core/org/apache/lucene/search/similarities/BM25Similarity.html)
2. **Hybrid search** takes the BM25 list and the vector list. A card gets `1 / (60 + place)` points from each list it appears on. Adding those points gives us one ranking. A card can still appear when only one search found it. [Reciprocal rank fusion paper](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf)
3. **Comparison** checks the first result from each method against the same six labels used on Day 9. It also checks that queries labeled as out of scope return no hits. Search results include policy text, citation, and a ranking score.

| Query or measure | Day 8 keyword | Day 9 vector | Day 10 BM25 | Day 10 hybrid |
|---|---|---|---|---|
| Shared labeled questions passed | 6/6 | 6/6 | 6/6 | 6/6 |
| MRI | Symptom timing | Clinical reason | Clinical reason | Clinical reason |
| Auditory assessment | No match | Hearing symptoms | No match | Hearing symptoms |
| How long has it hurt? | Symptom timing | No match | Symptom timing | Symptom timing |
| Shoulder MRI | Knee MRI | No match | Knee MRI | Knee MRI |

The last three rows are extra examples outside the six-query comparison. For `Shoulder MRI`, the shared word `MRI` is enough for the keyword and BM25 searches to return knee MRI cards. Hybrid search carries that BM25 result forward. The Day 8 case review independently checks that a policy applies to the requested service before using its rules.

---

## Run the Day 11 cited policy demo

From the repository root, use the Day 9 MiniLM setup.

```bash
.venv/bin/python -m medauth.policy_qa --query "Shoulder MRI"
.venv/bin/python -m medauth.policy_qa --service "Knee MRI" --query "When did the knee symptoms start?"
.venv/bin/python -m medauth.policy_qa --evaluate
MEDAUTH_TEST_LOCAL_MODEL=1 .venv/bin/python -m pytest -q tests/test_policy_qa.py
```

1. When the query is a service name, the demo checks it against the loaded policies. For a question, provide the exact requested service with `--service`. The evaluation uses the service written in each example when one is supplied.
2. The demo searches for a criterion within that scope. For a longer question that repeats the service name, it removes that phrase from the search query, so the service name by itself cannot be the reason for returning a criterion.
3. A cited reply quotes the criterion verbatim and includes the policy ID, version, section, and criterion ID. An abstention explains why the demo has no reply and leaves both the quote and citation empty. The demo quotes a policy checklist item for review.

### Evaluation results

The [13 labeled synthetic questions](data/synthetic_policy_evaluation.json) include seven with an expected policy criterion and six expected abstentions. A raw result passes when the top hit identifies an accepted criterion, or when no result is expected and none is returned. A checked reply also has to quote the loaded criterion exactly with its full citation, or abstain without a source when expected.

| Retrieval method | Raw top result or no hit | Checked reply | Correct abstentions |
|---|---|---|---|
| Day 8 keyword | 9/13 | 12/13 | 6/6 |
| Day 9 vector | 10/13 | 12/13 | 6/6 |
| Day 10 BM25 | 9/13 | 12/13 | 6/6 |
| Day 10 hybrid | 10/13 | 13/13 | 6/6 |

For `Shoulder MRI`, keyword, BM25, and hybrid initially retrieved a knee MRI card. Vector search returned no hit. All four answer paths abstained without a citation after the service check. For the hearing test copayment question, all four raw searches found the hearing symptoms card. Removing the service phrase from the question left a copayment query, which none of the four could support. These results cover two synthetic policies and the questions listed above.

---

## Verify the Day 12 workflow schemas

[`WorkflowState`](src/medauth/workflow/state.py) defines the fields LangGraph nodes can update. [`WorkflowResult`](src/medauth/schemas.py) validates the status, cited criterion findings, missing information, and draft recommendation. State carries FHIR references and selected evidence. Failures use structured error codes. [LangGraph state API](https://docs.langchain.com/oss/python/langgraph/graph-api#state)

The tests run a minimal graph with the typed state and convert the synthetic knee MRI evidence review into a validated JSON result. They also check that invalid statuses and unsupported policy quotes are rejected.

```bash
uv run --locked python -m pytest -q tests/test_workflow_schemas.py
```

---

## Run the Day 13 synthetic workflow

```bash
uv run --locked python -m medauth.workflow.graph
uv run --locked python -m pytest -q tests/test_workflow.py
```

The default knee MRI fixture produces a `NEEDS_MORE_INFORMATION` draft because symptom timing is missing. A fixture with a structured onset on the linked condition produces `READY_FOR_REVIEW`. A service without a supported policy produces `REFER_FOR_HUMAN_REVIEW`. These drafts have status `AWAITING_REVIEW`. Invalid requests and unavailable sources return `FAILED` with an error code and exit status 1.

The graph retains selected FHIR facts and citations. Clinical note text stays outside graph state. [LangGraph conditional edges](https://docs.langchain.com/oss/python/langgraph/graph-api#conditional-edges)

---

## Run the Day 14 human-review checkpoint

```bash
uv run --locked python -m medauth.workflow.graph \
  --review-decision REQUEST_MORE_INFORMATION \
  --review-comment "Please provide the symptom onset date."
```

The workflow pauses at `AWAITING_REVIEW`. Supplying a decision in the CLI resumes that checkpoint and prints the `COMPLETED` result with `reviewer_decision`, the original recommendation, and its citations. A reviewer can choose `APPROVE_DRAFT`, `REQUEST_MORE_INFORMATION`, or `RETURN_FOR_CORRECTION`. `COMPLETED` means the reviewer’s action has been recorded.

Python callers use a fresh `thread_id` per request. Invoke with `version="v2"` to read the draft from `.value` and the pause prompt from `.interrupts`. Resume with `Command(resume={"decision": "APPROVE_DRAFT"})` on the same graph and thread. An invalid decision leaves the draft pending and prompts again. The CLI stores checkpoints in memory for the lifetime of the graph. [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

---

## Verify the Day 15 failure paths

```bash
uv run --locked python -m pytest -q tests/test_workflow.py tests/test_workflow_schemas.py tests/test_policy_qa.py
```

- A condition with multiple onset fields produces `NEEDS_MORE_INFORMATION`. The result points the reviewer to the conflicting fields. [FHIR R4 Condition](https://hl7.org/fhir/R4/condition.html)
- A request with no supported policy is referred to a human. A policy returned to the evaluator with the wrong service or version, a retrieval runtime failure, or an invalid draft ends with a structured error before the review checkpoint.
- The optional MiniLM policy Q&A tests simulate model loading and query encoding failures and verify that the command exits without emitting a policy answer.

---

## Run the Day 16 end-to-end checks

```bash
uv run --locked python -m pytest -q tests/test_workflow_cli.py
```

| Synthetic request | Expected CLI result |
|---|---|
| `SYN-E2E-READY` with documented onset | `READY_FOR_REVIEW` with three cited findings. Review resumes and records `APPROVE_DRAFT`. |
| `SYN-E2E-MISSING` with missing onset | `NEEDS_MORE_INFORMATION` with a cited timing criterion and a specific request for documentation. |
| `SYN-E2E-INVALID` with an invalid patient reference | `FAILED` with `INVALID_REQUEST` and exit status `1`. Review is bypassed. |

---

## Run the Day 17 API

From the repository root, start one local worker. Use synthetic inputs only.
There is no authentication. Anyone with access to the server can read or review a draft.
The API saves checkpoints in `data/medauth.sqlite3`. Request IDs remain reserved after restart.
See [Day 18 recovery, audit queries and proposed access rules](docs/workflow_audit.md).

```bash
uv run --locked uvicorn medauth.api:app --host 127.0.0.1 --port 8000
```

Open [Swagger UI](http://127.0.0.1:8000/docs) or run these commands in a second terminal.

```bash
base=http://127.0.0.1:8000
curl -sS "$base/health"
curl -sS "$base/prior-auth/submit" -H 'Content-Type: application/json' \
  -d '{"request_id":"SYN-001","patient_reference":"Patient/patient-demo-001"}'
curl -sS "$base/prior-auth/SYN-001/status"
curl -sS "$base/prior-auth/SYN-001/review" -H 'Content-Type: application/json' \
  -d '{"decision":"REQUEST_MORE_INFORMATION","comment":"Please document symptom onset."}'
curl -sS "$base/prior-auth/SYN-001/status"
```

Submission returns HTTP 201 and a cited draft. The bundled case lacks symptom timing,
so its status is `AWAITING_REVIEW` and its recommendation is `NEEDS_MORE_INFORMATION`.
A review records one decision and changes the status to `COMPLETED`, preserving the draft.
The other decisions are `APPROVE_DRAFT` and `RETURN_FOR_CORRECTION`. These actions
record a draft review only. They do not authorize care or contact a payer.

Use a fresh ID for each submission. After `SYN-`, use 1–60 letters or digits
with optional hyphens or underscores after the first character. Only the demo patient
above is supported. Comments are optional and must contain non-whitespace text if supplied.

| HTTP status | Meaning |
|---|---|
| 404 | Unknown request ID |
| 409 | Duplicate submission or request no longer awaiting review |
| 422 | Invalid ID, patient reference or body |
| 500 | Workflow or server failure. A recorded failure is available from the status route with safe error codes. |

Run the API tests with `uv run --locked python -m pytest -q tests/test_api.py`.

---

## Day 19 quality checks

The [GitHub Actions workflow](.github/workflows/ci.yml) runs on pull requests,
pushes to `main` and manual dispatch. It uses Python 3.12 and the committed
`uv.lock`. Run the same checks locally from the repository root with uv installed.

```bash
uv sync --locked --inexact
uv run --locked ruff check .
uv run --locked ruff format --check .
HF_HUB_OFFLINE=1 MEDAUTH_TEST_LOCAL_MODEL=0 uv run --locked python -m pytest -q -rs
```

The local sync keeps optional packages already installed. CI starts with a fresh
environment and uses `uv sync --locked`. Tests use synthetic fixtures, mocked FHIR
responses and temporary SQLite databases. No API keys or running server are required.
The suite includes regression tests for failed submission and review audit writes.

Three optional tests use the local MiniLM model. After the Day 9 setup, run
the full suite with the cached model using the following command.

```bash
HF_HUB_OFFLINE=1 MEDAUTH_TEST_LOCAL_MODEL=1 uv run --locked python -m pytest -q
```

See [.env.example](.env.example) for optional environment variables. Set them
in the shell. To apply formatting locally, run `uv run --locked ruff format .`.

---

## Day 20 local Docker demo

Run these commands from the repository root with Docker Engine and Compose available.

```bash
docker compose up --build --wait
docker compose ps
curl -fsS http://127.0.0.1:8000/health
```

Open [Swagger UI](http://127.0.0.1:8000/docs) or follow the
[submission and review example](#run-the-day-17-api). If port 8000 is busy,
set `MEDAUTH_PORT=8080` in your shell and use port 8080 in the URLs.

The Compose service binds only to localhost. It runs one non-root Uvicorn
worker with a read-only root filesystem. The named `workflow` volume holds
`/var/lib/medauth/medauth.sqlite3` separately from the host Python demo.
Use `docker compose down` to stop the service and retain reviews.
Removing the volume erases those requests. Use synthetic data only.
The API has no authentication. Keep it local.

The runtime image includes the locked API dependencies, synthetic FHIR
fixtures and two policies. The optional MiniLM experiments run outside this image.
To test recovery automatically with Python 3.12 and Docker, run the following.

```bash
python3 scripts/smoke_docker.py
```

The script builds an isolated Compose project, checks the health endpoint and
runtime user, and recreates the container twice. It compares the pending draft
and completed review across replacements, then removes its temporary project
and volume. It uses an automatically assigned loopback port.

---

## 📂 Available Documentation

- [Healthcare glossary](docs/healthcare_glossary.md)
- [Healthcare data flow](docs/healthcare_data_flow.md)
- [Synthetic prior-authorization scenario](docs/prior_authorization_scenario.md)
- [Prior-authorization criteria checklist](docs/prior_authorization_criteria_checklist.md)
- [Privacy and healthcare standards](docs/privacy_and_standards.md)
- [Day 7 · HL7 v2 registration message and X12 transaction map](docs/hl7_v2_and_x12_walkthrough.md)

These documents support the learning process and use fictional scenarios.

---

## 🔐 Privacy and Safety Principles

- Use synthetic data for development and demonstrations.
- Minimize the information processed and retained.
- Preserve evidence provenance and identify missing information explicitly.
- Do not treat missing documentation as proof that a clinical criterion is unmet.
- Include human review for consequential decisions.
- Review access controls, logging, retention, and external service data-handling terms before processing sensitive information.
- Do not claim regulatory compliance or production readiness without appropriate implementation, assessment, and evidence.

Sensitive-information detection and redaction tools can miss information. Redaction alone does not establish de-identification or regulatory compliance.

---

## 🧪 Current Limitations

This is an educational portfolio project under development. The local API runs the synthetic workflow with SQLite persistence. Access controls remain a design proposal.

The project does not make binding coverage decisions, replace clinical judgment, guarantee prior-authorization approval, or guarantee payment of subsequent claims.

---

## 🚀 Development Approach

Implementation will proceed in small, testable milestones. Each stage should include synthetic examples, validation, tests, and documentation before advancing. The repository's code and tests are the source of truth for implementation status.

---

## 📌 Disclaimer

This repository is for educational and portfolio purposes only. It is not a medical device, clinical decision-making system, or production healthcare service. Do not commit real patient data, credentials, API keys, `.env` files, or other secrets to this repository.

---

## 👤 Author

**Balakrishna Arigala**

- [GitHub](https://github.com/balakrishna-arigala26)
- [LinkedIn](https://www.linkedin.com/in/balakrishna-arigala/)
