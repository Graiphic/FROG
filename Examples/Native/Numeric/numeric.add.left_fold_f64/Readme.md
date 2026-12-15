# Add — left fold f64

[Open the diagram](main.frog)

After conversion to the result type, add the inputs in their wired order.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` 1e+16 ``
- `` input-b `` (`` f64 ``) = `` -1e+16 ``
- `` input-input_3 `` (`` f64 ``) = `` 1 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 1 ``  
  Matching ieee bits

## Reference

- Example `` numeric.add.left_fold_f64 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
