# Healthcare GenAI Engineer — Master Roadmap & Project Playbook

> **Project:** Healthcare Prior-Authorization Copilot using FHIR, RAG, and LangGraph\
> **Working name:** `MedAuth-Agentic`\
> **Target duration:** 21 focused days (adjustable)\
> **Suggested pace:** 2–3 focused hours per day\
> **Audience:** A Python/GenAI learner aiming for Healthcare AI Engineer, GenAI Engineer, or Healthcare AI Solutions Engineer roles\
> **Version:** 1.1 — repository status updated 12 December 2026\
> **Primary target roles:** Healthcare AI/GenAI Engineer (Optum-style), Forward Deployed / Healthcare AI Solutions Engineer (Deloitte-style)\
> **Working rule:** One lesson at a time; apply for jobs while learning; do not wait for the project to be finished before applying.

---

## 1. How to Use This File

Treat this file as the **master plan and source of truth** for the project.

- Work through the roadmap in order, one lesson at a time.
- Do not try to build every component on Day 1.
- Prefer a small, working end-to-end slice over several disconnected demos.
- Use the progress tracker at the end to record completed work; mark an item complete only after its validation step passes.
- Keep this file as the project plan. Put implementation details and working code in the repository; do not turn every chat into a giant code dump.
- If the 21-day timeline is too tight, extend it rather than skipping tests or claiming unfinished work is complete.
- When a concept is unfamiliar, explain it simply first, then connect it to the project.
- Keep all examples synthetic. Never use real patient information, medical records, claims, credentials, or confidential employer data.
- This project is an educational portfolio prototype. Do **not** describe it as certified, production-ready, or HIPAA-compliant without a proper organizational, legal, security, and compliance assessment.

### Instructions for ChatGPT when continuing this project

When this Markdown file is provided as a project source, follow these rules:

1. Teach the current phase step by step. Do not dump the entire project implementation at once.
2. Start each lesson with the goal, why it matters, prerequisites, and a simple explanation.
3. Give the exact commands and code needed for that lesson, with comments and file paths.
4. Explain important code decisions and common failure modes.
5. Include a small validation/test step and ask the learner to share errors or output before moving to the next major phase.
6. Do not assume a tool or package is already installed. Provide environment checks and troubleshooting steps.
7. Maintain the project progress tracker and identify the next task at the end of each lesson.
8. Reuse the chosen stack unless there is a concrete technical reason to change it. Explain any proposed change first.
9. Prefer understandable, maintainable code to unnecessary abstractions or multiple agents.
10. Help prepare honest interview explanations. Never invent performance metrics, deployment results, certifications, or experience.
11. At the end of each lesson, summarize: concept learned, files changed, commands/tests run, result, unresolved issues, and the next exact task.
12. Do not change the agreed stack or project scope silently. Suggest an alternative only when there is a concrete reason and explain the trade-off first.

---

## 2. Why This Project

The project combines healthcare domain understanding with transferable GenAI engineering skills. It is intended to support applications for roles like:

- Healthcare GenAI / AI Engineer
- Agentic AI Engineer
- Healthcare AI Solutions Engineer
- Healthcare API / Integration Engineer
- Healthcare Data/AI Engineer, when complemented by stronger SQL, ETL, and cloud skills

It is informed by healthcare-oriented job descriptions that mention Python, SQL, GenAI, RAG, APIs, cloud, healthcare data, and client-facing solution delivery. Individual job requirements vary; this roadmap does not guarantee a job or eliminate the need to prepare for each role.

### Current industry context (reviewed 14 October 2026)

The following official U.S. healthcare references explain why interoperability and prior-authorization workflows are relevant to this learning project. They are background context, not a legal interpretation or a claim that every employer uses the same implementation:

