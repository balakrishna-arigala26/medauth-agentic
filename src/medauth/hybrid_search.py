"""Run BM25 or hybrid policy retrieval and compare the Day 8–10 methods."""

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict

from .bm25_search import BM25PolicyIndex
from .policy_search import PolicyChunk, PolicyCitation, SearchHit, load_policy_chunks, search_policies
from .vector_search import LABELED_QUERIES, VectorHit, VectorPolicyIndex, evaluate_rankings, local_embedder

RANK_CONSTANT = 60


def fuse_rankings(bm25_hits: Sequence[SearchHit], vector_hits: Sequence[VectorHit]) -> list[SearchHit]:
    """Give each card 1/(60 + rank) per list. Ties keep BM25 order first."""
    scores: dict[PolicyCitation, float] = {}
    chunks: dict[PolicyCitation, PolicyChunk] = {}
    for hits in (bm25_hits, vector_hits):
        for rank, hit in enumerate(hits, start=1):
            citation = hit.chunk.citation
            chunks.setdefault(citation, hit.chunk)
            scores[citation] = scores.get(citation, 0.0) + 1 / (RANK_CONSTANT + rank)

    combined = [SearchHit(chunks[citation], score) for citation, score in scores.items()]
    return sorted(combined, key=lambda hit: hit.score, reverse=True)


def rank_policies(
    query: str,
    bm25: BM25PolicyIndex,
    vector: VectorPolicyIndex,
) -> dict[str, Sequence[SearchHit | VectorHit]]:
    if bm25.chunks != vector.chunks:
        raise ValueError("BM25 and vector comparison requires the same policy cards in the same order")

    bm25_hits = bm25.search(query)
    vector_hits = vector.search(query)
    return {
        "keyword": search_policies(query, bm25.chunks),
        "vector": vector_hits,
        "bm25": bm25_hits,
        "hybrid": fuse_rankings(bm25_hits, vector_hits),
    }


def compare_searches(bm25: BM25PolicyIndex, vector: VectorPolicyIndex, labels: list[dict]) -> dict:
    rows = evaluate_rankings(labels, lambda query: rank_policies(query, bm25, vector))
    return {
        "queries": len(rows),
        "passed": {
            method: sum(row[method]["passed"] for row in rows)
            for method in ("keyword", "vector", "bm25", "hybrid")
        },
        "results": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--query", help="Show policy text, source citations, and retrieval scores")
    mode.add_argument("--compare", action="store_true", help="Run the six shared labeled queries")
    parser.add_argument("--method", choices=("bm25", "hybrid"), default="hybrid")
    parser.add_argument("--download-model", action="store_true", help="Allow a first-time model download")
    args = parser.parse_args()

    try:
        chunks = load_policy_chunks()
        bm25 = BM25PolicyIndex(chunks)
        if args.compare or args.method == "hybrid":
            vector = VectorPolicyIndex(chunks, local_embedder(download_model=args.download_model))

        if args.compare:
            labels = json.loads(LABELED_QUERIES.read_text(encoding="utf-8"))
            result = compare_searches(bm25, vector, labels)
        else:
            hits = bm25.search(args.query)
            if args.method == "hybrid":
                hits = fuse_rankings(hits, vector.search(args.query))
            result = {
                "query": args.query,
                "method": args.method,
                "status": "MATCHES_FOUND" if hits else "NO_RELEVANT_POLICY",
                "hits": [asdict(hit) for hit in hits],
            }
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
