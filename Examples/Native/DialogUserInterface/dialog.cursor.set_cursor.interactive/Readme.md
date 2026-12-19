# Choose a pointer

[Open the diagram](Choose%20a%20pointer.frog)

Each Value Change sends the selected Cursor to Set Cursor. This FROG targets the running panel. Leaving the target unwired selects the same panel.

## Try it

Run and choose Hand, then Crosshair. Move the pointer outside the panel and back. Check that the selected shape returns and error out stays clear. Select Automatic to release the pointer, then press Stop.

## Saved controls and constants

- `` Cursor `` (`` enum_item_id ``) = `` {"value.selected_value":0} ``
- `` Stop `` (`` bool ``) = `` false ``

## What to check

The wait ends when you press Stop. No further work should remain active.

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` dialog.cursor.set_cursor.interactive ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends editor only
- Palette `` dialog.cursor.set_cursor ``
