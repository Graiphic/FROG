# SPDX-License-Identifier: Apache-2.0
"""Resolve decoded LabVIEW heap objects into an attributed source graph."""

from dataclasses import dataclass
import math
import struct

from pylabview import LVdatafill, LVdatatype, LVheap, LVmisc, LVparts
from import_labview_interfaces import CREATE_USER_EVENT, event_template_issue
from import_labview_interfaces import ExactRead, F64_WAVEFORM_TYPE, InterfaceTypes, fixed_point_format
from import_labview_profile import (
    TYPES, ProfileRefusal, children, constant_value, decode_constant_value, field, heap_root, identity, initial_value, items,
    kind, number, one_section, primitive_code, require, tag, text,
)

WAVEFORM_ATTRIBUTE_PRIMITIVES = frozenset({(8207, 377), (8208, 378)})


@dataclass(frozen=True)
class Widget:
    uid: int
    label: str
    dtype: str
    role: str
    bounds: tuple[int, int, int, int]
    value: object
    waveform: dict | None = None
    panel_declaration: dict | None = None
    cluster_fields: tuple = ()


@dataclass(frozen=True)
class Terminal:
    uid: int
    kind: str
    diagram: int
    owner: int
    flags: int
    dtype: str
    binding_kind: str
    binding_uid: int
    bounds: tuple[int, int, int, int] | None
    value: object
    binding_flags: int
    parameter: int | None
    override: int | None
    cluster_fields: tuple = ()
    waveform_source_type: str | None = None

    @property
    def waveform(self):
        return self.waveform_source_type == F64_WAVEFORM_TYPE

    @property
    def source(self):
        return not bool(self.flags & 0x8000)


@dataclass(frozen=True)
class Node:
    uid: int
    kind: str
    diagram: int
    bounds: tuple[int, int, int, int] | None
    terms: tuple[int, ...]
    regions: tuple[int, ...]
    frames: tuple[int, ...]
    primitive: tuple[int, int] | None
    flags: int
    operand_bindings: tuple[int, ...]
    result_binding: int | None
    cluster_field_types: tuple[str, ...]
    expression: str | None = None


@dataclass(frozen=True)
class Boundary:
    uid: int
    kind: str
    owner: int
    inner: int
    outer: int | None
    dtype: str
    mate: int | None
    bounds: tuple[int, int, int, int] | None
    flags: int


@dataclass(frozen=True)
class Signal:
    uid: int
    source: int
    targets: tuple[int, ...]


def positional_cluster_wire(origin, target):
    """Only field names may differ between two ordered, scalar-field NI clusters."""
    return bool(origin.cluster_fields and target.cluster_fields and
                tuple(f[2] for f in origin.cluster_fields) == tuple(f[2] for f in target.cluster_fields))


@dataclass(frozen=True)
class Diagram:
    uid: int
    nodes: tuple[int, ...]
    signals: tuple[Signal, ...]


@dataclass(frozen=True)
class Graph:
    root: int
    diagrams: dict[int, Diagram]
    nodes: dict[int, Node]
    terms: dict[int, Terminal]
    boundaries: dict[int, Boundary]
    widgets: dict[int, Widget]
    region_owners: dict
    resource_nodes: dict


STRUCTURES = {"flatSequence", "sequenceFrame", "forLoop", "select", "whileLoop"}
FORMAT_NODES = {"printf", "scanf"}
EXPANDABLE_NODES = frozenset({"aBuild", "cABuild", "aIndx", "aReplace", "mux", "demux", "nMux", "subset", "concat", "Class0189", "Class018B",
                              "aInit", "aReshape", "aDelete", "aInsert", "decimate", "interLeave", "cpdArith"})
BOUNDARIES = {"seqTun", "flatSeqTun", "lMax", "lCnt", "lSR", "rSR", "lpTun", "lTst", "caseSel", "selTun"}
TERM_BINDINGS = BOUNDARIES | {"fPDCO", "bDConstDCO", "parm", "overridableParm", "aBuildDCO", "cABuildDCO",
                              "mxDCO", "dmxDCO", "nmxDCO", "aIDCO", "aRepDCO", "subsetDCO", "concatDCO", "Class018A", "Class018C",
                              "aInitDCO", "aReshapeDCO", "aDelDCO", "aInsDCO", "decimateDCO", "interLeaveDCO", "cpdArithDCO"}

DATE_FIELDS = ("fractional second", "second", "minute", "hour", "day of month", "month", "year",
               "day of week", "day of year", "DST")
DATE_TYPES = ("f64", *("i32",) * 9)
DATE_RECORD_NI = "cluster<" + ",".join(f'"{name}":{dtype}' for name, dtype in zip(DATE_FIELDS, DATE_TYPES)) + ">"
DATE_RECORD_NATIVE = "cluster<" + ",".join(
    f'"{name.lower().replace(" ", "_")}":{dtype}' for name, dtype in zip(DATE_FIELDS, DATE_TYPES)) + ">"


def members(node, name, location, optional=False):
    found = field(node, name, location, optional=optional)
    return items(found, location) if found is not None else []


def flags(node, location):
    return optional_number(node, "objFlags", location) or 0


def optional_number(node, name, location):
    return number(node, name, location) if field(node, name, location, optional=True) is not None else None


def rect(node, name, location, optional=False):
    found = field(node, name, location, optional=optional)
    if found is None:
        return None
    require(isinstance(found, LVheap.HeapNodeRect) and found.format == "inline",
            "heap_bounds", f"'{name}' is not a decoded rectangle.", location)
    # RSRC heap rectangles store row before column. The upstream attribute names
    # follow field order; translate them to horizontal and vertical coordinates.
    return found.top, found.left, found.bottom, found.right


