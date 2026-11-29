# Prior-Authorization Criteria Checklist

> Educational checklist for the synthetic MedAuth-Agentic scenario. Not a real clinical policy.

## Case

- Case ID: SYN-AUTH-001
- Patient: Alex Example (fictional)
- Provider: City Clinic (fictional)
- Payer: Example Health Plan (fictional)
- Requested service: Knee MRI

## Criteria Assessment

| Criterion | Evidence available | Status |
|---|---|---|
| Diagnosis or clinical reason documented | `ServiceRequest.reasonReference` links to the condition record, which documents knee pain in `Condition.code.text`. | MET |
| Symptom duration documented | The clinical summary in `DocumentReference.content[0].attachment.data` documents knee discomfort and the MRI request. The submitted records provide neither an onset date nor a duration for the knee symptoms. | INSUFFICIENT_EVIDENCE |
| Requested service identified | `ServiceRequest.code.text` identifies the service as `Knee MRI`. | MET |

## Status Definitions

- MET: The available evidence supports the criterion.
- NOT_MET: Available evidence indicates the criterion is not satisfied.
- INSUFFICIENT_EVIDENCE: There is not enough reliable information to assess the criterion.

Missing documentation does not automatically mean that a clinical criterion is NOT_MET.

## Missing Information

The missing evidence for this fictional policy is a clinical note or addendum that records when Alex Example's knee symptoms began or how long they have lasted. The existing clinical summary is available for review.

## Draft Workflow Outcome

Suggested status: NEEDS_MORE_INFORMATION

Next action: Route the case for human review and request documentation of knee symptom duration.

The suggested status is a workflow outcome for this educational example, not a real insurance decision.

## Safety Rules

- Do not invent missing clinical information.
- Preserve policy document identifiers and evidence references when available.
- Distinguish evidence from interpretation.
- Use INSUFFICIENT_EVIDENCE when the available information is inadequate.
- Keep a human reviewer responsible for the final decision.

## Diagnosis and Service Coding Checks

These are additional prototype checks. Whether a code is mandatory
depends on the applicable payer policy and requested service.

| Criterion | Current evidence | Status |
|---|---|---|
| Diagnosis code identified and supported, when required | The condition record gives a text description of knee pain without a diagnosis code. | INSUFFICIENT_EVIDENCE |
| Requested service code identified and validated, when required | The service request gives `Knee MRI` as text without a procedure code. | INSUFFICIENT_EVIDENCE |

### Coding Review Rules

- ICD-10-CM means International Classification of Diseases, Tenth Revision, Clinical Modification.
- CPT means Current Procedural Terminology.
- HCPCS means Healthcare Common Procedure Coding System.
- Do not invent or guess codes.
- Do not treat an unassigned code as proof that the clinical criterion is not met.
- Confirm the applicable coding system and payer requirements before implementation.
- Send unresolved coding questions to a human reviewer.
