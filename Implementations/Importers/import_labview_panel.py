# SPDX-License-Identifier: Apache-2.0
"""Build native panel widgets from saved DCO identities, data types and defaults."""

from copy import deepcopy
from functools import cache
from itertools import product
import json
import math
from pathlib import Path

from pylabview.LVdatafill import DataFillArray, DataFillFixedPoint, DataFillLVVariant, DataFillMeasureData, DataFillPath, DataFillSimpleRefnum
from pylabview.LVdatatype import MEASURE_DATA_FLAVOR
from import_labview_interfaces import EmptyMapDefault, F64_WAVEFORM_TYPE, fixed_point_format, physical_unit

from import_labview_heap_graph import (
    HeapTypes, Widget, data_value, flags, graph_axes, implicit_value, inline_panel_default, members, optional_number,
    panel_defaults, rect, waveform_display,
)
from import_labview_profile import (
    ProfileRefusal, bounds, field, heap_root, identity, kind, number, require,
)
from import_labview_structured import declaration


ERROR_CLUSTER_TYPE = 'cluster<"status":bool,"code":i32,"source":string>'


def _saved_path_props(stored, encoding, location):
    props = {"text.value": "", "label.visible": True}
    if stored is None:
        return props
    require(isinstance(stored, DataFillPath) and stored.value.ident == b"PTH0" and not stored.value.canZeroFill,
            "panel_path", "An unknown saved Path encoding needs explicit translation.", location)
    path = stored.value
    if path.tpval == 2 and not path.content:
        return {"path.not_a_path": True, "label.visible": True}
    require(path.tpval == 0, "panel_path", "The saved Path is not a verified absolute Windows path.", location)
    if not path.content:
        return props
    drive, *parts = path.content
    require(len(drive) == 1 and drive in b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz" and
            all(part and not any(mark in part for mark in (b"\x00", b"/", b"\\", b":")) for part in parts),
            "panel_path", "The saved Path has an unverified Windows volume or component.", location)
    try:
        props["text.value"] = drive.decode("ascii") + ":\\" + "\\".join(part.decode(encoding) for part in parts)
    except UnicodeError as error:
        raise ProfileRefusal("panel_path", "The saved Path has an undecodable component.", location) from error
    return props


@cache
def _error_prototypes():
    prototypes = json.loads(Path(__file__).with_name("Import-WidgetPrototypes.json").read_bytes())
    return {role: prototypes["error_" + role] for role in ("control", "indicator")}


def _error_widget(uid, name, box, role, elements):
    widget = deepcopy(_error_prototypes()[role])
    widget.update(id=f"lv-widget-{uid}", label=name, valueType=ERROR_CLUSTER_TYPE)
    widget["bounds"].update(x=box[0], y=box[1])
    widget["props"]["label.visible"] = True
    for template, element in zip(widget["props"]["cluster.elements"], elements, strict=True):
        child, source = template["widget"], element["widget"]
        child.update(id=source["id"], label=source["label"])
        child["props"].update(source["props"])
        if "state" in source:
            child["state"] = source["state"]
    return widget


def label(body, location, encoding):
    parts = members(body, "partsList", location, optional=True)
    labels = [part for part in parts if kind(part) == "label" and number(part, "partID", location) == 16]
    if not labels:
        return ""
    require(len(labels) == 1, "panel_label", "Multiple saved labels refer to one widget.", location)
    record = field(labels[0], "textRec", location)
    return field(record, "text", location).content.decode(encoding)


def native_bounds(raw):
    left, top, right, bottom = raw
    return bounds(left, top, max(1, right - left), max(1, bottom - top))


def saved_f64_waveform_fields(stored, types, location):
    require(isinstance(stored, DataFillMeasureData) and stored.tdSubType == MEASURE_DATA_FLAVOR.Float64Waveform
            and len(stored.value) == 1
            and len(stored.value[0].value) == 5,
            "panel_waveform", "The saved DBL Waveform has no complete value.", location)
    t0, dt, samples, error, attributes = stored.value[0].value
    require(isinstance(t0.value, bytes) and len(t0.value) == 16 and
            isinstance(samples, DataFillArray) and samples.dimensions == [len(samples.value)],
            "panel_waveform", "The saved Waveform has an invalid timestamp or sample dimension.", location)
    require([item.value for item in error.value] == [0, 0, b""] and
            isinstance(attributes, DataFillLVVariant) and not attributes.value.attrs and
            all(item.tdType.name == "Void" for item in attributes.value.datafill),
            "panel_waveform", "The saved Waveform has error or attribute data requiring explicit translation.", location)
    ticks = int.from_bytes(t0.value, "big", signed=True)
    tick_rate = 1 << 64
    timestamp = ticks / tick_rate
    numerator, denominator = timestamp.as_integer_ratio()
    require(numerator * tick_rate == ticks * denominator, "panel_waveform",
            "The saved Timestamp cannot be preserved exactly by the editor's seconds representation.", location)
    return (timestamp, data_value(dt, "f64", types, location),
            [data_value(sample, "f64", types, location) for sample in samples.value])


def _waveform_widget(uid, name, box, role, values):
    elements = []
    for index, (field_id, dtype, value, height) in enumerate(zip(
            ("t0", "dt", "Y"), ("timestamp", "f64", "array:f64"), values, (34, 34, 54), strict=True)):
        child = declaration(uid, Widget(uid, field_id, dtype, role, (0, 0, 160, height), value))
        child["id"] += "-" + field_id
        child["bounds"] = bounds(8, 24 + index * 36, 166, height)
        if field_id == "t0":
            child["props"].update({"representation.kind": "timestamp", "data_type.named_numeric_size": "Timestamp"})
        elements.append({"field_id": field_id, "technical_name": field_id, "logical_order": index, "widget": child})
    placement = native_bounds(box)
    placement.update(width=max(placement["width"], 184), height=max(placement["height"], 158))
    return {"id": f"lv-widget-{uid}", "classId": f"frog.widgets.cluster_{role}", "role": role,
            "label": name, "bounds": placement, "valueType": F64_WAVEFORM_TYPE,
            "props": {"cluster.elements": elements, "cluster.auto_sizing": "none", "label.visible": True}}


def unbound_reference(source, encoding):
    children = source.value_children()
    schema = resource_payload(children[0], encoding) if children else {
        "canonical": "unknown", "choice_kind": "none", "choices": [], "field_names": [], "children": []}
    if source.reference_class() == "connectivity.document.strict":
        # The callable contract has structural field IDs only. Its role IDs
        # are not user-provided display labels on the data or error records.
        schema["field_names"] = []
        schema["children"][-1]["field_names"] = []
        if source.detail[0] == "strict_fit":
            # The NI model selector is also a structural record, not a UI cluster.
            schema["children"][3]["field_names"] = []
        if source.detail[0] == "strict_differential":
            schema["children"][-1]["field_names"] = []
        if source.detail[0] in ("strict_ucno","strict_cno"):
            schema["children"][2]["field_names"] = []
    return {"profile": "frog.studio.application_control@1", "kind": "reference",
            "expected_class": source.reference_class(), "method_id": "", "properties": [], "parameters": [],
            "target": {"kind": "unbound", "owner_document": "", "widget_id": ""},
            "value_schema": schema}


