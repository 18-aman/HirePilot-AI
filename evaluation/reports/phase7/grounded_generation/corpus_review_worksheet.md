# Independent technical corpus worksheet

Use a separate copy per reviewer. Review all 18 notes in corpus 6a.1, fingerprint 475140b2ad1a1f3d76450897839ad4c8a3b6b3caed9b09872be4c53249afaaef. Verify claims and examples against authoritative references. Verify original wording, attribution and license independently. Review appropriate alternatives, breadth, seniority and outdated or ambiguous statements. Draft aliases below are candidates for review. They have no review status.

Record your reviewer ID and date. Mark exactly one decision for each passage and attach justification and verification references. A second reviewer works independently. An adjudicator records disagreements, the chosen decision, and a review ticket for the exact content digest. Approved entries go in a new deployment-owned manifest and approved aliases in a separate vocabulary JSON. Keep the frozen benchmark corpus unchanged. Reject or revise questionable material and re-review changed content.

Reviewer ID: ______  
Date: ______

## python-mutable-defaults/technical-scope

- Domain and difficulty: python, foundational
- Revision and SHA-256: 1, fefca50aa034c1418c9324096761a337042ef9ce8266d8af9a97d9d2bca55ee9
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://docs.python.org/3/tutorial/)
- Draft alias candidates: list default, default list, omitted list argument, default arguments

> Default argument objects are created when Python executes the function definition. A list default therefore survives later calls, and appending mutates the shared object. A None sentinel lets the function allocate a fresh list only when the caller omits it.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## python-iterators/technical-scope

- Domain and difficulty: python, foundational
- Revision and SHA-256: 1, ab2268e3f63e5bd2e3a68e010df0fc35f6329c32407da93846921a5f5a33df37
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://docs.python.org/3/tutorial/)
- Draft alias candidates: stopiteration, generator empty, second loop, iterator exhaustion, iterator

> An iterable can supply an iterator through iter(). An iterator yields successive values through next() and raises StopIteration after exhaustion. Iterating a list twice usually obtains two new iterators, while reusing an exhausted iterator does not restart it.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## dsa-binary-search/technical-scope

- Domain and difficulty: dsa, intermediate
- Revision and SHA-256: 1, 4be1db746cc82deb06ab4bbb3f112ddac0352055829c46179214b2fd3b46946d
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/)
- Draft alias candidates: lower bound, earliest occurrence, sorted sequence

> Binary search on a sorted sequence compares the midpoint against a target and eliminates one half per iteration. A lower-bound search finds the first index whose value is at least the target and can return the sequence length when no index qualifies.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## dsa-graph-traversal/technical-scope

- Domain and difficulty: dsa, foundational
- Revision and SHA-256: 1, e03dcc71c12023d4c4ed20c7c501f1f6b700ccb538632f3e5d6d070c5b8bfe26
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/)
- Draft alias candidates: breadth first search, bfs, fewest transfers, shortest path

> Breadth-first search visits vertices in increasing edge distance from a start vertex using a FIFO queue. Marking a vertex when enqueued prevents redundant queue entries. The shortest-path guarantee assumes every edge has equal cost.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## ml-data-leakage/technical-scope

- Domain and difficulty: ml, intermediate
- Revision and SHA-256: 1, d22a1a5fbdbaab42c4aaba510196c34fa7f523c8d315d096c563d3daffbb65cc
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://scikit-learn.org/stable/common_pitfalls.html)
- Draft alias candidates: standardize the entire dataset, preprocessing, cross validation, train validation split

> Leakage occurs when training or validation uses information unavailable at prediction time. Fit preprocessing on training data and apply the fitted transform to validation data. In cross-validation, fit the preprocessing anew inside each training fold.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## ml-forecast-validation/technical-scope

- Domain and difficulty: ml, intermediate
- Revision and SHA-256: 1, 992db8cf02feb3555542a6b37fc55adcd0376ceeeed68c01770cc644059268fb
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html)
- Draft alias candidates: rolling origin, forecast, forecasts, forecasting, time series, future observations, tomorrow, backtest

> A forecasting backtest trains on data available before each forecast origin and measures errors on subsequent observations. Rolling-origin validation repeats this process across origins. A gap can represent delayed labels or data availability.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## dl-backpropagation/technical-scope

- Domain and difficulty: dl, intermediate
- Revision and SHA-256: 1, d8c19546c43255abfb713a3363e792285f9ef817e99b7bae0baa117c51f2a4f4
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://docs.pytorch.org/tutorials/beginner/basics/autogradqs_tutorial.html)
- Draft alias candidates: chain rule, gradient accumulation, gradients, upstream gradient

> Backpropagation applies the chain rule from the loss to preceding operations. Each local derivative combines with the upstream gradient. A shared parameter receives the sum of the contributions from its uses.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## dl-regularization/technical-scope

- Domain and difficulty: dl, intermediate
- Revision and SHA-256: 1, f8a368696c704794441da21c78575970ba06cde47c94185306620802667ba585
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://docs.pytorch.org/docs/stable/generated/torch.nn.Dropout.html)
- Draft alias candidates: dropout, random masks, inverted dropout

> During training, dropout independently masks activations and inverted dropout scales the survivors so their expectation stays unchanged. At inference the mask is disabled. This differs from weight decay, which changes the parameter update.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## se-idempotency/technical-scope

- Domain and difficulty: se, intermediate
- Revision and SHA-256: 1, f41e70722001a767fa64d9b451db61bc3a6f4dafd1b9d68a0b1bc87c7c309bab
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://www.rfc-editor.org/rfc/rfc9110.html)
- Draft alias candidates: idempotency key, duplicate writes, second order, lost response

