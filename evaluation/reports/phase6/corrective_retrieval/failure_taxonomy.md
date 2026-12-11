# Archived failure taxonomy

| Failure type | Archived examples | Design implication |
|---|---|---|
| Technical paraphrase | MiniLM returned attention for dev-10, a question about fitting preprocessing before evaluation. The Phase 6B gate rejected generator exhaustion (dev-04) and lock ordering (dev-28). | Match bounded technical aliases and behavioral descriptions. Validate the retrieved scope independently. |
| Acronyms and expanded forms | The Phase 6B gate abstained on challenge-10 (TLB) and challenge-11 (TTL). Both notes use expanded forms. | Treat documented acronym expansions as equivalent. Preserve explicit identifiers that have no vocabulary entry. |
| Exact identifiers | Dense returned iterator, TCP and default-argument passages for the unsupported itertools.tee query (challenge-13). | Require an explicit identifier or recognized expansion in the evidence. Related domain prose does not satisfy an identifier constraint. |
| Multiple concepts and single-passage gaps | The old gate rejected dev-37, where rolling forecast validation and preprocessing leakage are complementary. The challenge corpus also includes test-isolation material that only partly answers challenge-08. | Cover required facets across an eligible evidence bundle. Do not require one passage to cover every concept. |
| Plausible distractors | Dense gave a Python mutable-defaults note for the unsupported ABI question (dev-39). Even the old gate gave graph traversal for union-find amortization (challenge-19). | Treat broad domain similarity and shared vocabulary as weak evidence. Abstain when there is no defensible concept anchor. |
| False abstention | The archived Phase 6B gate returned empty on 15/38 original answerable cases and 2/12 challenge answerable cases. | Report empty output separately from nonempty irrelevant output. Compare the old gate on the same MiniLM candidate pool in Phase 6C, since the archived gate used reranked hybrid candidates. |

Sources include the Phase 6A per-query JSON and the Phase 6B original and challenge results. The archived Phase 6B metrics use development labels. These categories describe observed retrieval behavior under those labels.
