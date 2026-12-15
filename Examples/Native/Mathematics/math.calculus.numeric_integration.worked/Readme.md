# Numeric Integration

[Open the diagram](numeric_integration.frog)

With input_array = [2, 2, 2], dt = 1, Run displays result = 4, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-input_array `` (`` f64 ``) = `` {"shape":[3],"values":["2","2","2"]} ``
- `` input-dt `` (`` f64 ``) = `` 1 ``

## What to check

- `` result `` (`` f64 ``) = `` 4 ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.calculus.numeric_integration.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.calculus.numeric_integration ``
