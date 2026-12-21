# Read a registry value

[Open the diagram](read_value_simple.frog)

Lire une valeur. La clé temporaire reste isolée du registre Windows.

## Try it

Run with the supplied inputs on Windows. The private memory hive is discarded when the session ends. Expect a clear error cluster. The retained value must be mV.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-seed-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` write_value_simple-seed-value `` (`` string ``) = `` "Unité" ``
- `` write_value_simple-seed-string_binary_data `` (`` string ``) = `` "mV" ``
- `` open_key-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` read_value_simple-value `` (`` string ``) = `` "Unité" ``

## What to check

- `` error out `` [`` outgoing ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match
- `` Valeur lue `` [`` reading ``] (`` string ``) = `` "mV" ``  
  Exact match

## Reference

- Example `` connectivity.registry.read_value_simple.editable ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.registry.read_value_simple ``, `` connectivity.registry.create_key ``, `` connectivity.registry.write_value_simple ``, `` connectivity.registry.close_key ``, `` connectivity.registry.open_key ``
