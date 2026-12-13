"""Schedule whole HTTP actions without inserting sleeps into the interview graph."""

from collections import deque


def candidate_schedule(action_units, *, limit=8000, slot_seconds=61, max_pacing_seconds=366):
    """Return mock dispatch offsets, or fail if an indivisible action will not fit."""
    if slot_seconds < 60:
        raise ValueError("A rate-limit slot cannot be shorter than one minute.")
    active = deque()
    offsets = []
    elapsed = 0
    for units in action_units:
        if not 0 < units <= limit:
            raise ValueError("A single candidate action exceeds the minute budget.")
        while sum(amount for _, amount in active) + units > limit:
            elapsed = active[0][0] + slot_seconds
            if elapsed > max_pacing_seconds:
                raise ValueError("Estimated pacing exceeds the agreed planning envelope.")
            while active and active[0][0] + slot_seconds <= elapsed:
                active.popleft()
        active.append((elapsed, units))
        offsets.append(elapsed)
    return offsets
