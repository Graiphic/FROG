# Edit only — Close a document reference

[Open the diagram](fermer-une-reference-de-document.frog)

Trace the document reference to the close operation and follow the error wire.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` application_control.close_reference.worked ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` application_control.close_reference ``, `` application_control.reference ``
