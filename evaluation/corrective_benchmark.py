"""Measure evidence assessment and a single corrective pass on frozen development fixtures."""
import argparse
import csv
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

from backend.knowledge.corpus import digest
from backend.knowledge.corrective import CorrectiveRetriever
from backend.knowledge.hybrid import SparseRetriever, quality_gate
from backend.knowledge.retrieval import DenseRetriever, LocalEncoder
from evaluation.hybrid_benchmark import DEPTHS, metrics, request_for, timed
from evaluation.retrieval_benchmark import case_result, percentile


def evaluate(dense, sparse, fixture):
    gate = CorrectiveRetriever(dense, sparse, correction=False)
    corrective = CorrectiveRetriever(dense, sparse)
    queries = fixture["queries"]

    def run(case, mode):
        request = request_for(case)
        if mode in "CD":
            result = (gate if mode == "C" else corrective).search_with_trace(request, k=5)
            return result.hits, result.reason, result.trace
        hits = dense.search(request, k=8 if mode == "B" else 5, minimum_score=.25)
        hits, reason = quality_gate(request, hits) if mode == "B" else (hits, None)
        return hits, reason or (None if hits else "no_retrieval_results"), {}

    data = {}
    for mode in "ABCD":
        run(queries[0], mode)
        rows = {k: [] for k in DEPTHS}
        for case in queries:
            (hits, reason, trace), elapsed = timed(lambda: run(case, mode))
            for k in DEPTHS:
                # Recheck bundle sufficiency when measuring an earlier rank cutoff.
                prefix = hits[:k]
                prefix_reason = reason
                if prefix and mode in "CD" and gate.gate.assess(request_for(case), prefix).status != "sufficient":
                    prefix, prefix_reason = [], "result_depth_insufficient"
                rows[k].append({**case_result(case, prefix, k, elapsed), "reason": prefix_reason,
                                "reranker_failed": False, "trace": trace})
        ranked = {}
        for k, cases in rows.items():
            multi = [row for row in cases if len(row["relevance"]) > 1
                     and row["kind"] != "near_duplicate"]
            complete = sum(set(row["relevance"])
                           <= {hit["chunk_id"] for hit in row["results"]} for row in multi)
            ranked[k] = {"aggregate": {**metrics(cases), "multi_concept_full": complete, "multi_concept_total": len(multi)},
                         "by_domain": {domain: metrics([row for row in cases if row["domain"] == domain])
                                       for domain in sorted({row["domain"] for row in cases})}}
        data[mode] = {"metrics": ranked, "cases_at_5": rows[5]}
    before = {row["id"]: row for row in data["C"]["cases_at_5"]}
    triggered = [row for row in data["D"]["cases_at_5"] if row["trace"]["attempts"]]
    activated = [row["trace"]["correction_ms"] for row in triggered]
    return {"configurations": data, "corrective_identity": corrective.identity,
            "correction": {"attempts": len(triggered), "total_queries": len(queries),
                           "answerable_attempts": sum(bool(row["relevance"]) for row in triggered),
                           "successful": sum(row["hit"] and not before[row["id"]]["hit"] for row in triggered),
                           "incorrect": sum(bool(row["returned"]) and not row["hit"] for row in triggered),
                           "full_recall_recoveries": sum(row["recall"] == 1 and before[row["id"]]["recall"] != 1 for row in triggered),
                           "latency_p50_ms": percentile(activated, .5) if activated else None,
                           "latency_p95_ms": percentile(activated, .95) if activated else None}}


def overlay_corpus(root, overlay, target):
    copytree(root, target)
    path = target / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["version"] += "-challenge"
    sources = json.loads((overlay / "overlay.json").read_text(encoding="utf-8"))
    for source in sources:
        name = source["file"]
        (target / name).write_bytes((overlay / name).read_bytes())
    manifest["sources"].extend(sources)
    path.write_text(json.dumps(manifest), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if any((args.out / name).exists() for name in ("metrics.json", "cases.csv")):
        parser.error("Use a fresh output directory")
    root = Path("knowledge_base")
    overlay = Path("evaluation/retrieval_challenge")
    encoder, load_ms = timed(LocalEncoder)
    report = {"label_status": "provisional_unreviewed", "model_load_ms": load_ms,
              "embedding": encoder.identity, "datasets": {}}
    flat = []
    with TemporaryDirectory() as temporary:
        corpus = Path(temporary) / "corpus"
        overlay_corpus(root, overlay, corpus)
        for split, path, corpus_path in (("original", Path("evaluation/retrieval_dev.json"), root),
                                         ("challenge", overlay / "queries.json", corpus)):
            raw = path.read_text(encoding="utf-8")
            dense = DenseRetriever(corpus_path, encoder)
            sparse = SparseRetriever(corpus_path)
            result = evaluate(dense, sparse, json.loads(raw))
            report["datasets"][split] = {**result, "fixture_sha256": digest(raw), "corpus": dense.identity["corpus"]}
            flat.extend({"dataset": split, "mode": mode, **row} for mode, cfg in result["configurations"].items()
                        for row in cfg["cases_at_5"])
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (args.out / "cases.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flat[0]))
        writer.writeheader()
        for row in flat:
            writer.writerow({key: json.dumps(value) if isinstance(value, (list, dict)) else value for key, value in row.items()})


if __name__ == "__main__":
    main()
