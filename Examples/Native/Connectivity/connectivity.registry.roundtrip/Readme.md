# Écrire, relire et nettoyer une clé

[Open the diagram](registry_roundtrip.frog)

Ruche privée en mémoire. Écrire Unité = mV, fermer, rouvrir, comparer et vérifier que le dossier de test est vide.

## Try it

Run with the supplied inputs on Windows. The private memory hive is discarded when the session ends. Expect a clear error cluster.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-parent-subkey `` (`` string ``) = `` "memory://FROG" ``
- `` create_key-subkey `` (`` string ``) = `` "memory://FROG\\Mesure" ``
- `` open_key-subkey `` (`` string ``) = `` "memory://FROG\\Mesure" ``
- `` delete_key-subkey `` (`` string ``) = `` "Mesure" ``
- `` write_value_simple-value `` (`` string ``) = `` "Unité" ``
- `` read_value_simple-value `` (`` string ``) = `` "Unité" ``
- `` delete_value-value `` (`` string ``) = `` "Unité" ``
- `` write_value_simple-string_binary_data `` (`` string ``) = `` "mV" ``
- `` create_key-parent-access `` (`` u32 ``) = `` 8 ``
- `` create_key-access `` (`` u32 ``) = `` 8 ``
- `` open_key-access `` (`` u32 ``) = `` 8 ``
- `` written-zero `` (`` i32 ``) = `` 0 ``
- `` closed-zero `` (`` i32 ``) = `` 0 ``

## What to check

- `` Cible privée `` [`` target ``] (`` string ``) = `` "memory://FROG\\Mesure" ``  
  Exact match
- `` Valeur attendue `` [`` expected ``] (`` string ``) = `` "mV" ``  
  Exact match
- `` Valeur lue `` [`` actual ``] (`` string ``) = `` "mV" ``  
  Exact match
- `` Écriture réussie `` [`` write-ok ``] (`` bool ``) = `` true ``  
  Exact match
- `` Lecture conforme `` [`` read-ok ``] (`` bool ``) = `` true ``  
  Exact match
- `` Nettoyage réussi `` [`` cleanup-ok ``] (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` connectivity.registry.roundtrip ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.registry.write_value_simple ``, `` connectivity.registry.create_key ``, `` connectivity.registry.enum_values_simple ``, `` connectivity.registry.close_key ``, `` connectivity.registry.open_key ``, `` connectivity.registry.read_value_simple ``, `` connectivity.registry.delete_value ``, `` connectivity.registry.delete_key ``, `` connectivity.registry.query_key_info ``, `` connectivity.registry.enum_keys ``, `` comparison.equal ``, `` array.size ``, `` cluster.unbundle_by_name ``, `` boolean.and ``
