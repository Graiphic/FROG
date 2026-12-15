# Error Array Constant

[Open the diagram](error.frog)

Run displays the built-in value value = [{"status": false, "code": 0, "source": ""}, {"status": true, "code": 7, "source": "sensor"}].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` operation `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"shape":[2],"values":["{\"array_cell_value\":1,\"valueType\":\"cluster<\\\"status\\\":bool,\\\"code\\\":i32,\\\"source\\\":string>\"}","{\"array_cell_value\":1,\"valueType\":\"cluster<\\\"status\\\":bool,\\\"code\\\":i32,\\\"source\\\":string>\",\"value\":{\"fields\":[{\"field_id\":\"status\",\"value\":{\"array_cell_value\":1,\"valueType\":\"bool\",\"value\":{\n  \"id\": \"operation-element.field.0\",\n  \"classId\": \"frog.widgets.boolean_control\",\n  \"role\": \"control\",\n  \"valueType\": \"bool\",\n  \"label\": \"status\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 8,\n    \"width\": 46.2,\n    \"height\": 46.2\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"state_text.visible\": false\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/42_boolean_placement_ide_view/main.frog\",\n    \"wfrog\": \"Examples/42_boolean_placement_ide_view/ui/boolean_ide_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/boolean.default.wfrog\",\n    \"asset\": \"asset:boolean_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/boolean/templates/boolean_rectangular.svg\"\n  },\n  \"state\": {\n    \"value\": true\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1,\n    \"stateTextFontFamily\": \"\",\n    \"stateTextStyle\": \"plain\"\n  }\n}\n}},{\"field_id\":\"code\",\"value\":{\"array_cell_value\":1,\"valueType\":\"i32\",\"value\":{\n  \"id\": \"operation-element.field.1\",\n  \"classId\": \"frog.widgets.numeric_control\",\n  \"role\": \"control\",\n  \"valueType\": \"i32\",\n  \"label\": \"code\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 53,\n    \"width\": 96,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"data_type.representation\": \"i32\",\n    \"data_type.named_numeric_size\": \"Int32\",\n    \"representation.kind\": \"int32\",\n    \"data_entry.use_type_defaults\": true\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/41_numeric_placement_ide_view/main.frog\",\n    \"wfrog\": \"Examples/41_numeric_placement_ide_view/ui/numeric_ide_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/numeric.default.wfrog\",\n    \"asset\": \"asset:numeric_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/numeric/templates/numeric_rectangular.svg\"\n  },\n  \"state\": {\n    \"value\": 7\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n,\"initial_value\":\"7\",\"numeric_value_present\":true}},{\"field_id\":\"source\",\"value\":{\"array_cell_value\":1,\"valueType\":\"string\",\"value\":{\n  \"id\": \"operation-element.field.2\",\n  \"classId\": \"frog.widgets.string_control\",\n  \"role\": \"control\",\n  \"valueType\": \"string\",\n  \"label\": \"source\",\n  \"bounds\": {\n    \"x\": 8,\n    \"y\": 98,\n    \"width\": 120,\n    \"height\": 32\n  },\n  \"props\": {\n    \"layout.aura_band_px\": 4,\n    \"text.value\": \"sensor\",\n    \"display.string.style\": \"normal\",\n    \"text.horizontal_alignment\": \"left\",\n    \"display.string.style_selector_visible\": false,\n    \"interaction.text.single_line\": true,\n    \"interaction.text.wrap_at_word_breaks\": true,\n    \"interaction.text.update_while_typing\": true,\n    \"display.vertical_scrollbar_visible\": false,\n    \"display.horizontal_scrollbar_visible\": false,\n    \"layout.size_to_text\": false\n  },\n  \"runtime\": {\n    \"sourceExample\": \"Examples/07_string_value_roundtrip/main.frog\",\n    \"wfrog\": \"Examples/07_string_value_roundtrip/ui/string_panel.wfrog\",\n    \"realization\": \"Libraries/Realizations/Default/string.default.wfrog\",\n    \"asset\": \"asset:string_rectangular_svg\",\n    \"defaultSvg\": \"Libraries/Realizations/Default/assets/string/templates/string_rectangular.svg\"\n  },\n  \"typography\": {\n    \"inheritanceVersion\": 1\n  }\n}\n}}]}}"]} ``

## What to check

- `` value `` (`` array<cluster<"status":bool,"code":i32,"source":string>> ``) = `` [{"code":0,"source":"","status":false},{"code":7,"source":"sensor","status":true}] ``  
  Exact match

## Reference

- Example `` array.other_constants.error.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.other_constants.error ``, `` array.other_terminals.error ``
