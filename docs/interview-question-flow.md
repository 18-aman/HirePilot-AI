# Interview questions and routing

```mermaid
flowchart TD
    Start[Start interview] --> Linked{Linked to a recruiter job?}
    Linked -->|No| Resume[profile_candidate]
    Linked -->|No| JD[profile_job]
    Resume --> Match[match_resume]
    JD --> Match
    Match --> Plan[generate_strategy]
    Linked -->|Yes| JobProfile[profile_candidate + saved job competencies]
    Plan --> Question[generate_question]
    JobProfile --> Question
    Question --> Wait[Present question and wait]
    Wait -->|Spoken answer| Whisper[Transcribe audio]
    Whisper --> Assess[evaluate_response]
    Wait -->|Typed answer| Assess
    Wait -->|Silent turn| Route[adaptive_routing]
    Assess --> Route
    Route -->|Follow-up on previous answer| Question
    Route -->|Next competency| Question
    Route -->|No competencies left| Report[Save final report]
```

The follow-up is a route, not a second question-generation node. The scorer requests a follow-up when there is a gap to probe. The router permits up to two follow-ups per competency and then advances. A silent turn is saved as unanswered and routes without transcription or evaluation. The report step is persisted by the interview service.

The standard question generator varies the technical task per invitation while preserving the selected competency and difficulty. For repeated attempts, it receives questions from recent final reports for the same recruiter, candidate email, and role. It also sees questions already presented, including skipped turns. It requests a different task and replaces an exact normalized duplicate with an unused competency-specific question when available. It makes one generation request. Follow-ups use the current answer and keep the same competency.

The offline voice rehearsal uses deterministic practice questions and makes no live AI requests. The Phase 8F benchmark launchers continue to select the archived question generator. The optional reviewed retrieval flow has its own evidence step and retains its provenance rules.
