# String Length preserves Cluster fields

[Open the diagram](main.frog)

Each String leaf is replaced by its byte length. Cluster field identities and names remain in the same order, including when UTF-8 uses several bytes.

## Try it

Run the example with the saved inputs.

## What to check

- `` result `` (`` cluster<"accent":i32,"word":i32> ``) = `` {"accent":2,"word":4} ``  
  Exact match

## Reference

- Example `` string.length.cluster-tree ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.length ``
