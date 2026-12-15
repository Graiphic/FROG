# CSV — write and read a spreadsheet

[Open the diagram](spreadsheet.frog)

Write two rows to a new CSV file, read them back and compare the four measurements.

## Try it

Use absolute paths and disposable data in a writable practice folder. Check the file and error output with the simulation runner. Studio cannot run Close File in this diagram.

## Saved controls and constants

- `` Base filename `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` samples `` (`` f64 ``) = `` {"shape":[2,2],"values":["1.25","2.5","3.75","4"]} ``
- `` separator `` (`` string ``) = `` ";" ``
- `` no-confirmation `` (`` bool ``) = `` false ``

## What to check

- `` readings `` (`` array<f64,rank=2> ``) = `` {"shape":[2,2],"elements":[1.25,2.5,3.75,4]} ``  
  Exact match
- `` error-out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.csv.write-read ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.spreadsheet_write ``, `` file.spreadsheet_read ``, `` file.create_incrementing ``, `` file.close ``, `` file.delete ``
