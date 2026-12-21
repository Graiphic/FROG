# Inspect file properties

[Open the diagram](file_properties.frog)

Identify the project file whose properties the node requests.

## Try it

Use a disposable local version store and its work folder with permission for exercice.frog. Changes can modify the reserved file and local history. Check the status message and final error. Open Project and Close Project delimit the session.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` file_properties-file_path `` (`` path ``) = `` "exercice.frog" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.source_control.file_properties.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.source_control.file_properties ``, `` connectivity.source_control.open_project ``, `` connectivity.source_control.close_project ``
