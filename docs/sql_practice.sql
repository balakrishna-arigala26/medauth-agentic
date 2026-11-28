-- SELECT the columns you want to inspect.
SELECT case_id, requested_service, source_mode
FROM cases;

-- WHERE chooses one case and ORDER BY sorts its evidence keys.
SELECT evidence_key
FROM missing_evidence
WHERE case_id = 'SYN-AUTH-001'
ORDER BY evidence_key;

-- GROUP BY summarizes the evidence flags into one count per case.
SELECT case_id, COUNT(*) AS missing_count
FROM missing_evidence
GROUP BY case_id;

-- LEFT JOIN connects the two tables and keeps a case even with no missing flags.
SELECT c.case_id, c.requested_service, e.evidence_key
FROM cases AS c
LEFT JOIN missing_evidence AS e ON e.case_id = c.case_id
ORDER BY c.case_id, e.evidence_key;
