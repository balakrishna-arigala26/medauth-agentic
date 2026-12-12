from pathlib import Path

import pytest
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from medauth.evidence_review import review_case
from medauth.fhir.case_loader import FHIRCaseLoader
from medauth.fhir.case_summary import summarize_case
from medauth.policy_search import load_policy_chunks
from medauth.schemas import CriterionAssessment, RetrievedPassage, WorkflowResult
from medauth.workflow.state import WorkflowState


def test_langgraph_applies_a_partial_update_to_workflow_state():
    def receive_request(state: WorkflowState):
        assert state["request_id"] == "SYN-AUTH-001"
        return {"status": "RECEIVED"}

    graph = (
        StateGraph(WorkflowState)
        .add_node("receive_request", receive_request)
        .add_edge(START, "receive_request")
        .add_edge("receive_request", END)
        .compile()
    )
    result = graph.invoke({"request_id": "SYN-AUTH-001"})

    assert WorkflowResult.model_validate(result).status == "RECEIVED"
    assert WorkflowState.__required_keys__ == {"request_id"}


@pytest.fixture(params=[None, "2026-09-15"], ids=["missing-onset", "documented-onset"])
def reviewed_case(request):
    case = FHIRCaseLoader(Path("data/synthetic_fhir")).load_local_case("patient-demo-001")
    if request.param:
        case["condition"]["onsetDateTime"] = request.param
    chunks = load_policy_chunks()
    review = review_case(summarize_case(case, case_id="SYN-AUTH-001"), chunks)
    findings = tuple(CriterionAssessment.model_validate(finding) for finding in review.findings)
    citations = {finding.policy for finding in review.findings}
    passages = tuple(
        RetrievedPassage.model_validate(chunk) for chunk in chunks if chunk.citation in citations
    )
    return review, findings, passages


def test_result_round_trips_the_existing_cited_evidence_review(reviewed_case):
    review, findings, passages = reviewed_case
    assert review.status != "NO_APPLICABLE_POLICY"
    source_records = tuple(
        dict.fromkeys(item.source for finding in findings for item in finding.evidence)
    )
    missing = tuple(finding.missing_information for finding in findings if finding.missing_information)
    result = WorkflowResult(
        request_id=review.case_id,
        status="AWAITING_REVIEW",
        source_records=source_records,
        retrieved_passages=passages,
        findings=findings,
        missing_information=missing,
        recommendation=review.status,
    )

    assert (result.recommendation == "NEEDS_MORE_INFORMATION") == bool(result.missing_information)
    assert any(source.resource == "ServiceRequest/service-request-demo-001" for source in source_records)
    assert WorkflowResult.model_validate_json(result.model_dump_json()) == result


def test_result_rejects_policy_text_that_differs_from_the_cited_passage(reviewed_case):
    review, findings, passages = reviewed_case
    changed_finding = findings[0].model_dump()
    changed_finding["criterion_text"] = "An unsupported policy statement."
    finding = CriterionAssessment.model_validate(changed_finding)

    with pytest.raises(ValidationError, match="must quote its cited retrieved policy passage"):
        WorkflowResult(
            request_id=review.case_id,
            status="IN_PROGRESS",
            retrieved_passages=passages,
            findings=(finding,),
        )


@pytest.mark.parametrize(
    "fields",
    [
        {"request_id": "  "},
        {"clinical_notes": ["Raw synthetic note"]},
        {"status": "AWAITING_REVIEW", "recommendation": "APPROVE"},
        {"status": "AWAITING_REVIEW", "recommendation": "READY_FOR_REVIEW"},
        {"status": "AWAITING_REVIEW", "recommendation": "NEEDS_MORE_INFORMATION"},
        {"status": "FAILED"},
        {"status": "FAILED", "errors": ["INVALID_REQUEST"], "recommendation": "REFER_FOR_HUMAN_REVIEW"},
    ],
)
def test_result_rejects_invalid_payloads(fields):
    with pytest.raises(ValidationError):
        WorkflowResult.model_validate({"request_id": "SYN-AUTH-001", "status": "RECEIVED", **fields})


def test_failed_result_uses_a_structured_error_code():
    result = WorkflowResult(request_id="SYN-AUTH-001", status="FAILED", errors=("INVALID_REQUEST",))

    assert result.model_dump(mode="json")["errors"] == ["INVALID_REQUEST"]
