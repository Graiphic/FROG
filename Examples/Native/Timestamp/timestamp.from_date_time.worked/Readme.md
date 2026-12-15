# Convert a UTC date to a timestamp

[Open the diagram](from_date_time.frog)

Use 1 January 1904 at 00:00:00.500 UTC to check fractional seconds.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-is_utc `` (`` bool ``) = `` true ``

## What to check

- `` time_stamp `` (`` timestamp ``) = `` {"fraction":"9223372036854775808","seconds":"0"} ``  
  Exact match

## Reference

- Example `` timestamp.from_date_time.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` timestamp.from_date_time ``
