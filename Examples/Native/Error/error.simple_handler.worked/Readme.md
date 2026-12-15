# Read the error handler message

[Open the diagram](read-error-message.frog)

Leave error in clear. Check that the message reads "No Error".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``

## What to check

- `` Message `` [`` description ``] (`` string ``) = `` "No Error" ``  
  Exact match

## Reference

- Example `` error.simple_handler.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.simple_handler ``
