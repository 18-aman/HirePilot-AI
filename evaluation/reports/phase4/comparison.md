# Phase 4 interview persistence and recovery

## Measured results

| Check | Phase 2 (`25e0325`) | Phase 3 (`a002eaf`) | Phase 4 |
| --- | ---: | ---: | ---: |
| Mocked suite passes | 32 | 65 | 68 |
| Confirmed original failures remaining | 11 | 1 | 0 |
| Original report-integrity checks passing | 1 of 2 | 2 of 2 | 2 of 2 |
| Isolated PostgreSQL integration passes | — | — | 7 |
| Real Redis integration | — | — | 1 skipped |
| Live GPT-OSS 20B calls | 0 | 0 | 0 |

The combined suite exited successfully with **75 passing tests and 1 skipped**. The seven storage tests ran against a new loopback PostgreSQL 18.4 cluster in the workspace. They used synthetic language and speech providers. The Docker CLI was installed, but the daemon was unavailable. No isolated Redis instance was available, so the Redis server integration test was skipped. The mocked Redis test exercised cache hits, cache loss, and a connection failure. Both benchmark partitions and the Phase 2 and Phase 3 reports match commit `a002eaf`.

| Scenario | Verified result |
| --- | --- |
| Fresh backend process | A spawned process loaded the same active question, turn ID, absolute expiration, and answered history. It accepted the next answer. A third worker finalized the report in chronological turn order. |
| Duplicate request after recovery | A worker replayed the original response for an already completed turn without calling the evaluator. |
| Concurrent submissions | Two independently configured workers contended for one session. Only the owner scored the answer, both received the same response, and PostgreSQL reported no idle transaction while the provider call was paused. |
| Stale or expired ownership | PostgreSQL rejected an old lease owner and a stale state version. Releasing the stale claim left the new owner's claim intact. |
| PostgreSQL write failure | A real PostgreSQL constraint rejected the final report transaction. The prior assessment checkpoint survived. Another worker completed the report without repeating the assessment. |
| Question provider timeout | A second worker resumed the staged assessment and generated the follow-up without requesting a second score. |
| Expiration and finalization | The expiry sweep finalized a timed-out active session without scoring its unanswered question. An expired invitation and its existing database row were retained. |
| Access control and migration | An unknown token could not recover a session. A token for one session could not fetch another session's turn audio or submit its turn ID. Applying the migration twice preserved the pre-migration fixture and its transcript. |

## Architecture and guarantees

- PostgreSQL is the durable source of truth. `interview_states` stores a versioned JSONB snapshot with turn IDs and positions, answers, validated evaluations, staged assessments, the competency plan and follow-up count, and idempotent responses. The table also records start, update, and expiration times. A transaction commits the terminal snapshot, candidate status, score, and transcript together.
- Workers acquire a per-session lease through short PostgreSQL transactions. Writes require the current owner, a valid lease, and the expected state version. A stale worker cannot write or release another worker's lease. A contender waits up to two seconds before receiving a retryable HTTP 503. The lease expires after 180 seconds and renews on durable saves. LLM, transcription, and speech synthesis calls run outside database transactions.
- The service saves the assessment before asking the question generator for the next question. Once that checkpoint commits, another worker can finish the turn without a repeat assessment or audio upload. Each turn has at most one committed result. If a worker loses a provider response before committing it, another worker may call the provider again. The same applies if a provider call outlasts the lease. The database fences stale writes in either case.
- Redis caches rendered question audio for 15 minutes by immutable session and turn ID. PostgreSQL checks that the bearer link owns the turn and that the session is active before the cache is consulted. A miss or Redis error regenerates audio on demand. The text question and interview state remain available if speech synthesis also fails.
- The existing browser screens restore completed exchanges, the active question, and the server-reported time remaining. A separate endpoint can finish an already staged submission. The existing invitation bearer token and recruiter ownership checks remain in use. LangGraph runs against the durable snapshot for each stage. A separate graph checkpoint store would duplicate that state and complicate atomic completion.

## Deployment and remaining limits

Phase 3 stored active interviews only in memory. Let those interviews finish before replacing Phase 3 workers. Historical finalized reports remain compatible. The migration adds schema without rewriting or deleting candidate records. The background expiry sweep replaces the old deletion job. See the [migration and rollback notes](../../../backend/migrations/README.md).

The tests did not restart a deployed FastAPI instance, exercise browser microphone capture, run live Groq or speech calls, or measure production latency. The real Redis cache test is available in the isolated test suite and remains unverified here. See the [test instructions](../../README.md) and the [JSON](baseline.json), [CSV](baseline.csv), and [Markdown](baseline.md) run records.
