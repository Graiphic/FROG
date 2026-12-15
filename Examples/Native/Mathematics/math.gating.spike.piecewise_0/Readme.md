# Spike — piecewise 0

[Open the diagram](main.frog)

Returns 1 for 0≤x<1 and 0 elsewhere. A nonperiodic unit rectangular pulse.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -0.5 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 0 ``  
  Matching ieee bits

## Reference

- Example `` math.gating.spike.piecewise_0 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.gating.spike ``
