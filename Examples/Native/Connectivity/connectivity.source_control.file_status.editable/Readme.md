# Check file status

[Open the diagram](file_status.frog)

Locate the status output and the project reference used to request it.

## Try it

Use a disposable local version store and its work folder with permission for exercice.frog. Changes can modify the reserved file and local history. Check the status message and final error. Open Project and Close Project delimit the session.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` files `` (`` path ``) = `` {"shape":[1],"values":["exercice.frog"]} ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.source_control.file_status.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.source_control.file_status ``, `` connectivity.source_control.open_project ``, `` connectivity.source_control.close_project ``
