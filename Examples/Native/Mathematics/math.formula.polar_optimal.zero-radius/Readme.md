# Adaptive polar sampling preserves parameter occurrences

[Open the diagram](main.frog)

Zero radius gives three coincident coordinate pairs. At angles 0,1,2, cos(2) is negative, so +0*cos(2) is IEEE -0. The independent x oracle preserves that sign. Distinct parameter occurrences are retained. The output must not deduplicate them merely because their coordinates agree.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "0" ``
- `` input-start `` (`` f64 ``) = `` 0 ``
- `` input-end `` (`` f64 ``) = `` 2 ``
- `` input-points `` (`` u32 ``) = `` 3 ``
- `` input-epsilon `` (`` f64 ``) = `` 0.001 ``

## What to check

- `` output-x_values `` (`` array<f64> ``) = `` [0,0,-0] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64> ``) = `` [0,0,0] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.polar_optimal.zero-radius ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.polar_optimal ``
