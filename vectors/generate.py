"""Write vectors/usir.json: cases with exact numbers and usir's answer to each.

The cases are for anyone who writes usir again, in another language or for a device, to
check that their version answers as usir does. Cases chosen by hand come first, each
saying what it shows; random ones follow, from a fixed seed. Every answer is checked
before it is written: a chosen case against the answer written by hand below, a random
one against the guarantee itself, so the file cannot record a mistake of usir as truth.

Run it from a clone of the repository to write the file again:

    uv run python vectors/generate.py
"""

from __future__ import annotations

import json
import random
from fractions import Fraction
from math import gcd
from pathlib import Path
from typing import Any

from usir import InvalidMeasurementError, InvalidWavesError, NoGuaranteeError, Waves

FILE = Path(__file__).with_name("usir.json")

SEED = 2026
RANDOM_CASES = 300
"""How many random cases follow the chosen ones; the seed makes them the same every run."""

ABOUT = {
    "about": (
        "Test vectors for usir (https://github.com/MartaBBRM/usir): waves, ends or phases "
        "and noise, with usir's answer to each. See vectors/README.md."
    ),
    "numbers": (
        "Wavelengths are integers. Every other number is an exact rational in a string: "
        "an integer such as '23' or a fraction in lowest terms such as '47/2'."
    ),
    "results": (
        "Either {'distance': d}, the exact distance locate gives, or {'refused': kind}, "
        "where kind is invalid_waves, invalid_measurement or no_guarantee."
    ),
}

KINDS: dict[type[Exception], str] = {
    InvalidWavesError: "invalid_waves",
    InvalidMeasurementError: "invalid_measurement",
    NoGuaranteeError: "no_guarantee",
}

FULL_TURN = 360
HALF_TURN = 180
"""Degrees in a full turn and in half of one."""

Case = dict[str, Any]


def chosen(  # noqa: PLR0913  # one keyword per field of a case, as the file writes it
    name: str,
    why: str,
    waves: list[int],
    *,
    ends: list[str] | None = None,
    phases: list[str] | None = None,
    noise: str,
    answer: str,
) -> Case:
    """Make a case chosen by hand; *answer* is a distance, or the kind of refusal."""
    given = {"phases": phases} if phases is not None else {"ends": ends}
    result = {"refused": answer} if answer in KINDS.values() else {"distance": answer}
    return {"name": name, "why": why, "waves": waves, **given, "noise": noise, "result": result}


