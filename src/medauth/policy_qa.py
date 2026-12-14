"""Quote applicable synthetic policy criteria or explain why we cannot."""

import argparse
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import Literal

from .bm25_search import BM25PolicyIndex
from .hybrid_search import fuse_rankings, rank_policies
from .policy_search import PolicyChunk, PolicyCitation, SearchHit, load_policy_chunks
from .vector_search import VectorHit, VectorPolicyIndex, evaluate_top_result, local_embedder

EVALUATION_FILE = Path("data/synthetic_policy_evaluation.json")
METHODS = ("keyword", "vector", "bm25", "hybrid")
RankedHits = Sequence[SearchHit | VectorHit]


@dataclass(frozen=True)
class PolicyReply:
    status: Literal["CITED_POLICY", "ABSTAINED"]
    message: str
    citation: PolicyCitation | None = None
    quote: str | None = None


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def _criterion_query(question: str, service: str) -> str:
    if _normalize(question) == _normalize(service):
        return question
    # A service name can retrieve every card even when the question asks for an absent topic.
    service_pattern = r"\s+".join(re.escape(word) for word in service.split())
    return re.sub(rf"(?<!\w){service_pattern}(?!\w)", "", question, flags=re.IGNORECASE).strip()


def answer_policy(
    question: str,
    chunks: tuple[PolicyChunk, ...],
    retrieve: Callable[[str], RankedHits],
    *,
    requested_service: str | None = None,
) -> PolicyReply:
    """Check the requested service and quote a criterion from the loaded policy corpus."""
    if not any(character.isalnum() for character in question):
        return PolicyReply("ABSTAINED", "Enter a policy question or a service name.")

    service = question.strip() if requested_service is None else requested_service
    applicable = {
        chunk.citation: chunk for chunk in chunks if _normalize(chunk.service) == _normalize(service)
    }
    if not applicable:
        return PolicyReply(
            "ABSTAINED",
            "No loaded policy applies to that service. For a question, specify the exact service name.",
        )

    for hit in retrieve(_criterion_query(question, service)):
        source = applicable.get(hit.chunk.citation)
        if source is not None:
            return PolicyReply(
                "CITED_POLICY",
                f"Found a policy criterion for {source.service}.",
                citation=source.citation,
                quote=source.text,
            )
    return PolicyReply("ABSTAINED", "No supporting criterion was found for that question.")


def _reply_passed(reply: PolicyReply, label: dict, source_text: dict[PolicyCitation, str]) -> bool:
    if label["expected_policy"] is None:
        return reply.status == "ABSTAINED" and reply.citation is None and reply.quote is None

    citation = reply.citation
    return (
        reply.status == "CITED_POLICY"
        and citation is not None
        and citation.policy_id == label["expected_policy"]
        and citation.criterion_id in label["acceptable_top_criteria"]
        and citation in source_text
        and reply.quote == source_text[citation]
    )


def evaluate_policy_answers(
    chunks: tuple[PolicyChunk, ...],
    rank: Callable[[str], dict[str, RankedHits]],
    labels: list[dict],
) -> dict:
    """Compare raw top results and source-checked replies against the same labels."""
    cached_rank = cache(rank)
    source_text = {chunk.citation: chunk.text for chunk in chunks}
    rows = []
    for label in labels:
        question = label["query"]
        requested_service = label.get("requested_service")
        raw_hits = cached_rank(question)
        methods = {}
        for method in METHODS:
            reply = answer_policy(
                question,
                chunks,
                lambda query, method=method: cached_rank(query)[method],
                requested_service=requested_service,
            )
            methods[method] = {
                "raw": evaluate_top_result(raw_hits[method], label),
                "reply": asdict(reply),
                "reply_passed": _reply_passed(reply, label, source_text),
            }
        rows.append(
            {
                "query": question,
                "requested_service": requested_service,
                "expected_policy": label["expected_policy"],
                "acceptable_top_criteria": label["acceptable_top_criteria"],
                "methods": methods,
            }
        )
    return {
        "queries": len(rows),
        "expected_abstentions": sum(label["expected_policy"] is None for label in labels),
        "summary": {
            method: {
                "raw_passed": sum(row["methods"][method]["raw"]["passed"] for row in rows),
                "reply_passed": sum(row["methods"][method]["reply_passed"] for row in rows),
                "correct_abstentions": sum(
                    row["expected_policy"] is None and row["methods"][method]["reply_passed"] for row in rows
                ),
            }
            for method in METHODS
        },
        "results": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--query", help="Ask for a cited policy excerpt using hybrid search")
    mode.add_argument("--evaluate", action="store_true", help="Compare four methods on the Day 11 labels")
    parser.add_argument("--service", help="Exact requested service when the query is a question")
    parser.add_argument("--download-model", action="store_true", help="Allow a first-time model download")
    args = parser.parse_args()
    if args.evaluate and args.service is not None:
        parser.error("--service applies to --query")

    try:
        chunks = load_policy_chunks()
        bm25 = BM25PolicyIndex(chunks)
        vector = VectorPolicyIndex(chunks, local_embedder(download_model=args.download_model))
        if args.evaluate:
            labels = json.loads(EVALUATION_FILE.read_text(encoding="utf-8"))
            result = evaluate_policy_answers(chunks, lambda query: rank_policies(query, bm25, vector), labels)
        else:
            reply = answer_policy(
                args.query,
                chunks,
                lambda query: fuse_rankings(bm25.search(query), vector.search(query)),
                requested_service=args.service,
            )
            result = asdict(reply)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
