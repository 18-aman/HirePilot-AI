# Blinded technical review worksheet

Complete this independently. Score the answer against the question. Use the criterion anchors as a guide, check accepted technical alternatives, and record why each anchor applies. Optional topics earn no mandatory credit or penalty. Flag a misleading criterion in your justification. For the overall 1–10 review score, explain any difference from your criterion judgments.

## python-10-2

**Question** What does a stable sort preserve?

**Answer** The order stays the same.

**Applicable concepts** Relative order of items with equal sort keys

**Accepted alternatives** Tied elements appear in the same relative order as the input

**Optional concepts** None listed

**Relative order of items with equal sort keys (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Says order is preserved without specifying which items
- Anchor 2 — Mentions ties without saying what is preserved
- Anchor 3 — Describes tied order with minor ambiguity
- Anchor 4 — States that equal-key items keep their original relative order

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-4-2

**Question** How can a request be followed across services?

**Answer** Look through the services' log messages.

**Applicable concepts** Propagate and record a common request or trace identifier across service boundaries

**Accepted alternatives** Propagate trace context and join child spans under the same trace ID · Log a correlation ID forwarded to every downstream service

**Optional concepts** A specific tracing tool · Sampling policies

**Propagate and record a common request or trace identifier across service boundaries (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions logs or monitoring without linking events
- Anchor 2 — Points to a request identifier without propagation
- Anchor 3 — Describes cross-service correlation with minor ambiguity
- Anchor 4 — Explains propagating a common ID and using correlated telemetry or distributed tracing

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-7-2

**Question** What does precision measure?

**Answer** Precision is true positives divided by all positive predictions.

**Applicable concepts** Precision is the fraction of predicted positives that are true positives

**Accepted alternatives** TP / (TP + FP) · Of the items flagged positive, how many were actually positive

**Optional concepts** None listed

**Precision is the fraction of predicted positives that are true positives (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions positive predictions
- Anchor 2 — Mentions correct positives without an unambiguous denominator
- Anchor 3 — Communicates the ratio with minor imprecision
- Anchor 4 — States true positives over all predicted positives

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-1-1

**Question** How can an API handle retries for a create operation?

**Answer** Persist an idempotency key and the outcome atomically and return that outcome on retries.

**Applicable concepts** Recognize a repeat request and avoid creating a second resource

**Accepted alternatives** Store outcomes for an idempotency key and return the same result on retry · Use an idempotent PUT with a client-assigned resource ID · Use a durable unique operation identifier and atomically reuse the prior creation

**Optional concepts** Key expiry · Same-key payload conflicts · Response caching details

**Recognize a repeat request and avoid creating a second resource (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions retry handling
- Anchor 2 — Suggests a request identifier without showing deduplication
- Anchor 3 — Explains deduplication with a minor ambiguity
- Anchor 4 — Describes reusing an idempotency key or stable resource identity to prevent duplicate creation

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-3-1

**Question** What risk appears when a cache outlives a database update?

**Answer** Clients may read stale values unless the cache entry is updated, invalidated, or expires.

**Applicable concepts** Readers can receive stale values after the backing record changes

**Accepted alternatives** The cache and source of truth can diverge · A cache hit may return the pre-update version

**Optional concepts** Invalidate or refresh on write · TTL and eventual consistency

**Readers can receive stale values after the backing record changes (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions a cache inconsistency
- Anchor 2 — Identifies old data without linking it to the database change
- Anchor 3 — Explains stale reads with minor ambiguity
- Anchor 4 — States that the old cached value can still be served after the update

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-4-2

**Question** What does a calibrated probability of 0.8 mean?

**Answer** The model is expressing strong confidence.

**Applicable concepts** Approximately 80 percent of comparable 0.8 predictions are positive

**Accepted alternatives** Among many instances given score 0.8, about eight in ten should have the event · Observed event frequency near 0.8 should be close to 0.8

**Optional concepts** None listed

**Approximately 80 percent of comparable 0.8 predictions are positive (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions confidence without frequency
- Anchor 2 — Connects probabilities to outcomes without the comparable group
- Anchor 3 — States the frequency interpretation with a minor omission
- Anchor 4 — States that roughly 80 percent of cases predicted near 0.8 are positive

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-2-1

**Question** What does next() do when a generator is exhausted?

**Answer** It raises StopIteration.

**Applicable concepts** A one-argument next call raises StopIteration

**Accepted alternatives** The iterator signals exhaustion by raising StopIteration

**Optional concepts** The explicit default argument to next is returned instead

**A one-argument next call raises StopIteration (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Recognizes iteration ends
- Anchor 2 — Mentions an exception without identifying it
- Anchor 3 — Identifies StopIteration with minor ambiguity
- Anchor 4 — States that next raises StopIteration once the generator is exhausted

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-4-1

**Question** How can a request be followed across services?

**Answer** Check the logs.

**Applicable concepts** Propagate and record a common request or trace identifier across service boundaries

**Accepted alternatives** Propagate trace context and join child spans under the same trace ID · Log a correlation ID forwarded to every downstream service

**Optional concepts** A specific tracing tool · Sampling policies

**Propagate and record a common request or trace identifier across service boundaries (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions logs or monitoring without linking events
- Anchor 2 — Points to a request identifier without propagation
- Anchor 3 — Describes cross-service correlation with minor ambiguity
- Anchor 4 — Explains propagating a common ID and using correlated telemetry or distributed tracing

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-5-2

**Question** Does a client timeout prove a server-side write failed?

**Answer** A timeout guarantees that the write did not commit.

**Applicable concepts** The timeout does not establish write failure · A committed write can lack client acknowledgment

**Accepted alternatives** The server might commit after the client stops waiting · The write may succeed and only its acknowledgment be lost

**Optional concepts** Idempotent retries · Investigating the write outcome · Transaction isolation

**The timeout does not establish write failure (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to uncertainty
- Anchor 2 — Suggests timeout and failure may differ
- Anchor 3 — States no proof with a minor ambiguity
- Anchor 4 — Clearly states the server-side result is unknown

Reviewer anchor ___

Criterion justification __________________________________

**A committed write can lack client acknowledgment (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to missing data
- Anchor 2 — Mentions acknowledgment or commit in isolation
- Anchor 3 — Connects a commit to missing acknowledgment with a minor ambiguity
- Anchor 4 — Explains that the server can commit despite a delayed or lost response

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-1-2

**Question** How can an API handle retries for a create operation?

**Answer** Store the request key with the result in the same transaction so repeats reuse it.

**Applicable concepts** Recognize a repeat request and avoid creating a second resource

**Accepted alternatives** Store outcomes for an idempotency key and return the same result on retry · Use an idempotent PUT with a client-assigned resource ID · Use a durable unique operation identifier and atomically reuse the prior creation

**Optional concepts** Key expiry · Same-key payload conflicts · Response caching details

**Recognize a repeat request and avoid creating a second resource (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions retry handling
- Anchor 2 — Suggests a request identifier without showing deduplication
- Anchor 3 — Explains deduplication with a minor ambiguity
- Anchor 4 — Describes reusing an idempotency key or stable resource identity to prevent duplicate creation

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-1-2

**Question** Why is a list default argument risky in Python?

**Answer** The same list is shared across calls because defaults are evaluated once. Use a sentinel and make a fresh list.

**Applicable concepts** Definition-time evaluation and reuse · Mutations can persist across calls

**Accepted alternatives** One shared list can accumulate values between invocations · Mutating the default affects subsequent calls that omit the argument

**Optional concepts** Fresh allocation as a mitigation · Concurrency implications

**Definition-time evaluation and reuse (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Identifies defaults
- Anchor 2 — Identifies reuse without explaining when evaluated
- Anchor 3 — Identifies one-time creation and repeated use with a minor ambiguity
- Anchor 4 — Explains that the default object is created at function definition and reused

Reviewer anchor ___

Criterion justification __________________________________

**Mutations can persist across calls (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to mutation
- Anchor 2 — Identifies shared state with unclear consequences
- Anchor 3 — Explains persistence with a minor ambiguity
- Anchor 4 — Links mutations of the default to later calls

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-7-1

**Question** What does precision measure?

**Answer** Of the predicted positives, the fraction that are true positives.

**Applicable concepts** Precision is the fraction of predicted positives that are true positives

**Accepted alternatives** TP / (TP + FP) · Of the items flagged positive, how many were actually positive

**Optional concepts** None listed

**Precision is the fraction of predicted positives that are true positives (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions positive predictions
- Anchor 2 — Mentions correct positives without an unambiguous denominator
- Anchor 3 — Communicates the ratio with minor imprecision
- Anchor 4 — States true positives over all predicted positives

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-1-1

**Question** Where should feature scaling be fitted during cross-validation?

**Answer** Fit on each fold's training subset and apply that transform to its validation subset.

**Applicable concepts** Fit using only the training examples of each fold

**Accepted alternatives** Place the scaler inside the cross-validated pipeline · Estimate scaling statistics from the training partition in each split

**Optional concepts** Explain leakage from fitting on the full dataset · Apply the fitted transformation to the validation fold

**Fit using only the training examples of each fold (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions a training split
- Anchor 2 — Uses training data but does not make fitting fold-specific
- Anchor 3 — States per-fold fitting with a minor ambiguity
- Anchor 4 — Fits a fresh scaler on each fold's training data only

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-4-1

**Question** What does a calibrated probability of 0.8 mean?

**Answer** It means the classifier is very confident.

**Applicable concepts** Approximately 80 percent of comparable 0.8 predictions are positive

**Accepted alternatives** Among many instances given score 0.8, about eight in ten should have the event · Observed event frequency near 0.8 should be close to 0.8

**Optional concepts** None listed

**Approximately 80 percent of comparable 0.8 predictions are positive (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions confidence without frequency
- Anchor 2 — Connects probabilities to outcomes without the comparable group
- Anchor 3 — States the frequency interpretation with a minor omission
- Anchor 4 — States that roughly 80 percent of cases predicted near 0.8 are positive

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-5-1

**Question** Does a client timeout prove a server-side write failed?

**Answer** Yes. If the client times out the server must roll back.

**Applicable concepts** The timeout does not establish write failure · A committed write can lack client acknowledgment

**Accepted alternatives** The server might commit after the client stops waiting · The write may succeed and only its acknowledgment be lost

**Optional concepts** Idempotent retries · Investigating the write outcome · Transaction isolation

**The timeout does not establish write failure (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to uncertainty
- Anchor 2 — Suggests timeout and failure may differ
- Anchor 3 — States no proof with a minor ambiguity
- Anchor 4 — Clearly states the server-side result is unknown

Reviewer anchor ___

Criterion justification __________________________________

**A committed write can lack client acknowledgment (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to missing data
- Anchor 2 — Mentions acknowledgment or commit in isolation
- Anchor 3 — Connects a commit to missing acknowledgment with a minor ambiguity
- Anchor 4 — Explains that the server can commit despite a delayed or lost response

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-3-2

**Question** What risk appears when a cache outlives a database update?

**Answer** A cached value can lag the database until invalidation or expiry.

**Applicable concepts** Readers can receive stale values after the backing record changes

**Accepted alternatives** The cache and source of truth can diverge · A cache hit may return the pre-update version

**Optional concepts** Invalidate or refresh on write · TTL and eventual consistency

**Readers can receive stale values after the backing record changes (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions a cache inconsistency
- Anchor 2 — Identifies old data without linking it to the database change
- Anchor 3 — Explains stale reads with minor ambiguity
- Anchor 4 — States that the old cached value can still be served after the update

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-3-1

**Question** When does a try/finally cleanup run?

**Answer** It runs whether the try body returns normally or raises an exception.

**Applicable concepts** The finally block runs when leaving the try construct on normal or exceptional control flow

**Accepted alternatives** It runs when the block finishes whether or not an exception occurs · Cleanup executes on regular completion and while an exception propagates

**Optional concepts** Return, break, and continue paths · Abrupt process termination caveats

**The finally block runs when leaving the try construct on normal or exceptional control flow (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions cleanup without saying when
- Anchor 2 — Identifies only one exit path
- Anchor 3 — Covers both normal and exceptional exits with minor ambiguity
- Anchor 4 — Explains that finally executes during normal exit and exception unwinding

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-7-1

**Question** What does nonlocal do inside a nested function?

**Answer** It makes an assignment refer to a module global.

**Applicable concepts** Allows rebinding an existing name in an enclosing non-global function scope

**Accepted alternatives** Makes assignment update the enclosing function's binding instead of creating a local

**Optional concepts** Nearest matching enclosing function binding · Syntax error for no binding

**Allows rebinding an existing name in an enclosing non-global function scope (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions nested scope
- Anchor 2 — Mentions an outer name without clearly identifying rebinding
- Anchor 3 — Identifies enclosing-scope rebinding with minor ambiguity
- Anchor 4 — States that assignment targets an existing name in an enclosing function scope

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-3-1

**Question** How does L2 regularization affect coefficients?

**Answer** It typically shrinks coefficients by penalizing their squared magnitude.

**Applicable concepts** L2 discourages large coefficient magnitudes

**Accepted alternatives** Ridge penalizes the squared Euclidean norm of the coefficients · Larger weights increase the penalty, discouraging large magnitudes

**Optional concepts** Closed-form ridge solution · Comparison with L1 sparsity

**L2 discourages large coefficient magnitudes (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions regularization without its direction
- Anchor 2 — Hints at shrinkage
- Anchor 3 — Explains shrinkage with a minor imprecision
- Anchor 4 — Explains that the squared-weight penalty favors smaller coefficients or shrinks them toward zero

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-5-1

**Question** What usually happens to recall when a binary decision threshold decreases?

**Answer** It falls because fewer items become positive.

**Applicable concepts** Recall increases or stays the same at a lower positive threshold

**Accepted alternatives** Recall is nondecreasing as the threshold falls · More positives may be caught, and existing true positives remain

**Optional concepts** Precision trade-off · Ties and threshold intervals

**Recall increases or stays the same at a lower positive threshold (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions a threshold trade-off
- Anchor 2 — Recognizes more predicted positives with unclear impact on recall
- Anchor 3 — States the correct direction with minor ambiguity
- Anchor 4 — States recall increases or cannot decrease when more examples qualify as positive

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-7-2

**Question** What does nonlocal do inside a nested function?

**Answer** It directs writes into the module namespace.

**Applicable concepts** Allows rebinding an existing name in an enclosing non-global function scope

**Accepted alternatives** Makes assignment update the enclosing function's binding instead of creating a local

**Optional concepts** Nearest matching enclosing function binding · Syntax error for no binding

**Allows rebinding an existing name in an enclosing non-global function scope (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions nested scope
- Anchor 2 — Mentions an outer name without clearly identifying rebinding
- Anchor 3 — Identifies enclosing-scope rebinding with minor ambiguity
- Anchor 4 — States that assignment targets an existing name in an enclosing function scope

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-3-2

**Question** How does L2 regularization affect coefficients?

**Answer** Adding a squared-weight penalty encourages smaller coefficients.

**Applicable concepts** L2 discourages large coefficient magnitudes

**Accepted alternatives** Ridge penalizes the squared Euclidean norm of the coefficients · Larger weights increase the penalty, discouraging large magnitudes

**Optional concepts** Closed-form ridge solution · Comparison with L1 sparsity

**L2 discourages large coefficient magnitudes (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions regularization without its direction
- Anchor 2 — Hints at shrinkage
- Anchor 3 — Explains shrinkage with a minor imprecision
- Anchor 4 — Explains that the squared-weight penalty favors smaller coefficients or shrinks them toward zero

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-3-2

**Question** When does a try/finally cleanup run?

**Answer** The finally block runs on normal exit and exception unwinding.

**Applicable concepts** The finally block runs when leaving the try construct on normal or exceptional control flow

**Accepted alternatives** It runs when the block finishes whether or not an exception occurs · Cleanup executes on regular completion and while an exception propagates

**Optional concepts** Return, break, and continue paths · Abrupt process termination caveats

**The finally block runs when leaving the try construct on normal or exceptional control flow (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions cleanup without saying when
- Anchor 2 — Identifies only one exit path
- Anchor 3 — Covers both normal and exceptional exits with minor ambiguity
- Anchor 4 — Explains that finally executes during normal exit and exception unwinding

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-5-2

**Question** What usually happens to recall when a binary decision threshold decreases?

**Answer** Lowering the cutoff reduces the number of predicted positives and recall.

**Applicable concepts** Recall increases or stays the same at a lower positive threshold

**Accepted alternatives** Recall is nondecreasing as the threshold falls · More positives may be caught, and existing true positives remain

**Optional concepts** Precision trade-off · Ties and threshold intervals

**Recall increases or stays the same at a lower positive threshold (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions a threshold trade-off
- Anchor 2 — Recognizes more predicted positives with unclear impact on recall
- Anchor 3 — States the correct direction with minor ambiguity
- Anchor 4 — States recall increases or cannot decrease when more examples qualify as positive

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-1-1

**Question** Why is a list default argument risky in Python?

**Answer** It is created once at function definition and reused. Use None and allocate inside.

**Applicable concepts** Definition-time evaluation and reuse · Mutations can persist across calls

**Accepted alternatives** One shared list can accumulate values between invocations · Mutating the default affects subsequent calls that omit the argument

**Optional concepts** Fresh allocation as a mitigation · Concurrency implications

**Definition-time evaluation and reuse (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Identifies defaults
- Anchor 2 — Identifies reuse without explaining when evaluated
- Anchor 3 — Identifies one-time creation and repeated use with a minor ambiguity
- Anchor 4 — Explains that the default object is created at function definition and reused

Reviewer anchor ___

Criterion justification __________________________________

**Mutations can persist across calls (50%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to mutation
- Anchor 2 — Identifies shared state with unclear consequences
- Anchor 3 — Explains persistence with a minor ambiguity
- Anchor 4 — Links mutations of the default to later calls

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-6-1

**Question** Why use a time-based split for forecasting?

**Answer** It keeps the order of observations.

**Applicable concepts** Preserve chronological order · Prevent future-to-past leakage · Simulate forecasting on unseen future data

**Accepted alternatives** Train on past observations and test on later ones · Prevent look-ahead bias by avoiding exposure to future observations

**Optional concepts** Concept drift · Walk-forward validation · Seasonality

**Preserve chronological order (34%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to time
- Anchor 2 — Recognizes ordering with ambiguity
- Anchor 3 — Describes a mostly clear chronological split
- Anchor 4 — States or clearly describes chronological ordering

Reviewer anchor ___

Criterion justification __________________________________

**Prevent future-to-past leakage (33%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to leakage
- Anchor 2 — Names leakage without its direction
- Anchor 3 — Explains the direction with a minor ambiguity
- Anchor 4 — Explains why training cannot see future information

Reviewer anchor ___

Criterion justification __________________________________

**Simulate forecasting on unseen future data (33%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to validation
- Anchor 2 — Mentions unseen data without its temporal role
- Anchor 3 — Describes forecasting simulation with a minor ambiguity
- Anchor 4 — Connects training on past data and evaluating on later data to deployment

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-6-2

**Question** How should a consumer handle at-least-once delivery?

**Answer** The same message might arrive multiple times.

**Applicable concepts** Allow repeat deliveries without repeating harmful side effects

**Accepted alternatives** Use a processed-message store transactionally with the side effect · Use an idempotent operation or upsert keyed by message identity

**Optional concepts** Dead-letter queues · Retention of deduplication keys · Acknowledgment timing

**Allow repeat deliveries without repeating harmful side effects (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Recognizes duplicate deliveries without a handling strategy
- Anchor 2 — Proposes duplicate tracking without its purpose or use
- Anchor 3 — Describes idempotent handling with minor ambiguity
- Anchor 4 — Explains idempotent processing or deduplication so a repeat does not repeat the effect

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-5-2

**Question** Why must dict keys be hashable?

**Answer** Keys need hashes for lookup.

**Applicable concepts** A dictionary uses a key's hash to locate its entry

**Accepted alternatives** A dictionary is a hash table indexed using the key hash

**Optional concepts** Stable hashes while stored · Equal keys must have equal hashes · Collision handling

**A dictionary uses a key's hash to locate its entry (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions lookup
- Anchor 2 — Connects hashes to dictionary implementation without explaining use
- Anchor 3 — Explains hash lookup with minor ambiguity
- Anchor 4 — Explains that a key needs a hash so the dictionary can find its entry

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-2-2

**Question** What does next() do when a generator is exhausted?

**Answer** Once the generator is done, another next call signals StopIteration.

**Applicable concepts** A one-argument next call raises StopIteration

**Accepted alternatives** The iterator signals exhaustion by raising StopIteration

**Optional concepts** The explicit default argument to next is returned instead

**A one-argument next call raises StopIteration (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Recognizes iteration ends
- Anchor 2 — Mentions an exception without identifying it
- Anchor 3 — Identifies StopIteration with minor ambiguity
- Anchor 4 — States that next raises StopIteration once the generator is exhausted

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-7-1

**Question** Why can an index slow inserts?

**Answer** Each insert may require index maintenance and extra storage writes.

**Applicable concepts** Inserts also maintain index entries, adding write work

**Accepted alternatives** Each index entry adds writes to an insert · Index maintenance increases write amplification

**Optional concepts** Page splits · Write-ahead logging · Index uniqueness checks

**Inserts also maintain index entries, adding write work (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions an index cost without tying it to writes
- Anchor 2 — Mentions extra writes with an unclear cause
- Anchor 3 — Connects insert cost to maintaining indexes with minor ambiguity
- Anchor 4 — Explains that an insert updates applicable index structures as well as stored rows

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-6-2

**Question** Why use a time-based split for forecasting?

**Answer** It splits the examples chronologically.

**Applicable concepts** Preserve chronological order · Prevent future-to-past leakage · Simulate forecasting on unseen future data

**Accepted alternatives** Train on past observations and test on later ones · Prevent look-ahead bias by avoiding exposure to future observations

**Optional concepts** Concept drift · Walk-forward validation · Seasonality

**Preserve chronological order (34%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to time
- Anchor 2 — Recognizes ordering with ambiguity
- Anchor 3 — Describes a mostly clear chronological split
- Anchor 4 — States or clearly describes chronological ordering

Reviewer anchor ___

Criterion justification __________________________________

**Prevent future-to-past leakage (33%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to leakage
- Anchor 2 — Names leakage without its direction
- Anchor 3 — Explains the direction with a minor ambiguity
- Anchor 4 — Explains why training cannot see future information

Reviewer anchor ___

Criterion justification __________________________________

**Simulate forecasting on unseen future data (33%)**

- Anchor 0 — Absent or incorrect
- Anchor 1 — Alludes to validation
- Anchor 2 — Mentions unseen data without its temporal role
- Anchor 3 — Describes forecasting simulation with a minor ambiguity
- Anchor 4 — Connects training on past data and evaluating on later data to deployment

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-10-1

**Question** What does a stable sort preserve?

**Answer** It preserves order.

**Applicable concepts** Relative order of items with equal sort keys

**Accepted alternatives** Tied elements appear in the same relative order as the input

**Optional concepts** None listed

**Relative order of items with equal sort keys (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Says order is preserved without specifying which items
- Anchor 2 — Mentions ties without saying what is preserved
- Anchor 3 — Describes tied order with minor ambiguity
- Anchor 4 — States that equal-key items keep their original relative order

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## ml-1-2

**Question** Where should feature scaling be fitted during cross-validation?

**Answer** Each fold learns scaling from its training split only, then reuses it on validation.

**Applicable concepts** Fit using only the training examples of each fold

**Accepted alternatives** Place the scaler inside the cross-validated pipeline · Estimate scaling statistics from the training partition in each split

**Optional concepts** Explain leakage from fitting on the full dataset · Apply the fitted transformation to the validation fold

**Fit using only the training examples of each fold (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions a training split
- Anchor 2 — Uses training data but does not make fitting fold-specific
- Anchor 3 — States per-fold fitting with a minor ambiguity
- Anchor 4 — Fits a fresh scaler on each fold's training data only

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-7-2

**Question** Why can an index slow inserts?

**Answer** Writes also have to update the index, adding work per insert.

**Applicable concepts** Inserts also maintain index entries, adding write work

**Accepted alternatives** Each index entry adds writes to an insert · Index maintenance increases write amplification

**Optional concepts** Page splits · Write-ahead logging · Index uniqueness checks

**Inserts also maintain index entries, adding write work (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions an index cost without tying it to writes
- Anchor 2 — Mentions extra writes with an unclear cause
- Anchor 3 — Connects insert cost to maintaining indexes with minor ambiguity
- Anchor 4 — Explains that an insert updates applicable index structures as well as stored rows

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## se-6-1

**Question** How should a consumer handle at-least-once delivery?

**Answer** Expect duplicate messages.

**Applicable concepts** Allow repeat deliveries without repeating harmful side effects

**Accepted alternatives** Use a processed-message store transactionally with the side effect · Use an idempotent operation or upsert keyed by message identity

**Optional concepts** Dead-letter queues · Retention of deduplication keys · Acknowledgment timing

**Allow repeat deliveries without repeating harmful side effects (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Recognizes duplicate deliveries without a handling strategy
- Anchor 2 — Proposes duplicate tracking without its purpose or use
- Anchor 3 — Describes idempotent handling with minor ambiguity
- Anchor 4 — Explains idempotent processing or deduplication so a repeat does not repeat the effect

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

## python-5-1

**Question** Why must dict keys be hashable?

**Answer** The dictionary uses their hash to find entries.

**Applicable concepts** A dictionary uses a key's hash to locate its entry

**Accepted alternatives** A dictionary is a hash table indexed using the key hash

**Optional concepts** Stable hashes while stored · Equal keys must have equal hashes · Collision handling

**A dictionary uses a key's hash to locate its entry (100%)**

- Anchor 0 — Absent or materially incorrect
- Anchor 1 — Mentions lookup
- Anchor 2 — Connects hashes to dictionary implementation without explaining use
- Anchor 3 — Explains hash lookup with minor ambiguity
- Anchor 4 — Explains that a key needs a hash so the dictionary can find its entry

Reviewer anchor ___

Criterion justification __________________________________

Overall score (1–10) ___

Overall justification __________________________________