CHOSEN = [
    chosen(
        "wall without noise",
        "The wall 23.5 m away from the README, on waves of 3, 5 and 7 m.",
        [3, 5, 7],
        ends=["5/2", "7/2", "5/2"],
        noise="0",
        answer="47/2",
    ),
    chosen(
        "wall read a tenth off",
        "Each end off by 0.1 m: the answer is the mean of the distances the waves give.",
        [3, 5, 7],
        ends=["13/5", "17/5", "12/5"],
        noise="1/10",
        answer="352/15",
    ),
    chosen(
        "waves disagree by exactly twice the noise",
        "23.6 and 23.4 m from two waves are still within 0.1 m of one distance.",
        [3, 5, 7],
        ends=["13/5", "17/5", "5/2"],
        noise="1/10",
        answer="47/2",
    ),
    chosen(
        "waves disagree by more than twice the noise",
        "The waves give 2, 2.4 and 2 m, which cannot all be within 0.1 m of one distance.",
        [3, 5, 7],
        ends=["2", "12/5", "2"],
        noise="1/10",
        answer="no_guarantee",
    ),
    chosen(
        "ends that fit no distance",
        "Without noise every wave must give the same distance; these do not.",
        [3, 5, 7],
        ends=["0", "1/2", "0"],
        noise="0",
        answer="no_guarantee",
    ),
    chosen(
        "noise just below the limit",
        "The noise limit is a quarter of the common unit; just below it is accepted.",
        [3, 5, 7],
        ends=["0", "0", "0"],
        noise="249999999/1000000000",
        answer="0",
    ),
    chosen(
        "noise at the limit",
        "Noise at the limit carries no guarantee: the limit itself is refused.",
        [3, 5, 7],
        ends=["1", "2", "3"],
        noise="1/4",
        answer="no_guarantee",
    ),
    chosen(
        "noise above the limit",
        "The unlucky ends of the README: 0.6 m of noise is far above the limit of 0.25 m.",
        [3, 5, 7],
        ends=["2", "12/5", "2"],
        noise="3/5",
        answer="no_guarantee",
    ),
    chosen(
        "distance of zero",
        "Every wave at the start of its cycle.",
        [3, 5, 7],
        ends=["0", "0", "0"],
        noise="0",
        answer="0",
    ),
    chosen(
        "just above zero wraps below the reach",
        "0.02 m read 0.05 m short on every wave: the answer wraps to just below the reach.",
        [3, 5, 7],
        ends=["297/100", "497/100", "697/100"],
        noise="1/20",
        answer="10497/100",
    ),
    chosen(
        "waves split across the reach above zero",
        "0.02 m read 0.05 m short, 0.05 m long and right: the waves give 104.97, 105.07 "
        "and 105.02 m, which are averaged before wrapping, so the answer is 0.02 m.",
        [3, 5, 7],
        ends=["297/100", "7/100", "1/50"],
        noise="1/20",
        answer="1/50",
    ),
    chosen(
        "waves split across the reach below it",
        "104.98 m read 0.05 m short, 0.05 m long and right: the waves give 104.93, 105.03 "
        "and 104.98 m, which are averaged before wrapping, so the answer is 104.98 m.",
        [3, 5, 7],
        ends=["293/100", "3/100", "349/50"],
        noise="1/20",
        answer="5249/50",
    ),
    chosen(
        "waves in any order",
        "The order of the waves does not change the distance; ends follow their waves.",
        [7, 3, 5],
        ends=["5/2", "5/2", "7/2"],
        noise="0",
        answer="47/2",
    ),
    chosen(
        "wave of a single unit",
        "A wave as long as the common unit is allowed, though it adds no reach.",
        [2, 6],
        ends=["1", "5"],
        noise="0",
        answer="5",
    ),
    chosen(
        "two waves",
        "Two waves are enough: 34.5 m on 5 and 7 m, each end 0.1 m off, in opposite directions.",
        [5, 7],
        ends=["23/5", "32/5"],
        noise="1/5",
        answer="69/2",
    ),
    chosen(
        "larger common unit",
        "Waves of 6 and 10 m share a unit of 2 m, so 0.4 m of noise is within the limit.",
        [6, 10],
        ends=["59/10", "31/10"],
        noise="2/5",
        answer="47/2",
    ),
    chosen(
        "the common unit the advice asks for",
        "Waves of 4, 6 and 10 m share a unit of 2 m, more than 4 times 0.3 m of noise.",
        [4, 6, 10],
        ends=["19/5", "26/5", "7/2"],
        noise="3/10",
        answer="47/2",
    ),
    chosen(
        "large waves just below the limit",
        "Waves of 300, 500 and 700 mm share 100 mm, so the limit is 25 mm.",
        [300, 500, 700],
        ends=["250", "350", "250"],
        noise="24",
        answer="2350",
    ),
    chosen(
        "large waves at the limit",
        "The same waves with 25 mm of noise: at the limit, refused.",
        [300, 500, 700],
        ends=["250", "350", "250"],
        noise="25",
        answer="no_guarantee",
    ),
    chosen(
        "needs more than 64 bits: a far distance",
        "Waves near 2**31 reach past 2**92: the distance 2**70 + 1/2 and the reach do not "
        "fit in 64-bit integers, so a port needs big integers or must refuse such waves.",
        [2147483647, 2147483629, 2147483587],
        ends=["513/2", "184833/2", "1905153/2"],
        noise="0",
        answer="2361183241434822606849/2",
    ),
    chosen(
        "needs more than 64 bits: noise on a far distance",
        "The same waves at 2**80 + 1/3, two ends 1/7 off in opposite directions: the mean "
        "is the true distance again, and wider than 64 bits.",
        [2147483647, 2147483629, 2147483587],
        ends=["5505034/21", "1987313668/21", "2926313473/3"],
        noise="1/7",
        answer="3626777458843887524118529/3",
    ),
    chosen(
        "too few ends",
        "One end per wave: two ends for three waves are refused.",
        [3, 5, 7],
        ends=["1", "2"],
        noise="0",
        answer="invalid_measurement",
    ),
    chosen(
        "too many ends",
        "One end per wave: three ends for two waves are refused.",
        [3, 5],
        ends=["1", "2", "3"],
        noise="0",
        answer="invalid_measurement",
    ),
    chosen(
        "end as long as its wave",
        "An end is at least 0 and less than its wavelength.",
        [3, 5, 7],
        ends=["1", "5", "2"],
        noise="0",
        answer="invalid_measurement",
    ),
    chosen(
        "negative end",
        "An end is at least 0.",
        [3, 5, 7],
        ends=["1", "2", "-1/2"],
        noise="0",
        answer="invalid_measurement",
    ),
    chosen(
        "negative noise",
        "Noise is at least 0.",
        [3, 5, 7],
        ends=["1", "2", "3"],
        noise="-1/10",
        answer="invalid_measurement",
    ),
    chosen(
        "wall in degrees",
        "The wall 23.5 m away as phases: each end as a part of a full turn of 360 degrees.",
        [3, 5, 7],
        phases=["300", "252", "900/7"],
        noise="0",
        answer="47/2",
    ),
    chosen(
        "phases rounded to a tenth of a degree",
        "128.57... degrees shown as 128.6; the noise stays in the unit of the wavelengths.",
        [3, 5, 7],
        phases=["300", "252", "643/5"],
        noise="1/5",
        answer="126901/5400",
    ),
    chosen(
        "phase written from -180",
        "Phases from -180 up to 180 degrees, as atan2 gives them: -60 is 300.",
        [3, 5, 7],
        phases=["-60", "252", "900/7"],
        noise="0",
        answer="47/2",
    ),
    chosen(
        "half a turn on every wave",
        "-180 degrees is half a turn: 1.5, 2.5 and 3.5 m into the waves, so 52.5 m.",
        [3, 5, 7],
        phases=["-180", "-180", "-180"],
        noise="0",
        answer="105/2",
    ),
    chosen(
        "a full turn is the same as none",
        "A device that rounds 359.97 degrees shows 360, which is taken as 0.",
        [3, 5, 7],
        phases=["360", "72", "360"],
        noise="0",
        answer="21",
    ),
    chosen(
        "phase above a full turn",
        "Phases above 360 degrees are refused as a likely mistake.",
        [3, 5, 7],
        phases=["10", "721/2", "20"],
        noise="0",
        answer="invalid_measurement",
    ),
    chosen(
        "phase below -180",
        "Phases below -180 degrees are refused as a likely mistake.",
        [3, 5, 7],
        phases=["10", "-361/2", "20"],
        noise="0",
        answer="invalid_measurement",
    ),
    chosen(
        "phases that disagree",
        "The 5 m wave read at 0 degrees instead of 252: noisier than stated.",
        [3, 5, 7],
        phases=["300", "0", "643/5"],
        noise="1/10",
        answer="no_guarantee",
    ),
    chosen(
        "ends refused before the noise",
        "Two faults at once: too few ends, and noise far above the limit. The ends are "
        "checked first, so the ends are what is refused.",
        [3, 5, 7],
        ends=["1", "2"],
        noise="1",
        answer="invalid_measurement",
    ),
    chosen(
        "no waves",
        "It takes at least two waves to measure.",
        [],
        ends=[],
        noise="0",
        answer="invalid_waves",
    ),
    chosen(
        "one wave",
        "One wave cannot tell how many whole cycles it made.",
        [3],
        ends=["1"],
        noise="0",
        answer="invalid_waves",
    ),
    chosen(
        "wave of zero",
        "A wavelength is positive.",
        [0, 5],
        ends=["0", "1"],
        noise="0",
        answer="invalid_waves",
    ),
    chosen(
        "negative wave",
        "A wavelength is positive.",
        [-3, 5],
        ends=["0", "1"],
        noise="0",
        answer="invalid_waves",
    ),
    chosen(
        "repeated wave",
        "A wave given twice adds no reach.",
        [3, 3, 5],
        ends=["1", "1", "2"],
        noise="0",
        answer="invalid_waves",
    ),
    chosen(
        "counts of the unit share a factor",
        "6, 10 and 15 share a unit of 1, but 6 and 10 units share 2: they line up too soon.",
        [6, 10, 15],
        ends=["1", "1", "1"],
        noise="0",
        answer="invalid_waves",
    ),
]


