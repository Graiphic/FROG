# Register, send and flush a user event

[Open the diagram](main.frog)

Register before sending. Flush removes one event before cleanup.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` prototype `` (`` string ``) = `` "type witness, not an emitted event" ``
- `` message `` (`` string ``) = `` "one actual event" ``

## What to check

- `` discarded `` (`` u32 ``) = `` 1 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` events.user_event.register_generate_flush_cleanup ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` dialog.events.create_user_event ``, `` dialog.events.register_for_events ``, `` dialog.events.generate_user_event ``, `` dialog.events.flush_event_queue ``, `` dialog.events.unregister_for_events ``, `` dialog.events.destroy_user_event ``
