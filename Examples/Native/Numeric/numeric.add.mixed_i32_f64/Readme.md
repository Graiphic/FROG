# Add — mixed i32 f64 — mixed i32 f64

[Open the diagram](main.frog)

After conversion to the result type, add the inputs in their wired order.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` input-a `` (`` i32 ``) = `` 2 ``
- `` input-b `` (`` f64 ``) = `` 0.5 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 2.5 ``  
  Matching ieee bits

## Reference

- Example `` numeric.add.mixed_i32_f64 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` numeric.add ``
