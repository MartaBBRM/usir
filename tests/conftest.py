import sys
from collections.abc import Iterator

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
