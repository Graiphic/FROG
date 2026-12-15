# Cartesian product with two element types

[Open the diagram](main.frog)

The Cartesian product keeps its two independent input types. Every result element is a Cluster whose stable fields first and second retain the corresponding values.

## Try it

Run the example with the saved inputs.

## What to check

- `` result `` (`` set<cluster<"first":i32,"second":string>> ``) = `` {"elements":[{"first":1,"second":"a"},{"first":1,"second":"b"},{"first":2,"second":"a"},{"first":2,"second":"b"}]} ``  
  Exact match

## Reference

- Example `` collection.set.cartesian.independent-types ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.set.cartesian_product ``
