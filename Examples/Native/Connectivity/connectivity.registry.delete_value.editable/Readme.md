# Delete a sample registry value

[Open the diagram](delete_value.frog)

Supprimer une valeur de test. La clé temporaire reste isolée du registre Windows.

## Try it

Run with the supplied inputs on Windows. The private memory hive is discarded when the session ends. Expect a clear error cluster.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-seed-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` write_value_simple-seed-value `` (`` string ``) = `` "Unité" ``
- `` write_value_simple-seed-string_binary_data `` (`` string ``) = `` "mV" ``
- `` open_key-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` delete_value-value `` (`` string ``) = `` "Unité" ``

## What to check

- `` error out `` [`` outgoing ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` connectivity.registry.delete_value.editable ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.registry.delete_value ``, `` connectivity.registry.create_key ``, `` connectivity.registry.write_value_simple ``, `` connectivity.registry.close_key ``, `` connectivity.registry.open_key ``
