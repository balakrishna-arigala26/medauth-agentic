import json
import os
import sys

import pytest

from medauth import hybrid_search
from medauth.bm25_search import BM25PolicyIndex
from medauth.hybrid_search import compare_searches, fuse_rankings
from medauth.policy_search import PolicyChunk, PolicyCitation, SearchHit, load_policy_chunks
from medauth.vector_search import LABELED_QUERIES, VectorHit, VectorPolicyIndex, local_embedder


def _card(criterion_id: str, text: str) -> PolicyChunk:
    return PolicyChunk(PolicyCitation("synthetic-test", "1", "Rules", criterion_id), "Demo", text)


def test_bm25_gives_rare_matching_terms_more_weight():
    common = _card("common", "MRI details")
    rare = _card("rare", "ultrasound details")
    index = BM25PolicyIndex((common, _card("second-common", "MRI notes"), rare))

    hits = index.search("MRI ultrasound")

    assert hits[0].chunk == rare
    assert hits[0].score > hits[1].score


def test_bm25_accounts_for_card_length_and_repetition():
    short = _card("short", "MRI")
    long = _card("long", "MRI details and scheduling notes")
    repeated = _card("repeated", "MRI MRI details")

    length_hits = BM25PolicyIndex((long, short)).search("MRI")
    frequency_hits = BM25PolicyIndex((repeated, _card("single", "MRI preparation details"))).search("MRI")

    assert [hit.chunk for hit in length_hits] == [short, long]
    assert frequency_hits[0].chunk == repeated


@pytest.mark.parametrize("code", ["DEMO-101", "M25.561"])
def test_bm25_keeps_an_exact_code_together(code):
    exact = _card("exact", f"Reference {code}.")
    separated = _card("separated", code.replace("-", " ").replace(".", " "))
    index = BM25PolicyIndex((separated, exact))

    assert [hit.chunk for hit in index.search(code.lower())] == [exact]


@pytest.mark.parametrize("query", ["shoulder", " ", "?!"])
def test_bm25_and_hybrid_return_no_hits_when_neither_has_a_match(query):
    assert BM25PolicyIndex(load_policy_chunks()).search(query) == []
    assert BM25PolicyIndex(()).search(query) == []
    assert fuse_rankings([], []) == []


def test_rrf_promotes_a_card_found_by_both_searches():
    bm25_first, shared, vector_first, *_ = load_policy_chunks()
    bm25_hits = [SearchHit(bm25_first, 99), SearchHit(shared, 2)]
    vector_hits = [VectorHit(vector_first, 0.9), VectorHit(shared, 0.6)]

    hits = fuse_rankings(bm25_hits, vector_hits)

    assert [hit.chunk for hit in hits] == [shared, bm25_first, vector_first]
    assert [hit.score for hit in hits] == pytest.approx([2 / 62, 1 / 61, 1 / 61])


def test_rrf_keeps_a_match_from_either_search_on_its_own():
    card = load_policy_chunks()[0]
    expected = [SearchHit(card, 1 / 61)]
    assert fuse_rankings([SearchHit(card, 2)], []) == expected
    assert fuse_rankings([], [VectorHit(card, 0.6)]) == expected


def test_bm25_cli_does_not_load_the_embedding_model(monkeypatch, capsys):
    def unexpected_model(**_):
        pytest.fail("BM25 should work without the embedding model")

    monkeypatch.setattr(hybrid_search, "local_embedder", unexpected_model)
    monkeypatch.setattr(sys, "argv", ["hybrid_search", "--method", "bm25", "--query", "MRI"])
    hybrid_search.main()

    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "MATCHES_FOUND"
    assert result["hits"][0]["chunk"]["citation"]["policy_id"] == "synthetic-knee-mri"


@pytest.mark.skipif(os.environ.get("MEDAUTH_TEST_LOCAL_MODEL") != "1", reason="requires local MiniLM")
def test_real_model_comparison_and_single_search_matches():
    chunks = load_policy_chunks()
    bm25 = BM25PolicyIndex(chunks)
    vector = VectorPolicyIndex(chunks, local_embedder())
    labels = json.loads(LABELED_QUERIES.read_text(encoding="utf-8"))

    report = compare_searches(bm25, vector, labels)
    assert report["passed"] == dict.fromkeys(("keyword", "vector", "bm25", "hybrid"), len(labels)), report

    bm25_only = "How long has it hurt?"
    vector_only = "Auditory assessment"
    assert vector.search(bm25_only) == []
    assert bm25.search(vector_only) == []
    assert fuse_rankings(bm25.search(bm25_only), [])[0].chunk.citation.criterion_id == "symptom-timing"
    assert fuse_rankings([], vector.search(vector_only))[0].chunk.citation.criterion_id == "hearing-symptoms"