def resource_payload(schema, encoding, definition=()):
    """The public ApplicationControl codec stores both the spelling and its child schemas."""
    if schema.family == "TypeDef" and not schema.service_class:
        return resource_payload(schema.children[0], encoding, schema.definition)
    enums = {}
    spelling = schema.native_type(encoding, enums, definition)
    if spelling is None:
        return None
    children = [resource_payload(child, encoding) for child in schema.value_children()]
    fields = [(child.field_label() or b"").decode(encoding) for child in schema.children] if schema.family == "Cluster" else []
    record = {"canonical": spelling, "choice_kind": "none", "choices": [], "field_names": fields, "children": children}
    if spelling in enums:
        _, scalar, labels = enums[spelling]
        record.update(choice_kind="enum", choices=[{"id": f"lv-ordinal-{i}", "label": label, "value": i,
                      "disabled": False, "visible": True} for i, label in enumerate(labels)],
                      children=[{"canonical": scalar, "choice_kind": "none", "choices": [], "field_names": [], "children": []}])
    return record


def variant_storage(stored, types, encoding, location):
    require(isinstance(stored, DataFillLVVariant) and not stored.value.attrs and
            len(stored.value.datafill) <= 1, "panel_default",
            "This saved Variant has attributes or an unsupported payload envelope.", location)
    if not stored.value.datafill or stored.value.datafill[0].tdType.name == "Void":
        return {"empty": True}
    payload, = stored.value.datafill

    def project(data, source, schema):
        require(schema is not None and source.family == data.tdType.name, "panel_default",
                "The saved Variant payload and its type descriptor disagree.", location)
        if source.family == "Array":
            child, = source.children
            child_schema, = schema["children"]
            shape = list(data.dimensions)
            require(len(shape) == len(source.detail) and math.prod(shape) == len(data.value),
                    "panel_default", "The saved Variant array has inconsistent dimensions.", location)
            return {"shape": shape, "elements": [project(item, child, child_schema) for item in data.value]}
        if source.family == "Cluster":
            ids = source.cluster_ids(encoding)
            require(ids is not None and len(ids) == len(data.value), "panel_default",
                    "The saved Variant cluster has no exact field mapping.", location)
            return {key: project(item, child, child_schema) for key, item, child, child_schema in
                    zip(ids, data.value, source.children, schema["children"], strict=True)}
        require(schema["canonical"] in ("bool", "string", "i8", "i16", "i32", "i64", "u8", "u16",
                                       "u32", "u64", "f32", "f64"), "panel_default",
                "The saved Variant payload type has no exact Source value projection.", location)
        return data_value(data, schema["canonical"], types, location)

    descriptor = types.describe(payload.td, location)
    require(not descriptor.field_label(), "panel_default",
            "The saved Variant has a root type label absent from the Source envelope.", location)
    schema = resource_payload(descriptor, encoding)
    return {"value_schema": schema, "value": project(payload, descriptor, schema), "attributes": {}}


def enum_widget(uid, name, box, role, schema, stored, encoding, location):
    choices = {}
    dtype = schema.native_type(encoding, choices)
    if dtype not in choices:
        return None
    concrete = schema
    while concrete.family == "TypeDef":
        if stored is not None:
            require(stored.tdType.name == "TypeDef" and len(stored.value) == 1,
                    "panel_default", "Malformed stored Enum typedef value.", location)
            stored = stored.value[0]
        concrete = concrete.children[0]
    require(stored is None or (stored.tdType.name == concrete.family and type(stored.value) is int),
            "panel_default", "The Enum default has no verified ordinal.", location)
    require(all(row[1:] == (None, None) for row in concrete.detail),
            "panel_enum", "The Enum items do not have verified sequential values.", location)
    domain, scalar, labels = choices[dtype]
    selected = 0 if stored is None else stored.value
    require(0 <= selected < len(labels), "panel_enum", "The selected Enum ordinal is outside its source domain.", location)
    items = [{"id": f"lv-ordinal-{i}", "text": label, "numeric_value": i, "enabled": True, "visible": True}
             for i, label in enumerate(labels)]
    return {"id": f"lv-widget-{uid}", "classId": f"frog.widgets.enum_{role}", "role": role,
            "valueType": "enum_item_id", "label": name, "bounds": native_bounds(box),
            "props": {"enum.domain_id": domain, "data_type.representation": scalar, "items": items,
                      "items.sequential_values": True, "value": items[selected]["id"], "label.visible": True},
            "state": {"value.selected_value": selected}}


def extended_default(value, location):
    from pylabview.LVmisc import prepareQuadFloat

    word = int.from_bytes(prepareQuadFloat(value), "big")
    require(((word >> 112) & 0x7fff) != 0x7fff and not (word & ((1 << 49) - 1)),
            "physical_precision", "The saved value is outside finite exact F80.", location)
    return str(value)


def numeric_physical_unit(descriptor):
    return physical_unit([(v.intval1, v.intval2 if v.intval2 < 0x8000 else v.intval2 - 0x10000)
                          for v in descriptor.values])


def saved_ring_items(body, family, value, encoding, loc):
    """Read the saved ordered captions and numeric assignments for either surface."""
    parts = [p for p in members(body, "partsList", loc) if kind(p) == "multiLabel" and number(p, "partID", loc) == 12]
    if len(parts) == 1:
        raw = field(parts[0], "buf", loc).content
        require(isinstance(raw, bytes) and raw, "panel_ring", "The saved text ring has no item data.", loc)
        choices = []
        offset = 0
        while offset < len(raw):
            end = offset + 1 + raw[offset]
            require(end <= len(raw), "panel_ring", "A saved text ring item is incomplete.", loc)
            index = len(choices)
            choices.append({"id": f"lv-item-{index}", "label": raw[offset + 1:end].decode(encoding),
                            "value": index, "enabled": True, "visible": True})
            offset = end
        sparse = field(body, "ringSparseValues", loc, optional=True)
        if sparse is not None:
            entries = members(body, "ringSparseValues", loc)
            width = 4 if family == "NumInt32" else 2
            require(len(entries) == len(choices), "panel_ring", "The ring value and label counts differ.", loc)
            for entry, choice in zip(entries, choices):
                require(isinstance(entry.content, bytes) and 0 < len(entry.content) <= width,
                        "panel_ring", "The ring value has an unverified encoding.", loc)
                choice["value"] = int.from_bytes(entry.content, "big", signed=family == "NumInt32")
        values = [choice["value"] for choice in choices]
        require(len(set(values)) == len(values) and value in values,
                "panel_ring", "The ring default or item values are ambiguous.", loc)
        return choices, sparse is None, values.index(value)
    return None