class HeapTypes(InterfaceTypes):
    waveform_attributes = False

    def native_type(self, dtype, location):
        return self.describe(dtype, location).native_type(
            self.encoding, waveform_attributes=self.waveform_attributes)

    def is_date_record(self, dtype, native):
        return (getattr(dtype.fullType(), "name", "") == "TypeDef" and tuple(dtype.labels) == (b"LVDateTimeRec.ctl",)
                and dtype.flag1 == 0 and native == DATE_RECORD_NI)

    def scalar_cluster_fields(self, td, location):
        if (getattr(td.fullType(), "name", "") == "TypeDef" and
                self.is_date_record(td, self.native_type(td, location))):
            return tuple((name.lower().replace(" ", "_"), name, dtype)
                         for name, dtype in zip(DATE_FIELDS, DATE_TYPES, strict=True))
        if td.fullType() != LVdatatype.TD_FULL_TYPE.Cluster:
            return ()
        schema = self.describe(td, location)
        if not schema.complete or not schema.children or any(child.family not in TYPES for child in schema.children):
            return ()
        # Match descriptor(): a partly labelled aggregate uses positional IDs.
        ids = schema.cluster_ids(self.encoding) or [f"element{i}" for i in range(1, len(schema.children) + 1)]
        return tuple((key, (child.field_label() or b"").decode(self.encoding), TYPES[child.family])
                     for key, child in zip(ids, schema.children, strict=True))

    def set_element(self, dtype, location):
        require(isinstance(dtype, LVdatatype.TDObjectSet) and len(dtype.clients) == 1,
                "set_type", "The LabVIEW Set has no decoded element descriptor.", location)
        return self._child(dtype.clients[0])

    def descriptor(self, dtype, location, ancestry=()):
        require(dtype is not None and id(dtype) not in ancestry and len(ancestry)<16, "type_reference",
                "Missing, cyclic or excessively nested value type.", location)
        family = getattr(dtype.fullType(), "name", "unknown")
        if dtype.fullType() == 0x74:
            native = self.native_type(dtype, location)
            require(native and native.startswith("map<"), "map_type",
                    "The Map key and element types must both have a native representation.", location)
            return native
        if dtype.fullType() == 0x73:
            native = self.native_type(dtype, location)
            if native:
                return native
            element = self.descriptor(self.set_element(dtype, location), location, (*ancestry, id(dtype)))
            if element.startswith("array:"):
                element = f"array<{element[6:]}>"
            return f"set<{element}>"
        if family in ("Path", "LVVariant", "Refnum", "TypeDef", "UnitUInt8", "UnitUInt16", "UnitUInt32",
                       "MeasureData", "NumFloatExt", "NumComplex64", "NumComplex128", "NumComplexExt"):
            native = self.native_type(dtype, location)
            require(native, "unsupported_type", f"Unsupported {family} descriptor.", location)
            return DATE_RECORD_NATIVE if self.is_date_record(dtype, native) else native
        if family == "Cluster":
            require(0 < len(dtype.clients) <= 32, "cluster_type", "The positional Cluster has no supported arity.", location)
            named = self.native_type(dtype, location)
            if named and named.startswith("cluster<"):
                return named
            fields = []
            for index, client in enumerate(dtype.clients, 1):
                child = self.consolidated.getFlatType(client.index)
                element = self.descriptor(child, location, (*ancestry,id(dtype)))
                if element.startswith("array:"):
                    element = f"array<{element[6:]}>"
                fields.append(f'"element{index}":{element}')
            return "cluster<" + ",".join(fields) + ">"
        if family in ("Array", "SubArray"):
            rank = len(dtype.dimensions)
            require(rank in (1, 2, 3) and len(dtype.clients) == 1 and all(
                dim.flags == 255 and dim.fixedSize == 0xFFFFFF for dim in dtype.dimensions),
                "array_type", "Expected one to three dynamic array dimensions.", location)
            item = self._child(dtype.clients[0])
            require(item is not None, "array_type", "The array has no resolved element type.", location)
            element = self.native_type(item, location)
            require(rank != 3 or element in ("f64", "c64", "i32"), "array_type",
                    "Only DBL, CDB and I32 tensors have verified rank-three connectors.", location)
            require(element, "array_type", "The array element has no supported native representation.", location)
            if self.is_date_record(item, element):
                element = DATE_RECORD_NATIVE
            if rank == 1 and element in TYPES.values():
                return "array:" + element
            return f"array<{element},rank={rank}>" if rank > 1 else f"array<{element}>"
        require(family in TYPES, "unsupported_type", f"Unsupported source type '{family}'.", location)
        return TYPES[family]

    def of(self, descriptor, resource):
        heap_id = number(descriptor, "typeDesc", resource)
        require(1 <= heap_id <= self.slice.tdCount, "type_reference", "Heap TypeID is out of range.", resource)
        return self.descriptor(self.consolidated.getTopType(self.slice.indexShift + heap_id - 1), resource)


def implicit_value(dtype):
    return [] if dtype.startswith(("array:", "set<")) else initial_value(dtype)


def empty_numeric_array_element(types, descriptor, display, location):
    if display is None or kind(display) != "indArr":
        return None
    raw = field(descriptor, "ConstValue", location, optional=True)
    if raw is None or raw.content not in (bytes(4), bytes(5)):
        return None
    try:
        dtype = types.of(descriptor, location)
        if dtype in ("array:u16", "array:i32", "array:f64") and types.of(display, location) == dtype:
            return dtype.removeprefix("array:")
    except ProfileRefusal:
        pass
    return None


def strip_chart(body, types, location):
    # NI's Waveform Chart Data Types and Update Modes example encodes
    # Strip as graphType 103 (Scope 102, Sweep 101). Only the single-plot
    # scalar layout below has a verified native projection.
    plots = members(body, "GraphMPlot2013", location)
    require(flags(body, location) == 0x16440001
            and field(body, "GraphFlags", location).content == b"\x40\x00\x00\x00"
            and number(body, "GraphMinPlotNum", location) == 1
            and number(body, "GraphActivePlot", location) == 0
            and len(plots) == 1 and kind(plots[0]) == "PlotData"
            and number(plots[0], "cnt", location) == number(plots[0], "plotFlags", location) == 0
            and field(body, "histTDOffset", location, optional=True) is None,
            "chart_mode", "Unsupported Waveform Chart update mode or plot layout.", location)

    # The history type contains two matching DBL rings. The X scale describes
    # only the visible interval and must never be used to infer capacity.
    history = types.describe(types.heap(body, "histTD", location), location)
    message = "Expected two matching fixed-size DBL buffers in the Waveform Chart history."
    require(history.complete and history.family == "Cluster"
            and tuple(t.family for t in history.children) ==
            ("Cluster", "NumInt32", "NumInt16", "NumInt16", "NumUInt32", "Cluster")
            and history.children[0] == history.children[-1], "chart_history", message, location)
    ring = history.children[0]
    require(tuple(t.family for t in ring.children) == ("NumInt32", "NumInt32", "NumInt32", "Array"),
            "chart_history", message, location)
    array = ring.children[-1]
    require(tuple(t.family for t in array.children) == ("NumFloat64",) and len(array.detail) == 1
            and array.detail[0][0] == 128 and 0 < array.detail[0][1] <= 1_000_000,
            "chart_history", message, location)
    return {"history_length": array.detail[0][1], "update_mode": 0, "transpose": False, "stack_plots": False,
            "x_scroll": False, "digital_display": False}


def waveform_display(body, dtype, role, location, encoding, types):
    graph_type = optional_number(body, "graphType", location)
    require(role == "indicator" and (graph_type, dtype) in {(1, "array:f64"), (103, "f64")}, "panel_widget",
            f"Unsupported stdGraph variant {graph_type} with {dtype} ({role}).", location)
    settings = {"profile": "WFG-1-linear"}
    if graph_type == 103:
        settings["chart"] = strip_chart(body, types, location)
    settings.update(graph_axes(body, location, encoding))
    return settings


def graph_axes(body, location, encoding):
    settings = {}
    axes = set()
    for scale in members(body, "partsList", location):
        if kind(scale) != "scale":
            continue
        axis = {18: "x", 19: "y"}.get(number(scale, "partID", location))
        require(axis and axis not in axes, "graph_scale", "The Waveform Graph has unsupported extra axes.", location)
        axes.add(axis)
        for key, name in (("min", "scaleDMin"), ("max", "scaleDMax")):
            value = field(scale, name, location, optional=True)
            require(value is None or isinstance(value.content, bytes) and len(value.content) == 8, "graph_scale",
                    "The Waveform Graph scale bound is not a saved double.", location)
            settings[f"{axis}_{key}"] = 0.0 if value is None else struct.unpack(">d", value.content)[0]
        lo, hi = settings[f"{axis}_min"], settings[f"{axis}_max"]
        require(math.isfinite(lo) and math.isfinite(hi) and lo < hi, "graph_scale",
                "The Waveform Graph scale interval is unsupported.", location)
        for part in members(scale, "partsList", location):
            if kind(part) == "label" and number(part, "partID", location) == 94:
                record = field(part, "textRec", location)
                labels = children(record, "text")
                if labels:
                    settings[f"{axis}_label"] = labels[0].content.decode(encoding)
    require(axes == {"x", "y"}, "graph_scale", "The Waveform Graph requires both saved axes.", location)
    scale_data = members(body, "GraphScaleData", location)
    palette = members(body, "GraphScalePalette", location)
    require(len(scale_data) == len(palette) == 2, "graph_scale",
            "Cannot identify the autoscale mode of both Waveform Graph axes.", location)
    for record, entry in zip(scale_data, palette):
        require(kind(record) == "ScaleData" and kind(entry) == "ScaleLegendData", "graph_scale",
                "The Waveform Graph has unsupported scale metadata.", location)
        axis = {18: "x", 19: "y"}.get(number(record, "partID", location))
        name = field(entry, "name", location)
        automatic = field(entry, "autoScale", location)
        require(axis in axes and isinstance(name.content, bytes) and name.content.decode(encoding) == settings.get(f"{axis}_label")
                and type(automatic.value) is bool, "graph_scale",
                "Cannot associate the saved autoscale flag with its Waveform Graph axis.", location)
        settings[f"autoscale_{axis}"] = automatic.value
        axes.remove(axis)
    return settings


