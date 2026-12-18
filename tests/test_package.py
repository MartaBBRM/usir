from importlib.metadata import version
from typing import get_type_hints

import pytest

import usir
from usir import (
    InvalidMeasurementError,
    InvalidWavesError,
    NoGuaranteeError,
    OutOfReachError,
    UsirError,
)

_ERRORS = [InvalidWavesError, InvalidMeasurementError, OutOfReachError, NoGuaranteeError]


def test_installed_version_matches_source() -> None:
    assert version("usir") == usir.__version__


@pytest.mark.parametrize("error", _ERRORS)
def test_errors_can_be_caught_as_usir_errors_or_as_value_errors(error: type) -> None:
    assert issubclass(error, UsirError)
    assert issubclass(error, ValueError)


@pytest.mark.parametrize("error", [UsirError, *_ERRORS])
def test_errors_are_reported_under_the_package_name(error: type) -> None:
    assert error.__module__ == "usir"


@pytest.mark.xfail(raises=AssertionError)
def test_the_type_of_numbers_in_the_public_signatures_can_be_imported() -> None:
    hints = get_type_hints(usir.Waves.locate)
    assert "Number" in usir.__all__
    assert vars(usir).get("Number") == hints["noise"]
