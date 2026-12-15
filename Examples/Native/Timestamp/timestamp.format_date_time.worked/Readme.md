# Format Date/Time String

[Open the diagram](format_date_time.frog)

Format a fixed time of 90,061 seconds from the FROG Timestamp epoch (January 1, 1904). UTC formatting gives 1904-01-02 01:01:01 on every computer without reading the clock.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-time_format_string `` (`` string ``) = `` "%Y-%m-%d %H:%M:%S" ``
- `` input-time_stamp `` (`` f64 ``) = `` 90061 ``
- `` input-utc_format `` (`` bool ``) = `` true ``

## What to check

- `` date_time_string `` (`` string ``) = `` "1904-01-02 01:01:01" ``  
  Exact match

## Reference

- Example `` timestamp.format_date_time.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` timestamp.format_date_time ``
