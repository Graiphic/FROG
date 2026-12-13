# SPDX-License-Identifier: Apache-2.0
"""Check wired String operands and their saved order on an original LabVIEW VI."""

import argparse
from dataclasses import replace
from pathlib import Path
import runpy
import sys

IMPORTERS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(IMPORTERS), str(IMPORTERS / "vendor" / "pylabview")]

from import_labview_heap_graph import decode_graph
from import_labview_profile import ProfileRefusal
from import_labview_structured import Projection


def check(graph):
    projection = Projection(graph)
    projection.project_diagram(graph.root)
    return projection.ports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="04_String_Subset_Concatenate.vi")
    source = parser.parse_args().source
    inspect = runpy.run_path(str(IMPORTERS / "Import-LabView.py"))["inspect"]
    original = source.read_bytes()
    graph = decode_graph(inspect(original, source, {}))
    node, = (item for item in graph.nodes.values() if item.kind == "concat")
    terms = {graph.terms[key].binding_uid: graph.terms[key] for key in node.terms}
    a, b = (terms[key] for key in node.operand_bindings)
    result = terms[node.result_binding]
    if node.flags != 0x10000 or a.binding_flags != 0x40000 or b.binding_flags != 0x40000:
        raise AssertionError("This test requires the wired scalar String encoding")
    ports = check(graph)
    if [ports[t.uid].name for t in (a, b, result)] != ["a", "b", "result"]:
        raise AssertionError("Concat must follow operand bindings, not the terminal list")

    def change(terminal, **fields):
        return replace(graph, terms={**graph.terms, terminal.uid: replace(terminal, **fields)})

    diagram = graph.diagrams[node.diagram]
    unwired = replace(diagram, signals=tuple(s for s in diagram.signals if a.uid not in s.targets))
    variants = [
        replace(graph, nodes={**graph.nodes, node.uid: replace(node, flags=node.flags | 0x20000)}),
        replace(graph, nodes={**graph.nodes, node.uid: replace(node, operand_bindings=(a.binding_uid,) * 2)}),
        replace(graph, diagrams={**graph.diagrams, node.diagram: unwired}),
        change(a, binding_flags=0),
        change(b, dtype="array:string"),
        change(a, override=1),
        change(b, flags=b.flags ^ 0x8000),
        change(result, binding_flags=0),
    ]
    for index, variant in enumerate(variants):
        try:
            check(variant)
        except ProfileRefusal as error:
            if (error.code, error.resource) != ("concatenate_signature", f"BDHb/uid:{node.uid}"):
                raise
        else:
            raise AssertionError(f"Unexpected admission of concat mutation {index}")
    if source.read_bytes() != original:
        raise AssertionError("The original VI changed")
    print(f"LABVIEW_CONCAT_PASS admitted=1 ordered=2 refusals={len(variants)}")


if __name__ == "__main__":
    main()
