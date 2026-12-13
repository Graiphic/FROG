# SPDX-License-Identifier: Apache-2.0
"""Verify the single-plot DBL Strip profile against an unmodified LabVIEW VI."""
import argparse
import hashlib
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

IMPORTERS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(IMPORTERS), str(IMPORTERS / "vendor" / "pylabview")]

from import_labview_heap_graph import HeapTypes, members, waveform_display
from import_labview_profile import ProfileRefusal, field, heap_root, kind, project


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="waveform_chart_bench.vi")
    source = parser.parse_args().source
    inspect = runpy.run_path(str(IMPORTERS / "Import-LabView.py"))["inspect"]
    original = source.read_bytes()
    vi = inspect(original, source, {})
    document, _ = project(vi, source, hashlib.sha256(original).hexdigest(), companions={})
    chart, = (w for w in document["frontPanel"]["widgets"] if w["classId"] == "frog.widgets.waveform_chart")
    design = chart["props"]["waveform_graph"]
    assert chart["valueType"] == design["datatype"] == "f64" and chart["role"] == "indicator"
    assert design["chart"] == dict(history_length=10000, update_mode=0, transpose=False, stack_plots=False,
                                   x_scroll=False, digital_display=False)
    assert (design["x_min"], design["x_max"], design["autoscale_x"]) == (0, 9999, False)
    assert (design["y_min"], design["y_max"], design["autoscale_y"]) == (0.5, 1, True)

    loc = "FPHb"
    pane = field(field(heap_root(vi, b"FPHb"), "root", loc), "paneHierarchy", loc)
    displays = (field(x, "ddo", loc) for x in members(pane, "zPlaneList", loc))
    body, = (d for d in displays if kind(d) == "stdGraph")
    types = HeapTypes(vi)

    def display(dtype="f64", role="indicator"):
        return waveform_display(body, dtype, role, loc, vi.textEncoding, types)

    def refused(code, **kwargs):
        try:
            display(**kwargs)
        except ProfileRefusal as exc:
            assert exc.code == code, exc
            return
        raise AssertionError(f"Expected refusal {code}")

    refused("panel_widget", role="control")
    refused("panel_widget", dtype="array:f64")
    for mode in (101, 102):
        with patch.object(field(body, "graphType", loc), "value", mode):
            refused("panel_widget")
    with patch.object(field(body, "GraphFlags", loc), "content", bytes(4)):
        refused("chart_mode")
    with patch.object(field(body, "GraphMinPlotNum", loc), "value", 2):
        refused("chart_mode")
    td = types.heap(body, "histTD", loc)
    ring = types._child(td.clients[0])
    dimension, = types._child(ring.clients[-1]).dimensions
    with patch.object(dimension, "fixedSize", 512):
        assert display()["chart"]["history_length"] == 512 and display()["x_max"] == 9999
    with patch.object(dimension, "flags", 0):
        refused("chart_history")
    for size in (0, 1_000_001):
        with patch.object(dimension, "fixedSize", size):
            refused("chart_history")
    assert source.read_bytes() == original
    print("Waveform Chart: scalar Strip, saved axes, independent ring capacity and unsupported variants passed.")


if __name__ == "__main__":
    main()
