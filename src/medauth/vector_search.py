"""Search the synthetic policy criteria using local sentence embeddings."""

import argparse
import json
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from math import hypot, isfinite
from pathlib import Path

from .policy_search import PolicyChunk, SearchHit, load_policy_chunks, search_policies


MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
MIN_SCORE = 0.50
LABELED_QUERIES = Path("data/synthetic_policy_queries.json")

EmbeddingFunction = Callable[[list[str]], Sequence[Sequence[float]]]


@dataclass(frozen=True)
class VectorHit:
    chunk: PolicyChunk
    score: float


def local_embedder(*, download_model: bool = False) -> EmbeddingFunction:
    """Load the optional sentence transformer once and run it on the CPU."""
    try:
        from sentence_transformers import SentenceTransformer
    except ModuleNotFoundError as error:
        if error.name != "sentence_transformers":
            raise
        raise RuntimeError("Install the Day 9 sentence-transformers runtime from the README.") from error

    model = SentenceTransformer(
        MODEL_ID, revision=MODEL_REVISION, device="cpu", local_files_only=not download_model
    )

    def embed(texts: list[str]) -> list[list[float]]:
        return model.encode(texts, show_progress_bar=False).tolist()

    return embed


def _unit_vector(vector: Sequence[float]) -> tuple[float, ...]:
    length = hypot(*vector)
    if not isfinite(length) or length == 0:
        raise ValueError("Embeddings must have a finite, nonzero length")
    return tuple(value / length for value in vector)


class VectorPolicyIndex:
    """Keep one vector per policy criterion and search it by cosine similarity."""

    def __init__(self, chunks: tuple[PolicyChunk, ...], embed: EmbeddingFunction) -> None:
        self.chunks = chunks
        self._encoder = embed
        texts = [chunk.search_text for chunk in chunks]
        self._vectors = self._embed(texts) if texts else ()

    def _embed(self, texts: list[str]) -> tuple[tuple[float, ...], ...]:
        embeddings = self._encoder(texts)
        if len(embeddings) != len(texts):
            raise ValueError("The embedder must return one vector per text")
        vectors = tuple(_unit_vector(embedding) for embedding in embeddings)
        if len({len(vector) for vector in vectors}) != 1:
            raise ValueError("Embeddings must have the same number of dimensions")
        return vectors

    def search(self, query: str, *, min_score: float = MIN_SCORE) -> list[VectorHit]:
        if not -1 <= min_score <= 1:
            raise ValueError("The minimum cosine score must be between -1 and 1")
        query = query.strip()
        if not self.chunks or not any(character.isalnum() for character in query):
            return []

        (query_vector,) = self._embed([query])
        if len(query_vector) != len(self._vectors[0]):
            raise ValueError("The query and policy embeddings must have the same dimensions")

        hits = []
        for chunk, vector in zip(self.chunks, self._vectors, strict=True):
            score = sum(left * right for left, right in zip(query_vector, vector, strict=True))
            if score >= min_score:
                hits.append(VectorHit(chunk, score))
        return sorted(hits, key=lambda hit: hit.score, reverse=True)


def evaluate_top_result(hits: Sequence[SearchHit | VectorHit], label: dict) -> dict:
    if not hits:
        return {"top": None, "passed": label["expected_policy"] is None}

    hit = hits[0]
    citation = hit.chunk.citation
    return {
        "top": {**asdict(citation), "score": hit.score},
        "passed": (
            citation.policy_id == label["expected_policy"]
            and citation.criterion_id in label["acceptable_top_criteria"]
        ),
    }


def evaluate_rankings(
    labels: list[dict],
    rank: Callable[[str], dict[str, Sequence[SearchHit | VectorHit]]],
) -> list[dict]:
    """Check each method's first result against the same labels."""
    rows = []
    for label in labels:
        query = label["query"]
        row = {name: evaluate_top_result(hits, label) for name, hits in rank(query).items()}
        rows.append({"query": query, **row})
    return rows


def compare_searches(index: VectorPolicyIndex, labels: list[dict]) -> dict:
    """Score the Day 8 and Day 9 methods against the same labels."""
    rows = evaluate_rankings(
        labels, lambda query: {"keyword": search_policies(query, index.chunks), "vector": index.search(query)}
    )
    return {
        "queries": len(rows),
        "keyword_passed": sum(row["keyword"]["passed"] for row in rows),
        "vector_passed": sum(row["vector"]["passed"] for row in rows),
        "results": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--query", help="Show policy text, source citations, and cosine scores")
    mode.add_argument("--compare", action="store_true", help="Run the six shared labeled queries")
    parser.add_argument("--download-model", action="store_true", help="Allow a first-time model download")
    args = parser.parse_args()

    try:
        index = VectorPolicyIndex(load_policy_chunks(), local_embedder(download_model=args.download_model))
        if args.compare:
            labels = json.loads(LABELED_QUERIES.read_text(encoding="utf-8"))
            result = compare_searches(index, labels)
        else:
            hits = index.search(args.query)
            result = {
                "query": args.query,
                "status": "MATCHES_FOUND" if hits else "NO_RELEVANT_POLICY",
                "hits": [asdict(hit) for hit in hits],
            }
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
