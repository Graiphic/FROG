# SPDX-License-Identifier: Apache-2.0
"""Import editable source graphs, retaining unsupported operations and their real terminals."""

from dataclasses import asdict
from collections import Counter, defaultdict
from functools import cache
import base64
import json
import os
from pathlib import Path
import struct

from pylabview import LVmisc
from import_labview_interfaces import ExactRead, InterfaceTypes, physical_unit, read_connector
from import_labview_panel import project_panel, resource_payload, unbound_reference
from import_labview_profile import (ATTR_UID, TYPES, ProfileRefusal, bounds, convert_constant, decode_constant_value, diagram_constant_value,
                                    field, heap_root, identity, items, kind, projection_requirement_diagnostics, require,
                                    vi_document_path)
from import_labview_regions import (NATIVE_TERMINALS, STRUCTURE_KINDS, _terminal_record, event_control_displays,
                                   loop_tunnel_modes, panel_close_responses, project_region_owner, unwired_panel_close_data,
                                   value_change_data)
from import_labview_structured import (OPERATIONS, append_ports, boundary_port, empty_array_constant, matches_operation_types,
                                       operation, result_binding, structure, user_event_priority_conversion)
from import_labview_source_diagram import decode_source_diagram, is_app_kind_read, is_quit_application, merge_error_ports
from import_labview_bundle import Bundle, ByteArrayChecksum, IndexedArrayUpdate, RgbToColor, member_presentation, panel_terminal_type, project_calls, resolve_bundle
from import_labview_bundle import SGL_CALIBRATION_OPERATIONS
from import_labview_classes import clocked_value_member, private_field_nodes


def draft_diagram():
    return {"nodes": [], "edges": [], "zoom_percent": 100}


def source_field(record):
    saved = {key: value for key, value in (("tag", record.tag), ("class", record.kind), ("uid", record.uid),
                                           ("value", record.value)) if value is not None}
    if record.payload is not None:
        saved["data_base64"] = base64.b64encode(record.payload).decode("ascii")
    if record.children:
        saved["children"] = [source_field(child) for child in record.children]
    return saved


def source_binding(binding):
    record = {"class": binding.kind, "resource": binding.resource, "source_type_id": binding.type_id,
              "source_type": binding.type_kind, "source_type_code": binding.type_code,
              "fields": {key: source_field(value) for key, value in binding.fields.items()}}
    if binding.physical_dimensions is not None:
        record["physical_dimensions"] = [{"base_id": base, "exponent": exponent}
                                         for base, exponent in binding.physical_dimensions]
    literal = binding.fields.get("ConstValue")
    if (binding.type_kind in {"NumFloatExt", "UnitFloatExt"} and literal and
            literal.payload is not None and len(literal.payload) == 16):
        # JSON numbers can lose low significand bits in consumers of the import report.
        record["fields"]["ConstValue"]["exact_decimal"] = str(LVmisc.readQuadFloat(ExactRead(literal.payload)))
    return record


def layout(rectangle, width=72, height=32):
    if rectangle is None:
        return bounds(0, 0, width, height)
    x, y, right, bottom = rectangle
    return bounds(x, y, max(right - x, width), max(bottom - y, height))


class BindingTypes:
    def __init__(self, vi, *, waveform_attributes=False):
        self.table = InterfaceTypes(vi)
        self.encoding = vi.textEncoding
        self.cache = {}
        self.enums = {}
        self.waveform_attributes = waveform_attributes

    def schema(self, binding):
        if binding is None or binding.type_id is None:
            return None
        index = binding.type_id
        if index not in self.cache:
            schema = None
            if 1 <= index <= self.table.slice.tdCount:
                descriptor = self.table.consolidated.getTopType(self.table.slice.indexShift + index - 1)
                schema = self.table.describe(descriptor, binding.uid)
            self.cache[index] = schema
        return self.cache[index]

    def __call__(self, binding):
        schema = self.schema(binding)
        if schema is None:
            return "unknown"
        field = schema.single_user_event_field()
        if field:
            source_type = field.native_type(self.encoding, self.enums)
            if source_type:
                return f'ref<"frog.events.registration",cluster<"source_1:user_event":{source_type}>>'
        return schema.native_type(self.encoding, self.enums,
                                  waveform_attributes=self.waveform_attributes) or "unknown"


def named_cluster_fields(schema, prefix, encoding, id_prefix=()):
    # NI's saved row index counts nested Cluster fields in preorder. Arrays,
    # resources and their element descriptors occupy a single field.
    while schema and schema.family == "TypeDef" and len(schema.children) == 1:
        schema = schema.children[0]
    if not schema or schema.family != "Cluster":
        return
    labels = [child.field_label() for child in schema.children]
    ids = schema.cluster_ids(encoding) or [f"element{i}" for i in range(1, len(labels) + 1)]
    counts = Counter(labels)
    for child, label, key in zip(schema.children, labels, ids, strict=True):
        path = (*prefix, label.decode(encoding)) if prefix is not None and label and counts[label] == 1 else None
        id_path = (*id_prefix, key)
        yield child, path, id_path
        yield from named_cluster_fields(child, path, encoding, id_path)


def named_cluster_operation(node, graph, types):
    if node.kind != "nMux" or not {"dcoAgg", "dcoList"} <= node.fields.keys():
        return None
    aggregate_id = node.fields["dcoAgg"].uid
    rows = [row.uid for row in node.fields["dcoList"].children]
    terms = [graph.terminals[uid] for uid in node.terminals]
    aggregate_terms = [term for term in terms if term.binding == aggregate_id]
    directions = {term.direction for term in aggregate_terms}
    write = directions == {"source", "sink"}
    if len(directions) != len(aggregate_terms) or not (write or directions == {"sink"}):
        return None
    fields = {term.binding: term for term in terms if term.binding != aggregate_id}
    if not rows or set(rows) != fields.keys() or len(fields) != len(rows) or len(terms) != len(rows) + len(aggregate_terms):
        return None
    aggregate = graph.bindings.get(aggregate_id)
    if not aggregate or aggregate.kind != "nmxDCO":
        return None
    source_fields = list(named_cluster_fields(types.schema(aggregate), (), types.encoding))
    node_id = f"lv-node-{node.uid}"
    ports = {term.uid: (node_id, "result" if term.direction == "source" else "cluster") for term in aggregate_terms}
    paths = []
    names = []
    for row, binding_id in enumerate(rows, 1):
        binding, term = graph.bindings.get(binding_id), fields[binding_id]
        if not binding or binding.kind != "nmxDCO" or term.direction != ("sink" if write else "source"):
            return None
        index = binding.fields["i"].value if "i" in binding.fields else 0
        if type(index) is not int or not 0 <= index < len(source_fields):
            return None
        field, path, id_path = source_fields[index]
        saved = types.schema(binding)
        if (not path or not saved or not field.native_type(types.encoding) or
                field.representation(include_label=True) != saved.representation(include_label=True)):
            return None
        if write and any(list(id_path[:len(previous)]) == previous or previous[:len(id_path)] == list(id_path)
                         for previous in paths):
            # Concurrent writes to the same field or an ancestor need explicit
            # precedence. Keep that source operation available for review.
            return None
        paths.append(list(id_path))
        names.append(".".join(path))
        ports[term.uid] = (node_id, f"element{row}")
    op = "cluster.bundle_by_name" if write else "cluster.unbundle_by_name"
    return ({"id": node_id, "kind": "primitive", "type": "frog.studio." + op,
             "palette_catalog_id": op, "cluster_function_terminals": len(paths),
             "cluster_field_names": names, "cluster_field_id_paths": paths,
             "label_visible": False}, ports)


def enum_literal(uid, domain, scalar, labels, selected):
    if not 0 <= selected < len(labels):
        return None
    return {"id": f"lv-constant-{uid}", "kind": "primitive", "label_visible": False,
            "type": "frog.studio.numeric.enum_constant", "palette_catalog_id": "numeric.enum_constant",
            "value_type": scalar, "enum_constant": {"domain_id": domain, "selected_value": selected,
            "items": [{"id": f"lv-ordinal-{i}", "value": i, "label": name} for i, name in enumerate(labels)]}}


def timestamp_literal(uid, data):
    if not isinstance(data, bytes) or len(data) != 16:
        return None
    ticks = int.from_bytes(data, "big", signed=True)
    scale = 1 << 64
    seconds = ticks / scale
    numerator, denominator = seconds.as_integer_ratio()
    if numerator * scale != ticks * denominator:
        return None  # The current Studio constant stores binary64 seconds.
    return {"id": f"lv-constant-{uid}", "kind": "primitive", "type": "frog.studio.timestamp.constant",
            "palette_catalog_id": "timestamp.constant", "label_visible": False,
            "value_type": "timestamp", "text": repr(seconds)}


def saved_enum_literal(uid, choices, data, zero_table, encoding, location):
    domain, scalar, labels = choices
    width = int(scalar[1:]) // 8
    if width in (2, 4) and data == bytes(width + 1) and zero_table is not None:
        # The selected display item and its ordered Pascal-string table
        # independently corroborate the padded encoding of ordinal zero.
        entries = [label.encode(encoding) for label in labels]
        if all(len(entry) <= 255 for entry in entries):
            table = b"".join(bytes([len(entry)]) + entry for entry in entries)
            if table == zero_table:
                data = data[:width]
    selected = decode_constant_value(data, scalar, location)
    return enum_literal(uid, domain, scalar, labels, selected)


def constant(uid, binding, types):
    dtype = types(binding)
    if binding.empty_array_element and dtype == f"array<{binding.empty_array_element}>":
        return empty_array_constant(f"lv-constant-{uid}", binding.empty_array_element)
    saved = binding.fields.get("ConstValue")
    data = saved.payload if saved else None
    if binding.type_kind == "UnitFloatExt" and data is not None and len(data) == 16:
        unit = physical_unit(binding.physical_dimensions)
        word = int.from_bytes(data, "big")
        if unit and ((word >> 112) & 0x7fff) != 0x7fff and not (word & ((1 << 49) - 1)):
            suffix = {"s A": "C", "m^-1": "dpt"}.get(unit, unit)
            return {"id": f"lv-constant-{uid}", "kind": "primitive", "type": "frog.studio.numeric.numeric_constant",
                    "value_type": "f80", "physical_unit": unit, "label_visible": False,
                    "text": str(LVmisc.readQuadFloat(ExactRead(data))), "display_format": {"suffix": " " + suffix, "digits": 6}}
    if dtype == "timestamp":
        return timestamp_literal(uid, data)
    if dtype in types.enums and data is not None:
        return saved_enum_literal(uid, types.enums[dtype], data, binding.zero_ring_item_table,
                                  types.encoding, f"BDHb/uid:{uid}")
    if dtype in TYPES.values():
        if binding.padded_scalar_zero and ((dtype == "u32" and data == bytes(5)) or
                                           (dtype == "bool" and data == bytes(2))):
            # The LV20 constant and its display independently identify the scalar.
            # Strip only the extra zero byte of these saved zero encodings.
            data = data[:-1]
        value = diagram_constant_value(data, dtype, f"BDHb/uid:{uid}")
        return convert_constant(uid, dtype, value, 0, 0)
    return None


