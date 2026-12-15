# Restore a control default

[Open the diagram](main.frog)

Invoke the reset method on B and compare its value with the saved default.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` A `` (`` bool ``) = `` true ``
- `` B `` (`` bool ``) = `` true ``
- `` written-value `` (`` true_constant ``) = `` true ``

## What to check

- `` result `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` application_control.reinitialize ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` application_control.invoke_node ``, `` application_control.reference ``, `` application_control.property_node ``
