# Test vectors for usir

`usir.json` lists cases with usir's answer to each, for anyone who writes usir again, in
another language or for a device, to check that their version answers the same.

## The file

```json
{"name": "wall without noise", "why": "The wall 23.5 m away from the README, on waves of 3, 5 and 7 m.", "waves": [3, 5, 7], "ends": ["5/2", "7/2", "5/2"], "noise": "0", "result": {"distance": "47/2"}}
```

Each case has:

- `name` and `why`: what the case is and what it shows.
- `waves`: the wavelengths, as integers, in order.
- `ends` or `phases`: one number per wave, in wave order. Ends are in the unit of the
  wavelengths; phases are in degrees, from -180 up to and including 360.
- `noise`: how far any end may be off, in the unit of the wavelengths.
- `result`: either `{"distance": d}`, the distance `locate` or `locate_phases` gives, or
  `{"refused": kind}`, where `kind` is one of
  - `invalid_waves`: the wavelengths cannot measure together (fewer than two, not
    positive, repeated, or counts of the common unit that share a factor);
  - `invalid_measurement`: the ends, phases or noise do not fit the waves (a wrong count,
    out of range, or a negative noise);
  - `no_guarantee`: the noise is not below the noise limit, or the ends disagree by more
    than the noise allows.

Every number other than a wavelength is an exact rational in a string, an integer such as
`"23"` or a fraction in lowest terms such as `"47/2"`, so nothing is rounded on the way
in. A distance matches only if it is exactly the same rational.

The first 36 cases are chosen by hand: the wall from the README, the edges of the noise
limit, wrapping at the reach, phases written both ways, and every kind of refusal. The 300
after them are random, from a fixed seed, with every end off by at most the noise and the
noise below the limit; two thirds of the errors sit at the edges of the noise.

## Writing it again

The file is written by `generate.py`, and a test checks that it is exactly what the
script writes. After a change to the cases, or to what usir answers, write it again from
a clone of the repository:

```sh
make vectors
```

The script checks every answer before it writes it: a chosen case against the answer
written for it by hand, a random one against the guarantee, that the distance is within
the noise of the true one.
