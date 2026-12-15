# 2D ANOVA

[Open the diagram](anova_2d.frog)

With x = [6.5, 8.5, 9.5, ...] (8 elements), observations_per_cell = 2, index_a = [0, 0, 0, ...] (8 elements), index_b = [0, 0, 1, ...] (8 elements), levels_a = 2, levels_b = 2, Run displays sig_a = 0.1161165235168156, sig_b = 0.01613008990009255.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[8],"values":["6.5","8.5","9.5","11.5","7.5","9.5","12.5","14.5"]} ``
- `` input-observations_per_cell `` (`` i32 ``) = `` 2 ``
- `` input-index_a `` (`` i32 ``) = `` {"shape":[8],"values":["0","0","0","0","1","1","1","1"]} ``
- `` input-index_b `` (`` i32 ``) = `` {"shape":[8],"values":["0","0","1","1","0","0","1","1"]} ``
- `` input-levels_a `` (`` i32 ``) = `` 2 ``
- `` input-levels_b `` (`` i32 ``) = `` 2 ``

## What to check

- `` sig_a `` (`` f64 ``) = `` 0.1161165235168156 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` sig_b `` (`` f64 ``) = `` 0.01613008990009255 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.anova.anova_2d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.anova.anova_2d ``
