# Convert Thermistor Reading

[Open the diagram](convert_thermistor_reading.frog)

Convert a calibrated sensor voltage using the displayed excitation and calibration parameters. Compare the output to the independent decimal calibration reference.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-voltage `` (`` f64 ``) = `` 1.25 ``
- `` input-excitation_current `` (`` f64 ``) = `` 0.0001 ``
- `` input-R1 `` (`` f64 ``) = `` 5000.0 ``
- `` input-voltage_reference `` (`` f64 ``) = `` 2.5 ``
- `` input-temperature_units `` (`` i32 ``) = `` 0 ``
- `` input-type_of_excitation `` (`` i32 ``) = `` 0 ``

## What to check

- `` temperature `` (`` f64 ``) = `` 25.000013141324917 ``  
  Absolute tolerance 1e-11, relative tolerance 1e-11

## Reference

- Example `` numeric.scaling.convert_thermistor_reading.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.scaling.convert_thermistor_reading ``
