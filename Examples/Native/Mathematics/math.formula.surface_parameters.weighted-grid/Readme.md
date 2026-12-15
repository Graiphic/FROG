# Sample a surface with parameters

[Open the diagram](main.frog)

With a=2,b=3, a*x1+b*x2 is sampled at x1=[0,1],x2=[0,2]. Named parameter Records and the rank-two output persist in the actual document.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "a*x1+b*x2" ``
- `` input-parameters `` (`` cluster<"name":string,"value":f64> ``) = `` {"shape":[2],"values":["{\"array_cell_value\":1,\"valueType\":\"cluster<\\\"name\\\":string,\\\"value\\\":f64>\",\"value\":{\"fields\":[{\"field_id\":\"name\",\"value\":{\"array_cell_value\":1,\"valueType\":\"string\",\"value\":{\n  \"id\": \"input-parameters-element.field.0\",\n  \"classId\": \"frog.widgets.string_control\",\n  \"role\": \"control\",\n  \"valueType\": \"string\",\n  \"label\": \"name\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 8,\n    \"width\": 120,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"text.value\": \"a\",\n    \"display.string.style\": \"normal\",\n    \"text.horizontal_alignment\": \"left\",\n    \"display.string.style_selector_visible\": false,\n    \"interaction.text.single_line\": true,\n    \"interaction.text.wrap_at_word_breaks\": true,\n    \"interaction.text.update_while_typing\": true,\n    \"display.vertical_scrollbar_visible\": false,\n    \"display.horizontal_scrollbar_visible\": false,\n    \"layout.size_to_text\": false\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/07_string_value_roundtrip/main.frog\",\n    \"wfrog\": \"Examples/07_string_value_roundtrip/ui/string_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/string.default.wfrog\",\n    \"asset\": \"asset:string_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/string/templates/string_rectangular.svg\"\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n}},{\"field_id\":\"value\",\"value\":{\"array_cell_value\":1,\"valueType\":\"f64\",\"value\":{\n  \"id\": \"input-parameters-element.field.1\",\n  \"classId\": \"frog.widgets.numeric_control\",\n  \"role\": \"control\",\n  \"valueType\": \"f64\",\n  \"label\": \"value\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 53,\n    \"width\": 96,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"data_type.representation\": \"f64\",\n    \"data_type.named_numeric_size\": \"Float64\",\n    \"representation.kind\": \"float64\",\n    \"data_entry.use_type_defaults\": true\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/41_numeric_placement_ide_view/main.frog\",\n    \"wfrog\": \"Examples/41_numeric_placement_ide_view/ui/numeric_ide_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/numeric.default.wfrog\",\n    \"asset\": \"asset:numeric_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/numeric/templates/numeric_rectangular.svg\"\n  },\n  \"state\": {\n    \"value\": 2\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n,\"initial_value\":\"2\",\"numeric_value_present\":true}}]}}","{\"array_cell_value\":1,\"valueType\":\"cluster<\\\"name\\\":string,\\\"value\\\":f64>\",\"value\":{\"fields\":[{\"field_id\":\"name\",\"value\":{\"array_cell_value\":1,\"valueType\":\"string\",\"value\":{\n  \"id\": \"input-parameters-element.field.0\",\n  \"classId\": \"frog.widgets.string_control\",\n  \"role\": \"control\",\n  \"valueType\": \"string\",\n  \"label\": \"name\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 8,\n    \"width\": 120,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"text.value\": \"b\",\n    \"display.string.style\": \"normal\",\n    \"text.horizontal_alignment\": \"left\",\n    \"display.string.style_selector_visible\": false,\n    \"interaction.text.single_line\": true,\n    \"interaction.text.wrap_at_word_breaks\": true,\n    \"interaction.text.update_while_typing\": true,\n    \"display.vertical_scrollbar_visible\": false,\n    \"display.horizontal_scrollbar_visible\": false,\n    \"layout.size_to_text\": false\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/07_string_value_roundtrip/main.frog\",\n    \"wfrog\": \"Examples/07_string_value_roundtrip/ui/string_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/string.default.wfrog\",\n    \"asset\": \"asset:string_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/string/templates/string_rectangular.svg\"\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n}},{\"field_id\":\"value\",\"value\":{\"array_cell_value\":1,\"valueType\":\"f64\",\"value\":{\n  \"id\": \"input-parameters-element.field.1\",\n  \"classId\": \"frog.widgets.numeric_control\",\n  \"role\": \"control\",\n  \"valueType\": \"f64\",\n  \"label\": \"value\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 53,\n    \"width\": 96,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"data_type.representation\": \"f64\",\n    \"data_type.named_numeric_size\": \"Float64\",\n    \"representation.kind\": \"float64\",\n    \"data_entry.use_type_defaults\": true\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/41_numeric_placement_ide_view/main.frog\",\n    \"wfrog\": \"Examples/41_numeric_placement_ide_view/ui/numeric_ide_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/numeric.default.wfrog\",\n    \"asset\": \"asset:numeric_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/numeric/templates/numeric_rectangular.svg\"\n  },\n  \"state\": {\n    \"value\": 3\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n,\"initial_value\":\"3\",\"numeric_value_present\":true}}]}}"]} ``
- `` input-start `` (`` f64 ``) = `` {"shape":[2],"values":["0","0"]} ``
- `` input-end `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-points `` (`` u32 ``) = `` 2 ``

## What to check

- `` output-x1_values `` (`` array<f64> ``) = `` [0,1] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-x2_values `` (`` array<f64> ``) = `` [0,2] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64,rank=2> ``) = `` {"shape":[2,2],"elements":[0,2,6,8]} ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.surface_parameters.weighted-grid ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.surface_parameters ``
