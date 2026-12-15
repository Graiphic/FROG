# Convert Strain Gauge Reading

[Open the diagram](convert_strain_gauge_reading.frog)

Convert a calibrated sensor voltage using the displayed excitation and calibration parameters. Compare the output to the independent decimal calibration reference.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-voltage `` (`` f64 ``) = `` -0.0006360956436292171 ``
- `` input-Rg `` (`` f64 ``) = `` 120.0 ``
- `` input-GF `` (`` f64 ``) = `` 2.0 ``
- `` input-v `` (`` f64 ``) = `` 0.3 ``
- `` input-Vex `` (`` f64 ``) = `` 3.33 ``
- `` input-Vinit `` (`` f64 ``) = `` 0.001 ``
- `` input-Rl `` (`` f64 ``) = `` 2.0 ``
- `` input-bridge_configuration `` (`` i32 ``) = `` 0 ``

## What to check

- `` strain `` (`` f64 ``) = `` 0.001 ``  
  Absolute tolerance 1e-11, relative tolerance 1e-11

## Reference

- Example `` numeric.scaling.convert_strain_gauge_reading.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.scaling.convert_strain_gauge_reading ``
