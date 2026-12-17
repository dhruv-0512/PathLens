"""Cooperative monotonic budgets, shared by nested lab operations."""
import time
from contextlib import contextmanager
from contextvars import ContextVar

BUILD_SECONDS = 600
SESSION_SECONDS = 4 * 3600
_deadline = ContextVar("lab_deadline", default=None)


def remaining(limit):
    end = _deadline.get()
    if end is None:
        return limit
    left = end - time.monotonic()
    if left <= 0:
        raise TimeoutError("Lab deadline expired")
    return min(limit, left)


@contextmanager
def budget(seconds, *, teardown=False):
    end = time.monotonic() + seconds
    parent = _deadline.get()
    if not teardown and parent is not None:
        end = min(parent, end)
    token = _deadline.set(end)
    try:
        remaining(seconds)
        yield
        remaining(seconds)
    finally:
        _deadline.reset(token)


@contextmanager
def span(records, label):
    if records is None:
        yield
        return
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    try:
        yield
    finally:
        cost = time.process_time_ns() - cpu
        records.append(dict(label=label, start_ns=start, end_ns=time.monotonic_ns(),
                            cpu_ns=cost))
