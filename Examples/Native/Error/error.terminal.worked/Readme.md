# Pass an error cluster

[Open the diagram](error-in-en-face-avant.frog)

Compare the status, code and source on the two sides of the connection.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``

## What to check

- `` Value `` [`` value ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` error.terminal.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.terminal ``
