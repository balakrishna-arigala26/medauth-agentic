# Day 7 · HL7 v2 and X12 in the knee MRI case

This exercise follows the runnable synthetic case `SYN-AUTH-001` from an outpatient registration to the insurance transactions that might follow. Use the event message to find the patient and visit identifiers, then match each insurance question to an X12 transaction. [Knee MRI demo](../README.md#run-the-day-6-knee-mri-example)

## Read an HL7 v2.5.1 registration message

The fictional clinic's registration system sends an `ADT^A04^ADT_A01` message to another clinic system when Alex Example checks in for an outpatient visit. `ADT` is the message type, `A04` is the registration trigger, and `ADT_A01` names the message structure used by that trigger. This is an illustrative message shown one segment per line. [HL7 v2.5.1 patient administration, §3.3.4](https://hl7.eu/HL7v2x/v251/std251/ch03.html)

```text
MSH|^~\&|REGISTRATION|DEMO-CLINIC|EHR|DEMO-CLINIC|20260915090000+0000||ADT^A04^ADT_A01|SYN-MSG-001|T|2.5.1
EVN||20260915090000+0000
PID|1||SYN-MRN-001^^^DEMO-CLINIC^MR||Example^Alex
PV1|1|O|||||||||||||||||encounter-demo-001
```

Read the three-letter segment name first. `|` separates fields, `^` separates components within a field, and adjacent pipes preserve an empty field so later fields keep their positions. In `MSH`, the first pipe is itself `MSH-1` and the following encoding characters are `MSH-2`. [HL7 v2.5.1 control, §2.5](https://hl7.eu/HL7v2x/v251/std251/ch02.html)

| Segment | What to read in this example |
|---|---|
| `MSH` · Message header | `MSH-9` identifies the registration event, `MSH-10` is the message control ID `SYN-MSG-001`, `MSH-11` marks training (`T`), and `MSH-12` gives the version (`2.5.1`). |
| `EVN` · Event metadata | `EVN-2` is the time the event was recorded, 15 September 2026 at 09:00 UTC. `EVN-1` is empty because the trigger is carried in `MSH-9`. |
| `PID` · Patient identification | `PID-3` carries the medical record number `SYN-MRN-001`, assigning authority `DEMO-CLINIC`, and identifier type `MR`. `PID-5` carries the name as family name followed by given name. |
| `PV1` · Patient visit | `PV1-2` is `O` for outpatient. `PV1-19` carries the demo visit number `encounter-demo-001`. |

In the FHIR fixtures, `SYN-MRN-001` is the value of `Patient.identifier`, and `patient-demo-001` is the FHIR resource ID. The example uses the same visit label as the FHIR `Encounter.id` so you can follow the case across both representations. A real integration needs an explicit identifier mapping. MedAuth-Agentic reads the MRI order from the FHIR `ServiceRequest` fixture. [Patient](../data/synthetic_fhir/patient.json) · [Encounter](../data/synthetic_fhir/encounter.json) · [ServiceRequest](../data/synthetic_fhir/service_request.json)

## Map the X12 business transactions

This is an illustrative provider-to-payer workflow. Read each row as a separate business exchange. [X12 health care transaction flow](https://x12.org/flow/health-care) · [CMS transaction standards](https://www.cms.gov/priorities/key-initiatives/burden-reduction/administrative-simplification/hipaa/adopted-standards-operating-rules)

| X12 | Direction in this example | Business purpose | Knee MRI example |
|---|---|---|---|
| **270** | Provider → payer | Eligibility and benefit inquiry | The clinic asks about the member's eligibility and applicable benefits for the relevant date. |
| **271** | Payer → provider | Eligibility and benefit response | The plan returns eligibility and available benefit information. |
| **278** | Provider → payer or review organization, then response back | Health care services review, including prior authorization and referrals | If authorization is required, the clinic requests review of the planned MRI. The reviewer returns a response. |
| **837** | Provider → payer | Health care claim submission or encounter reporting | If the MRI is performed and billed, the provider submits a claim for the service. |
| **835** | Payer → provider | Claim payment and remittance advice | The payer reports how the claim was processed, including payment or adjustments where applicable. |

Eligibility, authorization, and claim payment are separate decisions. A `271` can report active coverage, the `278` exchange addresses review of the planned service, and a later `835` explains the outcome of a submitted claim. The project uses FHIR case data to prepare evidence for the review step. [X12 health care transaction flow](https://x12.org/flow/health-care) · [CMS remittance advice](https://www.cms.gov/priorities/key-initiatives/burden-reduction/administrative-simplification/transactions/health-care-payment-remittance-advice-electronic-funds-transfer)

## Check your understanding

1. Which fields identify the event, patient, and visit? `MSH-9`, `PID-3`, and `PV1-19`.
2. The clinic asks whether the member has coverage. Which messages are exchanged? `270` inquiry followed by a `271` response.
3. The clinic asks the plan to review the planned MRI. Which transaction applies? `278` request and response.
4. The provider wants to submit the bill and later explain a payment adjustment. Which transactions should it look for? `837` for the claim and `835` for the remittance advice.
