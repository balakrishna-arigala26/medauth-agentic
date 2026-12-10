import json
import os

import pytest

from medauth.policy_search import load_policy_chunks, search_policies
from medauth.vector_search import LABELED_QUERIES, VectorPolicyIndex, compare_searches, local_embedder


def test_vector_search_ranks_by_cosine_and_keeps_original_policy_text():
    timing, reason, *_ = load_policy_chunks()
    vectors = {
        timing.search_text: [0, 2],
        reason.search_text: [10, 10],
        "When did the pain begin?": [0, 3],
    }
    index = VectorPolicyIndex((timing, reason), lambda texts: [vectors[text] for text in texts])

    hits = index.search("  When did the pain begin?  ")

    assert [hit.chunk for hit in hits] == [timing, reason]
    assert [hit.score for hit in hits] == pytest.approx([1.0, 2 ** -0.5])
    assert [hit.chunk for hit in index.search("When did the pain begin?", min_score=0.8)] == [timing]


def test_search_ignores_blank_and_weak_queries_without_making_claims():
    timing, *_ = load_policy_chunks()
    calls = []

    def embed(texts):
        calls.extend(texts)
        return [[1, 0] if text == timing.search_text else [0, 1] for text in texts]

    index = VectorPolicyIndex((timing,), embed)

    assert index.search("   ") == []
    assert index.search("?!") == []
    assert calls == [timing.search_text]
    assert index.search("shoulder") == []
    assert calls == [timing.search_text, "shoulder"]


def test_empty_index_does_not_call_embedder():
    def embed(_):
        pytest.fail("An empty policy index should not call the embedder")

    assert VectorPolicyIndex((), embed).search("MRI") == []


@pytest.mark.parametrize("embeddings", [[], [[0, 0]], [[float("nan"), 1]]])
def test_bad_document_embeddings_raise(embeddings):
    timing, *_ = load_policy_chunks()
    with pytest.raises(ValueError, match="vector|Embeddings"):
        VectorPolicyIndex((timing,), lambda _: embeddings)


def test_query_embedding_must_match_index_dimensions():
    timing, *_ = load_policy_chunks()
    vectors = {timing.search_text: [1, 0], "MRI": [1, 0, 0]}
    index = VectorPolicyIndex((timing,), lambda texts: [vectors[text] for text in texts])
    with pytest.raises(ValueError, match="same dimensions"):
        index.search("MRI")


def test_comparison_uses_the_same_labels_for_both_methods():
    hearing = load_policy_chunks()[-1]
    vectors = {hearing.search_text: [1, 0], "auditory": [1, 0], "shoulder": [0, 1]}
    index = VectorPolicyIndex((hearing,), lambda texts: [vectors[text] for text in texts])
    labels = [
        {
            "query": "auditory",
            "expected_policy": "synthetic-hearing-test",
            "acceptable_top_criteria": ["hearing-symptoms"],
        },
        {"query": "shoulder", "expected_policy": None, "acceptable_top_criteria": []},
    ]

    report = compare_searches(index, labels)

    assert (report["keyword_passed"], report["vector_passed"], report["queries"]) == (1, 2, 2)
    assert report["results"][0]["vector"]["top"]["criterion_id"] == "hearing-symptoms"


@pytest.mark.skipif(os.environ.get("MEDAUTH_TEST_LOCAL_MODEL") != "1", reason="requires local MiniLM")
def test_local_model_against_shared_queries():
    chunks = load_policy_chunks()
    index = VectorPolicyIndex(chunks, local_embedder())
    labels = json.loads(LABELED_QUERIES.read_text(encoding="utf-8"))
    report = compare_searches(index, labels)

    assert report["keyword_passed"] == len(labels), report
    assert report["vector_passed"] == len(labels), report
    assert search_policies("Auditory assessment", chunks) == []
    assert index.search("Auditory assessment")[0].chunk.citation.criterion_id == "hearing-symptoms"
    assert index.search("Shoulder MRI") == []
