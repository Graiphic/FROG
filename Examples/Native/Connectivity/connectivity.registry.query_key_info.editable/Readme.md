# Inspect a registry key

[Open the diagram](query_key_info.frog)

Inspecter une clé. La clé temporaire reste isolée du registre Windows.

## Try it

Run with the supplied inputs on Windows. The private memory hive is discarded when the session ends. Expect a clear error cluster.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-seed-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``
- `` open_key-subkey `` (`` string ``) = `` "memory://ExerciceFROG" ``

## What to check

- `` error out `` [`` outgoing ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match
- `` Classe de la clé `` [`` reading ``] (`` string ``) = `` "" ``  
  Exact match

## Reference

- Example `` connectivity.registry.query_key_info.editable ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.registry.query_key_info ``, `` connectivity.registry.create_key ``, `` connectivity.registry.close_key ``, `` connectivity.registry.open_key ``
