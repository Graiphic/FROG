# Add — scalar array

[Open the diagram](main.frog)

After conversion to the result type, add the inputs in their wired order.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` input-a `` (`` i32 ``) = `` 10 ``
- `` input-b `` (`` frog.array<i32,rank=1> ``) = `` [1,2,3] ``

## What to check

- `` output-result `` (`` array<i32> ``) = `` [11, 12, 13] ``  
  Exact match

## Reference

- Example `` numeric.add.scalar_array ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` numeric.add ``
