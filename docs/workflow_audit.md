# Day 18 · Local workflow recovery and access design

Start the [API](../README.md#run-the-day-17-api) from the repository root.
The default database is `data/medauth.sqlite3`. Set `MEDAUTH_DB_PATH` before startup
to choose a different file. Use one worker and a trusted local directory.
Keep the database and its SQLite sidecars out of Git.

## Check recovery

1. Submit a fresh synthetic request using the README example and save the returned draft.
2. Stop the server and start it again with the same database. Read the status using the same ID.
   It should still be `AWAITING_REVIEW` and have the same citations.
3. Submit the review, restart again and read the status. Expect `COMPLETED` and the saved decision.
   Repeating the review or reusing the submission ID returns HTTP 409.

LangGraph stores workflow state in its checkpoints and writes tables, including
selected evidence and reviewer comments. Use fictional data only. The API commits
each submission or review together with its audit records. A failed database write
rolls back that operation. A structured workflow failure persists as a failed request.
The CLI still uses an in-memory graph.

## Inspect the audit trail

Run these queries in SQLite against the same file. Event IDs establish ordering.
Timestamps are UTC insertion times. Submission events are recorded together after
the graph returns, so their timestamps cannot measure individual node latency.

```sql
SELECT event_id, occurred_at, event, decision, error_code
FROM audit_events WHERE request_id = 'SYN-001' ORDER BY event_id;

SELECT event, count(*) AS total FROM audit_events GROUP BY event;

SELECT a.request_id, a.event AS latest_event, a.decision, a.error_code
FROM audit_events AS a
JOIN (SELECT request_id, max(event_id) AS last_id
      FROM audit_events GROUP BY request_id) AS latest
ON a.event_id = latest.last_id;
```

The audit table holds synthetic request IDs, event names, times, decision codes
and workflow error codes. It omits patient references, evidence, notes and comments.
It records accepted workflow changes, including structured failures. It does not
track reads, rejected HTTP requests or rolled-back operations.

## Proposed access rules

The local demo has no authentication or role enforcement. Anyone with access
can read or review requests. Keep it bound to loopback.

| Proposed role | Allowed scope |
|---|---|
| Submitter | Submit and view their own requests |
| Reviewer | View and decide assigned pending drafts |
| Auditor | Read scoped audit metadata only |

Before shared use, authenticate callers, enforce assignment and ownership on
each request, deny unassigned access and record verified actor IDs. Restrict
direct database access because checkpoints include more data than the audit
table. Production use would also require separate review of encryption, retention,
backup and recovery, monitoring, and tamper-resistant logging.
