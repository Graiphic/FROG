# Add — left fold f32

[Open the diagram](main.frog)

After conversion to the result type, add the inputs in their wired order.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` input-a `` (`` f32 ``) = `` 16777216.0 ``
- `` input-b `` (`` f32 ``) = `` 1 ``
- `` input-input_3 `` (`` f32 ``) = `` -16777216.0 ``

## What to check

- `` output-result `` (`` f32 ``) = `` 0 ``  
  Matching ieee bits

## Reference

- Example `` numeric.add.left_fold_f32 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` numeric.add ``
