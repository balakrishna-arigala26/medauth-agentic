"""Run the synthetic prior-authorization workflow and review checkpoint."""

import argparse
import sqlite3
from functools import partial
from pathlib import Path
from typing import Literal, get_args

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command
from pydantic import ValidationError

from medauth.evidence_review import ReviewEvidence
from medauth.fhir.case_summary import Evidence, Source
from medauth.policy_search import POLICY_FILES, PolicyChunk, PolicyCitation
from medauth.schemas import (
    CriterionAssessment,
    ReviewAction,
    ReviewerDecision,
    SourceReference,
    WorkflowResult,
)
from medauth.workflow.nodes import (
    assess_evidence,
    load_case,
    prepare_result,
    retrieve_policy,
    review_draft,
    validate_request,
)
from medauth.workflow.state import WorkflowInput, WorkflowOutput, WorkflowState


def route_after_load(
    state: WorkflowState,
) -> Literal["failed", "needs_more_information", "retrieve_policy"]:
    if state.get("errors"):
        return "failed"
    if state["case_evidence"].requested_service is None:
        return "needs_more_information"
    return "retrieve_policy"


def route_after_retrieval(
    state: WorkflowState,
) -> Literal["failed", "refer_for_human_review", "assess_evidence"]:
    if state.get("errors"):
        return "failed"
    return "assess_evidence" if state["retrieved_passages"] else "refer_for_human_review"


def route_after_assessment(
    state: WorkflowState,
) -> Literal["failed", "needs_more_information", "ready_for_review"]:
    if state.get("errors"):
        return "failed"
    return "needs_more_information" if state["missing_information"] else "ready_for_review"


def build_workflow(
    *,
    fixture_dir: Path = Path("data/synthetic_fhir"),
    policy_paths: tuple[Path, ...] = POLICY_FILES,
    db: sqlite3.Connection | None = None,
):
    """Compile the graph. Callers supply a unique thread ID per request."""
    graph = StateGraph(WorkflowState, input_schema=WorkflowInput, output_schema=WorkflowOutput)
    graph.add_node("validate_request", validate_request)
    graph.add_node("load_case", partial(load_case, fixture_dir=fixture_dir))
    graph.add_node("retrieve_policy", partial(retrieve_policy, policy_paths=policy_paths))
    graph.add_node("assess_evidence", assess_evidence)
    graph.add_node("failed", prepare_result)
    graph.add_node("ready_for_review", partial(prepare_result, recommendation="READY_FOR_REVIEW"))
    graph.add_node("needs_more_information", partial(prepare_result, recommendation="NEEDS_MORE_INFORMATION"))
    graph.add_node("refer_for_human_review", partial(prepare_result, recommendation="REFER_FOR_HUMAN_REVIEW"))
    graph.add_node("review_draft", review_draft)

    graph.add_edge(START, "validate_request")
    graph.add_conditional_edges(
        "validate_request", lambda state: bool(state.get("errors")), {True: "failed", False: "load_case"}
    )
    graph.add_conditional_edges("load_case", route_after_load)
    graph.add_conditional_edges("retrieve_policy", route_after_retrieval)
    graph.add_conditional_edges("assess_evidence", route_after_assessment)
    graph.add_edge("failed", END)
    for node in ("ready_for_review", "needs_more_information", "refer_for_human_review"):
        graph.add_conditional_edges(
            node, lambda state: state["status"] == "AWAITING_REVIEW", {True: "review_draft", False: END}
        )
    graph.add_conditional_edges(
        "review_draft", lambda state: bool(state.get("review_error")), {True: "review_draft", False: END}
    )
    checkpoint_types = (
        ReviewEvidence,
        Evidence,
        Source,
        PolicyChunk,
        PolicyCitation,
        CriterionAssessment,
        SourceReference,
        WorkflowResult,
    )
    serializer = JsonPlusSerializer(
        allowed_msgpack_modules=[(cls.__module__, cls.__qualname__) for cls in checkpoint_types]
    )
    if db is None:
        return graph.compile(checkpointer=InMemorySaver(serde=serializer))
    saver = SqliteSaver(db, serde=serializer)
    saver.setup()
    return graph.compile(checkpointer=saver)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-id", default="SYN-AUTH-001")
    parser.add_argument("--patient-reference", default="Patient/patient-demo-001")
    parser.add_argument("--fixture-dir", type=Path, default=Path("data/synthetic_fhir"))
    parser.add_argument("--review-decision", choices=get_args(ReviewAction))
    parser.add_argument("--review-comment")
    args = parser.parse_args()

    decision = None
    if args.review_decision is not None:
        try:
            decision = ReviewerDecision(decision=args.review_decision, comment=args.review_comment)
        except ValidationError:
            parser.error("--review-comment must be nonblank when supplied")
    elif args.review_comment is not None:
        parser.error("--review-comment requires --review-decision")

    graph = build_workflow(fixture_dir=args.fixture_dir)
    config = {"configurable": {"thread_id": "cli-review"}}
    output = graph.invoke(
        {
            "request_id": args.request_id,
            "patient_reference": args.patient_reference,
        },
        config=config,
        version="v2",
    )
    if decision is not None and output.interrupts:
        output = graph.invoke(Command(resume=decision.model_dump(mode="json")), config=config, version="v2")
    result = output.value["result"]
    print(result.model_dump_json(indent=2))
    return int(result.status == "FAILED")


if __name__ == "__main__":
    raise SystemExit(main())
