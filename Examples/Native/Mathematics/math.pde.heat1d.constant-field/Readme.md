# Heat 1D — solve and render a constant temperature field

[Open the diagram](main.frog)

Sample x and t from 0 to 1 at three points each. With zero source and temperature 2 at both boundaries and at t=0, the solver and renderer both return a 3 by 3 Array filled with 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` source `` (`` f64 ``) = `` {"shape":[3,3],"values":["0","0","0","0","0","0","0","0","0"]} ``
- `` left-side `` (`` i32 ``) = `` 0 ``
- `` left-data `` (`` f64 ``) = `` {"shape":[3],"values":["2","2","2"]} ``
- `` right-side `` (`` i32 ``) = `` 1 ``
- `` right-data `` (`` f64 ``) = `` {"shape":[3],"values":["2","2","2"]} ``
- `` initial-data `` (`` f64 ``) = `` {"shape":[3],"values":["2","2","2"]} ``

## What to check

- `` temperature `` (`` array<f64,rank=2> ``) = `` {"shape":[3,3],"elements":[2,2,2,2,2,2,2,2,2]} ``  
  Exact match
- `` rendered-temperature `` (`` array<f64,rank=2> ``) = `` {"shape":[3,3],"elements":[2,2,2,2,2,2,2,2,2]} ``  
  Exact match

## Reference

- Example `` math.pde.heat1d.constant-field ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.pde.solve.heat1d ``, `` math.pde.define_equation.heat1d.numeric ``, `` math.pde.define_domain.heat1d ``, `` math.pde.define_boundary.heat1d.numeric ``, `` math.pde.define_initial.heat1d.numeric ``, `` math.pde.render.heat1d ``
