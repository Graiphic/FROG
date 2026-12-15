# Add — arrays same shape

[Open the diagram](main.frog)

After conversion to the result type, add the inputs in their wired order.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` input-a `` (`` frog.array<i32,rank=1> ``) = `` [1,2,3] ``
- `` input-b `` (`` frog.array<i32,rank=1> ``) = `` [10,20,30] ``

## What to check

- `` output-result `` (`` array<i32> ``) = `` [11, 22, 33] ``  
  Exact match

## Reference

- Example `` numeric.add.arrays_same_shape ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` numeric.add ``