def _pde_panel(uid, name, box, role, dtype, loc):
    """Build the registered, by-value PDEProblem model, including its typed null functions."""
    # dtype is supplied exclusively by the checked library table, not a string read from the VI.
    def fields(t):
        items = []
        cursor = len("cluster<")
        while cursor < len(t) - 1:
            stop = t.index('":', cursor)
            field = t[cursor+1:stop]
            start = cursor = stop + 2
            depth = 0
            while cursor < len(t) - 1 and (t[cursor] != ',' or depth):
                depth += (t[cursor] == '<') - (t[cursor] == '>')
                cursor += 1
            items.append((field, t[start:cursor]))
            cursor += 1
        return items
    def schema(t):
        if t.startswith("cluster<"):
            parts = [schema(v) for _,v in fields(t)]
        elif t.startswith("array<"):
            parts = [schema(t[6:-1])]
        else:
            parts = []
        return {"canonical": t, "choice_kind": "none", "choices": [], "field_names": [], "children": parts}
    family = fields(dtype)[0][0].removeprefix('schema_')
    families = ("helmholtz2d", "heat1d", "heat2d", "wave1d", "wave2d")
    # Same defaults as the native emptyProblem constructor.
    defaults = {"schema_"+family:1, "profile":"frog_pde_proposed_v1", "family":families.index(family), "k":1.,
                "domain.geometry":0 if family.endswith("1d") else 1, "domain.grid_factor":.005,
                "settings.maximum_bytes":268435456, "settings.maximum_iterations":20000, "settings.tolerance":1.e-12}
    for axis in ("X","Y","T"):
        defaults["domain."+axis+".end"] = 1.
        defaults["domain."+axis+".count"] = 11
    def make(kind, label, ident, path):
        props = {"label.visible":True}
        model = {"id":ident, "role":role, "label":label, "valueType":kind, "props":props}
        width, height = 136, 28
        if kind.startswith("cluster<"):
            model["classId"] = "frog.widgets.cluster_"+role
            members = []
            cursor = 12
            bottom = 0
            line = 0
            for i,(key,k) in enumerate(fields(kind)):
                child = make(k, key, ident+"-"+str(i), path+"."+key if path else key)
                rect = child["bounds"]
                if line and cursor + rect["width"] > (1320 if not path else 556):
                    bottom += line + 8
                    cursor, line = 12, 0
                rect.update(x=cursor, y=bottom+28)
                line = max(line, rect["height"]+28)
                cursor += rect["width"]+12
                width = max(width, cursor)
                members.append({"field_id":key,"technical_name":key,"logical_order":i,"widget":child})
            height = bottom+line+12
            props.update({"cluster.elements":members, "cluster.auto_sizing":"none"})
        elif kind.startswith("array<"):
            model["classId"] = "frog.widgets.array_"+role
            child = make(kind[6:-1], "Element", ident+"-item", path+"[]")
            child["props"]["label.visible"] = False
            props.update({"dimensions.rank":1,"dimensions.shape":[4 if path=="boundaries" else 0],
                          "dimensions.allow_resize":True,"index_display.visible":True,
                          "viewport.first_indices":[0],"viewport.visible_counts":[1],"viewport.orientation":"vertical",
                          "element.class_id":child["classId"],"element.role":role,
                          "element.value_type":child["valueType"],"element.template":child})
            width, height = 66+child["bounds"]["width"], 16+child["bounds"]["height"]
        elif kind.startswith('ref<"connectivity.document.strict",'):
            model["classId"] = "frog.studio.widgets.reference"
            model["studio_application_control"] = {
                "profile":"frog.studio.application_control@1", "kind":"reference",
                "expected_class":"connectivity.document.strict", "method_id":"", "properties":[], "parameters":[],
                "target":{"kind":"unbound","owner_document":"","widget_id":""},
                "value_schema":schema(kind.split(",",1)[1][:-1])}
        elif kind == "variant":
            model["classId"] = "frog.widgets.variant_control"
        else:
            require(kind in ("string","bool","f64","i32","u64"), "panel_class", "Unknown PDE field type.", loc)
            value = defaults.get(path, "" if kind=="string" else False if kind=="bool" else 0)
            model = declaration(ident, Widget(ident, label, kind, role, (0,0,width,height), value))
            model["id"] = ident
        model["bounds"] = {"x":0,"y":0,"width":width,"height":height}
        return model
    model = make(dtype, name, f"lv-widget-{uid}", "")
    model["bounds"].update(x=box[0], y=box[1])
    return model


