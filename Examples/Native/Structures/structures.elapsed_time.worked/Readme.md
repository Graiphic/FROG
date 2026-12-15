# Reset an elapsed time check

[Open the diagram](examiner-la-remise-a-zero-du-chronometre.frog)

Reset the timer with a ten-second target. The target should still be pending.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-time_target `` (`` f64 ``) = `` 10 ``
- `` input-reset `` (`` bool ``) = `` true ``

## What to check

- `` Target met `` [`` time_has_elapsed ``] (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` structures.elapsed_time.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.elapsed_time ``
