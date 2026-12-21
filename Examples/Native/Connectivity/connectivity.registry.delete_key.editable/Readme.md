# Delete a sample registry subkey

[Open the diagram](delete_key.frog)

Supprimer une sous-clé de test. La clé temporaire reste isolée du registre Windows.

## Try it

Run with the supplied inputs on Windows. The private memory hive is discarded when the session ends. Expect a clear error cluster.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-seed-subkey `` (`` string ``) = `` "memory://ExerciceFROG\\Essai" ``
- `` open_key-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` delete_key-subkey `` (`` string ``) = `` "Essai" ``

## What to check

- `` error out `` [`` outgoing ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` connectivity.registry.delete_key.editable ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.registry.delete_key ``, `` connectivity.registry.create_key ``, `` connectivity.registry.close_key ``, `` connectivity.registry.open_key ``
