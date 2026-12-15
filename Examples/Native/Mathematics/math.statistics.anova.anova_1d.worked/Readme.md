# 1D ANOVA

[Open the diagram](anova_1d.frog)

With x = [1, 2, 3, ...] (9 elements), index_a = [0, 0, 0, ...] (9 elements), levels_a = 3, Run displays f = 27.0, sig_a = 0.001.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[9],"values":["1","2","3","4","5","6","7","8","9"]} ``
- `` input-index_a `` (`` i32 ``) = `` {"shape":[9],"values":["0","0","0","1","1","1","2","2","2"]} ``
- `` input-levels_a `` (`` i32 ``) = `` 3 ``

## What to check

- `` f `` (`` f64 ``) = `` 27.0 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` sig_a `` (`` f64 ``) = `` 0.001 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.anova.anova_1d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.anova.anova_1d ``
