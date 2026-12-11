"""Run the synthetic development retrieval benchmark with a real local encoder."""
import argparse
import csv
import json
import math
from importlib.metadata import version
from pathlib import Path
from statistics import mean
from time import perf_counter

from backend.knowledge.corpus import digest
from backend.knowledge.retrieval import DEFAULT_MODEL, DEFAULT_REVISION, DenseRetriever, LocalEncoder, SearchRequest


def percentile(values, proportion):
    values = sorted(values)
    offset = (len(values) - 1) * proportion
    left, right = math.floor(offset), math.ceil(offset)
    return values[left] + (values[right] - values[left]) * (offset - left)


def case_result(case, hits, k, elapsed):
    labels = case["relevance"]
    ids = [hit.id for hit in hits]
    first = next((rank for rank, ident in enumerate(ids, 1) if labels.get(ident, 0)), None)
    relevant = len(set(ids) & set(labels))
    dcg = lambda grades: sum((2 ** grade - 1) / math.log2(rank + 2) for rank, grade in enumerate(grades))
    ideal = dcg(sorted(labels.values(), reverse=True)[:k])
    return {**case, "results": [hit.provenance() for hit in hits], "latency_ms": elapsed,
            "precision": relevant / k, "recall": relevant / len(labels) if labels else None,
            "hit": int(first is not None), "rr": 1 / first if first else 0,
            "ndcg": dcg([labels.get(ident, 0) for ident in ids]) / ideal if ideal else None,
            "duplicate_count": len(ids) - len(set(ids)), "returned": len(ids)}


def summarize(rows):
    answerable = [row for row in rows if row["relevance"]]
    unsupported = [row for row in rows if not row["relevance"]]
    returned = sum(row["returned"] for row in rows)
    competency = {ident for row in answerable for ident in row["relevance"]}
    covered = {hit["chunk_id"] for row in answerable for hit in row["results"]
               if hit["chunk_id"] in row["relevance"]}
    metrics = {key: mean(row[key] for row in answerable) if answerable else None
               for key in ("precision", "recall", "hit", "rr", "ndcg")}
    return {**metrics, "queries": len(rows), "answerable": len(answerable),
            "no_relevant_result_rate": mean(not row["hit"] for row in rows),
            "answerable_miss_rate": mean(not row["hit"] for row in answerable) if answerable else None,
            "unanswerable_false_positive_rate": mean(bool(row["returned"]) for row in unsupported) if unsupported else None,
            "competency_coverage": len(covered) / len(competency) if competency else None,
            "duplicate_rate": sum(row["duplicate_count"] for row in rows) / returned if returned else None,
            "latency_p50_ms": percentile([row["latency_ms"] for row in rows], .5),
            "latency_p95_ms": percentile([row["latency_ms"] for row in rows], .95)}


def evaluate(retriever, fixture, k, minimum_score):
    assert fixture["split"] == "development"
    rows = []
    for case in fixture["queries"]:
        start = perf_counter()
        hits = retriever.search(SearchRequest(case["query"], reviewed_only=False), k=k, minimum_score=minimum_score)
        rows.append(case_result(case, hits, k, (perf_counter() - start) * 1000))
    domains = sorted({row["domain"] for row in rows})
    return rows, summarize(rows), {domain: summarize([row for row in rows if row["domain"] == domain])
                                  for domain in domains}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument("--allow-model-download", action="store_true")
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--minimum-score", type=float, default=.25)
    args = parser.parse_args()
    if any((args.out / filename).exists() for filename in ("metrics.json", "cases.csv")):
        parser.error("Use a new report directory to preserve prior measurements")
    raw = Path("evaluation/retrieval_dev.json").read_text(encoding="utf-8")
    start = perf_counter()
    encoder = LocalEncoder(args.model, args.revision, local_only=not args.allow_model_download)
    retriever = DenseRetriever("knowledge_base", encoder, args.cache)
    setup_ms = (perf_counter() - start) * 1000
    rows, aggregate, by_domain = evaluate(retriever, json.loads(raw), args.k, args.minimum_score)
    args.out.mkdir(parents=True, exist_ok=True)
    artifact = {"fixture_sha256": digest(raw), "label_status": "provisional_unreviewed",
                "index": retriever.identity, "corpus_version": retriever.version, "indexed_chunks": len(retriever.chunks),
                "k": args.k, "minimum_score": args.minimum_score, "setup_ms": setup_ms,
                "packages": {package: version(package) for package in ("torch", "sentence-transformers", "faiss-cpu")},
                "aggregate": aggregate, "by_domain": by_domain, "cases": rows}
    (args.out / "metrics.json").write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
    with (args.out / "cases.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "relevance": json.dumps(row["relevance"]), "results": json.dumps(row["results"])})


if __name__ == "__main__":
    main()
