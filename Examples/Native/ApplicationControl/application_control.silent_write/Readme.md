# Write a value without raising an event

[Open the diagram](main.frog)

Use the Value property on control B and inspect its new state.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` A `` (`` bool ``) = `` true ``
- `` B `` (`` bool ``) = `` true ``
- `` written-value `` (`` false_constant ``) = `` false ``

## What to check

- `` result `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` application_control.silent_write ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` application_control.property_node ``, `` application_control.reference ``
