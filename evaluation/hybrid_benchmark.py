"""Compare retrieval configurations on the original and challenge development splits."""
import argparse
import csv
import json
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from time import perf_counter

from backend.knowledge.corpus import digest
from backend.knowledge.hybrid import HybridRetriever, LocalCrossEncoder, SearchResult, SparseRetriever
from backend.knowledge.retrieval import DenseRetriever, LocalEncoder, SearchRequest
from evaluation.retrieval_benchmark import case_result, summarize

BGE = ("BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a")
DEPTHS = (1, 3, 5)
CODES = "ABCDEF"


def timed(call):
    start = perf_counter()
    result = call()
    return result, (perf_counter() - start) * 1000


def request_for(case):
    return SearchRequest(case["query"], reviewed_only=False)


def search(retriever, request):
    if isinstance(retriever, HybridRetriever):
        return retriever.search_with_trace(request, k=5)
    hits = retriever.search(request, k=5, minimum_score=.25)
    return SearchResult(hits, None if hits else "no_retrieval_results")


def metrics(rows):
    answerable = [row for row in rows if row["relevance"]]
    unsupported = [row for row in rows if not row["relevance"]]
    return {**summarize(rows),
            "returned": sum(row["returned"] for row in rows),
            "unsupported_abstention": sum(not row["returned"] for row in unsupported) / len(unsupported) if unsupported else None,
            "false_abstention": sum(not row["returned"] for row in answerable) / len(answerable) if answerable else None,
            "abstention_reasons": dict(Counter(row["reason"] for row in rows if row["reason"])),
            "reranker_failures": sum(row["reranker_failed"] for row in rows)}


def evaluate(retriever, fixture):
    queries = fixture["queries"]
    search(retriever, request_for(queries[0]))
    rows = {k: [] for k in DEPTHS}
    for case in queries:
        result, latency = timed(lambda: search(retriever, request_for(case)))
        for k in DEPTHS:
            rows[k].append({**case_result(case, result.hits[:k], k, latency), "reason": result.reason,
                            "reranker_failed": result.reranker_failed})
    return {k: {"aggregate": metrics(data),
                "by_domain": {domain: metrics([row for row in data if row["domain"] == domain])
                              for domain in sorted({row["domain"] for row in data})}}
            for k, data in rows.items()}, rows[5]


def parameter_bytes(encoder):
    return sum(p.numel() * p.element_size() for p in encoder.model.parameters())


def index_bytes(retriever):
    if isinstance(retriever, HybridRetriever):
        return index_bytes(retriever.dense) + index_bytes(retriever.sparse)
    if isinstance(retriever, DenseRetriever):
        return retriever.matrix.nbytes
    return len(json.dumps([retriever.documents, retriever.lengths, retriever.idf], separators=(",", ":")).encode())


def run(datasets, out):
    mini, mini_ms = timed(LocalEncoder)
    bge, bge_ms = timed(lambda: LocalEncoder(*BGE))
    cross, cross_ms = timed(LocalCrossEncoder)
    report = {"label_status": "provisional_unreviewed", "k": DEPTHS, "dense_score_floor": .25,
              "runtime": {name: version(name) for name in ("torch", "sentence-transformers", "faiss-cpu")},
              "load_ms": {"minilm": mini_ms, "bge": bge_ms, "cross_encoder": cross_ms},
              "model_parameter_bytes": {"minilm": parameter_bytes(mini), "bge": parameter_bytes(bge),
                                        "cross_encoder": parameter_bytes(cross)},
              "peak_rss_bytes": None, "datasets": {}}
    flat = []
    for label, path, corpus in datasets:
        raw = path.read_text(encoding="utf-8")
        fixture = json.loads(raw)
        dense, dense_ms = timed(lambda: DenseRetriever(corpus, mini))
        alt, alt_ms = timed(lambda: DenseRetriever(corpus, bge))
        sparse, sparse_ms = timed(lambda: SparseRetriever(corpus))
        configurations = [dense, alt, sparse, HybridRetriever(dense, sparse),
                          HybridRetriever(dense, sparse, reranker=cross),
                          HybridRetriever(dense, sparse, reranker=cross, gate=True)]
        records = {}
        report["datasets"][label] = {"fixture_sha256": digest(raw), "cases": len(fixture["queries"]),
                                     "index_build_ms": {"minilm": dense_ms, "bge": alt_ms, "bm25": sparse_ms},
                                     "configurations": records}
        for code, retrieval in zip(CODES, configurations, strict=True):
            ranking, cases = evaluate(retrieval, fixture)
            records[code] = {"identity": retrieval.identity, "index_payload_bytes": index_bytes(retrieval),
                             "metrics": ranking, "cases_at_5": cases}
            flat.extend({"dataset": label, "configuration": code, **row} for row in cases)
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (out / "cases.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flat[0]))
        writer.writeheader()
        for row in flat:
            writer.writerow({key: json.dumps(value) if isinstance(value, (dict, list)) else value
                             for key, value in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if (args.out / "metrics.json").exists() or (args.out / "cases.csv").exists():
        parser.error("Use a fresh output directory")
    root = Path("knowledge_base")
    overlay = Path("evaluation/retrieval_challenge")
    with TemporaryDirectory() as temporary:
        corpus = Path(temporary) / "corpus"
        copytree(root, corpus)
        path = corpus / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["version"] += "-challenge"
        sources = json.loads((overlay / "overlay.json").read_text(encoding="utf-8"))
        for source in sources:
            name = source["file"]
            (corpus / name).write_bytes((overlay / name).read_bytes())
        manifest["sources"].extend(sources)
        path.write_text(json.dumps(manifest), encoding="utf-8")
        run([("original", Path("evaluation/retrieval_dev.json"), root),
                   ("challenge", overlay / "queries.json", corpus)], args.out)


if __name__ == "__main__":
    main()
