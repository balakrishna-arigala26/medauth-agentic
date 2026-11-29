# MedAuth-Agentic 🏥🤖

**An AI-assisted healthcare prior-authorization evidence-review copilot — a learning project in development.**

MedAuth-Agentic explores how healthcare domain knowledge, structured healthcare data, information retrieval, and agentic workflows can support the review of prior-authorization documentation.

The project is being developed incrementally using **synthetic healthcare data only**.

> **Current status (28 November 2026)** — Phase 2 is complete through Day 7. The synthetic knee MRI case now has a typed summary, validated base FHIR R4 fixtures, a SQLite exercise, and an HL7 v2 and X12 walkthrough. The FHIR HTTP client was verified with mocked responses. Day 8 starts the cited evidence-review baseline. [Project roadmap](ROADMAP.md)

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
| **SQLite** | Local SQL exercise with the knee MRI summary. Workflow persistence and audit logging are planned. |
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
| **Phase 3** | Retrieval-Augmented Generation (RAG) and retrieval evaluation | **Next — Day 8 evidence-review baseline** |
| **Phase 4** | LangGraph workflow and human review | **Planned** |
| **Phase 5** | API, persistence, quality, and delivery | **Planned** |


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

From the repository root, use [uv](https://docs.astral.sh/uv/) with Python 3.12 or later.

```bash
uv sync --locked
uv run --locked python -m medauth.fhir.case_summary
uv run --locked python -m pytest -q
```

The demo loads Alex Example's synthetic case `SYN-AUTH-001` from the local fixtures and prints JSON. Each observed value carries a resource ID and field path. For example, `Knee MRI` comes from `ServiceRequest/service-request-demo-001` at `code.text`. The inline note comes from `DocumentReference/document-reference-demo-001` at `content[0].attachment.data`. The summary lists the absent service and condition codes under `missing_evidence`.

The fictional policy also calls for documentation of when the knee symptoms began or how long they have lasted. The case checklist flags that gap for human review. Automated policy assessment is a later milestone. [Case and evidence checklist](docs/prior_authorization_criteria_checklist.md)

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

The validator loads the base R4 definitions and checks the instance structure, field types, cardinalities, and computable rules. `-tx n/a` disables the remote terminology service. The first run may need to fetch definition packages if they are absent from the local cache. A live FHIR-server smoke test is still pending. [FHIR R4 validation](https://hl7.org/fhir/R4/validation.html)

All seven fixtures passed both the base R4 JSON Schema check and the HL7 CLI with **zero errors**. The CLI reported nine best-practice warnings for missing narratives and for the observation's optional performer and effective time. It also reported that the attachment's MIME type could not be checked without a terminology server. The CLI rejected the patient's `example.org` identifier namespace on the first run. The fixture now uses a stable synthetic `urn:uuid` namespace.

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

This is an educational portfolio project under development. The current runnable example is the synthetic FHIR case summary. Hybrid retrieval, workflow orchestration, persistence, and API endpoints remain planned.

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
