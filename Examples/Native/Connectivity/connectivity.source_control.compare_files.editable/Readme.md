# Compare file revisions

[Open the diagram](compare_files.frog)

Locate the two file versions and the comparison output.

## Try it

Use a disposable local version store and its work folder with permission for exercice.frog. Changes can modify the reserved file and local history. Check the status message and final error. Open Project and Close Project delimit the session.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` compare_files-file_path `` (`` path ``) = `` "exercice.frog" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.source_control.compare_files.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.source_control.compare_files ``, `` connectivity.source_control.open_project ``, `` connectivity.source_control.close_project ``