def data_value(data, dtype, types, location, *, widget_string=False):
    require(types.descriptor(data.td, location) == dtype, "default_type",
            "The stored default type disagrees with the panel type.", location)
    if dtype.startswith("array:"):
        require(len(data.dimensions) == 1 and data.dimensions[0] == len(data.value), "default_payload",
                "The stored array default is not available as scalar cells.", location)
        return [data_value(item, dtype[6:], types, location) for item in data.value]
    if dtype == "string":
        if widget_string:
            require(isinstance(data.value, bytes) and len(data.value) <= 1_000_000, "default_payload",
                    "The saved String exceeds the widget byte limit or has no byte payload.", location)
            try:
                return data.value.decode("utf-8")
            except UnicodeDecodeError:
                return {"bytes_hex": data.value.hex()}
        return text(data.value, location)
    if dtype == "bool":
        require(data.value in (0, 1), "default_payload", "Invalid Boolean default.", location)
        return bool(data.value)
    require(type(data.value) in (int, float) and math.isfinite(data.value), "default_payload",
            "The stored numeric default is not finite.", location)
    return data.value


def panel_defaults(vi, types, order):
    if b"DFDS" not in vi.blocks:
        return {}
    records = one_section(vi, b"DFDS").content
    if not records:
        return {}
    by_index = {record.index: record for record in records}
    require(len(by_index) == len(records), "default_index", "Duplicate DFDS entry.", "DFDS")
    type_map = vi.blocks.get(b"TM80")
    require(type_map is not None, "default_table", "Stored defaults have no LabVIEW 8+ type map.", "DFDS")
    primary = type_map.getParsedSection(None)
    require(not primary.parse_failed, "default_table", "The primary type map could not be decoded.", "DFDS")
    index = primary.indexShift
    candidates = [item for item in records if item.tdType.name == "RepeatedBlock" and
                  len(item.value) == len(LVparts.DSINIT) and
                  all(child.tdType.name == "NumInt32" for child in item.value)]
    require(len(candidates) == 1, "default_table", "The data-space initialization table is not unique.", "DFDS")
    ds_init = candidates[0]
    init = ds_init.value
    count = init[LVparts.DSINIT.nDCOs].value
    table_reference = init[LVparts.DSINIT.fpdcoTableTMI].value
    if count == 0 and table_reference in (-1, 0xFFFFFFFF):
        # The panel heap can contain objects even when DFDS stores no panel defaults.
        return {}

    def top_index(value):
        ordinal = value & 0xFFFFFF
        if (value >> 24) & 0xFF == 0x40:
            require(vi.getFileVersion()["major"] in (20, 26) and ordinal != 0xFFFFFF,
                    "default_table", "Unsupported relative data-space type reference.", "DFDS")
            resolved = ds_init.index - 1 + ordinal
            require(index <= resolved < index + len(primary.content), "default_table",
                    "The relative data-space type reference is outside the primary type map.", "DFDS")
            return resolved
        return index + ordinal

    table = by_index.get(top_index(table_reference))
    require(table is not None and table.tdType.name == "RepeatedBlock" and
            count == len(table.value) == len(order),
            "default_table", "The data-space panel table does not match the panel object list.", "DFDS")
    columns = {name: i for i, (name, _) in enumerate(LVparts.DCO._fields_)}
    result = {}
    for row in table.value:
        require(row.tdType.name == "Cluster" and len(row.value) == len(columns), "default_table",
                "The data-space panel entry has an unexpected layout.", "DFDS")
        position = row.value[columns["dcoIndex"]].value
        require(type(position) is int and 0 <= position < len(order) and order[position] not in result,
                "default_index", "The data-space panel entry has an invalid DCO index.", "DFDS")
        default_index = top_index(row.value[columns["defaultDataTMI"]].value)
        role = "indicator" if row.value[columns["isIndicator"]].value else "control"
        result[order[position]] = (types.consolidated.getTopType(default_index), by_index.get(default_index), role)
    return result


