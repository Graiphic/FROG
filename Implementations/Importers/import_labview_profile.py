# SPDX-License-Identifier: Apache-2.0
"""Translate the decoded, standalone scalar LabVIEW diagram profile."""

from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import math
import struct

from pylabview import LVheap


def valid_windows_component(name):
    path = PureWindowsPath(name)
    return (bool(name) and name[-1] not in " ." and not path.drive and not path.root
            and len(path.parts) == 1 and not path.is_reserved()
            and all(c not in '/\\:<>|?*"' and ord(c) >= 32 for c in name))


def vi_document_path(source):
    # Win32 limits a single filename to 255 UTF-16 code units.
    name = Path(source).stem + ".frog"
    if valid_windows_component(name) and len(name.encode("utf-16-le", "surrogatepass")) <= 510:
        return Path(name)
    return Path("model.frog")


class ProfileRefusal(ValueError):
    def __init__(self, code, message, resource):
        super().__init__(message)
        self.code = code
        self.resource = resource


TYPES = {
    "NumInt8": "i8", "NumInt16": "i16", "NumInt32": "i32", "NumInt64": "i64",
    "NumUInt8": "u8", "NumUInt16": "u16", "NumUInt32": "u32", "NumUInt64": "u64",
    "NumFloat32": "f32", "NumFloat64": "f64", "Boolean": "bool", "String": "string",
}
ATTR_CLASS = LVheap.attributeNameToId("class")
ATTR_UID = LVheap.attributeNameToId("uid")
ATTR_COUNT = LVheap.attributeNameToId("elements")

UNPROJECTED_NODES = {
    "commentNode": ("disable_structure", "Disable structure selection and its region boundaries have no verified translation."),
    "select": ("case_structure", "Case selectors, regions and tunnels have no verified translation."),
    "iUse": ("subvi_call", "The LabVIEW connector pattern and call execution have no verified SubFROG translation."),
    "propNode": ("property_node", "The saved LabVIEW reference class, property and error flow require a verified translation."),
    "invokeNode": ("invoke_node", "The saved LabVIEW reference class, method and error flow require a verified translation."),
    "mergeErrors": ("merge_errors", "The source ordering and precedence of the error merge have no verified translation."),
}


def require(condition, code, message, resource):
    if not condition:
        raise ProfileRefusal(code, message, resource)


def tag(node):
    return LVheap.tagEnToName(node.tagEn, node.parent)


def kind(node):
    value = node.attribs.get(ATTR_CLASS)
    return LVheap.classEnToName(value) if value is not None else None


def children(node, name):
    return [child for child in node.childs
            if child.getScopeInfo() != LVheap.NODE_SCOPE.TagClose and tag(child) == name]


def field(node, name, resource, optional=False):
    matches = children(node, name)
    require(len(matches) == 1 or optional and not matches, "heap_field",
            f"Expected one readable '{name}' field.", resource)
    return matches[0] if matches else None


def items(node, resource):
    values = children(node, "SL__arrayElement")
    require(node.attribs.get(ATTR_COUNT) == len(values), "heap_list",
            "The declared heap list size does not match its decoded entries.", resource)
    return values


def number(node, name, resource):
    item = field(node, name, resource)
    value = getattr(item, "value", None)
    require(item.format == "inline" and type(value) is int, "heap_integer",
            f"'{name}' is not a decoded integer.", resource)
    return value


def primitive_code(node, resource):
    resource_id = number(node, "primResID", resource)
    # Equal To 0? is primitive index zero. Its LV20 heap omits the zero field.
    if resource_id == 1113 and not children(node, "primIndex"):
        return resource_id, 0
    return resource_id, number(node, "primIndex", resource)


def identity(node, resource):
    uid = node.attribs.get(ATTR_UID)
    require(type(uid) is int and uid > 0, "heap_uid", "An object has no valid UID.", resource)
    return uid


def text(data, resource):
    require(isinstance(data, bytes) and len(data) <= 512 and data.isascii(), "scalar_text",
            "This profile requires ASCII source labels and strings of at most 512 bytes.", resource)
    return data.decode("ascii")


def bounds(x, y, width, height):
    return {"x": x, "y": y, "width": width, "height": height}


