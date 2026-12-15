# Direction Cosines To Euler Angles

[Open the diagram](direction_to_euler.frog)

Extract three zero Euler angles from the identity direction-cosine matrix with the displayed rotation order.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-direction_cosines `` (`` f64 ``) = `` {"shape":[3,3],"values":["1","0","0","0","1","0","0","0","1"]} ``
- `` input-rotation_order `` (`` u16 ``) = `` 0 ``

## What to check

- `` euler_angles `` (`` cluster<"phi":f64,"theta":f64,"psi":f64> ``) = `` {"phi":0,"psi":0,"theta":0} ``  
  Exact match

## Reference

- Example `` math.geometry.direction_to_euler.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.direction_to_euler ``