def answer(case: Case) -> dict[str, str]:
    """Return what usir answers to *case*, written as the file writes a result."""
    given = case["phases"] if "phases" in case else case["ends"]
    try:
        waves = Waves(*case["waves"])
        numbers = [Fraction(number) for number in given]
        noise = Fraction(case["noise"])
        if "phases" in case:
            distance = waves.locate_phases(numbers, noise=noise)
        else:
            distance = waves.locate(numbers, noise=noise)
    except (InvalidWavesError, InvalidMeasurementError, NoGuaranteeError) as error:
        return {"refused": KINDS[type(error)]}
    return {"distance": str(distance)}


def checked_chosen() -> list[Case]:
    """Return the chosen cases, each checked against the answer written for it by hand."""
    for case in CHOSEN:
        if answer(case) != case["result"]:
            msg = f"usir answers {answer(case)} to {case['name']!r}, not {case['result']}"
            raise AssertionError(msg)
    return CHOSEN


def below(rng: random.Random, count: int) -> int:
    """Draw a whole number from 0 up to, but not including, *count*.

    Only random() itself is promised to give the same numbers in every Python version, so
    every draw goes through it, and the file is the same whichever Python writes it.
    """
    return int(rng.random() * count)


def random_counts(rng: random.Random) -> list[int]:
    """Draw two to five distinct counts of a common unit, from 1 to 40, that share no factor."""
    while True:
        counts: list[int] = []
        wanted = 2 + below(rng, 4)
        while len(counts) < wanted:
            count = 1 + below(rng, 40)
            if count not in counts:
                counts.append(count)
        if all(gcd(a, b) == 1 for i, a in enumerate(counts) for b in counts[i + 1 :]):
            return counts