def one_section(vi, name):
    block = vi.blocks.get(name)
    require(block is not None and len(block.sections) == 1, "resource_section",
            "Exactly one decoded section is required.", name.decode("ascii"))
    section = next(iter(block.sections.values()))
    require(not section.parse_failed, "resource_section", "The required section did not decode.", name.decode("ascii"))
    return section


def heap_root(vi, resource):
    section = one_section(vi, resource)
    roots = [node for node in section.objects if node.parent is None
             and node.getScopeInfo() != LVheap.NODE_SCOPE.TagClose]
    location = resource.decode("ascii")
    require(len(roots) == 1, "heap_root", "Expected exactly one decoded heap root.", location)
    return roots[0]


def unprojected_node(item):
    category = kind(item)
    if category == "select" and not children(item, "diagramList"):
        return None
    return UNPROJECTED_NODES.get(category)


def diagnostic_label(node, name):
    values = children(node, name)
    if len(values) == 1:
        value = values[0].content
        if isinstance(value, bytes) and len(value) <= 128 and value.isascii():
            value = value.decode("ascii")
            if value.isprintable():
                return value
    return None


def projection_requirement_diagnostics(vi):
    """Attribute unsupported semantics after a projection refusal, without deriving a graph."""
    groups = {}

    def record(family, item, resource, code, message):
        uid = item.attribs.get(ATTR_UID)
        if type(uid) is not int or uid <= 0:
            return
        source = f"{resource}/uid:{uid}"
        diagnostic = groups.setdefault(family, {"code": "labview_import." + code, "resource": source,
                                               "source": source, "message": message, "occurrences": []})
        location = {"uid": uid, "source": source}
        scope = item.parent
        while scope is not None and kind(scope) != "diag":
            scope = scope.parent
        if scope is not None and ATTR_UID in scope.attribs:
            location["diagram_uid"] = scope.attribs[ATTR_UID]
        for field_name, key in (("nodeName", "reference_class"), ("methName", "method")):
            if value := diagnostic_label(item, field_name):
                location[key] = value
        if family == "propNode":
            names = []
            for bindings in children(item, "dcoList"):
                for binding in children(bindings, "SL__arrayElement"):
                    definition = property_definitions.get(binding.attribs.get(ATTR_UID))
                    if definition is None:
                        continue
                    for prop_list in children(definition, "propList"):
                        for prop in children(prop_list, "SL__arrayElement"):
                            if kind(prop) == "propItemInfo" and (name := diagnostic_label(prop, "PropItemName")):
                                names.append(name)
            if names:
                location["property"] = ", ".join(names)
        diagnostic["occurrences"].append(location)

    section = one_section(vi, b"BDHb")
    objects = [item for item in section.objects if item.getScopeInfo() != LVheap.NODE_SCOPE.TagClose]
    property_definitions = {item.attribs[ATTR_UID]: item for item in objects
                            if kind(item) == "propItem" and ATTR_UID in item.attribs}
    for item in objects:
        if requirement := unprojected_node(item):
            record(kind(item), item, "BDHb", *requirement)

    section = one_section(vi, b"FPHb")
    for item in section.objects:
        if item.getScopeInfo() == LVheap.NODE_SCOPE.TagClose or kind(item) != "fPDCO":
            continue
        displays = children(item, "ddo")
        if len(displays) == 1 and kind(displays[0]) == "stdClust":
            record("panel_cluster", item, "FPHb", "panel_cluster",
                   "Front Panel clusters and their saved element types need a verified widget projection.")

    for diagnostic in groups.values():
        diagnostic["count"] = len(diagnostic["occurrences"])
    return list(groups.values())


class Types:
    def __init__(self, vi):
        self.slice = one_section(vi, b"DTHP")
        one_section(vi, b"VCTP")
        self.consolidated = vi.blocks[b"VCTP"]

    def of(self, descriptor, resource):
        heap_id = number(descriptor, "typeDesc", resource)
        require(1 <= heap_id <= self.slice.tdCount, "type_reference", "Heap TypeID is out of range.", resource)
        dtype = self.consolidated.getTopType(self.slice.indexShift + heap_id - 1)
        family = dtype.fullType().name if dtype is not None else "unknown"
        require(family in TYPES, "unsupported_type", f"Scalar type '{family}' is outside this profile.", resource)
        return TYPES[family]


@dataclass(frozen=True)
class SavedNaN:
    bits: int


