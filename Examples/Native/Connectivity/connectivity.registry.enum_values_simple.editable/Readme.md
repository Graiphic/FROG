# List registry values

[Open the diagram](enum_values_simple.frog)

Énumérer les valeurs. La clé temporaire reste isolée du registre Windows.

## Try it

Run with the supplied inputs on Windows. The private memory hive is discarded when the session ends. Expect a clear error cluster.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-seed-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` write_value_simple-seed-value `` (`` string ``) = `` "Unité" ``
- `` write_value_simple-seed-string_binary_data `` (`` string ``) = `` "mV" ``
- `` open_key-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``

## What to check

- `` error out `` [`` outgoing ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match
- `` Noms des valeurs `` [`` reading ``] (`` array<string> ``) = `` ["Unité"] ``  
  Exact match

## Reference

- Example `` connectivity.registry.enum_values_simple.editable ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.registry.enum_values_simple ``, `` connectivity.registry.create_key ``, `` connectivity.registry.write_value_simple ``, `` connectivity.registry.close_key ``, `` connectivity.registry.open_key ``, `` connectivity.registry.query_key_info ``
