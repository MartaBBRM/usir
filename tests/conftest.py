import sys
from collections.abc import Iterator

import pytest

_DEFAULT_INT_MAX_STR_DIGITS = 4300


@pytest.fixture
def default_int_print_limit() -> Iterator[None]:
    """Use Python's default limit on printing huge ints, whatever the environment sets."""
    previous = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(_DEFAULT_INT_MAX_STR_DIGITS)
    yield
    sys.set_int_max_str_digits(previous)