def constant_value(descriptor, dtype, location):
    data = field(descriptor, "ConstValue", location).content
    # The saved binary64 can use a different payload from the host's quiet NaN.
    if dtype == "f64" and isinstance(data, bytes) and len(data) == 8 and math.isnan(struct.unpack(">d", data)[0]):
        return SavedNaN(int.from_bytes(data, "big"))
    return diagram_constant_value(data, dtype, location)


def diagram_constant_value(data, dtype, location):
    if dtype == "f64":
        if data == bytes.fromhex("7ff0000000000000"):
            return "Infinity"
        if data == bytes.fromhex("fff0000000000000"):
            return "-Infinity"
    return decode_constant_value(data, dtype, location)


def decode_constant_value(data, dtype, location):
    require(isinstance(data, bytes), "constant_payload", "A constant has no readable data bytes.", location)
    # LV20 can append a NUL to the all-zero heap literal, including an empty
    # string's 32-bit length. Leave non-zero or differently sized data strict.
    width = 4 if dtype == "string" else 1 if dtype == "bool" else int(dtype[1:]) // 8 if dtype in TYPES.values() else 0
    if width and data == bytes(width + 1):
        data = data[:width]
    if dtype == "string":
        require(len(data) >= 4 and int.from_bytes(data[:4], "big") == len(data) - 4,
                "constant_payload", "The stored string length does not match its data.", location)
        return text(data[4:], location)
    if dtype == "bool":
        require(data in (b"\x00", b"\x01"), "constant_payload", "Invalid Boolean constant.", location)
        return data == b"\x01"
    require(len(data) * 8 == int(dtype[1:]), "constant_payload", "The scalar has an invalid byte width.", location)
    if dtype[0] != "f":
        return int.from_bytes(data, "big", signed=dtype[0] == "i")
    value = struct.unpack(">f" if dtype == "f32" else ">d", data)[0]
    require(math.isfinite(value), "constant_payload", "Non-finite floating constants are outside the profile.", location)
    return value


def initial_value(dtype):
    if dtype == "string":
        return ""
    if dtype == "bool":
        return False
    # The common widget codec serializes intrinsic zero as the JSON number 0
    # even for DBL. The explicit widget type still retains its F64 meaning.
    return 0


def convert_constant(uid, dtype, value, x, y):
    family = "numeric" if dtype not in ("string", "bool") else dtype
    if family == "bool":
        token = str(value).lower()
        primitive = f"frog.studio.boolean.{token}_constant"
    elif family == "string":
        token = value
        primitive = "frog.studio.string.constant"
    elif dtype == "f64" and value in ("Infinity", "-Infinity"):
        token = value
        sign = "positive" if value == "Infinity" else "negative"
        primitive = f"frog.studio.numeric.other_constants.{sign}_infinity"
    else:
        token = repr(value)
        primitive = "frog.studio.numeric.numeric_constant"
    return {"id": f"lv-constant-{uid}", "kind": "primitive", "type": primitive, "value_type": dtype,
            "text": token, "label_visible": False, "layout": bounds(x, y, 76, 29.75)}


def saved_bad_node(vi):
    # The saved flag is independent of the current type descriptor. A
    # positive translation alone cannot establish that the NI node runs.
    from pylabview.LVinstrument import VI_EXEC_FLAGS
    version = vi.blocks.get(b"LVSR")
    if version is not None and len(version.sections) == 1:
        section = version.sections[version.active_section_num]
        if not section.parse_failed and section.execFlags & VI_EXEC_FLAGS.BadNode.value:
            return "LabVIEW saved an invalid node. Check the source VI error list and save a valid VI before importing for execution."
    return None


def project(vi, source, source_sha256, *, companions=None):
    document, mapping = _project_dataflow(vi, source, source_sha256, companions)
    if issue := saved_bad_node(vi):
        raise ProfileRefusal("source_bad_node", issue, "LVSR")
    if "presentation" not in mapping:
        from import_labview_bundle import member_presentation

        presentation, evidence, _ = member_presentation(vi, document["frontPanel"]["widgets"], source.stem)
        document.update(presentation)
        mapping["presentation"] = evidence
    return document, mapping


