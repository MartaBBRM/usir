import signal
import sys
from collections.abc import Iterator
from itertools import count

import pytest

_DEFAULT_INT_MAX_STR_DIGITS = 4300


@pytest.fixture
def int_print_limit(request: pytest.FixtureRequest) -> Iterator[int]:
    """Set Python's limit on long numbers for one test, whatever the environment sets.

    Python's default, unless a test gives another through indirect parametrization; 0 means
    no limit.
    """
    limit: int = getattr(request, "param", _DEFAULT_INT_MAX_STR_DIGITS)
    previous = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(limit)
    yield limit
    sys.set_int_max_str_digits(previous)


_DEADLINE_SECONDS = 5


@pytest.fixture
def deadline() -> Iterator[None]:
    """Fail a test that runs longer than a few seconds, instead of letting it hang."""
    if not hasattr(signal, "SIGALRM"):
        pytest.skip("needs SIGALRM, which this system does not have")

    def overrun(*_: object) -> None:
        pytest.fail(f"took more than {_DEADLINE_SECONDS} seconds")

    previous = signal.signal(signal.SIGALRM, overrun)
    signal.alarm(_DEADLINE_SECONDS)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, previous)


_READ_AT_MOST = 100
"""Far more values than any test has waves: reading past this means reading without end."""


@pytest.fixture
def endless() -> Iterator[int]:
    """An input without end, which fails the test once far more values are read than needed."""

    def values() -> Iterator[int]:
        for read in count():
            if read > _READ_AT_MOST:
                pytest.fail(f"read more than {_READ_AT_MOST} values of an endless input")
            yield 1

    return values()
