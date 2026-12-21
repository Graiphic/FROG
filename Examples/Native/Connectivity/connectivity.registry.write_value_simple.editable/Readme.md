# Write a registry value

[Open the diagram](write_value_simple.frog)

Écrire une valeur. La clé temporaire reste isolée du registre Windows.

## Try it

Run with the supplied inputs on Windows. The private memory hive is discarded when the session ends. Expect a clear error cluster.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` write_value_simple-value `` (`` string ``) = `` "Unité" ``
- `` write_value_simple-string_binary_data `` (`` string ``) = `` "mV" ``

## What to check

- `` error out `` [`` outgoing ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` connectivity.registry.write_value_simple.editable ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.registry.write_value_simple ``, `` connectivity.registry.create_key ``, `` connectivity.registry.close_key ``
