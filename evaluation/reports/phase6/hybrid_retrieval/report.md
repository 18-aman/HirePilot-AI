# Phase 6B hybrid retrieval comparison

**Recommendation.** Retain MiniLM dense retrieval as the opt-in grounded-generation baseline. BM25 adds exact identifier lookup at low cost, but RRF and the cross-encoder did not improve this comparison enough to justify changing the default. Keep the quality gate experimental. Its unsupported-query abstention improved substantially, while its lexical coverage rules dropped too many answerable queries.

## Setup

The original development run used the frozen 18-passage Phase 6A corpus and the same 40 provisional queries, including 38 answerable and two unsupported. The separate 24-query challenge split contains 12 answerable and 12 unsupported or ambiguous queries. A temporary overlay added two original, unreviewed passages, including a near-duplicate and a plausible retry distractor. The two splits have independent corpus fingerprints and results. Relevance judgments are provisional. The reserved generalization split has no collected cases yet. [Reviewer worksheet](../../../retrieval_challenge/reviewer_worksheet.md) [Reserved test protocol](../../../retrieval_test/README.md)

The six configurations were A MiniLM, B BGE-small, C BM25, D MiniLM plus BM25 with RRF, E D plus a cross-encoder, and F E plus the quality gate. BM25 uses positive Robertson IDF over the whole corpus and prefilters eligible documents. Its tokenizer preserves dotted names, underscore compounds, and language identifiers such as C++ and C#. RRF uses channel depth 8 and constant 60. It retains per-channel scores and ranks and rejects identical normalized passage text. The cross-encoder reranks at most eight candidates locally. On an inference error it retains fused ordering and records a diagnostic. Its scores are ranking signals and carry no technical correctness claim.

The gate checks metadata eligibility, explicitly requested backtick-delimited identifiers, lexical concept coverage, ambiguity between equally supported scopes, and opposing negation in otherwise matching sentences. The conflict check is deliberately narrow. It cannot identify general contradictions or decide whether an explanation entails a technical claim. The dense candidate floor of 0.25 was carried over from Phase 6A. The gate uses no cross-encoder threshold.

## Measured results

Ranking metrics use answerable queries. Precision divides the count of judged relevant results by K, including empty slots. Recall divides by the number of judged relevant passages for the query. nDCG uses graded judgments. Unsupported abstention divides empty results by unsupported queries. False abstention divides empty results by answerable queries. A nonempty irrelevant result is a retrieval miss rather than an abstention. Competency coverage counts relevant target passages recovered at least once. Duplicate rate counts repeated stable passage IDs in the returned lists. Distinct IDs with similar content remain separate judgments.

### Original development results

| Configuration | Precision@1/3/5 | Recall@1/3/5 | Hit@3 | MRR@3 | nDCG@3 | Unsupported abstention | False abstention | Warm P50/P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0.974/0.333/0.200 | 0.961/0.974/0.974 | 0.974 | 0.974 | 0.974 | 1/2 | 0/38 | 24.42/34.78 |
| B | 0.974/0.342/0.205 | 0.961/1.000/1.000 | 1.000 | 0.987 | 0.990 | 0/2 | 0/38 | 43.02/62.98 |
| C | 0.816/0.289/0.179 | 0.803/0.855/0.882 | 0.868 | 0.838 | 0.835 | 0/2 | 1/38 | 0.07/0.10 |
| D | 0.947/0.333/0.200 | 0.934/0.974/0.974 | 0.974 | 0.961 | 0.964 | 0/2 | 0/38 | 17.35/24.86 |
| E | 0.947/0.333/0.200 | 0.934/0.974/0.974 | 0.974 | 0.961 | 0.964 | 0/2 | 0/38 | 58.55/158.13 |
| F | 0.605/0.202/0.121 | 0.605/0.605/0.605 | 0.605 | 0.605 | 0.605 | 2/2 | 15/38 | 46.21/105.03 |

Per-domain metrics and all rank cutoffs are in the JSON.

### Challenge development results

| Configuration | Precision@1/3/5 | Recall@1/3/5 | Hit@3 | MRR@3 | nDCG@3 | Unsupported abstention | False abstention | Warm P50/P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0.917/0.417/0.250 | 0.792/1.000/1.000 | 1.000 | 0.958 | 0.969 | 2/12 | 0/12 | 15.30/19.26 |
| B | 0.917/0.417/0.250 | 0.792/1.000/1.000 | 1.000 | 0.944 | 0.958 | 0/12 | 0/12 | 29.12/41.93 |
| C | 0.833/0.389/0.233 | 0.708/0.917/0.917 | 0.917 | 0.875 | 0.886 | 0/12 | 0/12 | 0.05/0.07 |
| D | 0.833/0.417/0.250 | 0.708/1.000/1.000 | 1.000 | 0.917 | 0.938 | 0/12 | 0/12 | 13.11/18.29 |
| E | 0.917/0.417/0.250 | 0.792/1.000/1.000 | 1.000 | 0.958 | 0.969 | 0/12 | 0/12 | 72.70/133.26 |
| F | 0.750/0.333/0.200 | 0.625/0.792/0.792 | 0.833 | 0.792 | 0.788 | 11/12 | 2/12 | 77.23/120.61 |

Per-domain metrics and all rank cutoffs are in the JSON.