- CMS's [Interoperability and Prior Authorization Final Rule (CMS-0057-F)](https://www.cms.gov/newsroom/fact-sheets/cms-interoperability-prior-authorization-final-rule-cms-0057-f) describes operational provisions generally beginning in 2026 and API requirements generally beginning in 2027, with dates varying by payer type.
- HHS lists adopted electronic transaction standards including X12 837 claims, 270/271 eligibility and benefits, 278 prior authorization/referrals, and 835 remittance advice in its [Adopted Standards and Operating Rules](https://www.hhs.gov/guidance/document/adopted-standards-and-operating-rules) resource.
- The [HL7 FHIR R4 specification](https://hl7.org/fhir/R4/) describes the healthcare data exchange standard used as the basis for the project's synthetic API resources.

**Project implication:** learn the purpose and relationships among FHIR, HL7 v2, and X12 EDI. The MVP will not attempt to implement a complete X12 parser, a CMS compliance solution, or a production prior-authorization API.

### Portfolio objective

Build a prototype that accepts **synthetic** healthcare data and a mock prior-authorization request, retrieves relevant criteria from synthetic payer-policy documents, assembles evidence, and prepares a cited recommendation for a human reviewer.

### What it will demonstrate

- Python project structure and data validation
- FHIR R4 resource basics and REST API integration
- Understanding of EMR/EHR, payer/provider, claims, and prior authorization
- Clinical/payer-policy RAG with source citations
- Keyword + semantic retrieval (hybrid search)
- LangGraph workflow orchestration and structured outputs
- A human-review checkpoint
- FastAPI endpoints
- Automated tests, Docker packaging, and technical documentation
- Privacy-aware design using synthetic data and basic PHI-detection demonstrations

### What it will not claim to do

- Diagnose patients or recommend treatment
- Make a final insurance approval or denial decision autonomously
- Replace a clinician, nurse reviewer, claims specialist, or medical director
- Demonstrate legal HIPAA compliance by virtue of redaction alone
- Use real patient data or connect to a real insurer's production systems

---

## 3. Minimum Viable Product (MVP)

### User story

> As a healthcare operations reviewer, I want to submit a synthetic prior-authorization request and see the relevant policy criteria, the evidence found in the supplied synthetic record, what is missing, and a source-cited draft recommendation so that a qualified human can review it.

### Input

A synthetic request containing:

- Synthetic request/thread ID
- Synthetic patient reference
- Requested service or procedure
- Mock diagnosis and procedure codes where appropriate
- Synthetic clinical note / summary
- A mock payer-policy document set

### Output

A structured response containing:

- Request ID and status
- Retrieved policy excerpts and document identifiers
- Evidence found in the synthetic record
- Criteria-by-criteria assessment: `MET`, `NOT_MET`, or `INSUFFICIENT_EVIDENCE`
- Missing documentation, if any
- Draft recommendation: `READY_FOR_REVIEW`, `NEEDS_MORE_INFORMATION`, or `REFER_FOR_HUMAN_REVIEW`
- Citations linking each key statement to retrieved source text
- Human reviewer decision and comment, when submitted
- Audit events for important workflow actions

Avoid using `APPROVE` or `DENY` as an autonomous final decision. The project can explain how a qualified reviewer might use the evidence, but the human remains responsible for any real-world decision.

### MVP acceptance criteria

The MVP is complete when:

1. The app loads and validates sample FHIR R4 JSON resources.
2. The app retrieves synthetic records from a local test FHIR endpoint or local sample fixture.
3. The app indexes at least two synthetic policy documents.
4. A query can retrieve policy evidence using both exact terms/codes and semantic similarity.
5. The workflow produces validated structured output and cites the evidence used.
6. Missing information is reported instead of being invented.
7. The workflow pauses for a human reviewer, and a review can be submitted through an API.
8. A small SQLite database persists synthetic case status, reviewer actions, and metadata-only audit events; basic SQL queries are demonstrated.
9. Basic unit/API tests cover successful and failure scenarios.
10. The project can be started locally using documented commands; Docker packaging and cloud deployment are later milestones, not prerequisites for the first working slice.
11. The README explains architecture, limitations, synthetic-data use, setup, tests, evaluation results, and a demo scenario.

---

## 4. Learning Priority: Learn What Supports the Project

### Priority 1 — learn and practise

- Python, type hints, Pydantic, error handling
- REST APIs and JSON
- SQL fundamentals: `SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, `JOIN`, inserts/updates, primary keys, and basic transactions; practise on synthetic case/audit tables
- Healthcare workflow basics: EHR/EMR, payer/provider, claims, prior authorization
- FHIR R4 resource and API basics
- RAG: chunking, embeddings, retrieval, citations, evaluation
- Vector search and keyword/hybrid search
- LangGraph state, nodes, edges, conditional routing, checkpointing, human review
- FastAPI and testing

### Priority 2 — understand at interview level

- HL7 v2 message purpose and general structure
- X12 EDI transaction purposes: 837 claims, 835 remittance advice, 270/271 eligibility, and 278 prior authorization/referrals
- HIPAA, PHI/ePHI, minimum-necessary access, de-identification concepts, access control, audit logging, and business associate agreements
- ICD-10-CM, CPT/HCPCS, SNOMED CT, and LOINC at a high level
- Docker, CI/CD, cloud deployment, monitoring, and secrets management

### Priority 3 — defer until after the MVP

- Implementing multiple agent frameworks (CrewAI, AutoGen, etc.)
- Knowledge graphs
- Production-scale distributed infrastructure
- Full-scale MLOps platform design
- Real payer integrations, real clinical systems, or production PHI workflows

**Guiding principle:** Build a solid, testable workflow with one orchestration framework before adding more frameworks or agents.

---

## 5. Recommended Stack

Keep the stack small. Versions and APIs can change, so check official documentation during implementation and pin working dependencies.

| Area | Initial choice | Notes |
|---|---|---|
| Language | Python 3.12+ | The repository pins Python 3.12 for development |
| Data validation | Dataclasses for the FHIR summary and Pydantic for workflow output | Check the FHIR fields the demo consumes before constructing the summary |
| FHIR | FHIR R4 sample resources; `fhir.resources` if compatible | Validate examples against the library and FHIR version |
| HTTP client | `httpx` | Call a local/test FHIR API or use fixtures initially |
| SQL persistence | SQLite first; SQLAlchemy optional/when useful | Keep the first version local and simple; PostgreSQL is an optional extension |
| API | FastAPI + Uvicorn | Expose submit, status, and human-review routes |
| RAG orchestration | Minimal custom pipeline or LangChain components | Avoid unnecessary framework layers |
| Vector retrieval | ChromaDB | Local development option; keep the retriever interface replaceable |
| Keyword retrieval | `rank-bm25` or an equivalent simple BM25 implementation | Helps with exact codes and terms |
| Embeddings | A suitable local embedding model or a configured hosted embedding API | Make the provider configurable; never send real PHI |
| Agent workflow | LangGraph | Explicit state and controlled transitions |
| Privacy demonstration | Microsoft Presidio, optional for the first MVP | PHI detectors are fallible; verify outputs manually in synthetic tests |
| Tests | `pytest` | Unit and API tests |
| Packaging | Docker | Local Compose demo with SQLite volume |
| CI | GitHub Actions | Run Ruff and pytest on pull requests and pushes to main |
| Cloud | AWS or Azure, choose one | Optional after local MVP; do not try to learn both simultaneously |

### Keep the design provider-neutral

Put model calls behind a small interface/configuration layer where practical. Start with deterministic/mock responses for tests, then add one model provider if available. A later extension can use Azure OpenAI or AWS Bedrock without rewriting the whole workflow. Use only synthetic data with hosted model services. Do not configure both clouds just to complete the MVP.

---

## 6. Architecture Overview

```text
User / demo client
       |
       v
FastAPI endpoint
       |
       v
Request validation (Pydantic)
       |
       v
FHIR/data adapter <----> local test FHIR server or sample fixtures
       |
       v
Synthetic-note privacy/redaction demonstration
       |
       v
Policy retrieval
   |                    |
   v                    v
BM25 keyword search     Dense vector search
   \                    /
    \---- rank fusion / optional reranking ----/
                     |
                     v
        Evidence + policy criteria assembly
                     |
                     v
           LangGraph workflow/state
                     |
                     v
      Structured assessment + source citations
                     |
                     v
       Human-review checkpoint / reviewer route
                     |
                     v
       SQLite case state + metadata-only audit log
                     |
                     v
             Response to demo client
```

### Main design principles

- Use synthetic data only.
- Keep source text and document IDs available for citations.
- Do not let the model invent a missing criterion, source, or clinical fact.
- Separate retrieved evidence from the model's interpretation.
- Use schemas to validate outputs.
- Add bounded retries and explicit error paths; avoid uncontrolled agent loops.
- Require human review before any final decision-like action.
- Record workflow events without unnecessarily logging sensitive content.

---

## 7. Suggested Repository Structure

Use this as the **target layout**, not a checklist to create on Day 1. Add folders as their phase begins.

```text
medauth-agentic/
├── README.md
├── ROADMAP.md                     # copy of this master plan for the GitHub repo
├── pyproject.toml                 # project/dependency configuration
├── .env.example                   # variable names/placeholders only
├── .gitignore
├── docs/
│   ├── healthcare_glossary.md
│   ├── privacy_and_standards.md
│   ├── architecture.md
│   ├── evaluation.md
│   └── sql_practice.sql
├── data/
│   ├── synthetic_fhir/
│   │   ├── patient.json
│   │   ├── condition.json
│   │   ├── observation.json
│   │   └── service_request.json
│   ├── synthetic_notes/
│   │   └── sample_soap_note.txt
│   └── synthetic_policies/
│       ├── policy_knee_procedure.md
│       └── policy_imaging.md
├── src/
│   └── medauth/
│       ├── __init__.py
│       ├── config.py
│       ├── schemas.py
│       ├── fhir/
│       │   ├── __init__.py
│       │   ├── client.py
│       │   └── validation.py
│       ├── privacy/
│       │   ├── __init__.py
│       │   └── redaction.py
│       ├── retrieval/
│       │   ├── __init__.py
│       │   ├── ingest.py
│       │   ├── keyword_search.py
│       │   ├── vector_search.py
│       │   └── hybrid.py
│       ├── workflow/
│       │   ├── __init__.py
│       │   ├── state.py
│       │   ├── nodes.py
│       │   └── graph.py
│       ├── db/
│       │   ├── __init__.py
│       │   ├── connection.py
│       │   ├── repository.py
│       │   └── schema.sql
│       ├── audit/
│       │   ├── __init__.py
│       │   └── logger.py
│       └── api/
│           ├── __init__.py
│           └── main.py
├── tests/
│   ├── test_schemas.py
│   ├── test_fhir_validation.py
│   ├── test_privacy.py
│   ├── test_retrieval.py
│   ├── test_workflow.py
│   ├── test_db.py
│   └── test_api.py
├── Dockerfile                     # after local MVP works
├── docker-compose.yml              # optional, only if needed
└── .github/
    └── workflows/
        └── tests.yml              # add during final quality phase
```

**Build incrementally:** start with a minimal `pyproject.toml`, `README.md`, `src/medauth/schemas.py`, and one test. Create FHIR, retrieval, workflow, database, and API modules only when the roadmap reaches them. Avoid empty files and premature abstractions.

---

## 8. The 21-Day Plan

The time estimates are targets, not guarantees. If a topic is new, take longer and keep the MVP smaller rather than skipping tests or pretending it works.

Use the daily plan for learning and these completion checks for project delivery.

| Milestone | Completion check | Status |
|---|---|---|
| 1. Validated case | Run the local knee MRI example, inspect source IDs and field paths, check the fixtures against R4, and run the SQLite practice queries. | Complete. Typed summary, base R4 fixture checks, SQLite exercise, and live local [FHIR smoke test](docs/guide.md#live-fhir-r4-smoke-test-results) verified. |
| 2. Cited evidence review | Run a deterministic assessment using a mock MRI policy and an unrelated policy. Test sufficient, missing, and contradictory evidence. Compare keyword, dense, and hybrid retrieval on the same labeled questions. | Complete locally |
| 3. Human review | Pause for review in LangGraph, submit a review through FastAPI, and verify review state and audit metadata survive a restart. | Complete locally |
| 4. Portfolio release | Run the test suite and demo from a clean setup. Document measured results and limits. Docker is verified locally. Hosting and Presidio remain optional follow-ups. | Complete locally |

### Phase 1 — Healthcare domain foundations (Days 1–3)

#### Day 1: EHR/EMR and healthcare participants

Learn:
- EMR vs. EHR
- Provider, payer, member/patient, health plan, and third-party administrator
- Encounter, diagnosis, procedure, prescription, clinical note
- The difference between a clinical workflow and an insurance workflow

Practise:
- Draw a simple patient-visit data flow.
- Write a short glossary in your own words.
- Identify which information might be structured and which is unstructured.

Deliverable: `docs/healthcare_glossary.md` and one workflow diagram.

#### Day 2: Claims and prior authorization

Learn:
- Why prior authorization may be required
- Provider submits supporting documentation to payer
- Basic claim lifecycle: submission, adjudication, payment/remittance, rejection/denial, appeal
- Difference between a claim and a prior-authorization request
- High-level roles of ICD-10-CM and CPT/HCPCS

Practise:
- Write one fictional prior-authorization scenario.
- List example evidence criteria and possible missing information.
- Do not use actual policy or patient documents.

Deliverable: synthetic scenario and criteria checklist.

#### Day 3: Privacy, terminology, and healthcare standards overview

Learn:
- HIPAA and PHI/ePHI at a conceptual level
- De-identification is not the same as anonymization in every context
- HL7 v2 vs. FHIR
- High-level purpose of SNOMED CT, LOINC, ICD-10-CM, and CPT/HCPCS
- X12 837, 835, 270/271, and 278 transaction purposes

Practise:
- Explain why healthcare systems need interoperability standards.
- List privacy risks in an LLM workflow and mitigations.

Deliverable: `docs/privacy_and_standards.md`.

### Phase 2 — FHIR and APIs (Days 4–7)

#### Day 4: FHIR R4 resource basics

Learn the resource-based model and inspect these resources:
- `Patient`
- `Encounter`
- `Condition`
- `Observation`
- `MedicationRequest`
- `ServiceRequest`
- `DocumentReference`

Task: create small synthetic JSON examples and learn how references connect resources. Avoid assuming every implementation supports every resource or profile.

#### Day 5: REST API fundamentals and FHIR search

Learn HTTP methods, status codes, query parameters, JSON, timeouts, retries, and error handling.

Task: use Python `httpx` to retrieve sample resources from a test endpoint. If the endpoint is unavailable, use saved fixtures so learning can continue.

The [live smoke test](docs/guide.md#live-fhir-r4-smoke-test-results) verified reads, patient-scoped searches, pagination, the incomplete-page error, and structured error handling against HAPI FHIR 8.8.0 running FHIR R4 `4.0.1` on localhost.

#### Day 6: Data validation, normalization, and SQL basics

The [local knee MRI demo](docs/guide.md#run-the-day-6-knee-mri-example) produces a typed summary with source IDs, field paths, and missing-evidence flags. All seven fixtures passed the base R4 JSON Schema check and the HL7 CLI with zero errors and remote terminology disabled. The [SQLite exercise](docs/sql_practice.sql) loads the same summary and returns one case with two missing-evidence flags. [Validation command and findings](docs/guide.md#validate-the-fixtures-against-fhir-r4)

Learn/practise:
- Validate input JSON with appropriate models or schemas.
- Handle missing optional fields safely.
- Normalize resource data into an internal case summary without discarding source IDs.
- Practise SQL using a small synthetic `cases` table: `SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, and a simple `JOIN`.
- Create a local SQLite database and run the queries; do not connect to any real healthcare system.
- Add tests for valid and invalid payloads.

Deliverable: normalized synthetic case summary, `docs/sql_practice.sql`, and passing validation tests.

#### Day 7: HL7 and X12 orientation

Complete. The [Day 7 walkthrough](docs/hl7_v2_and_x12_walkthrough.md) decodes a synthetic outpatient `ADT^A04^ADT_A01` message, connects its patient and visit identifiers to the knee MRI fixtures, and maps `270/271`, `278`, `837`, and `835` to the corresponding business exchanges.

Task:
- Inspect one illustrative HL7 v2 message and identify its general segments.
- Create a one-page mapping of X12 837, 835, 270/271, and 278 to their business purposes.
- Do not attempt to implement full HL7 v2 or X12 parsing in this project.

Milestone 1: a small Python program reads/validates synthetic FHIR data and returns a normalized case summary.

### Phase 3 — RAG and retrieval evaluation (Days 8–11)

#### Day 8: Build an evidence-review baseline

Complete. The [local Day 8 demo](docs/guide.md#run-the-day-8-evidence-review) ranks criteria from two synthetic policies and applies three rules to the existing knee MRI case. It cites the policy and available FHIR evidence, flags missing symptom timing, and saves six labeled queries for later retrieval comparisons.

Learn document ingestion, chunking, metadata, and source citations. Start by mapping the typed knee MRI case to explicit criteria and comparing evidence with a deterministic rule for each criterion.

Task: index a synthetic knee MRI policy and an unrelated synthetic policy. Retain policy ID, version, section, and criterion ID. Use keyword retrieval as the baseline, then compare dense and hybrid retrieval on the same labeled questions on Days 9–11.

#### Day 9: Vector search and retrieval tests

Complete. The [local Day 9 demo](docs/guide.md#run-the-day-9-vector-search) uses MiniLM embeddings and cosine similarity, returns policy text and citations, and reports when no result reaches the cutoff. Keyword and vector search each passed all six shared synthetic queries.

Task:
- Build vector retrieval.
- Test a natural-language query and an exact code/term query.
- Return source text, ID, and relevance information.
- Check that empty or poor retrieval does not lead to invented policy claims.

#### Day 10: BM25 keyword search and hybrid retrieval

Complete. The [local Day 10 demo](docs/guide.md#run-the-day-10-bm25-and-hybrid-searches) runs BM25 independently and merges its ranked list with vector results using reciprocal rank fusion. All four retrieval methods passed the same six synthetic queries. Extra examples showed both single-method matches and a false positive for `Shoulder MRI`.

Learn why dense embeddings may miss exact codes and uncommon abbreviations. Implement keyword retrieval and combine results with vector retrieval. Add reciprocal rank fusion only after each retriever works independently.

#### Day 11: Citations, abstention, and evaluation

Complete. The [Day 11 demo and evaluation report](docs/guide.md#run-the-day-11-cited-policy-demo) compare all four methods on 13 labeled synthetic questions. The service check prevented all four methods from citing a policy for `Shoulder MRI`. The hybrid reply matched all 13 labels, and each method correctly abstained on the six questions that called for it.

Create a small evaluation set with 8–15 questions and expected source documents/sections. Test:
- Did retrieval find the relevant policy section?
- Are exact codes preserved?
- Does the answer cite retrieved evidence?
- Does the system report when evidence is missing?

Milestone 2: a repeatable healthcare-policy RAG pipeline with a small evaluation report. Report only measured results; do not claim production-grade accuracy.

### Phase 4 — LangGraph workflow (Days 12–16)

#### Day 12: Workflow state and schemas

Complete. The typed state accepts partial node updates, and the Pydantic result validates evidence citations, draft recommendations, and structured errors. The checks load the existing synthetic knee MRI case and run a minimal LangGraph graph. [Day 12 verification](docs/guide.md#verify-the-day-12-workflow-schemas)

Define typed workflow state and Pydantic output schemas. Include request ID, source records, retrieved passages, criteria evaluation, missing information, current status, and errors. Keep sensitive/raw content out of state when it is not necessary.

#### Day 13: Nodes and deterministic routing

Complete. A single graph loads the synthetic FHIR case, retrieves the supported policy, evaluates the criteria, and returns a validated draft or structured failure. [Day 13 demo](docs/guide.md#run-the-day-13-synthetic-workflow)

Implement simple nodes such as:
1. Validate request
2. Load/normalize synthetic case data
3. Run privacy demonstration where applicable
4. Retrieve policy evidence
5. Evaluate each criterion against evidence
6. Prepare structured result

Use conditional routes for validation failure, insufficient evidence, retrieval failure, and ready-for-review status. Start with one graph, not a swarm of agents.

#### Day 14: Human-in-the-loop review

Complete. The workflow pauses in `AWAITING_REVIEW` and records the reviewer’s action and optional comment when the same thread resumes. The CLI keeps checkpoints in memory. The API persists them in SQLite. [Day 14 demo](docs/guide.md#run-the-day-14-human-review-checkpoint)

Add a checkpoint and a clear review state. The workflow should pause for a reviewer to approve the draft, request more information, or return it for correction. Use the supported checkpointing/interrupt pattern for the LangGraph version installed; verify current API usage against official documentation.

#### Day 15: Error handling and safety tests

Complete. Conflicting onset fields require clarification. The evaluator checks policy scope and version, and a ready draft must cover every retrieved criterion. The tests exercise retrieval failures, invalid draft output, and simulated MiniLM errors. [Day 15 verification](docs/guide.md#verify-the-day-15-failure-paths)

Test missing data, contradictory synthetic evidence, irrelevant retrieved policy, model errors, and invalid structured output. The workflow should not silently convert uncertainty into certainty.

#### Day 16: End-to-end workflow

Complete. The three CLI scenarios verified the cited ready draft and resumed review, the cited missing-information draft, and structured failure before review. [Day 16 verification](docs/guide.md#run-the-day-16-end-to-end-checks)

Connect FHIR/data loading, retrieval, evaluation, citations, and review checkpoint. Run at least three synthetic cases: one with sufficient evidence, one with missing evidence, and one with a retrieval or validation failure.

Milestone 3: a working, controlled workflow that prepares recommendations for human review.

### Phase 5 — API, quality, and delivery (Days 17–21)

#### Day 17: FastAPI endpoints

Complete. [Run the local API](docs/guide.md#run-the-day-17-api) with these routes.

- `POST /prior-auth/submit`
- `GET /prior-auth/{request_id}/status`
- `POST /prior-auth/{request_id}/review`
- `GET /health`

Use synthetic request IDs. Validate inputs and outputs, return sensible HTTP status codes, and avoid leaking internal errors.

#### Day 18: Audit trail and access-control design

[Day 18 recovery and audit guide](docs/workflow_audit.md)

Persist workflow checkpoints and verify that pending reviews survive a restart. Record events such as submission, retrieval completion, workflow pause, reviewer action, and error. Avoid logging raw notes, full prompts, or more data than necessary. Document that production authorization and audit controls require a real security design.

#### Day 19: Automated tests and developer experience

The [quality checks](docs/guide.md#day-19-quality-checks) cover schemas, FHIR parsing, retrieval, workflow routing, citations, API endpoints and SQLite recovery. GitHub Actions runs Ruff linting, formatting checks and pytest. Optional environment settings are listed in `.env.example`.

#### Day 20: Docker and optional deployment

First ensure the project runs locally. Then add Docker packaging. If time and cloud access allow, deploy a non-production demo using synthetic data to either AWS or Azure. Choose one cloud based on target roles; do not block project completion on cloud deployment.

Never deploy real PHI as part of this portfolio project. Do not put credentials in source control.

#### Day 21: README, demo, and interview story

[Project overview](README.md) · [Demo and interview notes](docs/demo.md) · [Recorded example](docs/review_example.json)

Create:
- Architecture diagram
- Setup instructions
- Example synthetic request and response
- Test instructions and measured results
- Known limitations and next steps
- Short demo script
- Honest resume bullet points describing only implemented features

Milestone 4: a reproducible portfolio project that another developer can run and understand.

---

## 9. Suggested Synthetic Scenarios

Start with made-up, clearly labeled test data. The following are examples of scenarios, not real clinical guidance.

1. **Evidence available:** a mock policy lists required documentation, and the synthetic case includes each required item.
2. **Evidence missing:** the mock policy requires a duration or prior treatment detail, but the note does not contain it. The system should return `INSUFFICIENT_EVIDENCE` and identify the missing item.
3. **Code-sensitive retrieval:** a query includes a fictional or educational procedure/diagnosis code; retrieval should preserve and match the exact string.
4. **Irrelevant context:** unrelated policy text is indexed. The system should not cite it as support.
5. **Malformed input:** a required field or invalid resource is supplied. The API should return a safe validation error.

Do not use these scenarios to assert real clinical necessity. The point is to test software behavior, provenance, and safe handling of uncertainty.

---

## 10. Security and Responsible-AI Checklist

- [ ] Use synthetic patient and claims data only.
- [ ] Keep secrets in environment variables or a secret manager; never commit credentials.
- [ ] Keep sample data clearly labeled as synthetic.
- [ ] Validate API inputs and model outputs.
- [ ] Preserve citations and source identifiers for factual claims.
- [ ] Use an explicit insufficient-evidence path.
- [ ] Include human review before a final decision-like outcome.
- [ ] Avoid logging raw clinical text or complete prompts unnecessarily.
- [ ] Explain that automated PHI detectors can miss sensitive information and can produce false positives.
- [ ] Do not send real PHI to external services for this project.
- [ ] Add basic authentication/access control if exposing any non-local demo; do not treat an internet-accessible demo as safe by default.
- [ ] Document the limits of the prototype and the human review requirement.
- [ ] Do not claim HIPAA compliance from the presence of a redaction library or a checklist alone.

---

## 11. Definition of Done

### Technical

- [x] Project runs from a clean setup using documented commands.
- [x] Synthetic FHIR resources are parsed and validated.
- [x] RAG returns relevant policy passages with source metadata.
- [ ] Exact terms/codes and natural-language queries are tested.
- [x] Structured outputs are validated.
- [x] Missing evidence is reported without fabrication.
- [x] Human-review flow works.
- [x] API and workflow tests pass.
- [x] Error cases have predictable behavior.
- [x] Docker works locally.

### Portfolio

- [x] README explains the business problem and architecture.
- [x] Diagram shows data flow and human-review point.
- [x] Demo uses only synthetic data.
- [x] Evaluation method and results are included.
- [x] Limitations and privacy boundaries are stated.
- [x] Resume bullets match what was actually built.
- [x] A short interview explanation covers the problem, design decisions, trade-offs, testing, and next steps.

---

## 12. Interview Preparation Prompts

Be able to explain in your own words:

1. What problem does prior authorization address, and where does this prototype fit?
2. What are the differences between EHR/EMR, HL7 v2, FHIR, and X12 EDI?
3. Why use FHIR resources instead of one unstructured text blob?
4. Why combine keyword search and dense vector retrieval for healthcare policies?
5. How does the application know which source supports an answer?
6. What happens when the retrieved evidence is insufficient or contradictory?
7. Why use LangGraph instead of an open-ended autonomous agent loop?
8. Where is human review required, and how is the review state preserved?
9. What can and cannot be concluded from using PHI redaction software?
10. How would you test the pipeline before a real deployment?
11. What changes would be required before handling regulated production data?
12. What would you improve with more time: data quality, retrieval, access controls, observability, or deployment—and why?

Do not memorize an interview script without understanding the implementation. Be ready to point to the code and tests that demonstrate each claim.

---

## 13. Expected Portfolio Evidence

By the end, aim to have the following evidence in the GitHub repository. These are deliverables, not claims to place on a resume until completed:

- [x] A clean README with setup/run/test instructions and a problem statement.
- [x] An architecture diagram with the human-review checkpoint clearly marked.
- [x] Synthetic FHIR examples plus a small integration/validation demonstration.
- [x] At least two synthetic policy documents and a fixed retrieval evaluation set.
- [x] Measured retrieval results with the evaluation method explained; no invented accuracy numbers.
- [x] A LangGraph workflow that returns structured states and routes insufficient evidence to review.
- [x] A small SQLite database with case/status/reviewer/audit metadata and example SQL queries.
- [x] FastAPI endpoints and tests for both success and expected failure paths.
- [ ] Privacy notes that clearly distinguish a redaction demo from formal legal/security compliance.
- [x] A 3–5 minute demo script and a short list of design trade-offs.

Only describe capabilities in your resume after you have implemented and validated them. For example, say “built a prototype that…” rather than “deployed a HIPAA-compliant production system” unless that stronger claim is actually and formally justified.

---

## 14. Career Alignment: Common Core and Role-Specific Extensions

### Common core for both healthcare AI job types

- Python and structured data
- APIs and integration
- RAG, embeddings, vector/keyword retrieval
- LLM output validation and evaluation
- Healthcare workflow knowledge
- Privacy-aware handling, governance concepts, and human oversight
- Tests, documentation, and communication

### If targeting healthcare GenAI / agentic AI roles (e.g., the Optum description)

After the MVP, prioritize:
- Azure OpenAI / Azure AI services or another required model platform
- LangGraph workflow reliability and evaluation
- Docker, CI/CD, monitoring, model governance concepts
- Databricks, Azure ML, or AKS only as requested by target roles
- Clear discussion of production trade-offs

### If targeting healthcare integration / forward-deployed roles (e.g., the Deloitte description)

After the MVP, prioritize:
- SQL query practice and data quality
- FHIR API integration and mapping between systems
- HL7 v2 and X12 EDI basics
- AWS cloud fundamentals or the platform in the target job description
- Client discovery, translating requirements, documenting trade-offs, and demos

### Optional later extensions

- Deeper X12 transaction structure and mapping
- Knowledge graphs
- CrewAI or Microsoft Agent Framework, if a target role explicitly requires them
- More formal MLOps and deployment patterns
- A separate healthcare data engineering project with SQL/ETL/Databricks

---

## 15. Official References to Consult During Implementation

Always confirm version-specific details in current documentation while coding.

- HL7 FHIR R4 specification: https://hl7.org/fhir/R4/
- CMS Interoperability and Prior Authorization Final Rule (CMS-0057-F): https://www.cms.gov/newsroom/fact-sheets/cms-interoperability-prior-authorization-final-rule-cms-0057-f
- HHS Adopted Standards and Operating Rules (including X12 transactions): https://www.hhs.gov/guidance/document/adopted-standards-and-operating-rules
- HHS HIPAA overview: https://www.hhs.gov/hipaa/
- HHS guidance on de-identification: https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html
- HHS guidance on cloud computing and ePHI: https://www.hhs.gov/hipaa/for-professionals/special-topics/health-information-technology/cloud-computing/index.html
- FastAPI documentation: https://fastapi.tiangolo.com/
- LangGraph documentation: https://docs.langchain.com/oss/python/langgraph/overview
- Pydantic documentation: https://docs.pydantic.dev/
- Microsoft Presidio: https://microsoft.github.io/presidio/
- Chroma documentation: https://docs.trychroma.com/
- Docker documentation: https://docs.docker.com/
- GitHub Actions documentation: https://docs.github.com/actions

If a link or API has changed, use the latest official documentation rather than copying an outdated code sample.

---

## 16. Progress Tracker

Update this section as we progress.

### Current status
- [x] Phase 1 — Healthcare foundations
- [x] Phase 2 — FHIR and APIs
- [x] Phase 3 — RAG and retrieval evaluation
- [x] Phase 4 — LangGraph workflow
- [x] Phase 5 — API, quality, and delivery

### Daily checklist
- [x] Day 1 — EHR/EMR and healthcare participants
- [x] Day 2 — Claims and prior authorization
- [x] Day 3 — Privacy and standards overview
- [x] Day 4 — FHIR R4 resource basics and introductory fixture checks
- [x] Day 5 — REST APIs and FHIR search verified with mocked HTTP and a live local FHIR R4 server
- [x] Day 6 — Typed case summary, base FHIR R4 fixture validation, and SQLite exercise
- [x] Day 7 — HL7 v2 registration message and X12 transaction map
- [x] Day 8 — Cited evidence-review baseline
- [x] Day 9 — Vector search and tests
- [x] Day 10 — BM25 and hybrid retrieval
- [x] Day 11 — Citations, abstention, evaluation
- [x] Day 12 — State and schemas
- [x] Day 13 — Nodes and routing
- [x] Day 14 — Human-review checkpoint
- [x] Day 15 — Error handling and safety tests
- [x] Day 16 — End-to-end workflow
- [x] Day 17 — FastAPI endpoints
- [x] Day 18 — Audit trail and access-control design
- [x] Day 19 — Automated tests
- [x] Day 20 — Local Docker packaging (optional cloud deployment deferred)
- [x] Day 21 — README, demo, interview story

### Session notes

| Date | Day/lesson | What I completed | Errors / blockers | Next step |
|---|---|---|---|---|
| 28 Nov 2026 | Days 5–6 | Verified Day 5 with mocked HTTP. Fixed the `DocumentReference` fixture and ran the typed knee MRI summary locally. | Deferred live server verification to a follow-up. | Validate the fixtures against R4 and run the SQLite exercise. |
| 28 Nov 2026 | Day 6 | Validated all seven fixtures against the base R4 JSON Schema and the HL7 CLI. Seeded `SYN-AUTH-001` into SQLite and verified the four practice queries and repeat runs. All 42 tests passed. | Replaced the rejected example identifier namespace. The final run had zero errors and nine best-practice warnings. | Day 7 HL7 v2 and X12 orientation. |
| 28 Nov 2026 | Day 7 | Added a synthetic HL7 v2.5.1 registration walkthrough and a provider/payer X12 transaction map. Completed Phase 2. | Live FHIR-server check deferred to the Day 5 integration follow-up. | Day 8 evidence-review baseline with a synthetic knee MRI policy and an unrelated policy. |
| 29 Nov 2026 | Day 5 integration follow-up | Loaded Alex Example's seven synthetic resources from a running HAPI FHIR R4 server. Verified patient filtering, pagination and its limit, structured HTTP errors, and summary parity. All 49 automated tests passed. | The harness initially expected `not-found` for HTTP `404`. The rerun verified that the client preserved HAPI's actual issue code, `processing`. | Day 8 evidence-review baseline. |
| 10 Dec 2026 | Day 8 | Ranked synthetic policy criteria by keyword, cited the relevant policy and FHIR fields, and flagged missing symptom timing. All 61 automated tests passed. | Free-text timing still requires human review. | Day 9 vector search with the labeled queries. |
| 10 Dec 2026 | Day 9 | Added local MiniLM vector search and compared it with keyword search. Both passed the same six labeled queries. | Short queries without the service name can fall below the vector cutoff. | Day 10 BM25 and hybrid retrieval. |
| 10 Dec 2026 | Day 10 | Added BM25 and reciprocal rank fusion. Keyword, vector, BM25, and hybrid search each passed all six shared queries. | Hybrid search carried forward an out-of-scope BM25 match for `Shoulder MRI`. | Day 11 citations, abstention, and evaluation. |
| 10 Dec 2026 | Day 11 | Added exact policy quotes, service checks, and a 13-question comparison for all four methods. All four answer paths abstained on `Shoulder MRI`. | Evaluation covers two synthetic policies. | Day 12 workflow state and schemas. |
| 10 Dec 2026 | Day 12 | Verified typed state in a minimal LangGraph graph and validated cited draft results for both knee MRI fixture outcomes. | — | Day 13 workflow nodes and deterministic routing. |
| 12 Dec 2026 | Day 13 | Connected the synthetic FHIR loader, policy retrieval, and evidence review with explicit routes for draft recommendations and structured failures. | — | Day 14 human-review checkpoint. |
| 12 Dec 2026 | Day 14 | Added a review checkpoint, decision validation, and resume on the original workflow thread. Verified that invalid decisions leave the draft pending. | Checkpoints use in-memory storage. | Day 15 error handling and safety tests. |
| 12 Dec 2026 | Day 15 | Checked conflicting onset evidence, policy applicability, and draft completeness. Verified structured failures and simulated model errors. | — | Day 16 end-to-end workflow verification. |
| 12 Dec 2026 | Day 16 | Verified sufficient evidence, missing information, and invalid requests through the CLI. The ready case recorded a reviewer decision and preserved its original citations. Completed Phase 4. | — | Day 17 FastAPI endpoints. |
| 13 Dec 2026 | Day 17 | Added four FastAPI routes and tested review, validation, failure handling and concurrent writes. | Single-worker, in-memory demo only. | Day 18 persistence, audit and access-control design. |
| 14 Dec 2026 | Day 18 | Added SQLite checkpoints and metadata-only audit events. Tested recovery and rollback. | Access roles are documented only. | Day 19 automated testing and developer tooling. |
| 14 Dec 2026 | Day 19 | Configured GitHub Actions and Ruff. Locally verified 135 tests in a clean environment and all three optional MiniLM tests separately. | [GitHub Actions passed](https://github.com/balakrishna-arigala26/medauth-agentic/actions/runs/49254945079). | Day 20 Docker packaging. |
| 14 Dec 2026 | Day 20 | Verified the [local Compose demo](docs/guide.md#day-20-local-docker-demo) and preserved pending and completed reviews across two container replacements. | Local synthetic demo only. | Day 21 documentation and demo. |
| 14 Dec 2026 | Day 21 | Prepared the README, architecture diagram, isolated API replay, sample JSON and interview notes. | Synthetic results only. | Broaden the evaluation set and design authenticated access. |

---

## 17. Start Here: Lesson 1

When ready to begin, ask ChatGPT:

> Start this project using `healthcare_genai_engineer_master_roadmap.md`. Teach Day 1 only. Assume I want practical, interview-oriented explanations. Explain EHR vs. EMR, payer vs. provider, and the basic healthcare data flow in simple language. Then give me one small exercise and a clear completion check. Do not move to Day 2 until I have completed or reviewed Day 1.

**Remember:** The goal is not to memorize every healthcare standard in three weeks. The goal is to build a defensible, testable healthcare GenAI prototype and understand the engineering and domain decisions well enough to explain them in an interview.


---

## 18. Set Up the ChatGPT Project

1. Create a ChatGPT Project named **Healthcare GenAI Engineer — MedAuth-Agentic**.
2. Upload this file as a Project source.
3. Start a dedicated implementation chat inside that Project. Keep follow-up chats focused by phase (for example, “FHIR & APIs”, “RAG”, “LangGraph”, and “API/Deployment”) if one chat becomes unwieldy.
4. Keep the Git repository as the source of truth for code. The ChatGPT Project is the learning workspace; it is not a substitute for version control.
5. At the end of each phase, update the tracker in the repository copy of `ROADMAP.md` and record the current commit or files changed.

### First message to use in the project

> Read `healthcare_genai_engineer_master_roadmap.md` and follow it as our source of truth. Start with Day 1 only. Teach EHR vs. EMR, payer vs. provider, and a basic healthcare data flow in simple terms. Connect each concept to the MedAuth-Agentic use case. Give me a short exercise, check my answer, and update the progress tracker. Do not jump ahead to coding or Day 2 until the Day 1 completion check is done. Keep explanations interview-oriented and assume I want to understand the code rather than copy it blindly.
