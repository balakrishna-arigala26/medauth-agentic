"""Load synthetic policy criteria and rank them by keyword overlap."""

import json
import re
from dataclasses import dataclass
from pathlib import Path


POLICY_FILES = (Path("knee_mri_policy.json"), Path("hearing_test_policy.json"))
COMMON_WORDS = {"a", "an", "and", "for", "has", "is", "of", "or", "the", "to"}


@dataclass(frozen=True)
class PolicyCitation:
    policy_id: str
    version: str
    section: str
    criterion_id: str


@dataclass(frozen=True)
class PolicyChunk:
    citation: PolicyCitation
    service: str
    text: str

    @property
    def search_text(self) -> str:
        return f"{self.service} {self.citation.section} {self.text}"


@dataclass(frozen=True)
class SearchHit:
    chunk: PolicyChunk
    score: int | float


def _required_text(item: object, field: str, path: Path) -> str:
    value = item.get(field) if isinstance(item, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path}: {field} must be a non-empty string")
    return value.strip()


def load_policy_chunks(paths: tuple[Path, ...] = POLICY_FILES) -> tuple[PolicyChunk, ...]:
    """Make one searchable chunk per criterion, with its policy citation."""
    chunks = []
    criterion_keys = set()
    for path in paths:
        document = json.loads(path.read_text(encoding="utf-8"))
        policy_id = _required_text(document, "policy_id", path)
        version = _required_text(document, "version", path)
        service = _required_text(document, "service", path)
        criteria = document.get("criteria")
        if not isinstance(criteria, list) or not criteria:
            raise ValueError(f"{path}: criteria must be a non-empty list")

        for criterion in criteria:
            criterion_id = _required_text(criterion, "criterion_id", path)
            key = (policy_id, version, criterion_id)
            if key in criterion_keys:
                raise ValueError(f"{path}: duplicate criterion {key}")
            criterion_keys.add(key)
            citation = PolicyCitation(
                policy_id, version, _required_text(criterion, "section", path), criterion_id
            )
            chunks.append(PolicyChunk(citation, service, _required_text(criterion, "text", path)))
    return tuple(chunks)


def _keywords(text: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", text.casefold())) - COMMON_WORDS


def search_policies(query: str, chunks: tuple[PolicyChunk, ...]) -> list[SearchHit]:
    """Rank by the count of distinct shared words. Ties retain policy file order."""
    query_words = _keywords(query)
    hits = []
    for chunk in chunks:
        score = len(query_words & _keywords(chunk.search_text))
        if score:
            hits.append(SearchHit(chunk, score))
    return sorted(hits, key=lambda hit: hit.score, reverse=True)
