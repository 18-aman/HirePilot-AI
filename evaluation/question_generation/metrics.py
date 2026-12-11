"""Deterministic and independently annotated quality metrics."""
import re
from statistics import mean

from evaluation.retrieval_benchmark import percentile

AXES = ("relevance", "technical_correctness", "clarity", "difficulty_alignment")


def normalized(question):
    return " ".join(re.findall(r"\w+", question.casefold()))


def context_scores(hits, expected):
    found, expected = set(hits), set(expected)
    return {"context_precision": len(found & expected) / len(found) if found and expected else None,
            "context_recall": len(found & expected) / len(expected) if expected else None}


def citation_validity(citations, evidence):
    by_id = {hit["chunk_id"]: hit for hit in evidence}
    ids = [item["chunk_id"] for item in citations]
    if not ids:
        return None
    return len(ids) == len(set(ids)) and all(
        (hit := by_id.get(item["chunk_id"])) is not None
        and hit["source"].get("review_status") == "reviewed"
        and item["quote"].strip() and item["quote"] in hit["text"]
        and item["content_sha256"] == hit["content_sha256"] for item in citations
    )


def claim_metrics(claims):
    """Compute only from adjudicated claim annotations, never from text overlap."""
    factual = [item for item in claims if item["kind"] == "premise"]
    required = [item for item in claims if item["kind"] == "mandatory"]
    covered = [item for item in claims if item["support"] != "unavailable"]
    verdicts = [item for item in factual if item["correct"] is not None]
    return {"unsupported_requirements": sum(item["support"] == "unsupported" or not item["within_scope"]
                                             for item in required),
            "optional_promoted": sum(item["optional_in_scope"] for item in required),
            "false_premises": sum(not item["correct"] for item in verdicts),
            "premises_with_verdict": len(verdicts),
            "faithfulness": mean(item["support"] == "supported" for item in covered) if covered else None,
            "support_denominator": len(covered)}


def reviewed_metrics(record):
    if record.get("status") != "adjudicated" or not record.get("review_record"):
        raise ValueError("Review metrics require an adjudicated review record")
    if any(type(record[axis]) is not int or not 0 <= record[axis] <= 3 for axis in AXES):
        raise ValueError("Review axes must use integers from 0 through 3")
    required, covered = set(record["required_competencies"]), set(record["covered_competencies"])
    return {"judgment": "independent_adjudicated", **{axis: record[axis] for axis in AXES},
            "competency_coverage": len(required & covered) / len(required) if required else None,
            "citation_support": mean(item["supported"] for item in record["citation_judgments"])
                                if record["citation_judgments"] else None,
            **claim_metrics(record["claims"])}


def adjudicated_pairs(review_rows, key):
    indexed = {}
    for row in review_rows:
        if row["blind_id"] not in key or row["blind_id"] in indexed:
            raise ValueError("Unknown or duplicate review ID")
        indexed[row["blind_id"]] = reviewed_metrics(row)
    pairs = {}
    for ident, metrics in indexed.items():
        entry = key[ident]
        pairs.setdefault(entry["case_id"], {})[entry["mode"]] = metrics
    complete = [pair for pair in pairs.values() if set(pair) == {"A", "B"}]
    assigned = {entry["case_id"] for entry in key.values()}
    return {"complete_pairs": len(complete), "incomplete_pairs": len(assigned) - len(complete),
            "paired_mean_delta": {axis: mean(pair["B"][axis] - pair["A"][axis] for pair in complete)
                                  if complete else None for axis in AXES}}


def summary(rows):
    questions = [normalized(row["question"]) for row in rows if row.get("question")]
    attempts = [attempt for row in rows for attempt in row["attempts"]]
    known = [a["total_tokens"] for a in attempts if a["total_tokens"] is not None]
    latencies = {}
    for key in ("generation_ms", "retrieval_ms"):
        values = [row[key] for row in rows if row[key] is not None]
        latencies[key] = {"n": len(values), "p50": percentile(values,.5) if values else None,
                          "p95": percentile(values,.95) if values else None}
    return {"assigned": len(rows), "questions": len(questions),
            "grounding_statuses": {status: sum(row["status"] == status for row in rows) for status in sorted({r["status"] for r in rows})},
            "grounded_success_rate": sum(row["status"] == "cited_reviewed_evidence" and row["citation_valid"]
                                         for row in rows) / len(rows) if rows and rows[0]["mode"] == "B" else None,
            "ungrounded_fallback_rate": sum(row["status"] == "ungrounded_fallback" for row in rows) / len(rows)
                                         if rows and rows[0]["mode"] == "B" else None,
            "requests": len(attempts), "provider_errors": sum(bool(a["error"]) for a in attempts),
            "known_tokens": sum(known) if known else None, "missing_token_attempts": len(attempts)-len(known),
            "repeated_prior_questions": sum(row["duplicates_prior"] is True for row in rows),
            "exact_question_diversity": len(set(questions))/len(questions) if questions else None,
            "latency": latencies}
