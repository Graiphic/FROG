# Continuous PDF

[Open the diagram](continuous_pdf.frog)

With a = 2, b = 3, x = 0.5, Run displays error = 0, pdf = 1.5.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` 2 ``
- `` input-b `` (`` f64 ``) = `` 3 ``
- `` input-x `` (`` f64 ``) = `` 0.5 ``

## What to check

- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` pdf `` (`` f64 ``) = `` 1.5 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.probability.continuous_pdf.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.continuous_pdf ``
