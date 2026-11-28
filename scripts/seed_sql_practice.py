"""Load the synthetic knee MRI summary into a SQLite practice database."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from medauth.fhir.case_loader import FHIRCaseLoader
from medauth.fhir.case_summary import summarize_case


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Path to the practice database")
    args = parser.parse_args()

    case = FHIRCaseLoader("data/synthetic_fhir").load_local_case("patient-demo-001")
    summary = summarize_case(case, case_id="SYN-AUTH-001")
    service = summary.requested_service

    with closing(sqlite3.connect(args.database)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS cases (
                case_id TEXT PRIMARY KEY NOT NULL,
                requested_service TEXT,
                source_mode TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS missing_evidence (
                case_id TEXT NOT NULL REFERENCES cases(case_id),
                evidence_key TEXT NOT NULL,
                PRIMARY KEY (case_id, evidence_key)
            );
            """
        )

        # Replace the case's evidence flags together so reruns reflect the current summary.
        with connection:
            connection.execute(
                """
                INSERT INTO cases (case_id, requested_service, source_mode)
                VALUES (?, ?, ?)
                ON CONFLICT (case_id) DO UPDATE SET
                    requested_service = excluded.requested_service,
                    source_mode = excluded.source_mode
                """,
                (summary.case_id, service.value if service else None, summary.source_mode),
            )
            connection.execute(
                "DELETE FROM missing_evidence WHERE case_id = ?", (summary.case_id,)
            )
            connection.executemany(
                "INSERT INTO missing_evidence (case_id, evidence_key) VALUES (?, ?)",
                ((summary.case_id, key) for key in summary.missing_evidence),
            )

    print(f"Loaded {summary.case_id} with {len(summary.missing_evidence)} missing evidence flags.")


if __name__ == "__main__":
    main()
