# Phase 5B.1 pre-change failure taxonomy

All six archived provider responses parsed as JSON. The Phase 5B pilot used JSON object mode. It could constrain JSON syntax while leaving field shape and meaning to the prompt and application validators. The root causes below are inferred from the prompt, schemas, and recorded outputs. Pydantic field errors can prevent model-level validation from running, so the scope findings were inspected separately.

| Recorded attempt | Observed field failures | Independent scope or content finding |
| --- | --- | --- |
| Python 1 | Three uppercase IDs and three missing `concept` fields | Generic dimension anchors do not link individual required concepts to criteria. Lowercasing IDs cannot supply that link. |
| Python 2 | Three uppercase IDs and one missing context-permission field | The required list and criterion concepts diverge. Full-credit anchors make examples or best practices material even though the question asks why the default is risky. |
| Forecasting 1 | Three uppercase IDs | All three criteria point to the same broad concept while several required concepts are listed. One anchor grades how well the answer is structured. |
| Forecasting 2 | Three uppercase IDs | Weighted completeness mentions concept drift, also listed as optional. The criterion and required-concept lists diverge. |
| Timeout 1 | Four uppercase IDs, alternatives supplied as an object, and one missing context-permission field | Weighted criteria expand into acknowledgment and network behavior. The required list adds idempotence and lacks exact criterion coverage. |
| Timeout 2 | Blank criterion concept | The only weight is 40. Missing technical content and the remaining criteria cannot be reconstructed from the response. The response reached its completion-token ceiling, but the record does not establish truncation as the cause. |

The recurring casing failure came from a lowercase-only stored ID format that the generation prompt never specified. The repeated fields for required concepts and criterion concepts could drift independently. The generic retry instruction did not identify any failing field. The application already knew scope metadata and access to prior-turn context, so requesting those fields from the model created avoidable failure points. Semantic scope also depends on the actual question, which an exact-string intersection of the model's own lists cannot verify on its own.
