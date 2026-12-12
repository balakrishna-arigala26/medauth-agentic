"""Run the Day 13 synthetic prior-authorization workflow."""

import argparse
from functools import partial
from pathlib import Path
from typing import Literal

from langgraph.graph import END, START, StateGraph

from medauth.policy_search import POLICY_FILES
from medauth.workflow.nodes import (
    assess_evidence,
    load_case,
    prepare_result,
    retrieve_policy,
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
):
    """Compile one graph with explicit routes for draft recommendations and failures."""
    graph = StateGraph(WorkflowState, input_schema=WorkflowInput, output_schema=WorkflowOutput)
    graph.add_node("validate_request", validate_request)
    graph.add_node("load_case", partial(load_case, fixture_dir=fixture_dir))
    graph.add_node("retrieve_policy", partial(retrieve_policy, policy_paths=policy_paths))
    graph.add_node("assess_evidence", assess_evidence)
    graph.add_node("failed", prepare_result)
    graph.add_node("ready_for_review", partial(prepare_result, recommendation="READY_FOR_REVIEW"))
    graph.add_node(
        "needs_more_information", partial(prepare_result, recommendation="NEEDS_MORE_INFORMATION")
    )
    graph.add_node(
        "refer_for_human_review", partial(prepare_result, recommendation="REFER_FOR_HUMAN_REVIEW")
    )

    graph.add_edge(START, "validate_request")
    graph.add_conditional_edges(
        "validate_request", lambda state: bool(state.get("errors")), {True: "failed", False: "load_case"}
    )
    graph.add_conditional_edges("load_case", route_after_load)
    graph.add_conditional_edges("retrieve_policy", route_after_retrieval)
    graph.add_conditional_edges("assess_evidence", route_after_assessment)
    for node in ("failed", "ready_for_review", "needs_more_information", "refer_for_human_review"):
        graph.add_edge(node, END)
    return graph.compile()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-id", default="SYN-AUTH-001")
    parser.add_argument("--patient-reference", default="Patient/patient-demo-001")
    parser.add_argument("--fixture-dir", type=Path, default=Path("data/synthetic_fhir"))
    args = parser.parse_args()

    graph = build_workflow(fixture_dir=args.fixture_dir)
    result = graph.invoke({
        "request_id": args.request_id,
        "patient_reference": args.patient_reference,
    })["result"]
    print(result.model_dump_json(indent=2))
    return int(result.status == "FAILED")


if __name__ == "__main__":
    raise SystemExit(main())
