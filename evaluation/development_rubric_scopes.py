"""Evaluation-only technical scopes authored from question text and competency."""

from backend.agents.rubric_scoring import RubricScope
from evaluation.pilot_rubric_scopes import PILOT_SCOPES


def scope(criteria, alternatives, *, optional=(), misconceptions=()):
    return RubricScope.from_spec(
        tuple((concept, dimension, ("Absent or materially incorrect", partial_one, partial_two,
                                    partial_three, full))
              for concept, dimension, partial_one, partial_two, partial_three, full in criteria),
        accepted_alternatives=alternatives, optional_concepts=optional, common_misconceptions=misconceptions,
    )


DEVELOPMENT_SCOPES = {
    "ml-1": ("leakage", "Where should feature scaling be fitted during cross-validation?", scope(
        (("Fit using only the training examples of each fold", "correctness", "Mentions a training split",
          "Uses training data but does not make fitting fold-specific", "States per-fold fitting with a minor ambiguity",
          "Fits a fresh scaler on each fold's training data only"),),
        ("Place the scaler inside the cross-validated pipeline", "Estimate scaling statistics from the training partition in each split"),
        optional=("Explain leakage from fitting on the full dataset", "Apply the fitted transformation to the validation fold"),
        misconceptions=("Fit once before splitting",))),
    "ml-3": ("regularization", "How does L2 regularization affect coefficients?", scope(
        (("L2 discourages large coefficient magnitudes", "correctness", "Mentions regularization without its direction",
          "Hints at shrinkage", "Explains shrinkage with a minor imprecision",
          "Explains that the squared-weight penalty favors smaller coefficients or shrinks them toward zero"),),
        ("Ridge penalizes the squared Euclidean norm of the coefficients",
         "Larger weights increase the penalty, discouraging large magnitudes"),
        optional=("Closed-form ridge solution", "Comparison with L1 sparsity"))),
    "ml-4": ("calibration", "What does a calibrated probability of 0.8 mean?", scope(
        (("Approximately 80 percent of comparable 0.8 predictions are positive", "correctness",
          "Mentions confidence without frequency", "Connects probabilities to outcomes without the comparable group",
          "States the frequency interpretation with a minor omission",
          "States that roughly 80 percent of cases predicted near 0.8 are positive"),),
        ("Among many instances given score 0.8, about eight in ten should have the event",
         "Observed event frequency near 0.8 should be close to 0.8"),
        misconceptions=("Guarantees the outcome of this individual case",))),
    "ml-5": ("thresholds", "What usually happens to recall when a binary decision threshold decreases?", scope(
        (("Recall increases or stays the same at a lower positive threshold", "correctness", "Mentions a threshold trade-off",
          "Recognizes more predicted positives with unclear impact on recall", "States the correct direction with minor ambiguity",
          "States recall increases or cannot decrease when more examples qualify as positive"),),
        ("Recall is nondecreasing as the threshold falls", "More positives may be caught, and existing true positives remain"),
        optional=("Precision trade-off", "Ties and threshold intervals"))),
    "ml-7": ("metrics", "What does precision measure?", scope(
        (("Precision is the fraction of predicted positives that are true positives", "correctness",
          "Mentions positive predictions", "Mentions correct positives without an unambiguous denominator",
          "Communicates the ratio with minor imprecision", "States true positives over all predicted positives"),),
        ("TP / (TP + FP)", "Of the items flagged positive, how many were actually positive"),
        misconceptions=("The fraction of actual positives found",))),
    "python-2": ("iterators", "What does next() do when a generator is exhausted?", scope(
        (("A one-argument next call raises StopIteration", "correctness", "Recognizes iteration ends",
          "Mentions an exception without identifying it", "Identifies StopIteration with minor ambiguity",
          "States that next raises StopIteration once the generator is exhausted"),),
        ("The iterator signals exhaustion by raising StopIteration",),
        optional=("The explicit default argument to next is returned instead",))),
    "python-3": ("exceptions", "When does a try/finally cleanup run?", scope(
        (("The finally block runs when leaving the try construct on normal or exceptional control flow", "correctness",
          "Mentions cleanup without saying when", "Identifies only one exit path", "Covers both normal and exceptional exits with minor ambiguity",
          "Explains that finally executes during normal exit and exception unwinding"),),
        ("It runs when the block finishes whether or not an exception occurs",
         "Cleanup executes on regular completion and while an exception propagates"),
        optional=("Return, break, and continue paths", "Abrupt process termination caveats"))),
    "python-5": ("hashing", "Why must dict keys be hashable?", scope(
        (("A dictionary uses a key's hash to locate its entry", "correctness", "Mentions lookup",
          "Connects hashes to dictionary implementation without explaining use", "Explains hash lookup with minor ambiguity",
          "Explains that a key needs a hash so the dictionary can find its entry"),),
        ("A dictionary is a hash table indexed using the key hash",),
        optional=("Stable hashes while stored", "Equal keys must have equal hashes", "Collision handling"),
        misconceptions=("Each key must have a globally unique hash",))),
    "python-7": ("scope", "What does nonlocal do inside a nested function?", scope(
        (("Allows rebinding an existing name in an enclosing non-global function scope", "correctness",
          "Mentions nested scope", "Mentions an outer name without clearly identifying rebinding",
          "Identifies enclosing-scope rebinding with minor ambiguity",
          "States that assignment targets an existing name in an enclosing function scope"),),
        ("Makes assignment update the enclosing function's binding instead of creating a local",),
        optional=("Nearest matching enclosing function binding", "Syntax error for no binding"),
        misconceptions=("Writes to module globals",))),
    "python-10": ("sorting", "What does a stable sort preserve?", scope(
        (("Relative order of items with equal sort keys", "correctness", "Says order is preserved without specifying which items",
          "Mentions ties without saying what is preserved", "Describes tied order with minor ambiguity",
          "States that equal-key items keep their original relative order"),),
        ("Tied elements appear in the same relative order as the input",))),
    "se-1": ("idempotency", "How can an API handle retries for a create operation?", scope(
        (("Recognize a repeat request and avoid creating a second resource", "correctness", "Mentions retry handling",
          "Suggests a request identifier without showing deduplication", "Explains deduplication with a minor ambiguity",
          "Describes reusing an idempotency key or stable resource identity to prevent duplicate creation"),),
        ("Store outcomes for an idempotency key and return the same result on retry",
         "Use an idempotent PUT with a client-assigned resource ID",
         "Use a durable unique operation identifier and atomically reuse the prior creation"),
        optional=("Key expiry", "Same-key payload conflicts", "Response caching details"))),
    "se-3": ("caching", "What risk appears when a cache outlives a database update?", scope(
        (("Readers can receive stale values after the backing record changes", "correctness",
          "Mentions a cache inconsistency", "Identifies old data without linking it to the database change",
          "Explains stale reads with minor ambiguity", "States that the old cached value can still be served after the update"),),
        ("The cache and source of truth can diverge", "A cache hit may return the pre-update version"),
        optional=("Invalidate or refresh on write", "TTL and eventual consistency"))),
    "se-4": ("observability", "How can a request be followed across services?", scope(
        (("Propagate and record a common request or trace identifier across service boundaries", "correctness",
          "Mentions logs or monitoring without linking events", "Points to a request identifier without propagation",
          "Describes cross-service correlation with minor ambiguity",
          "Explains propagating a common ID and using correlated telemetry or distributed tracing"),),
        ("Propagate trace context and join child spans under the same trace ID",
         "Log a correlation ID forwarded to every downstream service"),
        optional=("A specific tracing tool", "Sampling policies"))),
    "se-6": ("queues", "How should a consumer handle at-least-once delivery?", scope(
        (("Allow repeat deliveries without repeating harmful side effects", "correctness",
          "Recognizes duplicate deliveries without a handling strategy", "Proposes duplicate tracking without its purpose or use",
          "Describes idempotent handling with minor ambiguity",
          "Explains idempotent processing or deduplication so a repeat does not repeat the effect"),),
        ("Use a processed-message store transactionally with the side effect",
         "Use an idempotent operation or upsert keyed by message identity"),
        optional=("Dead-letter queues", "Retention of deduplication keys", "Acknowledgment timing"))),
    "se-7": ("indexes", "Why can an index slow inserts?", scope(
        (("Inserts also maintain index entries, adding write work", "correctness",
          "Mentions an index cost without tying it to writes", "Mentions extra writes with an unclear cause",
          "Connects insert cost to maintaining indexes with minor ambiguity",
          "Explains that an insert updates applicable index structures as well as stored rows"),),
        ("Each index entry adds writes to an insert", "Index maintenance increases write amplification"),
        optional=("Page splits", "Write-ahead logging", "Index uniqueness checks"))),
}

for pair, key in {"python-1": "mutability", "ml-6": "validation", "se-5": "timeouts"}.items():
    (question, competency), frozen_scope = next(item for item in PILOT_SCOPES.items() if item[0][1] == key)
    DEVELOPMENT_SCOPES[pair] = (competency, question, frozen_scope)
