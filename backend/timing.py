"""Opt-in monotonic instrumentation for a local interview pilot."""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from time import perf_counter_ns


_scope = ContextVar("interview_timing_scope", default=None)


@contextmanager
def request_timing(emit, correlation_id):
    token = _scope.set((emit, correlation_id, perf_counter_ns()))
    try:
        yield
    finally:
        _scope.reset(token)


@contextmanager
def measure(stage):
    scope = _scope.get()
    fields = {}
    if scope is None:
        yield fields
        return
    emit, correlation_id, origin = scope
    started = perf_counter_ns()
    outcome = "failed"
    try:
        yield fields
        outcome = "ok"
    finally:
        emit({
            "request_id": correlation_id,
            "stage": stage,
            "offset_ms": (started - origin) / 1_000_000,
            "duration_ms": (perf_counter_ns() - started) / 1_000_000,
            "outcome": outcome,
            **fields,
        })


def timed(stage):
    def decorate(function):
        @wraps(function)
        def run(*args, **kwargs):
            if _scope.get() is None:
                return function(*args, **kwargs)
            with measure(stage):
                return function(*args, **kwargs)
        return run
    return decorate
