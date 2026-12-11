# Working on usir

Conventions for anyone (human or AI assistant) changing this repository.

## Setup

```sh
uv sync            # create .venv with the package, aset and the dev tools
make install-hooks # pre-commit checks + `make gate` on pre-push
make gate          # lint + types + tests: must pass before every push
```

aset is installed from PyPI, where it is published as `aset-rns` (and imported as
`aset`). To try a change to aset in usir, point `[tool.uv] sources` in `pyproject.toml`
at a local checkout for a while, and do not commit that.

## Layout

- `src/usir/`: the library. Public names are re-exported from `__init__.py`;
  everything else lives in `_private` modules.
- `tests/`: acceptance, example and property-based tests.

Decisions are recorded where they apply: in the docstring or comment next to the code
they shape, so they cannot drift away from it.

## Rules

1. **One runtime dependency: aset**, which solves the exact remainder puzzle. Everything
   else comes from the standard library; dev tools go in the `dev` dependency group.
   NumPy is never a dependency: its numbers are accepted through `__index__` and
   `as_integer_ratio()`, like any other number.
2. **Exact arithmetic.** Wavelengths are whole numbers. Ends, noise and distances are taken
   at their exact value (`Fraction`): a float is converted exactly at the API boundary and
   no float enters the arithmetic. Reject bools, NaN and infinity.
3. **Honest guarantee.** Never return a distance the stated noise cannot vouch for: noise
   at or above the noise limit, or ends that disagree more than the noise allows, raise
   `NoGuaranteeError`. The property test of the guarantee is never weakened.
4. **Fail loudly.** Invalid input raises the package's own exception (subclassing the
   matching built-in, e.g. `ValueError`). Never truncate or guess silently.
5. **Small, symmetric public API.** Everything public is listed in `__all__`. Every way
   in has a way out: `ends` and `phases` show what a distance looks like, `locate` and
   `locate_phases` find it back.
6. **Immutable values.** `@dataclass(frozen=True, slots=True)`; optional arguments are
   keyword-only; no boolean flag parameters.
7. **Tests prove behaviour.** Test first (`test:` commit red, `feat:` commit green). Use
   `pytest.mark.xfail(strict=True, raises=...)` for the red step. Property-based tests
   (Hypothesis) for every invariant and round trip, written as module-level functions
   (mutation testing cannot run them as methods); full-value assertions, including
   complete error messages. README examples run as doctests.
8. **Docstrings** open with a one-line summary; every public function and named method
   has an `Example:` section that runs as a doctest.
9. **Commits** follow Conventional Commits, are atomic, explain *why* in the body and
   pass `make gate`. Only content that could be public today goes into history.

See `CODE_REVIEW.md` for the review checklist.
