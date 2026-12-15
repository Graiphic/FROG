# Generate Error Report

[Open the diagram](generate_report.frog)

Generate a readable report for an incoming cluster without an error. The string indicator displays Success.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-include_divider_line `` (`` bool ``) = `` false ``

## What to check

- `` error_report `` (`` string ``) = `` "Success" ``  
  Exact match

## Reference

- Example `` error.generate_report.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.generate_report ``
