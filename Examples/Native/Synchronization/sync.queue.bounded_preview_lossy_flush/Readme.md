# Preview and flush a bounded queue

[Open the diagram](main.frog)

Preview 10 without consuming it. Check which item a lossy enqueue displaces.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` capacity `` (`` i32 ``) = `` 2 ``
- `` enqueue1-value `` (`` f64 ``) = `` 10 ``
- `` enqueue1-timeout `` (`` i32 ``) = `` 0 ``
- `` enqueue2-value `` (`` f64 ``) = `` 20 ``
- `` enqueue2-timeout `` (`` i32 ``) = `` 0 ``
- `` preview-timeout `` (`` i32 ``) = `` 0 ``
- `` return-elements `` (`` bool ``) = `` true ``
- `` thirty `` (`` f64 ``) = `` 30 ``
- `` empty-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` preview `` (`` f64 ``) = `` 10 ``  
  Exact match
- `` count `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` capacity `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` before `` (`` array<f64> ``) = `` [10,20] ``  
  Exact match
- `` overflow `` (`` bool ``) = `` true ``  
  Exact match
- `` evicted `` (`` f64 ``) = `` 10 ``  
  Exact match
- `` flushed `` (`` array<f64> ``) = `` [20,30] ``  
  Exact match
- `` empty_timeout `` (`` bool ``) = `` true ``  
  Exact match
- `` remaining `` (`` array<f64> ``) = `` [] ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.queue.bounded_preview_lossy_flush ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.queue.obtain ``, `` synchronization.queue.enqueue ``, `` synchronization.queue.preview ``, `` synchronization.queue.status ``, `` synchronization.queue.lossy_enqueue ``, `` synchronization.queue.flush ``, `` synchronization.queue.dequeue ``, `` synchronization.queue.release ``
