# Write, read and remove a named attribute

[Open the diagram](attributes.frog)

Attach a DBL gain of 2.5 to a Variant containing 12. Read gain, remove it, then look it up again with a default of -1. The second lookup reports that the name is missing.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` sample `` (`` i32 ``) = `` 12 ``
- `` input-value `` (`` f64 ``) = `` 2.5 ``
- `` operation-name `` (`` string ``) = `` "gain" ``
- `` read-name `` (`` string ``) = `` "gain" ``
- `` erase-name `` (`` string ``) = `` "gain" ``
- `` check-name `` (`` string ``) = `` "gain" ``
- `` read-default `` (`` f64 ``) = `` -1 ``
- `` check-default `` (`` f64 ``) = `` -1 ``

## What to check

- `` stored-gain `` (`` f64 ``) = `` 2.5 ``  
  Exact match
- `` after-removal `` (`` f64 ``) = `` -1 ``  
  Exact match
- `` still-present `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` variant.attribute-lifecycle ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.set_attribute ``, `` variant.to_variant ``, `` variant.get_attribute ``, `` variant.delete_attribute ``