def _project_dataflow(vi, source, source_sha256, companions=None):
    diagram = field(heap_root(vi, b"BDHb"), "root", "BDHb")
    require(kind(diagram) == "diag", "diagram_root", "A source diagram is required.", "BDHb")
    plane = items(field(diagram, "zPlaneList", "BDHb"), "BDHb")
    definitions = {identity(item, "BDHb/zPlaneList"): item for item in plane if kind(item) is not None}
    root_nodes = items(field(diagram, "nodeList", "BDHb"), "BDHb")
    physical = [definitions.get(identity(item, "BDHb/nodeList"), item) if kind(item) is None else item
                for item in root_nodes]
    if len(physical) == 1 and kind(physical[0]) == "sRN" and plane and not items(field(diagram, "signalList", "BDHb"), "BDHb"):
        terms = items(field(physical[0], "termList", "BDHb"), "BDHb")
        if terms and all(kind(term) == "fPTerm" for term in terms):
            return _project_unwired_panel(vi, source, source_sha256, plane, terms)
    if (vi.getFileVersion()["major"] == 20 and sorted(kind(item) or "" for item in physical)
            == ["mergeErrors", "prim", "prim", "prim", "sRN", "whileLoop", "whileLoop"]):
        from import_labview_editable import BindingTypes, decode_source_diagram, project_editable
        from import_labview_queued import qualify

        documents, mapping = project_editable(source, vi)
        require(len(documents) == 1, "queue_bundle", "Expected one queued VI.", "LIvi")
        document = documents[vi_document_path(source)]
        try:
            qualify(document, mapping, decode_source_diagram(vi), BindingTypes(vi))
        except ProfileRefusal:
            raise
        except (AttributeError, LookupError, TypeError, ValueError) as error:
            raise ProfileRefusal("queue_event_profile", "Incomplete queued event descriptor.", "BDHb") from error
        mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
        return document, mapping
    from import_labview_heap_graph import EXPANDABLE_NODES, flags
    # The standalone variants have their own checked connector and constant
    # profile below. The indexed view and mixed graphs use the heap decoder.
    expandable = EXPANDABLE_NODES - {"nMux"}
    operators = [item for item in physical if kind(item) != "sRN"]
    if (len(operators) == 1 and kind(operators[0]) == "cABuild"
            and flags(operators[0], "BDHb/nodeList") in (0, 0x10000)):
        expandable = expandable - {"cABuild"}
    if ((not operators and len(physical) == 1 and any(kind(o) == "label" for o in plane))
            or (2 <= len(operators) < 64 and all(kind(o) in ("cpdArith", "prim", "nMux", "demux", "aIndx", "aBuild") for o in operators)
                and any(kind(o) == "prim" and children(o, "primResID") and children(o, "primIndex")
                        and primitive_code(o, "BDHb/nodeList") == (8003, 348) for o in operators))
            or (3 <= len(operators) < 64 and
                {kind(o) for o in operators} == {"prim", "aIndx", "aBuild"})
            or (3 <= len(operators) < 64 and {kind(o) for o in operators} == {"prim", "aBuild"}
                and any(kind(o) == "prim" and primitive_code(o, "BDHb") == (1211, 46) for o in operators))
            or (len(operators) == 1 and kind(operators[0]) == "select")
            or {"select", "aIndx"} <= {kind(item) for item in operators} <= {"select", "aIndx", "prim"}):
        from import_labview_editable import project_editable
        documents, mapping = project_editable(source, vi)
        if len(documents) == 1 and mapping.get("execution_profile") in {
                "labview-boolean-event-factory-v1", "labview-array-real-cases-v1", "labview-scalar-field-v1", "labview-variant-field-v1",
                "labview-vector-field-v1", "labview-real-vector-expression-v1"}:
            mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
            return documents[vi_document_path(source)], mapping
    # Expandable functions carry their saved operand identities in the heap,
    # even when the enclosing diagram has no loop or sequence.
    if any(kind(item) in ("flatSequence", "forLoop") for item in plane) or any(
            kind(item) in {"exprNode", "fBox"} or kind(item) in expandable for item in physical) or any(
            kind(item) == "prim" and primitive_code(item, "BDHb")
            in {(1053, 106), (1201, 73)} for item in physical):
        from import_labview_heap_graph import decode_graph
        from import_labview_structured import project as project_structured

        return project_structured(decode_graph(vi), source, source_sha256)
    operations = [kind(item) for item in operators]
    if not operations and any(td.nested is not None and getattr(td.nested.fullType(), "name", "") == "UnitFloatExt"
                              for td in one_section(vi, b"VCTP").content):
        from import_labview_editable import project_editable
        documents, mapping = project_editable(source, vi)
        if mapping.get("execution_profile") == "labview-physical-constant-v1":
            mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
            return documents[vi_document_path(source)], mapping
    if operations in (["propNode"], ["invokeNode"], ["cABuild"], ["xNode"]):
        from import_labview_editable import project_editable
        documents, mapping = project_editable(source, vi)
        if mapping.get("execution_profile") in ("labview-application-kind-v1", "labview-application-restart-v1", "labview-cluster-array-v1",
                                                "labview-regex-xnode-v1"):
            mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
            return documents[vi_document_path(source)], mapping
    if operations in (["polyIUse"], ["iUse"]):
        from import_labview_bundle import is_calibration_link, is_checksum_link, is_math_link, is_random_range_link
        from import_labview_interfaces import read_dependencies
        if any(is_math_link(link) or is_checksum_link(link) or is_calibration_link(link) or is_random_range_link(link)
               for link in read_dependencies(vi, b"LIbd")):
            from import_labview_editable import project_editable
            documents, mapping = project_editable(source, vi)
            if len(documents) == 1 and mapping.get("execution_profile") in (
                    "labview-native-math-library-v1", "labview-byte-array-checksum-v1", "labview-random-range-v1",
                    "labview-sgl-calibration-v1", "labview-waveform-calibration-v1"):
                mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
                return documents[vi_document_path(source)], mapping
    if companions is not None and operations == ["polyIUse"]:
        from import_labview_bundle import (is_matrix_conversion_link,
                                           is_spreadsheet_link, is_xml_file_link)
        from import_labview_interfaces import read_dependencies

        links = read_dependencies(vi, b"LIbd")
        if any(is_spreadsheet_link(link)
               or is_xml_file_link(link) for link in links):
            from import_labview_editable import project_editable
            documents, mapping = project_editable(source, vi)
            if mapping.get("execution_profile") in ("labview-file-spreadsheet-dbl-v1", "labview-xml-file-v1"):
                mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
                return documents[vi_document_path(source)], mapping
        if any(is_matrix_conversion_link(link) for link in links):
            from import_labview_editable import project_editable
            documents, mapping = project_editable(source, vi)
            if mapping.get("execution_profile") == "labview-static-call-dispatch-v1":
                root = documents.pop(vi_document_path(source))
                require(len(documents) == 1, "matrix_member", "The conversion needs one concrete member.", "LIbd")
                companions.update(documents)
                mapping.update(profile="labview-real-matrix-conversion-v1", source_sha256=source_sha256,
                               library_documents=[p.as_posix() for p in documents])
                return root, mapping
    if operations == ["iUse"]:
        from import_labview_bundle import (
            is_embedded_instance_dependency, is_native_library_dependency, is_simple_error_handler_link,
        )
        from import_labview_interfaces import read_dependencies
        if any(is_native_library_dependency(link) or is_embedded_instance_dependency(link) or is_simple_error_handler_link(link)
               for link in read_dependencies(vi, b"LIbd")):
            from import_labview_editable import project_editable
            documents, mapping = project_editable(source, vi)
            if companions is not None and mapping.get("execution_profile") == "labview-static-call-dispatch-v1":
                root = documents.pop(vi_document_path(source))
                from import_labview_editable import walk_nodes
                direct = [Path(n["call"]["document_path"]) for n in root["diagram"]["nodes"] if n["kind"] == "frog_call"]
                require(len(direct) == 1 and direct[0] in documents, "embedded_instance",
                        "Expected one directly referenced saved library member.", "VINS")
                indirect = {direct[0].parent / n["call"]["document_path"]
                            for n in walk_nodes(documents[direct[0]]["diagram"]) if n["kind"] == "frog_call"}
                classes = {Path(cls["path"]) for cls in root.get("classes", ())}
                for member in {direct[0]} | indirect:
                    require(member in documents and documents[member].get("format") == "frog.document.draft",
                            "embedded_instance", "The saved library member has an unresolved FROG dependency.", "VINS")
                    classes.update(member.parent / cls["path"] for cls in documents[member].get("classes", ()))
                require(set(documents) == {direct[0]} | indirect | classes and direct[0] not in indirect
                        and all(documents[p].get("format") == "frog.class" for p in classes)
                        and all(not any(n["kind"] == "frog_call" for n in walk_nodes(documents[p]["diagram"]))
                                for p in indirect),
                        "embedded_instance", "The saved library member has an unresolved dependency.", "VINS")
                companions.update(documents)
                profile = "labview-embedded-default-comparison-v1" if classes else "labview-embedded-numeric-library-v1"
                mapping.update(profile=profile, source_sha256=source_sha256,
                               library_documents=[p.as_posix() for p in documents])
                return root, mapping
            if mapping.get("execution_profile") in ("labview-string-library-v1", "labview-clear-errors-v1",
                                                    "labview-set-library-v1", "labview-array-element-update-v1", "labview-array-shuffle-v1",
                                                    "labview-array-remove-duplicates-v1",
                                                    "labview-array-sort-2d-v1",
                                                    "labview-rgb-to-color-v1", "labview-color-to-rgb-v1", "labview-path-library-v1",
                                                    "labview-simple-error-handler-v1", "labview-file-library-v1",
                                                    "labview-synchronization-library-v1", "labview-variant-information-v1"):
                mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
                return documents[vi_document_path(source)], mapping
    scalar_merge = operations == ["mergeErrors"]
    if operations == ["uCast"]:
        from import_labview_editable import project_editable
        documents, mapping = project_editable(source, vi)
        if mapping.get("execution_profile") == "labview-physical-unit-conversion-v1":
            mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
            return documents[vi_document_path(source)], mapping
    if operations == ["prim"]:
        from import_labview_editable import FIXED_POINT_PRIMITIVES, project_editable

        primitive = next(item for item in physical if kind(item) == "prim")
        primitive_id = primitive_code(primitive, "BDHb")
        scalar_profile = None
        if primitive_id in FIXED_POINT_PRIMITIVES:
            scalar_profile = "labview-fixed-point-v1"
        elif primitive_id == (1154, 67):
            scalar_profile = "labview-extended-complex-v1"
        elif primitive_id == (1149, 64):
            scalar_profile = "labview-extended-real-v1"
        elif primitive_id == (1079, 116):
            scalar_profile = "labview-physical-unit-conversion-v1"
        if scalar_profile:
            documents, mapping = project_editable(source, vi)
            if (mapping.get("execution_profile") == scalar_profile or
                    (primitive_id == (1079, 116) and mapping.get("execution_profile") == "labview-numeric-coerce-to-type-v1")):
                mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
                return documents[vi_document_path(source)], mapping
    if operations == ["prim"] and any(kind(item) == "prim" and primitive_code(item, "BDHb") in {(1165, 524), (24202, 156), (8401, 154)}
                                       for item in physical):
        from import_labview_editable import project_editable
        documents, mapping = project_editable(source, vi)
        if mapping.get("execution_profile") in {"labview-unflatten-u16-from-string-v1", "labview-unflatten-cluster-v1"}:
            mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
            return documents[vi_document_path(source)], mapping
    if scalar_merge or ({kind(item) for item in physical} <= {"sRN", "prim", "nMux", "mergeErrors"} and any(
            kind(item) == "prim" and primitive_code(item, "BDHb")
            in {(1168, 161), (1999, 305), (2076, 498), (2402, 335), (8011, 350), (8016, 455),
                (8070, 404), (8080, 413), (9108, 479), (9113, 485)} for item in physical)):
        from import_labview_editable import project_editable
        documents, mapping = project_editable(source, vi)
        if mapping.get("execution_profile"):
            mapping.update(profile=mapping["execution_profile"], source_sha256=source_sha256)
            return documents[vi_document_path(source)], mapping
        if scalar_merge:
            raise ProfileRefusal("merge_errors", "The error merge has an unverified input, ordering or connection.", "BDHb")
        if [kind(item) for item in physical if kind(item) != "sRN"] != ["prim"]:
            raise ProfileRefusal("queue_service", "The Queue wrapper has unverified operations, bindings or defaults.", "BDHb")
        from import_labview_heap_graph import decode_graph
        from import_labview_structured import project as project_structured
        return project_structured(decode_graph(vi), source, source_sha256)
    if any(kind(item) in {"nMux", "printf", "scanf"} for item in physical):
        from import_labview_heap_graph import decode_graph
        from import_labview_structured import project as project_structured
        return project_structured(decode_graph(vi), source, source_sha256)
    for item in physical:
        requirement = unprojected_node(item)
        if requirement is not None:
            code, message = requirement
            raise ProfileRefusal(code, message, f"BDHb/uid:{identity(item, 'BDHb/nodeList')}")
    if operations == ["eventRegNode"]:
        from import_labview_editable import (BindingTypes, UNCONFIGURED_REGISTRATION_MESSAGE,
                                             decode_source_diagram, register_user_event)

        # Inspect the saved row with the same type and wiring checks as the editor.
        # A configured or unsupported row keeps the normal profile refusal.
        uid = identity(operators[0], "BDHb/nodeList")
        graph = decode_source_diagram(vi)
        node = graph.nodes.get(uid)
        if node is not None and node.diagram == graph.root and not graph.issues:
            wired = {term for signal in graph.signals.values() for term in signal.endpoints}
            registration = register_user_event(node, graph, BindingTypes(vi), wired)
            if registration and registration[0]["studio_event_registration_rows"][0]["event_kind"] == "none":
                raise ProfileRefusal("event_registration_unconfigured", UNCONFIGURED_REGISTRATION_MESSAGE,
                                     f"BDHb/uid:{uid}")
    require(len(physical) <= 2 and sum(kind(item) == "sRN" for item in physical) == 1
            and all(kind(item) in ("sRN", "prim") for item in physical),
            "diagram_topology", "Expected a standalone root with at most one scalar primitive.", "BDHb/nodeList")
    # Use the same default-value reader, NI parameter identities and typed
    # operations as the corresponding graph inside a sequence or loop.
    from import_labview_heap_graph import decode_graph
    from import_labview_structured import project as project_structured

    graph = decode_graph(vi)
    signals = graph.diagrams[graph.root].signals
    endpoints = [uid for signal in signals for uid in (signal.source, *signal.targets)]
    from import_labview_structured import OPTIONAL_STANDALONE_SLOTS
    required = {uid for uid, term in graph.terms.items()
                if (term.parameter or 0) not in OPTIONAL_STANDALONE_SLOTS.get(graph.nodes[term.owner].primitive, ())}
    require(len(endpoints) == len(set(endpoints)) and required <= set(endpoints) <= graph.terms.keys(),
            "signal_coverage", "Each required standalone terminal must belong to exactly one saved signal.", "BDHb/signalList")
    document, mapping = project_structured(graph, source, source_sha256)
    mapping.update(profile="labview-standalone-scalar-v1", scope="Editable standalone scalar dataflow.")
    return document, mapping


