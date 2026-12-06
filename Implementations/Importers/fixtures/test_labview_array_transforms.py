# SPDX-License-Identifier: Apache-2.0
"""Verify the array transformation profiles against the original VI corpus."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import runpy
import sys

IMPORTERS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(IMPORTERS))

from import_labview_heap_graph import decode_graph
from import_labview_profile import ProfileRefusal
from import_labview_structured import project


def invalid_flags(graph, node):
    graph.nodes[node.uid] = replace(node, flags=node.flags | 0x800000)


def wrong_replacement_element(graph, node):
    block = next(graph.terms[key] for key in node.terms
                 if graph.terms[key].binding_flags == 0x40000)
    graph.terms[block.uid] = replace(block, dtype="array:u32")


def repeated_dimension(graph, node):
    graph.nodes[node.uid] = replace(node, operand_bindings=(node.operand_bindings[0],) * 2)


def wrong_output_direction(graph, node):
    result = next(graph.terms[key] for key in node.terms if graph.terms[key].binding_flags == 1)
    graph.terms[result.uid] = replace(result, flags=result.flags ^ 0x8000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    inspect = runpy.run_path(str(IMPORTERS / "Import-LabView.py"))["inspect"]
    mutations = {
        37: (322, invalid_flags, "array_transform"),
        38: (292, wrong_replacement_element, "array_access_type"),
        39: (298, repeated_dimension, "array_transform"),
        40: (267, wrong_output_direction, "array_transform"),
    }
    receipts = []
    for case in range(36, 41):
        source, = args.source_dir.glob(f"{case}_*.vi")
        original = source.read_bytes()
        digest = hashlib.sha256(original).hexdigest()
        graph = decode_graph(inspect(original, source, {}))
        project(graph, source, digest)
        test = dict(vi=case, source=source.name, sha256=digest, admitted=True)
        if case in mutations:
            uid, alter, code = mutations[case]
            alter(graph, graph.nodes[uid])
            try:
                project(graph, source, digest)
            except ProfileRefusal as error:
                assert (error.code, error.resource) == (code, f"BDHb/uid:{uid}"), error
                test["refused_mutation"] = dict(code=error.code, resource=error.resource, text=str(error))
            else:
                raise AssertionError(f"{source.name} accepted {alter.__name__}")
        assert source.read_bytes() == original
        receipts.append(test)
    if args.report:
        args.report.write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")
    print("LABVIEW_ARRAY_TRANSFORMS_PASS admitted=5 refusals=4")


if __name__ == "__main__":
    main()