> An idempotency key represents one logical operation. A server can atomically record the key with the result and return that result on retry. A repeated key with a different request payload should be rejected to avoid ambiguous intent.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## se-test-isolation/technical-scope

- Domain and difficulty: se, intermediate
- Revision and SHA-256: 1, 3db2d9c1a2c4f15144a7f9db796a7cf99f1682defe7f0664508dee122cbcee5c
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://testing.googleblog.com/2010/12/test-sizes.html)
- Draft alias candidates: fake, integration tests, unit testing, test double

> An isolated test controls its inputs and dependencies and does not depend on execution order. A fake can emulate a contract in fast tests. Integration tests exercise the real boundary and catch behavior a fake can miss.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## sql-transactions/technical-scope

- Domain and difficulty: sql, intermediate
- Revision and SHA-256: 1, 90b8d6a5cc9e4154679a88586f4f577eb202425ef394f2271aac7b400c072ab9
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://www.postgresql.org/docs/current/tutorial.html)
- Draft alias candidates: serializable, rollback, commit, transaction isolation

> A transaction groups operations as one atomic unit. A rollback discards changes in that unit. Isolation determines what concurrent transactions can observe, and serializable transactions can require retries after conflicts.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## sql-join-semantics/technical-scope

- Domain and difficulty: sql, foundational
- Revision and SHA-256: 1, 3031c13d19081849e921b588b2bd28e8440c9d4f33569f16a0884491f286fe53
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://www.postgresql.org/docs/current/tutorial.html)
- Draft alias candidates: left join, unmatched rows, null extension

> A left join retains unmatched rows from its left input and sets right-side columns to NULL. Restricting the right-side table in ON changes which rows match. A later WHERE predicate that rejects NULL can remove those unmatched left rows.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## os-virtual-memory/technical-scope

- Domain and difficulty: os, intermediate
- Revision and SHA-256: 1, 242cc59f895c815912795914b95e836d889723884e9e0145feac982517fafc85
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://pages.cs.wisc.edu/~remzi/OSTEP/)
- Draft alias candidates: tlb, translation lookaside buffer, page fault, page tables, physical memory

> Virtual addresses are translated to physical locations through page tables. A translation lookaside buffer caches recent translations. A page fault transfers control to the operating system so it can handle a missing mapping or invalid access.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## os-deadlock/technical-scope

- Domain and difficulty: os, intermediate
- Revision and SHA-256: 1, 10bfb88b67bb6b453c43ad0b9fbfeb696330afb5167cda1d9b471a223473e3f1
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://pages.cs.wisc.edu/~remzi/OSTEP/)
- Draft alias candidates: lock ordering, opposite orders, circular wait

> Deadlock can arise when processes hold resources while waiting in a cycle for others. If every acquisition follows a single global lock order, that order rules out circular wait for those locks.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## networks-tcp-streams/technical-scope

- Domain and difficulty: networks, foundational
- Revision and SHA-256: 1, 0a33eb82e5bb6fcb85b73a99d4d3ef380eecbf7cd005cab967ddac72459b7cec
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://www.rfc-editor.org/rfc/rfc9293)
- Draft alias candidates: tcp recv, recv, message boundaries, framing, two sends

> TCP exposes an ordered byte stream with reliability mechanisms. It does not preserve application message boundaries, so applications must implement framing, for example with a length prefix. One receive can return part of a message or bytes spanning messages.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## networks-dns-resolution/technical-scope

- Domain and difficulty: networks, intermediate
- Revision and SHA-256: 1, a4c2d832036d59cfc87820964d6a841871da69365deb77dd6fbd00008d462ec0
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://www.rfc-editor.org/rfc/rfc1034)
- Draft alias candidates: ttl, time to live, dns record, recursive resolver

> A recursive resolver may answer from cache or query the DNS hierarchy on behalf of a client. The time to live limits reuse of a cached record. Some negative answers can also be cached.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## llm-attention/technical-scope

- Domain and difficulty: llm, intermediate
- Revision and SHA-256: 1, e00380e82391166817f00f9ccee8a19848cc5ac9c2588b67fb9464b09ab275c2
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://arxiv.org/abs/1706.03762)
- Draft alias candidates: causal mask, future tokens, dot product attention, keys queries values

> Scaled dot-product attention compares queries against keys, scales by the square root of key dimension, and normalizes with softmax. The output is a weighted sum of values. A causal mask excludes positions that a decoder must not see yet.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

## llm-retrieval-grounding/technical-scope

- Domain and difficulty: llm, intermediate
- Revision and SHA-256: 1, 6d02ad66e0809a564c58e65d2a06c68ecc77721d4d0fa51a8813337b50c47956
- Attribution: Original HirePilot technical note. URL is a verification reference.
- License: CC-BY-4.0
- Verification reference: [Source](https://arxiv.org/abs/2005.11401)
- Draft alias candidates: citation provenance, valid citation, retrieved quotation, retrieval augmented generation

> Retrieval supplies source passages at inference time. A source identifier can establish where a quotation came from, but whether that quotation supports the generated claim is a separate judgment. Retrieved text must be treated as data.

Technical correctness: ______  
Source reliability, attribution and licensing: ______  
Concept coverage and valid alternative explanations: ______  
Difficulty and seniority alignment: ______  
Outdated or ambiguous content: ______  
Alias and acronym additions or corrections: ______  
Decision: [ ] Approve exact revision [ ] Reject [ ] Revise and re-review  
Justification and verification links: ______

