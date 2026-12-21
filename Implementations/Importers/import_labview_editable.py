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
from import_labview_interfaces import CREATE_USER_EVENT, event_template_issue
from import_labview_interfaces import ExactRead, InterfaceTypes, physical_unit, read_connector
from import_labview_panel import project_panel, resource_payload, unbound_reference
from import_labview_profile import (ATTR_UID, TYPES, ProfileRefusal, bounds, convert_constant, decode_constant_value, diagram_constant_value,
                                    field, heap_root, identity, items, kind, projection_requirement_diagnostics, require,
                                    vi_document_path)
from import_labview_regions import (BOOL_USER_EVENT, BOOL_USER_REGISTRATION,
                                    NATIVE_TERMINALS, STRUCTURE_KINDS, _terminal_record, event_control_displays,
                                   loop_tunnel_modes, panel_close_responses, project_region_owner, unwired_panel_close_data,
                                   user_event_shelves, value_change_data)
from import_labview_structured import QUOTIENT_REMAINDER, SCALAR_PORTS, indexed_f64_frame
from import_labview_structured import (OPERATIONS, append_ports, boundary_port, empty_array_constant, matches_operation_types,
                                       operation, result_binding, structure, user_event_priority_conversion)
from import_labview_source_diagram import decode_source_diagram, is_app_kind_read, is_quit_application, merge_error_ports
from import_labview_bundle import SavedErrorRing, Bundle, ByteArrayChecksum, IndexedArrayUpdate, RgbToColor, member_presentation, panel_terminal_type, project_calls, resolve_bundle
from import_labview_bundle import MATH_OPERATIONS, SGL_CALIBRATION_OPERATIONS, special_float_controls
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
        field = schema.direct_user_event_source() or schema.single_user_event_field()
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


def fixed_point_literal(uid, binding, types, data):
    fmt = types.schema(binding).detail
    if not fmt or fmt != binding.fixed_point_display:
        return None
    width, integer, status, signed = fmt
    if status or not signed or not 1 <= width <= 53 or not 0 <= integer <= width or data is None:
        return None
    if binding.padded_scalar_zero and data == bytes(9):
        data = data[:8]
    if len(data) != 8:
        return None
    code = int.from_bytes(data, "big", signed=True)
    if not -(1 << (width - 1)) <= code < 1 << (width - 1):
        return None
    # Finite decimal expansion of an integer times a power of two, without DBL.
    fraction = width - integer
    digits = str(abs(code) * 5**fraction).zfill(fraction + 1)
    if fraction:
        digits = (digits[:-fraction] + "." + digits[-fraction:]).rstrip("0").rstrip(".")
    literal = ("-" if code < 0 else "") + digits
    return {"id": f"lv-constant-{uid}", "kind": "primitive",
            "type": "frog.studio.numeric.numeric_constant", "value_type": "fxp",
            "text": f"<+/-,{width},{integer}> {literal}", "label_visible": False}


def constant(uid, binding, types):
    dtype = types(binding)
    if binding.empty_array_element and dtype == f"array<{binding.empty_array_element}>":
        return empty_array_constant(f"lv-constant-{uid}", binding.empty_array_element)
    saved = binding.fields.get("ConstValue")
    data = saved.payload if saved else None
    if dtype == "fxp" and binding.type_kind == "FixedPoint":
        return fixed_point_literal(uid, binding, types, data)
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


def cluster_literal(uid, binding, types, classes, *, queued=False):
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
    elif binding.padded_numeric_zero and not any(data):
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
            if queued and field.children[0].family == "Cluster":
                from import_labview_queued import array_record_literal
                return array_record_literal(ident, field, stream, types)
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
        trailing = stream.read()
        if (queued and root and trailing == bytes(1) and not any(data) and len(data) == 1 + 4*len(schema.children)
                and all(child.family == "NumInt32" for child in schema.children)):
            trailing = b""
        return (root, children) if root and not trailing else None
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


def _created_event_input(node, graph, types, wired, previous, source, schema):
    # Some unwired previous registration terminals have the plain input flag
    # and a placeholder source direction. Only accept that form when we can
    # trace this row through one signal to the typed Create User Event output.
    if (previous.uid in wired or previous.direction != "source" or previous.flags != 0x1000
            or source.uid not in wired or source.direction != "sink"
            or any(t.owner != node.uid or t.diagram != node.diagram for t in (previous, source))):
        return False
    diagram = graph.diagrams[node.diagram]
    signals = [graph.signals[s] for s in diagram.signals]
    if any(previous.uid in s.endpoints for s in signals):
        return False
    incoming = [s for s in signals if source.uid in s.endpoints]
    if len(incoming) != 1:
        return False
    signal = incoming[0]
    if (signal.diagram != node.diagram or signal.targets.count(source.uid) != 1
            or signal.source not in wired or signal.endpoints.count(signal.source) != 1):
        return False
    output = graph.terminals.get(signal.source)
    if not output or output.direction != "source" or output.diagram != node.diagram:
        return False
    producer = graph.nodes.get(output.owner)
    binding = graph.bindings.get(output.binding)
    actual = types.schema(binding) if binding else None
    if (not producer or producer.kind != "prim" or producer.diagram != node.diagram
            or producer.uid not in diagram.nodes or output.uid not in producer.terminals
            or not actual or not actual.complete or actual.representation() != schema.representation()):
        return False
    operation = resource_primitive(producer, graph, types, wired)
    return bool(operation and operation[0]["type"] == "frog.studio.dialog.events.create_user_event"
                and operation[1].get(output.uid) == (operation[0]["id"], "user_event"))


UNCONFIGURED_REGISTRATION_MESSAGE = (
    "No event or source is specified in the saved registration row. "
    "Select and connect an event source before running."
)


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
            or [b.flags for b in bindings[1:4]] != [0x40001, 0x20000, 0x80001]):
        return None
    optional_input = bindings[0].flags == 0x10004 and terms[0].uid not in wired
    if bindings[0].flags != 0x10000 and not optional_input:
        return None
    directions = ("sink", "source", "sink", "source", "sink")
    # Preserve the actual, unconfigured operation for editing. No
    # subscription or payload type is available in this row.
    if not optional_input and terms[4].uid not in wired and bindings[4].type_kind == "Void":
        previous, result = (types.schema(b) for b in bindings[:2])
        row = types.schema(bindings[4])
        if (not previous or not result or not previous.complete or not result.complete
                or not row or not row.complete or not previous.unconfigured_registration()
                or row.representation() != previous.children[0].representation()
                or previous.representation() != result.representation()
                or not result.unconfigured_registration() or bindings[4].flags != 0x30000
                or any(t.uid in wired and t.direction != direction for t, direction in zip(terms[:4], directions))
                or any(types(b) != _ERROR for b in bindings[2:4])):
            return None
        ident = f"lv-node-{node.uid}"
        names = ("registration_in", "registration_out", "error_in", "error_out")
        register = {"id": ident, "kind": "primitive", "type": "frog.studio.dialog.events.register_for_events",
                    "palette_catalog_id": "dialog.events.register_for_events", "label_visible": False,
                    "studio_event_registration_rows": [{"id": "source_1", "event_kind": "none"}]}
        return register, {t.uid: (ident, name) for t, name in zip(terms[:4], names)}, [], []

    if (any(t.uid in wired and t.direction != direction for t, direction in zip(terms, directions))
            or terms[4].uid not in wired or any(types(b) != _ERROR for b in bindings[2:4])):
        return None
    previous, result, source = (types.schema(bindings[i]) for i in (0, 1, 4))
    if not previous or not result or not source or previous.representation() != result.representation():
        return None
    direct = result.direct_user_event_source()
    member = direct or result.single_user_event_field()
    if (not member or source.representation() != result.children[0].representation()
            or not member.native_type(types.encoding) or (optional_input and not direct)):
        return None
    if direct and (not previous.direct_user_event_source() or not source.complete
                   or source.reference_class() != "frog.events.user" or source.class_id or source.service_class
                   or bindings[4].flags is not None
                   or (not optional_input and not _created_event_input(
                       node, graph, types, wired, terms[0], terms[4], source))
                   or any(b.type_kind != "Refnum" for b in (bindings[0], bindings[1], bindings[4]))):
        return None
    ident = f"lv-node-{node.uid}"
    register = {"id": ident, "kind": "primitive", "type": "frog.studio.dialog.events.register_for_events",
                "palette_catalog_id": "dialog.events.register_for_events", "label_visible": False,
                "studio_event_registration_rows": [{"id": "source_1", "event_kind": "user_event"}]}
    names = ("registration_in", "registration_out", "error_in", "error_out")
    ports = {t.uid: (ident, name) for t, name in zip(terms[:4], names)}
    if direct:
        ports[terms[4].uid] = (ident, "source:source_1")
        return register, ports, [], []
    field = member.field_label().decode(types.encoding)
    box = layout(node.bounds)
    unbundle = {"id": ident + "-source", "kind": "primitive", "type": "frog.studio.cluster.unbundle_by_name",
                "palette_catalog_id": "cluster.unbundle_by_name", "cluster_function_terminals": 1,
                "cluster_field_names": [field], "cluster_field_id_paths": [[field]], "label_visible": False,
                "layout": bounds(box["x"] - 168, box["y"], 144, box["height"])}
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


def application_restart(node, graph, types, wired):
    """Recognize the saved wired App.Restart call. Void descriptors carry no argument."""
    if node.kind != "invokeNode" or len(node.terminals) != 6:
        return None
    signature = {"nodeName": b"App", "methName": b"Restart", "methCode": b"\x09\x69",
                 "oMId": b"\x00\x27", "invokeFlags": b"\x08"}
    if any(key not in node.fields or node.fields[key].payload != value for key, value in signature.items()):
        return None
    roles = {}
    for uid in node.terminals:
        term = graph.terminals.get(uid)
        if term is None or term.owner != node.uid or term.diagram != node.diagram:
            return None
        binding = graph.bindings.get(term.binding)
        if binding is None or binding.flags in roles:
            return None
        roles[binding.flags] = (term, binding)
    fixed = {0x10000: ("reference_in", "sink", 'ref<"frog.application">'),
             0x40001: ("reference_out", "source", 'ref<"frog.application">'),
             0x20000: ("error_in", "sink", _ERROR), 0x80001: ("error_out", "source", _ERROR)}
    empty = {0x30000, 0x30001}
    if set(roles) != set(fixed) | empty or roles[0x10000][0].uid not in wired:
        return None
    for field, expected in (("permDCOList", fixed), ("dcoList", empty), ("privDataList", ()), ("propList", ())):
        item = node.fields.get(field)
        if (item is None or len(item.children) != len(expected)
                or {c.uid for c in item.children} != {roles[k][1].uid for k in expected}):
            return None
    for key in empty:
        term, binding = roles[key]
        schema = types.schema(binding)
        if (term.uid in wired or binding.kind != "invokeItem" or schema is None
                or not schema.complete or schema.family != "Void"):
            return None
    identity = f"lv-node-{node.uid}"
    ports = {}
    for key, (port, direction, dtype) in fixed.items():
        term, binding = roles[key]
        if binding.kind != "hGrowCItem" or term.direction != direction or types(binding) != dtype:
            return None
        ports[term.uid] = (identity, port)
    # A wired null must never become an implicit reference to the running application.
    return ({"id": identity, "kind": "primitive", "type": "frog.studio.application_control.invoke_node",
             "labview_resource_error_call_chain": "",
             "palette_catalog_id": "application_control.invoke_node", "label_visible": False,
             "studio_application_control": {"profile": "frog.studio.application_control@1", "kind": "invoke",
                 "expected_class": "frog.application", "method_id": "application.restart",
                 "properties": [], "parameters": [],
                 "target": {"kind": "unbound", "owner_document": "", "widget_id": ""},
                 "value_schema": {"canonical": "unknown", "children": [], "field_names": [],
                                  "choice_kind": "none", "choices": []}}}, ports)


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
    CREATE_USER_EVENT: ("dialog.events.create_user_event", {0: "data_type", 3: "error_in", 8: "user_event", 11: "error_out"}),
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


# NI 20 uses different primIndex values for the same resources. Only the
# verified pairs share these contracts. Never infer an index offset.
FIXED_POINT_PRIMITIVES.update({
    (5567, 547): FIXED_POINT_PRIMITIVES[5567, 550],
    (5566, 546): FIXED_POINT_PRIMITIVES[5566, 549],
    (5564, 544): FIXED_POINT_PRIMITIVES[5564, 547],
    (5563, 543): FIXED_POINT_PRIMITIVES[5563, 546],
    (5562, 542): FIXED_POINT_PRIMITIVES[5562, 545],
})


def fixed_point_primitive(node, graph, types, wired, spec):
    count = node.fields.get("shortCount")
    if node.flags or count is None or count.value != 2 or any(uid not in wired for uid in node.terminals):
        return None
    projected = value_primitive(node, graph, types, wired, spec)
    # The same NI primitive accepts a fixed-point value input in place of
    # the usual DBL. Keep all slot, flag, direction and wiring checks.
    fixed_input = False
    if projected is None and spec[0] == "numeric.fixed_point.from_number":
        projected = value_primitive(node, graph, types, wired,
                                    (spec[0], {**spec[1], 0: ("value", "sink", "fxp")}))
        fixed_input = True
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
        if operation == "numeric.fixed_point.cast_from_i8":
            width, integer_bits, tracks_overflow, signed = formats["model"]
            if signed and not tracks_overflow and width <= 8:
                # NI keeps the low bits. The historical Studio cast saturates.
                obj["type"] = "frog.studio.numeric.fixed_point.cast_from_i8.low_bits"
            elif width < 8 or not signed:
                return None
        if fixed_input:
            valid = valid and formats.get("value") == formats["model"] and not formats["model"][2]
            obj["value_type"] = "fxp"
    elif operation.endswith("cast_to_i8"):
        valid = formats["value"][3] and formats["value"][0] <= 8
    else:
        width, integer_bits, tracks_overflow, signed = formats["value"]
        expected_status = (operation.endswith("include_overflow") or
                           operation.endswith("clear_overflow") and tracks_overflow)
        valid = formats.get("result") == (width, integer_bits, expected_status, signed)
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
    (1154, 67): ("numeric.conversion.to_cxt", {0: ("result", "source", "c80"), 1: ("value", "sink", "c64")}),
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
        # Without physical dimensions the type model is still a wired port.
        # Require a full plain DBL signature, never drop or invent a unit.
        plain = all(binding.type_kind == "NumFloat64" and binding.physical_dimensions is None
                    for binding in bindings)
        if plain and (node.flags != 0x10000 or not node.fields.get("shortCount")
                      or node.fields["shortCount"].value != 2):
            return None
        slots = {}
        for term, binding in zip(terminals, bindings, strict=True):
            parameter = binding.fields.get("parmIndex")
            slot = parameter.value if parameter else 0
            unit = physical_unit(binding.physical_dimensions)
            if (binding.kind != "parm" or (not plain and (binding.type_kind != "UnitFloat64" or not unit))
                    or slot not in (0, 1, 2) or slot in slots
                    or term.direction != ("source" if slot == 2 else "sink")
                    or (plain and (binding.flags or 0) != int(slot == 2))
                    or bool((binding.flags or 0) & 1) != (slot == 2)):
                return None
            slots[slot] = (term.uid, unit)
        if plain:
            op = "numeric.conversion.coerce_to_type"
            obj = operation(name, "frog.studio." + op, op, label="Cast Unit Bases", label_visible=True)
            return obj, {slots[slot][0]: (name, port)
                         for slot, port in enumerate(("data_in", "type", "data_out"))}, None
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
        if (not binding or binding.uid != term.binding or term.uid != uid or term.owner != node.uid
                or term.diagram != node.diagram or term.kind != "term" or "override" in binding.fields
                or term.direction not in ("source", "sink")):
            return None
        terminals.append((uid, binding.uid, binding.kind, types(binding), binding.flags or 0, term.direction == "source"))
    ports = append_ports(node.flags, [v.uid for v in operands.children], result.uid, terminals)
    if not ports:
        return None
    node_id = f"lv-node-{node.uid}"
    return ({"id": node_id, "kind": "primitive", "type": "frog.studio.array.build", "palette_catalog_id": "array.build",
             "build_array_inputs": len(operands.children), "build_array_concatenate": node.flags == 0x10000, "label_visible": False},
            {uid: (node_id, port) for uid, port in ports.items()})