def _project_unwired_panel(vi, source, source_sha256, plane, terms):
    """An unwired panel returns immediately, preserving each control and indicator."""
    from import_labview_bundle import member_presentation
    from import_labview_editable import project_document
    from import_labview_panel import project_panel
    from import_labview_source_diagram import decode_source_diagram

    graph = decode_source_diagram(vi)
    widgets, issues = project_panel(vi)
    # A LabVIEW grouper belongs to front-panel editing. Each grouped DCO
    # must still be accounted for by the terminal checks below.
    groups = [issue for issue in issues if issue.get("kind") == "grouper"]
    issues = [issue for issue in issues if issue.get("kind") != "grouper"]
    terminal_ids = {identity(term, "BDHb") for term in terms}
    widget_ids = {identity(field(term, "dco", "BDHb"), "BDHb") for term in terms}
    require(not issues and not graph.issues and len(graph.diagrams) == 1 and len(graph.nodes) == 1
            and not graph.signals and len(terms) == len(terminal_ids) == len(widget_ids) == len(plane)
            and terminal_ids == graph.terminals.keys() == {identity(obj, "BDHb") for obj in plane}
            and widget_ids == widgets.keys() == graph.bindings.keys(),
            "panel_coverage", "The unwired terminals and saved panel controls do not match exactly.", "BDHb")
    document, mapping, regions = project_document(source, vi, widgets, issues, {}, graph, vi_document_path(source))
    presentation, evidence, problems = member_presentation(vi, list(widgets.values()), source.stem)
    require(not regions and not mapping["notes"] and not problems
            and len(document["diagram"]["nodes"]) == len(terms)
            and all(node["kind"] == "widget_value" for node in document["diagram"]["nodes"]),
            "panel_coverage", "A panel object or connector has unverified semantics.", "FPHb")
    document.update(presentation)
    mapping.update(profile="labview-unwired-panel-v1", presentation=evidence, source_sha256=source_sha256)
    if groups:
        mapping["panel_groups"] = groups
    return document, mapping
