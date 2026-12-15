# Compute the potential on a square plate

[Open the diagram](potentiel-plaque-carree.frog)

Inspect the center of the 3 × 3 grid between boundaries at 0 and 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-k `` (`` f64 ``) = `` 1 ``
- `` input-a `` (`` f64 ``) = `` 0 ``
- `` input-source `` (`` f64 ``) = `` {"shape":[3,3],"values":["0","0","0","0","0","0","0","0","0"]} ``
- `` input-side-left `` (`` i32 ``) = `` 0 ``
- `` input-border-left `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","0"]} ``
- `` input-side-right `` (`` i32 ``) = `` 1 ``
- `` input-border-right `` (`` f64 ``) = `` {"shape":[3],"values":["2","2","2"]} ``
- `` input-side-bottom `` (`` i32 ``) = `` 2 ``
- `` input-border-bottom `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","2"]} ``
- `` input-side-top `` (`` i32 ``) = `` 3 ``

## What to check

- `` Grid values `` [`` pde_plot ``] (`` array<f64,rank=2> ``) = `` {"elements":[0,1,2,0,1,2,0,1,2],"shape":[3,3]} ``  
  Exact match
- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` math.pde.define_equation.helmholtz2d.numeric.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.pde.define_equation.helmholtz2d.numeric ``, `` math.pde.define_domain.helmholtz2d.rectangle ``, `` math.pde.define_boundary.helmholtz2d.rectangle.numeric ``, `` math.pde.solve.helmholtz2d.rectangle ``, `` math.pde.render.helmholtz2d.rectangle ``
