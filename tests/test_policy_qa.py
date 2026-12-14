import json
import os
import sys
from dataclasses import replace

import pytest

from medauth import policy_qa
from medauth.bm25_search import BM25PolicyIndex
from medauth.hybrid_search import rank_policies
from medauth.policy_qa import EVALUATION_FILE, METHODS, answer_policy, evaluate_policy_answers
from medauth.policy_search import SearchHit, load_policy_chunks, search_policies
from medauth.vector_search import VectorPolicyIndex, local_embedder


def test_shoulder_mri_has_raw_keyword_and_bm25_hits_but_no_cited_answer():
    chunks = load_policy_chunks()
    query = "Shoulder MRI"
    assert search_policies(query, chunks)[0].chunk.service == "Knee MRI"
    assert BM25PolicyIndex(chunks).search(query)[0].chunk.service == "Knee MRI"

    def unexpected_search(_):
        pytest.fail("The answer step must stop before looking for criteria for an unsupported service")

    assert answer_policy(query, chunks, unexpected_search).status == "ABSTAINED"


def test_answer_skips_other_services_and_quotes_the_original_policy_text():
    chunks = load_policy_chunks()
    timing, *_ = chunks
    fake_text = replace(timing, text="Invented quote")
    hits = [SearchHit(chunks[-1], 2), SearchHit(fake_text, 1)]

    reply = answer_policy(
        "When did the symptoms start?", chunks, lambda _: hits, requested_service="  knee   MRI "
    )

    assert reply.status == "CITED_POLICY"
    assert reply.citation == timing.citation
    assert reply.quote == timing.text


def test_unknown_policy_version_cannot_be_cited():
    chunks = load_policy_chunks()
    timing = chunks[0]
    old_version = replace(timing, citation=replace(timing.citation, version="0"))

    reply = answer_policy("Knee MRI", chunks, lambda _: [SearchHit(old_version, 1)])

    assert reply.status == "ABSTAINED"
    assert reply.citation is reply.quote is None


def test_service_words_alone_do_not_support_a_copayment_answer():
    chunks = load_policy_chunks()
    search = BM25PolicyIndex(chunks).search
    question = "What is the hearing test copayment?"
    assert search(question)[0].chunk.service == "Hearing test"

    reply = answer_policy(question, chunks, search, requested_service="Hearing test")

    assert reply.status == "ABSTAINED"
    assert reply.citation is reply.quote is None


def test_exact_synthetic_code_keeps_its_punctuation_in_the_quote():
    card = load_policy_chunks()[0]
    card = replace(card, text="The checklist reference is DEMO-11.2.")
    chunks = (card,)

    reply = answer_policy("DEMO-11.2", chunks, BM25PolicyIndex(chunks).search, requested_service="Knee MRI")

    assert reply.status == "CITED_POLICY"
    assert reply.citation == card.citation
    assert reply.quote == "The checklist reference is DEMO-11.2."


@pytest.mark.parametrize("failure", ["model load failed", "query encoding failed"])
def test_model_failure_exits_without_emitting_a_policy_answer(monkeypatch, capsys, failure):
    def embed(texts):
        if len(texts) == 1:
            raise RuntimeError(failure)
        return [(1.0, 0.0) for _ in texts]

    def load_embedder(**_):
        if failure == "model load failed":
            raise RuntimeError(failure)
        return embed

    monkeypatch.setattr(policy_qa, "local_embedder", load_embedder)
    monkeypatch.setattr(sys, "argv", ["policy_qa", "--query", "Knee MRI"])

    with pytest.raises(SystemExit) as error:
        policy_qa.main()

    captured = capsys.readouterr()
    assert error.value.code == 2
    assert captured.out == ""
    assert failure in captured.err


def test_evaluation_counts_raw_hits_and_checked_replies_separately():
    chunks = load_policy_chunks()
    labels = [
        {
            "query": "Knee MRI",
            "expected_policy": "synthetic-knee-mri",
            "acceptable_top_criteria": ["symptom-timing"],
        },
        {"query": "Shoulder MRI", "expected_policy": None, "acceptable_top_criteria": []},
    ]

    def rank(_):
        return {key: [SearchHit(chunks[0], 1)] for key in METHODS}

    report = evaluate_policy_answers(chunks, rank, labels)

    assert report["queries"] == 2
    assert report["expected_abstentions"] == 1
    assert report["summary"] == {
        key: {"raw_passed": 1, "reply_passed": 2, "correct_abstentions": 1} for key in METHODS
    }


@pytest.mark.skipif(os.environ.get("MEDAUTH_TEST_LOCAL_MODEL") != "1", reason="requires local MiniLM")
def test_real_retrieval_comparison_blocks_shoulder_mri_for_every_method():
    chunks = load_policy_chunks()
    bm25 = BM25PolicyIndex(chunks)
    vector = VectorPolicyIndex(chunks, local_embedder())
    labels = json.loads(EVALUATION_FILE.read_text(encoding="utf-8"))
    report = evaluate_policy_answers(chunks, lambda query: rank_policies(query, bm25, vector), labels)

    assert report["queries"] == 13
    assert report["expected_abstentions"] == 6
    assert report["summary"]["hybrid"]["reply_passed"] == 13
    assert all(summary["correct_abstentions"] == 6 for summary in report["summary"].values())
    shoulder = next(row["methods"] for row in report["results"] if row["query"] == "Shoulder MRI")
    for method in ("keyword", "bm25", "hybrid"):
        assert shoulder[method]["raw"]["top"]["policy_id"] == "synthetic-knee-mri"
    assert shoulder["vector"]["raw"]["top"] is None
    for method in METHODS:
        assert shoulder[method]["reply_passed"]
        assert shoulder[method]["reply"]["status"] == "ABSTAINED"
        assert shoulder[method]["reply"]["citation"] is None
