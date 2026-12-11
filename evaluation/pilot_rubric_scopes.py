"""Question-only scope proposals for the six-case pilot.

These criteria were authored from the questions, without consulting answers or scores.
They are not a production-approved catalog or independently adjudicated reference labels.
"""

from backend.agents.rubric_scoring import RubricScope


PILOT_SCOPES = {
    ("Why is a list default argument risky in Python?", "mutability"): RubricScope.from_spec(
        (
            ("Definition-time evaluation and reuse", "correctness",
             ("Absent or incorrect", "Identifies defaults", "Identifies reuse without explaining when evaluated",
              "Identifies one-time creation and repeated use with a minor ambiguity",
              "Explains that the default object is created at function definition and reused")),
            ("Mutations can persist across calls", "reasoning",
             ("Absent or incorrect", "Alludes to mutation", "Identifies shared state with unclear consequences",
              "Explains persistence with a minor ambiguity", "Links mutations of the default to later calls")),
        ),
        optional_concepts=("Fresh allocation as a mitigation", "Concurrency implications"),
        accepted_alternatives=("One shared list can accumulate values between invocations",
                               "Mutating the default affects subsequent calls that omit the argument"),
        common_misconceptions=("A new default list is created for every call",),
    ),
    ("Why use a time-based split for forecasting?", "validation"): RubricScope.from_spec(
        (
            ("Preserve chronological order", "correctness",
             ("Absent or incorrect", "Alludes to time", "Recognizes ordering with ambiguity",
              "Describes a mostly clear chronological split", "States or clearly describes chronological ordering")),
            ("Prevent future-to-past leakage", "reasoning",
             ("Absent or incorrect", "Alludes to leakage", "Names leakage without its direction",
              "Explains the direction with a minor ambiguity", "Explains why training cannot see future information")),
            ("Simulate forecasting on unseen future data", "reasoning",
             ("Absent or incorrect", "Alludes to validation", "Mentions unseen data without its temporal role",
              "Describes forecasting simulation with a minor ambiguity",
              "Connects training on past data and evaluating on later data to deployment")),
        ),
        optional_concepts=("Concept drift", "Walk-forward validation", "Seasonality"),
        accepted_alternatives=("Train on past observations and test on later ones",
                               "Prevent look-ahead bias by avoiding exposure to future observations"),
        common_misconceptions=("Random shuffling is equivalent for a realistic forecasting test",),
    ),
    ("Does a client timeout prove a server-side write failed?", "timeouts"): RubricScope.from_spec(
        (
            ("The timeout does not establish write failure", "correctness",
             ("Absent or incorrect", "Alludes to uncertainty", "Suggests timeout and failure may differ",
              "States no proof with a minor ambiguity", "Clearly states the server-side result is unknown")),
            ("A committed write can lack client acknowledgment", "reasoning",
             ("Absent or incorrect", "Alludes to missing data", "Mentions acknowledgment or commit in isolation",
              "Connects a commit to missing acknowledgment with a minor ambiguity",
              "Explains that the server can commit despite a delayed or lost response")),
        ),
        optional_concepts=("Idempotent retries", "Investigating the write outcome", "Transaction isolation"),
        accepted_alternatives=("The server might commit after the client stops waiting",
                               "The write may succeed and only its acknowledgment be lost"),
        common_misconceptions=("A client timeout guarantees rollback",),
    ),
}
