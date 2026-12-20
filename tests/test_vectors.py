"""The test vectors in vectors/usir.json: what usir answers, written down for its ports."""

import json
import runpy
from pathlib import Path
from typing import Any

import pytest

_VECTORS = Path(__file__).parents[1] / "vectors"


def _generator() -> dict[str, Any]:
    return runpy.run_path(str(_VECTORS / "generate.py"))


def _cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = json.loads((_VECTORS / "usir.json").read_text(encoding="utf-8"))[
        "cases"
    ]
    return cases


@pytest.mark.xfail(raises=FileNotFoundError)
def test_every_vector_is_what_usir_answers() -> None:
    # Read back from the file, as a port reads it: every number from its string.
    answer = _generator()["answer"]
    wrong = [case["name"] for case in _cases() if answer(case) != case["result"]]
    assert wrong == []


@pytest.mark.xfail(raises=FileNotFoundError)
def test_every_vector_has_its_own_name() -> None:
    names = [case["name"] for case in _cases()]
    assert len(set(names)) == len(names)


@pytest.mark.xfail(raises=FileNotFoundError)
def test_the_vectors_are_what_their_generator_writes() -> None:
    build = _generator()["build"]
    assert (_VECTORS / "usir.json").read_text(encoding="utf-8") == build()