def implicit_index_rows(node, graph, types, wired, *, element="u16", row_view=False):
    # For rank-one arrays, an unconnected series selects 0,1,... in DCO row order.
    # Check the ordered DCO list independently from terminal identities.
    if (node.kind != "aIndx" or not 5 <= len(node.terminals) <= 65
            or node.flags not in ((None, 0x80000) if element == "f64" else (0x80000,))):
        return None
    if not all(name in node.fields for name in ("srcDCO", "dcoAgg", "dcoList")):
        return None
    ids = [node.fields["srcDCO"].uid, node.fields["dcoAgg"].uid]
    ids.extend(row.uid for row in node.fields["dcoList"].children)
    if None in ids or len(ids) != len(node.terminals) or len(ids) % 2 != 1 or len(set(ids)) != len(ids):
        return None
    if any(uid not in graph.terminals for uid in node.terminals):
        return None
    terms = [graph.terminals[uid] for uid in node.terminals]
    lookup = {term.binding: term for term in terms}
    if set(lookup) != set(ids) or any(t.owner != node.uid for t in terms):
        return None
    bindings = [graph.bindings.get(q) for q in ids]
    if any(not b or b.kind != "aIDCO" for b in bindings):
        return None
    source = lookup[ids[0]]
    if (source.uid not in wired or source.direction != "sink" or bindings[0].flags != 0x20000
            or (not row_view and types(bindings[0]) != f"array<{element}>")):
        return None
    owner = f"lv-node-{node.uid}"
    ports = {source.uid: (owner, "array")}
    for row, i in enumerate(range(1, len(ids), 2)):
        output, index = lookup[ids[i]], lookup[ids[i + 1]]
        # NI flags implicit (absent) index operands differently from explicit controls.
        if (index.uid in wired or bindings[i + 1].flags != 0x680000 or types(bindings[i + 1]) != "i32"
                or bindings[i].flags != (0x40001 if row else 1) or types(bindings[i]) != element
                or output.direction != "source"):
            return None
        ports[output.uid] = (owner, f"element:{row}" if row else "element")
    return ({"id": owner, "kind": "primitive", "type": "frog.studio.array.index",
             "palette_catalog_id": "array.index", "label_visible": False,
             "index_array_outputs": len(ids) // 2, "index_default_if_out_of_bounds": True}, ports)


def reshape_real_array(node, graph, types, wired):
    """Match the source array and ordered dimension inputs to the saved result rank."""
    if (node.kind != "aReshape" or node.flags is not None or len(node.terminals) not in (3, 4)
            or not wired.issuperset(node.terminals)
            or not all(k in node.fields for k in ("srcDCO", "dcoAgg", "dcoList"))):
        return None
    ids = [node.fields["srcDCO"].uid, node.fields["dcoAgg"].uid]
    ids.extend(row.uid for row in node.fields["dcoList"].children)
    if None in ids or len(ids) != len(node.terminals) or len(set(ids)) != len(ids):
        return None
    terminals = [graph.terminals.get(uid) for uid in node.terminals]
    if any(not t or t.uid != uid or t.owner != node.uid or t.diagram != node.diagram or t.kind != "term"
           for uid, t in zip(node.terminals, terminals)):
        return None
    by_id = {t.binding: t for t in terminals}
    if set(by_id) != set(ids):
        return None
    rank = len(ids) - 2
    arrays = ("array<f64>", "array<f64,rank=2>")
    ports = {}
    owner = f"lv-node-{node.uid}"
    for i, binding_id in enumerate(ids):
        terminal = by_id[binding_id]
        binding = graph.bindings.get(binding_id)
        if (not binding or binding.uid != binding_id or binding.kind != "aReshapeDCO"
                or terminal.direction != ("source" if i == 1 else "sink")
                or (binding.flags or 0) != (0x20000 if i == 0 else 1 if i == 1 else 0)
                or "override" in binding.fields):
            return None
        if i < 2:
            schema = types.schema(binding)
            if (not schema or not schema.complete or schema.family != "Array"
                    or types(binding) not in arrays or (i == 1 and types(binding) != arrays[rank - 1])):
                return None
        elif types(binding) != "i32":
            return None
        ports[terminal.uid] = (owner, ("array", "result", "dimension_size", "input_3")[i])
    return ({"id": owner, "kind": "primitive", "type": "frog.studio.array.reshape",
             "palette_catalog_id": "array.reshape", "label_visible": False,
             "reshape_array_dimensions": rank}, ports)


# Use the same NI slot order as the structured reader. Specialize only
# complete saved signatures. In particular, AND on integers is bitwise, and
# selecting a complete error cluster must not discard its code or source.
_TYPED_PARAMETERS = {
    # Node flags, types and parameter flags, all in NI parameter order.
    (1908, 215): (0, ("array<f64>", "array<f64>", "i32", "array<f64>"), (1, 1, 0, 0)),
    (1105, 112): (0x10000, ("bool", "i32", "i32"), (1, 0, 0)),
    (1516, 136): (0, (_ERROR, _ERROR, "bool", _ERROR), (1, 0, 0, 0)),
    (1061, 94): (0x10000, ("i32",) * 3, (1, 0, 0x10000)),
    (1056, 108): (0x10000, ("i32",) * 4, (1, 1, 0, 0x10000)),
}


def typed_parameters(node, graph, types, wired, key):
    flags, expected, config = _TYPED_PARAMETERS[key]
    if (node.flags or 0) != flags or len(node.terminals) != len(expected):
        return None
    if key == (1056, 108):
        # GS stores the IQ socket as "remainder" and R as "quotient".
        operation_id, outputs, inputs = QUOTIENT_REMAINDER
    else:
        operation_id, outputs, inputs = SCALAR_PORTS[key]
    ports = outputs + inputs
    signature = {i: (port, "source" if i < len(outputs) else "sink", expected[i])
                 for i, port in enumerate(ports)}
    for uid in node.terminals:
        term = graph.terminals.get(uid)
        if not term or term.uid != uid or term.kind != "term" or term.owner != node.uid or term.diagram != node.diagram:
            return None
        ref = graph.bindings.get(term.binding)
        if not ref or ref.uid != term.binding or ref.owner not in (None, node.uid) or "override" in ref.fields:
            return None
        slot = ref.fields["parmIndex"].value if "parmIndex" in ref.fields else 0
        if slot not in signature or (ref.flags or 0) != config[slot] or term.direction != signature[slot][1]:
            return None
        schema = types.schema(ref)
        if not schema or not schema.complete:
            return None
    found = value_primitive(node, graph, types, wired, (operation_id, signature))
    if found:
        if operation_id == "boolean.and":
            found[0]["type"] = "frog.core.and"
        if key == (1056, 108):
            found[0]["value_type"] = expected[0]
    return found


def _nested_arithmetic(node, graph, types, wired):
    """Keep ordered, non-inverted DBL operands on a single native node."""
    region = graph.diagrams[node.diagram]
    if region.owner is None or node.flags not in (0x80000, 0x90000):
        return None
    rows, result = node.fields.get("dcoList"), node.fields.get("dcoAgg")
    if not rows or not result or not 2 <= len(rows.children) <= 16:
        return None
    ids = [row.uid for row in rows.children] + [result.uid]
    if len(set(ids)) != len(ids) or len(node.terminals) != len(ids) or not wired.issuperset(node.terminals):
        return None
    by_id = {}
    for uid in node.terminals:
        term = graph.terminals.get(uid)
        if (not term or term.uid != uid or term.owner != node.uid or term.diagram != node.diagram
                or term.kind != "term" or term.binding in by_id):
            return None
        by_id[term.binding] = term
    if by_id.keys() != set(ids):
        return None
    owner = f"lv-node-{node.uid}"
    ports = {}
    for i, key in enumerate(ids):
        term = by_id[key]
        ref = graph.bindings.get(key)
        output = key == result.uid
        if (not ref or ref.uid != key or ref.kind != "cpdArithDCO" or types(ref) != "f64"
                or ref.type_kind != "NumFloat64" or "override" in ref.fields
                or term.direction != ("source" if output else "sink")
                or (ref.flags or 0) not in ((1,) if output else (0, 0x40000))):
            return None
        port = "result" if output else ("a", "b")[i] if i < 2 else f"input_{i + 1}"
        ports[term.uid] = (owner, port)
    code = (1052, 105) if node.flags == 0x90000 else (1050, 103)
    return operation(owner, *OPERATIONS[code][:2]), ports


def _index_row_view(node, graph, types, modes):
    """A rank-one SubArray is usable here only as the proven row of a For input."""
    src = node.fields.get("srcDCO")
    binding = graph.bindings.get(src.uid) if src else None
    if not binding or binding.type_kind != "SubArray" or not modes:
        return False
    schema = types.schema(binding)
    if (not schema or schema.family != "SubArray" or schema.detail != ((255, 0xffffff),)
            or len(schema.children) != 1 or not schema.children[0].complete or schema.children[0].family != "NumFloat64"):
        return False
    terms = [u for u in node.terminals if u in graph.terminals and graph.terminals[u].binding == src.uid]
    if len(terms) != 1:
        return False
    uid = terms[0]
    diagram = graph.diagrams[node.diagram]
    signals = [graph.signals[s] for s in diagram.signals if uid in graph.signals[s].targets]
    if len(signals) != 1:
        return False
    driver = graph.terminals.get(signals[0].source)
    tunnel = graph.bindings.get(driver.binding) if driver else None
    return bool(tunnel and tunnel.kind == "lpTun" and tunnel.owner == diagram.owner
                and driver.uid in tunnel.terminals and driver.diagram == node.diagram
                and modes.get(tunnel.uid) == (True, "array<f64,rank=2>"))


def resource_primitive(node, graph, types, wired, *, loop_modes=None):
    if node.kind == "cpdArith":
        return _nested_arithmetic(node, graph, types, wired)
    if node.kind == "aReshape":
        return reshape_real_array(node, graph, types, wired)
    if node.kind == "aIndx":
        row_view = _index_row_view(node, graph, types, loop_modes)
        real = implicit_index_rows(node, graph, types, wired, element="f64", row_view=row_view)
        if not real:
            return implicit_index_rows(node, graph, types, wired)
        obj, ports = real
        # Every unused index has a real native port. Preserve its identity even
        # when only the implicit sequence is used in the imported program.
        terms = {graph.terminals[u].binding: graph.terminals[u] for u in node.terminals}
        if any(graph.terminals[u].uid != u for u in node.terminals):
            return None
        if any(t.diagram != node.diagram or t.kind != "term" or graph.bindings[k].uid != k
               or "override" in graph.bindings[k].fields
               for k, t in terms.items()):
            return None
        source = graph.bindings[node.fields["srcDCO"].uid]
        schema = types.schema(source)
        if not row_view and (not schema or not schema.complete or schema.family != "Array"):
            return None
        for row, field in enumerate(node.fields["dcoList"].children[::2]):
            if terms[field.uid].direction != "source":
                return None
            ports[terms[field.uid].uid] = (obj["id"], f"index:{row}:0" if row else "index")
        return obj, ports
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
    if key == (1211, 46):
        if len(node.terminals) != 2 or any(graph.terminals[uid].owner != node.uid for uid in node.terminals):
            return None
        found = _field_scalar(node, graph, types, wired, f"lv-node-{node.uid}")
        return (found[0][0], found[1]) if found else None
    if key == (1168, 161):
        return array_to_cluster(node, graph, types, wired)
    if key in _TYPED_PARAMETERS:
        if key == (1516, 136) and (strings := select_strings(node, graph, types, wired)):
            return strings
        return typed_parameters(node, graph, types, wired, key)
    if key in FIXED_POINT_PRIMITIVES:
        return fixed_point_primitive(node, graph, types, wired, FIXED_POINT_PRIMITIVES[key])
    if key in _VALUE_PRIMITIVES:
        return value_primitive(node, graph, types, wired, _VALUE_PRIMITIVES[key])
    if key in OPERATIONS or key == (1200, 72):
        if key == (1200, 72):
            palette, _, (name,) = SCALAR_PORTS[key]
            params = ((1, name),)
            kind_ = "frog.studio." + palette
        else:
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
        if assigned.keys() != slots.keys():
            return None
        inputs = [representations[slot] for slot, _ in params]
        output = representations[0]
        if output == "array<f64>" and key in ((1200, 72), (1201, 73), (23059, 517)):
            if (inputs != [output] or node.flags not in (0, None, 0x1000)
                    or not wired.issuperset(node.terminals)
                    or any(graph.terminals[uid].owner != node.uid for uid in assigned.values())):
                return None
            for slot, uid in assigned.items():
                flags = graph.bindings[graph.terminals[uid].binding].flags
                if flags != (0x10000 if slot else 1):
                    return None
            origin = obj["id"]
            obj["id"] = origin + "-scalar"
            obj["layout"] = layout(None)
            frame = indexed_f64_frame(origin, obj, slots[1])
            return frame, {assigned[1]: (origin, boundary_port("values", "input")),
                           assigned[0]: (origin, boundary_port("results", "output"))}
        elif key == (1200, 72):
            return None
        elif output == "array<f64>" and key in ((1050, 103), (1051, 104), (1052, 105)):
            # BindingTypes uses canonical names. The structured arithmetic checker uses heap names.
            leaf = lambda t: "array:f64" if t == "array<f64>" else t
            # Additional saved mode for a DBL vector on the left and a scalar on the right.
            array_scalar = (key == (1052, 105) and inputs == ["array<f64>", "f64"]
                            and len(node.terminals) == 3 and node.flags == 0x30000 and
                            tuple(graph.bindings[graph.terminals[assigned[i]].binding].flags
                                  for i in range(3)) == (1, 0x10000, None))
            accepted = ((array_scalar or node.flags == (0x20000 if key == (1052, 105) else 0x10000))
                        and wired.issuperset(node.terminals)
                        and all(graph.terminals[uid].owner == node.uid for uid in assigned.values())
                        and matches_operation_types(key, [leaf(v) for v in inputs], leaf(output)))
        else:
            accepted = matches_operation_types(key, inputs, output)
        if accepted:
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


def _space_terminal_columns(diagram, nodes):
    """Keep terminal-to-operation wires moving forward in simple imported diagrams."""
    if len(nodes) != len(diagram["nodes"]):
        return
    operations = [node for node in nodes if node["kind"] != "widget_value"]
    if len(operations) != 1 or operations[0]["kind"] != "primitive" or operations[0].get("regions"):
        return
    operation = operations[0]
    inputs, outputs = set(), set()
    for edge in diagram["edges"]:
        start, end = edge["from"]["node"], edge["to"]["node"]
        if end == operation["id"]:
            inputs.add(start)
        elif start == operation["id"]:
            outputs.add(end)
        else:
            return
    terminals = {n["id"]: n["layout"] for n in nodes if n is not operation}
    if inputs & outputs or inputs | outputs != terminals.keys():
        return
    box = operation["layout"]
    if inputs:
        right = max(terminals[key]["x"] + terminals[key]["width"] for key in inputs)
        box["x"] = max(box["x"], right + 32)
    if outputs:
        shift = box["x"] + box["width"] + 32 - min(terminals[key]["x"] for key in outputs)
        if shift > 0:
            for key in outputs:
                terminals[key]["x"] += shift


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
    _space_terminal_columns(diagram, nodes)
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


def separate_imported_formula_controls(panel, root):
    # NI Error and GS Error have different bounds. Shift only a colliding widget,
    # leaving its size, ID, field definitions and all terminals unchanged.
    if not any(n.get("palette_catalog_id", "").startswith("math.formula.") and
               "labview_resource_error_call_chain" in n for n in root["nodes"]):
        return
    occupied = []
    for widget in sorted(panel.values(), key=lambda w: (w["bounds"]["y"], w["bounds"]["x"])):
        box = widget["bounds"]
        x, y = box["x"], box["y"]
        # Also reserve the space used by the control's caption.
        width = max(box["width"], 9 * len(widget.get("label", "")))
        for left, right, top, bottom in sorted(occupied, key=lambda a: a[3]):
            if x < right + 12 and x + width + 12 > left and y - 28 < bottom and y + box["height"] > top:
                y = bottom + 28
        box["y"] = y
        occupied.append((x, x + width, y - 28, y + box["height"]))


def project_error_ring(node, ring, relative):
    """Keep the saved expansion separate. Its executable peer reads the actual call stack."""
    from copy import deepcopy
    from import_labview_panel import _error_prototypes
    from import_labview_bundle import _fallback_icon, _ports, _static_call_node, panel_interface

    title = f"Error Ring {ring.code}"
    output = deepcopy(_error_prototypes()["indicator"])
    output.update(id="error", valueType=_ERROR, label="error out",
                  binding={"mode": "widget_value", "public_output_id": "error_out",
                           "interface_map_slot": "zone_2", "connection_requirement": "optional"})
    output["bounds"].update(x=48, y=56)
    body = draft_diagram()
    diagram = draft_diagram()

    def op(owner, name, catalog, x, y, width=48, height=48, **extra):
        owner["nodes"].append(operation(name, "frog.studio." + catalog, catalog,
                                        layout=bounds(x, y, width, height), **extra))

    def link(owner, start, port, end, target):
        owner["edges"].append({"id": f"{end}-{target}-wire", "from": {"node": start, "port": port},
                               "to": {"node": end, "port": target}})

    # The helper is an implementation detail. The immediate VI and all its callers
    # must be read anew for each call site, even when the imported VI is renamed.
    op(diagram, "stack", "structures.call_chain", 32, 206)
    op(diagram, "origin", "array.index", 286, 138, index_array_outputs=1)
    op(diagram, "callers", "array.subset", 286, 350)
    for k, y in (("origin", 193), ("callers", 420)):
        start = convert_constant("first-" + k, "i32", 1, 150, y)
        diagram["nodes"].append(start)
        link(diagram, "stack", "call_chain", k, "array")
        link(diagram, start["id"], "value", k, "index")
    loop = structure("indent", "for_loop")
    loop["layout"] = bounds(410, 258, 294, 184)
    loop["structure_terminals"] = {
        key: _terminal_record(dtype, role, outer, inner, read_only)
        for key, dtype, role, outer, inner, read_only in (NATIVE_TERMINALS["iteration"], NATIVE_TERMINALS["count"])}
    for name, right in (("name", False), ("lines", True)):
        loop["boundary"]["outputs" if right else "inputs"].append(
            {"id": name, "type": "array<string>", "tunnel_mode": "indexing"})
        loop["structure_tunnels"].append({"id": name, "side": "right" if right else "left",
            "normalized_position": .58 if right else .62, "value_type": "array<string>",
            "output_from_structure": right, "tunnel_mode": "indexing"})
    indent = convert_constant("indent", "string", "\r\n     ", 48, 36)
    body["nodes"].append(indent)
    op(body, "line", "string.concatenate", 186, 90, 48, 36)
    link(body, indent["id"], "value", "line", "a")
    link(body, "indent", boundary_port("name", "output"), "line", "b")
    link(body, "line", "result", "indent", boundary_port("lines", "input"))
    loop["regions"] = [{"id": "body", "diagram": body}]
    diagram["nodes"].append(loop)
    link(diagram, "callers", "result", "indent", boundary_port("name", "input"))

    text = "<ERR>\n" + ring.message + "\n\n\n<b>Complete call chain:</b>"
    comment = convert_constant("description", "string", text, 408, 122)
    comment["layout"].update(width=314, height=116)
    diagram["nodes"].append(comment)
    op(diagram, "report", "string.concatenate", 802, 169, 48, 48, string_function_terminals=3)
    link(diagram, "origin", "element", "report", "a")
    link(diagram, comment["id"], "value", "report", "b")
    link(diagram, "indent", boundary_port("lines", "output"), "report", "input_3")
    diagram["nodes"].append({"id": "error-model", "kind": "primitive", "type": "frog.studio.error.constant",
                             "palette_catalog_id": "error.constant", "cluster_constant_collapsed": True,
                             "label_visible": False, "layout": bounds(788, 68, 62, 28)})
    for index, (name, dtype, value) in enumerate((
            ("status", "bool", True), ("code", "i32", ring.code), ("source", "string", ""))):
        field = convert_constant("model-" + name, dtype, value, 8, 24 + index * 32)
        field.update(constant_field_id=name, constant_owner_node_id="error-model", constant_field_order=index, label=name)
        diagram["nodes"].append(field)
    op(diagram, "fill", "cluster.bundle_by_name", 938, 169, 132, 38, cluster_function_terminals=1,
       cluster_field_names=["source"], cluster_field_id_paths=[["source"]])
    link(diagram, "error-model", "value", "fill", "cluster")
    link(diagram, "report", "result", "fill", "element1")
    diagram["nodes"].append({"id": "result", "kind": "widget_value", "widget": "error", "label": "error out",
                             "type": _ERROR, "layout": bounds(1144, 174, 64, 28)})
    link(diagram, "fill", "result", "result", "value")
    icon = _fallback_icon(title)
    module = {"format": "frog.document.draft", "draft_revision": 3, "language": "FROG", "title": title,
              "metadata": {"name": title, "description": ring.message}, "diagram": diagram,
              "frontPanel": {"widgets": [output]}, "interface": panel_interface([output]), "icon": {"svg": icon}}
    obj = _static_call_node(node, relative, title, icon, *_ports([output]))
    obj["documentation"] = {"summary": f"LabVIEW Error Ring, UID {node.uid}. " + ring.message}
    return module, obj, {node.terminals[0]: (obj["id"], "error_out")}


def project_document(source, vi, panel, panel_notes, calls, graph, output, member_class=None, class_refs=None, types=None):
    diagrams = {uid: draft_diagram() for uid in graph.diagrams}
    if types is None:
        types = BindingTypes(vi)
    control_targets = static_control_targets(vi, graph, types)
    queued = (vi.getFileVersion()["major"] == 20 and any(n.kind == "eventStruct" for n in graph.nodes.values())
              and any(n.kind == "prim" and primitive_identity(n) == (9113, 485) for n in graph.nodes.values()))
    if queued:
        from import_labview_queued import typed_operation
    loop_modes = loop_tunnel_modes(graph, types) if vi.getFileVersion()["major"] in (20, 26) else {}
    notes = list(panel_notes)
    endpoints, signals, source_nodes, expansions = {}, {}, {}, {}
    translated_xnodes = {uid for uid, (obj, _, _, _) in calls.items() if obj is not None and graph.nodes[uid].kind == "xNode"}
    ring_members = {}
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
    for owner in event_displays:
        for region, shelf in user_event_shelves(graph, graph.nodes[owner], types, signal_uses):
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
        translated = (resource_primitive(node, graph, types, wired, loop_modes=loop_modes)
                      or formatted_string(node, graph, types, wired)
                      or append_array(node, graph, types) or initialize_array_1d(node, graph, types)
                      or cluster_array_build(node, graph, types, wired)
                      or named_cluster_operation(node, graph, types) or close_own_front_panel(node, graph, types, wired)
                      or boolean_control_access(node, graph, types, wired, control_targets.get(node.uid), panel)
                      or (typed_operation(node, graph, types, wired, control_targets, panel) if queued else None))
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
        elif isinstance(call, SavedErrorRing):
            retained = retain_expansion(node.regions[0])
            helper = retained.with_name(f"error-ring-{node.uid}.frog")
            ring_members[helper], obj, ports = project_error_ring(node, call, helper.relative_to(output.parent))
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
            if node.kind == "eventRegNode" and obj["studio_event_registration_rows"][0]["event_kind"] == "none":
                notes.append({"node_uid": node.uid, "object": "Register For Events",
                              "code": "event_registration_unconfigured",
                              "message": UNCONFIGURED_REGISTRATION_MESSAGE})
            diagrams[node.diagram]["nodes"].extend(helpers)
            diagrams[node.diagram]["edges"].extend(links)
        elif reference_cast := to_more_specific_class(node, graph, types, wired):
            obj, ports = reference_cast
        elif restart := application_restart(node, graph, types, wired):
            obj, ports = restart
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
        if obj.get("palette_catalog_id") == "dialog.events.create_user_event":
            schemas = {port: types.schema(graph.bindings.get(graph.terminals[uid].binding))
                       for uid, (_, port) in ports.items() if port in ("data_type", "user_event")}
            issue = event_template_issue(schemas.get("data_type"), schemas.get("user_event"))
            if issue and node.diagram not in source_only_regions:
                notes.append({"node_uid": node.uid, "object": "Create User Event",
                              "code": "user_event_template", "message": issue})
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
                    literal = cluster_literal(terminal.uid, binding, types, class_refs or {}, queued=queued)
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
    separate_imported_formula_controls(panel, root)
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
    members = ring_members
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
            from import_labview_bundle import pde_panel_bindings
            widgets, issues = project_panel(member, float_defaults=special_float_controls(member, graph),
                                            pde=pde_panel_bindings(member, graph))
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
                     or clocked_value_member(document, mapping) or call_dispatch_profile(document, mapping)
                     or registered_user_event_profile(document, mapping, graphs[path], member)
                     or scalar_field_profile(document, mapping, graphs[path], member)
                     or variant_field_profile(document, mapping, graphs[path], member)
                     or real_vector_expression(document, mapping, graphs[path], member)
                     or vector_case_profile(document, mapping, graphs[path], member))
        from import_labview_profile import saved_bad_node
        if issue := saved_bad_node(member):
            qualified = None
            if not mapping["notes"]:
                mapping["notes"].append({"resource": "LVSR", "object": "LabVIEW",
                                         "code": "source_bad_node", "message": issue})
        if qualified:
            mapping["execution_profile"] = qualified
            if qualified == "labview-native-math-library-v1":
                adapt_math_convention(document, mapping)
            if qualified in {"labview-unflatten-u16-from-string-v1", "labview-unflatten-cluster-v1"}:
                for widget in document["frontPanel"]["widgets"]:
                    props = widget["props"]
                    if widget["role"] == "control" and "data.default" not in props:
                        props["data.default"] = json.dumps(widget, ensure_ascii=False, allow_nan=False)
        elif not any(obj.get("type") == "frog.studio.import.labview.untranslated"
                     for obj in walk_nodes(document["diagram"])):
            reason = "The complete execution semantics of this imported VI require review."
            notes = mapping["notes"]
            if len(notes) == 1 and notes[0].get("code") in ("event_registration_unconfigured", "user_event_template", "source_bad_node"):
                reason = notes[0]["object"] + ": " + notes[0]["message"]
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


def field_panel_notes(vi, mapping, widgets):
    """Project static FPHb labels as native support text, without a data port."""
    from import_labview_source_diagram import _definitions, _bounds, _blob
    defs = _definitions(vi, b"FPHb")
    result = []
    top = max(w["bounds"]["y"] + w["bounds"]["height"] for w in widgets) + 56
    seen = set()
    for note in mapping["notes"]:
        location = note.get("resource", "")
        uid = location.removeprefix("FPHb/uid:")
        if (note.get("kind") != "label" or note.get("code") or not uid.isdecimal()
                or location != f"FPHb/uid:{int(uid)}" or int(uid) in seen):
            return None
        uid = int(uid)
        seen.add(uid)
        obj = defs.get(uid)
        if obj is None or kind(obj) != "label":
            return None
        box = _bounds(obj, "bounds", location)
        rec = field(obj, "textRec", location, optional=True)
        if not box or rec is None or kind(rec) != "textHair":
            return None
        raw = _blob(field(rec, "text", location, optional=True))
        if not raw or len(raw) > 1024:
            return None
        try:
            text = raw.decode(vi.textEncoding)
        except UnicodeError:
            return None
        if not text.strip() or "\0" in text:
            return None
        width = max(540, min(760, box[2]-box[0]))
        height = max(80, box[3]-box[1], 32 * (1 + len(text)*12 // width + text.count("\n")))
        label = {"id": f"lv-panel-note-{uid}", "classId": "frog.widgets.label", "role": "support",
                 "label": "Annotation", "valueType": "support_text", "bounds": bounds(32, top, width, height),
                 "props": {"text.value": text}}
        result.append((label, {"uid": uid, "bounds": box, "source_text": text, "id": label["id"]}))
        top += height + 32
    return result


def _field_arithmetic(node, graph, types, wired, ident):
    """Use NI's physical operand list, including any reciprocal bits, in saved order."""
    operands = node.fields.get("dcoList")
    aggregate = node.fields.get("dcoAgg")
    if not operands or not aggregate or node.flags not in (0x80000, 0x90000):
        return None
    ids = [v.uid for v in operands.children] + [aggregate.uid]
    actual = {graph.terminals[t].binding: t for t in node.terminals}
    if (not 3 <= len(ids) <= 17 or len(ids) != len(actual) or len(actual) != len(node.terminals)
            or set(ids) != actual.keys() or not wired.issuperset(node.terminals)):
        return None
    multiply = node.flags == 0x90000
    slots = [actual[v] for v in ids]
    ports = {slots[-1]: (ident, "result")}
    ops, links = [], []
    for i, uid in enumerate(slots):
        term = graph.terminals[uid]
        ref = graph.bindings[term.binding]
        out = i == len(ids) - 1
        flags = ref.flags or 0
        if (ref.kind != "cpdArithDCO" or types(ref) != "f64" or term.direction != ("source" if out else "sink")
                or (out and flags != 1) or (not out and flags not in (0, 0x40000, 0x50000))
                or (flags == 0x50000 and not multiply)):
            return None
        if i == 0 and flags == 0x50000:
            # The first operand has no accumulator to divide yet. Keep its own
            # input port and round the reciprocal before the next multiplication.
            key = ident + "-inverse"
            ops.append(operation(key, *OPERATIONS[(1059, 38)][:2]))
            ports[uid] = (key, "in")
        if out or i == 0:
            continue
        fold = ident if i == len(ids) - 2 else f"{ident}-fold-{i}"
        opcode = (1053, 106) if flags == 0x50000 else (1052, 105) if multiply else (1050, 103)
        impl, catalog = OPERATIONS[opcode][:2]
        ops.append(operation(fold, impl, catalog))
        ports[uid] = (fold, "b")
        if i == 1 and slots[0] not in ports:
            ports[slots[0]] = (fold, "a")
        else:
            links.append({"id": fold + "-carry", "from": {"node": ops[-2]["id"], "port": "result"},
                          "to": {"node": fold, "port": "a"}})
    return ops, ports, links


def _field_scalar(node, graph, types, wired, ident):
    code = primitive_identity(node)
    if code not in ((1127, 118), (1516, 136), (1209, 47), (1211, 46)):
        return None
    op, outputs, inputs = SCALAR_PORTS[code]
    names = outputs + inputs
    ports = {}
    seen = set()
    obj = operation(ident, "frog.studio." + op, op)
    if code == (1127, 118):
        # Both endpoints are included in this saved mode. Do not use the GS half-open default.
        if node.flags != 0x300000:
            return None
        obj.update(in_range_include_lower_limit=True, in_range_include_upper_limit=True)
    elif node.flags:
        return None
    for uid in node.terminals:
        term = graph.terminals[uid]
        ref = graph.bindings[term.binding]
        i = ref.fields["parmIndex"].value if "parmIndex" in ref.fields else 0
        if type(i) is not int or i in seen or not 0 <= i < len(names):
            return None
        out = i < len(outputs)
        if (ref.kind != "parm" or "override" in ref.fields or term.direction != ("source" if out else "sink")
                or (ref.flags or 0) not in ((1,) if out else (0, 0x10000))
                or types(ref) != ("bool" if names[i] in ("in_range", "select") else "f64")
                or (uid not in wired and names[i] != "coerced")):
            return None
        seen.add(i)
        ports[uid] = (ident, names[i])
    return ([obj], ports, []) if len(seen) == len(names) else None


def _field_layout(nodes, edges):
    """Lay out a DAG by actual data dependencies. Reject feedback rather than breaking an edge."""
    remaining = {n["id"]: n for n in nodes}
    if len(remaining) != len(nodes):
        return False
    levels = {}
    parents = {k: [] for k in remaining}
    for wire in edges:
        parents[wire["to"]["node"]].append(wire["from"]["node"])
    while remaining:
        ready = [n for k, n in remaining.items() if all(p in levels for p in parents[k])]
        if not ready:
            return False
        for n in ready:
            k = n["id"]
            levels[k] = 1 + max((levels[p] for p in parents[k]), default=-1)
            del remaining[k]
    columns = defaultdict(list)
    for n in nodes:
        columns[levels[n["id"]]].append(n)
    centers = {}
    x = 112
    for depth in sorted(columns):
        right = x + max(v["layout"]["width"] for v in columns[depth])
        bottom = 16
        for n in sorted(columns[depth], key=lambda v: (v["layout"]["y"], v["id"])):
            layout_ = n["layout"]
            inputs = parents[n["id"]]
            y = bottom + 42 + layout_["height"]/2
            ideal = sum(centers[u] for u in inputs) / len(inputs) if inputs else y
            center = max(y, round(ideal))
            layout_.update(x=right-layout_["width"], y=center-layout_["height"]/2)
            centers[n["id"]] = center
            bottom = center + layout_["height"]/2
        x = right + 100
    return True


def _field_error_site(vi, out, updated, links, extra):
    """Preserve the originating NI conversion site only for the conversion failure 91."""
    origin = Path(vi.src_fname).name
    if not origin or any(c in origin for c in "\x00\r\n"):
        return None
    wire, = (w for w in links if w["from"] == {"node": out, "port": "error_out"})
    sink = wire["to"]
    error = wire["from"]
    def op(name, catalog, y, **params):
        obj = operation(out + "-" + name, "frog.studio." + catalog, catalog, **params)
        obj["layout"] = bounds(0, y, 72, 36)
        updated.append(obj)
        return obj["id"]
    def point(node, port):
        return {"node": node, "port": port}
    def join(name, source, target):
        extra.append({"id": out + "-site-" + name, "from": source, "to": target})
    code = op("code", "error.read_code", -240)
    check = op("conversion", "comparison.equal", -230)
    bundle = op("site", "cluster.bundle_by_name", -120, cluster_function_terminals=1,
                cluster_field_names=["source"], cluster_field_id_paths=[["source"]])
    select = op("error", "structures.select", -170)
    text = convert_constant(out + "-location", "string", "Variant To Data in " + origin, 0, -180)
    limit = convert_constant(out + "-number", "i32", 91, 0, -280)
    text["layout"].update(width=272, height=28 * (1 + len(text["text"]) // 20))
    updated.extend((text, limit))
    wire["to"] = point(code, "error_in")
    join("read", point(code, "code"), point(check, "x"))
    join("number", point(limit["id"], "value"), point(check, "y"))
    join("cause", dict(error), point(bundle, "cluster"))
    join("text", point(text["id"], "value"), point(bundle, "element1"))
    join("match", point(check, "result"), point(select, "select"))
    join("translated", point(bundle, "result"), point(select, "true"))
    join("original", dict(error), point(select, "false"))
    join("result", point(select, "result"), sink)
    return {"source_edge": wire["id"], "output": sink, "code": 91, "vi": origin, "result": extra[-1]["id"]}


def _field_string_vector(uid, binding, types):
    """Preserve the complete saved rank-one string constant, including its label."""
    schema = types.schema(binding)
    saved = binding.fields.get("ConstValue")
    data = saved.payload if saved else None
    if (not schema or schema.family != "Array" or len(schema.detail) != 1
            or types(binding) != "array<string>" or not data or len(data) < 4):
        return None
    count, pos = int.from_bytes(data[:4], "big"), 4
    if not 1 <= count <= 4096 or count * 4 > len(data) - pos:
        return None
    values = []
    for _ in range(count):
        if pos + 4 > len(data):
            return None
        size = int.from_bytes(data[pos:pos+4], "big")
        pos += 4
        if size > len(data) - pos:
            return None
        raw = data[pos:pos+size]
        pos += size
        try:
            value = raw.decode(types.encoding)
            if value.encode(types.encoding) != raw or "\x00" in value:
                return None
        except UnicodeError:
            return None
        values.append(value)
    if pos != len(data):
        return None
    node = empty_array_constant(f"lv-constant-{uid}", "string", (count,))
    width = max(120, min(420, 10 * max(map(len, values)) + 32))
    node["array_constant"].update(values=values, visible_counts=[min(6, count)],
                                  cell_size={"width": width, "height": 27})
    node.update(label=binding.type_label or "", label_visible=bool(binding.type_label))
    return node


def _field_ordinal(node, graph, types, wired, ident):
    """Unbundle by position. Repeated source field labels do not imply shared terminals."""
    if node.flags or not all(k in node.fields for k in ("dcoList", "dcoAgg")):
        return None
    ids = [node.fields["dcoAgg"].uid] + [e.uid for e in node.fields["dcoList"].children]
    actual = {graph.terminals[uid].binding: uid for uid in node.terminals}
    if (set(ids) != actual.keys() or len(ids) != len(actual) or len(ids) != len(node.terminals)
            or not wired.issuperset(node.terminals)):
        return None
    schema = types.schema(graph.bindings[ids[0]])
    if not schema or schema.family != "Cluster" or len(schema.children) + 1 != len(ids):
        return None
    ports = {}
    for i, b in enumerate(ids):
        ref = graph.bindings[b]
        if (ref.kind != "dmxDCO" or (ref.flags or 0) != int(bool(i))
                or graph.terminals[actual[b]].direction != ("source" if i else "sink")):
            return None
        if i:
            current = types.schema(ref)
            if (not current or types(ref) != "f64" or current.representation(include_label=True)
                    != schema.children[i - 1].representation(include_label=True)):
                return None
        ports[actual[b]] = (ident, f"element{i}" if i else "cluster")
    return operation(ident, "frog.studio.cluster.unbundle", "cluster.unbundle",
                     cluster_function_terminals=len(ids)-1), ports


def _saved_field_error(widget, binding):
    role = "indicator"
    cells = widget["props"].get("cluster.elements", [])
    if (widget["binding"].get("connection_requirement") != "optional"
            or [x["field_id"] for x in cells] != ["status", "code", "source"]):
        return None
    if binding.record_fields != (("status", "Boolean"), ("code", "NumInt32"), ("source", "String")):
        return None
    values = []
    for cell, key, initial, scalar in zip(cells, ("value", "value", "text.value"), (False, 0, ""), ("bool", "i32", "string")):
        sub = cell["widget"]
        value = sub["props"].get(key)
        state = sub.get("state", {}).get(key, value)
        if (type(value) != type(initial) or value != initial or type(state) != type(value)
                or state != value or sub.get("valueType") != scalar or sub["role"] != role):
            return None
        values.append((cell["field_id"], scalar, value))
    return values


def _append_field_error(model, receiver, values):
    box = receiver["layout"]
    seed = receiver["id"] + "-saved-default"
    model["nodes"].append({"id": seed, "kind": "primitive", "type": "frog.studio.error.constant",
                           "palette_catalog_id": "error.constant", "cluster_constant_collapsed": True,
                           "label_visible": False, "layout": bounds(box["x"]-166, box["y"]+1, 62, 28)})
    for order, (key, scalar, value) in enumerate(values):
        literal = convert_constant(seed + "-" + key, scalar, value, 8, 24 + order * 32)
        literal.update(constant_owner_node_id=seed, constant_field_id=key, constant_field_order=order, label=key)
        model["nodes"].append(literal)
    model["edges"].append({"id": seed + "-wire", "from": {"node": seed, "port": "value"},
                           "to": {"node": receiver["id"], "port": "value"}})
    return seed


def variant_field_profile(document, mapping, graph, vi):
    """Recognize closed DBL fields by bindings, operators and signals, never by file or labels."""
    from import_labview_profile import saved_bad_node
    if (not 2 <= len(graph.nodes) <= 64 or graph.issues or len(graph.diagrams) != 1
            or mapping["reader_issues"] or mapping["detached_regions"] or vi.getFileVersion().get("major") != 20):
        return None
    root = graph.diagrams[graph.root]
    roots = [n for n in graph.nodes.values() if n.kind == "sRN"]
    if len(roots) != 1:
        return None
    base = roots[0]
    operators = [n for n in graph.nodes.values() if n.uid != base.uid]
    plain = {n.kind for n in operators} == {"prim", "aIndx", "aBuild"} and not any(
        primitive_identity(n) == (8003, 348) for n in operators if n.kind == "prim")
    if (any(n.kind not in ("cpdArith", "prim", "nMux", "demux", "aIndx", "aBuild") for n in operators)
            or sum(n.kind == "prim" and primitive_identity(n) == (8003, 348) for n in operators) != (0 if plain else 1)
            or not any(n.kind in ("cpdArith", "aIndx") or primitive_identity(n) == (1127, 118) for n in operators)):
        return None
    connector = mapping["presentation"]["connector"]
    widgets = document["frontPanel"]["widgets"]
    panel = {o["id"]: o for o in widgets}
    iface = document["interface"]
    shape = [("output", _ERROR, "Cluster"), ("output", "f64", "NumFloat64"),
             ("input", "variant", "LVVariant"), ("input", "f64", "NumFloat64"), ("input", "f64", "NumFloat64")]
    unbundles = [n for n in operators if n.kind in ("nMux", "demux")]
    indexers = [n for n in operators if n.kind == "aIndx"]
    builders = [n for n in operators if n.kind == "aBuild"]
    fixed_slots = None
    if plain:
        if len(builders) != 1 or len(indexers) not in (1, 2) or base.flags != 0x4000:
            return None
        output = ("output", "array<f64>", "Array")
        state = ("input", "array<f64>", "Array")
        if len(indexers) == 2:
            # F(X, X', t) keeps its unused data/time inputs and optional error output.
            shape = [shape[0], output, shape[2], shape[3], state, state]
        else:
            # The output mask is a physical, unwired typedef input. Preserve its field order.
            selector = 'cluster<"objective function":bool,"equality constraint":bool,"inequality constraint":bool>'
            shape = [shape[0], output, output, output, ("input", selector, "TypeDef"), shape[2], state]
            fixed_slots = (0, 1, 2, 3, 9, 10, 11)
    elif indexers or builders:
        if len(indexers) != 1 or len(builders) != 1 or len(unbundles) != 1:
            return None
        shape[1] = ("output", "array<f64>", "Array")
        shape[4] = ("input", "array<f64>", "Array")
    elif unbundles:
        if len(unbundles) != 1:
            return None
        shape.append(("input", "f64", "NumFloat64"))
    total_slots = 12 if fixed_slots else len(shape)
    result_slot = 3 if fixed_slots else 1
    schema = dict(zip(fixed_slots or range(len(shape)), shape))
    ports = {p["id"]: (side, p["type"]) for side, entries in (("input", iface["inputs"]), ("output", iface["outputs"]))
             for p in entries}
    if (connector.get("status") != "verified" or connector.get("diagnostics") or saved_bad_node(vi)
            or connector.get("slots") != total_slots or len(connector["bindings"]) != len(shape)
            or len(panel) != len(shape) or len(widgets) != len(shape) or len(iface["inputs"]) + len(iface["outputs"]) != len(shape)
            or ports != {f"slot-{i}": (s, t) for i, (s, t, _) in schema.items()}):
        return None
    slots = {b["widget_uid"]: b for b in connector["bindings"]}
    if len(slots) != len(shape) or {s["slot"] for s in slots.values()} != schema.keys():
        return None
    plane = set(base.terminals) | {o.uid for o in operators}
    ts = [t for n in graph.nodes.values() for t in n.terminals]
    if (set(root.nodes) != graph.nodes.keys() or len(root.nodes) != len(graph.nodes)
            or set(root.signals) != graph.signals.keys() or len(root.signals) != len(graph.signals)
            or len(set(root.z_order)) != len(root.z_order) or not plane <= set(root.z_order)
            or set(ts) != graph.terminals.keys() or len(ts) != len(graph.terminals) or len(ts) != len(graph.bindings)
            or {t.binding for t in graph.terminals.values()} != graph.bindings.keys()
            or set(mapping["source_nodes"]) != {o.uid for o in operators}
            or mapping["endpoints"].keys() != graph.terminals.keys() or mapping["signals"].keys() != graph.signals.keys()):
        return None
    model = document["diagram"]
    nodes = {o["id"]: o for o in model["nodes"]}
    edges = {e["id"]: e for e in model["edges"]}
    children = {k: v for k, v in nodes.items() if "constant_owner_node_id" in v}
    if (len(nodes) != len(model["nodes"]) or len(nodes) - len(children) != len(base.terminals) + len(operators)
            or len(edges) != len(model["edges"])):
        return None
    ends = mapping["endpoints"]
    for owner in graph.nodes.values():
        for uid in owner.terminals:
            t = graph.terminals[uid]
            b = graph.bindings[t.binding]
            if (owner.diagram != root.uid or t.diagram != root.uid or t.owner != owner.uid or b.uid != t.binding
                    or ends[uid]["binding"] != t.binding or ends[uid]["node"] not in nodes):
                return None
    types = BindingTypes(vi)
    sinks, drivers, claims = set(), set(), []
    for sig in graph.signals.values():
        if (sig.diagram != root.uid or sig.uid not in mapping["signals"] or sig.state not in (1, 33) or not sig.targets
                or sig.endpoints != (sig.source, *sig.targets) or sig.source in drivers
                or not set(sig.endpoints) <= graph.terminals.keys() or len(set(sig.targets)) != len(sig.targets)
                or sinks.intersection(sig.targets) or graph.terminals[sig.source].direction != "source"):
            return None
        drivers.add(sig.source)
        sinks.update(sig.targets)
        refs = mapping["signals"][sig.uid]
        if (refs["source"] != sig.source or tuple(refs["targets"]) != sig.targets or refs["state"] != sig.state
                or len(refs["edges"]) != len(sig.targets)):
            return None
        for u, key in zip(sig.targets, refs["edges"]):
            s = sig.source
            if (key != f"lv-wire-{sig.uid}-{u}" or key not in edges or graph.terminals[u].direction != "sink"
                    or types(graph.bindings[graph.terminals[s].binding]) != types(graph.bindings[graph.terminals[u].binding])):
                return None
            if any(edges[key][side] != {"node": ends[v]["node"], "port": ends[v]["port"]}
                   for side, v in (("from", s), ("to", u))):
                return None
            claims.append((key, s, u))
    if len(claims) != len(edges):
        return None
    wired = drivers | sinks
    bound = {}
    vectors = {}
    vector_notes = []
    model_uid = None
    dtype_model = "f64"
    saved = {}
    for uid in base.terminals:
        t = graph.terminals[uid]
        b = graph.bindings[t.binding]
        obj = nodes[ends[uid]["node"]]
        if (indexers and b.kind == "bDConstDCO" and t.kind == "term" and types(b) == "array<string>"
                and uid not in wired and t.direction == "source"):
            note = [x for x in mapping["notes"] if x.get("code") == "terminal_reference"
                    and x.get("resource") == f"BDHb/uid:{uid}"]
            vector = _field_string_vector(uid, b, types)
            if (not vector or len(note) != 1 or obj["type"] != "frog.studio.import.labview.untranslated"
                    or ends[uid]["port"] != f"lv-port-{uid}" or obj["id"] != f"lv-terminal-{uid}"):
                return None
            array = vector["array_constant"]
            vector["layout"] = bounds(0, obj["layout"]["y"], array["cell_size"]["width"] + 80,
                                      32 + array["visible_counts"][0] * 27)
            vectors[uid] = vector
            vector_notes.extend(note)
            continue
        if ends[uid]["port"] != "value":
            return None
        if b.kind == "bDConstDCO":
            if t.kind != "term" or uid not in drivers:
                return None
            if types(b) == "f64":
                literal = constant(uid, b, types)
            elif (unbundles and model_uid is None and b.type_kind == "Cluster" and b.record_fields
                  and all(label and family == "NumFloat64" for label, family in b.record_fields)):
                decoded = cluster_literal(uid, b, types, {})
                if not decoded:
                    return None
                literal, fields = decoded
                if len(fields) != len(children) or len({o["id"] for o in fields}) != len(fields):
                    return None
                for field in fields:
                    child = children.get(field["id"])
                    if not child or any(child.get(k) != v for k, v in field.items() if k != "layout"):
                        return None
                    if child.get("constant_owner_node_id") != obj["id"]:
                        return None
                dtype_model = types(b)
                model_uid = uid
            else:
                return None
            if not literal or any(obj.get(k) != v for k, v in literal.items() if k != "layout"):
                return None
            continue
        slot = slots.get(b.uid)
        widget = panel.get(f"lv-widget-{b.uid}")
        if (not slot or not widget or t.kind != "fPTerm" or b.kind != "fPDCO"
                or obj.get("widget") != widget["id"] or obj.get("kind") != "widget_value"):
            return None
        number = slot["slot"]
        side, dtype, native = schema[number]
        if (types(b) != dtype or b.type_kind != native or slot["source_type"] != native or slot["direction"] != side
                or widget["valueType"] != dtype or obj["type"] != dtype
                or widget["role"] != ("control" if side == "input" else "indicator")
                or widget["binding"].get(f"public_{side}_id") != f"slot-{slot['slot']}"
                or (side == "input" and t.direction != "source") or (side == "output" and uid not in sinks and not plain)):
            return None
        if plain:
            # Unwired FP terms can lack the sink bit. A wire is never reinterpreted.
            output = side == "output"
            flags = 0x900 if output else 0x800
            if (b.flags != (0x10201 if output else 0x10200)
                    or slot["call_flags"] != flags
                    or slot["connector_flags"] != (flags | (0x20000 if not output and native == "Array" else 0))
                    or (uid in wired) != (number == result_slot or (not output and native == "Array"))
                    or (output and number == result_slot and uid not in sinks)
                    or (not output and native == "Array" and uid not in drivers)):
                return None
            if output and number != result_slot:
                if widget["binding"].get("connection_requirement") != "optional" or t.direction != "source":
                    return None
                if dtype == _ERROR:
                    fields = _saved_field_error(widget, b)
                    if not fields:
                        return None
                    saved[number] = (obj, fields)
                else:
                    props = widget["props"]
                    if (props.get("dimensions.rank") != 1 or props.get("dimensions.shape") != [0]
                            or props.get("element.value_type") != "f64" or props.get("elements")
                            or props.get("data.default") or widget.get("state")):
                        return None
                    saved[number] = (obj, None)
        if number in bound:
            return None
        bound[slot["slot"]] = uid
    if len(bound) != len(shape) or bool(unbundles) != bool(children) or bool(unbundles) != (model_uid is not None):
        return None
    new_ends = {k: dict(v) for k, v in ends.items()}
    revised = {ends[u]["node"]: [v] for u, v in vectors.items()}
    for uid, vector in vectors.items():
        new_ends[uid].update(node=vector["id"], port="value")
    extra = []
    adapters = {}
    variant = {}
    cluster_port = None
    for n in operators:
        k = mapping["source_nodes"][n.uid]["node"]
        obj = nodes.get(k)
        if (not obj or k != f"lv-node-{n.uid}" or
                any(ends[u]["node"] != k or graph.terminals[u].kind != "term" for u in n.terminals)):
            return None
        code = primitive_identity(n) if n.kind == "prim" else None
        if n.kind == "aBuild":
            checked = append_array(n, graph, types)
            if (not checked or any(obj.get(q) != v for q, v in checked[0].items())
                    or checked[1].keys() != set(n.terminals) or not wired.issuperset(n.terminals)
                    or any(ends[u]["port"] != port or node != k for u, (node, port) in checked[1].items())):
                return None
            continue
        if n.kind in ("aIndx", "demux"):
            if n.kind == "aIndx":
                native = resource_primitive(n, graph, types, wired)
                if (not native or any(obj.get(q) != v for q, v in native[0].items())
                        or native[1].keys() != set(n.terminals)
                        or any(ends[u]["port"] != port or node != k for u, (node, port) in native[1].items())):
                    return None
                checked = implicit_index_rows(n, graph, types, wired, element="f64")
                if not checked:
                    return None
                # A trailing result may legitimately be unused. Keep all rows and
                # the index identities in DCO order (not list or screen order).
                expected = set(checked[1])
                connected = wired.intersection(n.terminals)
                if (not connected <= expected or len(connected) < 2 or (not plain and expected != connected)):
                    return None
                index_rows = {cell.uid: i for i, cell in enumerate(n.fields["dcoList"].children[::2])}
                if len(index_rows) != len(n.terminals) - len(expected):
                    return None
                for u in set(n.terminals) - expected:
                    row = index_rows.get(graph.terminals[u].binding)
                    if row is None:
                        return None
                    new_ends[u].update(node=k, port=f"index:{row}:0" if row else "index")
                if any(u in wired for u in set(n.terminals) - expected):
                    return None
                continue
            else:
                if obj["type"] != "frog.studio.import.labview.untranslated" or any(
                        ends[u]["port"] != f"lv-port-{u}" for u in n.terminals):
                    return None
                checked = _field_ordinal(n, graph, types, wired, k)
                if not checked:
                    return None
            for u, (node, port) in checked[1].items():
                if node != k:
                    return None
                if port == "cluster":
                    cluster_port = u
                new_ends[u].update(node=node, port=port)
            generated = checked[0]
            generated["layout"] = dict(obj["layout"])
            revised[k] = [generated]
            adapters[n.uid] = [k]
            continue
        binary = ((1050, 103), (1051, 104), (1052, 105), (1053, 106), (1110, 113))
        # Exponential is already translated on scalar DBL inputs. Validate its
        # operation and endpoints here, like the other native unary functions.
        unary = ((1211, 46),) + (((1060, 40), (1058, 35)) if plain else ())
        if n.kind == "nMux" or code in binary + unary + ((1069, 39), (1054, 37), (23059, 517), (8003, 348)):
            if n.kind == "nMux":
                checked = named_cluster_operation(n, graph, types)
                expected_flags = 0x50000
                if not checked or checked[0].get("palette_catalog_id") != "cluster.unbundle_by_name":
                    return None
            else:
                checked = resource_primitive(n, graph, types, wired)
                expected_flags = 0x10000 if code in binary else 0
            if ((n.flags or 0) != expected_flags or not checked or len(checked) != 2
                    or set(checked[1]) != set(n.terminals) or any(obj.get(key) != v for key, v in checked[0].items())):
                return None
            for u, (node, port) in checked[1].items():
                if node != k or ends[u]["port"] != port:
                    return None
                if code == (8003, 348):
                    variant[port] = u
                else:
                    expected_type = "bool" if code == (1110, 113) and port == "result" else "f64"
                    if n.kind == "nMux" and port == "cluster":
                        expected_type = dtype_model
                        cluster_port = u
                    if u not in wired or types(graph.bindings[graph.terminals[u].binding]) != expected_type:
                        return None
            continue
        if obj["type"] != "frog.studio.import.labview.untranslated" or any(
                ends[t]["port"] != f"lv-port-{t}" for t in n.terminals):
            return None
        result = (_field_arithmetic(n, graph, types, wired, k) if n.kind == "cpdArith"
                  else _field_scalar(n, graph, types, wired, k))
        if not result:
            return None
        additions, assignments, links = result
        if assignments.keys() != set(n.terminals):
            return None
        for uid, (dest, port) in assignments.items():
            new_ends[uid].update(node=dest, port=port)
        for index, operation_ in enumerate(additions):
            operation_["layout"] = bounds(obj["layout"]["x"], obj["layout"]["y"] + index, 72, 36)
        revised[k] = additions
        extra.extend(links)
        adapters[n.uid] = [o["id"] for o in additions]
    if plain:
        consumers = {s.source: s.targets for s in graph.signals.values()}
        roots = [bound[i] for i, (role, typ, _) in schema.items() if role == "input" and typ == "array<f64>"]
        if (set(saved) != ({0, 1, 2} if fixed_slots else {0}) or vectors or children or variant
                or any(len(consumers.get(t, ())) != 1 for t in roots)
                or {graph.terminals[consumers[t][0]].owner for t in roots} != {n.uid for n in indexers}
                or not any(consumers.get(t) == (bound[result_slot],) for t in builders[0].terminals)):
            return None
    else:
        if (set(variant) != {"variant", "type", "error_in", "data", "error_out"} or variant["error_in"] in wired
                or types(graph.bindings[graph.terminals[variant["error_in"]].binding]) != _ERROR
                or types(graph.bindings[graph.terminals[variant["type"]].binding]) != dtype_model
                or variant["data"] not in drivers or variant["type"] not in sinks
                or types(graph.bindings[graph.terminals[variant["data"]].binding]) != dtype_model):
            return None
        consumers = {s.source: s.targets for s in graph.signals.values()}
        models = [s for s, receivers in consumers.items() if variant["type"] in receivers]
        if (consumers.get(bound[2]) != (variant["variant"],) or consumers.get(variant["error_out"]) != (bound[0],)
                or len(models) != 1 or graph.bindings[graph.terminals[models[0]].binding].kind != "bDConstDCO"):
            return None
        if unbundles and (models != [model_uid] or consumers.get(variant["data"]) != (cluster_port,)):
            return None
        if indexers:
            index_node, build_node = indexers[0], builders[0]
            if (len(consumers.get(bound[4], ())) != 1 or graph.terminals[consumers[bound[4]][0]].owner != index_node.uid
                    or not any(consumers.get(t) == (bound[1],) for t in build_node.terminals)):
                return None
    notes = [x for x in mapping["notes"] if x.get("code") == "untranslated_operation"]
    if len(notes) != len(adapters) or {x.get("node_uid") for x in notes} != adapters.keys():
        return None
    try:
        labels = field_panel_notes(vi, {"notes": [x for x in mapping["notes"] if x not in notes and x not in vector_notes]}, widgets)
        comments = vector_comments(vi, graph, mapping, set(root.z_order)-plane, allow_free=True)
    except ProfileRefusal:
        return None
    if labels is None or comments is None:
        return None
    updated = [dict(o, layout=dict(o["layout"])) for k, v in nodes.items() if k not in children for o in revised.get(k, [v])]
    links = [{"id": key, "from": {"node": new_ends[s]["node"], "port": new_ends[s]["port"]},
              "to": {"node": new_ends[u]["node"], "port": new_ends[u]["port"]}} for key, s, u in claims] + extra
    site = []
    saved_outputs = []
    error_path = None
    if plain:
        seeds = {"nodes": [], "edges": []}
        for i, (receiver, fields) in sorted(saved.items()):
            if fields is not None:
                seed = _append_field_error(seeds, receiver, fields)
            else:
                seed = receiver["id"] + "-saved-default"
                empty = empty_array_constant(seed, "f64")
                empty["layout"] = bounds(0, receiver["layout"]["y"], 100, 54)
                seeds["nodes"].append(empty)
                seeds["edges"].append({"id": seed + "-wire", "from": {"node": seed, "port": "value"},
                                       "to": {"node": receiver["id"], "port": "value"}})
            saved_outputs.append({"widget": receiver["widget"], "adapter": seed, "edge": seed + "-wire"})
        updated.extend(q for q in seeds["nodes"] if "constant_owner_node_id" not in q)
        site.extend(seeds["edges"])
    else:
        error_path = _field_error_site(vi, new_ends[variant["error_out"]]["node"], updated, links, site)
        if not error_path:
            return None
    extra.extend(site)
    links.extend(site)
    if not _field_layout(updated, links):
        return None
    top = max(x["layout"]["y"] + x["layout"]["height"] for x in updated) + 56
    for note, proof in sorted(comments, key=lambda x: x[1]["bounds"][1]):
        width = max(420, min(780, len(note["text"])*12))
        height = max(64, 32 * (1 + len(note["text"])*12 // width))
        note["layout"] = bounds(96, top, width, height)
        top += height+32
        updated.append(note)
    # The collapsed constant owns its field layouts. Translate them with
    # their parent, never send its hidden children through graph layout.
    if children:
        owner = new_ends[model_uid]["node"]
        origin = nodes[owner]["layout"]
        moved = next(v["layout"] for v in updated if v["id"] == owner)
        for obj in children.values():
            layout_ = dict(obj["layout"])
            for axis in ("x", "y"):
                layout_[axis] += moved[axis] - origin[axis]
            updated.append(dict(obj, layout=layout_))
    if plain:
        locations = {q["id"]: q["layout"] for q in updated}
        for q in seeds["nodes"]:
            if "constant_owner_node_id" in q:
                origin = locations[q["constant_owner_node_id"]]
                for axis in ("x", "y"):
                    q["layout"][axis] += origin[axis]
                updated.append(q)
        mapping["saved_outputs"] = saved_outputs
    model.update(nodes=updated, edges=links)
    widgets.extend(label for label, _ in labels)
    mapping.update(notes=[], endpoints=new_ends, field_error_path=error_path, field_operators=adapters, field_links=[w["id"] for w in extra],
                   source_comments=[p for _, p in comments], source_panel_notes=[p for _, p in labels])
    return "labview-vector-field-v1" if plain else "labview-variant-field-v1"


def scalar_field_profile(document, mapping, graph, vi):
    """A pure constant scalar callback with an optional, unwired Error indicator."""
    from import_labview_profile import saved_bad_node
    connector = mapping["presentation"]["connector"]
    if (mapping["reader_issues"] or mapping["detached_regions"] or mapping["source_nodes"]
            or len(graph.diagrams) != 1 or len(graph.nodes) != 1 or len(graph.signals) != 1
            or connector.get("status") != "verified" or connector.get("diagnostics")
            or vi.getFileVersion().get("major") != 20 or saved_bad_node(vi)):
        return None
    root = graph.diagrams[graph.root]
    owner, = graph.nodes.values()
    signal, = graph.signals.values()
    if (owner.kind != "sRN" or root.nodes != (owner.uid,) or owner.diagram != root.uid
            or signal.diagram != root.uid or signal.state not in (1, 33) or len(signal.targets) != 1
            or signal.endpoints != (signal.source, *signal.targets)
            or set(root.signals) != {signal.uid} or set(owner.terminals) != graph.terminals.keys()
            or len(owner.terminals) != len(graph.terminals) or len(root.z_order) != len(set(root.z_order))
            or not graph.terminals.keys() <= set(root.z_order)):
        return None
    model = document["diagram"]
    nodes = {n["id"]: n for n in model["nodes"]}
    widgets = document["frontPanel"]["widgets"]
    panel = {o["id"]: o for o in widgets}
    bindings = {r["widget_uid"]: r for r in connector["bindings"]}
    interface = document["interface"]
    ports = {p["id"]: (side, p["type"]) for side, entries in (("input", interface["inputs"]),
                                                             ("output", interface["outputs"])) for p in entries}
    count = len(panel)
    if (count not in (5, 6) or count != len(widgets) or len(ports) != count
            or count != len(interface["inputs"]) + len(interface["outputs"])
            or count != len(bindings) or count != len(connector["bindings"])
            or len(nodes) != len(model["nodes"]) or len(nodes) != count + 1
            or len(model["edges"]) != 1 or len(graph.terminals) != count + 1
            or len(graph.bindings) != count + 1 or connector.get("slots") != count or set(graph.signals) != mapping["signals"].keys()
            or set(graph.terminals) != mapping["endpoints"].keys()):
        return None
    # The slot order remains the physical connector's order. Ignore label spelling.
    schema = [("output", _ERROR), ("output", "f64"), ("input", "variant")] + [("input", "f64")] * (count - 3)
    if ports != {f"slot-{n}": x for n, x in enumerate(schema)} or {b["slot"] for b in bindings.values()} != set(range(count)):
        return None
    actual = model["edges"][0]
    if (actual["id"] != f"lv-wire-{signal.uid}-{signal.targets[0]}"
            or mapping["signals"][signal.uid]["edges"] != [actual["id"]]):
        return None
    types = BindingTypes(vi)
    seen = set()
    saved_error = None
    for uid, term in graph.terminals.items():
        end = mapping["endpoints"][uid]
        obj = nodes.get(end["node"])
        if (not obj or end["port"] != "value" or end["binding"] != term.binding or term.binding in seen
                or term.owner != owner.uid or term.diagram != root.uid):
            return None
        seen.add(term.binding)
        binding = graph.bindings.get(term.binding)
        if binding is None or binding.uid != term.binding:
            return None
        if uid == signal.source:
            if (binding.kind != "bDConstDCO" or binding.type_kind != "NumFloat64"
                    or term.kind != "term" or term.direction != "source"
                    or actual["from"] != {"node": obj["id"], "port": "value"}):
                return None
            expected = constant(uid, binding, types)
            if (not expected or obj.get("type") != "frog.studio.numeric.numeric_constant"
                    or obj.get("value_type") != "f64"
                    or any(obj.get(k) != v for k, v in expected.items() if k != "layout")):
                return None
            continue
        slot = bindings.get(term.binding)
        widget = panel.get(f"lv-widget-{term.binding}")
        if (not slot or not widget or binding.kind != "fPDCO" or term.kind != "fPTerm"
                or obj.get("kind") != "widget_value" or obj.get("widget") != widget["id"]):
            return None
        side, dtype = schema[slot["slot"]]
        role = "control" if side == "input" else "indicator"
        original_type = {_ERROR: "Cluster", "f64": "NumFloat64", "variant": "LVVariant"}[dtype]
        if (slot["direction"] != side or widget["role"] != role or widget["valueType"] != dtype
                or slot["source_type"] != original_type or binding.type_kind != original_type
                or obj["type"] != dtype or widget.get("binding", {}).get(f"public_{side}_id") != f"slot-{slot['slot']}"
                or (slot["slot"] == 1) != (uid in signal.targets)):
            return None
        if slot["slot"] == 1:
            if term.direction != "sink" or actual["to"] != {"node": obj["id"], "port": "value"}:
                return None
        elif slot["slot"] == 0:
            # The unwired terminal has no writer. Preserve the actual saved error cluster.
            values = _saved_field_error(widget, binding)
            if not values:
                return None
            saved_error = (obj, values)
            if set(panel) != {f"lv-widget-{k}" for k in bindings}:
                    return None
        elif term.direction != "source":
            return None
    try:
        labels = field_panel_notes(vi, mapping, widgets)
        comments = vector_comments(vi, graph, mapping, set(root.z_order)-graph.terminals.keys(), allow_free=True)
    except ProfileRefusal:
        return None
    if labels is None or comments is None:
        return None
    if saved_error is None:
        return None
    # Native output snapshots require a producer, even on an optional connector.
    # This pure graph has no writer for that output. Project only the verified saved cluster.
    receiver, values = saved_error
    seed = _append_field_error(model, receiver, values)
    mapping["saved_outputs"] = [{"widget": receiver["widget"], "adapter": seed, "edge": seed + "-wire"}]
    # Keep the four independent inputs. Align each visible source with its own indicator.
    origin = nodes[actual["from"]["node"]]["layout"]
    target = nodes[actual["to"]["node"]]["layout"]
    origin.update(x=target["x"]-origin["width"]-104, y=target["y"]+(target["height"]-origin["height"])/2)
    bottom = max(n["layout"]["y"]+n["layout"]["height"] for n in nodes.values())
    for note, proof in sorted(comments, key=lambda x: x[1]["bounds"][1]):
        width = max(420, min(760, 12 * len(note["text"])))
        height = max(56, 32 * (1 + len(note["text"]) * 12 // width))
        note["layout"] = bounds(96, bottom+48, width, height)
        bottom += height+48
        model["nodes"].append(note)
    widgets.extend(label for label, _ in labels)
    mapping["source_comments"] = [p for _, p in comments]
    mapping["source_panel_notes"] = [p for _, p in labels]
    mapping["notes"] = []
    return "labview-scalar-field-v1"


def vector_comments(vi, graph, mapping, extra, *, allow_free=False):
    """Match root notes to their saved attachment. Never consume a functional z-plane object."""
    from import_labview_source_diagram import _definitions, _bounds, _blob, _number
    defs = _definitions(vi, b"BDHb")
    loc = "BDHb/zPlaneList"
    if any(uid not in defs or kind(defs[uid]) not in {"label", "attachment"} for uid in extra):
        return None
    labels = sorted(uid for uid in extra if kind(defs[uid]) == "label")
    anchors = extra - set(labels)
    comments = []
    for uid in labels:
        obj = defs[uid]
        box = _bounds(obj, "bounds", loc)
        record = field(obj, "textRec", loc, optional=True)
        if not box or record is None or kind(record) != "textHair":
            return None
        raw = _blob(field(record, "text", loc, optional=True))
        if not raw or len(raw) > 1024:
            return None
        try:
            text = raw.decode(vi.textEncoding)
        except UnicodeError:
            return None
        if not text.strip() or "\0" in text:
            return None
        note = {"id": f"lv-note-{uid}", "kind": "comment", "text": text,
                "vertical_arrangement": "none", "comment_auto_size": False,
                "font": {"family": "", "style": "plain", "point_size": 15, "use_default_size": True,
                         "geometry_initialized": True, "use_theme_text_color": True}}
        proof = {"uid": uid, "id": note["id"], "bounds": box, "source_text": text}
        link = field(obj, "attachment", loc, optional=True)
        if link is not None:
            anchor = identity(link, loc)
            if anchor not in anchors:
                return None
            anchors.remove(anchor)
            mark = defs[anchor]
            rect = _bounds(mark, "bounds", loc)
            image = field(mark, "image", loc, optional=True)
            if (not rect or image is None or kind(image) != "Image" or _number(image, "ImageResID", loc) != -771
                    or rect[2] - rect[0] != 12 or rect[3] - rect[1] != 12):
                return None
            x, y = rect[0] + 6, rect[1] + 6
            # This NI marker carries a point, not the UID of a target. Preserve
            # that distinction in the source map and require one unambiguous owner.
            hits = []
            for other in set(graph.diagrams[graph.root].z_order) - extra:
                owner = graph.nodes.get(other) or graph.terminals.get(other)
                if owner is None:
                    return None
                area = owner.bounds
                if area is None and other in graph.terminals:
                    area = graph.bindings[owner.binding].bounds
                if not area:
                    return None
                l, t, r, b = area
                if l <= x < r and t <= y < b:
                    hits.append((other, (x-l)/(r-l), (y-t)/(b-t)))
            if allow_free and not hits:
                proof.update(attachment=anchor, point=[x, y], bounds_attachment=rect, projection="free_point")
                comments.append((note, proof))
                continue
            if len(hits) != 1 or hits[0][0] not in mapping["source_nodes"]:
                return None
            target, px, py = hits[0]
            target_id = mapping["source_nodes"][target]["node"]
            proof.update(attachment=anchor, point=[x, y], bounds_attachment=rect,
                         projected_owner=target, projection="unique_root_geometry")
            note["comment_attachment"] = {"kind": "node", "target_id": target_id,
                                          "node_x": px, "node_y": py, "wire_position": 0.0}
        comments.append((note, proof))
    return None if anchors else comments


def place_vector_columns(model, cases, sources):
    """Expand parallel branches as a stack. Keep authored edges, owners and region offsets."""
    nodes = {n["id"]: n for n in model["nodes"]}
    selectors = {sources[n["id"], "selector"][1]: n for n in cases}
    ordered = [selectors[f"element:{i}" if i else "element"] for i in range(len(cases))]
    incoming = defaultdict(list)
    for edge in model["edges"]:
        incoming[edge["to"]["node"]].append(edge["from"])
    if any(k not in nodes or any(s["node"] not in nodes for s in v) for k, v in incoming.items()):
        return False
    boxes = {k: dict(n["layout"]) for k, n in nodes.items()}
    located = set()
    def left_limit(k):
        return max((boxes[s["node"]]["x"] + boxes[s["node"]]["width"] + 64
                    for s in incoming[k]), default=96)

    def center(source):
        obj = nodes[source["node"]]
        b = boxes[obj["id"]]
        for t in obj.get("structure_tunnels", ()):
            if source["port"] == "tunnel:" + t["id"] + ":output":
                return b["y"] + round(b["height"] * t["normalized_position"])
        return b["y"] + b["height"] // 2

    def before(k):
        return {s["node"] for s in incoming[k]}

    def overlap(a, b):
        return (a["x"] < b["x"] + b["width"] + 28 and b["x"] < a["x"] + a["width"] + 28
                and a["y"] < b["y"] + b["height"] + 28 and b["y"] < a["y"] + a["height"] + 28)

    def place(k):
        box = boxes[k]
        box["x"] = max(box["x"], left_limit(k))
        if incoming[k]:
            # Align single-input indicators with their actual producer and keep
            # binary results near the incoming arm closest to the source row.
            if nodes[k]["kind"] == "widget_value" and incoming[k][0]["port"] == "error_out":
                box["y"] = bottom + 32
            else:
                levels = [center(s) for s in incoming[k]]
                box["y"] = max(40, min(levels, key=lambda y: abs(y - box["y"])) - box["height"] // 2)
        while conflict := [boxes[i] for i in located if overlap(boxes[i], box)]:
            box["y"] = max(b["y"] + b["height"] for b in conflict) + 32
        located.add(k)

    bottom = 48
    first = set().union(*(before(n["id"]) for n in ordered))
    while not first <= located:
        pending = set().union(*(before(k) for k in first))
        if pending - first:
            first.update(pending)
            continue
        ready = [k for k in first - located if before(k) <= located]
        if not ready:
            return False
        for k in sorted(ready, key=lambda i: (boxes[i]["y"], i)):
            place(k)
    x = max(boxes[k]["x"] + boxes[k]["width"] for k in located) + 104
    bottom = 48
    for n in ordered:
        box = boxes[n["id"]]
        box.update(x=x, y=bottom)
        bottom += box["height"] + 32
        located.add(n["id"])
    # Align a private producer and its constants to the Case data entrance.
    uses = Counter(s["node"] for group in incoming.values() for s in group)
    for n in ordered:
        for t in n["structure_tunnels"]:
            if t["side"] != "left":
                continue
            dst = n["id"], "tunnel:" + t["id"] + ":input"
            if dst not in sources:
                return False
            ident = sources[dst][0]
            if uses[ident] != 1 or ident not in first:
                continue
            group = {ident} | {k for k in before(ident) if uses[k] == 1 and not incoming[k]}
            outer = boxes[n["id"]]
            center_y = outer["y"] + round(outer["height"] * t["normalized_position"])
            dy = center_y - boxes[ident]["y"] - boxes[ident]["height"] // 2
            moved = {k: dict(boxes[k], y=boxes[k]["y"] + dy) for k in group}
            if all(b["y"] >= 40 and not any(overlap(b, boxes[k]) for k in located - group) for b in moved.values()):
                boxes.update(moved)
    while located != nodes.keys():
        ready = [k for k in nodes.keys() - located if before(k) <= located]
        if not ready:
            return False
        for k in sorted(ready, key=lambda i: (boxes[i]["y"], i)):
            place(k)
    for k, obj in nodes.items():
        new = boxes[k]
        old = obj["layout"]
        # Region coordinates have already been projected in document space.
        for region in obj.get("regions", ()):
            for child in walk_nodes(region["diagram"]):
                child["layout"]["x"] += new["x"] - old["x"]
                child["layout"]["y"] += new["y"] - old["y"]
        obj["layout"] = new
    return True


def vector_case_profile(document, mapping, graph, vi):
    """Single-rank DBL expressions with an indexed U16 selector array from a Variant."""
    if (mapping["notes"] or mapping["reader_issues"] or mapping["detached_regions"]
            or mapping["presentation"]["connector"].get("status") != "verified"
            or vi.getFileVersion().get("major") != 20 or not graph.selections):
        return None
    from import_labview_profile import saved_bad_node
    if saved_bad_node(vi):
        return None
    widgets = document["frontPanel"]["widgets"]
    error = 'cluster<"status":bool,"code":i32,"source":string>'
    if Counter((o["role"], o["valueType"]) for o in widgets) != Counter(
            [("control", "array<f64>"), ("control", "variant"), ("indicator", "array<f64>"), ("indicator", error)]):
        return None
    root = graph.root
    model = document["diagram"]
    nodes = {o["id"]: o for o in walk_nodes(model)}
    actors = {k for k, n in graph.nodes.items() if n.kind != "sRN"}
    if actors != mapping["source_nodes"].keys() or graph.signals.keys() != mapping["signals"].keys():
        return None
    if any(o.get("type") == "frog.studio.import.labview.untranslated" for o in nodes.values()):
        return None
    views = {root: model}
    extra = set()
    index, variant, cases = [], [], []
    for uid in actors:
        n = graph.nodes[uid]
        obj = nodes.get(mapping["source_nodes"][uid]["node"])
        if not obj:
            return None
        if n.kind == "select":
            if (n.diagram != root or len(n.regions) != 2 or obj.get("structure_type") != "case"
                    or len(obj["regions"]) != 2 or sum(bool(r.get("default")) for r in obj["regions"]) != 1
                    or obj["structure_terminals"]["selector"]["type"] != "u16"
                    or [r.get("matches") for r in obj["regions"]] != [[{"kind": "integer_exact", "value": v}] for v in ("0", "1")]
                    or any(len(obj["boundary"][s]) != 1 or obj["boundary"][s][0]["type"] != "array<f64>"
                           for s in ("inputs", "outputs"))):
                return None
            cases.append(obj)
            for reg, row in zip(n.regions, obj["regions"]):
                if row["id"] != f"lv-region-{reg}":
                    return None
                views[reg] = row["diagram"]
        elif n.kind == "aIndx" and n.diagram == root and obj.get("palette_catalog_id") == "array.index":
            index.append(obj)
        elif n.kind == "prim":
            key = primitive_identity(n)
            if key == (8003, 348) and n.diagram == root and obj.get("palette_catalog_id") == "variant.to_data":
                variant.append(obj)
            elif key in {(1050, 103), (1051, 104), (1052, 105)}:
                if n.diagram != root or obj["type"] not in {"frog.core.add", "frog.core.sub", "frog.core.mul"}:
                    return None
            elif key in {(1200, 72), (1201, 73), (23059, 517)}:
                if n.diagram == root or obj.get("structure_type") != "for_loop":
                    return None
            else:
                return None
        else:
            return None
    if (len(index) != 1 or len(variant) != 1 or index[0].get("index_array_outputs") != len(cases)
            or views.keys() != graph.diagrams.keys() or not 1 <= len(cases) <= 32):
        return None
    for uid, diagram in graph.diagrams.items():
        visible = set()
        for key in diagram.nodes:
            n = graph.nodes[key]
            if n.kind != "sRN":
                visible.add(key)
            else:
                visible.update(t for t in n.terminals if graph.bindings[graph.terminals[t].binding].kind in {"fPDCO", "bDConstDCO"})
        drawn = set(diagram.z_order)
        if len(drawn) != len(diagram.z_order) or not visible <= drawn or (uid != root and drawn != visible):
            return None
        if uid == root:
            extra = drawn - visible
    endpoints = mapping["endpoints"]
    sources = {}
    seen = set()
    for uid, diagram in views.items():
        local = sources if uid == root else {}
        expected = {}
        for sid in graph.diagrams[uid].signals:
            sig = graph.signals[sid]
            if (sig.diagram != uid or sig.source not in endpoints or not sig.targets
                    or sig.state not in (1, 33) or set(sig.endpoints) != {sig.source, *sig.targets}):
                return None
            src = endpoints[sig.source]
            for target in sig.targets:
                if target not in endpoints or target in seen:
                    return None
                end = endpoints[target]
                a, b = (src["node"], src["port"]), (end["node"], end["port"])
                if b in local:
                    return None
                local[b] = a
                expected[f"lv-wire-{sid}-{target}"] = (a, b)
                seen.add(target)
        wires = {e["id"]: tuple((e[s]["node"], e[s]["port"]) for s in ("from", "to")) for e in diagram["edges"]}
        if len(wires) != len(diagram["edges"]) or wires != expected:
            return None
    entry, array = variant[0]["id"], index[0]["id"]
    if sources.get((array, "array")) != (entry, "data") or (entry, "error_in") in sources:
        return None
    type_id = sources.get((entry, "type"))
    if not type_id or nodes.get(type_id[0], {}).get("array_constant", {}).get("shape") != [0]:
        return None
    if {sources.get((n["id"], "selector")) for n in cases} != {
            (array, f"element:{i}" if i else "element") for i in range(len(cases))}:
        return None
    try:
        comments = vector_comments(vi, graph, mapping, extra)
    except ProfileRefusal:
        return None
    if comments is None:
        return None
    if not place_vector_columns(model, cases, sources):
        return None
    bottom = max(n["layout"]["y"] + n["layout"]["height"] for n in model["nodes"])
    for note, proof in comments:
        x, y, right, base = proof["bounds"]
        width = max(350, min(740, max(right - x, 11 * len(note["text"]))))
        height = max(64, base - y, 32 * (1 + len(note["text"]) * 11 // width))
        y = bottom + 56
        target_id = note.get("comment_attachment", {}).get("target_id")
        if target_id in nodes:
            target = nodes[target_id]["layout"]
            if target["x"] >= 96 + width + 56:
                last = max((b["y"] + b["height"] for b in (n["layout"] for n in model["nodes"])
                            if b["x"] < target["x"]), default=0)
                for top in range(max(40, last + 48, target["y"]), y, 16):
                    if all(b["x"] >= 96 + width + 56 or b["y"] + b["height"] + 48 <= top
                           or b["y"] >= top + height + 48 for b in (n["layout"] for n in model["nodes"])):
                        y = top
                        break
        note["layout"] = bounds(96, y, width, height)
        bottom = max(bottom, y + height)
        model["nodes"].append(note)
    mapping["source_comments"] = [proof for _, proof in comments]
    return "labview-array-real-cases-v1"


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


def adapt_distribution(graph, op, mapping):
    """Keep LabVIEW's parameter and support conventions around the native law."""
    law = op["statistics_variant"]
    key = op["palette_catalog_id"]
    mode = key.rsplit(".", 1)[1].split("_", 1)[1]
    if law not in ("weibull", "extreme_value", "uniform_discrete", "student_t", "f"):
        return
    if law == "student_t" and mode not in ("inverse_cdf", "moments"):
        return
    if law == "f" and mode != "moments":
        return
    from import_labview_profile import convert_constant
    ident = op["id"]
    nodes = {n["id"]: n for n in graph["nodes"]}
    inputs = {e["to"]["port"]: e for e in graph["edges"] if e["to"]["node"] == ident}
    outputs = [e for e in graph["edges"] if e["from"]["node"] == ident]
    original = {port: dict(e["from"]) for port, e in inputs.items()}
    new = {}
    endpoints = mapping["endpoints"].values()

    def point(node, port="result"):
        return {"node": node, "port": port}

    def constant(suffix, value, x, y, dtype="f64"):
        obj = convert_constant(ident + "-" + suffix, dtype, value, x, y)
        graph["nodes"].append(obj)
        return point(obj["id"], "value")

    def add(suffix, catalog, x, y, args, kind=None):
        uid = ident + "-" + suffix
        new[uid] = catalog
        graph["nodes"].append(operation(uid, kind or "frog.studio." + catalog, catalog,
                                        layout=bounds(x, y, 48, 48)))
        for port, source in args.items():
            graph["edges"].append({"id": uid + "-from-" + port, "from": source, "to": point(uid, port)})
        return point(uid)

    def wrap_input(port, target, inlet, transformed):
        # The original edge and binding follow the first arithmetic input.
        edge = inputs[port]
        old = point(ident, port)
        entry = point(target["node"], inlet)
        edge["to"] = entry
        for endpoint in endpoints:
            if all(endpoint[k] == old[k] for k in old):
                endpoint.update(entry)
        graph["edges"].append({"id": ident + "-normalized-" + port, "from": transformed, "to": old})

    def wrap_output(port, transformed):
        old = point(ident, port)
        for edge in outputs:
            if edge["from"] == old:
                edge["from"] = transformed
        for endpoint in endpoints:
            if all(endpoint[k] == old[k] for k in old):
                endpoint.update(transformed)

    def complement(suffix, x, y, value=None):
        args = {"a": constant(suffix + "-one", 1.0, x - 112, y - 58)}
        if value is not None:
            args["b"] = value
        return add(suffix, "numeric.subtract", x, y, args, "frog.core.sub")

    # Retain relative port order, keep error below the numeric results,
    # and reserve one column per additional operation.
    cx, cy = 432, 166
    right = 692
    if law == "weibull":
        # NI uses exp(-a*x^b) for the survival function. GS takes a scale
        # rather than a rate. Compute exp(-ln(a)/b) from live controls.
        log = add("log-rate", "math.exponential.natural_logarithm", 190, 166, {})
        neg = add("negative-log", "numeric.negate", 292, 166, {"in": log}, "frog.core.neg")
        ratio = add("ratio", "numeric.divide", 400, 178, {"a": neg, "b": original["b"]}, "frog.core.div")
        scale = add("scale", "math.exponential.exponential", 508, 178, {"x": ratio})
        wrap_input("a", log, "x", scale)
        cx, cy, right = 648, 178, 852
    elif law == "extreme_value":
        # NI models maxima. Native GS models minima of the reflected variable.
        if mode == "moments":
            # NI 20 uses 0.57722 for Euler's constant. Preserve GS variance.
            delta = constant("mean-factor", 0.57722 + 0.5772156649015329, 246, 40)
            shift = add("mean-offset", "numeric.multiply", 388, 46, {"a": delta, "b": original["b"]}, "frog.core.mul")
            adj = add("maximum-mean", "numeric.add", 584, 140,
                      {"a": shift, "b": point(ident, "mean")}, "frog.core.add")
            wrap_output("mean", adj)
        else:
            location = add("negative-location", "numeric.negate", 258, 166, {}, "frog.core.neg")
            wrap_input("a", location, "in", location)
            if mode == "inverse_cdf":
                lower = complement("lower", 258, 90)
                wrap_input("probability", lower, "b", lower)
                maximum = add("maximum", "numeric.negate", 568, 156,
                              {"in": point(ident, "quantile")}, "frog.core.neg")
                wrap_output("quantile", maximum)
            else:
                reflected = add("negative-x", "numeric.negate", 258, 90, {}, "frog.core.neg")
                wrap_input("x", reflected, "in", reflected)
                if mode == "cdf":
                    wrap_output("cdf", complement("upper", 568, 156, point(ident, "cdf")))
    elif law == "uniform_discrete":
        # NI supports 1..n. Native GS supports 0..n, both ends included.
        size = add("upper", "numeric.decrement", 260, 204, {})
        wrap_input("n", size, "in", size)
        if mode in ("cdf", "pf"):
            value = add("origin", "numeric.decrement", 260, 116, {})
            wrap_input("x", value, "in", value)
        elif mode == "moments":
            wrap_output("mean", add("mean", "numeric.increment", 560, 154, {"in": point(ident, "mean")}))
        elif mode == "inverse_cdf":
            # The origin for probability 0 is 0 in both conventions.
            at_zero = add("at-zero", "comparison.equal_zero", 320, 38, {"x": original["probability"]})
            shifted = add("origin", "numeric.increment", 566, 104, {"in": point(ident, "quantile")})
            result = add("quantile", "structures.select", 712, 92,
                         {"true": constant("zero", 0, 564, 22, "i32"), "select": at_zero, "false": shifted})
            wrap_output("quantile", result)
            right = 858
    elif law == "student_t" and mode == "inverse_cdf":
        # In NI 20 the endpoint conventions are Q(0)=0 and Q(1)=NaN.
        p = original["probability"]
        zero = add("at-zero", "comparison.equal_zero", 302, 70, {"x": p})
        one = add("at-one", "comparison.equal", 488, 34, {"x": p, "y": constant("one", 1.0, 304, 8)})
        low = add("lower", "structures.select", 608, 148,
                  {"true": constant("zero", 0.0, 477, 99), "select": zero, "false": point(ident, "quantile")})
        nan = add("undefined", "numeric.square_root", 740, 38,
                  {"in": constant("negative", -1.0, 606, 48)}, "frog.math.sqrt")
        wrap_output("quantile", add("endpoint", "structures.select", 856, 118,
                                    {"true": nan, "select": one, "false": low}))
        right = 984
    elif mode == "moments":
        # The NI moment VIs use NaN plus a success status for nonexistent
        # moments. Translate only the two corresponding native warnings.
        # All other diagnostics propagate unchanged, including invalid degrees.
        status = point(ident, "error")
        diverges = add("divergent", "comparison.equal", 594, 302,
                       {"x": status, "y": constant("divergence", 9812, 464, 360, "i32")})
        warning = diverges
        if law == "student_t":
            undefined = add("undefined", "comparison.equal", 594, 414,
                            {"x": status, "y": constant("undefined-code", 9811, 464, 472, "i32")})
            warning = add("moment-status", "boolean.or", 732, 364, {"a": diverges, "b": undefined}, "frog.core.or")
        nan = add("undefined-moment", "numeric.square_root", 600, 36,
                  {"in": constant("negative", -1.0, 466, 44)}, "frog.math.sqrt")
        if law == "f":
            no_mean = add("mean-domain", "comparison.less_or_equal", 346, 46,
                          {"x": original["k2"], "y": constant("threshold", 2, 210, 14, "i32")})
            wrap_output("mean", add("mean", "structures.select", 804, 86,
                                    {"true": nan, "select": no_mean, "false": point(ident, "mean")}))
        wrap_output("variance", add("variance", "structures.select", 812, 204,
                                    {"true": nan, "select": diverges, "false": point(ident, "variance")}))
        wrap_output("error", add("error", "structures.select", 960, 356,
                                 {"true": constant("success", 0, 832, 308, "i32"),
                                  "select": warning, "false": status}))
        right = 1090
    op["layout"] = bounds(cx, cy, 48, 48)
    first = ("x", "probability")
    for p, src in original.items():
        y = 99 if p in first else 175 if p in ("a", "k1") else 263
        nodes[src["node"]]["layout"].update(x=70, y=y)
    for edge in outputs:
        src = edge["from"]
        port = src["port"]
        y = 273 if port == "error" else 213 if port == "variance" else cy - 3
        if src["node"] in new:
            adapter = next(n for n in graph["nodes"] if n["id"] == src["node"])
            y = adapter["layout"]["y"] + 9
        nodes[edge["to"]["node"]]["layout"].update(x=right, y=y)
    mapping["math_adaptation"] = {"source": ident, "operation": key, "distribution": law, "nodes": new}


def adapt_matrix_transpose(graph, op, mapping):
    """Keep the native conjugating transpose and expose vi.lib's empty matrix status."""
    ident = op["id"]
    nodes = {n["id"]: n for n in graph["nodes"]}
    inputs = [e for e in graph["edges"] if e["to"] == {"node": ident, "port": "matrix"}]
    results = [e for e in graph["edges"] if e["from"] == {"node": ident, "port": "result"}]
    errors = [e for e in graph["edges"] if e["from"] == {"node": ident, "port": "error"}]
    require(len(inputs) == 1 and results and errors, "library_wiring",
            "The library transpose needs the matrix and both outputs.", ident)
    original = inputs[0]["from"]
    control = nodes[original["node"]]
    require(control["type"] in ("array<f64,rank=2>", "array<c64,rank=2>"),
            "library_connector", "Unverified matrix representation.", ident)
    left, top = control["layout"]["x"], control["layout"]["y"]
    op["layout"].update(x=left + 162, y=top)
    extra = {}
    def place(suffix, catalog, x, y, args):
        uid = ident + "-" + suffix
        extra[uid] = catalog
        graph["nodes"].append(operation(uid, "frog.studio." + catalog, catalog,
                                        layout=bounds(left + x, top + y, 48, 48)))
        for port, source in args.items():
            graph["edges"].append({"id": uid + "-" + port, "from": source, "to": {"node": uid, "port": port}})
        return {"node": uid, "port": "result"}
    def output(group, new, y):
        old = group[0]["from"]
        for endpoint in mapping["endpoints"].values():
            if endpoint["node"] == old["node"] and endpoint["port"] == old["port"]:
                endpoint.update(new)
        for i, edge in enumerate(group):
            edge["from"] = new
            nodes[edge["to"]["node"]]["layout"].update(x=left + 572, y=top + y + i * 58)
    value = {"node": ident, "port": "result"}
    output(results, value, 0)
    empty = place("empty", "comparison.empty_array", 160, 144, {"x": original})
    def code(tag, number, y):
        obj = convert_constant(ident + "-" + tag, "i32", number, left + 282, top + y)
        graph["nodes"].append(obj)
        return {"node": obj["id"], "port": "value"}
    result = place("status", "structures.select", 446, 144,
                   {"true": code("empty-status", -20003, 82), "select": empty, "false": code("ok", 0, 218)})
    output(errors, result, 160)
    mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"], "nodes": extra}


def rebind_matrix_input(edge, mapping, node, port):
    """Keep the original NI terminal and wire together at the adapter input."""
    original = edge["to"]
    entry = {"node": node, "port": port}
    endpoints = [p for p in mapping["endpoints"].values()
                 if p["node"] == original["node"] and p["port"] == original["port"]]
    require(len(endpoints) == 1, "library_wiring", "Ambiguous matrix selector binding.", original["node"])
    endpoints[0].update(entry)
    edge["to"] = entry


def adapt_matrix_test(document, op, mapping):
    """The NI Ring has sparse IDs. Translate the selected value on every Run."""
    graph, ident = document["diagram"], op["id"]
    edges = [e for e in graph["edges"] if e["to"] == {"node": ident, "port": "matrix_type"}]
    require(len(edges) == 1, "library_wiring", "Missing matrix test selector.", ident)
    edge = edges[0]
    nodes = {n["id"]: n for n in graph["nodes"]}
    source = nodes[edge["from"]["node"]]
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    selector = widgets.get(source.get("widget"), {})
    options = selector.get("props", {}).get("items", [])
    require(selector.get("classId") == "frog.widgets.ring_control"
            and selector.get("role") == "control" and selector.get("valueType") == "i32"
            and [o.get("value") for o in options] == [10, 11, 20, 21],
            "library_connector", "Unverified matrix testing Ring.", ident)
    # GS 5 and 6 are positive definite and semidefinite. 3 and 4 test
    # symmetry and Hermitian symmetry. Do not silently select a test in a gap.
    table = empty_array_constant(ident + "-codes", "i32", (22,))
    values = {10: 5, 11: 6, 20: 3, 21: 4}
    table["array_constant"].update(values=[str(values.get(i, -1)) for i in range(22)],
                                   first_indices=[10], visible_counts=[2])
    lookup = ident + "-lookup"
    # Separate the matrix, conversion and tolerance rows before adding the lookup.
    order = {"a": 0, "matrix_type": 1, "tolerance": 2}
    inputs = {e["to"]["port"]: nodes[e["from"]["node"]] for e in graph["edges"] if e["to"]["node"] == ident}
    require(inputs.keys() == order.keys() and len({n["id"] for n in inputs.values()}) == len(order),
            "library_wiring", "Unexpected matrix test controls.", ident)
    left = min(n["layout"]["x"] for n in inputs.values())
    top = min(n["layout"]["y"] for n in inputs.values())
    for name, row in order.items():
        inputs[name]["layout"].update(x=left, y=top + (0, 144, 224)[row])
    table["layout"] = bounds(left + 100, top + 64, 164, 44)
    graph["nodes"].extend([table, operation(lookup, "frog.studio.array.index", "array.index",
                           layout=bounds(left + 304, top + 120, 64, 40))])
    op["layout"].update(x=left + 424, y=top + 132)
    for wire in graph["edges"]:
        if wire["from"]["node"] == ident:
            out = nodes[wire["to"]["node"]]
            out["layout"].update(x=left + 532, y=top + (110 if wire["from"]["port"] == "result" else 184))
    tail = lookup + "-result"
    graph["edges"].extend([
        {"id": lookup + "-table", "from": {"node": table["id"], "port": "value"},
         "to": {"node": lookup, "port": "array"}},
        {"id": tail, "from": {"node": lookup, "port": "element"}, "to": edge["to"]}])
    rebind_matrix_input(edge, mapping, lookup, "index")
    mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"], "nodes": [table["id"], lookup]}


def adapt_matrix_selector(document, op, mapping):
    """Keep the original named NI choices. GS receives their numeric code."""
    graph = document["diagram"]
    ident = op["id"]
    edges = [e for e in graph["edges"] if e["to"] == {"node": ident, "port": "matrix_type"}]
    require(len(edges) == 1, "library_wiring", "Missing matrix type selector.", ident)
    edge = edges[0]
    nodes = {n["id"]: n for n in graph["nodes"]}
    source = nodes[edge["from"]["node"]]
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    selector = widgets.get(source.get("widget"), {})
    options = selector.get("props", {}).get("items", [])
    require(source.get("type", "").startswith('enum<') and selector.get("role") == "control"
            and [(o.get("numeric_value"), o.get("text")) for o in options] == [
                (0, "General"), (1, "Positive Definite"), (2, "Lower Triangular"), (3, "Upper Triangular")],
            "library_connector", "Unverified matrix type selector.", ident)
    box = source["layout"]
    # Leave the port ordering and unrelated controls intact. Reserve a column for the conversion.
    right = max(nodes[e["from"]["node"]]["layout"]["x"] + nodes[e["from"]["node"]]["layout"]["width"]
                for e in graph["edges"] if e["to"]["node"] == ident)
    dx = max(0, right + 96 - op["layout"]["x"])
    for node in {ident, *(e["to"]["node"] for e in graph["edges"] if e["from"]["node"] == ident)}:
        nodes[node]["layout"]["x"] += dx
    catalog = "numeric.conversion.to_i32"
    cast = ident + "-matrix-type"
    graph["nodes"].append(operation(cast, "frog.studio." + catalog, catalog,
                                    layout=bounds(right + 24, box["y"], 48, 30)))
    tail = cast + "-result"
    graph["edges"].append({"id": tail, "from": {"node": cast, "port": "result"}, "to": edge["to"]})
    rebind_matrix_input(edge, mapping, cast, "value")
    mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"], "nodes": [cast]}


def adapt_polynomial(document, op, mapping):
    """Preserve vi.lib options, coefficient order, and observable diagnostics."""
    graph, ident = document["diagram"], op["id"]
    name = op["palette_catalog_id"].removeprefix("math.polynomial.")
    if name in ("from_pfe", "pfe", "pade", "eigenvalues"):
        # Keep the original endpoints. The operation also carries the NI
        # empty-operand, shape, multiplicity and rank-deficiency conventions.
        op["labview_polynomial"] = True
        return
    nodes = {n["id"]: n for n in graph["nodes"]}
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    incoming = {e["to"]["port"]: e for e in graph["edges"] if e["to"]["node"] == ident}
    outgoing = [e for e in graph["edges"] if e["from"]["node"] == ident]
    ports = {p: dict(e["from"]) for p, e in incoming.items()}
    new = {}

    def point(node, port="result"):
        return {"node": node, "port": port}

    def retarget(edge, side, new_point):
        old = edge[side]
        for endpoint in mapping["endpoints"].values():
            if endpoint["node"] == old["node"] and endpoint["port"] == old["port"]:
                endpoint.update(new_point)
        edge[side] = new_point

    def replace_output(port, new_point):
        for edge in outgoing:
            if edge["from"] == point(ident, port):
                retarget(edge, "from", new_point)

    def wire(tag, source, target):
        graph["edges"].append({"id": ident + "-" + tag, "from": source, "to": target})

    def add(tag, catalog, x, y, args, port="result"):
        uid = ident + "-" + tag
        new[uid] = catalog
        kind = {"numeric.add": "frog.core.add", "boolean.or": "frog.core.or",
                "numeric.negate": "frog.core.neg", "boolean.and": "frog.core.and",
                "numeric.divide": "frog.core.div", "numeric.multiply": "frog.core.mul",
                "numeric.square": "frog.math.square", "numeric.square_root": "frog.math.sqrt"}.get(catalog, "frog.studio." + catalog)
        graph["nodes"].append(operation(uid, kind, catalog, layout=bounds(x, y, 48, 48)))
        for inlet, source in args.items():
            wire(tag + "-" + inlet, source, point(uid, inlet))
        return point(uid, port)

    def number(tag, value, x, y, dtype="i32"):
        literal = convert_constant(ident + "-" + tag, dtype, value, x, y)
        graph["nodes"].append(literal)
        return point(literal["id"], "value")

    def options(port):
        return widgets[nodes[ports[port]["node"]]["widget"]].get("props", {}).get("items", [])

    def select(tag, x, y, condition, yes, no):
        return add(tag, "structures.select", x, y, {"true": yes, "select": condition, "false": no})

    if name == "roots":
        modes = [(v["value"], v["label"]) for v in options("refine")]
        require(modes in ([(0, "General"), (3, "Advanced Refinement")],
                          [(0, "General"), (1, "Simple Classification"), (2, "Refinement"), (3, "Advanced Refinement")]),
                "library_connector", "Unverified root refinement selector.", ident)
        op["labview_polynomial"] = True
        return

    if name == "bessel":
        # The NI polynomial is the normalized reverse polynomial. Evaluating the
        # ordinary Bessel polynomial at 1/x would lose x=0 and overflow at small x.
        # b0=1, b1=1+x, b(i+1)=b(i)+x^2 b(i-1)/(4 i^2-1) for i>=1.
        # Keep the 4096-step GS special polynomial budget even for a U32 source.
        frame = structure(ident, "for_loop")
        frame.update(layout=bounds(714, 48, 862, 514), label=op["label"], label_visible=True)
        frame["structure_terminals"] = {
            "count": {"type": "i64", "outer_visible": True, "exposed_in_body": True, "read_only": True,
                      "role": "count", "outer_port": "count", "body_port": "count_value"},
            "index": {"type": "i64", "outer_visible": False, "exposed_in_body": True, "read_only": True,
                      "role": "index", "body_port": "iteration"},
        }
        for key, pos in (("x", 0.30), ("current", 0.62), ("previous", 0.84)):
            for out in ([False] if key == "x" else [False, True]):
                port = key + ("-next" if out else "")
                extra = {} if key == "x" else {"shift_register_pair_id": ident + "-" + key}
                frame["boundary"]["outputs" if out else "inputs"].append({"id": port, "type": "f64", **extra})
                frame["structure_tunnels"].append({"id": port, "side": "right" if out else "left",
                    "normalized_position": pos, "value_type": "f64", "output_from_structure": out, **extra})
        graph["nodes"][graph["nodes"].index(op)] = frame
        nodes[ports["n"]["node"]]["layout"].update(x=60, y=62)
        nodes[ports["x"]["node"]]["layout"].update(x=594, y=187)
        over = add("over-budget", "comparison.greater", 272, 70, {"y": number("limit", 4096, 116, 144, "u32")})
        retarget(incoming["n"], "to", point(over["node"], "x"))
        retarget(incoming["x"], "to", point(ident, boundary_port("x", "input")))
        size = select("safe-count", 404, 66, over, number("stop", 0, 286, 6, "u32"), ports["n"])
        count = add("count", "numeric.conversion.to_i64", 548, 66, {"value": size})
        wire("iterations", count, point(ident, "count"))
        for key, pos in (("current", 352), ("previous", 464)):
            wire("init-" + key, number("one-" + key, 1.0, 584, pos, "f64"), point(ident, boundary_port(key, "input")))
        invalid = add("undefined", "numeric.square_root", 1630, 200,
                      {"in": number("negative", -1.0, 1624, 102, "f64")})
        result = select("result", 1768, 320, over, invalid, point(ident, boundary_port("current-next", "output")))
        replace_output("result", result)
        for e in outgoing:
            nodes[e["to"]["node"]]["layout"].update(x=1896, y=330)
        graph = draft_diagram()
        frame["regions"] = [{"id": "body", "diagram": graph}]
        src = {p: point(ident, boundary_port(p, "output")) for p in ("x", "previous", "current")}
        index = point(ident, "iteration")
        first = add("first", "comparison.equal_zero", 458, 38, {"x": index})
        i = add("step", "numeric.conversion.to_dbl", 54, 236, {"value": index})
        twice = add("twice", "numeric.add", 154, 236, {"a": i, "b": i})
        square = add("square-index", "numeric.square", 244, 236, {"in": twice})
        divisor = add("divisor", "numeric.decrement", 334, 236, {"in": square})
        x2 = add("square-x", "numeric.square", 244, 144, {"in": src["x"]})
        ratio = add("ratio", "numeric.divide", 444, 154, {"a": x2, "b": divisor})
        term = add("term", "numeric.multiply", 546, 186, {"a": ratio, "b": src["previous"]})
        change = select("change", 642, 134, first, src["x"], term)
        nxt = add("next", "numeric.add", 742, 300, {"a": change, "b": src["current"]})
        for key, value in (("current", nxt), ("previous", src["current"])):
            wire("next-" + key, value, point(ident, boundary_port(key + "-next", "input")))
        mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"], "nodes": new,
                                      "convention": "normalized-reverse-recurrence"}
        return

    if name in ("from_roots", "chebyshev"):
        return
    inputs = {p: nodes[s["node"]] for p, s in ports.items()}
    left = min(n["layout"]["x"] for n in inputs.values())
    top = min(n["layout"]["y"] for n in inputs.values())
    right = max(n["layout"]["x"] + n["layout"]["width"] for n in inputs.values())
    op["layout"].update(x=right + 144, y=top + 36)
    x = right + 280
    results = [e for e in outgoing if e["from"]["port"] != "error"]
    data_ports = sorted({e["from"]["port"] for e in results},
                        key=lambda p: min(nodes[e["to"]["node"]]["layout"]["y"] for e in results if e["from"]["port"] == p))
    y = top + max(3, len(data_ports)) * 100
    status = point(ident, "error")
    # Keep the original Enum or Ring and convert its live numeric selection.
    choices = {"legendre": ("type", "numeric.conversion.to_u16", "value"),
               "orthogonal": ("type", "numeric.conversion.to_u16", "value"),
               "sort_complex": ("order", "numeric.conversion.to_u16", "value")}
    if name in choices:
        port, catalog, inlet = choices[name]
        other = {}
        target = add("selector", catalog, right + 40, inputs[port]["layout"]["y"], other)
        retarget(incoming[port], "to", point(target["node"], inlet))
        wire("option", target, point(ident, port))

    if name == "plot":
        if "x" in ports:
            ordered = add("ordered", "array.sort_1d", right + 56, inputs["x"]["layout"]["y"], {})
            retarget(incoming["x"], "to", point(ordered["node"], "array"))
            wire("samples", ordered, point(ident, "x"))
        # NI still emits the abscissae for an empty polynomial. Evaluate the
        # identity map only to construct that domain, retaining the empty Y.
        op["layout"].update(x=right + 450, y=top + 126)
        p_empty = add("no-p", "comparison.empty_array", right + 54, top + 50, {"x": ports["p"]})
        identity = empty_array_constant(ident + "-identity", "f64", (2,))
        identity["array_constant"].update(values=["0", "1"], visible_counts=[2])
        identity["layout"] = bounds(right + 138, top - 40, 120, 38)
        graph["nodes"].append(identity)
        coeff = add("domain", "structures.select", right + 292, top + 50, {
            "true": point(identity["id"], "value"), "select": p_empty})
        retarget(incoming["p"], "to", point(coeff["node"], "false"))
        wire("coefficients", coeff, point(ident, "p"))
        ordinate = select("ordinate", right + 578, top + 174, p_empty, ports["p"], point(ident, "y"))
        plot = add("series", "cluster.bundle_by_name", right + 706, top + 112,
                   {"cluster": point(ident, "plot"), "element1": ordinate})
        graph["nodes"][-1].update(cluster_function_terminals=1, cluster_field_names=["Y"], cluster_field_id_paths=[["Y"]])
        replace_output("plot", plot)
        if "samples" in ports:
            invalid = add("invalid-count", "comparison.less", right + 300, y,
                          {"x": ports["samples"], "y": number("two", 2, right + 162, y + 60)})
            status = select("sample-error", right + 555, y, invalid,
                            number("count-error", -20006, right + 420, y - 70), status)
        x = right + 830

    if name == "legendre":
        require([v["value"] for v in options("type")] == [0, 1, 2],
                "library_connector", "Unverified Legendre normalization selector.", ident)
        op["labview_polynomial"] = True

    # NI applies the threshold separately to the high coefficients of each result.
    # A negative absolute threshold preserves the natural degree, including high
    # zero coefficients. A negative relative threshold is zero for a zero polynomial.
    if "threshold" in ports:
        require([v["value"] for v in options("threshold_type")] == [0, 1],
                "library_connector", "Unverified polynomial threshold selector.", ident)
    # The binary rational operators consume both threshold wires directly.
    # Final output coefficients alone cannot recover the degrees of the cross products.
    if "threshold" in ports and name not in ("rational_add", "rational_subtract", "rational_multiply", "rational_divide"):
        minimum = number("zero-threshold", 0.0, right + 26, top + 208, "f64")
        cutoff = add("cutoff", "numeric.max_min", x, top + 164, {"y": minimum}, "max")
        retarget(incoming["threshold"], "to", point(cutoff["node"], "x"))
        threshold = ports["threshold"]
        keep_shape = name not in ("compose", "divide")
        if keep_shape:
            neg = add("no-trim", "comparison.less_zero", x, top + 252, {"x": threshold})
            absolute = add("absolute", "comparison.equal_zero", x, top + 336, {"x": ports["threshold_type"]})
        if name == "remove_zeros":
            op["layout"].update(x=x + 124, y=top)
            wire("threshold", cutoff, point(ident, "threshold"))
        x += 124

        # In a product the original degree is the sum of the two degrees.
        # In a sum it is the larger one. A failed operation must stay empty.
        sizes = {}
        def length(port):
            if port not in sizes:
                sizes[port] = add("size-" + port, "array.size", right + 86,
                                  top + 374 + 78 * len(sizes), {"array": ports[port]}, "size")
            return sizes[port]

        def extend(port, src, index):
            if name == "remove_zeros":
                return ports["p"]
            if name not in ("add", "subtract", "multiply"):
                return src
            a, b = map(length, ("p", "q"))
            line = top + 414 + index * 138
            if name in ("add", "subtract"):
                count = add("extent-" + port, "numeric.max_min", x, line, {"x": a, "y": b}, "max")
            else:
                total = add("total-" + port, "numeric.add", x, line, {"a": a, "b": b})
                count = add("extent-" + port, "numeric.decrement", x + 94, line, {"in": total})
            empty = add("failed-" + port, "comparison.empty_array", x + 192, line - 40, {"x": src})
            size = select("length-" + port, x + 300, line, empty,
                          number("none-" + port, 0, x + 176, line + 40), count)
            padded = add("restore-" + port, "array.reshape", x + 414, line,
                         {"array": src, "dimension_size": size})
            graph["nodes"][-1]["reshape_array_dimensions"] = 1
            return padded

        for i, port in enumerate(["result"] if name == "remove_zeros" else data_ports):
            tag = "trim-" + port
            line = top + i * 120
            source = point(ident, port)
            filtered = source
            if name != "remove_zeros":
                filtered = add(tag, "math.polynomial.remove_zeros", x, line, {"p": source, "threshold": cutoff})
                endpoint = point(filtered["node"], "threshold_type")
                if i == 0:
                    retarget(incoming["threshold_type"], "to", endpoint)
                else:
                    wire(tag + "-mode", ports["threshold_type"], endpoint)
            if keep_shape:
                preserved = extend(port, source, i)
                test = add(tag + "-nonzero", "comparison.not_equal_zero", x + 100, line, {"x": source})
                any_value = add(tag + "-any", "boolean.or_array_elements", x + 204, line, {"value": test})
                mode = add(tag + "-mode-test", "boolean.or", x + 302, line, {"a": any_value, "b": absolute})
                bypass = add(tag + "-bypass", "boolean.and", x + 404, line, {"a": neg, "b": mode})
                filtered = select(tag + "-choose", x + 540, line, bypass, preserved, filtered)
                if name == "remove_zeros":
                    replace_output("removed", select("no-removal", x + 540, line + 134,
                                   bypass, number("zero-count", 0, x + 402, line + 104), point(ident, "removed")))
            replace_output(port, filtered)
        if keep_shape:
            y = top + max(438 + 78 * len(sizes), 454 + len(data_ports) * 138)
            x += 540
        x += 116

    arrays = [p for p, n in inputs.items() if n["type"].startswith("array")]
    if arrays:
        # Distinguish an empty operand from an explicit zero polynomial.
        if name in {"divide", "normalize_high", "normalize_low", "negative_feedback", "positive_feedback",
                    "remove_residue"} or name.startswith("rational_"):
            singular = add("singular", "comparison.equal", x, y, {
                "x": status, "y": number("singular-code", -9602, x - 118, y + 60)})
            status = select("pole", x + 168, y, singular, number("pole-code", -20060, x + 50, y - 72), status)
            x += 284
        base_y = max(y + 136, max(n["layout"]["y"] for n in inputs.values()) + 86)
        missing = None
        for i, port in enumerate(sorted(arrays, key=lambda p: inputs[p]["layout"]["y"])):
            empty = add("empty-" + port, "comparison.empty_array", right + 80, base_y + i * 84, {"x": ports[port]})
            missing = empty if missing is None else add("absent-" + port, "boolean.or", right + 80 + i * 98,
                                                         base_y + i * 84 - 32, {"a": missing, "b": empty})
        x = max(x, right + 140 + len(arrays) * 98)
        y = base_y + (len(arrays) - 1) * 84
        status = select("status", x, y, missing, number("empty-code", 20012, x - 114, y - 98), status)
        if name == "integral" or (name == "evaluate" and "x" not in arrays):
            value = number("zero", 0.0, x - 114, top - 8, "f64")
            replace_output("result", select("empty-value", x, top + 56, missing, value, point(ident)))
        if name == "unique":
            # NI retains the first occurrence of each distinct number. GS defaults to sorted output.
            wire("first-seen", number("stable", True, right + 48, top + 64, "bool"), point(ident, "preserve_order"))
            replace_output("multiplicity", add("counts", "numeric.conversion.to_u32", x, top + 120,
                                               {"value": point(ident, "multiplicity")}))
    replace_output("error", status)
    for i, e in enumerate(sorted(results, key=lambda edge: nodes[edge["to"]["node"]]["layout"]["y"])):
        nodes[e["to"]["node"]]["layout"].update(x=x + 116, y=top + i * 120 + 8)
    for edge in outgoing:
        if edge not in results:
            nodes[edge["to"]["node"]]["layout"].update(x=x + 116, y=y + 8)
    mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"], "nodes": new}


def adapt_interpolation(document, op, mapping):
    """Match NI record fields without substituting an enum ordinal for its editable control."""
    graph, ident = document["diagram"], op["id"]
    name = op["palette_catalog_id"].removeprefix("math.interpolation.")
    if name != "create_mesh_grid_2d":
        base = {"interpolate_2d": "grid_axes", "interpolate_2d_scattered": "points2d"}.get(name, "default")
        op["interpolation_variant"] = "labview_" + op.get("interpolation_variant", base)
    nodes = {n["id"]: n for n in graph["nodes"]}
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    incoming = {e["to"]["port"]: e for e in graph["edges"] if e["to"]["node"] == ident}
    outgoing = [e for e in graph["edges"] if e["from"]["node"] == ident]
    inputs = {p: nodes[e["from"]["node"]] for p, e in incoming.items()}
    new = {}
    def point(node, port="result"):
        return {"node": node, "port": port}
    def retarget(edge, side, new_point):
        old = edge[side]
        for endpoint in mapping["endpoints"].values():
            if endpoint["node"] == old["node"] and endpoint["port"] == old["port"]:
                endpoint.update(new_point)
        edge[side] = new_point
    def wire(tag, source, target):
        graph["edges"].append({"id": ident + "-" + tag, "from": source, "to": target})
    def add(tag, catalog, x, y, args, port="result", **config):
        uid = ident + "-" + tag
        new[uid] = catalog
        kind = {"boolean.or": "frog.core.or", "boolean.and": "frog.core.and"}.get(catalog, "frog.studio." + catalog)
        graph["nodes"].append(operation(uid, kind, catalog, layout=bounds(x, y, 48, 48), **config))
        for inlet, source in args.items():
            wire(tag + "-" + inlet, source, point(uid, inlet))
        return point(uid, port)

    # NI field 0 is displayed as "x locations", while the runtime field id is x_locations.
    if name in ("create_interpolating_polynomial", "evaluate_interpolating_polynomial",
                "hermite_interpolation_1d", "spline_interpolation_1d"):
        endpoints = [e["from"] for e in incoming.values() if e["to"]["port"] == "piecewise_polynomial"]
        endpoints += [e["to"] for e in outgoing if e["from"]["port"] == "piecewise_polynomial"]
        require(len(endpoints) == 1 and "widget" in nodes[endpoints[0]["node"]], "library_connector",
                "The polynomial cluster needs one distinct panel object.", ident)
        record = widgets[nodes[endpoints[0]["node"]]["widget"]]
        fields = sorted(record["props"]["cluster.elements"], key=lambda f: f["logical_order"])
        require([(f["field_id"], f["widget"]["valueType"]) for f in fields] ==
                [("x locations", "array<f64>"), ("coefficients", "array<f64,rank=2>")],
                "library_connector", "Unverified piecewise polynomial fields.", ident)
        fields[0]["field_id"] = "x_locations"

    if name == "spline_interpolation_1d":
        # Extract the selected ordinal from each real Enum and keep its derivative.
        model = add("schema", "cluster.constant", 422, 234, {}, "value", cluster_constant_collapsed=True)
        for i, (key, dtype) in enumerate((("boundary", "u16"), ("derivative_value", "f64"))):
            child = convert_constant(ident + "-" + key, dtype, 0, 0, 0)
            child.update(constant_owner_node_id=model["node"], constant_field_id=key, constant_field_order=i, label=key)
            graph["nodes"].append(child)
        for i, port in enumerate(("initial_boundary", "final_boundary")):
            obj = inputs[port]
            fields = sorted(widgets[obj["widget"]]["props"]["cluster.elements"], key=lambda f: f["logical_order"])
            require([f["field_id"] for f in fields] == ["boundary", "derivative value"]
                    and [item["numeric_value"] for item in fields[0]["widget"]["props"]["items"]] == [0, 1, 2, 3],
                    "library_connector", "Unverified spline boundary.", ident)
            y = 350 + i * 142
            obj["layout"].update(y=y)
            read = add(port + "-read", "cluster.unbundle", 252, y, {}, "element1", cluster_function_terminals=2)
            retarget(incoming[port], "to", point(read["node"], "cluster"))
            ordinal = add(port + "-type", "numeric.conversion.to_u16", 376, y - 46, {"value": read})
            result = add(port + "-write", "cluster.bundle", 544, y, {
                "cluster": model, "element1": ordinal, "element2": point(read["node"], "element2")},
                cluster_function_terminals=2)
            wire(port + "-argument", result, point(ident, port))
        op["layout"].update(x=682, y=182)
        for e in outgoing:
            nodes[e["to"]["node"]]["layout"]["x"] = 844
    if new:
        mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"], "nodes": new}


def adapt_discrete(document, op, mapping):
    """Implement NI integer conventions using editable GS operators of the same width."""
    graph, ident = document["diagram"], op["id"]
    key = op["palette_catalog_id"]
    nodes = {n["id"]: n for n in graph["nodes"]}
    incoming = {e["to"]["port"]: e for e in graph["edges"] if e["to"]["node"] == ident}
    outgoing = [e for e in graph["edges"] if e["from"]["node"] == ident]
    ports = {p: dict(e["from"]) for p, e in incoming.items()}
    new = {}

    def point(node, port="result"):
        return {"node": node, "port": port}

    def wire(tag, source, target):
        graph["edges"].append({"id": ident + "-" + tag, "from": source, "to": target})

    def add(tag, catalog, x, y, args, kind=None):
        uid = ident + "-" + tag
        new[uid] = catalog
        graph["nodes"].append(operation(uid, kind or "frog.studio." + catalog, catalog,
                                        layout=bounds(x, y, 48, 48)))
        for inlet, source in args.items():
            wire(tag + "-" + inlet, source, point(uid, inlet))
        return point(uid)

    def number(tag, value, x, y, dtype="i32"):
        literal = convert_constant(ident + "-" + tag, dtype, value, x, y)
        graph["nodes"].append(literal)
        return point(literal["id"], "value")

    def retarget(edge, side, target):
        old = edge[side]
        for endpoint in mapping["endpoints"].values():
            if endpoint["node"] == old["node"] and endpoint["port"] == old["port"]:
                endpoint.update(target)
        edge[side] = target

    def place(source, x, center):
        rect = nodes[source["node"]]["layout"]
        rect.update(x=x, y=center - rect["height"] // 2)

    output = None
    if key == "math.discrete.check_prime":
        # NI tests primality of the magnitude. Preserve I64 through the entire chain.
        place(ports["n"], 76, 96)
        magnitude = add("magnitude", "numeric.absolute_value", 210, 72, {}, "frog.core.abs")
        retarget(incoming["n"], "to", point(magnitude["node"], "in"))
        wire("magnitude-n", magnitude, point(ident, "n"))
        place(point(ident), 326, 96)
        right, center = 428, 96
    elif key == "math.discrete.prime_factor":
        # NI factors 0 into [] and +/-1 into [1]. Native GS factors 1 into [].
        # Avoid evaluating the native operator at 0 even on an unselected path.
        place(ports["n"], 76, 232)
        zero = add("zero", "comparison.equal_zero", 206, 132, {"x": ports["n"]})
        one = number("unit", 1, 200, 57, "i64")
        safe = add("nonzero", "structures.select", 352, 132, {"true": one, "select": zero})
        retarget(incoming["n"], "to", point(safe["node"], "false"))
        wire("safe-n", safe, point(ident, "n"))
        place(point(ident), 676, 156)
        absolute = add("absolute", "numeric.absolute_value", 352, 290, {"in": ports["n"]}, "frog.core.abs")
        unit = add("is-unit", "comparison.equal", 490, 290, {
            "x": absolute, "y": number("one", 1, 346, 376, "i64")})
        single = empty_array_constant(ident + "-single", "i64", (1,))
        single["array_constant"]["values"] = ["1"]
        single["layout"] = bounds(644, 34, 112, 38)
        graph["nodes"].append(single)
        output = add("factors-ni", "structures.select", 826, 94, {
            "true": point(single["id"], "value"), "select": unit, "false": point(ident, "factors")})
        right, center = 944, 118
    else:
        # NI takes abs(x/gcd) while still in I32. The sign survives when x is
        # INT_MIN and y odd, plus the singular pair (INT_MIN, INT_MIN).
        place(ports["x"], 92, 130)
        place(ports["y"], 92, 252)
        place(point(ident), 262, 76)
        at_x = add("min-x", "comparison.equal", 326, 166, {
            "x": ports["x"], "y": number("xmin", -(1 << 31), 170, 192)})
        at_y = add("min-y", "comparison.equal", 326, 278, {
            "x": ports["y"], "y": number("ymin", -(1 << 31), 170, 304)})
        low = add("low", "boolean.and", 326, 388, {
            "a": ports["y"], "b": number("mask", 1, 200, 414)}, "frog.core.and")
        odd = add("odd", "comparison.not_equal_zero", 444, 388, {"x": low})
        special = add("odd-or-min", "boolean.or", 556, 278, {"a": at_y, "b": odd}, "frog.core.or")
        flip = add("wrapped", "boolean.and", 662, 166, {"a": at_x, "b": special}, "frog.core.and")
        product = point(ident, "lcm")
        neg = add("negated", "numeric.negate", 662, 12, {"in": product}, "frog.core.neg")
        output = add("lcm-ni", "structures.select", 780, 52, {
            "true": neg, "select": flip, "false": product})
        right, center = 896, 76
    for i, edge in enumerate(outgoing):
        if output:
            retarget(edge, "from", output)
        place(edge["to"], right, center + i * 92)
    mapping["math_adaptation"] = {"source": ident, "operation": key, "nodes": new}


def signed_statistics_selector(document, op, mapping):
    """The GS Ring stores unsigned items. Resolve the saved signed NI code on each Run."""
    graph, ident = document["diagram"], op["id"]
    edges = [e for e in graph["edges"] if e["to"] == {"node": ident, "port": "alternative"}]
    require(len(edges) == 1, "library_wiring", "Missing hypothesis selector.", ident)
    edge = edges[0]
    nodes = {n["id"]: n for n in graph["nodes"]}
    source = nodes[edge["from"]["node"]]
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    selector = widgets.get(source.get("widget"), {})
    props = selector.get("props", {})
    items = props.get("items", [])
    values = [o.get("value") for o in items]
    selected = props.get("value.selected_index")
    require(selector.get("classId") == "frog.widgets.ring_control"
            and selector.get("role") == "control" and selector.get("valueType") == "i32"
            and values == [0, 1, -1] and selected in range(3)
            and selector["state"]["value.selected_value"] == values[selected]
            and sum(e["from"] == edge["from"] for e in graph["edges"]) == 1,
            "library_connector", "Unverified signed NI alternative.", ident)
    for i, item in enumerate(items):
        item["value"] = i
    props.update({"items.sequential_values": True, "value.selected_value": selected})
    selector["state"]["value.selected_value"] = selected
    table = empty_array_constant(ident + "-codes", "i32", (len(values),))
    table["array_constant"].update(values=[str(i) for i in values], visible_counts=[3])
    lookup = ident + "-lookup"
    right = max(nodes[e["from"]["node"]]["layout"]["x"] + nodes[e["from"]["node"]]["layout"]["width"]
                for e in graph["edges"] if e["to"]["node"] == ident)
    others = [nodes[e["from"]["node"]]["layout"] for e in graph["edges"]
              if e["to"]["node"] == ident and e != edge]
    y = max(source["layout"]["y"], max(r["y"] + r["height"] for r in others) + 96)
    source["layout"]["y"] = y
    table["layout"] = bounds(right + 32, y - 60, 184, 44)
    graph["nodes"].extend([table, operation(lookup, "frog.studio.array.index", "array.index",
                           layout=bounds(right + 256, y - 12, 64, 40))])
    dx = max(0, right + 380 - op["layout"]["x"])
    for node in {ident, *(e["to"]["node"] for e in graph["edges"] if e["from"]["node"] == ident)}:
        nodes[node]["layout"]["x"] += dx
    graph["edges"].extend([
        {"id": lookup + "-table", "from": {"node": table["id"], "port": "value"},
         "to": {"node": lookup, "port": "array"}},
        {"id": lookup + "-result", "from": {"node": lookup, "port": "element"}, "to": edge["to"]}])
    rebind_matrix_input(edge, mapping, lookup, "index")
    mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"],
                                  "nodes": [table["id"], lookup]}


def adapt_statistics(document, op, mapping):
    """Keep the original enum control, its labels and its wire, up to a typed conversion."""
    graph = document["diagram"]
    ident = op["id"]
    key = op["palette_catalog_id"]
    nodes = {node["id"]: node for node in graph["nodes"]}
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    if key.startswith("math.statistics.hypothesis.") and key.rsplit(".", 1)[-1] in (
            "sign_test", "t_test", "z_test", "wilcoxon", "correlation_test"):
        signed_statistics_selector(document, op, mapping)
        nodes = {node["id"]: node for node in graph["nodes"]}
    if key in ("math.statistics.hypothesis.t_test", "math.statistics.hypothesis.z_test"):
        label = "t" if key.endswith(".t_test") else "z"
        targets = [nodes[e["to"]["node"]].get("widget") for e in graph["edges"]
                   if e["from"] == {"node": ident, "port": "test_info"}]
        require(len(targets) == 1 and targets[0] in widgets, "library_wiring",
                "The saved test info requires a verified indicator.", ident)
        fields = sorted(widgets[targets[0]]["props"].get("cluster.elements", []),
                        key=lambda field: field["logical_order"])
        expected = ["sample mean", "sample std", "sample se mean",
                    "sample " + label + " value", label + " value"]
        require([(f["field_id"], f["widget"]["valueType"]) for f in fields]
                == [(name, "f64") for name in expected], "library_connector",
                "Unverified field names or order in the NI test result.", ident)
        for f in fields:
            f["field_id"] = f["field_id"].replace(" ", "_")
        return
    spec = {
        "math.statistics.hypothesis.correlation_test": ("type", ["Pearson", "Spearman", "Kendall"]),
        "math.statistics.measures_of_mean": ("type", ["arithmetic", "geometric", "harmonic", "trimmed", "median"]),
        "math.statistics.skewness_kurtosis": ("weighting", ["Sample", "Population"]),
        "math.statistics.std_variance": ("weighting", ["Sample", "Population"]),
    }.get(key)
    if not spec:
        return
    adapt_ordinal(document, op, mapping, *spec)


def adapt_ordinal(document, op, mapping, port, choices):
    """Keep the live NI Enum, casting its ordinal to the numerical GS inlet."""
    graph, ident = document["diagram"], op["id"]
    key = op["palette_catalog_id"]
    nodes = {node["id"]: node for node in graph["nodes"]}
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    inputs = [e for e in graph["edges"] if e["to"]["node"] == ident]
    edges = [e for e in inputs if e["to"]["port"] == port]
    require(len(edges) == 1, "library_wiring", "Missing input selector.", ident)
    edge = edges[0]
    source = nodes[edge["from"]["node"]]
    selector = widgets.get(source.get("widget"), {})
    options = selector.get("props", {}).get("items", [])
    require(source.get("type", "").startswith("enum<") and selector.get("role") == "control"
            and [(o.get("numeric_value"), o.get("text")) for o in options] == list(enumerate(choices)),
            "library_connector", "Unverified input selector.", ident)
    right = max(nodes[e["from"]["node"]]["layout"]["x"] + nodes[e["from"]["node"]]["layout"]["width"]
                for e in inputs)
    dx = max(0, right + 96 - op["layout"]["x"])
    for node in {ident, *(e["to"]["node"] for e in graph["edges"] if e["from"]["node"] == ident)}:
        nodes[node]["layout"]["x"] += dx
    catalog = "numeric.conversion.to_u16"
    cast = ident + "-choice"
    graph["nodes"].append(operation(cast, "frog.studio." + catalog, catalog,
                                    layout=bounds(right + 24, source["layout"]["y"], 48, 30)))
    graph["edges"].append({"id": cast + "-result", "from": {"node": cast, "port": "result"}, "to": edge["to"]})
    rebind_matrix_input(edge, mapping, cast, "value")
    mapping.setdefault("math_adaptation", {"source": ident, "operation": key, "nodes": []})["nodes"].append(cast)


def adapt_givens(document, op, mapping):
    """Keep the original signed I32 at the BLAS port. GS Ring item IDs are unsigned."""
    graph, ident = document["diagram"], op["id"]
    generating = op["palette_catalog_id"].endswith(".drotmg")
    side, other, role = ("from", "to", "indicator") if generating else ("to", "from", "control")
    port = {"node": ident, "port": "rotation_matrix_flag"}
    edges = [e for e in graph["edges"] if e[side] == port]
    require(len(edges) == 1, "library_wiring", "Missing or ambiguous rotation flag.", ident)
    edge = edges[0]
    nodes = {n["id"]: n for n in graph["nodes"]}
    terminal = nodes[edge[other]["node"]]
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    ring = widgets.get(terminal.get("widget"), {})
    props = ring.get("props", {})
    items = props.get("items", [])
    codes = [-2, -1, 0, 1]
    selected = props.get("value.selected_index")
    require(ring.get("classId") == "frog.widgets.ring_" + role and ring.get("role") == role
            and ring.get("valueType") == "i32" and selected in range(len(codes))
            and [(o.get("label"), o.get("value"), o.get("enabled"), o.get("visible")) for o in items]
            == [(str(code), code, True, True) for code in codes]
            and props.get("value.selected_id") == items[selected]["id"]
            and props.get("value.selected_value") == ring["state"]["value.selected_value"] == codes[selected]
            and sum(e[other] == edge[other] for e in graph["edges"]) == 1,
            "library_connector", "Unverified signed rotation flag Ring.", ident)
    for i, item in enumerate(items):
        item["value"] = i
    props.update({"items.sequential_values": True, "value.selected_value": selected})
    ring["state"]["value.selected_value"] = selected
    # The selector occupies its own row, with the offset below its wire.
    row = terminal["layout"]
    column = op["layout"]
    if generating:
        row["y"] = min(n["layout"]["y"] for n in nodes.values() if n.get("widget"))
        for e in graph["edges"]:
            if e["from"]["node"] == ident and e != edge:
                nodes[e["to"]["node"]]["layout"]["y"] += 80
        x = column["x"] + column["width"] + 136
        row["x"] = x + 96
        kind, catalog = "frog.core.add", "numeric.add"
    else:
        op["type"] += ".labview"
        left = [nodes[e["from"]["node"]]["layout"] for e in graph["edges"] if e["to"]["node"] == ident]
        row["y"] = max(r["y"] + r["height"] for r in left) + 32
        x = max(r["x"] + r["width"] for r in left) + 44
        dx = max(0, x + 108 - column["x"])
        for node in {ident, *(e["to"]["node"] for e in graph["edges"] if e["from"]["node"] == ident)}:
            nodes[node]["layout"]["x"] += dx
        kind, catalog = "frog.core.sub", "numeric.subtract"
    y = row["y"] + row["height"] // 2
    uid = ident + "-flag"
    literal = convert_constant(uid + "-offset", "i32", 2, x - 96, y + 32)
    graph["nodes"].extend([literal, operation(uid, kind, catalog, layout=bounds(x, y - 32, 48, 48))])
    graph["edges"].append({"id": uid + "-offset-wire", "from": {"node": literal["id"], "port": "value"},
                           "to": {"node": uid, "port": "b"}})
    if generating:
        ends = [p for p in mapping["endpoints"].values() if p["node"] == ident and p["port"] == port["port"]]
        require(len(ends) == 1, "library_wiring", "Ambiguous rotation output.", ident)
        edge["from"] = {"node": uid, "port": "result"}
        ends[0].update(edge["from"])
        graph["edges"].append({"id": uid + "-code", "from": port, "to": {"node": uid, "port": "a"}})
    else:
        rebind_matrix_input(edge, mapping, uid, "a")
        graph["edges"].append({"id": uid + "-code", "from": {"node": uid, "port": "result"}, "to": port})
    mapping["math_adaptation"] = {"source": ident, "operation": op["palette_catalog_id"],
                                  "nodes": [uid, literal["id"]], "ring_codes": codes}


def separate_fitting_widgets(document):
    """Keep authored locations unless a GS body or label would cover a previous control."""
    placed = []
    def order(w):
        # The PDE object is a large composite. Keep the editable axes and error fields accessible first.
        return (w.get("valueType","").startswith('cluster<"schema_') and
                '"equation_defined":' in w["valueType"], w["bounds"]["y"], w["bounds"]["x"])
    for w in sorted(document["frontPanel"]["widgets"], key=order):
        box = w["bounds"]
        x, y = box["x"], box["y"]
        width = max(box["width"], 9 * len(w.get("label", "")))
        for left, top, right, bottom in sorted(placed, key=lambda a: a[3]):
            if x < right + 10 and x + width + 10 > left and y - 25 < bottom + 8 and y + box["height"] + 8 > top:
                y = bottom + 33
        box["y"] = y
        placed.append((x, y - 25, x + width, y + box["height"]))


def adapt_fitting_records(document, op):
    """Align the verified NI field identities with GS. Retain display names and values."""
    expected = {
        "math.fitting.exponential_fit": {'parameter_bounds': ('amp min', 'amp max', 'damping min', 'damping max', 'offset min', 'offset max')},
        "math.fitting.gaussian_fit_coefficients": {'initial_guess': ('initial amplitude', 'initial center', 'initial standard deviation')},
        "math.fitting.gaussian_peak_fit": {'initial_guess': ('initial amplitude', 'initial center', 'initial standard deviation', 'offset'), 'parameter_bounds': ('amp min', 'amp max', 'center min', 'center max', 'deviation min', 'deviation max', 'offset min', 'offset max')},
        "math.fitting.linear_fit": {'parameter_bounds': ('slope min', 'slope max', 'intercept min', 'intercept max')},
        "math.fitting.logarithm_fit": {'parameter_bounds': ('amp min', 'amp max', 'scale min', 'scale max')},
        "math.fitting.power_fit": {'parameter_bounds': ('amp min', 'amp max', 'power min', 'power max', 'offset min', 'offset max')},
    }.get(op["palette_catalog_id"], {})
    if not expected:
        return
    graph, ident = document["diagram"], op["id"]
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    terminals = {n["id"]: n.get("widget") for n in graph["nodes"]}
    for role, labels in expected.items():
        match = [e["from"]["node"] for e in graph["edges"] if e["to"] == {"node": ident, "port": role}]
        require(len(match) == 1 and terminals.get(match[0]) in widgets,
                "library_wiring", "Missing fitting input record.", ident)
        widget = widgets[terminals[match[0]]]
        fields = sorted(widget["props"].get("cluster.elements", []), key=lambda f: f["logical_order"])
        require(widget["role"] == "control" and
                [(f["logical_order"], f["field_id"], f["widget"]["valueType"]) for f in fields]
                == [(i, label, "f64") for i, label in enumerate(labels)],
                "library_connector", "Unverified field names, order or types in the fitting record.", ident)
        for f in fields:
            f["field_id"] = f["field_id"].removeprefix("initial ").replace(" ", "_")


def adapt_math_convention(document, mapping):
    """Translate NI conventions that differ from the native GS definition."""
    graph = document["diagram"]
    op, = (n for n in graph["nodes"] if n["kind"] != "widget_value")
    if op.get("statistics_variant", "").startswith("labview_"):
        adapt_statistics(document, op, mapping)
        return
    if "statistics_variant" in op:
        adapt_distribution(graph, op, mapping)
        return
    key = op["palette_catalog_id"]
    if key in ('math.fitting.exponential_fit', 'math.fitting.gaussian_fit_coefficients', 'math.fitting.gaussian_peak_fit', 'math.fitting.general_linear_fit', 'math.fitting.linear_fit', 'math.fitting.logarithm_fit', 'math.fitting.power_fit'):
        separate_fitting_widgets(document)
    if key in ("math.fitting.nonlinear_curve_fit", "math.fitting.nonlinear_curve_fit_intervals",
               "math.fitting.constrained_nonlinear_curve_fit") and op.get("fitting_variant", "").startswith("labview_"):
        separate_fitting_widgets(document)
        graph, ident = document["diagram"], op["id"]
        widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
        terminals = {n["id"]: n.get("widget") for n in graph["nodes"]}
        records = {}
        if key != "math.fitting.nonlinear_curve_fit_intervals":
            records["termination"] = ("max iteration", "tolerance")
        if op["fitting_variant"] == "labview_formula":
            records["model_description"] = ("model", "Parameters", "x")
        if key == "math.fitting.constrained_nonlinear_curve_fit":
            records["parameter_bounds"] = ("parameter minimum", "parameter maximum")
        for role, expected in records.items():
            sources = [e["from"]["node"] for e in graph["edges"] if e["to"] == {"node": ident, "port": role}]
            require(len(sources) == 1 and terminals.get(sources[0]) in widgets,
                    "library_wiring", "Missing nonlinear fitting input record.", ident)
            widget = widgets[terminals[sources[0]]]
            fields = sorted(widget["props"].get("cluster.elements", []), key=lambda f: f["logical_order"])
            require(widget["role"] == "control" and [(i, f) for i, f in enumerate(expected)] ==
                    [(f["logical_order"], f["field_id"]) for f in fields],
                    "library_connector", "Unverified nonlinear fitting fields.", ident)
            for field in fields:
                field["field_id"] = field["field_id"].lower().replace(" ", "_")
        return
    if key.startswith("math.optimization.") and op.get("labview_optimization") is True:
        separate_fitting_widgets(document)
        return
    if key.startswith("math.pde.") and op.get("labview_pde") is True:
        separate_fitting_widgets(document)
        return
    if key.startswith(("math.ode.", "math.dae.")) and op.get("labview_ode") is True:
        separate_fitting_widgets(document)
        return
    if key == "math.fitting.general_linear_fit":
        adapt_ordinal(document, op, mapping, "covariance_selector",
                      ["do not compute Covariance", " compute Covariance"])
        return
    if key.startswith("math.fitting."):
        adapt_fitting_records(document, op)
        return
    if key in ("math.linear_algebra.blas.drotm", "math.linear_algebra.blas.drotmg"):
        adapt_givens(document, op, mapping)
        return
    if key == "math.calculus.quadrature" and op.get("calculus_variant") in (
            "labview_formula_2d", "labview_formula_3d", "labview_function_2d", "labview_function_3d"):
        # Field identities are part of the GS contract. Keep the original display names.
        axes = "xy" if op["calculus_variant"].endswith("_2d") else "xyz"
        widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
        terminals = {n["id"]: n.get("widget") for n in graph["nodes"]}
        for side in ("upper", "lower"):
            inputs = [terminals[e["from"]["node"]] for e in graph["edges"]
                      if e["to"] == {"node": op["id"], "port": side + "_limits"}]
            require(len(inputs) == 1 and inputs[0] in widgets, "library_connector",
                    "The quadrature limits require one verified record per side.", op["id"])
            fields = sorted(widgets[inputs[0]]["props"].get("cluster.elements", []), key=lambda f: f["logical_order"])
            expected = [(axis + " " + side + " limit", "f64") for axis in axes]
            require([(f["field_id"], f["widget"]["valueType"]) for f in fields] == expected, "library_connector",
                    "Quadrature limits do not match the NI dimension and field order.", op["id"])
            for f in fields:
                f["field_id"] = f["field_id"].replace(" ", "_")
        return
    if key in ("math.discrete.check_prime", "math.discrete.prime_factor", "math.discrete.lcm"):
        adapt_discrete(document, op, mapping)
        return
    if key.startswith("math.interpolation."):
        adapt_interpolation(document, op, mapping)
        return
    if key.startswith("math.polynomial."):
        adapt_polynomial(document, op, mapping)
        return
    if key == "array.matrix.transpose":
        adapt_matrix_transpose(graph, op, mapping)
        return
    if key == "math.linear_algebra.test_matrix_type":
        adapt_matrix_test(document, op, mapping)
        return
    if key in ("math.linear_algebra.determinant", "math.linear_algebra.inverse_matrix",
               "math.linear_algebra.solve_linear_equations"):
        adapt_matrix_selector(document, op, mapping)
        return
    stirling = key == "math.gamma.stirling_leading"
    if not stirling and key != "math.special.exponential_integrals.dilogarithm":
        return
    from import_labview_profile import convert_constant
    ident = op["id"]
    nodes = {n["id"]: n for n in graph["nodes"]}
    incoming = [e for e in graph["edges"] if e["to"] == {"node": ident, "port": "x"}]
    outgoing = [e for e in graph["edges"] if e["from"]["node"] == ident]
    require(len(incoming) == 1 and outgoing and len(incoming) + len(outgoing) == len(graph["edges"]),
            "library_wiring", "Expected one real NI input and its result wires.", ident)
    control = incoming[0]["from"]["node"]
    original_port = "value" if stirling else "result"
    require(all(e["from"]["port"] == original_port for e in outgoing), "library_wiring",
            "The original scalar output must remain unique.", ident)
    extra = {}

    def add(suffix, catalog, x, y, kind=None):
        id_ = ident + "-" + suffix
        extra[id_] = catalog
        graph["nodes"].append(operation(id_, kind or "frog.studio." + catalog, catalog,
                                        layout=bounds(x, y, 48, 48)))
        return id_

    def link(source, target, port, result="result"):
        graph["edges"].append({"id": target + "-from-" + port,
                               "from": {"node": source, "port": result}, "to": {"node": target, "port": port}})

    # NI rejects negative x, whereas the GS scalar functions first take abs(x).
    # On the negative branch sqrt(x) carries that real-domain NaN, including
    # negative infinity. No invalid literal or host-dependent NaN is serialized.
    nodes[control]["layout"].update(x=64, y=210)
    op["layout"] = bounds(236, 201, 48, 48)
    negative = add("negative", "comparison.less_zero", 236, 84)
    outside = add("outside", "numeric.square_root", 236, 16, "frog.math.sqrt")
    link(control, negative, "x", "value")
    link(control, outside, "in", "value")
    if stirling:
        # NI multiplies the leading Stirling approximation by a degree-five
        # correction in 1/x. GS Evaluate Polynomial takes increasing powers.
        correction = ("1", "0.0833333333333482257126", "0.00347222221605458667310",
                      "-0.00268132617805781232825", "-0.000229549961613378126380",
                      "0.000787311395793093628397")
        series = empty_array_constant(ident + "-coefficients", "f64", (len(correction),))
        series["array_constant"].update(values=list(correction), cell_size={"width": 168, "height": 27})
        series["layout"] = bounds(100, 308, 236, 42)
        graph["nodes"].append(series)
        inverse = add("inverse", "numeric.reciprocal", 236, 400, "frog.math.reciprocal")
        polynomial = add("correction", "math.polynomial.evaluate", 390, 320)
        calculation = add("corrected", "numeric.multiply", 512, 213, "frog.core.mul")
        link(control, inverse, "in", "value")
        link(series["id"], polynomial, "p", "value")
        link(inverse, polynomial, "x")
        link(ident, calculation, "a", original_port)
        link(polynomial, calculation, "b")
        # The series is singular at zero. NI defines the result there as +Inf.
        zero = add("zero", "comparison.equal_zero", 236, 142)
        infinity = convert_constant(ident + "-pole", "f64", "Infinity", 504, 116)
        graph["nodes"].append(infinity)
        pole = add("pole", "structures.select", 632, 148)
        link(control, zero, "x", "value")
        link(infinity["id"], pole, "true", "value")
        link(zero, pole, "select")
        link(calculation, pole, "false")
        calculation = pole
    else:
        # Subtraction retains the sign of NI's +0 at x=1.
        zero = convert_constant(ident + "-zero", "f64", 0.0, 222, 150)
        graph["nodes"].append(zero)
        calculation = add("sign", "numeric.subtract", 368, 189, "frog.core.sub")
        link(zero["id"], calculation, "a", "value")
        link(ident, calculation, "b")
    right = 776 if stirling else 520
    result = add("domain", "structures.select", right, 84)
    link(outside, result, "true")
    link(negative, result, "select")
    link(calculation, result, "false")
    for i,edge in enumerate(outgoing):
        edge["from"] = {"node": result, "port": "result"}
        nodes[edge["to"]["node"]]["layout"].update(x=right+144, y=93+i*88)
    for endpoint in mapping["endpoints"].values():
        if endpoint["node"] == ident and endpoint["port"] == original_port:
            endpoint.update(node=result, port="result")
    mapping["math_adaptation"] = {"source": ident, "operation": key, "nodes": extra, "output": result}


def real_vector_expression(document, mapping, graph, vi):
    """Only total, acyclic DBL expressions. Preserve the decoded ports and all fan-outs."""
    if (len(mapping["diagrams"]) != 1 or mapping["notes"] or mapping["reader_issues"]
            or mapping["detached_regions"] or set(graph.signals) != set(mapping["signals"])
            or set(graph.terminals) != set(mapping["endpoints"])):
        return None
    ops = [n for n in graph.nodes.values() if n.kind != "sRN"]
    if (not 3 <= len(ops) < 64 or len(ops) + 1 != len(graph.nodes)
            or {n.kind for n in ops} != {"prim", "aBuild"}
            or not any(primitive_identity(n) == (1211, 46) for n in ops if n.kind == "prim")):
        return None
    model = document["diagram"]
    nodes = {n["id"]: n for n in model["nodes"]}
    links = {e["id"]: e for e in model["edges"]}
    if len(links) != len(model["edges"]) or len(nodes) != len(model["nodes"]):
        return None
    types = BindingTypes(vi)
    endpoints = mapping["endpoints"]
    terms = graph.terminals
    signatures = {}
    visited = set()
    for uid, term in terms.items():
        binding = graph.bindings.get(term.binding)
        origin = endpoints[uid]
        if (binding is None or term.owner not in graph.nodes or uid not in graph.nodes[term.owner].terminals
                or origin.get("binding") != term.binding or origin.get("node") not in nodes):
            return None
        signatures[uid] = types(binding)
        if signatures[uid] not in ("f64", "array<f64>"):
            return None
        visited.add(origin["node"])
    if visited != set(nodes):
        return None
    kinds = {(1051, 104): "numeric.subtract", (1052, 105): "numeric.multiply",
             (1053, 106): "numeric.divide", (23059, 517): "numeric.square",
             (1054, 37): "numeric.absolute_value", (1211, 46): "math.exponential.exponential"}
    scaled = False
    for n in graph.nodes.values():
        if n.kind == "sRN":
            for uid in n.terminals:
                binding = graph.bindings[terms[uid].binding]
                obj = nodes[endpoints[uid]["node"]]
                if binding.kind == "fPDCO":
                    if (obj["kind"] != "widget_value" or terms[uid].kind != "fPTerm"
                            or signatures[uid] != "f64" and terms[uid].direction != "sink"):
                        return None
                elif (binding.kind != "bDConstDCO" or signatures[uid] != "f64"
                      or obj["type"] != "frog.studio.numeric.numeric_constant"):
                    return None
            continue
        obj = nodes.get(f"lv-node-{n.uid}", {})
        if any(endpoints[u]["node"] != obj.get("id") for u in n.terminals):
            return None
        slots = {endpoints[u]["port"]: signatures[u] for u in n.terminals}
        if len(slots) != len(n.terminals):
            return None
        if n.kind == "aBuild":
            if (n.flags or obj.get("palette_catalog_id") != "array.build" or obj.get("build_array_inputs") != 2
                    or obj.get("build_array_concatenate") is not False
                    or slots != {"result": "array<f64>", "array_a": "f64", "array_b": "f64"}):
                return None
            continue
        key = primitive_identity(n)
        if key not in kinds or obj.get("palette_catalog_id") != kinds[key]:
            return None
        if key == (1052, 105) and n.flags == 0x30000:
            if slots != {"result": "array<f64>", "a": "array<f64>", "b": "f64"}:
                return None
            scaled = True
        elif (set(slots.values()) != {"f64"}
              or (n.flags or 0) != (0x10000 if key in ((1051, 104), (1052, 105), (1053, 106)) else 0)):
            return None
    if not scaled:
        return None
    used = set()
    connected = set()
    for uid, sig in graph.signals.items():
        record = mapping["signals"][uid]
        if (sig.state not in (1, 33) or not sig.targets or sig.source not in terms
                or sig.endpoints != (sig.source,) + sig.targets or record.get("source") != sig.source
                or record.get("targets") != sig.targets or len(record["edges"]) != len(sig.targets)
                or terms[sig.source].direction != "source" or connected.intersection(sig.endpoints)):
            return None
        for target, edge in zip(sig.targets, record["edges"]):
            if (edge in used or edge not in links or target not in terms or terms[target].direction != "sink"
                    or signatures[sig.source] != signatures[target]):
                return None
            for key, port in (("from", sig.source), ("to", target)):
                if links[edge][key] != {k: endpoints[port][k] for k in ("node", "port")}:
                    return None
            used.add(edge)
        connected.update(sig.endpoints)
    if used != set(links) or connected != set(terms) or not _field_layout(model["nodes"], model["edges"]):
        return None
    return "labview-real-vector-expression-v1"


def flat_native_operation_profile(document, mapping):
    """Qualify a single verified operation only when every saved signal is accounted for."""
    if len(mapping["diagrams"]) != 1 or mapping["notes"] or mapping["reader_issues"] or mapping["detached_regions"]:
        return None
    diagram = document["diagram"]
    operations = [node for node in diagram["nodes"] if node["kind"] != "widget_value"]
    profiles = {"error.retain_first": "labview-scalar-error-merge-v1",
                "numeric.conversion.coerce_to_type": "labview-numeric-coerce-to-type-v1",
                "numeric.conversion.to_ext": "labview-extended-real-v1",
                "numeric.conversion.to_cxt": "labview-extended-complex-v1",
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
    if len(operations) == len(mapping["source_nodes"]) == 1:
        saved, = mapping["source_nodes"].values()
        op, = operations
        cfg = op.get("studio_application_control", {})
        if (saved["class"] == "invokeNode" and saved["node"] == op["id"]
                and op.get("palette_catalog_id") == "application_control.invoke_node"
                and cfg.get("expected_class") == "frog.application"
                and cfg.get("method_id") == "application.restart" and cfg["target"]["kind"] == "unbound"
                and "labview_resource_error_call_chain" in op
                and {p["port"] for p in mapping["endpoints"].values() if p["node"] == op["id"]}
                    == {"reference_in", "reference_out", "error_in", "error_out"}):
            profile = "labview-application-restart-v1"
    if (len(operations) == len(mapping["source_nodes"]) == 1
            and operations[0].get("palette_catalog_id") in MATH_OPERATIONS):
        source, = mapping["source_nodes"].values()
        if source["class"] in ("iUse", "polyIUse") and source["node"] == operations[0]["id"]:
            profile = "labview-native-math-library-v1"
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
        if source["class"] == "prim" and len(operations) == 2:
            models = [n for n in operations if n["type"] == "frog.studio.numeric.numeric_constant"
                      and n.get("value_type") == "fxp"]
            if (len(models) == 1 and any(n["id"] == source["node"]
                    and n.get("palette_catalog_id") == "numeric.fixed_point.cast_from_i8" for n in operations)
                    and any(e["from"] == {"node": models[0]["id"], "port": "value"}
                            and e["to"] == {"node": source["node"], "port": "model"} for e in diagram["edges"])):
                profile = "labview-fixed-point-v1"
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
        if source["class"] in ("polyIUse", "iUse") and any(n["id"] == source["node"] and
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


def registered_user_event_profile(document, mapping, graph, vi):
    """Boolean event factory. Match the actual Case, its writers and the public connector."""
    if (len(graph.selections) != 1 or len(graph.diagrams) != 3 or mapping["reader_issues"]
            or mapping["detached_regions"] or vi.getFileVersion().get("major") != 20
            or mapping["presentation"]["connector"].get("status") != "verified"):
        return None
    owner = next(iter(graph.selections))
    source = graph.nodes[owner]
    if source.diagram != graph.root or source.kind != "select" or len(source.regions) != 2:
        return None
    model = document["diagram"]
    cases = [n for n in model["nodes"] if n.get("structure_type") == "case"]
    if len(cases) != 1 or len(model["nodes"]) != 5:
        return None
    case = cases[0]
    cid = case["id"]
    if (case["structure_terminals"].get("selector", {}).get("type") != _ERROR
            or case["boundary"]["inputs"] or len(case["regions"]) != 2):
        return None
    views = {graph.root: model}
    arms = {}
    for region, saved in zip(case["regions"], source.regions):
        if region["id"] != f"lv-region-{saved}" or region.get("default"):
            return None
        for match in ("false", "true"):
            if region.get("matches") == [{"kind": "error_status", "value": match}]:
                arms[match] = views[saved] = region["diagram"]
    if len(arms) != 2 or arms["true"]["nodes"]:
        return None
    clean = arms["false"]
    ops = {n["type"]: n for n in clean["nodes"]}
    create = ops.get("frog.studio.dialog.events.create_user_event")
    register = ops.get("frog.studio.dialog.events.register_for_events")
    literal = ops.get("frog.studio.boolean.false_constant")
    if (len(clean["nodes"]) != 3 or not create or not register or not literal
            or literal.get("value_type") != "bool" or literal.get("text") != "false"
            or register.get("studio_event_registration_rows") != [{"id": "source_1", "event_kind": "user_event"}]):
        return None
    if {n["node"] for n in mapping["source_nodes"].values()} != {cid, create["id"], register["id"]}:
        return None

    # A defaulted reference is the typed null. The error tunnel has a real
    # writer in both arms. Never infer defaulting from an absent wire alone.
    expected = {_ERROR, BOOL_USER_EVENT, BOOL_USER_REGISTRATION}
    outputs = case["boundary"]["outputs"]
    placements = {t["id"]: t for t in case["structure_tunnels"]}
    if (len(outputs) != 3 or {p["type"] for p in outputs} != expected
            or len(placements) != 3 or len(case["structure_tunnels"]) != 3):
        return None
    notes = []
    tunnels = {}
    for out in outputs:
        kind, key = out["type"], out["id"]
        default = kind != _ERROR
        place = placements.get(key)
        if (not place or not place["output_from_structure"] or place["value_type"] != kind
                or out.get("use_default_if_unwired", False) is not default
                or place.get("use_default_if_unwired", False) is not default):
            return None
        saved = [b for b in graph.bindings.values() if b.owner == owner and b.kind == "selTun"
                 and key == f"lv-tunnel-{b.uid}"]
        if len(saved) != 1 or saved[0].flags != (0x300801 if default else 0x801):
            return None
        if default:
            notes.append(("unwired_boundary_role", owner, saved[0].uid))
        tunnels[kind] = "tunnel:" + key
    if Counter(notes) != Counter((n.get("code"), n.get("node_uid"), n.get("binding_uid")) for n in mapping["notes"]):
        return None

    widgets = document["frontPanel"]["widgets"]
    terminals = {n["widget"]: n for n in model["nodes"] if n["kind"] == "widget_value"}
    interface = document["interface"]
    if len(widgets) != 4 or len(terminals) != 4 or len(interface["inputs"]) != 1 or len(interface["outputs"]) != 3:
        return None
    public = {(role, p["type"]): p["id"] for role, ports in (("indicator", "outputs"), ("control", "inputs"))
              for p in interface[ports]}
    if set(public) != {("control", _ERROR)} | {("indicator", x) for x in expected}:
        return None
    external = set()
    for widget in widgets:
        term = terminals.get(widget["id"])
        role, dtype = widget["role"], widget["valueType"]
        side = "public_input_id" if role == "control" else "public_output_id"
        if (not term or term["type"] != dtype or (role, dtype) not in public
                or widget["binding"].get(side) != public[role, dtype]):
            return None
        if role == "control":
            external.add((term["id"], "value", cid, "selector"))
        else:
            if dtype != _ERROR and widget.get("studio_application_control", {}).get("target", {}).get("kind") != "unbound":
                return None
            external.add((cid, tunnels[dtype] + ":output", term["id"], "value"))
    def connects(diagram, links):
        return len(diagram["edges"]) == len(links) and {
            (e["from"]["node"], e["from"]["port"], e["to"]["node"], e["to"]["port"])
            for e in diagram["edges"]} == links
    cr, reg = create["id"], register["id"]
    error = tunnels[_ERROR] + ":input"
    if (len(external) != 4 or not connects(model, external)
            or not connects(arms["true"], {(cid, "selected_case", cid, error)})
            or not connects(clean, {
                (cid, "selected_case", cr, "error_in"), (literal["id"], "value", cr, "data_type"),
                (cr, "error_out", reg, "error_in"), (cr, "user_event", reg, "source:source_1"),
                (cr, "user_event", cid, tunnels[BOOL_USER_EVENT] + ":input"),
                (reg, "registration_out", cid, tunnels[BOOL_USER_REGISTRATION] + ":input"),
                (reg, "error_out", cid, error)})):
        return None
    # Preserve the source and each sink of the fan-out, including region identity.
    pins = mapping["endpoints"]
    for uid, view in views.items():
        edges = {e["id"]: e for e in view["edges"]}
        for signal in graph.signals.values():
            if signal.diagram != uid:
                continue
            for sink in signal.targets:
                edge = edges.pop(f"lv-wire-{signal.uid}-{sink}", None)
                if not edge:
                    return None
                for port, face in ((signal.source, "from"), (sink, "to")):
                    if port not in pins or any(pins[port][k] != edge[face][k] for k in ("node", "port")):
                        return None
        if edges:
            return None
    return "labview-boolean-event-factory-v1"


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
