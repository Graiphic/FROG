# Prepare three independent participants

[Open the diagram](main.frog)

Each branch increments its initial value until it reaches −1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` create-size `` (`` i32 ``) = `` 3 ``
- `` prepare-0-value `` (`` i32 ``) = `` -2 ``
- `` prepare-1-value `` (`` i32 ``) = `` -3 ``
- `` prepare-2-value `` (`` i32 ``) = `` -4 ``

## What to check

- `` prepared_0 `` (`` i32 ``) = `` -1 ``  
  Exact match
- `` passed_0 `` (`` bool ``) = `` false ``  
  Exact match
- `` prepared_1 `` (`` i32 ``) = `` -1 ``  
  Exact match
- `` passed_1 `` (`` bool ``) = `` false ``  
  Exact match
- `` prepared_2 `` (`` i32 ``) = `` -1 ``  
  Exact match
- `` passed_2 `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` sync.rendezvous.three_participants ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.rendezvous.wait ``, `` synchronization.rendezvous.create ``, `` synchronization.rendezvous.destroy ``