def inline_panel_default(vi, obj, descriptor, location):
    raw = field(obj, "DefaultData", location, optional=True)
    if raw is None:
        return None
    family = descriptor.fullType().name
    waveform = family == "MeasureData" and descriptor.flavor == LVdatatype.MEASURE_DATA_FLAVOR.Float64Waveform.value
    fixed = fixed_point_format(descriptor) if family == "FixedPoint" else None
    typed_integer = False
    if family == "TypeDef" and len(descriptor.clients) == 1 and isinstance(raw.content, bytes):
        stored = HeapTypes(vi)._child(descriptor.clients[0]).fullType().name
        typed_integer = len(raw.content) == {"NumInt32": 4, "NumUInt16": 2}.get(stored)
    # These dense homogeneous records in FPHb have no padding. Select
    # the exact width by the declared field types, never by length alone.
    dense_record = False
    if family == "Cluster" and len(descriptor.clients) in (2, 3, 4, 6, 8) and isinstance(raw.content, bytes):
        types = HeapTypes(vi)
        members = [types._child(c).fullType().name for c in descriptor.clients]
        width = {"NumFloat64": 8, "NumInt32": 4}.get(members[0])
        dense_record = (width is not None and len(set(members)) == 1
                        and (len(members) <= 3 or members[0] == "NumFloat64")
                        and len(raw.content) == width * len(members))
        # Termination records use a packed I32 followed by a DBL.
        dense_record = dense_record or (tuple(members) == ("NumInt32", "NumFloat64") and len(raw.content) == 12)
    # Stopping criteria are stored inline as six packed primitive fields.
    ni_criteria = False
    if (family == "TypeDef" and len(descriptor.clients) == 1 and isinstance(raw.content, bytes)
            and tuple(getattr(descriptor, "labels", ()) or ()) == (b"NI_Gmath.lvlib", b"stopping criteria.ctl")):
        types = HeapTypes(vi)
        data = types._child(descriptor.clients[0])
        schema = ((b"function tolerance", "NumFloat64"), (b"parameter tolerance", "NumFloat64"),
                  (b"max iterations", "NumInt32"), (b"max function calls", "NumInt32"),
                  (b"gradient tolerance", "NumFloat64"), (b"max time (sec)", "NumFloat64"))
        ni_criteria = (data.fullType().name == "Cluster" and len(raw.content) == 40 and
                       tuple((types._child(c).label, types._child(c).fullType().name)
                             for c in data.clients) == schema)
    # Dense inline scalar records in the two NI optimization libraries.
    # Check the owner, the member, all names, the wire types and byte length.
    if family == "TypeDef" and len(descriptor.clients)==1 and isinstance(raw.content,bytes):
        profiles = {
            (b"NI_Gmath.lvlib", b"cno_tuning parameters.ctl"): (
                (b"constraint weight","NumFloat64"), (b"maximum minor iterations","NumInt32")),
            (b"NI_AAL_GlobalOptimization.lvlib", b"DE_Stopping Criteria.ctl"): (
                (b"max iterations","NumInt32"),(b"max function calls","NumInt32"),(b"max time (sec)","NumFloat64")),
            (b"NI_AAL_GlobalOptimization.lvlib", b"DE_Settings.ctl"): (
                (b"population size","NumInt32"),(b"scale factor","NumFloat64"),(b"crossover probability","NumFloat64"),
                (b"bound mapping method","NumUInt16"),(b"mutation method","NumUInt16"),(b"crossover method","NumUInt16"))}
        saved=profiles.get(tuple(getattr(descriptor,"labels",()) or ()))
        if saved:
            types=HeapTypes(vi)
            record=types._child(descriptor.clients[0])
            widths={"NumInt32":4,"NumFloat64":8,"NumUInt16":2}
            def layout(index,child):
                td=types._child(child)
                if tuple(descriptor.labels)==(b"NI_AAL_GlobalOptimization.lvlib",b"DE_Settings.ctl") and index>=3:
                    methods=(b"DE_Bound Mapping Method.ctl",b"DE_Mutation Method.ctl",b"DE_Crossover Method.ctl")
                    if (index>5 or td.fullType().name!="TypeDef" or len(td.clients)!=1 or
                            tuple(td.labels)!=(b"NI_AAL_GlobalOptimization.lvlib",methods[index-3])):return None
                    td=types._child(td.clients[0])
                return td.label,td.fullType().name
            ni_criteria=(record.fullType().name=="Cluster" and len(raw.content)==sum(widths[t] for _,t in saved)
                         and tuple(layout(i,c) for i,c in enumerate(record.clients))==saved)
    if family == "TypeDef" and len(descriptor.clients) == 1 and isinstance(raw.content, bytes):
        typedef = tuple(getattr(descriptor, "labels", ()) or ())
        if typedef in ((b"SIM Diagram Parameters.ctl",), (b"NI_DAE.lvlib", b"Radau5_Parameters.ctl")):
            types = HeapTypes(vi)
            record = types._child(descriptor.clients[0])
            require(record.fullType().name == "Cluster", "panel_default", "Expected model parameters.", location)
            params = [types._child(c) for c in record.clients]
            if len(typedef) == 1:
                require(len(params) == 10 and params[5].fullType().name == "TypeDef" and len(params[5].clients) == 1
                        and tuple(params[5].labels) == (b"SIM Continuous Solvers.ctl",),
                        "panel_default", "Expected continuous solver parameter.", location)
                params[5] = types._child(params[5].clients[0])
                names = (b"Initial Time", b"Final Time", b"Time Step", b"Absolute Tolerance", b"Relative Tolerance",
                         b"Continuous Solver", b"Discrete Time Step", b"Minimum Time Step", b"Maximum Time Step", b"Initial Time Step")
                enum = (b"Runge-Kutta 1 (Euler)", b"Runge-Kutta 2", b"Runge-Kutta 3", b"Runge-Kutta 4",
                        b"Runge-Kutta 23 (variable)", b"Runge-Kutta 45 (variable)", b"BDF (variable)",
                        b"Adams-Moulton (variable)", b"Rosenbrock (variable)", b"Discrete States Only")
                ni_criteria = (tuple(p.label for p in params) == names and len(raw.content) == 74 and
                    all(p.fullType().name == ("UnitUInt16" if i == 5 else "NumFloat64") for i,p in enumerate(params))
                    and tuple(v.label for v in params[5].values) == enum and int.from_bytes(raw.content[40:42],"big") < len(enum))
            else:
                names = (b"initial time", b"final time", b"Absolute Tolerance", b"Relative Tolerance", b"minimum time step",
                         b"maximum time step", b"initial time step")
                valid = tuple(p.label for p in params) == names
                cursor = 0
                for i,p in enumerate(params):
                    if i in (2,3):
                        valid = (valid and p.fullType().name == "Array" and len(p.dimensions) == 1
                                 and len(p.clients) == 1 and types._child(p.clients[0]).fullType().name == "NumFloat64"
                                 and cursor+4 <= len(raw.content))
                        if not valid:break
                        size = int.from_bytes(raw.content[cursor:cursor+4], "big")
                        valid = size <= vi.po.array_data_limit
                        cursor += 4+8*size
                    else:
                        valid = valid and p.fullType().name == "NumFloat64"
                        cursor += 8
                ni_criteria = valid and cursor == len(raw.content)
    if family == "Cluster" and len(descriptor.clients) == 3 and isinstance(raw.content, bytes) and len(raw.content) == 20:
        types = HeapTypes(vi)
        axes = [types._child(c) for c in descriptor.clients]
        if (tuple(x.fullType().name for x in axes) == ("NumFloat64", "NumFloat64", "NumInt32")
                and tuple(x.label for x in axes) in ((b"initial t", b"final t", b"# of t-points"),
                        (b"start x", b"end x", b"# of x-points"), (b"start y", b"end y", b"# of y-points"))):
            dense_record = True
    require(isinstance(raw.content, bytes) and (waveform or fixed or typed_integer or dense_record or ni_criteria or family in TYPES or
            family in ("Array", "NumFloatExt", "UnitFloat64", "UnitFloatExt", "NumComplex64", "NumComplex128")), "panel_default",
            f"No verified inline panel default reader for {family}.", location)
    payload = raw.content
    if family == "UnitFloat64":
        require(len(payload) == 8, "panel_default", "The saved Double with units requires exactly eight bytes.", location)
    if family == "UnitFloatExt":
        require(len(payload) == 16, "panel_default", "An extended default with units requires one binary128 value.", location)
        word = int.from_bytes(payload, "big")
        require(((word >> 112) & 0x7fff) != 0x7fff and not (word & ((1 << 49) - 1)),
                "physical_precision", "The saved value is outside finite exact F80.", location)
    if fixed:
        value_bytes = 8 + int(fixed[2])
        # FPHb also stores the tested signed 32.16 word with a status byte in
        # a sixteen-byte native slot. Only the first nine bytes form the value.
        # DFDS and other formats still follow their exact existing reader.
        padded = fixed == (32, 16, True, True) and len(payload) == 16
        require(len(payload) == value_bytes or padded, "panel_fixed_point_default",
                "The saved fixed-point default has an unqualified byte layout.", location)
        payload = payload[:value_bytes]
    if family == "Array":
        dtype = HeapTypes(vi).descriptor(descriptor, location)
        widths = {"bool": 1, "i8": 1, "u8": 1, "i16": 2, "u16": 2, "i32": 4, "u32": 4,
                  "i64": 8, "u64": 8, "f32": 4, "f64": 8}
        width = 16 if dtype == "array<f80>" else widths.get(dtype.removeprefix("array:"))
        count = int.from_bytes(raw.content[:4], "big")
        if dtype == "array:string":
            # Inline rank-one Strings carry a 32-bit byte length per element.
            # Preflight the complete span before letting the typed reader allocate.
            offset = 4
            require(offset <= len(payload) and count <= min(vi.po.array_data_limit, (len(payload) - offset) // 4),
                    "panel_default", "Incomplete inline String array dimension.", location)
            for _ in range(count):
                require(offset + 4 <= len(payload), "panel_default", "Truncated String length.", location)
                offset += 4 + int.from_bytes(payload[offset:offset + 4], "big")
                require(offset <= len(payload), "panel_default", "Truncated inline String.", location)
            require(offset == len(payload), "panel_default", "Unexpected trailing bytes in String array.", location)
        else:
            require((dtype.startswith("array:") or dtype == "array<f80>") and width is not None and count <= vi.po.array_data_limit
                    and len(raw.content) == 4 + count * width, "panel_default",
                    "The inline array must contain a complete rank-one scalar payload.", location)
    stream = ExactRead(payload)
    record = LVdatafill.newDataFillObjectWithTD(vi, (b"FPHb", 0), -1, 0, descriptor, vi.po)
    record.initWithRSRC(stream)
    require(stream.tell() == len(payload), "panel_default",
            "The inline panel default contains unread bytes.", location)
    return record


def read_widgets(vi, types):
    from import_labview_panel import panel_widget

    root = field(heap_root(vi, b"FPHb"), "root", "FPHb")
    pane = field(root, "paneHierarchy", "FPHb")
    require(kind(pane) == "pane", "panel_pane", "The profile requires one panel pane.", "FPHb")
    order = [identity(item, "FPHb/ddoList") for item in members(root, "ddoList", "FPHb")]
    defaults = panel_defaults(vi, types, order)
    widgets = {}
    for item in members(pane, "zPlaneList", "FPHb"):
        uid = identity(item, "FPHb")
        location = f"FPHb/uid:{uid}"
        require(kind(item) == "fPDCO" and uid not in widgets, "panel_object",
                "The panel contains an unsupported object or duplicate UID.", location)
        body = field(item, "ddo", location)
        dtype = types.of(item, location)
        role = "indicator" if flags(item, location) & 1 else "control"
        if (dtype in ("variant", "path", "timestamp", "f80", "fxp", "c32", "c64")
                or (kind(body) == "stdRing" and dtype in ("u16", "i32"))
                or dtype.startswith(("cluster<", "ref<", "map<", "enum<", "array<"))):
            descriptor = types.heap(item, "typeDesc", location)
            require(types.of(body, location) == dtype, "panel_type",
                    "The panel and diagram-facing type descriptors disagree.", location)
            if defaults:
                require(uid in defaults and defaults[uid][2] == role and
                        types.describe(defaults[uid][0], location).representation() ==
                        types.describe(descriptor, location).representation(),
                        "default_type", "The stored default belongs to another role or type.", location)
                stored = defaults[uid][1]
            else:
                stored = inline_panel_default(vi, item, descriptor, location)
            native = panel_widget(uid, body, descriptor, stored, role, types, vi.textEncoding)
            if native["valueType"].startswith("cluster:"):
                require(types.describe(descriptor, location).native_type(vi.textEncoding) == dtype,
                        "panel_type", "The cluster display needs an unambiguous ordered field schema.", location)
            else:
                from import_labview_bundle import panel_terminal_type
                require(panel_terminal_type(native) == dtype, "panel_type", "The widget lost its source type.", location)
            widgets[uid] = Widget(uid, native["label"], dtype, role, rect(body, "bounds", location),
                                  None, panel_declaration=native, cluster_fields=types.scalar_cluster_fields(descriptor, location))
            continue
        family = {"string": "stdString", "bool": "stdBool"}.get(dtype, "stdNum")
        if dtype.startswith("array:"):
            family = "indArr"
        elif dtype.startswith("set<"):
            family = "Class0185"
        waveform = None
        if kind(body) == "stdGraph":
            waveform = waveform_display(body, dtype, role, location, vi.textEncoding, types)
        else:
            require(kind(body) == family, "panel_widget", f"Unsupported display class '{kind(body)}'.", location)
        require(types.of(body, location) == dtype, "panel_type",
                "The panel object and its display type disagree.", location)
        parts = members(body, "partsList", location)
        labels = [part for part in parts if kind(part) == "label" and number(part, "partID", location) == 16]
        require(len(labels) == 1, "panel_label", "The widget has no unique readable label.", location)
        label_bytes = field(field(labels[0], "textRec", location), "text", location).content
        require(isinstance(label_bytes, bytes) and len(label_bytes) <= 512, "panel_label",
                "The saved panel label is missing or exceeds 512 bytes.", location)
        name = label_bytes.decode(vi.textEncoding)
        value = implicit_value(dtype)
        if uid in defaults:
            descriptor, data, default_role = defaults[uid]
            require(types.descriptor(descriptor, location) == dtype and default_role == role,
                    "default_type", "The data-space role or type disagrees with the panel heap.", location)
            stored = data
        else:
            descriptor = types.heap(item, "typeDesc", location)
            stored = inline_panel_default(vi, item, descriptor, location)
        if (role == "indicator" and kind(body) == "stdNum" and dtype == "f64" and stored is not None
                and type(stored.value) is float and math.isinf(stored.value)):
            native = panel_widget(uid, body, descriptor, stored, role, types, vi.textEncoding)
            widgets[uid] = Widget(uid, name, dtype, role, rect(body, "bounds", location), None, panel_declaration=native)
            continue
        if stored is not None:
            value = data_value(stored, dtype, types, location, widget_string=True)
        widgets[uid] = Widget(uid, name, dtype, role, rect(body, "bounds", location), value, waveform)
    require(len(order) == len(widgets) and set(order) == widgets.keys(), "panel_coverage",
            "Panel references and objects do not match.", "FPHb/ddoList")
    return widgets


def ring_literal(uid, descriptor, display, dtype, types, major, location):
    from import_labview_panel import saved_ring_items
    from import_labview_source_diagram import _zero_ring_item_table
    family = {"u16": "NumUInt16", "i32": "NumInt32"}[dtype]
    require(types.of(display, location) == dtype
            and not members(display, "ringDisabledIndicies", location, optional=True),
            "constant_ring", "The Ring display type or disabled items are not supported.", location)
    raw = field(descriptor, "ConstValue", location).content
    width = int(dtype[1:]) // 8
    padded = raw == bytes(width + 1)
    if padded:
        require(major == 20 and _zero_ring_item_table(display, location) is not None,
                "constant_ring", "Unverified padded Ring zero.", location)
    selected = decode_constant_value(raw, dtype, location)
    result = saved_ring_items(display, family, selected, types.encoding, location)
    require(result is not None, "constant_ring", "Missing or ambiguous Ring catalogue.", location)
    items, _, index = result
    require(len(items) <= 4096 and all(item["value"] >= 0 for item in items)
            and (not padded or index == 0), "constant_ring", "Unrepresentable Ring selection.", location)
    return {"id": f"lv-constant-{uid}", "kind": "primitive", "label_visible": False,
            "type": "frog.studio.numeric.ring_constant", "palette_catalog_id": "numeric.ring_constant",
            "value_type": dtype, "ring_constant": {"selected_value": selected, "allow_undefined_values": False,
                "items": [{k: item[k] for k in ("id", "label", "value")} for item in items]}}


class DiagramReader:
    def __init__(self, vi, types, widgets):
        self.major_version = vi.getFileVersion()["major"]
        self.types = types
        self.widgets = widgets
        self.definitions = {}
        for item in one_section(vi, b"BDHb").objects:
            if item.getScopeInfo() == LVheap.NODE_SCOPE.TagClose or kind(item) is None:
                continue
            uid = item.attribs.get(LVheap.attributeNameToId("uid"))
            if uid is None:
                continue
            require(uid not in self.definitions, "heap_uid", "Duplicate source object UID.", f"BDHb/uid:{uid}")
            self.definitions[uid] = item
        self.diagrams = {}
        self.nodes = {}
        self.terms = {}
        self.signal_uids = set()
        self.boundary_descriptors = {}

    def resolve(self, item, location):
        uid = identity(item, location)
        result = self.definitions.get(uid)
        require(result is not None and (kind(item) is None or item is result), "heap_reference",
                f"Unable to resolve source UID {uid}.", location)
        return result

    def read_terminal(self, item, diagram, owner, owner_kind, location):
        uid = identity(item, location)
        location += f"/term:{uid}"
        require(uid not in self.terms and kind(item) in {"term", "fPTerm"}, "terminal",
                "The source terminal has an unsupported class or duplicate UID.", location)
        binding = field(item, "dco", location)
        binding_uid = identity(binding, location)
        terminal_flags = flags(item, location)
        if kind(item) == "fPTerm":
            widget = self.widgets.get(binding_uid)
            require(widget is not None and kind(binding) is None, "panel_reference",
                    "The diagram terminal does not resolve to a panel widget.", location)
            require(bool(terminal_flags & 0x8000) == (widget.role == "indicator"), "panel_direction",
                    "The panel and diagram directions differ.", location)
            term = Terminal(uid, kind(item), diagram, owner, terminal_flags, widget.dtype, "fPDCO",
                            binding_uid, rect(item, "bounds", location), None, 0, None, None, widget.cluster_fields)
        else:
            descriptor = self.resolve(binding, location)
            binding_kind = kind(descriptor)
            require(binding_kind in TERM_BINDINGS or (owner_kind == "exprNode" and binding_kind == "bDDCO")
                    or (owner_kind == "fBox" and binding_kind == "fBoxDCO")
                    or (owner_kind in FORMAT_NODES and binding_kind == owner_kind + "Arg"), "terminal_descriptor",
                    f"Unsupported terminal descriptor '{binding_kind}'.", location)
            dtype = self.types.of(descriptor, location)
            saved_dtype = None
            if self.types.waveform_attributes and "variant" in dtype:
                td = self.types.heap(descriptor, "typeDesc", location)
                schema = self.types.describe(td, location)
                original = schema.native_type(self.types.encoding)
                if original and original != schema.native_type(self.types.encoding, waveform_attributes=True):
                    saved_dtype = original
            if binding_kind == "lpTun" and flags(descriptor, location) & 0x01000000 and owner_kind == "sRN":
                if dtype.startswith("array:"):
                    dtype = dtype[6:]
                else:
                    # HeapTypes.descriptor emits rank-one arrays of structured values in canonical form.
                    require(dtype.startswith("array<") and dtype.endswith(">")
                            and not dtype.endswith((",rank=2>", ",rank=3>")), "loop_tunnel_type",
                            "An indexing tunnel must connect a rank-one Array to its element.", location)
                    dtype = dtype[len("array<"):-1]
                if saved_dtype is not None:
                    saved_dtype = saved_dtype[len("array<"):-1]
            value = None
            position = rect(descriptor, "termBounds", location, optional=True)
            if binding_kind == "fBoxDCO":
                label = field(descriptor, "vblName", location)
                require(kind(label) == "textHair", "formula_variable", "Missing Formula Box name.", location)
                value = text(field(label, "text", location).content, location)
            elif binding_kind == "bDConstDCO":
                display = field(descriptor, "ddo", location)
                if dtype.startswith("array:"):
                    require(empty_numeric_array_element(self.types, descriptor, display, location),
                            "constant_type", "Only a decoded empty rank-one numeric array literal is supported.", location)
                    value = []
                elif kind(display) == "stdRing" and dtype in ("u16", "i32"):
                    value = ring_literal(uid, descriptor, display, dtype, self.types, self.major_version, location)
                elif dtype.startswith("enum<"):
                    from import_labview_editable import saved_enum_literal
                    from import_labview_source_diagram import _zero_ring_item_table
                    enums = {}
                    schema = self.types.describe(self.types.heap(descriptor, "typeDesc", location), location)
                    require(schema.native_type(self.types.encoding, enums) == dtype and dtype in enums,
                            "constant_type", "The Enum literal has no exact source domain.", location)
                    raw = field(descriptor, "ConstValue", location).content
                    value = saved_enum_literal(uid, enums[dtype], raw, _zero_ring_item_table(display, location),
                                               self.types.encoding, location)
                    require(value is not None, "constant_type", "The Enum literal is outside its domain.", location)
                elif dtype.startswith("cluster<"):
                    td = self.types.heap(descriptor, "typeDesc", location)
                    require(td.fullType().name == "Cluster", "cluster_literal",
                            "This Cluster literal requires its underlying saved field layout.", location)
                    raw = field(descriptor, "ConstValue", location).content
                    require(isinstance(raw,bytes), "cluster_literal", "Missing Cluster literal payload.", location)
                    stream = ExactRead(raw)
                    value = []
                    schema = self.types.describe(td, location)
                    encoding = self.types.encoding
                    field_ids = schema.cluster_ids(encoding)
                    require(field_ids is not None and schema.native_type(encoding) == dtype,
                            "cluster_literal", "The saved Cluster fields do not match the decoded type.", location)
                    for client, member, field_id in zip(td.clients, schema.children, field_ids, strict=True):
                        member_type = self.types._child(client)
                        member_dtype = self.types.descriptor(member_type, location)
                        require(member_dtype in TYPES.values(), "cluster_literal",
                                "The saved Cluster literal requires a scalar field codec.", location)
                        if member_dtype == "string":
                            length = stream.read(4)
                            count = int.from_bytes(length, "big")
                            require(count <= len(raw) - stream.tell(), "cluster_literal",
                                    "The string field exceeds the saved Cluster literal.", location)
                            encoded = length + stream.read(count)
                        else:
                            encoded = stream.read(1 if member_dtype == "bool" else int(member_dtype[1:])//8)
                        label = member.field_label()
                        name = label.decode(encoding) if label else ""
                        value.append((field_id, name, member_dtype, decode_constant_value(encoded, member_dtype, location)))
                    tail = stream.read()
                    if tail:
                        display_td = self.types.heap(display, "typeDesc", location)
                        require(self.major_version == 20 and kind(display) == "stdClust" and tail == b"\x00"
                                and not any(raw) and display_td.fullType() == td.fullType()
                                and [c.index for c in td.clients] == [c.index for c in display_td.clients],
                                "cluster_literal", "Unread bytes in Cluster literal.", location)
                else:
                    require(dtype in TYPES.values(), "constant_type", f"Unsupported literal type '{dtype}'.", location)
                    value = constant_value(descriptor, dtype, location)
                position = rect(display, "bounds", location)
            if binding_kind in BOUNDARIES:
                self.boundary_descriptors[binding_uid] = descriptor
            cluster_fields = (self.types.scalar_cluster_fields(self.types.heap(descriptor, "typeDesc", location), location)
                              if dtype.startswith("cluster<") else ())
            term = Terminal(uid, kind(item), diagram, owner, terminal_flags, dtype, binding_kind,
                            binding_uid, position, value, flags(descriptor, location),
                            optional_number(descriptor, "parmIndex", location),
                            optional_number(descriptor, "override", location), cluster_fields, saved_dtype)
        self.terms[uid] = term
        return uid

    def read_node(self, item, diagram, depth):
        uid = identity(item, "BDHb")
        location = f"BDHb/uid:{uid}"
        category = kind(item)
        require(uid not in self.nodes and category in STRUCTURES | EXPANDABLE_NODES | FORMAT_NODES | {"sRN", "prim", "exprNode", "fBox"},
                "diagram_node", f"Unsupported or repeated diagram node '{category}'.", location)
        self.nodes[uid] = None
        terms = tuple(self.read_terminal(self.resolve(term, location), diagram, uid, category, location)
                      for term in members(item, "termList", location, optional=category == "flatSequence"))
        frame_nodes = [self.resolve(frame, location)
                       for frame in members(item, "sequenceList", location, optional=category != "flatSequence")]
        require(all(kind(frame) == "sequenceFrame" for frame in frame_nodes) and
                bool(frame_nodes) == (category == "flatSequence"), "diagram_regions",
                "The sequence contains an unsupported or missing frame.", location)
        frames = tuple(self.read_node(frame, diagram, depth) for frame in frame_nodes)
        regions = tuple(self.read_diagram(self.resolve(region, location), depth + 1)
                        for region in members(item, "diagramList", location, optional=category not in {"sequenceFrame", "forLoop", "select", "whileLoop"}))
        valid_regions = (len(regions) in {2, 3} if category == "select" else
                         len(regions) == int(category in {"sequenceFrame", "forLoop", "whileLoop"}))
        require(valid_regions,
                "diagram_regions", "The diagram regions do not match their structure.", location)
        primitive = None
        if category == "prim":
            primitive = primitive_code(item, location)
            if primitive == CREATE_USER_EVENT:
                schemas = {}
                for terminal_id in terms:
                    terminal = self.terms[terminal_id]
                    slot = terminal.parameter or 0
                    if slot not in (0, 8):
                        continue
                    descriptor = self.definitions.get(terminal.binding_uid)
                    require(descriptor is not None and terminal.binding_kind == "parm" and slot not in schemas,
                            "user_event_template", "Cannot identify the user event type terminals.", location)
                    td = self.types.heap(descriptor, "typeDesc", location)
                    schemas[slot] = self.types.describe(td, location)
                issue = event_template_issue(schemas.get(0), schemas.get(8))
                if issue:
                    raise ProfileRefusal("user_event_template", issue, location)
        operands = ()
        result = None
        cluster_fields = ()
        if category == "cpdArith":
            fields = {tag(k) for k in item.childs if k.getScopeInfo() != LVheap.NODE_SCOPE.TagClose}
            require(fields <= {"objFlags", "termList", "bounds", "shortCount", "clumpNum", "dcoList", "dcoAgg"},
                    "compound_mode", "Unqualified saved configuration on Compound Arithmetic.", location)
        if category in EXPANDABLE_NODES:
            operands = tuple(identity(operand, location) for operand in members(item, "dcoList", location))
            aggregate = field(item, "dcoAgg", location)
            result = identity(aggregate, location)
            if category in {"mux", "demux"}:
                td = self.types.heap(self.resolve(aggregate, location), "typeDesc", location)
                if self.types.is_date_record(td, self.types.native_type(td, location)):
                    cluster_fields = DATE_TYPES
                else:
                    require(td.fullType().name == "Cluster", "cluster_type",
                            "The aggregate terminal must have a Cluster descriptor.", location)
                    cluster_fields = tuple(self.types.descriptor(self.types._child(child), location) for child in td.clients)
        if category == "aBuild":
            incoming = [self.terms[term].binding_uid for term in terms if not self.terms[term].source]
            outgoing = [self.terms[term].binding_uid for term in terms if self.terms[term].source]
            require(len(operands) == len(set(operands)) == len(incoming) and set(operands) == set(incoming)
                    and outgoing == [result], "array_bindings",
                    "The array operand order or aggregate does not match the declared terminals.", location)
        expression = None
        if category == "fBox":
            record = field(item, "formula", location)
            require(kind(record) == "textHair", "formula_source", "Missing Formula Box text.", location)
            expression = text(field(record, "text", location).content, location)
        elif category == "exprNode":
            label = field(item, "textNodeLabel", location)
            record = field(label, "textRec", location)
            expression = text(field(record, "text", location).content, location)
        self.nodes[uid] = Node(uid, category, diagram, rect(item, "bounds", location), terms,
                               regions, frames, primitive, flags(item, location), operands, result, cluster_fields, expression)
        return uid

    def read_signal(self, signal, diagram, used_inputs):
        uid = identity(signal, "BDHb")
        location = f"BDHb/uid:{uid}"
        require(kind(signal) == "signal" and uid not in self.signal_uids,
                "signal", "The entry is not a unique source signal.", location)
        state = number(signal, "state", location)
        self.signal_uids.add(uid)
        terminals = [self.terms.get(identity(term, location)) for term in members(signal, "termList", location)]
        require(len(terminals) >= 2 and all(term is not None and term.diagram == diagram for term in terminals),
                "signal_scope", "A signal crosses an unresolved diagram boundary.", location)
        sources = [term for term in terminals if term.source]
        targets = [term for term in terminals if not term.source]
        if any(term.waveform_source_type is not None for term in terminals):
            require(len({term.waveform_source_type for term in terminals}) == 1, "waveform_signal_type",
                    "The saved Waveform carriers disagree on their original type.", location)
        # LV marks an integral wire coerced at the input to floating Divide.
        # Admit the flag only on the decoded operation, direction and representation.
        coerced_divide = any(term.flags & 0x40000 and term.dtype == "i32" and term.binding_kind == "parm"
                             and self.nodes[term.owner].primitive == (1053, 106) for term in targets)
        boolean_count = (
            self.major_version == 20 and len(sources) == 1 and len(targets) == 1
            and sources[0].binding_kind == targets[0].binding_kind == "parm"
            and sources[0].dtype == targets[0].dtype == "i16"
            and targets[0].flags & 0x40000
            and self.nodes[sources[0].owner].primitive == (1167, 69)
            and self.nodes[targets[0].owner].primitive == (1050, 103)
        )
        # A byte extracted from a String may be widened at an I32 Add input.
        # The structured projection checks the complete signature and emits the cast.
        byte_add = (
            self.major_version == 20 and len(sources) == 1 and len(targets) == 1
            and sources[0].binding_kind == "aIDCO" and targets[0].binding_kind == "parm"
            and sources[0].dtype == targets[0].dtype == "u8"
            and targets[0].flags & 0x40000
            and self.nodes[targets[0].owner].primitive == (1050, 103)
        )
        require(state in (1, 33) or state in (17, 49) and (coerced_divide or boolean_count or byte_add), "signal_state",
                "The saved wire state is outside the verified profile.", location)
        target_ids = tuple(term.uid for term in targets)
        require(len(sources) == 1 and targets and len(set(target_ids)) == len(target_ids)
                and not used_inputs.intersection(target_ids),
                "signal_topology", "The signal requires one producer and distinct, unclaimed consumers.", location)
        for target in targets:
            require(sources[0].dtype == target.dtype or positional_cluster_wire(sources[0], target),
                    "signal_type", f"Terminal {sources[0].uid} ({sources[0].dtype}) is incompatible with "
                    f"terminal {target.uid} ({target.dtype}).", location)
        used_inputs.update(target_ids)
        return Signal(uid, sources[0].uid, target_ids)

    def read_diagram(self, item, depth):
        uid = identity(item, "BDHb")
        location = f"BDHb/uid:{uid}"
        require(depth <= 16 and uid not in self.diagrams and kind(item) == "diag", "diagram_region",
                "The diagram is ambiguous or exceeds the supported depth.", location)
        self.diagrams[uid] = None
        listed = [self.resolve(child, location) for child in members(item, "nodeList", location)]
        drawing = [self.resolve(child, location) for child in members(item, "zPlaneList", location)]
        sequences = [node for node in drawing if kind(node) == "flatSequence"]
        composed = [self.read_node(node, uid, depth) for node in sequences]
        frames = {frame for node in composed for frame in self.nodes[node].frames}
        require(len({identity(node, location) for node in listed}) == len(listed) and
                frames == {identity(node, location) for node in listed if kind(node) == "sequenceFrame"},
                "frame_reference", "The sequence contents and diagram node list disagree.", location)
        normal = [self.read_node(node, uid, depth) for node in listed if kind(node) != "sequenceFrame"]
        drawn = [identity(node, location) for node in drawing]
        visible = set(composed)
        visible.update(node for node in normal if self.nodes[node].kind != "sRN")
        visible.update(term for node in normal if self.nodes[node].kind == "sRN" for term in self.nodes[node].terms
                       if self.terms[term].binding_kind in {"fPDCO", "bDConstDCO", "lCnt", "lTst"})
        require(len(drawn) == len(set(drawn)) and set(drawn) == visible, "diagram_coverage",
                "Diagram nodes, terminals and visible source objects disagree.", location)
        used_inputs = set()
        signals = tuple(self.read_signal(self.resolve(signal, location), uid, used_inputs)
                        for signal in members(item, "signalList", location, optional=True))
        self.diagrams[uid] = Diagram(uid, tuple(normal + composed), signals)
        return uid

    def read_boundaries(self):
        boundaries = {}
        for uid, descriptor in self.boundary_descriptors.items():
            location = f"BDHb/uid:{uid}"
            category = kind(descriptor)
            owner = descriptor.parent
            while owner is not None and kind(owner) not in STRUCTURES:
                owner = owner.parent
            require(owner is not None, "boundary_owner", "A boundary descriptor has no structure owner.", location)
            node = self.nodes.get(identity(owner, location))
            if node and node.kind in {"select","whileLoop"}:
                # The shared region reader verifies all per-frame faces (a Case
                # tunnel has one interior terminal per arm, not one per node).
                continue
            require(node is not None and len(node.regions) == 1, "boundary_owner",
                    "The boundary's owning structure has no unique diagram.", location)
            ends = [self.terms.get(identity(item, location)) for item in members(descriptor, "termList", location)]
            require(len(ends) == (1 if category == "lCnt" else 2) and
                    all(term is not None and term.binding_uid == uid for term in ends),
                    "boundary_term", "The boundary ends do not resolve to the same descriptor.", location)
            interior = [term for term in ends if term.diagram == node.regions[0]]
            exterior = [term for term in ends if term.diagram == node.diagram and term.owner == node.uid]
            require(len(interior) == 1 and len(exterior) == len(ends) - 1,
                    "boundary_scope", "The boundary ends do not match its inner and outer diagrams.", location)
            mate = field(descriptor, "mate", location, optional=True)
            if category == "lSR":
                mate = field(descriptor, "rsrDCO", location)
            if category == "rSR":
                aliases = members(descriptor, "lsrDCOList", location)
                require(len(aliases) == 1, "register_history", "The shift register has multiple history cells.", location)
                mate = aliases[0]
            boundaries[uid] = Boundary(uid, category, node.uid, interior[0].uid,
                                       exterior[0].uid if exterior else None, interior[0].dtype,
                                       identity(mate, location) if mate is not None else None,
                                       rect(descriptor, "termBounds", location, optional=True), flags(descriptor, location))
        for boundary in boundaries.values():
            location = f"BDHb/uid:{boundary.uid}"
            if boundary.mate is not None:
                other = boundaries.get(boundary.mate)
                require(other is not None and other.mate == boundary.uid and other.dtype == boundary.dtype,
                        "boundary_mate", "The boundary mate is missing or inconsistent.", location)
        return boundaries


def decode_graph(vi):
    """Resolve the qualified source region profile through heap UIDs and VCTP types."""
    types = HeapTypes(vi)
    widgets = read_widgets(vi, types)
    reader = DiagramReader(vi, types, widgets)
    if any(kind(item) == "prim" and primitive_code(item, "BDHb") in WAVEFORM_ATTRIBUTE_PRIMITIVES
           for item in reader.definitions.values()):
        types.waveform_attributes = True
        adapted_widgets = read_widgets(vi, types)
        require(widgets == adapted_widgets, "waveform_panel",
                "The waveform-attribute profile does not change saved panel types.", "FPHb")
    root = reader.read_diagram(field(heap_root(vi, b"BDHb"), "root", "BDHb"), 0)
    boundaries = reader.read_boundaries()
    owners = {}
    resources = {}
    from import_labview_editable import (BindingTypes, _RESOURCE_PRIMITIVES, _VALUE_PRIMITIVES,
                                         cluster_array_build, formatted_string,
                                         named_cluster_operation, resource_primitive)
    mapped_primitives = _RESOURCE_PRIMITIVES.keys() | _VALUE_PRIMITIVES.keys()
    if any(n.kind in {"select", "whileLoop", "nMux", "cABuild"} | FORMAT_NODES or n.primitive in mapped_primitives
           for n in reader.nodes.values()):
        from import_labview_source_diagram import decode_source_diagram
        from import_labview_regions import project_region_owner, loop_tunnel_modes
        decoded = decode_source_diagram(vi)
        binding_types = BindingTypes(vi, waveform_attributes=types.waveform_attributes)
        modes = loop_tunnel_modes(decoded, binding_types)
        for n in decoded.nodes.values():
            if n.kind == "nMux":
                member = reader.nodes[n.uid]
                if not any(reader.terms[tid].waveform for tid in member.terms):
                    named = named_cluster_operation(n, decoded, binding_types)
                    require(named is not None, "cluster_fields", "The saved named rows do not resolve to unique typed fields.",
                             f"BDHb/uid:{n.uid}")
                    resources[n.uid] = named
                else:
                    document = f"BDHb/uid:{n.uid}"
                    row, = member.operand_bindings if len(member.operand_bindings) == 1 else (None,)
                    binding = decoded.bindings.get(row)
                    index = binding.fields.get("i") if binding else None
                    require(index is not None and index.value == 2, "waveform_build_row",
                            "Only Build Waveform with the saved Y samples row is qualified.", document)
            if n.kind == "cABuild":
                wired = {tid for sid in decoded.diagrams[n.diagram].signals for tid in decoded.signals[sid].endpoints}
                require(reader.major_version == 20 and n.flags == 0x1000, "cluster_array_form",
                        "Only the indexed LV20 Cluster Array form is supported here.", f"BDHb/uid:{n.uid}")
                translated = cluster_array_build(n, decoded, binding_types, wired, indexed_views=True)
                require(translated is not None, "cluster_array_signature",
                        "Unverified ordered Index & Bundle Cluster Array.", f"BDHb/uid:{n.uid}")
                resources[n.uid] = translated
            primitive = reader.nodes[n.uid].primitive
            if n.kind in FORMAT_NODES or primitive in mapped_primitives:
                wired = {tid for sid in decoded.diagrams[n.diagram].signals for tid in decoded.signals[sid].endpoints}
                translated = (formatted_string if n.kind in FORMAT_NODES else resource_primitive)(
                    n, decoded, binding_types, wired)
                if translated:
                    resources[n.uid] = translated
                elif n.kind in FORMAT_NODES or primitive in _RESOURCE_PRIMITIVES:
                    raise ProfileRefusal("resource_signature", "Unverified resource operation or element type.", f"BDHb/uid:{n.uid}")
            if n.kind in {"select","whileLoop"}:
                target, endpoints, notes = project_region_owner(decoded, n, dict.fromkeys(n.regions), binding_types, loop_modes=modes)
                owners[n.uid] = (target, endpoints, notes)
    return Graph(root, reader.diagrams, reader.nodes, reader.terms, boundaries, widgets, owners, resources)
