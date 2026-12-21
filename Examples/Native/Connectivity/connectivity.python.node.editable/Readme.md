# Call a Python function

[Open the diagram](node.frog)

Trace the session through the call with input 21 and the closing node.

## Try it

Requires an explicitly registered Python worker and a trusted manifest for exercice.py. Use double_value(x) returning 2*x for I32. Expect 42 for 21. Close the session after the call.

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
