"""Try the Day 8 keyword search from the repository root with python3."""

from src.medauth.policy_search import load_policy_chunks, search_policies


def main() -> None:
    chunks = load_policy_chunks()
    query = input("Enter a word or phrase to search for: ")
    hits = search_policies(query, chunks)
    for hit in hits:
        citation = hit.chunk.citation
        print(citation.policy_id, "-", hit.chunk.text)
        print(
            "Source",
            citation.policy_id,
            citation.version,
            citation.section,
            citation.criterion_id,
            sep=" | ",
        )
    if not hits:
        print("No match.")


if __name__ == "__main__":
    main()
