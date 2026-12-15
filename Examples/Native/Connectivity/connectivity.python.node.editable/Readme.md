# Edit only — Call a Python function

[Open the diagram](node.frog)

Trace the session through the call with input 21 and the closing node.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` node-module_path `` (`` path ``) = `` "exercice.py" ``
- `` node-function_name `` (`` string ``) = `` "double_value" ``
- `` node-parameter_1 `` (`` i32 ``) = `` 21 ``
- `` node-return_type `` (`` i32 ``) = `` 0 ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.python.node.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.python.node ``, `` connectivity.python.open_session ``, `` connectivity.python.close_session ``
