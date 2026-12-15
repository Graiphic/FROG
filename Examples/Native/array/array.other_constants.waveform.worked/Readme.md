# Edit only — Store a waveform in an array

[Open the diagram](conserver-une-acquisition-dans-un-tableau.frog)

Inspect the first waveform and its three samples spaced 0.25 seconds apart.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` operation `` (`` cluster<"t0":timestamp,"dt":f64,"Y":array<f64>> ``) = `` {"shape":[1],"values":["{\"array_cell_value\":1,\"valueType\":\"cluster<\\\"t0\\\":timestamp,\\\"dt\\\":f64,\\\"Y\\\":array<f64>>\",\"value\":{\"fields\":[{\"field_id\":\"t0\",\"value\":{\"array_cell_value\":1,\"valueType\":\"timestamp\",\"value\":{\n  \"id\": \"operation-element.field.0\",\n  \"classId\": \"frog.widgets.numeric_control\",\n  \"role\": \"control\",\n  \"valueType\": \"timestamp\",\n  \"label\": \"t0\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 8,\n    \"width\": 96,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"data_type.representation\": \"timestamp\",\n    \"data_type.named_numeric_size\": \"Timestamp\",\n    \"representation.kind\": \"timestamp\",\n    \"data_entry.use_type_defaults\": true\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/41_numeric_placement_ide_view/main.frog\",\n    \"wfrog\": \"Examples/41_numeric_placement_ide_view/ui/numeric_ide_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/numeric.default.wfrog\",\n    \"asset\": \"asset:numeric_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/numeric/templates/numeric_rectangular.svg\"\n  },\n  \"state\": {\n    \"value\": 1\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n,\"initial_value\":\"1\",\"numeric_value_present\":true}},{\"field_id\":\"dt\",\"value\":{\"array_cell_value\":1,\"valueType\":\"f64\",\"value\":{\n  \"id\": \"operation-element.field.1\",\n  \"classId\": \"frog.widgets.numeric_control\",\n  \"role\": \"control\",\n  \"valueType\": \"f64\",\n  \"label\": \"dt\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 53,\n    \"width\": 96,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"data_type.representation\": \"f64\",\n    \"data_type.named_numeric_size\": \"Float64\",\n    \"representation.kind\": \"float64\",\n    \"data_entry.use_type_defaults\": true\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/41_numeric_placement_ide_view/main.frog\",\n    \"wfrog\": \"Examples/41_numeric_placement_ide_view/ui/numeric_ide_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/numeric.default.wfrog\",\n    \"asset\": \"asset:numeric_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/numeric/templates/numeric_rectangular.svg\"\n  },\n  \"state\": {\n    \"value\": 0.25\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n,\"initial_value\":\"0.25\",\"numeric_value_present\":true}},{\"field_id\":\"Y\",\"value\":{\"array_cell_value\":1,\"valueType\":\"array<f64>\",\"value\":{\"shape\":[3],\"elements\":[{\"indices\":[0],\"kind\":\"number\",\"defined\":true,\"enabled\":true,\"value\":\"1\"},{\"indices\":[1],\"kind\":\"number\",\"defined\":true,\"enabled\":true,\"value\":\"2\"},{\"indices\":[2],\"kind\":\"number\",\"defined\":true,\"enabled\":true,\"value\":\"1\"}]}}}]}}"]} ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` array.other_constants.waveform.worked ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` array.other_constants.waveform ``, `` array.other_terminals.waveform ``
