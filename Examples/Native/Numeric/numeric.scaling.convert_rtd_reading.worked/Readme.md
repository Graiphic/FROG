# Convert RTD Reading

[Open the diagram](convert_rtd_reading.frog)

With voltage = 0.1, Ro = 100, Iex = 0.001, A = 0.0039083, B = -5.775e-07, Run displays temperature = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-voltage `` (`` f64 ``) = `` 0.1 ``
- `` input-Ro `` (`` f64 ``) = `` 100 ``
- `` input-Iex `` (`` f64 ``) = `` 0.001 ``
- `` input-A `` (`` f64 ``) = `` 0.0039083 ``
- `` input-B `` (`` f64 ``) = `` -5.775e-07 ``

## What to check

- `` temperature `` (`` f64 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` numeric.scaling.convert_rtd_reading.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.scaling.convert_rtd_reading ``
