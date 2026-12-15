# Euler Angles To Direction Cosines

[Open the diagram](euler_to_direction.frog)

Convert three zero Euler angles to the identity direction-cosine matrix.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-rotation_order `` (`` u16 ``) = `` 0 ``

## What to check

- `` direction_cosines `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,0,1,0,0,0,1],"shape":[3,3]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.geometry.euler_to_direction.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.euler_to_direction ``
