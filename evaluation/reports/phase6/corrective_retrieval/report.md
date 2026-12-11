# Phase 6C corrective retrieval

**Decision.** Keep MiniLM dense as the preferred opt-in configuration. For an evidence-screening experiment, use the improved gate before adding correction. Correction recovered one answerable query on the original development set and none on the challenge set. Keep it available as an experimental mode.

[Archived failure taxonomy](failure_taxonomy.md)

## Implementation

Evidence assessment returns sufficient, ambiguous, or insufficient. It checks metadata and review status, identifies technical scopes and explicit identifiers, and verifies that the returned bundle covers each recognized requirement. A high cosine score alone cannot satisfy the gate. Source scopes and exact quotations establish provenance. Neither proves the technical premises of a generated question.

Only ambiguous evidence triggers correction. The single local pass normalizes the query, expands recognized acronyms, maps technical aliases, and issues one aggregate BM25 lookup plus at most three scoped facet lookups. It retains the original query and exact identifiers, preserves metadata restrictions, removes duplicate and instruction-like passages, and reassesses the combined evidence. It fails closed after a correction error. A reviewed fallback question can still be selected through the existing workflow. Otherwise the original generator's output is labeled ungrounded.

Development uses a draft, unreviewed vocabulary. The opt-in corrective-reviewed deployment mode requires HIREPILOT_REVIEWED_VOCABULARY, a local JSON mapping with aliases, acronyms, and a review_record. Deployment owners must authenticate the review record and register only approved material. The vocabulary fingerprint and corpus fingerprint are pinned with the session. Assessment and transformation traces persist with citations or fallback reasons. The retrieval query is built from deployment-owned labels in the existing workflow. Raw candidate answers and identifying information are excluded from retrieval.

## Measured development results

A uses MiniLM; B applies the Phase 6B gate to a MiniLM candidate pool; C applies the improved gate; D adds bounded correction to C. The archived Phase 6B gate used reranked hybrid candidates, which explains differences from the controlled B run. Both development fixtures, the challenge overlay, and their provisional judgments were reused unchanged.

Ranking metrics average answerable queries. Precision divides relevant returned passages by K, assigning empty slots zero credit. Unsupported abstention counts empty returns on unsupported cases. False abstention counts empty returns on answerable cases. A nonempty result with no judged relevant passage is counted as a retrieval miss. Complete multi-passage coverage counts queries with multiple relevant IDs where every judged relevant passage was returned, excluding equivalent near-duplicates. Warm latency includes local search and evidence checks. Model loading is separate.

MiniLM loaded in 8.85 s on the local CPU in this run.

### Original development split

| Mode | Precision@3 | Recall@3 | Hit@3 | MRR@3 | nDCG@3 | Unsupported abstention | False abstention | Full multi-passage coverage | P50/P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0.333 | 0.974 | 0.974 | 0.974 | 0.974 | 1/2 | 0/38 | 1/1 | 11.84/18.48 |
| B | 0.228 | 0.671 | 0.684 | 0.684 | 0.674 | 2/2 | 12/38 | 0/1 | 13.01/22.50 |
| C | 0.307 | 0.895 | 0.895 | 0.895 | 0.895 | 2/2 | 4/38 | 1/1 | 14.81/20.15 |
| D | 0.316 | 0.921 | 0.921 | 0.921 | 0.921 | 2/2 | 3/38 | 1/1 | 14.80/21.70 |

Correction activated on 2/40 queries, including 2 answerable queries. It recovered 1/2 queries with a new relevant result and produced 0/2 nonempty results with no relevant passage. Incremental correction P50/P95 was 0.96/0.98 ms among activated queries.

### Challenge development split

| Mode | Precision@3 | Recall@3 | Hit@3 | MRR@3 | nDCG@3 | Unsupported abstention | False abstention | Full multi-passage coverage | P50/P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0.417 | 1.000 | 1.000 | 0.958 | 0.969 | 2/12 | 0/12 | 2/2 | 15.82/21.59 |
| B | 0.333 | 0.792 | 0.833 | 0.792 | 0.788 | 11/12 | 2/12 | 1/2 | 14.60/22.25 |
| C | 0.389 | 0.958 | 1.000 | 1.000 | 0.986 | 11/12 | 0/12 | 1/2 | 15.80/22.54 |
| D | 0.389 | 0.958 | 1.000 | 1.000 | 0.986 | 11/12 | 0/12 | 1/2 | 12.71/17.53 |

Correction activated on 5/24 queries, including 0 answerable queries. It recovered 0/5 queries with a new relevant result and produced 0/5 nonempty results with no relevant passage. Incremental correction P50/P95 was 0.81/0.94 ms among activated queries.

## Cases and limitations

- Correction recovered dev-10 by mapping language about fitting preprocessing on the entire dataset to data leakage, then finding the missed passage with BM25. It did not recover dev-29. The exact recv() identifier was absent even though the TCP note explained framing.
- The improved gate accepted the expanded forms of TLB and TTL. It also accepted separate forecast-validation and leakage passages for dev-37. Challenge-05 still missed a secondary leakage passage. Relevant secondary facets may be implicit rather than stated in the query.
- The gate retained an irrelevant attention passage for challenge-22. The recognized attention scope masked the unsupported rotary position-encoding requirement. Keep this as a known false acceptance. The unsupported identifier cases that activated correction remained abstentions.
- No corrections created a new unsupported return in these runs. That observation covers seven triggered queries and cannot establish broad safety or generalization. The vocabulary was developed with access to these development fixtures. Run independent assessment on frozen rules before considering deployment.

## Verification and reproduction

166 checks passed, including 11 isolated PostgreSQL checks and 155 other checks. Redis was skipped because an isolated instance was unavailable. The held-out scoring check was skipped under development-only mode. The corrective PostgreSQL check uses mocked generation and confirms the citation, evidence trace and pinned corpus survive a worker switch and finalization. No live Groq calls were made.

Use the cached MiniLM revision and CPU dependencies from Phase 6A.

```powershell
$env:HF_HOME="$PWD/.venv/phase6-hf"
$env:HF_HUB_OFFLINE='1'
$env:OMP_NUM_THREADS='2'
.venv/Scripts/python.exe -m evaluation.corrective_benchmark --out .venv/phase6c-repro
$env:HIREPILOT_DEVELOPMENT_ONLY='1'
# Set HIREPILOT_TEST_POSTGRES_PORT only for an isolated loopback test database.
.venv/Scripts/python.exe -m pytest -q -rs --basetemp .venv/phase6c-test -p no:cacheprovider
```

[Metrics and per-domain results](metrics.json) ? [Per-query CSV](cases.csv) ? [Phase 7 protocol](phase7_plan.md)