def panel_widget(uid, body, descriptor, stored, role, types, encoding, depth=0, *, float_default=None, pde_schema=None, pde_callback=None):
    loc = f"FPHb/uid:{uid}"
    require(depth < 20, "panel_depth", "Cluster nesting exceeds the supported depth.", loc)
    name = label(body, loc, encoding)
    box = rect(body, "bounds", loc)
    family = {0x73: "Set", 0x74: "Map"}.get(descriptor.fullType(), getattr(descriptor.fullType(), "name", None))
    require(family is not None, "panel_type", f"Unsupported saved type code {descriptor.fullType()}.", loc)
    if family == "FixedPoint" and kind(body) == "stdNum":
        format_ = fixed_point_format(descriptor)
        require(format_ is not None and types.describe(types.heap(body, "typeDesc", loc), loc).detail == format_,
                "panel_fixed_point", "The saved Numeric and its fixed-point terminal must agree.", loc)
        word_bits, integer_bits, tracks_overflow, signed = format_
        code = 0
        overflow = False
        if stored is not None:
            require(isinstance(stored, DataFillFixedPoint) and fixed_point_format(stored.td) == format_,
                    "panel_fixed_point_default", "The saved fixed-point default has a different format.", loc)
            raw = stored.value
            code = raw - (1 << 64) if signed and raw >= (1 << 63) else raw
            limit = 1 << (word_bits - int(signed))
            require((-limit if signed else 0) <= code < limit, "panel_fixed_point_default",
                    "The saved fixed-point default is outside its declared word.", loc)
            require(stored.vflags in ((0, 1) if tracks_overflow else (None,)), "panel_fixed_point_default",
                    "The saved fixed-point overflow flag is invalid.", loc)
            overflow = bool(stored.vflags)
        state = {"value": math.ldexp(code, integer_bits - word_bits)}
        if tracks_overflow:
            state["fixed_point.overflow"] = overflow
        return {"id": f"lv-widget-{uid}", "role": role, "label": name, "classId": f"frog.widgets.numeric_{role}",
                "bounds": native_bounds(box), "valueType": "fxp", "state": state,
                "props": {"label.visible": True, "data_type.representation": "fxp", "representation.kind": "fixed_point",
                          "representation.fixed_point.signed": signed, "representation.fixed_point.word_length": word_bits,
                          "representation.fixed_point.integer_word_length": integer_bits}}
    if family == "UnitFloat64" and kind(body) == "stdNum":
        unit = numeric_physical_unit(descriptor)
        body_type = types.heap(body, "typeDesc", loc)
        require(unit and body_type.fullType() == descriptor.fullType()
                and numeric_physical_unit(body_type) == unit
                and (stored is None or (stored.tdType.name == family and numeric_physical_unit(stored.td) == unit)),
                "physical_unit", "The Double display and its default must retain the saved SI dimension.", loc)
        value = stored.value if stored is not None else 0.0
        require(type(value) is float and math.isfinite(value), "panel_default",
                "The saved Double with units must have an exact finite value.", loc)
        return {"id": f"lv-widget-{uid}", "role": role, "label": name, "classId": f"frog.widgets.numeric_{role}",
                "bounds": native_bounds(box), "valueType": "f64", "state": {"value": value},
                "props": {"label.visible": True, "data_type.representation": "f64",
                          "data_type.physical_unit": unit, "display.format.suffix": " " + unit}}
    if family in ("NumFloatExt", "UnitFloatExt") and kind(body) == "stdNum":
        require(stored is None or stored.tdType.name == family, "panel_default",
                "The stored extended Numeric default has a different representation.", loc)
        value = stored.value if stored is not None else 0
        placement = native_bounds(box)
        props = {"label.visible": True, "data_type.representation": "f80"}
        if family == "UnitFloatExt":
            unit = numeric_physical_unit(descriptor)
            body_type = types.heap(body, "typeDesc", loc)
            require(unit is not None and body_type.fullType() == descriptor.fullType()
                    and numeric_physical_unit(body_type) == unit
                    and (stored is None or numeric_physical_unit(stored.td) == unit),
                    "physical_unit", "The extended Numeric needs a matching saved SI unit.", loc)
            suffix = {"s A": "C", "m^-1": "dpt"}.get(unit, unit)
            props.update({"data_type.physical_unit": unit, "display.format.suffix": " " + suffix,
                          "display.format.digits": 6})
            if role == "indicator":
                # Six significant digits may display as -9.99999E-4932.
                placement["width"] = max(placement["width"], 10 * (len("-9.99999E-4932 ") + len(suffix)) + 14)
        return {"id": f"lv-widget-{uid}", "role": role, "label": name, "classId": f"frog.widgets.numeric_{role}",
                "bounds": placement, "valueType": "f80", "state": {"initial_value": extended_default(value, loc)},
                "props": props}
    if kind(body) == "stdGraph":
        dtype = types.descriptor(descriptor, loc)
        require(types.of(body, loc) == dtype, "panel_type", "The graph display and its terminal disagree.", loc)
        # GS D1 is one pair of X/Y vectors. D4 is a vector of those
        # records. Only infer positional X/Y for anonymous dynamic pairs.
        multiple_xy = (family == "Array" and dtype ==
                       'array<cluster<"element1":array<f64>,"element2":array<f64>>>')
        mesh_xy = pde_schema==dtype=='array<cluster<"X":array<f64>,"U(x, y)":array<f64>>>'
        multiple_xy |= mesh_xy
        if (multiple_xy or family == "Cluster") and optional_number(body, "graphType", loc) in (None, 0):
            source = types.describe(descriptor, loc)
            if multiple_xy:
                require(not source.definition and len(source.children) == 1
                        and source.children[0].family == "Cluster"
                        and (mesh_xy or all(x.label is None for x in source.children[0].children)),
                        "panel_widget", "Expected an array of unnamed positional XY pairs.", loc)
                source = source.children[0]
            coordinates = [a.native_type(encoding) for a in source.children]
            histogram = (not multiple_xy and coordinates == ["array<f64>", "array<i32>"]
                         and [a.label for a in source.children] == [b"X Values", b"Histogram: h(x)"])
            require(role == "indicator" and stored is None and not source.definition
                    and (histogram or coordinates == ["array<f64>", "array<f64>"]),
                    "panel_widget", "Expected two DBL vectors or a DBL/I32 Histogram pair without a saved override.", loc)
            settings = graph_axes(body, loc, encoding)
            axes = [{"id": a, "horizontal": a == "x", "name": settings.get(a + "_label", a.upper()),
                     "autoscale": 2 if settings["autoscale_" + a] else 0,
                     "range": {"origin": {"kind": "f64", "value": "0"},
                               "minimum": settings[a + "_min"], "maximum": settings[a + "_max"]}}
                    for a in ("x", "y")]
            def schema(canonical, children=(), names=()):
                return {"canonical": canonical, "choice_kind": "none", "choices": [],
                        "children": list(children), "field_names": list(names)}
            vector = schema("array<f64>", [schema("f64")])
            xy = 'cluster<"X":array<f64>,"Y":array<f64>>'
            graph = {"profile": "GS-XY", "version": 1, "datatype_explicit": True,
                     "datatype": schema(xy, [vector, vector], ["X", "Y"]),
                     "initial_value": {"X": [], "Y": []}, "design": {"axes": axes}}
            if histogram:
                xy = 'cluster<"X Values":array<f64>,"Histogram: h(x)":array<i32>>'
                graph["datatype"] = schema(xy, [vector, schema("array<i32>", [schema("i32")])],
                                           ["X Values", "Histogram: h(x)"])
                graph["initial_value"] = {"X Values": [], "Histogram: h(x)": []}
            if multiple_xy:
                if mesh_xy:
                    xy = dtype[6:-1]
                    graph["datatype"] = schema(xy,[vector,vector],["X","U(x, y)"])
                xy = f"array<{xy}>"
                graph.update(datatype=schema(xy, [graph["datatype"]]), initial_value=[])
            return {"id": f"lv-widget-{uid}", "role": role, "classId": "frog.widgets.xy_graph",
                    "label": name, "bounds": native_bounds(box), "valueType": xy,
                    "props": {"label.visible": True, "xy_graph": graph}}
        if pde_schema is not None and optional_number(body, "graphType", loc)==4:
            require(role=="indicator" and pde_schema==dtype=="array<f64,rank=2>" and stored is None,
                    "panel_widget","Expected a DBL intensity matrix without a saved override.",loc)
            import struct
            require(field(body,"GraphFlags",loc).content==bytes.fromhex("40000000"),
                    "graph_scale","Unverified intensity graph orientation.",loc)
            limits={}
            for scale in members(body,"partsList",loc):
                if kind(scale)!="scale":continue
                axis={18:"x",19:"y",68:"z"}.get(number(scale,"partID",loc))
                require(axis and axis not in limits,"graph_scale","Unknown or duplicate intensity scale.",loc)
                flags={"x":"0f601134","y":"0f401134","z":"0fd61134"}
                require(field(scale,"objFlags",loc).content==bytes.fromhex(flags[axis])
                        and field(scale,"scaleDMultiplier",loc).content==struct.pack(">d",1.)
                        and field(scale,"scaleDOffset",loc,optional=True) is None,
                        "graph_scale","Unsupported intensity scale mapping.",loc)
                if axis=="z":
                    require(field(scale,"scaleHiColor",loc).content==bytes.fromhex("00ffffff")
                            and field(scale,"scaleLoColor",loc,optional=True) is None,
                            "graph_scale","Unexpected out-of-range intensity colors.",loc)
                a=[]
                for field_name in ("scaleDMin","scaleDMax"):
                    datum=field(scale,field_name,loc,optional=True)
                    require(datum is None or isinstance(datum.content,bytes) and len(datum.content)==8,
                            "graph_scale","Expected a saved DBL graph bound.",loc)
                    a.append(0. if datum is None else struct.unpack(">d",datum.content)[0])
                require(all(math.isfinite(x)for x in a)and a[0]<a[1],"graph_scale","Invalid graph interval.",loc)
                limits[axis]=a
            colors=members(body,"IntensityGraphCT",loc)
            require(len(limits)==3 and 2<=len(colors)<=4096 and
                    all(isinstance(t.content,bytes)and 1<=len(t.content)<=4 and int.from_bytes(t.content,'big')<=0xffffff for t in colors),
                    "graph_scale","Unsupported intensity table.",loc)
            palette=[int.from_bytes(t.content,"big") for t in colors]
            import hashlib
            require(limits=={"x":[0.,100.],"y":[0.,50.],"z":[0.,100.]} and len(palette)==256 and
                    hashlib.sha256(b"".join(v.to_bytes(4,"big") for v in palette)).hexdigest()==
                    "bc7c81972b8687590ec2ad41104e672209799df836a3ef4b3931476b02bcdebe",
                    "graph_scale","Unsupported custom intensity scale or color table.",loc)
            cell=declaration(uid, Widget(uid,"","f64",role,(0,0,80,30),0.))
            cell["id"]+="-cell";cell["props"]["label.visible"]=False
            return {"id":f"lv-widget-{uid}","classId":"frog.widgets.array_indicator","role":role,
                    "label":name,"bounds":native_bounds(box),"valueType":dtype,
                    "props":{"dimensions.rank":2,"dimensions.shape":[0,0],"dimensions.allow_resize":True,
                             "index_display.visible":False,"viewport.first_indices":[0,0],"viewport.visible_counts":[3,4],
                             "viewport.orientation":"intensity","element.cell_width":80,"element.cell_height":30,"element.gap":0,
                             "element.class_id":cell["classId"],"element.role":role,"element.value_type":"f64",
                             "element.template":cell,"label.visible":True}}
        waveform = waveform_display(body, dtype, role, loc, encoding, types)
        value = implicit_value(dtype) if stored is None else data_value(stored, dtype, types, loc)
        return declaration(uid, Widget(uid, name, dtype, role, box, value, waveform))
    if kind(body) == "stdRing" and family in {"UnitUInt8", "UnitUInt16", "UnitUInt32"}:
        widget = enum_widget(uid, name, box, role, types.describe(descriptor, loc), stored, encoding, loc)
        require(widget is not None, "panel_enum", "This Enum has no verified set of ordinal values.", loc)
        return widget
    if (kind(body) == "stdRing" and family in {"NumUInt16", "NumInt32"}
            and not members(body, "ringDisabledIndicies", loc, optional=True)):
        require(stored is None or stored.tdType.name == family, "panel_ring", "Unverified ring value.", loc)
        dtype = types.describe(descriptor, loc).native_type(encoding)
        value = stored.value if stored is not None else 0
        result = saved_ring_items(body, family, value, encoding, loc)
        if result is not None:
            choices, sequential, selected = result
            return {"id": f"lv-widget-{uid}", "role": role, "label": name, "classId": f"frog.widgets.ring_{role}",
                    "bounds": native_bounds(box), "valueType": dtype,
                    "props": {"label.visible": True, "data_type.representation": dtype, "items": choices,
                              "items.sequential_values": sequential, "value.selected_id": choices[selected]["id"],
                              "value.selected_index": selected, "value.selected_label": choices[selected]["label"],
                              "value.selected_value": value}, "state": {"value.selected_value": value}}
    if family == "NumComplexExt" and kind(body) == "stdNum":
        # Never pass a saved extended default through Python binary64.
        require(role == "indicator" and stored is None and types.describe(descriptor, loc).native_type(encoding) == "c80",
                "panel_default", "Saved CXT values require two exact extended components.", loc)
        return {"id": f"lv-widget-{uid}", "role": role, "label": name, "classId": "frog.widgets.numeric_indicator",
                "bounds": native_bounds(box), "valueType": "c80",
                "props": {"label.visible": True, "data_type.representation": "c80",
                          "data_type.named_numeric_size": "Complex<Float80>", "representation.kind": "complex_float80"},
                "state": {"initial_value": "0+0i", "numeric_value_present": True}}
    if family in ("NumComplex64", "NumComplex128") and kind(body) == "stdNum":
        dtype = types.describe(descriptor, loc).native_type(encoding)
        require(stored is None or (stored.tdType.name == family and isinstance(stored.value, tuple)
                and len(stored.value) == 2), "panel_default", "Unexpected stored complex number.", loc)
        real, imag = stored.value if stored is not None else (0.0, 0.0)
        require(math.isfinite(real) and math.isfinite(imag), "panel_default",
                "A non-finite complex component needs an exact native representation.", loc)
        width = dtype[1:]
        return {"id": f"lv-widget-{uid}", "role": role, "label": name, "classId": f"frog.widgets.numeric_{role}",
                "bounds": native_bounds(box), "valueType": dtype,
                "props": {"label.visible": True, "data_type.representation": dtype,
                          "data_type.named_numeric_size": f"Complex<Float{width}>", "representation.kind": f"complex_float{width}"},
                "state": {"initial_value": f"{real!r}{imag:+.17g}i", "numeric_value_present": True}}
    if family == "MeasureData" and kind(body) == "stdMeasureData" and types.describe(descriptor, loc).native_type(encoding) == F64_WAVEFORM_TYPE:
        require(types.of(body, loc) == F64_WAVEFORM_TYPE, "panel_waveform",
                "The saved Waveform display and connector type disagree.", loc)
        return _waveform_widget(uid, name, box, role, saved_f64_waveform_fields(stored, types, loc))
    if family == "MeasureData" and kind(body) == "absTime" and types.describe(descriptor, loc).native_type(encoding) == "timestamp":
        require(stored is None, "panel_timestamp", "This Timestamp requires translation of its saved initializer.", loc)
        widget = declaration(uid, Widget(uid, name, "timestamp", role, box, 0))
        widget["bounds"] = native_bounds(box)
        widget["props"].update({"representation.kind": "timestamp", "data_type.named_numeric_size": "Timestamp"})
        return widget
    if family == "TypeDef" and kind(body) == "typeDef":
        widget = enum_widget(uid, name, box, role, types.describe(descriptor, loc), stored, encoding, loc)
        if widget is not None:
            return widget
        parts = [part for part in members(body, "partsList", loc)
                 if field(part, "partID", loc, optional=True) is not None and number(part, "partID", loc) == 8010]
        require(len(parts) == 1 and len(descriptor.clients) == 1, "panel_typedef",
                "The typedef has no unique element display or underlying type.", loc)
        underlying = types._child(descriptor.clients[0])
        display_type = types.heap(parts[0], "typeDesc", loc)
        require(types.describe(display_type, loc).representation() == types.describe(underlying, loc).representation(),
                "panel_typedef", "The typedef display disagrees with the underlying type.", loc)
        if stored is not None:
            require(stored.tdType.name == "TypeDef" and len(stored.value) == 1, "panel_default",
                    "The typedef default does not contain exactly one underlying value.", loc)
            stored = stored.value[0]
        source = types.describe(descriptor, loc)
        if source.service_class:
            require(kind(parts[0]) == "stdRefNum" and (stored is None or
                    isinstance(stored, DataFillSimpleRefnum) and stored.tdSubType == underlying.reftype and stored.value == 0),
                    "panel_typedef", "The library reference requires a null default and its native reference display.", loc)
            return {"id": f"lv-widget-{uid}", "classId": "frog.studio.widgets.reference", "role": role,
                    "label": name, "bounds": native_bounds(box), "valueType": source.native_type(encoding),
                    "props": {"label.visible": True}, "studio_application_control": unbound_reference(source, encoding)}
        widget = panel_widget(uid, parts[0], underlying, stored, role, types, encoding, depth + 1)
        widget["label"] = name
        if widget["valueType"] == ERROR_CLUSTER_TYPE:
            widget["bounds"].update(x=box[0], y=box[1])
        else:
            widget["bounds"] = native_bounds(box)
        return widget
    if family == "Array" and kind(body) == "tableControl":
        source = types.describe(descriptor, loc)
        require(source.native_type(encoding) == "array<string,rank=2>" and
                types.describe(types.heap(body, "typeDesc", loc), loc).representation() == source.representation(),
                "panel_table", "The table display must carry a two-dimensional string array.", loc)
        require(stored is None or (isinstance(stored, DataFillArray) and stored.dimensions == [0, 0]
                and not stored.value), "panel_table", "A populated table requires translation of its saved cells.", loc)
        box_bounds = native_bounds(box)
        # Keep the visible grid inside the saved table, including its frame.
        # The array renderer uses the cell template and its pitch to size the widget.
        inner_width = max(24, int(box_bounds["width"]) - 16)
        inner_height = max(20, int(box_bounds["height"]) - 16)
        cols = max(1, min(12, inner_width // 80))
        # The default GS String face occupies at least 36 logical pixels
        # after Studio measures the application font on open.
        rows = max(1, min(16, inner_height // 36))
        cell_width, cell_height = inner_width // cols, inner_height // rows
        cell = declaration(uid, Widget(uid, "", "string", role, (0, 0, cell_width, cell_height), ""))
        cell["bounds"].update(x=0, y=0, width=cell_width, height=cell_height)
        cell["id"] += "-cell"
        cell["props"]["label.visible"] = False
        return {"id": f"lv-widget-{uid}", "classId": f"frog.widgets.array_{role}", "role": role,
                "label": name, "bounds": box_bounds, "valueType": source.native_type(encoding),
                "props": {"dimensions.rank": 2, "dimensions.shape": [0, 0], "dimensions.allow_resize": True,
                          "index_display.visible": False, "viewport.first_indices": [0, 0],
                          "viewport.visible_counts": [rows, cols], "viewport.orientation": "matrix",
                          "element.cell_width": cell_width, "element.cell_height": cell_height, "element.gap": 0,
                          "element.class_id": cell["classId"], "element.role": role, "element.value_type": "string",
                          "element.template": cell, "label.visible": True}}
    if family == "Array" and kind(body) == "indArr":
        source = types.describe(descriptor, loc)
        dtype = source.native_type(encoding)
        rank = len(source.detail)
        require(dtype and rank in (1, 2, 3) and len(source.children) == 1,
                "panel_array", "This array has no verified dynamic rank and element type.", loc)
        element = source.children[0].native_type(encoding)
        shape = [0] * rank
        cells = []
        if stored is not None:
            require(isinstance(stored, DataFillArray) and len(stored.dimensions) == rank
                    and types.describe(stored.td, loc).representation() == source.representation(),
                    "panel_array", "The saved array initializer has a different rank or element type.", loc)
            shape = stored.dimensions
            require((shape == [0] * rank and not stored.value) or
                    (element in ("f32", "f64", "f80", "path", "string", "variant")
                     and all(size >= 0 for size in shape)
                     and math.prod(shape) == len(stored.value)),
                    "panel_array", "The saved array initializer requires explicit cell translation.", loc)
        display = field(body, "ddo", loc)
        item = types.heap(display, "typeDesc", loc)
        require(types.describe(item, loc).representation() == source.children[0].representation(),
                "panel_array", "The array element display and connector type disagree.", loc)
        template = panel_widget(identity(display, loc), display, item, None, role, types, encoding, depth + 1)
        template["bounds"].update(x=0, y=0)
        template["props"]["label.visible"] = False
        if stored is not None and stored.value:
            for indices, cell in zip(product(*(range(size) for size in shape)), stored.value, strict=True):
                if element == "f80":
                    require(cell.tdType.name == "NumFloatExt", "panel_array", "The stored F80 cell has a different type.", loc)
                    cells.append({"indices": list(indices), "kind": "number", "value": extended_default(cell.value, loc)})
                elif element in ("f32", "f64"):
                    cells.append({"indices": list(indices), "kind": "number", "value": data_value(cell, element, types, loc)})
                elif element == "path":
                    props = _saved_path_props(cell, encoding, loc)
                    if props.get("path.not_a_path"):
                        cell_widget = deepcopy(template)
                        cell_widget["props"].pop("text.value", None)
                        cell_widget["props"]["path.not_a_path"] = True
                        cells.append({"indices": list(indices), "kind": "widget", "value": cell_widget})
                    else:
                        cells.append({"indices": list(indices), "kind": "string", "value": props["text.value"]})
                elif element == "string":
                    value = data_value(cell, "string", types, loc, widget_string=True)
                    if isinstance(value, str):
                        cells.append({"indices": list(indices), "kind": "string", "value": value})
                    else:
                        cell_widget = deepcopy(template)
                        cell_widget["props"]["text.value"] = value
                        cells.append({"indices": list(indices), "kind": "widget", "value": cell_widget})
                else:
                    cell_widget = deepcopy(template)
                    payload = variant_storage(cell, types, encoding, loc)
                    cell_widget["props"]["variant.payload"] = json.dumps(payload, ensure_ascii=False, allow_nan=False)
                    cells.append({"indices": list(indices), "kind": "widget", "value": cell_widget})
        props = {"dimensions.rank": rank, "dimensions.shape": shape, "dimensions.allow_resize": True,
                 "index_display.visible": True, "viewport.first_indices": [0] * rank,
                 "viewport.visible_counts": [1] * rank, "viewport.orientation": "vertical", "label.visible": True,
                 "element.class_id": template["classId"], "element.role": role,
                 "element.value_type": element, "element.template": template}
        if rank == 2 and element == "u32" and kind(display) == "stdColorNum":
            dimensions = field(body, "nRC", loc, optional=True)
            data = dimensions.content if dimensions is not None else None
            if isinstance(data, bytes) and len(data) == 4:
                counts = [int.from_bytes(data[i:i+2], "big") for i in (0, 2)]
                if min(counts) > 0 and max(counts) <= 256:
                    template["props"]["display.color_box"] = True
                    props.update({"element.cell_width": template["bounds"]["width"],
                                  "element.cell_height": template["bounds"]["height"], "element.gap": 0,
                                  "index_display.visible": False, "viewport.visible_counts": counts,
                                  "viewport.orientation": "horizontal", "display.vertical_scrollbar_visible": False,
                                  "display.horizontal_scrollbar_visible": False})
        if cells:
            props["elements"] = cells
        return {"id": f"lv-widget-{uid}", "classId": f"frog.widgets.array_{role}", "role": role,
                "label": name, "bounds": native_bounds(box), "valueType": dtype, "props": props}
    if family == "Path":
        require(kind(body) == "stdPath", "panel_path", "The saved Path display has an unknown representation.", loc)
        return {"id": f"lv-widget-{uid}", "classId": f"frog.widgets.path_{role}", "role": role,
                "label": name, "bounds": native_bounds(box), "valueType": "path",
                "props": _saved_path_props(stored, encoding, loc)}
    if family == "Set":
        source = types.describe(descriptor, loc)
        dtype = source.native_type(encoding)
        require(kind(body) == "Class0185" and dtype and stored is None and types.of(body, loc) == dtype,
                "panel_set", "This Set requires a verified element type and empty default.", loc)
        element, = source.value_children()
        return {"id": f"lv-widget-{uid}", "classId": "frog.studio.widgets.collection", "role": role,
                "label": name, "bounds": native_bounds(box), "valueType": dtype,
                "props": {"label.visible": True, "collection.state": {"profile": "frog.studio.collection@1",
                    "kind": "set", "comparison_policy": "frog.studio.collection.order@1",
                    "value_type": resource_payload(element, encoding), "data": {"elements": []}}}}
    if family == "Map":
        source = types.describe(descriptor, loc)
        schema = source.native_type(encoding)
        require(kind(body) == "Class0186" and schema and len(source.children) == 2 and
                (stored is None or isinstance(stored, EmptyMapDefault)),
                "panel_map", "This Map requires a verified key, element type and empty default.", loc)
        key, value = (resource_payload(child, encoding) for child in source.children)
        return {"id": f"lv-widget-{uid}", "classId": "frog.studio.widgets.collection", "role": role,
                "label": name, "bounds": native_bounds(box), "valueType": schema,
                "props": {"label.visible": True, "collection.state": {"profile": "frog.studio.collection@1",
                    "kind": "map", "comparison_policy": "frog.studio.collection.order@1",
                    "key_type": key, "value_type": value, "data": {"entries": []}}}}
    if family in ("Refnum", "LVVariant"):
        source = types.describe(descriptor, loc)
        schema = source.native_type(encoding)
        if pde_callback:
            from import_labview_interfaces import specialized_pde_reference
            require(role=="control","panel_type","PDE callbacks must be received from a control.",loc)
            source=specialized_pde_reference(source,pde_callback,encoding,loc)
            schema=source.native_type(encoding)
        if pde_schema:
            return _pde_panel(uid, name, box, role, pde_schema, loc)
        if source.class_id:
            require(kind(body) == "udClassDDO" and stored is None, "panel_class",
                    "This class display requires translation of its saved object value.", loc)
            return {"id": f"lv-widget-{uid}", "classId": "frog.widgets.variant_control", "role": role,
                    "label": name, "bounds": native_bounds(box), "valueType": schema, "props": {"label.visible": True}}
        ref = family == "Refnum"
        require(schema is not None and kind(body) == ("stdRefNum" if ref else "stdLvVariant"),
                "panel_type", "The resource or Variant has no matching native display and type.", loc)
        null_reference = (ref and isinstance(stored, DataFillSimpleRefnum) and
                          stored.tdSubType == descriptor.reftype and stored.value == 0)
        require(not ref or stored is None or null_reference, "panel_default",
                "A persisted reference requires explicit value translation.", loc)
        widget = {"id": f"lv-widget-{uid}", "classId": "frog.studio.widgets.reference" if ref else "frog.widgets.variant_control",
                  "role": role, "label": name, "valueType": schema, "bounds": native_bounds(box),
                  "props": {"label.visible": True}}
        if ref:
            widget["studio_application_control"] = unbound_reference(source, encoding)
        elif stored is not None:
            widget["props"]["variant.payload"] = json.dumps(variant_storage(stored, types, encoding, loc),
                                                            ensure_ascii=False, allow_nan=False)
        return widget
    if family != "Cluster":
        dtype = types.descriptor(descriptor, loc)
        # A saved DBL indicator can already contain the result of an infinity literal.
        # Preserve its sign as a typed numeric token. Controls still require their verified ports.
        if (role == "indicator" and depth == 0 and kind(body) == "stdNum" and dtype == "f64"
                and stored is not None and type(stored.value) is float and math.isinf(stored.value)):
            require(types.descriptor(stored.td, loc) == dtype and types.of(body, loc) == dtype,
                    "panel_type", "An infinite indicator default requires matching Double types.", loc)
            token = "+Infinity" if stored.value > 0 else "-Infinity"
        elif (float_default and role == "control" and dtype == "f64" and stored is not None
                and types.descriptor(stored.td, loc) == dtype and type(stored.value) is float
                and ((float_default == "+Infinity" and stored.value == math.inf)
                     or (float_default == "-Infinity" and stored.value == -math.inf)
                     or (float_default == "NaN" and math.isnan(stored.value)))):
            token = float_default
        else:
            value = implicit_value(dtype) if stored is None else data_value(stored, dtype, types, loc, widget_string=True)
            widget = declaration(uid, Widget(uid, name, dtype, role, box, value))
            widget["bounds"] = native_bounds(box)
            return widget
        widget = declaration(uid, Widget(uid, name, dtype, role, box, None))
        widget["props"].pop("value")
        widget["state"] = {"initial_value": token, "numeric_value_present": True}
        widget["bounds"] = native_bounds(box)
        return widget
    require(kind(body) == "stdClust", "panel_cluster", "The cluster's display body is unavailable.", loc)
    pane = field(body, "paneHierarchy", loc)
    displays = {identity(part, loc): part for part in members(pane, "zPlaneList", loc)}
    ids = [identity(part, loc) for part in members(body, "ddoList", loc)]
    require(len(ids) == len(set(ids)) == len(descriptor.clients) and set(ids) <= displays.keys(),
            "panel_cluster", "Cluster fields could not be matched to the element display list.", loc)
    if stored is not None:
        require(stored.tdType.name == "Cluster" and len(stored.value) == len(ids),
                "panel_default", "The stored cluster value does not match its type.", loc)
    elements = []
    field_ids = types.describe(descriptor, loc).named_cluster_ids(encoding)
    fitting = None
    if isinstance(float_default, tuple):
        fitting, schema = float_default
        require(depth == 0 and role == "control" and fitting in ("parameter_bounds", "initial_guess")
                and types.describe(descriptor, loc).native_type(encoding) == schema,
                "panel_default", "The fitting input record must match the verified NI port.", loc)
    for index, (child_uid, client) in enumerate(zip(ids, descriptor.clients)):
        child = displays[child_uid]
        child_type = types.consolidated.getFlatType(client.index)
        actual = types.consolidated.getTopType(types.slice.indexShift + number(child, "typeDesc", loc) - 1)
        require(actual.fullType() == child_type.fullType(), "panel_cluster", "A field display and type disagree.", loc)
        token = None
        if fitting == "initial_guess":
            token = "NaN"
        elif fitting == "parameter_bounds":
            token = "-Infinity" if index % 2 == 0 else "+Infinity"
        widget = panel_widget(child_uid, child, child_type, None if stored is None else stored.value[index],
                              role, types, encoding, depth + 1, float_default=token)
        field_name = child_type.label.decode(encoding) if child_type.label else widget["label"]
        field_id = field_ids[index] if field_ids else field_name
        if not field_id or any(e["field_id"] == field_id for e in elements):
            field_id = f"lv-field-{child_uid}"
        elements.append({"field_id": field_id, "technical_name": field_name, "logical_order": index, "widget": widget})
    if ([e["field_id"] for e in elements] == ["status", "code", "source"]
            and types.describe(descriptor, loc).native_type(encoding) == ERROR_CLUSTER_TYPE):
        return _error_widget(uid, name, box, role, elements)
    if elements:
        left = min(e["widget"]["bounds"]["x"] for e in elements)
        top = min(e["widget"]["bounds"]["y"] for e in elements)
        for elem in elements:
            elem["widget"]["bounds"]["x"] += 8 - left
            elem["widget"]["bounds"]["y"] += 22 - top
    dtype = "cluster:" + "|".join(e["widget"]["valueType"] for e in elements)
    return {"id": f"lv-widget-{uid}", "classId": f"frog.widgets.cluster_{role}", "role": role,
            "label": name, "valueType": dtype, "bounds": native_bounds(box),
            "props": {"cluster.elements": elements, "cluster.auto_sizing": "none", "label.visible": True}}


def project_panel(vi, *, float_defaults=None, pde=None):
    if getattr(vi, "unread_panel_defaults", False):
        return {}, [{"resource": "DFDS", "reason": "Panel defaults could not be decoded. The source terminals are retained for review."}]
    types = HeapTypes(vi)
    root = field(heap_root(vi, b"FPHb"), "root", "FPHb")
    pane = field(root, "paneHierarchy", "FPHb")
    order = [identity(o, "FPHb") for o in members(root, "ddoList", "FPHb")]
    result, issues = {}, []
    encoding = getattr(vi, "textEncoding", "mac_roman")
    try:
        defaults = panel_defaults(vi, types, order)
    except ProfileRefusal as exc:
        # Retain the source diagram even if the data-space mapping is outside
        # the profile. Never instantiate a widget with a fabricated default.
        return {}, [{"resource": exc.resource, "reason": str(exc), "code": exc.code}]
    for obj in members(pane, "zPlaneList", "FPHb"):
        uid = identity(obj, "FPHb")
        loc = f"FPHb/uid:{uid}"
        if kind(obj) != "fPDCO":
            issues.append({"resource": loc, "kind": kind(obj), "reason": "Panel decoration retained in the VI."})
            continue
        body = None
        try:
            body = field(obj, "ddo", loc)
            heap_id = number(obj, "typeDesc", loc)
            require(0 < heap_id <= types.slice.tdCount, "panel_type", "Invalid DCO type index.", loc)
            desc = types.consolidated.getTopType(types.slice.indexShift + heap_id - 1)
            role = "indicator" if flags(obj, loc) & 1 else "control"
            record = None
            if defaults:
                require(uid in defaults and defaults[uid][2] == role and defaults[uid][0] is not None and
                        defaults[uid][0].fullType() == desc.fullType(),
                        "panel_default", "The default table and the panel object disagree.", loc)
                if getattr(desc.fullType(), "name", None) == "Refnum":
                    require(types.describe(desc, loc).representation() == types.describe(defaults[uid][0], loc).representation(),
                            "panel_default", "The reference and its data-space subtype disagree.", loc)
                record = defaults[uid][1]
            else:
                record = inline_panel_default(vi, obj, desc, loc)
            binding = pde.get(uid) if pde else None
            if binding and binding[1] in ("pde_in", "pde_out"):
                from import_labview_bundle import _ni_pde_object
                require(_ni_pde_object(types.describe(desc,loc)) and kind(body) == "udClassDDO" and
                        record is None and (role == "control") == (binding[1] == "pde_in"),
                        "panel_class", "Expected an uninitialized NI PDE object of matching direction.", loc)
                result[uid] = panel_widget(uid, body, desc, record, role, types, encoding, pde_schema=binding[0])
                continue
            if binding and binding[1]=="triangulation_plot":
                require(kind(body)=="stdGraph" and optional_number(body,"graphType",loc) in (None,0)
                        and field(body,"GraphFlags",loc).content==bytes.fromhex("40000000")
                        and number(body,"GraphMinPlotNum",loc)==2,
                        "graph_scale","Expected the dual XY triangulation display.",loc)
                result[uid]=panel_widget(uid,body,desc,record,role,types,encoding,pde_schema=binding[0])
                continue
            if binding and binding[1]=="pde_plot" and binding[0]=='ref<"graphics.scene3d">':
                require(kind(body)=="stdRefNum" and role=="indicator" and
                        types.describe(desc,loc).native_type(encoding)==binding[0],
                        "panel_widget","Expected a 3D Scene Object reference indicator.",loc)
                result[uid]=panel_widget(uid,body,desc,record,role,types,encoding)
                bounds=result[uid]["bounds"]
                bounds["width"]=max(110,bounds["width"])
                continue
            if binding and binding[1]=="pde_plot":
                require(kind(body)=="stdGraph" and optional_number(body,"graphType",loc)==4,
                        "panel_widget","Expected the NI PDE intensity display.",loc)
                result[uid]=panel_widget(uid,body,desc,record,role,types,encoding,pde_schema=binding[0])
                continue

            result[uid] = panel_widget(uid, body, desc, record, role, types, encoding,
                                       float_default=float_defaults.get(uid) if float_defaults else None,
                                       pde_callback=binding[0] if binding and binding[1]=="function" else None)
            if binding and binding[1].startswith("axis_"):
                require(types.describe(desc,loc).native_type(encoding) == binding[0] and role == "control",
                        "panel_cluster", "The three fields of the PDE axis must agree with the wire.", loc)
                for elem, field_id in zip(result[uid]["props"]["cluster.elements"], ("start","end","count"), strict=True):
                    elem["field_id"] = field_id
        except (ProfileRefusal, UnicodeError) as exc:
            issue = {"resource": loc, "kind": kind(obj), "reason": str(exc),
                     "code": getattr(exc, "code", "panel_label")}
            if body is not None:
                try:
                    issue["object"] = label(body, loc, encoding)
                except (ProfileRefusal, UnicodeError):
                    pass  # The label itself may be the unreadable field.
            issues.append(issue)
    if result:
        left = min(w["bounds"]["x"] for w in result.values())
        top = min(w["bounds"]["y"] for w in result.values())
        for widget in result.values():
            widget["bounds"]["x"] += 32 - left
            widget["bounds"]["y"] += 48 - top
    return result, issues
