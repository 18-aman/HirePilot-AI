# Phase 5B.3 pre-change failure taxonomy

The diagnosis uses the four recorded synthetic assessment outputs. All four parsed as JSON. The causes are inferred from the recorded fields and validation rules.

| Response | Observed issue | Root cause | Offline disposition |
| --- | --- | --- | --- |
| Python attempt 1 | The absent criterion has zero points, no quote, and an explicit explanation. The auxiliary missing-or-incorrect list is empty. | Redundant required fields and schema mismatch. | Recoverable by projecting the explicit absence and retaining its explanation. |
| Forecasting attempt 1 | Met accompanies score 1. The score and status specify different anchors. | Redundant model fields and ambiguous anchor selection. | Reevaluation required. Picking either field would change meaning. |
| Forecasting attempt 2 | A partial criterion explains the ambiguity in prose. The auxiliary list is empty. | Redundant required fields and schema mismatch. | Recoverable by retaining the original partial anchor and explanation. The accuracy of the anchor remains a separate judgment. |
| Python attempt 2, accepted in run-02 | A verbatim valid mitigation is cited for an incorrect verdict on mutation persistence. The rationale describes missing evidence for that criterion. | The valid mitigation and the missing mechanism were conflated. The rubric lists mitigation as optional, but the prompt did not require an explicit alternative-and-relevance check before contradiction. | Technically incorrect assessment. Do not replay it as an accepted score. |

No captured response actually lacks its explanation. Two failed because a separate required list did not repeat information described in prose. Recorded run-02 outcomes remain unchanged.