### Resource measurements

- minilm model load measured 17.189 s. Parameter tensors occupy 90.85 MB.
- bge model load measured 0.477 s. Parameter tensors occupy 133.44 MB.
- cross_encoder model load measured 0.343 s. Parameter tensors occupy 90.85 MB.

The first load includes Python and Sentence Transformers initialization. These in-process load measurements are order-dependent. Search was warmed once per configuration and dataset and then timed separately from model loading and index construction. The dense matrix occupied 27,648 bytes on the original corpus and 30,720 bytes with the overlay. The serialized BM25 term statistics occupied 17,853 and 19,254 bytes, respectively. These are measured payload sizes and exclude Python object, metadata, tokenizer, runtime and transient FAISS overhead. Peak process memory was unavailable. Both corpora are too small for production capacity planning.

## Failure analysis

- BM25 was extremely fast and useful for exact terms. Its original recall@3 was 0.855, and it returned material for both original unsupported queries and all 12 unsupported challenge queries.
- Hybrid fusion tied MiniLM on recall@3 in both splits and worsened MRR. The reranker restored challenge MRR from 0.917 to 0.958, matching MiniLM. On the original split it left MRR at 0.961, below MiniLM's 0.974. The challenge latency P95 increased from 19.26 ms for MiniLM to 133.26 ms with reranking.
- The gate abstained on 11 of 12 unsupported challenge queries, versus two for MiniLM. It still retrieved a graph traversal passage for the unsupported union-find path-compression question. Shared vocabulary can produce an irrelevant hit.
- The gate falsely abstained on 15 of 38 original answerable queries. Examples include the generator-exhaustion paraphrase and an ML query that legitimately needs both forecasting and leakage passages. It also rejected two answerable challenge questions because the passages spelled out TLB and TTL. These examples motivate independently reviewed concept aliases and explicit multi-competency handling instead of a more aggressive universal threshold.
- The challenge corpus is small and intentionally constructed. Its results cannot establish generalization, semantic adequacy, or generated-question quality.

## Deployment, provenance and licensing

HIREPILOT_QUESTION_RETRIEVAL defaults to off. Existing dense-reviewed remains available. Experimental values are bm25-reviewed, hybrid-reviewed, hybrid-rerank-reviewed, and hybrid-gated-reviewed. HIREPILOT_RETRIEVAL_DEPTH, HIREPILOT_RRF_CONSTANT and HIREPILOT_RERANK_DEPTH select bounded rank settings. HIREPILOT_RERANKER_MODEL and HIREPILOT_RERANKER_REVISION can select a pinned, locally available cross-encoder. The retrieval API accepts final K independently. Only approved evidence reaches grounded generation. Instruction-like passages are screened before reranking and the existing question generator still treats retrieved text as untrusted. The existing PostgreSQL snapshot pins the retriever identity and stores the citations or explicit fallback reason. The evaluator and original scoring logic were not changed.

The original source inventory and notes retain their CC BY 4.0 license. The two synthetic notes use the same license and are unreviewed. MiniLM and the MS MARCO cross-encoder are Apache-2.0, and BGE-small is MIT. No hosted embedding, reranking, or Groq API calls were used. [Corpus inventory](../../../../knowledge_base/manifest.json) [Challenge overlay](../../../retrieval_challenge/overlay.json) [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) [BGE-small](https://huggingface.co/BAAI/bge-small-en-v1.5) [Cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)

## Reproduction

Use the Phase 6A CPU dependencies and cached MiniLM and BGE revisions. Fetch the pinned cross-encoder once before running the offline benchmark. This run used CPU, two OpenMP threads, PyTorch 2.15.0+cpu, Sentence Transformers 5.7.0 and FAISS 1.16.1.

```powershell
$env:HF_HOME="$PWD/.venv/phase6-hf"
$env:HF_HUB_DISABLE_IMPLICIT_TOKEN='1'
$env:HF_HUB_DISABLE_XET='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:OMP_NUM_THREADS='2'
.venv/Scripts/python.exe -c "from sentence_transformers import CrossEncoder; CrossEncoder('cross-encoder/ms-marco-MiniLM-L6-v2', revision='233902d25c440f23af6f7d6e94d2946bac0bee0a', device='cpu', trust_remote_code=False)"
$env:HF_HUB_OFFLINE='1'
.venv/Scripts/python.exe -m evaluation.hybrid_benchmark --out .venv/phase6b-reproduction
$env:HIREPILOT_DEVELOPMENT_ONLY='1'
# Set HIREPILOT_TEST_POSTGRES_PORT only for the isolated loopback test server.
.venv/Scripts/python.exe -m pytest -q -rs --basetemp .venv/phase6b-test -p no:cacheprovider
```

[Full comparative JSON](metrics.json) and [per-query CSV](cases.csv)

## Verification

156 tests passed, including 10 real isolated PostgreSQL checks and 146 other checks. Nine new deterministic tests cover filters, technical tokenization, rank fusion, duplicate removal, reranker failure, unsupported queries, conflicting passages, malicious passages, index compatibility, and grounded fallback. Redis was skipped because no isolated instance was configured. The held-out scoring inventory check was skipped in development-only mode. The final reports contain 384 query-configuration rows with no reranker inference failures. The Phase 6A corpus fingerprint and original fixture hash match their archived values.