def cluster_literal(uid, binding, types, classes):
    """Decode immutable owned fields only when the entire saved byte stream is accounted for."""
    schema = types.schema(binding)
    while schema and schema.family == "TypeDef":
        schema = schema.children[0]
    value = binding.fields.get("ConstValue")
    if not schema or schema.family != "Cluster" or not schema.native_type(types.encoding) or not value or value.payload is None:
        return None
    data = value.payload
    if binding.padded_clear_error and data == bytes(10) and types(binding) == _ERROR:
        # The LV20 clear-error constant can include one extra zero octet. The
        # diagram and display descriptors independently agree on all three fields.
        data = data[:9]
    elif binding.padded_unnamed_numeric_zero and not any(data):
        # The qualified LV20 zero form carries one extra zero byte. NI writes
        # the exact field length after authoring nonzero values in the same literal.
        data = data[:-1]
    stream = ExactRead(data)
    children = []

    def decode(source, key, depth):
        if depth > 32 or len(children) >= 4096:
            return None
        field = source
        while field.family == "TypeDef":
            field = field.children[0]
        dtype = source.native_type(types.encoding, types.enums)
        location = f"BDHb/uid:{uid}/{key}"
        ident = "lv-constant-" + str(key)
        if dtype == "timestamp":
            return timestamp_literal(key, stream.read(16))
        if dtype in types.enums:
            domain, scalar, labels = types.enums[dtype]
            selected = decode_constant_value(stream.read(int(scalar[1:]) // 8), scalar, location)
            return enum_literal(key, domain, scalar, labels, selected)
        if field.family == "Array" and dtype and len(field.children) == 1:
            element = field.children[0].native_type(types.encoding)
            if element not in TYPES.values():
                return None
            shape = [int.from_bytes(stream.read(4), "big", signed=True) for _ in field.detail]
            if 0 not in shape or min(shape) < 0:
                return None
            return empty_array_constant(ident, element, shape)
        if field.family == "Cluster":
            node = {"id": ident, "kind": "primitive", "type": "frog.studio.cluster.constant",
                    "palette_catalog_id": "cluster.constant", "cluster_constant_collapsed": True, "label_visible": False}
            field_ids = field.cluster_ids(types.encoding)
            if not field_ids:
                return None
            for i, item in enumerate(field.children):
                name = item.field_label()
                child = decode(item, f"{key}-field-{i}", depth + 1)
                if child is None:
                    return None
                label = name.decode(types.encoding) if name else ""
                child.update(constant_owner_node_id=ident, constant_field_id=field_ids[i], constant_field_order=i,
                             label=label, label_visible=False, layout=bounds(8, 24 + i * 32, 72, 28))
                children.append(child)
            return node
        if field.class_id:
            owner = classes.get(field.class_id)
            if owner is None or len(field.detail[1]) != 1 or stream.read(4) != bytes((0, 0, 0, 1)):
                return None
            name = field.detail[1][0]
            saved = LVmisc.readPStr(stream, 4, None)
            if len(name) > 255:
                return None
            qualified = bytes((len(name),)) + name
            if saved != qualified + (b"\0" if len(qualified) % 2 == 0 else b"") or stream.read(8) != bytes(8):
                return None
            return {"id": ident, "kind": "frog_call", "type": "frog.studio.frog_call", "label_visible": False,
                    "call": {"document_path": "", "document_title": name.decode(types.encoding),
                             "icon_svg": "", "ports": [{"id": "value", "label": "value", "value_type": dtype,
                             "direction": "output", "connection_requirement": "optional", "normalized_x": 1.0, "normalized_y": 0.5}],
                             "class_operation": {"kind": "default", "class": owner, "member_id": ""}}}
        if field.family == "Refnum":
            cls = field.reference_class()
            values = field.value_children()
            if not cls or stream.read(4) != bytes(4) or len(values) > 1:
                return None
            return {"id": ident, "kind": "primitive", "type": "frog.studio.application_control.reference",
                    "palette_catalog_id": "application_control.reference", "label_visible": False,
                    "studio_application_control": unbound_reference(field, types.encoding)}
        if dtype == "path":
            if stream.read(12) != b"PTH0" + bytes((0, 0, 0, 4)) + bytes(4):
                return None
            return {"id": ident, "kind": "primitive", "type": "frog.studio.path.constant",
                    "value_type": "path", "text": "", "label_visible": False}
        if field.family == "Map":
            if stream.read(4) != bytes(4) or len(field.children) != 2:
                return None
            key_type, value_type = [resource_payload(child, types.encoding) for child in field.children]
            return {"id": ident, "kind": "primitive", "type": "frog.studio.collection.map.constant",
                    "palette_catalog_id": "collection.map.constant", "label_visible": False,
                    "studio_collection_constant": {"profile": "frog.studio.collection@1", "kind": "map",
                    "comparison_policy": "frog.studio.collection.order@1", "key_type": key_type,
                    "value_type": value_type, "data": {"entries": []}}}
        if dtype == "variant":
            version, count, size, td, has_value, index, attributes = struct.unpack(">IIHHHHI", stream.read(20))
            if LVmisc.decodeVersion(version)["major"] != 20 or (count, size, td, has_value, index, attributes) != (1, 4, 0, 1, 0, 0):
                return None
            return {"id": ident, "kind": "primitive", "type": "frog.studio.variant.constant", "palette_catalog_id": "variant.constant", "value_type": "variant"}
        if dtype not in TYPES.values():
            return None
        if dtype == "string":
            count = stream.read(4)
            data = count + stream.read(int.from_bytes(count, "big"))
        else:
            data = stream.read(1 if dtype == "bool" else int(dtype[1:]) // 8)
        return convert_constant(key, dtype, decode_constant_value(data, dtype, location), 0, 0)

    try:
        root = decode(schema, uid, 0)
        return (root, children) if root and not stream.read() else None
    except EOFError:
        return None


_ERROR = 'cluster<"status":bool,"code":i32,"source":string>'


def formatted_string(node, graph, types, wired):
    """Resolve fixed and expandable connectors by their saved DCO order."""
    scanning = node.kind == "scanf"
    if node.kind not in {"printf", "scanf"} or node.flags not in {None, 0}:
        return None
    fixed, rows = node.fields.get("permDCOList"), node.fields.get("dcoList")
    if fixed is None or rows is None or not 1 <= len(rows.children) <= 32:
        return None
    signature = [("format_string", "sink", "string")]
    if scanning:
        signature += [("value", "sink", "string"), ("remaining_string", "source", "string"),
                      ("initial_scan_location", "sink", "u32"), ("offset_past_scan", "source", "u32")]
    else:
        signature += [("initial_string", "sink", "string"), ("result", "source", "string")]
    signature += [("error_in", "sink", _ERROR), ("error_out", "source", _ERROR)]
    if len(fixed.children) != len(signature):
        return None
    terms = defaultdict(list)
    for tid in node.terminals:
        term = graph.terminals[tid]
        terms[term.binding].append(term)
    declared = [item.uid for item in (*fixed.children, *rows.children)]
    if None in declared or len(set(declared)) != len(declared) or set(declared) != terms.keys():
        return None

    node_id = f"lv-node-{node.uid}"
    endpoints = {}
    for item, (name, direction, dtype) in zip(fixed.children, signature, strict=True):
        binding = graph.bindings.get(item.uid)
        if (binding is None or binding.kind != node.kind + "Arg" or types(binding) != dtype
                or binding.flags != (0x10001 if direction == "source" else 0x10000)
                or len(terms[item.uid]) != 1 or terms[item.uid][0].direction != direction):
            return None
        endpoints[terms[item.uid][0].uid] = (node_id, name)

    scalar_rows = {"bool", "string", "i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "f32", "f64"}
    for ordinal, item in enumerate(rows.children, 1):
        binding = graph.bindings.get(item.uid)
        if (binding is None or binding.kind != node.kind + "Arg" or binding.flags not in {None, 0}
                or types(binding) not in scalar_rows):
            return None
        by_direction = {term.direction: term for term in terms[item.uid]}
        if (len(terms[item.uid]) != (2 if scanning else 1)
                or by_direction.keys() != ({"sink", "source"} if scanning else {"sink"})):
            return None
        suffix = "" if ordinal == 1 else f"_{ordinal}"
        input_term = by_direction["sink"]
        # A scan row's default fixes the result representation in Studio.
        if input_term.uid not in wired:
            return None
        endpoints[input_term.uid] = (node_id, ("default_value" if scanning else "value") + suffix)
        if scanning:
            endpoints[by_direction["source"].uid] = (node_id, "result" + suffix)
    op = "string.conversion." + ("scan_from_string" if scanning else "format_into_string")
    obj = operation(node_id, "frog.studio." + op, op,
                    string_function_terminals=len(rows.children), labview_resource_error_call_chain="")
    return obj, endpoints


def register_user_event(node, graph, types, wired):
    if node.kind != "eventRegNode" or len(node.terminals) != 5:
        return None
    terms = [graph.terminals[uid] for uid in node.terminals]
    bindings = [graph.bindings.get(t.binding) for t in terms]
    if any(b is None for b in bindings):
        return None
    rows, fixed = node.fields.get("dcoList"), node.fields.get("permDCOList")
    if (not rows or [row.uid for row in rows.children] != [bindings[4].uid] or not fixed
            or [row.uid for row in fixed.children] != [b.uid for b in bindings[:4]]
            or any(b.kind != "hGrowCItem" for b in bindings[:4]) or bindings[4].kind != "eventRegItem"
            or [b.flags for b in bindings[:4]] != [0x10000, 0x40001, 0x20000, 0x80001]):
        return None
    directions = ("sink", "source", "sink", "source", "sink")
    if (any(t.uid in wired and t.direction != direction for t, direction in zip(terms, directions))
            or terms[4].uid not in wired or any(types(b) != _ERROR for b in bindings[2:4])):
        return None
    previous, result, source = (types.schema(bindings[i]) for i in (0, 1, 4))
    if not previous or not result or not source or previous.representation() != result.representation():
        return None
    member = result.single_user_event_field()
    if (not member or source.representation() != result.children[0].representation()
            or not member.native_type(types.encoding)):
        return None
    field = member.field_label().decode(types.encoding)
    ident = f"lv-node-{node.uid}"
    register = {"id": ident, "kind": "primitive", "type": "frog.studio.dialog.events.register_for_events",
                "palette_catalog_id": "dialog.events.register_for_events", "label_visible": False,
                "studio_event_registration_rows": [{"id": "source_1", "event_kind": "user_event"}]}
    box = layout(node.bounds)
    unbundle = {"id": ident + "-source", "kind": "primitive", "type": "frog.studio.cluster.unbundle_by_name",
                "palette_catalog_id": "cluster.unbundle_by_name", "cluster_function_terminals": 1,
                "cluster_field_names": [field], "cluster_field_id_paths": [[field]], "label_visible": False,
                "layout": bounds(box["x"] - 168, box["y"], 144, box["height"])}
    names = ("registration_in", "registration_out", "error_in", "error_out")
    ports = {t.uid: (ident, name) for t, name in zip(terms[:4], names)}
    ports[terms[4].uid] = (unbundle["id"], "cluster")
    edge = {"id": ident + "-source-wire", "from": {"node": unbundle["id"], "port": "element1"},
            "to": {"node": ident, "port": "source:source_1"}}
    return register, ports, [unbundle], [edge]


def front_panel_open(node, graph, types, wired):
    """Translate the VI Server invoke and retain the saved window-state and activation inputs."""
    signature = {"nodeName": b"VI", "methName": b"FP.Open", "methCode": bytes((4, 56)),
                 "invokeFlags": bytes((8,))}
    if node.kind != "invokeNode" or any(node.fields.get(k) is None or node.fields[k].payload != v
                                        for k, v in signature.items()):
        return None
    # The object-manager ID saved for the same VI method varies between VIs.
    # Identify the operation by its class, method selector and full terminal contract.
    object_id = node.fields.get("oMId")
    if not object_id or not object_id.payload or len(object_id.payload) != 2:
        return None
    rows = [(graph.terminals[uid], graph.bindings.get(graph.terminals[uid].binding)) for uid in node.terminals]
    expected = (0x10000, 0x40001, 0x20000, 0x80001, 0x30000, 0x30001, 0x40000, 0x60001, 0x40000, 0x60001)
    if tuple(b.flags if b else None for t, b in rows) != expected:
        return None
    if any(b.kind != ("hGrowCItem" if i < 4 else "invokeItem") for i, (_, b) in enumerate(rows)):
        return None
    origin = f"lv-node-{node.uid}"
    ports, helpers, edges = {}, [], []
    for (t, b), (direction, dtype, port) in zip(rows[:4], (
            ("sink", 'ref<"frog.program">', "reference_in"), ("source", 'ref<"frog.program">', "reference_out"),
            ("sink", _ERROR, "error_in"), ("source", _ERROR, "error_out")), strict=True):
        if types(b) != dtype or (t.uid in wired and t.direction != direction):
            return None
        ports[t.uid] = (origin, port)
    for i in (4, 5, 7, 9):
        t, b = rows[i]
        schema = types.schema(b)
        if t.uid in wired or not schema or schema.family != "Void":
            return None
    activate, state = rows[6][0], rows[8][0]
    if types(rows[6][1]) != "bool" or any(t.uid in wired and t.direction != "sink" for t in (activate, state)):
        return None
    dtype = types(rows[8][1])
    choices = types.enums.get(dtype)
    if not choices or choices[1:] != ("u32", ["Invalid", "Standard", "Closed", "Hidden", "Minimized", "Maximized"]):
        return None
    cfg = {"profile": "frog.studio.application_control@1", "kind": "invoke", "expected_class": "frog.program",
           "method_id": "front_panel.open", "properties": [], "parameters": [],
           "target": {"kind": "unbound" if rows[0][0].uid in wired else "this_frog", "owner_document": "", "widget_id": ""},
           "value_schema": {"canonical": "unknown", "children": [], "choice_kind": "none", "choices": [], "field_names": []}}
    def connect(source, output, parameter):
        edges.append({"id": f"{origin}-{parameter}-wire", "from": {"node": source, "port": output},
                      "to": {"node": origin, "port": f"parameter:{parameter}:in"}})
    box = layout(node.bounds)
    ports[activate.uid] = (origin, "parameter:activate:in")
    if activate.uid not in wired:
        # The saved VI Server default is false, while GS normally activates its panel.
        literal = convert_constant(f"{node.uid}-activate", "bool", False, box["x"] - 100, box["y"] - 40)
        helpers.append(literal)
        connect(literal["id"], "value", "activate")
    if state.uid in wired:
        conversion = {"id": origin + "-state-u32", "kind": "primitive", "type": "frog.studio.numeric.conversion.to_u32",
                      "palette_catalog_id": "numeric.conversion.to_u32", "label_visible": False,
                      "layout": bounds(box["x"] - 68, box["y"] + 12, 42, 30)}
        helpers.append(conversion)
        ports[state.uid] = (conversion["id"], "value")
        connect(conversion["id"], "result", "state")
    else:
        ports[state.uid] = (origin, "parameter:state:in")
    return ({"id": origin, "kind": "primitive", "type": "frog.studio.application_control.invoke_node",
             "palette_catalog_id": "application_control.invoke_node", "label_visible": False,
             "studio_application_control": cfg}, ports, helpers, edges)


def to_more_specific_class(node, graph, types, wired):
    """Translate the saved Generic-to-GObject reference cast and its exact Error terminals."""
    if node.kind != "prim" or primitive_identity(node) != (8016, 455) or len(node.terminals) != 5:
        return None
    expected = {
        0: ("reference_out", 'ref<"frog.gobject">', True),
        1: ("error_out", _ERROR, True),
        2: ("target_class", 'ref<"frog.gobject">', False),
        3: ("reference_in", 'ref<"frog.object">', False),
        4: ("error_in", _ERROR, False),
    }
    node_id = f"lv-node-{node.uid}"
    ports = {}
    seen = set()
    for uid in node.terminals:
        term = graph.terminals[uid]
        binding = graph.bindings.get(term.binding)
        if not binding or binding.kind != "parm":
            return None
        parameter = binding.fields.get("parmIndex")
        slot = parameter.value if parameter else 0
        if slot not in expected or slot in seen:
            return None
        seen.add(slot)
        port, dtype, output = expected[slot]
        if types(binding) != dtype or bool((binding.flags or 0) & 1) != output or (
                uid in wired and term.direction != ("source" if output else "sink")):
            return None
        if slot in (2, 3) and uid not in wired:
            return None
        ports[uid] = (node_id, port)
    catalog = "application_control.to_more_specific_class"
    configuration = {"profile": "frog.studio.application_control@1", "kind": "to_more_specific_class",
                     "expected_class": "frog.gobject", "method_id": "", "properties": [], "parameters": [],
                     "target": {"kind": "unbound", "owner_document": "", "widget_id": ""},
                     "value_schema": {"canonical": "unknown", "children": [], "choice_kind": "none",
                                      "choices": [], "field_names": []}}
    return ({"id": node_id, "kind": "primitive", "type": "frog.studio." + catalog, "palette_catalog_id": catalog,
             "label_visible": False, "studio_application_control": configuration,
             "labview_resource_error_call_chain": ""}, ports)


def application_kind(node, graph, types, wired):
    """Adapt a VI Server App.Kind read to the saved enum and preserve its reference/error chain."""
    app_class = node.fields.get("nodeName")
    object_id = node.fields.get("oMId")
    if (node.kind != "propNode" or len(node.terminals) != 5 or not app_class or app_class.payload != b"App"
            or not object_id or not object_id.payload or len(object_id.payload) != 2):
        return None
    terms = {}
    for uid in node.terminals:
        term = graph.terminals[uid]
        binding = graph.bindings.get(term.binding)
        if not binding or binding.flags in terms:
            return None
        terms[binding.flags] = (term, binding)
    if terms.keys() != {0x10000, 0x40001, 0x20000, 0x80001, 1}:
        return None
    origin = f"lv-node-{node.uid}"
    ports = {}
    for key, port, direction, dtype in (
        (0x10000, "reference_in", "sink", 'ref<"frog.application">'),
        (0x40001, "reference_out", "source", 'ref<"frog.application">'),
        (0x20000, "error_in", "sink", _ERROR), (0x80001, "error_out", "source", _ERROR),
    ):
        term, binding = terms[key]
        if binding.kind != "hGrowCItem" or types(binding) != dtype or (term.uid in wired and term.direction != direction):
            return None
        ports[term.uid] = (origin, port)
    term, binding = terms[1]
    if term.direction != "source" or not is_app_kind_read(binding):
        return None
    dtype = types(binding)
    choices = types.enums.get(dtype)
    if not choices:
        return None
    domain, scalar, labels = choices
    if scalar != "u32" or labels != ["invalid app kind", "Development System", "Run Time System", "Student Edition",
                                     "Embedded LabVIEW", "Evaluation", "Custom"]:
        return None
    bound = terms[0x10000][0].uid in wired
    read = {"id": origin, "kind": "primitive", "type": "frog.studio.application_control.property_node",
            "palette_catalog_id": "application_control.property_node", "label_visible": False,
            "studio_application_control": {"profile": "frog.studio.application_control@1", "kind": "property",
                "expected_class": "frog.application", "method_id": "", "parameters": [],
                "properties": [{"id": "kind", "member_id": "kind", "mode": "read"}],
                "target": {"kind": "unbound" if bound else "this_application", "owner_document": "", "widget_id": ""},
                "value_schema": {"canonical": "unknown", "children": [], "field_names": [],
                                 "choice_kind": "none", "choices": []}}}
    if bound:
        read["labview_resource_error_call_chain"] = ""
    case_id = origin + "-kind-enum"
    case = structure(case_id, "case_structure")
    case.update(structure_type="case", case_profile="frog.case-editing@1", binding_profile="frog.typed-binding@1",
                structure_terminals={"selector": _terminal_record("string", "selector", "selector", "selected_case", True)})
    case["boundary"]["outputs"].append({"id": "kind", "type": dtype})
    case["structure_tunnels"].append({"id": "kind", "side": "right", "normalized_position": 0.5,
                                      "value_type": dtype, "output_from_structure": True})
    box = layout(node.bounds)
    case["layout"] = bounds(box["x"] + box["width"] + 32, box["y"], 218, 116)
    for token, ordinal in (("IDE", 1), ("Runtime", 2), (None, 0)):
        key = "invalid" if token is None else token.lower()
        literal = {"id": case_id + "-" + key, "kind": "primitive", "type": "frog.studio.numeric.enum_constant",
                   "palette_catalog_id": "numeric.enum_constant", "label_visible": False,
                   "value_type": scalar, "layout": bounds(20, 30, 148, 30),
                   "enum_constant": {"domain_id": domain, "selected_value": ordinal,
                       "items": [{"id": f"lv-ordinal-{i}", "value": i, "label": label} for i, label in enumerate(labels)]}}
        body = draft_diagram()
        body["nodes"].append(literal)
        body["edges"].append({"id": literal["id"] + "-out", "from": {"node": literal["id"], "port": "value"},
                              "to": {"node": case_id, "port": boundary_port("kind", "input")}})
        row = {"id": case_id + "-region-" + key, "title": token or "Default", "diagram": body,
               "matches": [] if token is None else [{"kind": "string_exact", "value": token}]}
        if token is None:
            row["default"] = True
        case["regions"].append(row)
    ports[term.uid] = (case_id, boundary_port("kind", "output"))
    edge = {"id": case_id + "-select", "from": {"node": origin, "port": "property:kind"},
            "to": {"node": case_id, "port": "selector"}}
    return read, ports, case, edge


def close_own_front_panel(node, graph, types, wired):
    """Translate LV20 VI.FP.Close on the containing VI, preserving its error chain."""
    if node.kind != "invokeNode":
        return None
    fields = node.fields
    signature = {"nodeName": b"VI", "methName": b"FP.Close", "methCode": b"\x04\x25",
                 "oMId": b"\x00\x6c", "invokeFlags": b"\x08"}
    if any(name not in fields or fields[name].payload != value for name, value in signature.items()):
        return None
    # Use the saved DCO roles. The display label of an input can also read
    # "reference out" in a saved VI and does not establish direction.
    roles = {}
    for uid in node.terminals:
        term = graph.terminals[uid]
        binding = graph.bindings.get(term.binding)
        if binding is None or binding.flags in roles:
            return None
        roles[binding.flags] = (term, binding)
    if set(roles) != {0x10000, 0x40001, 0x20000, 0x80001, 0x30000, 0x30001}:
        return None
    for role in (0x10000, 0x40001):
        term, binding = roles[role]
        schema = types.schema(binding)
        if (term.uid in wired or binding.kind != "hGrowCItem" or schema is None or
                schema.family != "Refnum" or schema.children or
                schema.detail != (8, (), (("ctlflags", 2), ("hasitem", 0), ("itmident", b"UNKN")))):
            return None
    for role in (0x30000, 0x30001):
        term, binding = roles[role]
        schema = types.schema(binding)
        if term.uid in wired or binding.kind != "invokeItem" or schema is None or schema.family != "Void":
            return None
    identity = f"lv-node-{node.uid}"
    ports = {}
    for role, name, direction in ((0x20000, "error_in", "sink"), (0x80001, "error_out", "source")):
        term, binding = roles[role]
        if binding.kind != "hGrowCItem" or types(binding) != _ERROR or (term.uid in wired and term.direction != direction):
            return None
        ports[term.uid] = (identity, name)
    return ({"id": identity, "kind": "primitive", "type": "frog.studio.application_control.invoke_node",
             "palette_catalog_id": "application_control.invoke_node", "label_visible": False,
             "studio_application_control": {"profile": "frog.studio.application_control@1", "kind": "invoke",
                 "expected_class": "frog.program", "method_id": "front_panel.close", "properties": [], "parameters": [],
                 "target": {"kind": "this_frog", "owner_document": "", "widget_id": ""},
                 "value_schema": {"canonical": "unknown", "children": [], "field_names": [],
                                  "choice_kind": "none", "choices": []}}}, ports)


_SERVICE_PORT_TYPES = {
    "name": "string", "create_if_not_found": "bool", "max_size": "i32",
    "timeout_ms": "i32", "timed_out": "bool", "created_new": "bool", "force_destroy": "bool",
    "return_elements": "bool", "overflow": "bool", "pending_remove": "i32", "pending_insert": "i32", "count": "i32",
    "error_in": _ERROR, "error_out": _ERROR, "ignore_previous": "bool", "waiting_count": "i32",
    "include_static_events": "bool", "oldest_event_time": "u32", "keep_most_recent": "i32", "discarded_count": "u32",
    "occurrence": 'ref<"frog.sync.occurrence">',
}
# (LabVIEW resource, primitive index) -> native operation and saved parameter indices.
# An absent parmIndex encodes slot zero. Port names are the public FROG binding names.
_ENQUEUE = ("synchronization.queue.enqueue", {0: "queue", 1: "element", 2: "timeout_ms", 3: "error_in",
                                              8: "queue_out", 10: "timed_out", 11: "error_out"})
_ENQUEUE_AT_FRONT = (9129, 487)
_WAIT_NOTIFICATION = {0: "notifier", 1: "ignore_previous", 2: "timeout_ms", 3: "error_in", 8: "notifier_out",
                      9: "notification", 10: "timed_out", 11: "error_out"}
_WAIT_NOTIFICATIONS = {**_WAIT_NOTIFICATION, 0: "notifiers", 8: "notifiers_out", 9: "notifications"}
_RESOURCE_PRIMITIVES = {
    (1700, 217): ("synchronization.occurrences.generate", {0: "occurrence"}),
    (1701, 218): ("synchronization.occurrences.wait", {0: "timed_out", 1: "ignore_previous", 2: "occurrence", 3: "timeout_ms"}),
    (1702, 219): ("synchronization.occurrences.set", {0: "occurrence"}),
    (9101, 470): ("synchronization.notifier.obtain", {0: "name", 1: "element_type", 2: "create_if_not_found",
                                                      3: "error_in", 8: "notifier_out", 10: "created_new", 11: "error_out"}),
    (9102, 471): ("synchronization.notifier.release", {0: "notifier", 2: "force_destroy", 3: "error_in",
                                                       8: "name", 9: "last_notification", 11: "error_out"}),
    (9103, 472): ("synchronization.notifier.status", {0: "notifier", 3: "error_in", 6: "name", 8: "notifier_out",
                                                      9: "latest_notification", 10: "waiting_count", 11: "error_out"}),
    (9104, 473): ("synchronization.notifier.send", {0: "notifier", 1: "notification", 3: "error_in",
                                                    8: "notifier_out", 11: "error_out"}),
    (9105, 474): ("synchronization.notifier.wait", _WAIT_NOTIFICATION),
    (9106, 476): ("synchronization.notifier.wait_multiple", _WAIT_NOTIFICATIONS),
    (9107, 478): ("synchronization.notifier.cancel", {0: "notifier", 3: "error_in", 8: "notifier_out",
                                                      9: "canceled_notification", 11: "error_out"}),
    (9131, 475): ("synchronization.notifier.wait_history", _WAIT_NOTIFICATION),
    (9132, 477): ("synchronization.notifier.wait_multiple_history", _WAIT_NOTIFICATIONS),
    (9108, 479): ("synchronization.queue.obtain", {0: "name", 1: "element_type", 2: "create_if_not_found",
                  3: "error_in", 4: "max_size", 8: "queue_out", 10: "created_new", 11: "error_out"}),
    (9109, 480): ("synchronization.queue.release", {0: "queue", 2: "force_destroy", 3: "error_in",
                  8: "name", 9: "remaining_elements", 11: "error_out"}),
    (9111, 482): _ENQUEUE,
    _ENQUEUE_AT_FRONT: _ENQUEUE,
    (9113, 485): ("synchronization.queue.dequeue", {0: "queue", 2: "timeout_ms", 3: "error_in",
                  8: "queue_out", 9: "element", 10: "timed_out", 11: "error_out"}),
    (9112, 484): ("synchronization.queue.preview", {0: "queue", 2: "timeout_ms", 3: "error_in",
                  8: "queue_out", 9: "element", 10: "timed_out", 11: "error_out"}),
    (9114, 486): ("synchronization.queue.flush", {0: "queue", 3: "error_in", 8: "queue_out", 9: "elements", 11: "error_out"}),
    (9130, 483): ("synchronization.queue.lossy_enqueue", {0: "queue", 1: "element", 3: "error_in",
                  8: "queue_out", 9: "overflow_element", 10: "overflow", 11: "error_out"}),
    (9110, 481): ("synchronization.queue.status", {0: "queue", 1: "return_elements", 3: "error_in",
                  4: "max_size", 5: "elements", 6: "name", 7: "count", 8: "queue_out", 9: "pending_remove",
                  10: "pending_insert", 11: "error_out"}),
    (2073, 495): ("dialog.events.create_user_event", {0: "data_type", 3: "error_in", 8: "user_event", 11: "error_out"}),
    (2074, 496): ("dialog.events.generate_user_event", {0: "user_event", 1: "data", 3: "error_in",
                  4: "priority", 8: "user_event_out", 11: "error_out"}),
    (2075, 497): ("dialog.events.destroy_user_event", {0: "user_event", 3: "error_in", 7: "error_out"}),
    (2076, 498): ("dialog.events.unregister_for_events", {0: "registration_in", 3: "error_in", 7: "error_out"}),
    (2135, 568): ("dialog.events.flush_event_queue", {0: "registration_in", 1: "include_static_events",
                  2: "event_type_or_object", 3: "error_in", 4: "oldest_event_time", 5: "keep_most_recent",
                  8: "registration_out", 9: "discarded_count", 11: "error_out"}),
}


def array_to_cluster(node, graph, types, wired):
    """Recover the configured width and the positional field identity of each wired indicator."""
    if len(node.terminals) != 2:
        return None
    slots = {}
    for uid in node.terminals:
        terminal = graph.terminals[uid]
        binding = graph.bindings.get(terminal.binding)
        if not binding or binding.kind != "parm":
            return None
        slot = binding.fields["parmIndex"].value if "parmIndex" in binding.fields else 0
        if slot not in (0, 1) or slot in slots or bool((binding.flags or 0) & 1) != (slot == 0):
            return None
        if uid in wired and terminal.direction != ("source" if slot == 0 else "sink"):
            return None
        slots[slot] = uid, types.schema(binding)
    out_uid, cluster = slots[0]
    in_uid, array = slots[1]
    if (in_uid not in wired or not array or array.family not in ("Array", "SubArray") or
            array.detail != ((255, 0xFFFFFF),) or len(array.children) != 1 or
            not cluster or cluster.family != "Cluster" or not 1 <= len(cluster.children) <= 32):
        return None
    element = array.children[0]
    if not element.native_type(types.encoding) or any(
            field.representation() != element.representation() for field in cluster.children):
        return None
    # NI may prefix the primitive's field labels with the array's label.
    # A directly wired panel terminal carries the authored labels of the indicator.
    names = None
    for signal in graph.signals.values():
        if signal.source != out_uid:
            continue
        for target in signal.targets:
            binding = graph.bindings.get(graph.terminals[target].binding)
            if not binding or binding.kind != "fPDCO":
                continue
            schema = types.schema(binding)
            if (not schema or schema.family != "Cluster" or len(schema.children) != len(cluster.children) or
                    any(field.representation() != element.representation() for field in schema.children)):
                return None
            selected = [child.field_label() for child in schema.children]
            if names is not None and selected != names:
                return None
            names = selected
    names = names if names is not None else [child.field_label() for child in cluster.children]
    if not all(names) or len(set(names)) != len(names):
        return None
    labels = [label.decode(types.encoding) for label in names]
    owner = f"lv-node-{node.uid}"
    catalog = "array.conversion.array_to_cluster"
    return ({"id": owner, "kind": "primitive", "type": "frog.studio." + catalog, "palette_catalog_id": catalog,
             "text": str(len(labels)), "cluster_field_id_paths": [[label] for label in labels],
             "cluster_field_names": labels, "label_visible": False},
            {out_uid: (owner, "cluster"), in_uid: (owner, "array")})


def cluster_array_build(node, graph, types, wired, *, indexed_views=False):
    compact = indexed_views and node.flags == 0x1000
    if node.kind != "cABuild" or (not compact and (node.flags or 0) not in (0, 0x10000)):
        return None
    if set(node.fields) - {"clumpNum", "dcoAgg", "dcoList", "shortCount"}:
        return None
    agg, inputs = node.fields.get("dcoAgg"), node.fields.get("dcoList")
    if not agg or not inputs:
        return None
    rows = [field.uid for field in inputs.children]
    count = node.fields.get("shortCount")
    # The LV20 indexed form counts two entries per terminal including the aggregate.
    order = [agg.uid, *rows]
    expected_count = 2 * len(order) if compact else len(rows)
    if not 1 <= len(rows) <= 32 or (compact and not count) or (count and count.value != expected_count):
        return None
    if None in order or len(set(order)) != len(order) or len(node.terminals) != len(order):
        return None
    terminals = {graph.terminals[uid].binding: graph.terminals[uid] for uid in node.terminals}
    if set(order) != terminals.keys():
        return None
    owner = f"lv-node-{node.uid}"
    ports, schemas = {}, []
    for index, key in enumerate(order):
        term, binding = terminals[key], graph.bindings.get(key)
        if (not binding or binding.kind != "cABuildDCO" or (binding.flags or 0) != int(index == 0)
                or term.uid not in wired or term.direction != ("sink" if index else "source")):
            return None
        schema = types.schema(binding)
        if not schema:
            return None
        # A saved SubArray is a view, not a standalone native carrier. Its
        # rank and exact element descriptor are checked against the result.
        if compact and index and schema.family == "SubArray":
            if len(schema.children) != 1 or not schema.children[0].native_type(types.encoding):
                return None
        elif not schema.native_type(types.encoding):
            return None
        schemas.append(schema)
        ports[term.uid] = (owner, f"element{index}" if index else "array")

    def element(schema):
        if (schema.family in ("Array", "SubArray") and schema.detail == ((255, 0xFFFFFF),)
                and len(schema.children) == 1):
            return schema.children[0]
        return None

    cluster = element(schemas[0])
    indexed = compact or not node.flags
    if not cluster or cluster.family != "Cluster" or len(cluster.children) != (len(rows) if indexed else 1):
        return None
    for i, schema in enumerate(schemas[1:]):
        operand = element(schema) if indexed else schema
        if not operand or operand.representation() != cluster.children[i if indexed else 0].representation():
            return None
    ids = cluster.cluster_ids(types.encoding) if compact else cluster.named_cluster_ids(types.encoding)
    if not ids:
        return None
    labels = [child.field_label().decode(types.encoding) if child.field_label() else key
              for key, child in zip(ids, cluster.children, strict=True)]
    catalog = "cluster.index_build_array" if indexed else "cluster.build_array"
    return ({"id": owner, "kind": "primitive", "type": "frog.studio." + catalog, "palette_catalog_id": catalog,
             "cluster_function_terminals": len(rows), "cluster_field_names": labels,
             "cluster_field_id_paths": [[key] for key in ids], "label_visible": False}, ports)


def cluster_to_array(node, graph, types, wired):
    """Bind the source Cluster and the element of the saved rank-one Array view."""
    if len(node.terminals) != 2:
        return None
    ports, schemas = {}, {}
    node_id = f"lv-node-{node.uid}"
    for uid in node.terminals:
        terminal = graph.terminals[uid]
        binding = graph.bindings.get(terminal.binding)
        if not binding or binding.kind != "parm":
            return None
        slot = binding.fields["parmIndex"].value if "parmIndex" in binding.fields else 0
        if slot not in (0, 1) or slot in schemas or bool((binding.flags or 0) & 1) != (slot == 0):
            return None
        if uid in wired and terminal.direction != ("source" if slot == 0 else "sink"):
            return None
        schemas[slot] = types.schema(binding)
        ports[uid] = (node_id, "array" if slot == 0 else "cluster")
    source, target = schemas[1], schemas[0]
    while source and source.family == "TypeDef" and len(source.children) == 1:
        source = source.children[0]
    if (not source or source.family != "Cluster" or not source.native_type(types.encoding) or
            not target or target.family not in ("Array", "SubArray") or
            target.detail != ((255, 0xFFFFFF),) or len(target.children) != 1):
        return None
    element = target.children[0]
    if not element.native_type(types.encoding) or any(
            field.representation() != element.representation() for field in source.children):
        return None
    operation = "array.conversion.cluster_to_array"
    return ({"id": node_id, "kind": "primitive", "type": "frog.studio." + operation,
             "palette_catalog_id": operation, "label_visible": False}, ports)


def merge_error_array(node, graph, types):
    """Fold one indexed Array of error records in the source element order."""
    if node.kind != "mergeErrors" or set(node.field_names) - {
            "termList", "bounds", "shortCount", "clumpNum", "dcoList", "dcoAgg"}:
        return None
    arguments, result = node.fields.get("dcoList"), node.fields.get("dcoAgg")
    if not arguments or len(arguments.children) != 1 or not result or len(node.terminals) != 2:
        return None
    terms = {graph.terminals[uid].binding: graph.terminals[uid] for uid in node.terminals}
    array, scalar = terms.get(arguments.children[0].uid), terms.get(result.uid)
    if not array or not scalar or array.direction != "sink" or scalar.direction != "source":
        return None
    array_type = f"array<{_ERROR}>"
    for term, expected in ((array, array_type), (scalar, _ERROR)):
        binding = graph.bindings.get(term.binding)
        if not binding or binding.kind != "mergeErrorsDCO" or types(binding) != expected:
            return None
    node_id = f"lv-node-{node.uid}"
    loop = structure(node_id, "for_loop")
    loop["structure_terminals"] = {
        key: _terminal_record(dtype, role, outer, inner, read_only)
        for key, dtype, role, outer, inner, read_only in (NATIVE_TERMINALS["iteration"], NATIVE_TERMINALS["count"])}
    for name, dtype, right, mode in (
            ("elements", array_type, False, {"tunnel_mode": "indexing"}),
            ("previous", _ERROR, False, {"shift_register_pair_id": "retained"}),
            ("result", _ERROR, True, {"shift_register_pair_id": "retained"})):
        loop["boundary"]["outputs" if right else "inputs"].append({"id": name, "type": dtype, **mode})
        loop["structure_tunnels"].append({
            "id": name, "side": "right" if right else "left", "normalized_position": 0.37 if name == "elements" else 0.67,
            "value_type": dtype, "output_from_structure": right, **mode})
    def wire(suffix, producer, source_port, consumer, target_port):
        return {"id": node_id + "-" + suffix, "from": {"node": producer, "port": source_port},
                "to": {"node": consumer, "port": target_port}}
    body = draft_diagram()
    fold = node_id + "-retain"
    body["nodes"].append({"id": fold, "kind": "primitive", "type": "frog.studio.error.retain_first",
                          "palette_catalog_id": "error.retain_first", "label_visible": False,
                          "retain_first_error_inputs": 2, "layout": bounds(72, 54, 72, 50)})
    body["edges"] = [wire("carry", node_id, boundary_port("previous", "output"), fold, "a"),
                     wire("element", node_id, boundary_port("elements", "output"), fold, "b"),
                     wire("next", fold, "error_out", node_id, boundary_port("result", "input"))]
    loop["regions"] = [{"id": "body", "diagram": body}]
    # The identity of this fold is a no-error value, also returned for an empty Array.
    seed = node_id + "-no-error"
    box = layout(node.bounds)
    helpers = [{"id": seed, "kind": "primitive", "type": "frog.studio.error.constant",
                "palette_catalog_id": "error.constant", "cluster_constant_collapsed": True,
                "label_visible": False, "layout": bounds(box["x"] - 96, box["y"] + 64, 62, 28)}]
    for order, (name, dtype, value) in enumerate((("status", "bool", False), ("code", "i32", 0), ("source", "string", ""))):
        field = convert_constant(seed + "-" + name, dtype, value, 8, 24 + order * 32)
        field.update(constant_owner_node_id=seed, constant_field_id=name, constant_field_order=order, label=name)
        helpers.append(field)
    initial = wire("initial", seed, "value", node_id, boundary_port("previous", "input"))
    return loop, {array.uid: (node_id, boundary_port("elements", "input")),
                  scalar.uid: (node_id, boundary_port("result", "output"))}, helpers, initial


def initialize_array_1d(node, graph, types):
    if node.kind != "aInit" or len(node.terminals) != 3:
        return None
    source, dimensions, output = (node.fields.get(key) for key in ("srcDCO", "dcoList", "dcoAgg"))
    if not source or not dimensions or len(dimensions.children) != 1 or not output:
        return None
    roles = {source.uid: "element", dimensions.children[0].uid: "size", output.uid: "result"}
    if None in roles or len(roles) != 3:
        return None
    ports, schemas = {}, {}
    owner = f"lv-node-{node.uid}"
    for uid in node.terminals:
        term = graph.terminals[uid]
        binding = graph.bindings.get(term.binding)
        role = roles.get(term.binding)
        if not role or role in schemas or not binding or binding.kind != "aInitDCO":
            return None
        direction = "source" if role == "result" else "sink"
        if term.direction != direction or bool((binding.flags or 0) & 1) != (role == "result"):
            return None
        schemas[role] = types.schema(binding)
        ports[uid] = (owner, role)
    array, element, size = (schemas[key] for key in ("result", "element", "size"))
    if (not array or array.family != "Array" or array.detail != ((255, 0xFFFFFF),) or len(array.children) != 1
            or not size or size.native_type(types.encoding) != "i32" or not element
            or element.native_type(types.encoding) != "bool" or element.representation() != array.children[0].representation()):
        return None
    return ({"id": owner, "kind": "primitive", "type": "frog.studio.array.initialize",
             "palette_catalog_id": "array.initialize", "label_visible": False}, ports)


def array_view_size_1d(node, graph, types):
    if len(node.terminals) != 2:
        return None
    owner = f"lv-node-{node.uid}"
    ports, roles = {}, set()
    for uid in node.terminals:
        term = graph.terminals[uid]
        binding = graph.bindings.get(term.binding)
        if not binding or binding.kind != "parm":
            return None
        slot = binding.fields.get("parmIndex")
        slot = slot.value if slot else 0
        if slot in roles or slot not in (0, 1) or term.direction != ("sink" if slot else "source"):
            return None
        if bool((binding.flags or 0) & 1) != (slot == 0):
            return None
        schema = types.schema(binding)
        if not schema:
            return None
        if slot == 0 and schema.native_type(types.encoding) != "i32":
            return None
        if slot == 1 and (schema.family not in ("Array", "SubArray") or schema.detail != ((255, 0xFFFFFF),)
                          or len(schema.children) != 1 or not schema.children[0].native_type(types.encoding)):
            return None
        roles.add(slot)
        ports[uid] = (owner, "array" if slot else "size")
    return ({"id": owner, "kind": "primitive", "type": "frog.studio.array.size",
             "palette_catalog_id": "array.size", "label_visible": False}, ports)


def primitive_identity(node):
    return tuple(node.fields[name].value if name in node.fields else None for name in ("primResID", "primIndex"))


_DESERIALIZED_OUTPUTS = {
    "string.conversion.unflatten_from_string": "value",
    "string.conversion.unflatten_from_json": "result",
    "file.unflatten_from_xml": "data",
}


def position_deserialized_indicator(obj, ports, graph, types, signal_uses, panel):
    """Preserve the positional field binding on a direct NI result-to-indicator signal."""
    output = _DESERIALIZED_OUTPUTS.get(obj.get("palette_catalog_id"))
    if output is None:
        return None
    terminals = [uid for uid, (_, port) in ports.items() if port == output]
    if len(terminals) != 1:
        return None
    terminal, = terminals
    uses = signal_uses[terminal]
    if len(uses) != 1 or uses[0].source != terminal or len(uses[0].targets) != 1:
        return None
    signal = uses[0]
    target, = signal.targets
    source_binding = graph.bindings.get(graph.terminals[terminal].binding)
    target_binding = graph.bindings.get(graph.terminals[target].binding)
    if target_binding is None or target_binding.kind != "fPDCO" or len(signal_uses[target]) != 1:
        return None
    source, sink = types.schema(source_binding), types.schema(target_binding)
    widget = panel.get(target_binding.uid)
    if (not source or not sink or not source.complete or not sink.complete or
            source.family != "Cluster" or sink.family != "Cluster" or
            source.definition or sink.definition or
            widget is None or widget["classId"] != "frog.widgets.cluster_indicator"):
        return None
    fields = widget["props"]["cluster.elements"]
    if len(source.children) != len(sink.children) or len(fields) != len(source.children):
        return None
    # These primitives use the schema of their type prototype. In the saved
    # LabVIEW signal only the destination's field captions can differ.
    if any(a.children or b.children or a.field_label() or not b.field_label()
           or a.representation() != b.representation() for a, b in zip(source.children, sink.children)):
        return None
    ids = source.cluster_ids(types.encoding)
    if not ids:
        return None
    binding = [{"ordinal": i, "source_id": new, "indicator_label": field["widget"]["label"],
                "indicator_id_before": field["field_id"]}
               for i, (field, new) in enumerate(zip(fields, ids, strict=True))]
    for field, identity in zip(fields, ids, strict=True):
        field["field_id"] = identity
    return {"signal": signal.uid, "terminal": target, "widget": widget["id"], "fields": binding}


# LV20 parameter numbers belong to the saved primitive signature. Variant To
# Data, in particular, does not number all its outputs after its inputs.
# A None schema denotes the source's exact, wired polymorphic type.
FIXED_POINT_PRIMITIVES = {
    (5561, 494): ("numeric.fixed_point.from_number", {
        0: ("value", "sink", "f64"), 1: ("model", "sink", "fxp"), 2: ("result", "source", "fxp")}),
    (5567, 550): ("numeric.fixed_point.cast_from_i8", {
        0: ("value", "sink", "i8"), 1: ("model", "sink", "fxp"), 3: ("result", "source", "fxp")}),
    (5566, 549): ("numeric.fixed_point.cast_to_i8", {
        0: ("result", "source", "i8"), 1: ("value", "sink", "fxp")}),
    (5564, 547): ("numeric.fixed_point.include_overflow", {
        1: ("result", "source", "fxp"), 2: ("overflow", "sink", "bool"), 3: ("value", "sink", "fxp")}),
    (5563, 546): ("numeric.fixed_point.remove_overflow", {
        0: ("overflow", "source", "bool"), 1: ("result", "source", "fxp"), 3: ("value", "sink", "fxp")}),
    (5562, 545): ("numeric.fixed_point.clear_overflow", {
        0: ("overflow", "source", "bool"), 1: ("result", "source", "fxp"), 3: ("value", "sink", "fxp")}),
}


def fixed_point_primitive(node, graph, types, wired, spec):
    count = node.fields.get("shortCount")
    if node.flags or count is None or count.value != 2 or any(uid not in wired for uid in node.terminals):
        return None
    projected = value_primitive(node, graph, types, wired, spec)
    if projected is None:
        return None
    obj, ports = projected
    formats = {}
    operation = spec[0]
    for uid, (_, port) in ports.items():
        terminal = graph.terminals[uid]
        binding = graph.bindings[terminal.binding]
        flags = 1 if terminal.direction == "source" else 0
        if operation.endswith("clear_overflow") and port == "value":
            flags = 0x10000
        if (binding.flags or 0) != flags:
            return None
        if types(binding) == "fxp":
            formats[port] = types.schema(binding).detail
    if "model" in formats:
        valid = formats["model"] == formats.get("result")
    elif operation.endswith("cast_to_i8"):
        valid = formats["value"][0] <= 8
    else:
        width, integer_bits, tracks_overflow = formats["value"]
        expected_status = (operation.endswith("include_overflow") or
                           operation.endswith("clear_overflow") and tracks_overflow)
        valid = formats.get("result") == (width, integer_bits, expected_status)
    return (obj, ports) if valid else None


_VALUE_PRIMITIVES = {
    (8203, 373): ("variant.labview.to_flattened_string", {
        0: ("variant", "sink", "variant"), 1: ("type_string", "source", "array<i16>"),
        2: ("data_string", "source", "string")}),
    (8202, 372): ("variant.labview.from_flattened_string", {
        0: ("error_out", "source", _ERROR), 3: ("variant", "source", "variant"),
        4: ("error_in", "sink", _ERROR), 6: ("data_string", "sink", "string"),
        7: ("type_string", "sink", "array<i16>")}),
    (1165, 524): ("string.conversion.unflatten_from_string", {
        0: ("error_out", "source", _ERROR), 2: ("value", "source", None),
        3: ("remainder", "source", "string"), 7: ("type", "sink", None),
        8: ("error_in", "sink", _ERROR), 9: ("byte_order", "sink", 'enum<"byte_order",u16>'),
        10: ("includes_size", "sink", "bool"), 11: ("binary_string", "sink", "string")}),
    (24202, 156): ("string.conversion.unflatten_from_json", {
        0: ("value", "sink", "string"), 1: ("type", "sink", None),
        3: ("error_in", "sink", _ERROR), 4: ("path", "sink", "array<string>"),
        5: ("default_null_elements", "sink", "bool"), 6: ("enable_labview_extensions", "sink", "bool"),
        7: ("strict_validation", "sink", "bool"), 8: ("result", "source", None),
        11: ("error_out", "source", _ERROR)}),
    (8402, 153): ("file.flatten_to_xml", {
        2: ("xml", "source", "string"), 6: ("data", "sink", None)}),
    (8401, 154): ("file.unflatten_from_xml", {
        0: ("error_out", "source", _ERROR), 1: ("data", "source", None),
        4: ("error_in", "sink", _ERROR), 5: ("type", "sink", None),
        6: ("xml", "sink", "string")}),
    (24201, 155): ("string.conversion.flatten_to_json", {
        0: ("value", "sink", None), 3: ("error_in", "sink", _ERROR),
        6: ("enable_labview_extensions", "sink", "bool"), 8: ("result", "source", "string"),
        11: ("error_out", "source", _ERROR)}),
    (1142, 56): ("numeric.conversion.to_i32", {
        0: ("result", "source", "i32"), 1: ("value", "sink", None)}),
    (1149, 64): ("numeric.conversion.to_ext", {
         0: ("result", "source", "f80"), 1: ("value", "sink", "f64")}),
    (2402, 335): ("numeric.conversion.coerce_to_type", {
        0: ("data_in", "sink", None), 1: ("type", "sink", None), 2: ("data_out", "source", None)}),
    (23063, 521): ("comparison.empty_array", {
        0: ("result", "source", "bool"), 1: ("x", "sink", None)}),
    (1999, 305): ("structures.call_chain", {0: ("call_chain", "source", "array<string>")}),
    (8011, 350): ("application_control.close_reference", {
        0: ("error_out", "source", _ERROR), 8: ("error_in", "sink", _ERROR),
        11: ("reference_in", "sink", 'ref<"frog.program">')}),
    (8073, 406): ("file.set_position", {
        0: ("error_out", "source", _ERROR), 3: ("file_ref_out", "source", 'ref<"file">'),
        4: ("error_in", "sink", _ERROR), 5: ("origin", "sink", 'enum<"labview.enum.d3b0e31b0da8d0958c7ecd06",u16>'),
        6: ("offset", "sink", "i64"), 7: ("file_ref", "sink", 'ref<"file">')}),
    (8063, 397): ("file.get_size", {
        0: ("error_out", "source", _ERROR), 2: ("size", "source", "i64"),
        3: ("file_ref", "source", 'ref<"file">'), 4: ("error_in", "sink", _ERROR),
        7: ("file", "sink", "path")}),
    (8074, 407): ("file.set_size", {
        0: ("error_out", "source", _ERROR), 3: ("file_ref", "source", 'ref<"file">'),
        4: ("error_in", "sink", _ERROR), 6: ("size", "sink", "i64"), 7: ("file", "sink", "path")}),
    (8055, 390): ("file.create_folder", {
        0: ("error_out", "source", _ERROR), 1: ("cancelled", "source", "bool"),
        3: ("path_out", "source", "path"), 7: ("prompt", "sink", "string"),
        8: ("error_in", "sink", _ERROR), 11: ("path", "sink", "path")}),
    (8082, 451): ("file.info", {
        0: ("error_out", "source", _ERROR), 1: ("modified", "source", "timestamp"),
        2: ("size", "source", "i64"), 3: ("path_out", "source", "path"),
        4: ("resolved_path", "source", "path"), 5: ("is_directory", "source", "bool"),
        6: ("is_shortcut", "source", "bool"), 8: ("error_in", "sink", _ERROR),
        11: ("path", "sink", "path")}),
    (8083, 452): ("file.list_folder", {
        0: ("error_out", "source", _ERROR), 1: ("folders", "source", "array<string>"),
        2: ("files", "source", "array<string>"), 3: ("path_out", "source", "path"),
        5: ("datalog_type", "sink", "i32"), 6: ("pattern", "sink", "string"),
        8: ("error_in", "sink", _ERROR), 11: ("path", "sink", "path")}),
    (8053, 388): ("file.copy", {
        0: ("error_out", "source", _ERROR), 1: ("cancelled", "source", "bool"),
        3: ("path_out", "source", "path"), 7: ("prompt", "sink", "string"),
        8: ("error_in", "sink", _ERROR), 9: ("overwrite", "sink", "bool"),
        10: ("destination", "sink", "path"), 11: ("source", "sink", "path")}),
    (8068, 402): ("file.move", {
        0: ("error_out", "source", _ERROR), 1: ("cancelled", "source", "bool"),
        3: ("path_out", "source", "path"), 7: ("prompt", "sink", "string"),
        8: ("error_in", "sink", _ERROR), 9: ("overwrite", "sink", "bool"),
        10: ("destination", "sink", "path"), 11: ("source", "sink", "path")}),
    (8056, 391): ("file.delete", {
        0: ("error_out", "source", _ERROR), 1: ("cancelled", "source", "bool"),
        3: ("path_out", "source", "path"), 7: ("prompt", "sink", "string"),
        8: ("error_in", "sink", _ERROR), 9: ("confirm", "sink", "bool"),
        10: ("entire_hierarchy", "sink", "bool"), 11: ("path", "sink", "path")}),
    (8065, 399): ("file.get_permissions", {
        0: ("error_out", "source", _ERROR), 1: ("group", "source", "string"),
        2: ("owner", "source", "string"), 3: ("path_out", "source", "path"),
        5: ("permissions", "source", "i16"), 8: ("error_in", "sink", _ERROR), 11: ("path", "sink", "path")}),
    (8076, 409): ("file.set_permissions", {
        0: ("error_out", "source", _ERROR), 3: ("path_out", "source", "path"),
        7: ("permissions", "sink", "i16"), 8: ("error_in", "sink", _ERROR),
        9: ("group", "sink", "string"), 10: ("owner", "sink", "string"), 11: ("path", "sink", "path")}),
    (8066, 400): ("file.get_type_creator", {
        0: ("error_out", "source", _ERROR), 1: ("creator", "source", "string"),
        2: ("type", "source", "string"), 3: ("path_out", "source", "path"),
        4: ("error_in", "sink", _ERROR), 7: ("path", "sink", "path")}),
    (8077, 410): ("file.set_type_creator", {
        0: ("error_out", "source", _ERROR), 3: ("path_out", "source", "path"),
        4: ("error_in", "sink", _ERROR), 5: ("creator", "sink", "string"),
        6: ("type", "sink", "string"), 7: ("path", "sink", "path")}),
    (8067, 401): ("file.volume_info", {
        0: ("error_out", "source", _ERROR), 1: ("free", "source", "i64"),
        2: ("total", "source", "i64"), 3: ("path_out", "source", "path"),
        4: ("sector_size", "source", "u32"), 5: ("volume", "source", "path"),
        8: ("error_in", "sink", _ERROR), 11: ("path", "sink", "path")}),
    (8059, 394): ("file.flush", {
        0: ("error_out", "source", _ERROR), 3: ("file_ref_out", "source", 'ref<"file">'),
        4: ("error_in", "sink", _ERROR), 7: ("file_ref", "sink", 'ref<"file">')}),
    (8057, 392): ("file.deny_access", {
        0: ("error_out", "source", _ERROR), 3: ("file_ref_out", "source", 'ref<"file">'),
        4: ("error_in", "sink", _ERROR), 6: ("mode", "sink", None), 7: ("file_ref", "sink", 'ref<"file">')}),
    (24135, 567): ("file.binary_read_preallocated", {
        0: ("error_out", "source", _ERROR), 1: ("count", "source", "i32"),
        2: ("data_out", "source", "array<f64>"), 3: ("file_ref_out", "source", 'ref<"file">'),
        4: ("error_in", "sink", _ERROR), 5: ("byte_order", "sink", 'enum<"byte_order",u16>'),
        6: ("data", "sink", "array<f64>"), 7: ("file_ref", "sink", 'ref<"file">')}),
    (8062, 396): ("file.get_position", {
        0: ("error_out", "source", _ERROR), 2: ("position", "source", "i64"),
        3: ("file_ref_out", "source", 'ref<"file">'), 4: ("error_in", "sink", _ERROR),
        7: ("file_ref", "sink", 'ref<"file">')}),
    (8070, 404): ("file.text_read", {
        0: ("error_out", "source", _ERROR), 1: ("cancelled", "source", "bool"),
        2: ("data", "source", "string"), 3: ("file_ref", "source", 'ref<"file">'),
        7: ("prompt", "sink", "string"), 8: ("error_in", "sink", _ERROR),
        10: ("count", "sink", "i32"), 11: ("file", "sink", "path")}),
    (8080, 413): ("file.text_write", {
        0: ("error_out", "source", _ERROR), 1: ("cancelled", "source", "bool"),
        3: ("file_ref", "source", 'ref<"file">'), 7: ("prompt", "sink", "string"),
        8: ("error_in", "sink", _ERROR), 10: ("data", "sink", "string"), 11: ("file", "sink", "path")}),
    (1048, 43): ("numeric.complex.conjugate", {0: ("result", "source", "c64"), 1: ("z", "sink", "c64")}),
    (1045, 44): ("numeric.complex.complex_to_polar", {
        0: ("z", "sink", "c64"), 1: ("r", "source", "f64"), 2: ("theta", "source", "f64")}),
    (1044, 45): ("numeric.complex.complex_to_real_imaginary", {
        0: ("z", "sink", "c64"), 1: ("re", "source", "f64"), 2: ("im", "source", "f64")}),
    (1047, 91): ("numeric.complex.polar_to_complex", {
        0: ("z", "source", "c64"), 1: ("theta", "sink", "f64"), 2: ("r", "sink", "f64")}),
    (1046, 92): ("numeric.complex.real_imaginary_to_complex", {
        0: ("z", "source", "c64"), 1: ("im", "sink", "f64"), 2: ("re", "sink", "f64")}),
    (1152, 66): ("numeric.conversion.to_cdb", {0: ("result", "source", "c64"), 1: ("value", "sink", "f64")}),
    (1151, 65): ("numeric.conversion.to_csg", {0: ("result", "source", "c32"), 1: ("value", "sink", "c64")}),
    (1070, 135): ("numeric.random_zero_one", {0: ("result", "source", "f64")}),
    (1421, 195): ("path.type", {0: ("result", "source", "i16"), 1: ("path", "sink", "path")}),
    (1426, 201): ("path.current_frog_path", {0: ("result", "source", "path")}),
    (1435, 200): ("path.temporary_directory", {0: ("result", "source", "path")}),
    (8206, 376): ("variant.delete_attribute", {
        0: ("error_out", "source", _ERROR), 2: ("found", "source", "bool"), 3: ("result", "source", "variant"),
        4: ("error_in", "sink", _ERROR), 6: ("name", "sink", "string"), 7: ("variant", "sink", "variant")}),
    (1540, 130): ("string.conversion.array_to_spreadsheet_string", {
        0: ("string", "source", "string"), 1: ("delimiter", "sink", "string"),
        2: ("array", "sink", "array<f64,rank=2>"), 3: ("format", "sink", "string")}),
    (1539, 129): ("string.conversion.spreadsheet_string_to_array", {
        0: ("array", "source", "array<f64,rank=2>"), 1: ("delimiter", "sink", "string"),
        2: ("array_type", "sink", "array<f64,rank=2>"), 3: ("string", "sink", "string"),
        4: ("format", "sink", "string")}),
    (1303, 132): ("timestamp.get_current_time", {0: ("current_time", "source", "timestamp")}),
    (5560, 493): ("timestamp.to_timestamp", {
        0: ("time_stamp", "source", "timestamp"), 1: ("number", "sink", "f64")}),
    (8201, 371): ("variant.to_variant", {0: ("variant", "source", "variant"), 1: ("data", "sink", None)}),
    (8003, 348): ("variant.to_data", {
        0: ("error_in", "sink", _ERROR), 3: ("error_out", "source", _ERROR),
        8: ("variant", "sink", "variant"), 9: ("type", "sink", None), 11: ("data", "source", None)}),
}


def value_primitive(node, graph, types, wired, signature):
    operation, slots = signature
    file_modes = {"file.text_read": 0x02000280, "file.text_write": 0x02000280,
                  "file.flush": 0x280, "file.deny_access": 0x280, "file.binary_read_preallocated": 0x280,
                  "file.get_position": 0x280, "file.get_size": 0x280, "file.set_size": 0x280,
                  "file.set_position": 0x280, "file.create_folder": 0x280, "file.info": 0x280,
                  "file.list_folder": 0x280, "file.copy": 0x280, "file.move": 0x280, "file.delete": 0x280,
                  "file.get_permissions": 0x280, "file.set_permissions": 0x280,
                  "file.get_type_creator": 0x280, "file.set_type_creator": 0x280, "file.volume_info": 0x280}
    if operation in file_modes:
        # The saved operation and options determine the exact connector signature.
        if (node.flags != file_modes[operation] or set(node.field_names) - {
                "objFlags", "termList", "bounds", "shortCount", "clumpNum", "primResID", "primIndex"} or
                "shortCount" not in node.fields or node.fields["shortCount"].value != 2):
            return None
    if operation == "string.conversion.unflatten_from_string" and (
            node.flags != 0x01000000 or not node.fields.get("shortCount") or node.fields["shortCount"].value != 2):
        return None
    if operation in {"file.unflatten_from_xml", "string.conversion.unflatten_from_json"} and (
            node.flags or not node.fields.get("shortCount") or node.fields["shortCount"].value != 2):
        return None
    owner = f"lv-node-{node.uid}"
    ports, seen, polymorphic_types = {}, set(), []
    xml_root_name = None
    for uid in node.terminals:
        term = graph.terminals[uid]
        binding = graph.bindings.get(term.binding)
        if not binding:
            return None
        slot = binding.fields["parmIndex"].value if "parmIndex" in binding.fields else 0
        if slot in seen or slot not in slots:
            return None
        seen.add(slot)
        port, direction, dtype = slots[slot]
        fixed_point_result = (port == "result" and direction == "source" and
                              operation in {"numeric.fixed_point.from_number", "numeric.fixed_point.cast_from_i8"})
        if binding.kind != "parm" and not (fixed_point_result and binding.kind == "overridableParm"):
            return None
        if bool((binding.flags or 0) & 1) != (direction == "source") or (uid in wired and term.direction != direction):
            return None
        optional_input = ((operation == "file.create_folder" and port == "prompt") or
                               (operation == "file.list_folder" and port in {"datalog_type", "pattern"}) or
                               (operation in {"file.copy", "file.move"} and port in {"prompt", "destination", "overwrite"}) or
                               (operation == "file.delete" and port in {"prompt", "confirm", "entire_hierarchy"}) or
                               (operation == "file.set_permissions" and port in {"owner", "group"}) or
                               (operation == "file.set_type_creator" and port in {"type", "creator"}) or
                               (operation == "file.deny_access" and port == "mode") or
                               (operation == "file.binary_read_preallocated" and port == "byte_order") or
                               (operation == "string.conversion.unflatten_from_string" and port in {"byte_order", "includes_size"}) or
                               (operation == "string.conversion.unflatten_from_json" and port in
                                {"path", "default_null_elements", "enable_labview_extensions", "strict_validation"}) or
                               (operation == "string.conversion.flatten_to_json" and port == "enable_labview_extensions"))
        if direction == "sink" and port != "error_in" and not optional_input and uid not in wired:
            return None
        actual = types(binding)
        if operation == "file.deny_access" and port == "mode" and (
                binding.type_kind != "UnitUInt16" or not actual.startswith('enum<') or
                tuple(binding.enum_labels) != ("deny read/write", "deny write-only", "deny none")):
            return None
        if operation == "numeric.conversion.to_i32" and port == "value" and (
                binding.type_kind != "UnitUInt16" or not actual.startswith('enum<') or not binding.enum_labels):
            return None
        if operation == "numeric.conversion.coerce_to_type" and actual not in (
                "i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64", "f32", "f64"):
            return None
        if operation == "comparison.empty_array" and port == "x" and not actual.startswith("array<"):
            return None
        # Variant To Data accepts the complete value at its Variant input. NI
        # records the incoming concrete type on this parameter when coerced.
        variant_input = operation == "variant.to_data" and port == "variant"
        if actual == "unknown" or (dtype is not None and actual != dtype and not variant_input):
            return None
        if operation == "file.flatten_to_xml" and port == "data":
            drivers = [graph.signals[sid].source for sid in graph.diagrams[node.diagram].signals
                       if uid in graph.signals[sid].targets]
            if len(drivers) != 1 or drivers[0] is None:
                return None
            source = graph.bindings.get(graph.terminals[drivers[0]].binding)
            if source is None or types(source) != actual:
                return None
            xml_root_name = source.type_label or ""
        if dtype is None:
            polymorphic_types.append(types.schema(binding).representation())
        ports[uid] = owner, port
    if seen != slots.keys() or any(t != polymorphic_types[0] for t in polymorphic_types[1:]):
        return None
    obj = {"id": owner, "kind": "primitive", "type": "frog.studio." + operation,
           "palette_catalog_id": operation, "label_visible": False}
    if operation == "application_control.close_reference":
        if node.flags != 0x280 or not node.fields.get("shortCount") or node.fields["shortCount"].value != 2:
            return None
        obj["studio_application_control"] = {
            "profile": "frog.studio.application_control@1", "kind": "close", "expected_class": "frog.program",
            "method_id": "", "parameters": [], "properties": [],
            "target": {"kind": "unbound", "owner_document": "", "widget_id": ""},
            "value_schema": {"canonical": "unknown", "children": [], "field_names": [],
                             "choice_kind": "none", "choices": []}}
    if operation in file_modes or operation in ("application_control.close_reference", "variant.labview.from_flattened_string"):
        obj["labview_resource_error_call_chain"] = ""
    if operation in _DESERIALIZED_OUTPUTS:
        obj["labview_resource_error_call_chain"] = ""
    if operation == "string.conversion.flatten_to_json":
        obj["json_labview_ordinal_keys"] = True
    if xml_root_name is not None:
        obj["file_xml_labview_root_name"] = xml_root_name
    return obj, ports


def physical_unit_conversion(node, graph, wired):
    cast = node.kind == "prim" and primitive_identity(node) == (1079, 116)
    if not cast and node.kind != "uCast":
        return None
    expected_count = 3 if cast else 2
    if len(node.terminals) != expected_count or not all(uid in wired for uid in node.terminals):
        return None
    terminals = [graph.terminals[uid] for uid in node.terminals]
    bindings = [graph.bindings.get(term.binding) for term in terminals]
    if any(binding is None for binding in bindings):
        return None
    name = f"lv-node-{node.uid}"
    if cast:
        slots = {}
        for term, binding in zip(terminals, bindings, strict=True):
            parameter = binding.fields.get("parmIndex")
            slot = parameter.value if parameter else 0
            unit = physical_unit(binding.physical_dimensions)
            if (binding.kind != "parm" or binding.type_kind != "UnitFloat64" or not unit
                    or slot not in (0, 1, 2) or slot in slots
                    or term.direction != ("source" if slot == 2 else "sink")
                    or bool((binding.flags or 0) & 1) != (slot == 2)):
                return None
            slots[slot] = (term.uid, unit)
        if slots[1][1] != slots[2][1]:
            return None
        source, target = slots[0][1], slots[1][1]
        obj = operation(name, "frog.studio.numeric.conversion.coerce_to_type", "numeric.conversion.coerce_to_type",
                        physical_unit=source, text=target,
                        label=f"Cast Unit Bases ({source} → {target})", label_visible=True)
        return obj, {slots[slot][0]: (name, port) for slot, port in enumerate(("data_in", "type", "data_out"))}, None

    conn = {term.direction: (term.uid, binding) for term, binding in zip(terminals, bindings, strict=True)}
    if conn.keys() != {"sink", "source"}:
        return None
    input_uid, input_binding = conn["sink"]
    output_uid, output_binding = conn["source"]
    if (input_binding.kind, output_binding.kind) != ("bDDCO", "bDDCO") or (
            input_binding.type_kind, output_binding.type_kind) != ("UnitFloat64", "NumFloat64"):
        return None
    source = physical_unit(input_binding.physical_dimensions)
    field = node.fields.get("textNodeLabel")
    text_records = [child for child in field.children if child.tag == "textRec"] if field else []
    labels = [child.payload for child in text_records[0].children if child.tag == "text"] if len(text_records) == 1 else []
    if source != "m" or len(labels) != 1 or labels[0] is None or labels[0].rstrip(b" ") != b"cm":
        return None
    box = layout(node.bounds)
    factor = convert_constant(f"{node.uid}-unit-factor", "f64", 100.0, box["x"] - 88, box["y"] + box["height"] + 8)
    obj = operation(name, "frog.core.mul", "numeric.multiply", physical_unit=source, text="cm",
                    label="Convert Unit (cm)", label_visible=True)
    return obj, {input_uid: (name, "a"), output_uid: (name, "result")}, factor


def select_strings(node, graph, types, wired):
    # Select consumes both strings and the predicate before delivering either
    # input. Preserve that dependency with two input tunnels on one typed Case.
    signature = ("structures.select", {0: ("result", "source", "string"), 1: ("false", "sink", "string"),
                                        2: ("select", "sink", "bool"), 3: ("true", "sink", "string")})
    binding = value_primitive(node, graph, types, wired, signature)
    if binding is None:
        return None
    operation, terminals = binding
    owner = operation["id"]
    case = structure(owner, "case_structure")
    case.update(structure_type="case", case_profile="frog.case-editing@1", binding_profile="frog.typed-binding@1",
                structure_terminals={"selector": _terminal_record("bool", "selector", "selector", "selected_case", True)})
    # Allocate enough space to distinguish both inputs in the authoring view.
    box = layout(node.bounds)
    case["layout"] = bounds(box["x"], box["y"], max(box["width"], 112), max(box["height"], 80))
    for name, output, position in (("true", False, 0.25), ("false", False, 0.75), ("result", True, 0.5)):
        case["boundary"]["outputs" if output else "inputs"].append({"id": name, "type": "string"})
        case["structure_tunnels"].append({"id": name, "side": "right" if output else "left",
                                         "normalized_position": position, "value_type": "string",
                                         "output_from_structure": output})
    for value in (False, True):
        arm = str(value).lower()
        body = draft_diagram()
        body["edges"].append({"id": f"{owner}-{arm}-result",
                              "from": {"node": owner, "port": boundary_port(arm, "output")},
                              "to": {"node": owner, "port": boundary_port("result", "input")}})
        case["regions"].append({"id": f"{owner}-region-{arm}", "title": str(value), "diagram": body,
                                "matches": [{"kind": "boolean_exact", "value": value}]})
    ports = {uid: (owner, "selector" if name == "select" else
                   boundary_port(name, "output" if name == "result" else "input"))
             for uid, (_, name) in terminals.items()}
    return case, ports


def append_array(node, graph, types):
    if node.kind != "aBuild":
        return None
    operands, result = node.fields.get("dcoList"), node.fields.get("dcoAgg")
    if not operands or not result:
        return None
    terminals = []
    for uid in node.terminals:
        term = graph.terminals[uid]
        binding = graph.bindings.get(term.binding)
        if not binding or term.direction not in ("source", "sink"):
            return None
        terminals.append((uid, binding.uid, binding.kind, types(binding), binding.flags or 0, term.direction == "source"))
    ports = append_ports(node.flags, [v.uid for v in operands.children], result.uid, terminals)
    if not ports:
        return None
    node_id = f"lv-node-{node.uid}"
    return ({"id": node_id, "kind": "primitive", "type": "frog.studio.array.build", "palette_catalog_id": "array.build",
             "build_array_inputs": len(operands.children), "build_array_concatenate": False, "label_visible": False},
            {uid: (node_id, port) for uid, port in ports.items()})


def resource_primitive(node, graph, types, wired):
    if node.kind != "prim":
        return None
    if len(node.terminals) == 1:
        terminal = graph.terminals[node.terminals[0]]
        binding = graph.bindings.get(terminal.binding)
        if is_quit_application(node, binding) and terminal.direction == "sink" and types(binding) == "bool":
            origin = f"lv-node-{node.uid}"
            cfg = {"profile": "frog.studio.application_control@1", "kind": "invoke",
                   "expected_class": "frog.application", "method_id": "application.quit",
                   "target": {"kind": "this_application", "owner_document": "", "widget_id": ""},
                   "properties": [], "parameters": [],
                   "value_schema": {"canonical": "unknown", "children": [], "choice_kind": "none",
                                    "choices": [], "field_names": []}}
            return ({"id": origin, "kind": "primitive", "type": "frog.studio.application_control.invoke_node",
                     "palette_catalog_id": "application_control.invoke_node", "label_visible": False,
                     "studio_application_control": cfg}, {terminal.uid: (origin, "parameter:quit:in")})
    key = primitive_identity(node)
    if key == (1168, 161):
        return array_to_cluster(node, graph, types, wired)
    if key == (1516, 136):
        return select_strings(node, graph, types, wired)
    if key in FIXED_POINT_PRIMITIVES:
        return fixed_point_primitive(node, graph, types, wired, FIXED_POINT_PRIMITIVES[key])
    if key in _VALUE_PRIMITIVES:
        return value_primitive(node, graph, types, wired, _VALUE_PRIMITIVES[key])
    if key in OPERATIONS:
        kind_, palette, _, _, params = OPERATIONS[key]
        obj = {"id": f"lv-node-{node.uid}", "kind": "primitive", "type": kind_,
               "palette_catalog_id": palette, "label_visible": False}
        slots = dict(params)
        slots[0] = "result" if params else "count"
        assigned = {}
        representations = {}
        for uid in node.terminals:
            term = graph.terminals[uid]
            binding = graph.bindings.get(term.binding)
            if binding is None:
                return None
            slot = binding.fields["parmIndex"].value if "parmIndex" in binding.fields else 0
            overridden = binding.fields.get("override")
            expected = result_binding(key) if slot == 0 else ("parm", None)
            if (slot not in slots or slot in assigned or term.direction != ("sink" if slot else "source")
                    or (binding.kind, overridden.value if overridden else None) != expected):
                return None
            assigned[slot] = uid
            representations[slot] = types(binding)
        if assigned.keys() == slots.keys() and matches_operation_types(
                key, [representations[slot] for slot, _ in params], representations[0]):
            return obj, {uid: (obj["id"], slots[slot]) for slot, uid in assigned.items()}
        return None
    if key == (1809, 139):
        return array_view_size_1d(node, graph, types)
    if key == (1169, 162):
        return cluster_to_array(node, graph, types, wired)
    if key not in _RESOURCE_PRIMITIVES:
        return None
    operation, slots = _RESOURCE_PRIMITIVES[key]
    node_id = f"lv-node-{node.uid}"
    ports, schemas, seen = {}, {}, set()
    for uid in node.terminals:
        terminal = graph.terminals[uid]
        binding = graph.bindings.get(terminal.binding)
        if binding is None or binding.kind != "parm":
            return None
        slot = binding.fields["parmIndex"].value if "parmIndex" in binding.fields else 0
        if slot not in slots or slot in seen:
            return None
        seen.add(slot)
        port = slots[slot]
        if operation.startswith("synchronization.occurrences."):
            output = operation.endswith(".generate") or port == "timed_out"
        else:
            output = slot >= (4 if operation in ("synchronization.queue.status", "synchronization.notifier.status") else 7)
        if bool((binding.flags or 0) & 1) != output:
            return None
        if uid in wired and terminal.direction != ("source" if output else "sink"):
            return None
        dtype = types(binding)
        if dtype == "unknown" or dtype != _SERVICE_PORT_TYPES.get(port, dtype):
            return None
        if port == "priority":
            _, representation, labels = types.enums.get(dtype, (None, None, []))
            if labels != ["high priority", "normal priority"] or (uid in wired and representation != "u32"):
                return None
        if not output and uid not in wired and port in ("queue", "element", "element_type", "data_type", "data",
                                                       "user_event", "registration_in", "notifier", "notifiers",
                                                       "notification", "occurrence"):
            return None
        schemas[port] = dtype
        ports[uid] = (node_id, port)
    if seen != slots.keys():
        return None
    obj = {"id": node_id, "kind": "primitive", "type": "frog.studio." + operation,
           "palette_catalog_id": operation, "label_visible": False}
    if operation in ("dialog.events.generate_user_event", "dialog.events.unregister_for_events",
                     "dialog.events.flush_event_queue"):
        obj["labview_resource_error_call_chain"] = ""
    if operation.startswith("synchronization.occurrences."):
        return obj, ports
    is_queue = operation.startswith("synchronization.queue.")
    ref_ports = ("queue", "queue_out") if is_queue else ("user_event", "user_event_out")
    prefix = 'ref<"frog.sync.queue",' if is_queue else 'ref<"frog.events.user",'
    if operation.startswith("synchronization.notifier."):
        ref_ports, prefix = ("notifier", "notifier_out"), 'ref<"frog.sync.notifier",'
        obj["labview_resource_error_call_chain"] = ""
        if "notifiers" in schemas:
            ref_ports = ("notifiers", "notifiers_out")
    if operation in ("dialog.events.unregister_for_events", "dialog.events.flush_event_queue"):
        ref_ports, prefix = ("registration_in", "registration_out"), 'ref<"frog.events.registration",'
    references = {schemas[name] for name in ref_ports if name in schemas}
    if len(references) != 1:
        return None
    reference = references.pop()
    if "notifiers" in schemas:
        if not reference.startswith("array<") or not reference.endswith(">"):
            return None
        reference = reference[6:-1]
    if not reference.startswith(prefix) or not reference.endswith(">"):
        return None
    payload = reference[len(prefix):-1]
    if any(schemas[name] != f"array<{payload}>" for name in ("remaining_elements", "elements", "notifications") if name in schemas):
        return None
    if any(schemas[name] != payload for name in ("element", "overflow_element", "element_type", "data_type", "data",
           "notification", "last_notification", "latest_notification", "canceled_notification") if name in schemas):
        return None
    return obj, ports


def marker(node_id, title, terms, graph, types, reason, rect, connector=()):
    """A non-executable editable object. Every visible port has a saved source UID."""
    ports, endpoints = [], {}
    saved_ports = {row["terminal_uid"]: row for row in connector}
    for source, direction in (("source", "output"), ("sink", "input")):
        side = [graph.terminals[t] for t in terms if (saved_ports[t]["direction"] == direction if t in saved_ports
                                                     else graph.terminals[t].direction == source)]
        for index, terminal in enumerate(side):
            binding = graph.bindings.get(terminal.binding)
            key = f"lv-port-{terminal.uid}"
            label = binding.type_label if binding and binding.type_label else f"Terminal {terminal.uid}"
            declaration = saved_ports.get(terminal.uid, {})
            ports.append({"id": key, "source_port_id": key, "direction": direction,
                          "label": declaration.get("label", label), "value_type": declaration.get("value_type") or types(binding),
                          "normalized_x": int(source == "source"), "normalized_y": (index + 0.5) / len(side)})
            endpoints[terminal.uid] = (node_id, key)
    obj = {"id": node_id, "kind": "primitive", "type": "frog.studio.import.labview.untranslated",
           "label": title, "label_visible": True, "documentation": {"summary": reason},
           "call": {"ports": ports}, "layout": layout(rect, 92, max(36, len(ports) * 6))}
    return obj, endpoints


def fit_regions(diagram):
    """Place each saved coordinate space inside its owner, allowing for native node sizes."""
    nodes = [obj for obj in diagram["nodes"] if not obj.get("constant_owner_node_id")]
    for obj in nodes:
        box = obj["layout"]
        for region in obj.get("regions", ()):
            width, height = fit_regions(region["diagram"])
            box["width"] = max(box["width"], width + 112)
            box["height"] = max(box["height"], height + 96)
    if not nodes:
        return 0, 0
    used = set()
    for obj in nodes:
        box = obj["layout"]
        while (box["x"], box["y"]) in used:
            box["y"] += box["height"] + 24
        used.add((box["x"], box["y"]))
    # Expand source coordinate intervals only where native objects need more room.
    # Preserve an aligned row or column when its source coordinates coincide.
    for axis, extent in (("x", "width"), ("y", "height")):
        starts = sorted({obj["layout"][axis] for obj in nodes})
        arranged = {pos: pos - starts[0] for pos in starts}
        other, other_size = ("y", "height") if axis == "x" else ("x", "width")
        for pos in starts:
            for obj in (o for o in nodes if o["layout"][axis] == pos):
                box = obj["layout"]
                for following in nodes:
                    next_box = following["layout"]
                    next_pos = next_box[axis]
                    if next_pos <= pos:
                        continue
                    if box[other] < next_box[other] + next_box[other_size] and next_box[other] < box[other] + box[other_size]:
                        arranged[next_pos] = max(arranged[next_pos], arranged[pos] + box[extent] + 32)
        for obj in nodes:
            obj["layout"][axis] = arranged[obj["layout"][axis]]
    fields = {}
    for field in diagram["nodes"]:
        if owner := field.get("constant_owner_node_id"):
            fields.setdefault(owner, []).append(field)
    owners = list(nodes)
    while owners:
        owner = owners.pop()
        for field in fields.pop(owner["id"], ()):
            field["layout"]["x"] += owner["layout"]["x"]
            field["layout"]["y"] += owner["layout"]["y"]
            owners.append(field)
    return (max(obj["layout"]["x"] + obj["layout"]["width"] for obj in nodes),
            max(obj["layout"]["y"] + obj["layout"]["height"] for obj in nodes))


def offset_regions(diagram, x, y):
    for obj in diagram["nodes"]:
        box = obj["layout"]
        box["x"] += x
        box["y"] += y
        for region in obj.get("regions", ()):
            offset_regions(region["diagram"], box["x"] + 56, box["y"] + 56)


def display_targets(vi, displays, types):
    if not displays or b"FPHb" not in vi.blocks:
        return {}
    root = field(heap_root(vi, b"FPHb"), "root", "FPHb")
    pane = field(root, "paneHierarchy", "FPHb")
    targets = {}
    for widget in items(field(pane, "zPlaneList", "FPHb"), "FPHb"):
        if kind(widget) != "fPDCO":
            continue
        body = field(widget, "ddo", "FPHb", optional=True)
        if body is None:
            continue
        display = body.attribs.get(ATTR_UID)
        if display not in displays:
            continue
        require(display not in targets, "control_reference_target", "Multiple controls own the same display.", "FPHb")
        uid = identity(widget, "FPHb")
        location = f"FPHb/uid:{uid}"
        target = {"display_uid": display, "widget_uid": uid}
        try:
            td = types.table.heap(widget, "typeDesc", location)
            target["value_type"] = types.table.describe(td, location).native_type(types.encoding)
        except ProfileRefusal as exc:
            target["type_diagnostic"] = str(exc)
        targets[display] = target
    return targets


def static_control_targets(vi, graph, types):
    references = {node.uid: node.fields["ddo"].uid for node in graph.nodes.values()
                  if node.kind == "ctlRefConst" and "ddo" in node.fields and node.fields["ddo"].uid}
    targets = display_targets(vi, set(references.values()), types)
    return {node: targets[display] for node, display in references.items() if display in targets}


def boolean_control_access(node, graph, types, wired, target, panel):
    """Keep a static control's DDO identity and a wired Boolean Visible property's error chain."""
    if node.kind not in ("ctlRefConst", "propNode"):
        return None
    uid = f"lv-node-{node.uid}"
    terms = [graph.terminals[t] for t in node.terminals]
    ref = 'ref<"frog.control.boolean",bool>'
    if node.kind == "ctlRefConst":
        widget = panel.get(target["widget_uid"]) if target else None
        if (not widget or len(terms) != 1 or terms[0].direction != "source"
                or target.get("value_type") != "bool" or widget["valueType"] != "bool"):
            return None
        binding = graph.bindings.get(terms[0].binding)
        if not binding or binding.kind != "ctlRefDCO" or types(binding) != ref:
            return None
        kind, operation, rows = "reference", "reference", []
        address = {"kind": "widget", "owner_document": "", "widget_id": widget["id"]}
        ports = {terms[0].uid: (uid, "reference_out")}
        value = types.schema(binding).value_children()[0]
    else:
        name = node.fields.get("nodeName")
        if not name or name.payload != b"Bool" or len(terms) != 5:
            return None
        slots = {0x10000: ("reference_in", "sink", ref), 0x40001: ("reference_out", "source", ref),
                 0x20000: ("error_in", "sink", _ERROR), 0x80001: ("error_out", "source", _ERROR)}
        ports = {}
        for term in terms:
            binding = graph.bindings.get(term.binding)
            if not binding:
                return None
            if binding.kind == "propItem":
                prop = binding.fields.get("propList")
                if not prop or len(prop.children) != 1 or prop.children[0].kind != "propItemInfo":
                    return None
                fields = {f.tag: f.payload for f in prop.children[0].children}
                if (fields.get("PropItemName") != b"Visible" or fields.get("PropItemCode") != b"\x063\x20\x00"
                        or binding.flags not in (None, 0) or term.uid not in wired):
                    return None
                port, direction, dtype = "property:visible", "sink", "bool"
                value = types.schema(binding)
            elif binding.kind == "hGrowCItem" and binding.flags in slots:
                port, direction, dtype = slots[binding.flags]
            else:
                return None
            if (types(binding) != dtype or (term.uid in wired and term.direction != direction)
                    or (port == "reference_in" and term.uid not in wired)):
                return None
            ports[term.uid] = (uid, port)
        if {port for _, port in ports.values()} != {"reference_in", "reference_out", "error_in", "error_out", "property:visible"}:
            return None
        kind, operation = "property", "property_node"
        rows = [{"id": "visible", "member_id": "interaction.visible", "mode": "write"}]
        address = {"kind": "unbound", "owner_document": "", "widget_id": ""}
    catalog = "application_control." + operation
    return ({"id": uid, "kind": "primitive", "type": "frog.studio." + catalog, "palette_catalog_id": catalog,
             "label_visible": False, "studio_application_control": {"profile": "frog.studio.application_control@1",
             "kind": kind, "expected_class": "frog.control.boolean", "method_id": "", "properties": rows,
             "parameters": [], "target": address, "value_schema": resource_payload(value, types.encoding)}}, ports)


def adapt_sgl_calibration(node, obj, ports, graph, types, diagram, extra_consumers):
    """Keep the saved connector types and replace only the Y samples of a Waveform."""
    from import_labview_interfaces import F64_WAVEFORM_TYPE

    saved_types = {uid: types(graph.bindings[graph.terminals[uid].binding]) for uid in ports}
    waveform = F64_WAVEFORM_TYPE in saved_types.values()
    if obj["palette_catalog_id"] == "numeric.scaling.convert_rtd_reading":
        obj["labview_calibration_arithmetic"] = "rtd"
    elif obj["palette_catalog_id"] == "numeric.scaling.convert_thermocouple_reading":
        obj["labview_calibration_arithmetic"] = "waveform" if waveform else "sgl"
    box = layout(node.bounds)
    adaptations = {}
    next_input_y = box["y"]
    for uid, (_, port) in ports.items():
        term = graph.terminals[uid]
        dtype = saved_types[uid]
        output = term.direction == "source"
        if dtype == F64_WAVEFORM_TYPE:
            catalog = "cluster.bundle_by_name" if output else "cluster.unbundle_by_name"
            helper = obj["id"] + ("-replace-Y" if output else "-read-Y")
            diagram["nodes"].append(operation(
                helper, "frog.studio." + catalog, catalog, cluster_function_terminals=1,
                cluster_field_names=["Y"], cluster_field_id_paths=[["Y"]],
                layout=bounds(box["x"] + box["width"] + 30 if output else box["x"] - 150,
                              box["y"], 72, 32)))
            native_end = {"node": obj["id"], "port": port}
            sample_end = {"node": helper, "port": "element1"}
            start, end = (native_end, sample_end) if output else (sample_end, native_end)
            diagram["edges"].append({"id": helper + "-wire", "from": start, "to": end})
            ports[uid] = (helper, "result" if output else "cluster")
            if output:
                replacement = helper
            else:
                original = uid
            adaptations[helper] = catalog
            continue
        suffix = "to_sgl" if output else {"f32": "to_dbl", "array<f32>": "to_dbl", "u16": "to_i32"}[dtype]
        catalog = "numeric.conversion." + suffix
        cast_id = obj["id"] + "-conversion-" + str(uid)
        if output:
            left, top = box["x"] + box["width"] + 20, box["y"]
        else:
            left, top = box["x"] - 72, next_input_y
            next_input_y += 38
        diagram["nodes"].append(operation(cast_id, "frog.studio." + catalog, catalog,
                                          layout=bounds(left, top, 48, 30)))
        native_end = {"node": obj["id"], "port": port}
        cast_end = {"node": cast_id, "port": "value" if output else "result"}
        start, end = (native_end, cast_end) if output else (cast_end, native_end)
        diagram["edges"].append({"id": cast_id + "-wire", "from": start, "to": end})
        ports[uid] = (cast_id, "result" if output else "value")
        adaptations[cast_id] = catalog
    if waveform:
        extra_consumers[original] = [(replacement, "cluster")]
    return adaptations


def project_document(source, vi, panel, panel_notes, calls, graph, output, member_class=None, class_refs=None, types=None):
    diagrams = {uid: draft_diagram() for uid in graph.diagrams}
    if types is None:
        types = BindingTypes(vi)
    control_targets = static_control_targets(vi, graph, types)
    loop_modes = loop_tunnel_modes(graph, types) if vi.getFileVersion()["major"] in (20, 26) else {}
    notes = list(panel_notes)
    endpoints, signals, source_nodes, expansions = {}, {}, {}, {}
    translated_xnodes = {uid for uid, (obj, _, _, _) in calls.items() if obj is not None and graph.nodes[uid].kind == "xNode"}
    source_only_regions = set()
    pending_regions = [region for uid in translated_xnodes for region in graph.nodes[uid].regions]
    while pending_regions:
        region = pending_regions.pop()
        if region in source_only_regions:
            continue
        source_only_regions.add(region)
        for child in graph.diagrams[region].nodes:
            pending_regions.extend(graph.nodes[child].regions)
    extra_consumers = {}
    signal_uses = defaultdict(list)
    for signal in graph.signals.values():
        for terminal in signal.endpoints:
            signal_uses[terminal].append(signal)
    wired = set(signal_uses)
    event_displays = {node.uid: event_control_displays(node) for node in graph.nodes.values() if node.kind == "eventStruct"}
    display_owners = display_targets(vi, {display for row in event_displays.values() for display in row.values()}, types)
    event_controls = {}
    for owner, by_index in event_displays.items():
        event_controls[owner] = {}
        for region in graph.nodes[owner].regions:
            target = display_owners.get(by_index.get(graph.diagrams[region].index))
            if target and target["widget_uid"] in panel:
                event_controls[owner][region] = panel[target["widget_uid"]]
    close_filters = {node.uid: panel_close_responses(graph, node, types, wired)
                     for node in graph.nodes.values() if node.kind == "eventStruct"}
    response_owners = {response: (owner, region, terminal)
                       for owner, regions in close_filters.items() for region, (response, terminal) in regions.items()}
    data_shelves = {region: (*shelf, {}) for regions in close_filters.values() for region in regions
                    if (shelf := unwired_panel_close_data(graph, region, types, wired))}
    for controls in event_controls.values():
        for region, widget in controls.items():
            if (shelf := value_change_data(graph, region, widget, types, signal_uses)):
                data_shelves[region] = shelf
    data_shelf_nodes = {uid: (region, fields, ports) for region, (uid, fields, ports) in data_shelves.items()}
    diagnostics = {entry["uid"]: entry for group in projection_requirement_diagnostics(vi)
                   for entry in group["occurrences"] if entry["source"].startswith("BDHb/")}

    def insert(diagram_uid, obj, ports):
        require(not (endpoints.keys() & ports.keys()), "duplicate_terminal", "Two objects claim a terminal.", "BDHb")
        diagrams[diagram_uid]["nodes"].append(obj)
        endpoints.update(ports)

    def retain_expansion(region):
        name = output.parent / (output.stem + ".regions") / f"diagram-{region}.frog"
        expansions[region] = name
        return name

    for node in graph.nodes.values():
        if node.kind == "sRN":
            continue
        if node.uid in data_shelf_nodes:
            region, fields, ports = data_shelf_nodes[node.uid]
            owner = graph.diagrams[region].owner
            require(not (endpoints.keys() & ports.keys()), "duplicate_terminal", "Two objects claim a terminal.", "BDHb")
            endpoints.update(ports)
            source_nodes[node.uid] = {"node": f"lv-node-{owner}", "class": node.kind, "diagram": region,
                                      "bounds": node.bounds, "terminals": list(node.terminals),
                                      "fields": {name: source_field(info) for name, info in node.fields.items()},
                                      "event_data_fields": fields}
            continue
        if node.uid in response_owners:
            owner, region, terminal = response_owners[node.uid]
            owner_id = f"lv-node-{owner}"
            require(terminal not in endpoints, "duplicate_terminal", "Two objects claim the filter response terminal.", "BDHb")
            endpoints[terminal] = (owner_id, "event_response.discard")
            source_nodes[node.uid] = {"node": owner_id, "class": node.kind, "diagram": region,
                                      "bounds": node.bounds, "terminals": list(node.terminals),
                                      "fields": {name: source_field(info) for name, info in node.fields.items()},
                                      "response_port": "event_response.discard"}
            continue
        call, ports, call_notes, defaults = calls.get(node.uid, (None, {}, [], []))
        calibration_adaptations = None
        if node.diagram not in source_only_regions:
            notes.extend(call_notes)
        merge = merge_error_ports(graph, node) if node.kind == "mergeErrors" else None
        translated = (resource_primitive(node, graph, types, wired) or formatted_string(node, graph, types, wired)
                      or append_array(node, graph, types) or initialize_array_1d(node, graph, types)
                      or cluster_array_build(node, graph, types, wired)
                      or named_cluster_operation(node, graph, types) or close_own_front_panel(node, graph, types, wired)
                      or boolean_control_access(node, graph, types, wired, control_targets.get(node.uid), panel))
        private = private_field_nodes(node, graph, types, *member_class, wired) if member_class else None
        if node.regions and node.kind in STRUCTURE_KINDS:
            obj, ports, region_notes = project_region_owner(graph, node, diagrams, types, close_responses=close_filters.get(node.uid),
                                                           event_controls=event_controls.get(node.uid),
                                                           loop_modes=loop_modes)
            if node.kind == "eventStruct":
                for region, row in zip(node.regions, obj["regions"], strict=True):
                    if region in data_shelves:
                        row["event_data_fields"] = data_shelves[region][1]
                        row["studio_event_data_node_visible"] = True
                        event = row["event"]
                        if event["kind"] == "value_change":
                            event["studio_bindings"] = [{"kind": "value_change", "source": event["source"]}]
            notes.extend(region_notes)
        elif isinstance(call, ByteArrayChecksum):
            obj = call.operation
            left, top = node.bounds[:2]
            selector = convert_constant(f"{node.uid}-algorithm", "string", call.algorithm, left - 100, top - 52)
            region = diagrams[node.diagram]
            region["nodes"].append(selector)
            region["edges"].append({"id": selector["id"] + "-wire", "from": {"node": selector["id"], "port": "value"},
                                    "to": {"node": obj["id"], "port": "algorithm"}})
        elif isinstance(call, RgbToColor):
            obj = call.result
            result_id = obj["id"]
            red_id, gb_id = result_id + "-red-u16", result_id + "-green-blue"
            x, y = node.bounds[:2]
            helpers = ((red_id, "numeric.conversion.to_u16", "hi", y - 56),
                       (gb_id, "numeric.data_manipulation.join_numbers", "lo", y + 56))
            for helper, catalog, end_port, top in helpers:
                diagrams[node.diagram]["nodes"].append(operation(
                    helper, "frog.studio." + catalog, catalog, layout=bounds(x - 76, top, 48, 32)))
                diagrams[node.diagram]["edges"].append({"id": helper + "-wire",
                    "from": {"node": helper, "port": "result"}, "to": {"node": result_id, "port": end_port}})
            colors = {"red": (red_id, "value"), "green": (gb_id, "hi"), "blue": (gb_id, "lo")}
            ports = {uid: colors.get(endpoint[1], endpoint) for uid, endpoint in ports.items()}
        elif isinstance(call, IndexedArrayUpdate):
            obj = call.replacement
            region = diagrams[node.diagram]
            # Keep the saved connector position and place the expansion above its source diagram.
            top = min([node.bounds[1], *(n.bounds[1] for n in graph.nodes.values()
                                         if n.diagram == node.diagram and n.bounds),
                       *(t.bounds[1] for t in graph.terminals.values() if t.diagram == node.diagram and t.bounds),
                       *(n["layout"]["y"] for n in region["nodes"] if "layout" in n)]) - 64
            read_id, adjust_id = obj["id"] + "-index", obj["id"] + "-adjust"
            region["nodes"].extend([
                operation(read_id, "frog.studio.array.index", "array.index", index_default_if_out_of_bounds=True,
                          layout=bounds(node.bounds[0] - 96, top, 64, 32)),
                operation(adjust_id, "frog.studio." + call.numeric_operation, call.numeric_operation,
                          layout=bounds(node.bounds[0], top, 64, 32))])
            region["edges"].extend([
                {"id": read_id + "-wire", "from": {"node": read_id, "port": "element"},
                 "to": {"node": adjust_id, "port": "in"}},
                {"id": adjust_id + "-wire", "from": {"node": adjust_id, "port": "result"},
                 "to": {"node": obj["id"], "port": "subset"}}])
            for uid, (_, port) in ports.items():
                if port in ("array", "index"):
                    extra_consumers[uid] = [(read_id, port)]
        elif call is not None:
            obj = call
            if obj.get("palette_catalog_id") in SGL_CALIBRATION_OPERATIONS:
                calibration_adaptations = adapt_sgl_calibration(
                    node, obj, ports, graph, types, diagrams[node.diagram], extra_consumers)
            if node.uid in translated_xnodes:
                for region in node.regions:
                    retain_expansion(region)
            if defaults:
                input_y = {p["id"]: p["normalized_y"] for p in obj["call"]["ports"] if p["direction"] == "input"}
                bottom = None
                for slot, _, dtype, value in sorted(defaults, key=lambda entry: input_y[entry[0]]):
                    literal = convert_constant(f"call-{node.uid}-{slot}", dtype, value, 0, 0)
                    box = literal["layout"]
                    box["x"] = node.bounds[0] - box["width"] - 20
                    y = node.bounds[1] + (node.bounds[3] - node.bounds[1]) * input_y[slot] - box["height"] / 2
                    box["y"] = y if bottom is None else max(bottom + 6, y)
                    bottom = box["y"] + box["height"]
                    diagrams[node.diagram]["nodes"].append(literal)
                    diagrams[node.diagram]["edges"].append({
                        "id": literal["id"] + "-wire", "from": {"node": literal["id"], "port": "value"},
                        "to": {"node": obj["id"], "port": slot}})
        elif opened := (front_panel_open(node, graph, types, wired) or register_user_event(node, graph, types, wired)):
            obj, ports, helpers, links = opened
            diagrams[node.diagram]["nodes"].extend(helpers)
            diagrams[node.diagram]["edges"].extend(links)
        elif reference_cast := to_more_specific_class(node, graph, types, wired):
            obj, ports = reference_cast
        elif app_kind := application_kind(node, graph, types, wired):
            obj, ports, selector, edge = app_kind
            diagrams[node.diagram]["nodes"].append(selector)
            diagrams[node.diagram]["edges"].append(edge)
        elif unit := physical_unit_conversion(node, graph, wired):
            obj, ports, factor = unit
            if factor is not None:
                diagrams[node.diagram]["nodes"].append(factor)
                diagrams[node.diagram]["edges"].append({
                    "id": factor["id"] + "-wire", "from": {"node": factor["id"], "port": "value"},
                    "to": {"node": obj["id"], "port": "b"}})
        elif translated is not None:
            obj, ports = translated
            for uid, (target_id, port) in ports.items():
                if uid not in wired or not (conversion := user_event_priority_conversion(obj, port)):
                    continue
                box = layout(node.bounds)
                conversion["layout"] = bounds(box["x"] - 64, box["y"] + box["height"], 48, 32)
                diagram = diagrams[node.diagram]
                diagram["nodes"].append(conversion)
                cast = conversion["id"]
                diagram["edges"].append({"id": cast + "-wire", "from": {"node": cast, "port": "result"},
                                         "to": {"node": target_id, "port": port}})
                ports[uid] = (cast, "value")
            if obj.get("palette_catalog_id") == _ENQUEUE[0] and primitive_identity(node) == _ENQUEUE_AT_FRONT:
                box = layout(node.bounds)
                option = convert_constant(f"{node.uid}-at-front", "bool", True, 0, 0)
                option["layout"]["x"] = box["x"] - option["layout"]["width"] - 24
                option["layout"]["y"] = box["y"] + box["height"] + 8
                diagrams[node.diagram]["nodes"].append(option)
                diagrams[node.diagram]["edges"].append({
                    "id": option["id"] + "-wire", "from": {"node": option["id"], "port": "value"},
                    "to": {"node": obj["id"], "port": "at_front"}})
        elif private:
            operations, links, ports, receiver, readers = private
            obj = operations[0]
            for index, op in enumerate(operations[1:], 1):
                op["layout"] = layout(node.bounds)
                if readers:
                    op["layout"]["y"] += index * (op["layout"]["height"] + 24)
                else:
                    op["layout"]["x"] += index * (op["layout"]["width"] + 32)
            diagrams[node.diagram]["nodes"].extend(operations[1:])
            diagrams[node.diagram]["edges"].extend(links)
            extra_consumers[receiver] = readers
        elif folded := merge_error_array(node, graph, types):
            obj, ports, helpers, initial = folded
            diagrams[node.diagram]["nodes"].extend(helpers)
            diagrams[node.diagram]["edges"].append(initial)
        elif merge is not None:
            obj = {"id": f"lv-node-{node.uid}", "kind": "primitive", "type": "frog.studio.error.retain_first",
                   "palette_catalog_id": "error.retain_first", "label_visible": False,
                   "retain_first_error_inputs": len(merge) - 1}
            ports = {uid: (obj["id"], name) for uid, name in merge.items()}
        else:
            evidence = diagnostics.get(node.uid, {})
            title = evidence.get("property") or ".".join(filter(None, (evidence.get("reference_class"), evidence.get("method"))))
            title = title or next((n.get("target") or n.get("name") for n in call_notes if n.get("target") or n.get("name")), None) or node.kind
            if node.kind == "prim" and len(node.terminals) == 1 and is_quit_application(
                    node, graph.bindings.get(graph.terminals[node.terminals[0]].binding)):
                title = "Quit LabVIEW"
            reason = f"LabVIEW {title} ({node.kind}), source UID {node.uid}. Execution requires a native implementation."
            if call_notes and call_notes[0].get("library_target"):
                reason = (f"LabVIEW {title} ({node.kind}), source UID {node.uid}. "
                          f"Saved LabVIEW library dependency: {call_notes[0]['library_target']}. "
                          f"{call_notes[0]['reason']}")
            for region in node.regions:
                reason += f" Saved internal diagram {region}: {retain_expansion(region).as_posix()}."
            if call_notes and call_notes[0].get("member"):
                reason += " Source member: " + call_notes[0]["member"]
            connector = next((note["ports"] for note in call_notes if note.get("ports")), ())
            terms = node.terminals
            if connector:
                assigned = {row["terminal_uid"] for row in connector}
                require(set(terms) & wired <= assigned, "call_binding",
                        "A wired terminal is absent from its saved connector.", f"BDHb/uid:{node.uid}")
                terms = [row["terminal_uid"] for row in connector]
            obj, ports = marker(f"lv-node-{node.uid}", str(title), terms, graph, types, reason, node.bounds, connector)
            if node.diagram not in source_only_regions:
                notes.append({"node_uid": node.uid, "code": "untranslated_operation", "object": str(title),
                              "message": reason})
        obj.setdefault("layout", layout(node.bounds))
        source_nodes[node.uid] = {"node": obj["id"], "class": node.kind, "diagram": node.diagram, "bounds": node.bounds,
                                  "fields": {name: source_field(info) for name, info in node.fields.items()}}
        if isinstance(call, RgbToColor):
            source_nodes[node.uid]["rgb_to_color"] = {"red": red_id, "green_blue": gb_id}
        if isinstance(call, IndexedArrayUpdate):
            source_nodes[node.uid]["array_element_update"] = {"library": "<vilib>/Array/" + obj["label"],
                                                              "read": read_id, "adjust": adjust_id}
        if calibration_adaptations:
            source_nodes[node.uid]["sgl_calibration_adaptations"] = calibration_adaptations
        if node.uid in translated_xnodes:
            source_nodes[node.uid]["translated_internal_diagrams"] = list(node.regions)
        if node.uid in control_targets:
            source_nodes[node.uid]["static_control_target"] = control_targets[node.uid]
        if defaults:
            source_nodes[node.uid]["callee_defaults"] = {slot: widget for slot, widget, _, _ in defaults}
        if (positional := position_deserialized_indicator(obj, ports, graph, types, signal_uses, panel)):
            source_nodes[node.uid]["deserialized_cluster_output"] = positional
        insert(node.diagram, obj, ports)

    for terminal in graph.terminals.values():
        if terminal.uid in endpoints:
            continue
        if terminal.uid not in wired and graph.nodes[terminal.owner].kind != "sRN":
            continue
        location = f"BDHb/uid:{terminal.uid}"
        binding = graph.bindings.get(terminal.binding)
        widget = panel.get(binding.uid) if binding and binding.kind == "fPDCO" else None
        obj = None
        if widget is not None:
            obj = {"id": f"lv-terminal-{terminal.uid}", "kind": "widget_value", "widget": widget["id"],
                   "type": panel_terminal_type(widget), "label": widget["label"]}
        elif binding and binding.kind == "bDConstDCO":
            try:
                obj = constant(terminal.uid, binding, types)
                if obj is None:
                    literal = cluster_literal(terminal.uid, binding, types, class_refs or {})
                    if literal:
                        obj, fields = literal
                        diagrams[terminal.diagram]["nodes"].extend(fields)
            except ProfileRefusal as error:
                notes.append({"resource": location, "message": str(error)})
        rect = terminal.bounds or (binding.bounds if binding else None)
        if obj is not None:
            obj["layout"] = layout(rect, 96 if "enum_constant" in obj else 64, 30)
            ports = {terminal.uid: (obj["id"], "value")}
        else:
            title = binding.type_label or binding.kind if binding else "Terminal"
            reason = f"LabVIEW {title}, terminal UID {terminal.uid} in diagram {terminal.diagram}. Review the original binding."
            obj, ports = marker(f"lv-terminal-{terminal.uid}", title, [terminal.uid], graph, types, reason, rect)
            if terminal.diagram not in source_only_regions:
                notes.append({"resource": location, "code": "terminal_reference", "object": title, "message": reason})
        insert(terminal.diagram, obj, ports)

    for signal in graph.signals.values():
        if signal.source is None or not signal.targets:
            reason = "The source does not identify a unique producer and its consumers. Review the saved signal."
            obj, _ = marker(f"lv-unresolved-signal-{signal.uid}", f"LabVIEW signal {signal.uid}", (), graph, types, reason, None)
            diagrams[signal.diagram]["nodes"].append(obj)
            notes.append({"resource": f"BDHb/uid:{signal.uid}", "code": "signal_orientation", "message": reason})
            signals[signal.uid] = {"diagram": signal.diagram, "endpoints": signal.endpoints, "edges": [], "state": signal.state}
            continue
        require(signal.source in endpoints and signal.targets and all(t in endpoints for t in signal.targets),
                "signal_orientation", "An oriented signal or a saved terminal could not be projected.", f"BDHb/uid:{signal.uid}")
        ids = []
        for target in signal.targets:
            wire = f"lv-wire-{signal.uid}-{target}"
            a, b = endpoints[signal.source], endpoints[target]
            diagrams[signal.diagram]["edges"].append({"id": wire, "from": {"node": a[0], "port": a[1]},
                                                       "to": {"node": b[0], "port": b[1]}})
            ids.append(wire)
            for reader, port in extra_consumers.get(target, ()):
                branch = wire + "-" + reader
                diagrams[signal.diagram]["edges"].append({"id": branch, "from": {"node": a[0], "port": a[1]},
                                                          "to": {"node": reader, "port": port}})
                ids.append(branch)
        signals[signal.uid] = {"diagram": signal.diagram, "source": signal.source, "targets": signal.targets,
                               "state": signal.state, "edges": ids}
        if signal.route_data:
            signals[signal.uid]["source_route_base64"] = base64.b64encode(signal.route_data).decode("ascii")
    root = diagrams[graph.root]
    require(all(len(d["nodes"]) <= 1024 for d in diagrams.values()), "layout_budget",
            "A diagram exceeds the local layout budget.", "BDHb")
    for uid in [graph.root, *expansions]:
        fit_regions(diagrams[uid])
        offset_regions(diagrams[uid], 96, 64)
    for widget in panel.values():
        if (widget.get("valueType") == "variant" and widget["props"].get("variant.payload")
                and "data.default" not in widget["props"]):
            widget["props"]["data.default"] = json.dumps(widget, ensure_ascii=False, allow_nan=False)
    document = {"format": "frog.document.draft", "draft_revision": 3, "language": "FROG", "title": source.stem,
                "metadata": {"name": source.stem, "description": f"Source (LabVIEW): {source}\nSee labview-mapping.json for translation details."},
                "diagram": root, "frontPanel": {"widgets": list(panel.values())}, "storage": {"version": 1, "array_mode": "automatic"}}
    mapping = {"source_nodes": source_nodes, "diagrams": {i: {"owner": d.owner, "index": d.index} for i, d in graph.diagrams.items()},
               "endpoints": {i: {"node": p[0], "port": p[1], "binding": graph.terminals[i].binding} for i, p in endpoints.items()},
               "bindings": {b.uid: source_binding(b) for b in graph.bindings.values()},
               "signals": signals, "notes": notes, "reader_issues": [asdict(issue) for issue in graph.issues]}
    mapping["detached_regions"] = {uid: path.as_posix() for uid, path in expansions.items()}
    if source_only_regions:
        mapping["native_xnode_expansion_regions"] = sorted(source_only_regions)
    members = {}
    for uid, path in expansions.items():
        title = f"{source.stem} — LabVIEW diagram {uid}"
        reason = f"Saved internal diagram of LabVIEW node {graph.diagrams[uid].owner}. Its host supplies the boundary."
        warning, _ = marker(f"lv-region-host-{uid}", "LabVIEW host required", (), graph, None, reason, None)
        diagrams[uid]["nodes"].append(warning)
        members[path] = {**document, "title": title,
                         "metadata": {"name": title, "description": f"Source (LabVIEW): {source}\nDiagram {uid}. {reason}"},
                         "diagram": diagrams[uid], "frontPanel": {"widgets": []}}
    for draft in (document, *members.values()):
        if any("studio_application_control" in node for node in walk_nodes(draft["diagram"])):
            draft["draft_revision"] = max(draft["draft_revision"], 6)
    return document, mapping, members


def project_editable(source, vi, load=None, class_readers=None, *, annotate=None):
    from import_labview_comparisons import prepare_comparison_instances

    selected = Path(source)
    source = selected.resolve()
    bundle = resolve_bundle(selected, vi, load, class_readers) if load else Bundle(source.parent)
    if not load:
        bundle[source] = vi, vi_document_path(selected)
    # Class identities are now resolved for this snapshot. Share the immutable
    # connector between its panel and every caller; a new import gets a new cache.
    read_interface = cache(read_connector)
    graphs, panels, panel_lists, presentations, presentation_evidence, notes, skipped = {}, {}, {}, {}, {}, {}, {}
    for path, (member, output) in bundle.items():
        try:
            comparisons, definitions = prepare_comparison_instances(member)
            for relative, definition in definitions.items():
                require(bundle.classes.setdefault(output.parent / relative, definition) == definition,
                        "dependency_output_collision", "A saved comparison class would replace another declaration.", "LIvi")
            bundle.comparison_instances.update({(path, uid): comparison for uid, comparison in comparisons.items()})
            graph = decode_source_diagram(member)
            widgets, issues = project_panel(member)
            panel_lists[path] = list(widgets.values())
            presentation, evidence, binding_issues = member_presentation(
                member, panel_lists[path], path.stem, class_method=path in bundle.members, read_interface=read_interface)
            presentations[path], presentation_evidence[path] = presentation, evidence
            issues.extend(binding_issues)
            graphs[path], panels[path], notes[path] = graph, widgets, issues
        except ProfileRefusal as error:
            if path == source:
                raise
            skipped[output.as_posix()] = {"resource": error.resource, "reason": str(error)}
    available = Bundle(source.parent)
    available.update({path: record for path, record in bundle.items() if path in graphs})
    available.classes.update(bundle.classes)
    available.members.update(bundle.members)
    available.comparison_instances.update(bundle.comparison_instances)
    available.unavailable.update(getattr(bundle, "unavailable", {}))
    for path in bundle:
        if path not in graphs:
            available.unavailable[path] = skipped[bundle[path][1].as_posix()]["reason"]
    documents, maps = {}, {}
    for path, (member, output) in available.items():
        types = BindingTypes(member)
        calls = project_calls(member, graphs[path], path, available, panel_lists, presentations, read_interface, types)
        member_class = None
        if path in bundle.members:
            class_id = bundle.members[path]["class_id"]
            relative, cls = next((p, c) for p, c in bundle.classes.items() if c["id"] == class_id)
            member_class = ({"id": class_id, "revision": cls["revision"],
                             "path": Path(os.path.relpath(relative, output.parent)).as_posix()}, cls)
        class_refs = {cls["id"]: {"id": cls["id"], "revision": cls["revision"],
                      "path": Path(os.path.relpath(relative, output.parent)).as_posix()}
                      for relative, cls in bundle.classes.items()}
        document, mapping, regions = project_document(path, member, panels[path], notes[path], calls, graphs[path],
                                                       output, member_class, class_refs, types)
        require(not (regions.keys() & documents.keys()) and not (regions.keys() & {p for _, p in available.values()}),
                "dependency_output_collision", "An internal diagram path collides with another member.", "BDHb")
        documents.update(regions)
        document.update(presentations[path])
        class_ids = set(getattr(member, "local_class_ids", {}).values())
        referenced_classes = {p: cls for p, cls in bundle.classes.items()
                              if path == source or cls["id"] in class_ids}
        if referenced_classes:
            document["classes"] = [{"id": definition["id"], "revision": definition["revision"],
                                    "path": Path(os.path.relpath(relative, output.parent)).as_posix()}
                                   for relative, definition in referenced_classes.items()]
        if path in bundle.members:
            document["class_member"] = bundle.members[path]
        if "classes" in document or "class_member" in document:
            # The native reader admits by-value class declarations from draft 10.
            document["draft_revision"] = max(document["draft_revision"], 10)
        mapping["presentation"] = presentation_evidence[path]
        # If every operation happens to have a rendering, untranslated semantics
        # can still exist in the VI's panel, entry point, or region conditions.
        qualified = (regex_xnode_profile(document, mapping, graphs[path]) or physical_constant_profile(document, mapping) or flat_native_operation_profile(document, mapping) or direct_panel_wire_profile(document, mapping)
                     or queue_service_profile(document, mapping) or user_event_service_profile(document, mapping)
                     or clocked_value_member(document, mapping) or call_dispatch_profile(document, mapping))
        if qualified:
            mapping["execution_profile"] = qualified
            if qualified in {"labview-unflatten-u16-from-string-v1", "labview-unflatten-cluster-v1"}:
                for widget in document["frontPanel"]["widgets"]:
                    props = widget["props"]
                    if widget["role"] == "control" and "data.default" not in props:
                        props["data.default"] = json.dumps(widget, ensure_ascii=False, allow_nan=False)
        elif not any(obj.get("type") == "frog.studio.import.labview.untranslated"
                     for obj in walk_nodes(document["diagram"])):
            reason = "The complete execution semantics of this imported VI require review."
            obj, _ = marker("lv-review-required", "LabVIEW execution review", (), graphs[path], None, reason, None)
            obj["layout"].update(x=96, y=0)
            document["diagram"]["nodes"].append(obj)
        if annotate:
            annotate(document, member, path)
            for region in regions.values():
                annotate(region, member, path)
        maps[output.as_posix()] = mapping
        documents[output] = document
    root_map = maps.pop(bundle[source][1].as_posix())
    root_map.update(profile="labview-editable-source-v1", dependencies=maps, skipped_members=skipped)
    root_map["unreadable_members"] = {p.relative_to(source.parent).as_posix(): str(err) for p, err in available.unavailable.items()}
    root_map["class_diagnostics"] = bundle.class_issues
    root_map["verified_class_typedefs"] = bundle.typedefs
    documents.update(bundle.classes)
    require(not (documents.keys() & available.library_documents.keys()), "dependency_output_collision",
            "A generated library member would replace an imported document.", "LIbd")
    documents.update(available.library_documents)
    return documents, root_map


def regex_xnode_profile(document, mapping, graph):
    """Qualify the native host call while retaining the NI-generated expansion for inspection."""
    if mapping["notes"]:
        return None
    root = document["diagram"]
    operations = [node for node in root["nodes"] if node["kind"] != "widget_value"]
    if len(operations) != 1 or operations[0].get("palette_catalog_id") != "string.match_regular_expression":
        return None
    operation = operations[0]["id"]
    saved = [node for node in graph.nodes.values() if node.diagram == graph.root and node.kind != "sRN"]
    if len(saved) != 1 or saved[0].kind != "xNode" or operation != f"lv-node-{saved[0].uid}":
        return None
    # Internal signal states describe the stored expansion. Every signal in
    # the executable diagram must itself have qualified, wired endpoints.
    expansion = set(mapping.get("native_xnode_expansion_regions", ()))
    if expansion != set(graph.diagrams) - {graph.root}:
        return None
    for issue in graph.issues:
        signal = graph.signals.get(issue.uid)
        if issue.code != "signal_state_unqualified" or signal is None or signal.diagram not in expansion:
            return None
    root_signals = [s for s in graph.signals.values() if s.diagram == graph.root]
    bound = {uid for s in root_signals for uid in s.endpoints}
    if (any(s.source is None or not s.targets for s in root_signals)
            or not set(saved[0].terminals) <= bound
            or len(root["edges"]) != sum(len(s.targets) for s in root_signals)):
        return None
    return "labview-regex-xnode-v1"


def physical_constant_profile(document, mapping):
    """Admit a direct EXT wire only with a complete numeric literal and matching SI dimensions."""
    if (mapping["reader_issues"] or mapping["notes"] or mapping["source_nodes"] or mapping["detached_regions"]
            or len(mapping["diagrams"]) != 1 or len(mapping["signals"]) != 1
            or mapping["presentation"]["connector"].get("status") != "verified"
            or mapping["presentation"]["connector"]["bindings"]):
        return None
    diagram = document["diagram"]
    widgets = document["frontPanel"]["widgets"]
    if len(widgets) != 1 or len(diagram["nodes"]) != 2 or len(diagram["edges"]) != 1:
        return None
    widget, = widgets
    unit = widget["props"].get("data_type.physical_unit")
    if not unit or widget["valueType"] != "f80" or widget["classId"] != "frog.widgets.numeric_indicator":
        return None
    signal, = mapping["signals"].values()
    if signal["state"] not in (1, 33) or len(signal["targets"]) != 1:
        return None
    source, sink = signal["source"], signal["targets"][0]
    if {source, sink} != mapping["endpoints"].keys():
        return None
    nodes = {n["id"]: n for n in diagram["nodes"]}
    edge, = diagram["edges"]
    for uid, side in ((source, "from"), (sink, "to")):
        endpoint = mapping["endpoints"][uid]
        if endpoint["port"] != "value" or edge[side] != {"node": endpoint["node"], "port": "value"}:
            return None
        binding = mapping["bindings"][endpoint["binding"]]
        if binding["source_type"] != "UnitFloatExt" or not binding.get("physical_dimensions"):
            return None
        if physical_unit([(d["base_id"], d["exponent"]) for d in binding["physical_dimensions"]]) != unit:
            return None
    literal, terminal = nodes[edge["from"]["node"]], nodes[edge["to"]["node"]]
    if (literal["type"] == "frog.studio.numeric.numeric_constant" and literal.get("value_type") == "f80"
            and literal.get("physical_unit") == unit and terminal.get("widget") == widget["id"]
            and terminal["kind"] == "widget_value" and signal["edges"] == [edge["id"]]):
        return "labview-physical-constant-v1"
    return None


def direct_panel_wire_profile(document, mapping):
    """Recognize a pure typed connection between two authored panel terminals."""
    if (len(mapping["diagrams"]) != 1 or mapping["source_nodes"] or mapping["notes"]
            or mapping["reader_issues"] or mapping["detached_regions"] or len(mapping["signals"]) != 1
            or mapping["presentation"]["connector"].get("status") != "verified"):
        return None
    diagram = document["diagram"]
    widgets = document["frontPanel"]["widgets"]
    if (len(widgets) != 2 or len(diagram["nodes"]) != 2 or len(diagram["edges"]) != 1
            or any(node["kind"] != "widget_value" for node in diagram["nodes"])):
        return None
    signal, = mapping["signals"].values()
    if signal["state"] != 1 or len(signal["targets"]) != 1:
        return None
    source, sink = signal["source"], signal["targets"][0]
    endpoints = mapping["endpoints"]
    if source == sink or {source, sink} != endpoints.keys():
        return None
    edge, = diagram["edges"]
    nodes = {node["id"]: node for node in diagram["nodes"]}
    by_id = {widget["id"]: widget for widget in widgets}
    if signal["edges"] != [edge["id"]]:
        return None
    types = []
    for terminal, side, role in ((source, "from", "control"), (sink, "to", "indicator")):
        endpoint = endpoints[terminal]
        if endpoint["port"] != "value" or edge[side] != {"node": endpoint["node"], "port": "value"}:
            return None
        node = nodes.get(endpoint["node"])
        widget = by_id.get(f"lv-widget-{endpoint['binding']}")
        if (not node or not widget or node["widget"] != widget["id"] or widget["role"] != role
                or node["type"] != panel_terminal_type(widget)):
            return None
        types.append(node["type"])
    return "labview-direct-panel-wire-v1" if types[0] == types[1] else None


def flat_native_operation_profile(document, mapping):
    """Qualify a single verified operation only when every saved signal is accounted for."""
    if len(mapping["diagrams"]) != 1 or mapping["notes"] or mapping["reader_issues"] or mapping["detached_regions"]:
        return None
    diagram = document["diagram"]
    operations = [node for node in diagram["nodes"] if node["kind"] != "widget_value"]
    profiles = {"error.retain_first": "labview-scalar-error-merge-v1",
                "numeric.conversion.coerce_to_type": "labview-numeric-coerce-to-type-v1",
                "numeric.conversion.to_ext": "labview-extended-real-v1",
                 "comparison.empty_array": "labview-empty-array-v1",
                "array.conversion.array_to_cluster": "labview-array-to-cluster-v1",
                "application_control.close_reference": "labview-close-program-reference-v1",
                "application_control.to_more_specific_class": "labview-object-reference-cast-v1",
                "dialog.events.unregister_for_events": "labview-event-unregister-v1",
                "dialog.events.flush_event_queue": "labview-event-flush-v1",
                "structures.call_chain": "labview-call-chain-v1",
                "numeric.random_range": "labview-random-range-v1",
                "numeric.color_to_rgb": "labview-color-to-rgb-v1",
                "file.text_read": "labview-file-text-v1",
                "file.text_write": "labview-file-text-v1",
                "file.flush": "labview-file-reference-v1",
                "file.get_position": "labview-file-reference-v1",
                "file.set_position": "labview-file-reference-v1",
                "file.deny_access": "labview-file-reference-v1",
                "file.binary_read_preallocated": "labview-file-preallocated-binary-v1",
                "file.get_size": "labview-file-size-v1",
                "file.set_size": "labview-file-size-v1",
                "file.create_folder": "labview-file-directory-v1",
                "file.info": "labview-file-directory-v1",
                "file.list_folder": "labview-file-directory-v1",
                "file.copy": "labview-file-transfer-v1",
                "file.move": "labview-file-transfer-v1",
                "file.delete": "labview-file-transfer-v1",
                "file.get_permissions": "labview-file-metadata-v1",
                "file.set_permissions": "labview-file-metadata-v1",
                "file.get_type_creator": "labview-file-metadata-v1",
                "file.set_type_creator": "labview-file-metadata-v1",
                "array.labview_shuffle": "labview-array-shuffle-v1",
                "array.labview_remove_duplicates_1d": "labview-array-remove-duplicates-v1",
                "array.labview_sort_2d": "labview-array-sort-2d-v1",
                "error.labview_simple_handler": "labview-simple-error-handler-v1",
                "file.volume_info": "labview-file-metadata-v1",
                "error.clear_cluster": "labview-clear-errors-v1",
                "path.compare": "labview-path-library-v1",
                "file.create_incrementing": "labview-file-library-v1",
                "file.spreadsheet_read": "labview-file-spreadsheet-dbl-v1",
                "file.labview_spreadsheet_write": "labview-file-spreadsheet-dbl-v1",
                "file.labview_xml_read": "labview-xml-file-v1",
                "file.labview_xml_write": "labview-xml-file-v1",
                "file.labview_recursive_list": "labview-file-library-v1",
                "file.labview_show_in_file_system": "labview-file-library-v1",
                "path.is_not_empty": "labview-path-library-v1",
                "path.get_file_extension": "labview-path-library-v1",
                "path.application_directory": "labview-path-library-v1",
                "path.get_system_directory": "labview-path-library-v1",
                "path.generate_temporary_file": "labview-path-library-v1",
                "string.trim_whitespace": "labview-string-library-v1",
                "string.normalize_end_of_line": "labview-string-library-v1"}
    for operation in ("cartesian_product", "difference", "intersection", "symmetric_difference", "union"):
        profiles["collection.set." + operation] = "labview-set-library-v1"
    for operation, _ in FIXED_POINT_PRIMITIVES.values():
        profiles[operation] = "labview-fixed-point-v1"
    for operation in ("get_cluster_info", "get_waveform_info", "get_fixed_point_info", "get_user_defined_refnum_info",
                      "get_array_info", "get_type_info", "get_numeric_info", "get_refnum_info",
                      "is_or_contains_g_type"):
        profiles["variant.data_type_analysis." + operation] = "labview-variant-information-v1"
    for group, names in (
            ("semaphore", ("obtain", "acquire", "release", "release_reference", "status", "not_a_semaphore")),
            ("rendezvous", ("create", "wait", "resize", "destroy", "status", "not_a_rendezvous"))):
        for name in names:
            profiles[f"synchronization.{group}.{name}"] = "labview-synchronization-library-v1"
    profile = profiles.get(operations[0].get("palette_catalog_id")) if len(operations) == 1 else None
    unit_nodes = [n for n in operations if n.get("physical_unit") and n.get("palette_catalog_id") in {
        "numeric.multiply", "numeric.conversion.coerce_to_type"}]
    if len(mapping["source_nodes"]) == len(unit_nodes) == 1:
        unit, = unit_nodes
        expected = 1 if unit["palette_catalog_id"] == "numeric.conversion.coerce_to_type" else 2
        if len(operations) == expected:
            profile = "labview-physical-unit-conversion-v1"
    if len(operations) == 4 and Counter(n["type"] for n in operations) == {
            "frog.studio.numeric.conversion.coerce_to_type": 2,
            "frog.studio.numeric.other_constants.negative_infinity": 1,
            "frog.studio.numeric.other_constants.positive_infinity": 1}:
        profile = "labview-numeric-coercion-limits-v1"
    extra_targets = set()
    optional_endpoints = set()
    if len(mapping["source_nodes"]) == 1:
        source, = mapping["source_nodes"].values()
        if casts := source.get("sgl_calibration_adaptations"):
            catalogs = {n["id"]: n.get("palette_catalog_id") for n in operations}
            if catalogs.pop(source["node"], None) in SGL_CALIBRATION_OPERATIONS and catalogs == casts:
                profile = "labview-sgl-calibration-v1"
                split = source["node"] + "-read-Y"
                if casts.get(split) == "cluster.unbundle_by_name":
                    extra_targets = {uid for uid, endpoint in mapping["endpoints"].items()
                                     if endpoint["node"] == split and endpoint["port"] == "cluster"}
                    if len(extra_targets) != 1:
                        return None
                    profile = "labview-waveform-calibration-v1"
        if source["class"] == "cABuild":
            constants = {endpoint["node"] for endpoint in mapping["endpoints"].values()
                         if endpoint["node"].startswith("lv-constant-") and endpoint["port"] == "value"}
            native = [node for node in operations if not (
                node["id"] in constants and node["type"] == "frog.studio.numeric.numeric_constant")]
            if (len(native) == 1 and native[0]["id"] == source["node"]
                    and native[0].get("palette_catalog_id") in ("cluster.index_build_array", "cluster.build_array")):
                profile = "labview-cluster-array-v1"
    if len(mapping["source_nodes"]) == 1:
        saved, = mapping["source_nodes"].values()
        primitives = [n for n in operations if n.get("palette_catalog_id") in _DESERIALIZED_OUTPUTS]
        if len(primitives) == 1 and saved["node"] == primitives[0]["id"]:
            primitive = primitives[0]["id"]
            constants = {edge["from"]["node"] for edge in diagram["edges"]
                         if edge["to"] == {"node": primitive, "port": "type"}}
            other_nodes = [node for node in operations if node["id"] != primitive]
            prototypes = [n for n in other_nodes if n["id"] in constants]
            prototype = prototypes[0] if len(prototypes) == 1 else None
            if (primitives[0]["palette_catalog_id"] == "string.conversion.unflatten_from_string" and
                    len(other_nodes) == 1 and prototype and prototype["type"] == "frog.studio.numeric.numeric_constant"
                    and prototype.get("value_type") == "u16"):
                profile = "labview-unflatten-u16-from-string-v1"
            elif (saved.get("deserialized_cluster_output") and
                  prototype and prototype["type"] == "frog.studio.cluster.constant" and
                  all(n is prototype or n.get("constant_owner_node_id") == prototype["id"] for n in other_nodes)):
                profile = "labview-unflatten-cluster-v1"
            if profile in {"labview-unflatten-u16-from-string-v1", "labview-unflatten-cluster-v1"}:
                optional_endpoints = {uid for uid, endpoint in mapping["endpoints"].items()
                                      if endpoint["node"] == primitive and endpoint["port"] in
                                      {"error_in", "byte_order", "includes_size", "path",
                                       "default_null_elements", "enable_labview_extensions", "strict_validation"}}
    if len(mapping["source_nodes"]) == 1 and len(operations) == 2:
        source, = mapping["source_nodes"].values()
        if source["class"] == "polyIUse" and any(n["id"] == source["node"] and
                n.get("palette_catalog_id") == "numeric.data_manipulation.byte_array_checksum" for n in operations):
            selector_id = "lv-constant-" + str(next(iter(mapping["source_nodes"]))) + "-algorithm"
            if (any(n["id"] == selector_id and n["type"] == "frog.studio.string.constant" for n in operations) and
                    any(edge["from"] == {"node": selector_id, "port": "value"} and
                        edge["to"] == {"node": source["node"], "port": "algorithm"} for edge in diagram["edges"])):
                profile = "labview-byte-array-checksum-v1"
        if (source["class"] == "propNode" and {node["id"]: node.get("palette_catalog_id") for node in operations}
                == {source["node"]: "application_control.property_node", source["node"] + "-kind-enum": "structures.case_structure"}):
            profile = "labview-application-kind-v1"
    colors = [n for n in mapping["source_nodes"].values() if "rgb_to_color" in n]
    if len(colors) == 1 and len(operations) == 3:
        color = colors[0]
        joins = "numeric.data_manipulation.join_numbers"
        expected = {color["node"]: joins, color["rgb_to_color"]["green_blue"]: joins,
                    color["rgb_to_color"]["red"]: "numeric.conversion.to_u16"}
        if {n["id"]: n["palette_catalog_id"] for n in operations} == expected:
            profile = "labview-rgb-to-color-v1"
    updates = [n for n in mapping["source_nodes"].values() if "array_element_update" in n]
    if len(updates) == 1 and len(operations) == 3:
        update = updates[0]
        expansion = update["array_element_update"]
        catalogs = {n["id"]: n["palette_catalog_id"] for n in operations}
        if (catalogs.get(update["node"]) == "array.replace_subset" and catalogs.get(expansion["read"]) == "array.index"
                and catalogs.get(expansion["adjust"]) in ("numeric.increment", "numeric.decrement")):
            profile = "labview-array-element-update-v1"
            extra_targets = {uid for uid, endpoint in mapping["endpoints"].items()
                             if endpoint["node"] == update["node"] and endpoint["port"] in ("array", "index")}
    if not profile:
        return None
    signals = mapping["signals"].values()
    if any(signal.get("source") is None or not signal.get("targets")
           or len(signal["edges"]) != len(signal["targets"]) + len(extra_targets.intersection(signal["targets"]))
           for signal in signals):
        return None
    terminals = {uid for signal in signals for uid in (signal["source"], *signal["targets"])}
    if not terminals <= mapping["endpoints"].keys() or mapping["endpoints"].keys() - terminals - optional_endpoints:
        return None
    return profile


def call_dispatch_profile(document, mapping):
    """Qualify the caller's translation. Each static callee is validated separately at Run."""
    if (mapping["reader_issues"] or mapping["detached_regions"]
            or mapping["presentation"]["connector"].get("status") != "verified"
            or any(note.get("kind") != "cosm" for note in mapping["notes"])):
        return None
    supported = {"structures.case_structure", "structures.conditional_disable_structure",
                 "application_control.invoke_node", "application_control.property_node",
                 "error.retain_first", "numeric.enum_constant", "numeric.conversion.to_u32",
                 "boolean.false_constant", "boolean.true_constant"}
    has_call = False
    for node in walk_nodes(document["diagram"]):
        if node["kind"] == "frog_call" and node.get("call", {}).get("document_path"):
            has_call = True
        elif node["kind"] != "widget_value" and node["type"].removeprefix("frog.studio.") not in supported:
            return None
    return "labview-static-call-dispatch-v1" if has_call else None


def queue_service_profile(document, mapping):
    """Recognize complete queue wrappers, including the Boolean priority switch."""
    if mapping["reader_issues"] or mapping["notes"]:
        return None
    if len(mapping["diagrams"]) == 3:
        root = [n for n in document["diagram"]["nodes"] if n["kind"] != "widget_value" and not n.get("constant_owner_node_id")]
        if sorted(n.get("palette_catalog_id", "") for n in root) != [
                "cluster.bundle_by_name", "cluster.constant", "structures.case_structure"]:
            return None
        case = next(n for n in root if n["palette_catalog_id"] == "structures.case_structure")
        branches = set()
        for region in case["regions"]:
            nodes = region["diagram"]["nodes"]
            writers = [n for n in nodes if n.get("palette_catalog_id") == _ENQUEUE[0]]
            if len(writers) != 1:
                return None
            writer = writers[0]["id"]
            edges = region["diagram"]["edges"]
            inputs = {e["to"]["port"]: e["from"] for e in edges if e["to"]["node"] == writer}
            priority = "at_front" in inputs
            if region.get("matches") != [{"kind": "boolean_exact", "value": priority}]:
                return None
            if priority:
                literal = next((n for n in nodes if n["type"] == "frog.studio.boolean.true_constant"), None)
                if not literal or inputs.pop("at_front") != {"node": literal["id"], "port": "value"}:
                    return None
            if (len(nodes) != 1 + priority or set(inputs) != {"queue", "element", "error_in"}
                    or any(source["node"] != case["id"] for source in inputs.values())
                    or not any(e["from"] == {"node": writer, "port": "error_out"}
                               and e["to"]["node"] == case["id"] for e in edges)):
                return None
            branches.add(priority)
        return "labview-queue-priority-writer-v1" if branches == {True, False} else None
    if len(mapping["diagrams"]) != 1:
        return None
    operations = []
    for obj in document["diagram"]["nodes"]:
        if obj["kind"] == "widget_value" or obj.get("constant_owner_node_id"):
            continue
        operations.append(obj.get("palette_catalog_id"))
    if (operations.count("synchronization.queue.dequeue") == 1 and operations.count("cluster.unbundle_by_name") == 1 and
            all(op in ("synchronization.queue.dequeue", "cluster.unbundle_by_name", "error.retain_first") for op in operations)):
        return "labview-queue-reader-v1"
    if len(operations) == 2 and set(operations) == {"cluster.constant", "synchronization.queue.obtain"}:
        return "labview-queue-obtain-v1"
    return None


def user_event_service_profile(document, mapping):
    """Recognize fully mapped Boolean event emitters and cleanup wrappers."""
    if mapping["reader_issues"] or mapping["notes"]:
        return None
    interface = document["interface"]
    event_ref = 'ref<"frog.events.user",bool>'
    if (sorted(p["type"] for p in interface["inputs"]) != sorted((_ERROR, event_ref)) or
            [p["type"] for p in interface["outputs"]] != [_ERROR]):
        return None
    operations = sorted(node["type"] for node in walk_nodes(document["diagram"]) if node["kind"] != "widget_value")
    if len(mapping["diagrams"]) == 1 and operations == sorted((
            "frog.studio.dialog.events.destroy_user_event", "frog.studio.error.retain_first")):
        return "labview-user-event-destroy-v1"
    if len(mapping["diagrams"]) == 3 and operations == sorted((
            "frog.studio.dialog.events.generate_user_event", "frog.studio.structures.case_structure",
            "frog.studio.boolean.true_constant")):
        return "labview-user-event-emit-v1"
    return None


def walk_nodes(diagram):
    for node in diagram["nodes"]:
        yield node
        for region in node.get("regions", ()):
            yield from walk_nodes(region["diagram"])