def edge_or_any(rng: random.Random) -> int:
    """Draw -100 or 100, each a third of the time, or else any whole number between them."""
    return (-100, 100, below(rng, 201) - 100)[below(rng, 3)]


def around_the_circle(first: Fraction, second: Fraction, reach: int) -> Fraction:
    """Tell how far apart two distances are when the reach wraps around to 0."""
    apart = (first - second) % reach
    return min(apart, reach - apart)


def random_case(rng: random.Random, number: int) -> Case:
    """Make a random case whose ends are each off by at most its noise, below the limit."""
    unit = 1 + below(rng, 60)
    waves = Waves(*(unit * count for count in random_counts(rng)))
    noise = waves.noise_limit * Fraction(below(rng, 1000), 1000)
    if rng.random() < 1 / 10:
        # Within the noise of 0, so that the waves may fall on both sides of the reach.
        truth = noise * Fraction(below(rng, 201) - 100, 100) % waves.reach
    else:
        truth = Fraction(below(rng, waves.reach * 100), 100)
    # Two thirds of the errors sit at the edges of the noise, the worst a reading can be.
    errors = [noise * Fraction(edge_or_any(rng), 100) for _ in waves.lengths]
    ends = [(truth + error) % length for error, length in zip(errors, waves.lengths, strict=True)]
    case: Case = {
        "name": f"random {number:03}",
        "why": f"Random, seed {SEED}.",
        "waves": list(waves.lengths),
    }
    if rng.random() < 1 / 4:
        turns = [end / length * FULL_TURN for end, length in zip(ends, waves.lengths, strict=True)]
        if rng.random() < 1 / 2:  # half of them written from -180 up to 180, as atan2 gives them
            turns = [turn - FULL_TURN if turn >= HALF_TURN else turn for turn in turns]
        case["phases"] = [str(turn) for turn in turns]
    else:
        case["ends"] = [str(end) for end in ends]
    case["noise"] = str(noise)
    result = answer(case)
    found = Fraction(result.get("distance", "-1"))
    if found < 0 or around_the_circle(found, truth, waves.reach) > noise:
        msg = f"usir answers {result} to {case['name']!r}, but the truth is {truth}"
        raise AssertionError(msg)
    case["result"] = result
    return case


def build() -> str:
    """Return the text of vectors/usir.json: the chosen cases, then the random ones."""
    rng = random.Random(SEED)  # noqa: S311  # repeatable test data, not secrets
    cases = [
        *checked_chosen(),
        *(random_case(rng, number) for number in range(1, RANDOM_CASES + 1)),
    ]
    head = "".join(f"  {json.dumps(key)}: {json.dumps(value)},\n" for key, value in ABOUT.items())
    body = ",\n".join(f"    {json.dumps(case)}" for case in cases)
    return f'{{\n{head}  "cases": [\n{body}\n  ]\n}}\n'


if __name__ == "__main__":
    FILE.write_text(build(), encoding="utf-8")
