# Convert a timestamp to UTC

[Open the diagram](to_date_time.frog)

Find the date and fractional second for 31 December 2001 at 00:00:00.500 UTC.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-time_stamp `` (`` f64 ``) = `` 3092601600.5 ``
- `` input-to_utc `` (`` bool ``) = `` true ``

## What to check

- `` date_time_rec `` (`` cluster<"fractional_second":f64,"second":i32,"minute":i32,"hour":i32,"day_of_month":i32,"month":i32,"year":i32,"day_of_week":i32,"day_of_year":i32,"dst":i32> ``) = `` {"day_of_month":31,"day_of_week":2,"day_of_year":365,"dst":0,"fractional_second":0.5,"hour":0,"minute":0,"month":12,"second":0,"year":2001} ``  
  Exact match

## Reference

- Example `` timestamp.to_date_time.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` timestamp.to_date_time ``
