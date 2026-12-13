# SPDX-License-Identifier: Apache-2.0
"""Exercise the ONNX file gate independently of protobuf and tensor constraints."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

import onnx
from onnx import TensorProto, helper


def model_bytes():
    def scalar(name):
        return helper.make_tensor_value_info(name, TensorProto.BOOL, [])
    graph = helper.make_graph([helper.make_node("Not", ["x"], ["y"])], "Boolean inversion",
                              [scalar("x")], [scalar("y")])
    model = helper.make_model(graph, ir_version=9, opset_imports=[helper.make_opsetid("", 18)])
    # Non-executable metadata exercises the file size without changing tensor dimensions.
    model.doc_string = "x" * (2 * 1024**2)
    onnx.checker.check_model(model)
    return model.SerializeToString()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--importer", type=Path, default=Path(__file__).resolve().parents[1] / "Import-OnnxGraph.py")
    parser.add_argument("--frontend", type=Path, required=True)
    args = parser.parse_args()
    tool = runpy.run_path(str(args.importer))
    assert tool["MAX_MODEL_BYTES"] == 10_737_418_240
    payload = model_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    with tempfile.TemporaryDirectory(prefix="gs-onnx-limit-") as directory:
        root = Path(directory)
        source = root / "Inversion.onnx"
        source.write_bytes(payload)

        def invoke(*options, expected=0):
            result = subprocess.run([sys.executable, "-I", "-B", str(args.importer), str(source), *options],
                                    capture_output=True, text=True, encoding="utf-8", timeout=95)
            assert result.returncode == expected, (result.stdout, result.stderr)
            return result.stdout

        # Test both sides of the comparison without reserving gigabytes on CI.
        constants = tool["open_model_source"].__globals__
        limit = constants["MAX_MODEL_BYTES"]
        try:
            constants["MAX_MODEL_BYTES"] = len(payload)
            with tool["open_model_source"](source) as mapped:
                assert len(mapped) == len(payload) and hashlib.sha256(mapped).hexdigest() == digest
            constants["MAX_MODEL_BYTES"] -= 1
            try:
                tool["open_model_source"](source)
            except tool["ImportRefusal"] as problem:
                assert problem.diagnostic["code"] == "onnx_import.model_budget"
            else:
                raise AssertionError("A source over the limit was accepted")
        finally:
            constants["MAX_MODEL_BYTES"] = limit
        print("PASS inclusive file gate and immediate refusal above the limit")
        analysis = json.loads(invoke("--analyze"))
        assert analysis["status"] == "compatible" and analysis["sha256"] == digest, analysis["diagnostics"]
        print("PASS analysis above 1 MiB", len(payload), digest)
        output = root / "import"
        options = ("--frontend", str(args.frontend), "--output", str(output), "--expected-sha256")
        changed = json.loads(invoke(*options, "0" * 64, expected=2))
        assert changed["code"] == "onnx_import.source_changed" and not output.exists()
        print("PASS mismatched source refused before publication")
        invoke(*options, digest)
        receipt = json.loads((output / "import-analysis.json").read_bytes())
        assert receipt["frontend_admitted"] and receipt["sha256"] == digest
        assert (output / receipt["root_document"]).is_file()
        assert (output / "original.onnx").read_bytes() == payload == source.read_bytes()
        print("PASS conversion, Frontend and original byte identity")


if __name__ == "__main__":
    main()
