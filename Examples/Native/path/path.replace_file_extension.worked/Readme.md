# Replace File Extension

[Open the diagram](replace_file_extension.frog)

With value = "Report.TxT", new_extension = ".csv", Run displays result = "Report.csv", previous_extension = "TxT".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "Report.TxT" ``
- `` input-new_extension `` (`` string ``) = `` ".csv" ``

## What to check

- `` result `` (`` string ``) = `` "Report.csv" ``  
  Exact match
- `` previous_extension `` (`` string ``) = `` "TxT" ``  
  Exact match

## Reference

- Example `` path.replace_file_extension.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` path.replace_file_extension ``
