# Get File Extension

[Open the diagram](get_file_extension.frog)

With file = "notes.TXT", error_in = {"status": false, "code": 0, "source": ""}, Run displays lowercase_extension = "txt", unmodified_extension = "TXT", error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-file `` (`` path ``) = `` "notes.TXT" ``

## What to check

- `` lowercase_extension `` (`` string ``) = `` "txt" ``  
  Exact match
- `` unmodified_extension `` (`` string ``) = `` "TXT" ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` path.get_file_extension.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` path.get_file_extension ``
