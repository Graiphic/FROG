# 3D ANOVA

[Open the diagram](anova_3d.frog)

Analyse a balanced experiment with two levels per factor and two observations per cell. Read the eight-row ANOVA table.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[16],"values":["6.25","8.25","6.25","8.25","10.25","12.25","9.25","11.25","9.25","11.25","6.25","8.25","8.25","10.25","16.25","18.25"]} ``
- `` input-observations_per_cell `` (`` i32 ``) = `` 2 ``
- `` input-index_a `` (`` i32 ``) = `` {"shape":[16],"values":["0","0","0","0","0","0","0","0","1","1","1","1","1","1","1","1"]} ``
- `` input-index_b `` (`` i32 ``) = `` {"shape":[16],"values":["0","0","0","0","1","1","1","1","0","0","0","0","1","1","1","1"]} ``
- `` input-index_c `` (`` i32 ``) = `` {"shape":[16],"values":["0","0","1","1","0","0","1","1","0","0","1","1","0","0","1","1"]} ``

## What to check

- `` info `` (`` array<f64,rank=2> ``) = `` {"elements":[16.0,1,16.0,8.0,64.0,1,64.0,32.0,4.0,1,4.0,2.0,1.0,1,1.0,0.5,9.0,1,9.0,4.5,25.0,1,25.0,12.5,36.0,1,36.0,18.0,16.0,8,2.0,-1],"shape":[8,4]} ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.statistics.anova.anova_3d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.anova.anova_3d ``
