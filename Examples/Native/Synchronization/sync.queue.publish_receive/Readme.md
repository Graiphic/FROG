# Send a value through a queue

[Open the diagram](main.frog)

Enqueue 42, dequeue the oldest item and release the queue.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` value `` (`` f64 ``) = `` 42 ``
- `` timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` received `` (`` f64 ``) = `` 42 ``  
  Exact match
- `` timed_out `` (`` bool ``) = `` false ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.queue.publish_receive ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.queue.obtain ``, `` synchronization.queue.enqueue ``, `` synchronization.queue.dequeue ``, `` synchronization.queue.release ``
