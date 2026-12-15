# Edit only — Format a date and time

[Open the diagram](formater-une-date-et-son-heure.frog)

Inspect both strings and the locale settings used to format the fixed instant.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` input-date_format `` (`` u16 ``) = `` 0 ``
- `` input-want_seconds `` (`` bool ``) = `` true ``
- `` input-number `` (`` f64 ``) = `` 86400 ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` timestamp.get_date_time_string.worked ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` timestamp.get_date_time_string ``, `` timestamp.to_timestamp ``
