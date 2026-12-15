# Append Multiline String

[Open the diagram](append_multiline.frog)

With initial_string = "prefix:", value = "a\r\nb\u0000c\n", line_index = 2, Run displays result = "prefix:".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-initial_string `` (`` string ``) = `` "prefix:" ``
- `` input-value `` (`` string ``) = `` "a\r\nb\u0000c\n" ``
- `` input-line_index `` (`` i32 ``) = `` 2 ``

## What to check

- `` result `` (`` string ``) = `` "prefix:" ``  
  Exact match

## Reference

- Example `` string.append_multiline.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.append_multiline ``
