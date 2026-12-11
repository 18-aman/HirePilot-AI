# Phase 6A dense retrieval baseline

Two pinned Sentence Transformers models ran locally on CPU against the same 40 synthetic development queries and 18 corpus chunks. The default interview path still uses the original question generator and scorer. The reviewed-evidence path is opt-in.

## Corpus and integration

The corpus has two original technical notes per domain across Python, Data Structures and Algorithms, Machine Learning, Deep Learning, Software Engineering, DBMS and SQL, Operating Systems, Computer Networks, and Generative AI and LLMs. All 18 notes are CC BY 4.0 and unreviewed. Each manifest row records the document and revision, attribution, verification URL, license, competency, difficulty, and review status. The verification links are independent references. [Source inventory](../../../../knowledge_base/manifest.json) [Corpus and review instructions](../../../../knowledge_base/README.md)

The existing LangGraph profiles the resume and job, matches profiles, and plans competencies. Its adaptive router controls competency changes and follow-ups. The optional graph reuses those nodes and inserts approved-source retrieval before generating a question. PostgreSQL pins the corpus fingerprint, model revision, index schema, and question policy version with the session. It records citations or the fallback reason on the corresponding turn and carries them into the finalized transcript. Workers with a missing or different index continue through the explicit fallback. The evaluator mode and experimental rubric catalog still govern assessment. A retrieved passage can inform question scope without creating a new approved scoring criterion.

Markdown sections remain intact across code fences and display math. Text files make one chunk. The ingestion step rejects duplicate IDs and normalized text. The cache reuses vectors for unchanged text and requires the same embedding model revision, dimension, and cache schema. The runtime filters metadata before running exact cosine search with FAISS IndexFlatIP over unit vectors. App retrieval uses deployment-owned competency labels, roles and seniority. Raw resume text, job descriptions, and candidate identity stay out of the embedding query. Cited quotations must match retrieved passages exactly. This establishes provenance and leaves technical entailment for independent review.

## Measured results

Both runs used K=3 and a cosine floor of 0.25. Development search was deliberately cross-domain and included unreviewed passages. Ranking metrics average the 38 queries with at least one relevant passage. Precision divides retrieved relevant passages by K, counting empty slots. The other two queries measure unsupported-query behavior. No-relevant-result rate covers all 40 queries and includes queries with no relevant passage in the corpus. Competency coverage is the proportion of distinct labeled competency passages retrieved correctly at least once. Latency includes embedding, filtering and FAISS search, with the model loaded. It excludes initial weight download and index setup and includes the first query.

| Metric | all-MiniLM-L6-v2 | BGE-small-en-v1.5 |
|---|---:|---:|
| Precision@3 | 0.3333 | 0.3421 |
| Recall@3 | 0.9737 | 1.0000 |
| Hit rate@3 | 37/38 | 38/38 |
| MRR@3 | 0.9737 | 0.9868 |
| nDCG@3 | 0.9737 | 0.9903 |
| No relevant result | 3/40 | 2/40 |
| Returned results for unsupported queries | 1/2 | 2/2 |
| Competency coverage | 18/18 | 18/18 |
| Duplicate result rate | 0% | 0% |
| Retrieval latency P50 | 10.99 ms | 27.50 ms |
| Retrieval latency P95 | 14.48 ms | 37.99 ms |

| Domain | Answerable / total | MiniLM hits | BGE hits | MiniLM MRR | BGE MRR |
|---|---:|---:|---:|---:|---:|
| Python | 4/5 | 4 | 4 | 1.000 | 1.000 |
| DSA | 4/4 | 4 | 4 | 1.000 | 1.000 |
| ML | 5/5 | 4 | 5 | 0.800 | 1.000 |
| Deep learning | 4/4 | 4 | 4 | 1.000 | 1.000 |
| Software engineering | 4/4 | 4 | 4 | 1.000 | 0.875 |
| DBMS and SQL | 4/4 | 4 | 4 | 1.000 | 1.000 |
| Operating systems | 5/5 | 5 | 5 | 1.000 | 1.000 |
| Networks | 4/5 | 4 | 4 | 1.000 | 1.000 |
| GenAI and LLMs | 4/4 | 4 | 4 | 1.000 | 1.000 |

MiniLM missed dev-10, the ML preprocessing paraphrase. The only returned passage described attention and just cleared the score floor. BGE recovered dev-10 and ranked DNS above idempotency for dev-18, a retry-after-lost-response query. For the two unsupported queries, MiniLM returned a mutable-defaults note for the Python ABI question and abstained on BGP. BGE returned distractors for both. The same cosine floor has different selectivity across the models. MiniLM stays the initial baseline because of its lower measured latency and smaller weights. Validate any abstention rule on independently judged, harder queries before rollout.

## Versions and reproduction

MiniLM uses 384-dimensional embeddings and about 90 MB of Apache-2.0 weights. BGE-small also uses 384 dimensions, adds a query-side search prefix, and has about 133 MB of MIT-licensed weights. The run used Windows CPU, Python 3.13.3, PyTorch 2.15.0+cpu, Sentence Transformers 5.7.0, FAISS 1.16.1, and OMP_NUM_THREADS=2. The CPU PyTorch wheel alone was about 127 MB to download. Allow additional space for the installed runtime and model cache, and memory for one model per enabled worker. Memory peaks were not measured. [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) [BGE-small model card](https://huggingface.co/BAAI/bge-small-en-v1.5)

```powershell
.venv/Scripts/python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m pip install -r knowledge_base/requirements.txt sentence-transformers==5.7.0 faiss-cpu==1.16.1
$env:HF_HUB_DISABLE_IMPLICIT_TOKEN='1'
$env:HF_HUB_DISABLE_XET='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:HF_HOME="$PWD/.venv/phase6-hf"
$env:OMP_NUM_THREADS='2'
.venv/Scripts/python.exe -m evaluation.retrieval_benchmark --allow-model-download --out .venv/repro-minilm
.venv/Scripts/python.exe -m evaluation.retrieval_benchmark --allow-model-download --model BAAI/bge-small-en-v1.5 --revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a --out .venv/repro-bge
$env:HIREPILOT_DEVELOPMENT_ONLY='1'
# Set HIREPILOT_TEST_POSTGRES_PORT to the port of the isolated loopback test instance when available.
.venv/Scripts/python.exe -m pytest -q -rs --basetemp .venv/phase6-repro-pytest -p no:cacheprovider
```

## Verification and limits

147 tests passed, including 10 real isolated PostgreSQL checks and 137 other tests. The suite gained 16 deterministic checks and one real PostgreSQL check. Redis was skipped because no isolated instance was configured. The existing held-out inventory check was skipped under development-only mode. A first regression attempt encountered Windows temp-directory permission errors. The successful rerun used a fresh workspace temp path. No live Groq calls were made.

The relevance judgments are provisional and were drafted with the corpus visible. Only two queries lack relevant evidence, the scope is narrow, and most relevant queries have one labeled passage. The scores establish a development baseline. They leave generated-question relevance, technical accuracy, question grounding, and improvement over the original generator unmeasured. The bundled unreviewed corpus intentionally yields no production-approved passages. Review the sources and collect blind relevance judgments and question-quality judgments before enabling the experimental path for real interviews.

- [MiniLM aggregate and per-query JSON](metrics.json) and [CSV](cases.csv)
- [BGE-small aggregate and per-query JSON](bge_small/metrics.json) and [CSV](bge_small/cases.csv)
