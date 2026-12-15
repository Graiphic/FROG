# Convert Thermocouple Reading

[Open the diagram](convert_thermocouple_reading.frog)

Convert 0.001 V from a type B thermocouple using the independent calibration vector.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-voltage `` (`` f64 ``) = `` 0.001 ``
- `` input-thermocouple_type `` (`` i32 ``) = `` 0 ``

## What to check

- `` temperature `` (`` f64 ``) = `` 449.557675 ``  
  Absolute tolerance 1e-11, relative tolerance 1e-11

## Reference

- Example `` numeric.scaling.convert_thermocouple_reading.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.scaling.convert_thermocouple_reading ``
