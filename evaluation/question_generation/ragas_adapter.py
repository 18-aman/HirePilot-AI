"""Optional offline RAGAS adapter for passage-ID precision and recall."""
from importlib.metadata import version


async def score_context_ids(retrieved, reference):
    """No judge model. An absent reference makes the comparison unavailable."""
    retrieved, reference = list(dict.fromkeys(retrieved)), list(dict.fromkeys(reference))
    if not reference:
        return {"precision": None, "recall": None}
    try:
        from ragas import SingleTurnSample
        from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall
    except ImportError as exc:
        raise RuntimeError("Install a RAGAS release exposing the ID-based metrics to enable this adapter") from exc
    sample = SingleTurnSample(retrieved_context_ids=retrieved, reference_context_ids=reference)
    return {"precision": await IDBasedContextPrecision().single_turn_ascore(sample) if retrieved else None,
            "recall": await IDBasedContextRecall().single_turn_ascore(sample) if retrieved else 0.0,
            "ragas_version": version("ragas")}
