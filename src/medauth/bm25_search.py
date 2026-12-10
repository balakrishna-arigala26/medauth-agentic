"""Rank synthetic policy criteria with BM25."""

import re
from collections import Counter
from math import log1p

from .policy_search import COMMON_WORDS, PolicyChunk, SearchHit


K1 = 1.2
B = 0.75
TERM_PATTERN = re.compile(r"[^\W_]+(?:[.-][^\W_]+)*")


def _terms(text: str) -> list[str]:
    # Preserve codes such as DEMO-101 and M25.561 as single terms.
    return [term for term in TERM_PATTERN.findall(text.casefold()) if term not in COMMON_WORDS]


class BM25PolicyIndex:
    """Keep term counts and document lengths for the policy cards."""

    def __init__(self, chunks: tuple[PolicyChunk, ...]) -> None:
        self.chunks = chunks
        self._term_counts = tuple(Counter(_terms(chunk.search_text)) for chunk in chunks)
        lengths = [counts.total() for counts in self._term_counts]
        average_length = (sum(lengths) / len(lengths) if lengths else 0) or 1
        self._length_weights = tuple(K1 * (1 - B + B * length / average_length) for length in lengths)

        document_frequency = Counter(term for counts in self._term_counts for term in counts)
        self._term_weights = {
            term: log1p((len(chunks) - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in document_frequency.items()
        }

    def search(self, query: str) -> list[SearchHit]:
        """Return cards sharing a query term, best score first."""
        query_terms = [term for term in dict.fromkeys(_terms(query)) if term in self._term_weights]
        if not query_terms:
            return []

        hits = []
        for chunk, counts, length_weight in zip(
            self.chunks, self._term_counts, self._length_weights, strict=True
        ):
            score = 0.0
            for term in query_terms:
                frequency = counts[term]
                if frequency:
                    score += self._term_weights[term] * (K1 + 1) * frequency / (frequency + length_weight)
            if score:
                hits.append(SearchHit(chunk, score))
        return sorted(hits, key=lambda hit: hit.score, reverse=True)
