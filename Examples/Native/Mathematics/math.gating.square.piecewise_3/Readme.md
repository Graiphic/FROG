# Square — piecewise 3

[Open the diagram](main.frog)

Returns a numeric 0/1 pulse of period 2: 1 on [2n,2n+1) and 0 elsewhere, also for negative x.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 2 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 1 ``  
  Matching ieee bits

## Reference

- Example `` math.gating.square.piecewise_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.gating.square ``
