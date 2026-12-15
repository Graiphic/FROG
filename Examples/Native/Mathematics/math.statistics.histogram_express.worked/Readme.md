# Histogram (Express)

[Open the diagram](histogram_express.frog)

Use two fixed histogram bins and reset the express histogram for this observation. Inspect the centers and their counts.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-signal `` (`` f64 ``) = `` {"shape":[5],"values":["-3","-1","0","1","3"]} ``
- `` input-intervals `` (`` i32 ``) = `` 2 ``
- `` input-minimum `` (`` f64 ``) = `` -3 ``
- `` input-maximum `` (`` f64 ``) = `` 3 ``
- `` input-auto_range `` (`` bool ``) = `` false ``
- `` input-enable `` (`` bool ``) = `` true ``
- `` input-reset `` (`` bool ``) = `` true ``
- `` input-cumulative `` (`` bool ``) = `` false ``
- `` input-normalization `` (`` u16 ``) = `` 0 ``

## What to check

- `` histogram `` (`` cluster<"x":array<f64>,"y":array<f64>> ``) = `` {"x":[-1.5,1.5],"y":[2.0,2.0]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.statistics.histogram_express.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.histogram_express ``
