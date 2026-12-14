# MedAuth-Agentic demo and interview notes

[Project overview](../README.md) · [Recorded JSON](review_example.json) · [Recovery and audit design](workflow_audit.md)

## Four-minute walkthrough

Before the interview, run the command once from the repository root with Python 3.12 and uv. Open the [order](../data/synthetic_fhir/service_request.json), [condition](../data/synthetic_fhir/condition.json), [policy](../knee_mri_policy.json) and [recorded exchange](review_example.json) in separate tabs. The script uses temporary storage and a simulated reviewer. For a live manual review, use the [Swagger instructions](guide.md#run-the-day-17-api).

### 0:00–0:40 | Start with the missing field

Show the order and follow `reasonReference[0]` to the condition.

> The request is for a knee MRI. The record gives a reason for the order, but the policy also asks when the symptoms started. That field is missing. My goal was to help a reviewer see what the record supports and what question to ask next.

### 0:40–1:30 | Run the case

```bash
uv run --locked python scripts/demo_review.py
```

Point to the two `MET` rows and the `INSUFFICIENT_EVIDENCE` row. In the JSON, open `draft.findings` and compare the timing criterion with the policy's `symptom-timing` entry.

> The draft cites the order and the linked condition. For timing, it quotes the policy and asks for documentation. There is no patient date to cite, so the evidence list stays empty. I kept the criterion status separate from the workflow status so a reviewer can distinguish missing evidence from an unfinished review.

### 1:30–2:30 | Show the human checkpoint

Show the [architecture diagram](../README.md#how-the-review-works), then compare `draft`, `review` and `completed` in the JSON.

> LangGraph pauses the case. The script closes the API, reopens the same SQLite database and checks that the draft is identical. It then simulates a reviewer selecting REQUEST_MORE_INFORMATION. COMPLETED means we recorded that action. The missing evidence and original recommendation are still visible. A repeat action returns HTTP 409.

For a deeper technical question, open the [transaction code](../src/medauth/persistence.py) and [rollback tests](../tests/test_api.py). A failed audit insert rolls back the corresponding checkpoint change, so a reviewer can retry.

### 2:30–3:20 | Explain one retrieval mistake

Show the [evaluation table](guide.md#evaluation-results).

> I separately evaluated four search methods on 13 fictional policy questions. The hybrid search surfaced knee MRI text for a shoulder MRI query. I added a service check so the system could abstain. The raw hybrid results matched ten labels. The checked replies matched all thirteen, including six abstentions. I would test this on unseen examples before drawing broader conclusions.

### 3:20–4:00 | Close with the engineering trade-off

> Explicit rules made the three findings easy to trace. They also limit the system to the policy version and fields I implemented. SQLite makes local recovery easy to demonstrate with a single worker. Before sharing a service I would add authenticated reviewer assignments and test access boundaries. For evaluation I would add new policy versions and cases where two sources disagree.

## Interview answers

**Why use LangGraph for deterministic rules?** The branching, pause and resume are the interesting parts. A request can fail, need clarification or produce a reviewable draft. Saving the thread lets a reviewer resume without reconstructing the case. A smaller application could also implement those states directly in SQL.

**What happens if the evidence is sufficient?** The [end-to-end test](../tests/test_workflow_cli.py) adds an onset date to a temporary copy of the fixture. All three findings become `MET` and the draft is `READY_FOR_REVIEW`. A reviewer still needs to act. The public demo fixture remains unchanged.

**Where does machine learning enter the project?** The optional retrieval experiment embeds questions and policy criteria with MiniLM and combines vector and BM25 rankings using reciprocal rank fusion. The API uses keyword selection and deterministic rules. No generative model issues decisions.

**What would you measure next?** Hold out new service names and policy versions. Score incorrect citations, missed evidence, unsupported answers and unnecessary abstentions separately. Track agreement with independently reviewed labels.

## Résumé bullets

- Built a Python and FastAPI prototype that reviews seven synthetic FHIR R4 resources against a knee MRI checklist, cites supporting fields and flags missing documentation.
- Implemented resumable LangGraph reviews with SQLite checkpoints and transactional audit events, then verified draft and decision recovery across two Docker container replacements.
- Evaluated keyword, BM25, MiniLM and hybrid retrieval on 13 labeled synthetic questions across two fictional policies. The checked hybrid responses matched all 13 labels, including six expected abstentions.
