# SPDX-License-Identifier: Apache-2.0
"""Project decoded LabVIEW structures into editable FROG Draft regions."""

import ast
from dataclasses import dataclass
import json
import math
import re

from import_labview_profile import SavedNaN, bounds, convert_constant, initial_value, require


# A primitive is identified by its two NI IDs, never by the VI filename.
# These parameter lists describe the saved DBL overloads in NI slot order.
REAL_MATH = {
    (1202, 74): ("math.trigonometric.tan", ("x",)),
    (1204, 75): ("math.trigonometric.csc", ("x",)),
    (1203, 76): ("math.trigonometric.sec", ("x",)),
    (1205, 77): ("math.trigonometric.cot", ("x",)),
    (1206, 78): ("math.trigonometric.asin", ("x",)),
    (1207, 79): ("math.trigonometric.acos", ("x",)),
    (23050, 508): ("math.trigonometric.acsc", ("x",)),
    (23051, 509): ("math.trigonometric.asec", ("x",)),
    (23052, 510): ("math.trigonometric.acot", ("x",)),
    (1227, 87): ("math.trigonometric.sinc", ("x",)),
    (1214, 81): ("math.hyperbolic.sinh", ("x",)),
    (1215, 82): ("math.hyperbolic.cosh", ("x",)),
    (1216, 83): ("math.hyperbolic.tanh", ("x",)),
    (1217, 84): ("math.hyperbolic.asinh", ("x",)),
    (1218, 85): ("math.hyperbolic.acosh", ("x",)),
    (1219, 86): ("math.hyperbolic.atanh", ("x",)),
    (23053, 511): ("math.hyperbolic.csch", ("x",)),
    (23054, 512): ("math.hyperbolic.sech", ("x",)),
    (23055, 513): ("math.hyperbolic.coth", ("x",)),
    (23056, 514): ("math.hyperbolic.acsch", ("x",)),
    (23057, 515): ("math.hyperbolic.asech", ("x",)),
    (23058, 516): ("math.hyperbolic.acoth", ("x",)),
    (1209, 47): ("math.exponential.natural_logarithm", ("x",)),
    (1222, 48): ("math.exponential.exponential_minus_one", ("x",)),
    (1221, 49): ("math.exponential.natural_logarithm_plus_one", ("x",)),
    (1212, 50): ("math.exponential.power_of_10", ("x",)),
    (1210, 51): ("math.exponential.logarithm_base_10", ("x",)),
    (1223, 52): ("math.exponential.power_of_2", ("x",)),
    (1225, 53): ("math.exponential.logarithm_base_2", ("x",)),
    (1213, 89): ("math.exponential.power_of_x", ("x", "y")),
    (1224, 90): ("math.exponential.logarithm_base_x", ("x", "y")),
    (23062, 520): ("math.exponential.y_th_root_of_x", ("x", "y")),
}


# Slot numbers are NI parameter identities. Optional, unwired NI parameters
# can look like output terminals in termList. The DCO carries their actual direction.
SCALAR_PORTS = {
    **{key: (op, ("result",), args) for key, (op, args) in REAL_MATH.items()},
    (1151, 65): ("numeric.conversion.to_csg", ("result",), ("value",)),
    (1152, 66): ("numeric.conversion.to_cdb", ("result",), ("value",)),
    (1302, 165): ("structures.wait", ("millisecond_timer_value",), ("milliseconds_to_wait",)),
    (1327, 166): ("structures.wait_until_next", ("millisecond_timer_value",), ("millisecond_multiple",)),
    (1077, 31): ("path.to_string", ("result",), ("value",)),
    (1309, 134): ("timestamp.to_date_time", ("date_time_rec",), ("to_utc", "time_stamp")),
    (1308, 133): ("timestamp.from_date_time", ("time_stamp",), ("is_utc", "date_time_rec")),
    (1538, 120): ("string.search_split", ("offset_of_match", "match_and_rest", "substring_before_match"),
                  ("offset", "search_string", "value")),
    (1083, 380): ("synchronization.first_call", ("result",), ()),
    (23061, 519): ("numeric.complex.polar_to_real_imaginary", ("im", "re"), ("theta", "r")),
    (23060, 518): ("numeric.complex.real_imaginary_to_polar", ("theta", "r"), ("im", "re")),
    (1171, 115): ("numeric.data_manipulation.join_numbers", ("result",), ("lo", "hi")),
    (1606, 144): ("numeric.data_manipulation.rotate_left_with_carry", ("value_out", "carry_out"), ("value_in", "carry")),
    (1607, 145): ("numeric.data_manipulation.rotate_right_with_carry", ("value_out", "carry_out"), ("value_in", "carry")),
    (1082, 102): ("numeric.data_manipulation.rotate", ("result",), ("x", "y")),
    (1162, 70): ("numeric.data_manipulation.swap_bytes", ("result",), ("x",)),
    (1163, 71): ("numeric.data_manipulation.swap_words", ("result",), ("x",)),
    (1074, 107): ("numeric.scale_power_two", ("result",), ("x", "n")),
    (1903, 210): ("numeric.add_array_elements", ("result",), ("value",)),
    (1156, 61): ("numeric.conversion.to_u64", ("result",), ("value",)),
    (1140, 54): ("numeric.conversion.to_i8", ("result",), ("value",)),
    (1141, 55): ("numeric.conversion.to_i16", ("result",), ("value",)),
    (1142, 56): ("numeric.conversion.to_i32", ("result",), ("value",)),
    (1155, 57): ("numeric.conversion.to_i64", ("result",), ("value",)),
    (1144, 59): ("numeric.conversion.to_u16", ("result",), ("value",)),
    (1146, 62): ("numeric.conversion.to_sgl", ("result",), ("value",)),
    (1147, 63): ("numeric.conversion.to_dbl", ("result",), ("value",)),
    (1200, 72): ("math.trigonometric.sin", ("result",), ("x",)),
    (1211, 46): ("math.exponential.exponential", ("result",), ("x",)),
    (1503, 119): ("string.subset", ("result",), ("length", "offset", "value")),
    (1502, 26): ("string.length", ("result",), ("value",)),
    (1906, 214): ("array.rotate_1d", ("result",), ("array", "offset")),
    (1908, 215): ("array.split_1d", ("after", "before"), ("index", "array")),
    (1905, 205): ("array.interpolate_1d", ("result",), ("index", "array")),
    (1909, 204): ("array.threshold_1d", ("index",), ("start_index", "threshold", "array")),
    (1901, 208): ("array.search_1d", ("index",), ("start_index", "value", "array")),
    (1145, 60): ("numeric.conversion.to_u32", ("result",), ("value",)),
    (1143, 58): ("numeric.conversion.to_u8", ("result",), ("value",)),
    (1081, 101): ("numeric.data_manipulation.logical_shift", ("result",), ("x", "y")),
    (1063, 98): ("boolean.xor", ("result",), ("a", "b")),
    (1061, 94): ("boolean.and", ("result",), ("a", "b")),
    (1062, 96): ("boolean.or", ("result",), ("b", "a")),
    (1071, 95): ("boolean.nand", ("result",), ("b", "a")),
    (1072, 97): ("boolean.nor", ("result",), ("b", "a")),
    (1073, 99): ("boolean.xnor", ("result",), ("b", "a")),
    (1080, 100): ("boolean.implies", ("result",), ("b", "a")),
    (1911, 213): ("boolean.and_array_elements", ("result",), ("value",)),
    (1910, 212): ("boolean.or_array_elements", ("result",), ("value",)),
    (1064, 29): ("boolean.not", ("result",), ("in",)),
    (1208, 80): ("math.trigonometric.atan", ("result",), ("x",)),
    (1228, 93): ("math.trigonometric.atan2", ("result",), ("x", "y")),
    (1188, 24): ("string.to_upper", ("result",), ("value",)),
    (1189, 25): ("string.to_lower", ("result",), ("value",)),
    (1537, 27): ("string.reverse", ("result",), ("value",)),
    (1536, 28): ("string.rotate", ("result",), ("value",)),
    (1511, 122): ("string.append_true_false", ("result",), ("selector", "false_string", "true_string", "value")),
    (1608, 148): ("array.conversion.string_to_byte_array", ("array",), ("string",)),
    (1609, 149): ("array.conversion.byte_array_to_string", ("string",), ("array",)),
    (1904, 211): ("numeric.multiply_array_elements", ("result",), ("value",)),
    (1104, 111): ("comparison.less_or_equal", ("result",), ("y", "x")),
    (1105, 112): ("comparison.not_equal", ("result",), ("y", "x")),
    (1113, 0): ("comparison.equal_zero", ("result",), ("x",)),
    (1114, 1): ("comparison.greater_or_equal_zero", ("result",), ("x",)),
    (1115, 2): ("comparison.less_or_equal_zero", ("result",), ("x",)),
    (1116, 3): ("comparison.not_equal_zero", ("result",), ("x",)),
    (1117, 4): ("comparison.greater_zero", ("result",), ("x",)),
    (1118, 5): ("comparison.less_zero", ("result",), ("x",)),
    (1112, 6): ("comparison.empty_string_or_path", ("result",), ("x",)),
    (1119, 7): ("comparison.decimal_digit", ("result",), ("x",)),
    (1123, 8): ("comparison.hex_digit", ("result",), ("x",)),
    (1129, 9): ("comparison.octal_digit", ("result",), ("x",)),
    (1125, 11): ("comparison.white_space", ("result",), ("x",)),
    (1128, 13): ("comparison.not_a_number_path_refnum", ("result",), ("x",)),
    (1102, 109): ("comparison.equal", ("result",), ("y", "x")),
    (1111, 114): ("comparison.less", ("result",), ("y", "x")),
    (1167, 69): ("numeric.conversion.boolean_to_integer", ("result",), ("value",)),
    (1180, 14): ("string.conversion.number_to_decimal_string", ("result",), ("width", "value")),
    (1184, 20): ("string.conversion.decimal_string_to_number", ("result", "offset_past_number"),
                 ("default_value", "offset", "value")),
    (3913, 453): ("string.replace_substring", ("replaced_substring", "result"), ("length", "offset", "substring", "value")),
    (1516, 136): ("structures.select", ("result",), ("false", "select", "true")),
    (1108, 117): ("numeric.max_min", ("min", "max"), ("y", "x")),
    (1078, 32): ("path.from_string", ("result",), ("value",)),
    (1419, 193): ("path.compose", ("result",), ("name_or_relative_path", "base_path")),
    (1809, 139): ("array.size", ("size",), ("array",)),
    (1814, 146): ("array.conversion.number_to_boolean_array", ("array",), ("number",)),
    (1815, 147): ("array.conversion.boolean_array_to_number", ("number",), ("array",)),
    (1127, 118): ("numeric.in_range", ("in_range", "coerced"), ("lower_limit", "x", "upper_limit")),
    (1120, 206): ("array.sort_1d", ("result",), ("array",)),
    (1900, 207): ("array.reverse_1d", ("result",), ("array",)),
    (1169, 162): ("array.conversion.cluster_to_array", ("array",), ("cluster",)),
    (8201, 371): ("variant.to_variant", ("variant",), ("data",)),
    (1103, 110): ("comparison.greater_or_equal", ("result",), ("y", "x")),
}

# For these primitives NI mixes input and output indices in the serialized DCO list.
OPTIONAL_STANDALONE_SLOTS = {
    (1164, 523): {0, 2, 8, 9, 10},
    (3914, 454): {1, 2, 3, 7, 8, 9, 10, 11, 15},
}

MIXED_PORTS = {
    (1510, 124): ("string.append_multiline", ("result", "line_index", "value", "initial_string"), {0}),
    (1170, 30): ("numeric.data_manipulation.split_number", ("x", "hi", "lo"), {1, 2}),
    (1150, 68): ("numeric.data_manipulation.mantissa_exponent", ("number", "mantissa", "exponent"), {1, 2}),
    (1907, 203): ("array.max_min", ("array", "max", "max_index", "min", "min_index"), {1, 2, 3, 4}),
    (1535, 128): ("string.match_pattern", ("value", "regular_expression", "offset", "before_substring",
                   "match_substring", "after_substring", "offset_past_match"), {3, 4, 5, 6}),
    (1420, 194): ("path.decompose", ("path", "stripped_path", "name"), {1, 2}),
    (1423, 197): ("path.to_string_array", ("path", "relative", "array"), {1, 2}),
    (1422, 196): ("path.from_string_array", ("array", "relative", "path"), {2}),
    (8507, 538): ("array.matrix.size", ("matrix", "rows", "columns"), {1, 2}),
    (8508, 539): ("array.matrix.reshape", ("result", "columns", "rows", None, "matrix"), {0}),
    (8509, 540): ("array.matrix.transpose", ("result", "matrix"), {0}),
    (1166, 160): ("numeric.data_manipulation.adapt_to_type", ("x", "type", "result"), {2}),
}


# NI's parameter identities are stable even where an output is above a lower
# numbered output on the diagram. The last field is the slot's expected type.
MAP_PRIMITIVES = {
    (2456, 582): ("collection.map.insert", {1: ("value_unchanged", True, "bool"),
        2: ("key_already_included", True, "bool"), 3: ("map_out", True, "map"), 9: ("value", False, "value"),
        10: ("key", False, "key"), 11: ("map", False, "map")}),
    (2457, 583): ("collection.map.remove", {1: ("value", True, "value"),
        2: ("key_not_found", True, "bool"), 3: ("map_out", True, "map"),
        10: ("key", False, "key"), 11: ("map", False, "map")}),
    (2458, 584): ("collection.map.look", {1: ("value", True, "value"), 2: ("key_not_found", True, "bool"),
        9: ("default", False, "value"), 10: ("key", False, "key"), 11: ("map", False, "map")}),
    (2459, 585): ("collection.map.extrema", {1: ("min_key", True, "key"),
        3: ("max_key", True, "key"), 11: ("map", False, "map")}),
}

SET_PRIMITIVES = {
    (2450, 576): ("collection.size", {0: ("size", True, "i32"), 1: ("collection", False, "set")}),
    (2451, 577): ("collection.empty", {0: ("empty", True, "bool"), 1: ("collection", False, "set")}),
    (2452, 578): ("collection.set.insert", {2: ("already_included", True, "bool"), 3: ("set_out", True, "set"),
                                        10: ("element", False, "element"), 11: ("set", False, "set")}),
    (2453, 579): ("collection.set.remove", {2: ("not_included", True, "bool"), 3: ("set_out", True, "set"),
                                        10: ("element", False, "element"), 11: ("set", False, "set")}),
    (2454, 580): ("collection.set.contains", {3: ("included", True, "bool"), 10: ("element", False, "element"),
                                          11: ("set", False, "set")}),
    (2455, 581): ("collection.set.extrema", {1: ("min", True, "element"), 3: ("max", True, "element"),
                                         11: ("set", False, "set")}),
}


OPERATIONS = {
    # Input type, result type and NI parameter indices from the saved function.
    # Binary primitive parameters 1 and 2 designate y and x respectively.
    (1300, 131): ("frog.studio.structures.tick_count", "structures.tick_count", "u32", "u32", ()),
    (1902, 209): ("frog.studio.array.transpose_2d", "array.transpose_2d", "array<f64,rank=2>",
                  "array<f64,rank=2>", ((1, "array"),)),
    (1050, 103): ("frog.core.add", "numeric.add", "u32", "u32", ((2, "a"), (1, "b"))),
    (1051, 104): ("frog.core.sub", "numeric.subtract", "u32", "u32", ((2, "a"), (1, "b"))),
    (1052, 105): ("frog.core.mul", "numeric.multiply", "f64", "f64", ((1, "a"), (2, "b"))),
    (1053, 106): ("frog.core.div", "numeric.divide", "i32", "f64", ((2, "a"), (1, "b"))),
    (1054, 37): ("frog.core.abs", "numeric.absolute_value", "f64", "f64", ((1, "in"),)),
    (1049, 42): ("frog.math.sign", "numeric.sign", "f64", "f64", ((1, "in"),)),
    (1055, 33): ("frog.math.round", "numeric.round_nearest", "f64", "f64", ((1, "in"),)),
    (1075, 36): ("frog.math.floor", "numeric.round_negative_infinity", "f64", "f64", ((1, "in"),)),
    (1076, 41): ("frog.math.ceil", "numeric.round_positive_infinity", "f64", "f64", ((1, "in"),)),
    (1058, 35): ("frog.studio.numeric.decrement", "numeric.decrement", "f64", "f64", ((1, "in"),)),
    (1069, 39): ("frog.core.neg", "numeric.negate", "f64", "f64", ((1, "in"),)),
    (1059, 38): ("frog.math.reciprocal", "numeric.reciprocal", "f64", "f64", ((1, "in"),)),
    (1060, 40): ("frog.math.sqrt", "numeric.square_root", "f64", "f64", ((1, "in"),)),
    (23059, 517): ("frog.math.square", "numeric.square", "f64", "f64", ((1, "in"),)),
    (1057, 34): ("frog.studio.numeric.increment", "numeric.increment", "i32", "i32", ((1, "in"),)),
    (1201, 73): ("frog.studio.math.trigonometric.cos", "math.trigonometric.cos", "f64", "f64", ((1, "x"),)),
    (1110, 113): ("frog.studio.comparison.greater", "comparison.greater", "u32", "bool", ((2, "x"), (1, "y"))),
}


def matches_operation_types(primitive, inputs, output):
    _, _, dtype, result_type, parameters = OPERATIONS[primitive]
    if primitive == (1110, 113) and output == "array:bool":
        # Element-wise Greater? with a scalar threshold. Parameter IDs keep x and y ordered.
        return sorted(inputs) == ["array:i32", "i32"]
    if primitive == (1050, 103) and output == "array:i32":
        return sorted(inputs) == ["array:i32", "i32"]
    if output in ("array:f64", "array:u32"):
        arithmetic = {(1050, 103), (1051, 104), (1052, 105)}
        if output == "array:f64":
            arithmetic.update({(1053, 106), (1060, 40)})
        leaf = output.split(":")[1]
        return (primitive in arithmetic and len(inputs) == len(parameters)
                and output in inputs and all(t in (leaf, output) for t in inputs))
    if primitive in ((1050, 103), (1051, 104), (1052, 105)):
        if output not in ("i32", "u32", "i64", "u64", "f64"):
            return False
        dtype = result_type = output
    elif primitive == (1902, 209) and output == "array<i32,rank=2>":
        dtype = result_type = output
    elif primitive == (1053, 106) and all(t == "f64" for t in inputs):
        dtype = "f64"
    elif primitive == (1057, 34) and output == "f64":
        dtype = result_type = output
    elif primitive == (1110, 113) and inputs and inputs[0] == "f64":
        dtype = "f64"
    return output == result_type and len(inputs) == len(parameters) and all(t == dtype for t in inputs)


def result_binding(primitive):
    # Arithmetic configuration is attached to the result, including when Divide
    # changes two integral inputs to a double. The trigonometric result is fixed.
    configurable = {(1050, 103), (1051, 104), (1052, 105), (1053, 106), (1057, 34),
                    (1058, 35), (1069, 39), (1059, 38), (1060, 40), (23059, 517)}
    return ("overridableParm", 3) if primitive in configurable else ("parm", None)


def boundary_port(tunnel, direction):
    return f"tunnel:{tunnel}:{direction}"


def wire(id_, start, end):
    return {"id": id_, "from": {"node": start.node, "port": start.name},
            "to": {"node": end.node, "port": end.name}}


def operation(id_, type_, palette, **configuration):
    return {"id": id_, "kind": "primitive", "type": type_, "palette_catalog_id": palette,
            "label_visible": False, **configuration}


def draft_diagram():
    return {"zoom_percent": 100, "nodes": [], "edges": []}


def structure(id_, kind):
    type_ = "structures." + kind
    return {"id": id_, "kind": "structure", "type": "frog.studio." + type_,
            "palette_catalog_id": type_, "structure_type": kind, "label_visible": False,
            "boundary": {"inputs": [], "outputs": []}, "structure_tunnels": [], "regions": []}


def declaration(uid, source):
    if source.panel_declaration is not None:
        from copy import deepcopy
        return deepcopy(source.panel_declaration)
    dtype = source.dtype
    role = source.role
    origin_x = 32 if role == "control" else 350
    id_ = f"lv-widget-{uid}"
    if source.waveform is not None:
        chart = "chart" in source.waveform
        require(dtype == ("f64" if chart else "array:f64") and role == "indicator", "panel_widget",
                "Expected a scalar DBL Chart or rank-one DBL Graph indicator.", f"FPHb/uid:{uid}")
        x, y, right, bottom = source.bounds
        widget = "frog.widgets.waveform_chart" if chart else "frog.widgets.waveform_graph"
        value_type = "f64" if chart else "array<f64>"
        design = {**source.waveform, "datatype": value_type, "typed_initial_data": source.value}
        if chart:
            design.update(datatype_explicit=False, initial_data=[])
        return {"id": id_, "classId": widget, "role": role, "label": source.label,
                "valueType": value_type, "bounds": bounds(x, y, right - x, bottom - y),
                "props": {"label.visible": True, "waveform_graph": design}}
    if dtype.startswith("set<"):
        require(dtype == "set<string>" and source.value == [], "panel_set",
                "The Set display requires a verified element type and empty default.", f"FPHb/uid:{uid}")
        x, y, right, bottom = source.bounds
        return {"id": id_, "classId": "frog.studio.widgets.collection", "role": role, "label": source.label,
                "valueType": dtype, "bounds": bounds(x, y, right - x, bottom - y),
                "props": {"label.visible": True, "collection.state": {"profile": "frog.studio.collection@1",
                    "kind": "set", "comparison_policy": "frog.studio.collection.order@1",
                    "value_type": {"canonical": "string", "choice_kind": "none", "choices": [],
                                     "field_names": [], "children": []}, "data": {"elements": []}}}}
    if dtype.startswith("array:"):
        element = dtype.removeprefix("array:")
        require(element in {"string", "bool", "i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "f32", "f64"}
                and isinstance(source.value, list), "panel_array",
                "This profile requires a rank-one array of numeric or Boolean cells.", f"FPHb/uid:{uid}")
        family = {"bool": "boolean", "string": "string"}.get(element, "numeric")
        element_class = f"frog.widgets.{family}_{role}"
        cell_props = {"label.visible": False}
        if family == "numeric":
            cell_props["data_type.representation"] = element
        elif family == "string":
            cell_props["text.value"] = ""
        template = {"id": f"{id_}.element", "classId": element_class, "role": role,
                    "valueType": element, "bounds": bounds(0, 0, 92, 30),
                    "props": cell_props}
        if family != "string":
            template["state"] = {"value": False if family == "boolean" else 0}
        widget = {"id": id_, "classId": f"frog.widgets.array_{role}", "role": role, "label": source.label,
                  "valueType": f"frog.array<{element},rank=1>", "bounds": bounds(origin_x, 0, 210, 55),
                  "props": {"dimensions.rank": 1, "dimensions.shape": [len(source.value)], "dimensions.allow_resize": True,
                            "index_display.visible": True, "viewport.first_indices": [0],
                            "viewport.visible_counts": [1], "viewport.orientation": "vertical",
                            "label.visible": True, "element.class_id": element_class,
                            "element.value_type": element, "element.role": role, "element.template": template}}
        if source.value:
            widget["props"]["elements"] = [{"indices": [index], "value": value}
                                           for index, value in enumerate(source.value)]
    else:
        family = {"bool": "boolean", "string": "string"}.get(dtype, "numeric")
        widget = {"id": id_, "classId": f"frog.widgets.{family}_{role}", "role": role, "label": source.label,
                  "valueType": dtype, "bounds": bounds(origin_x, 0, 152, 32),
                  "props": {"label.visible": True, "text.value" if family == "string" else "value": source.value}}
        if family == "numeric":
            widget["props"]["data_type.representation"] = dtype
        if family == "string" and isinstance(source.value, dict):
            widget["props"]["display.string.style"] = "hexadecimal"
        if family != "string":
            widget["state"] = {"value": source.value}
    return widget


def empty_array_constant(id_, element, shape=(0,)):
    rank = len(shape)
    string = element == "string"
    return {"id": id_, "kind": "primitive", "type": "frog.studio.string.string_array_constant" if string
            else "frog.studio.numeric.numeric_array_constant", "value_type": element,
            "label_visible": False, "text": "" if string else "0",
            "array_constant": {"rank": rank, "shape": list(shape), "values": [], "first_indices": [0] * rank,
                               "visible_counts": [1] * rank, "cell_size": {"width": 36, "height": 27}}}


QUOTIENT_REMAINDER = ("numeric.quotient_remainder", ("remainder", "quotient"), ("y", "x"))


def append_ports(flags, operands, result, terminals):
    """Map rows in saved DCO order. Do not silently flatten higher-rank inputs."""
    count = len(operands)
    if not 1 <= count <= 32 or len(set((*operands, result))) != count + 1 or len(terminals) != count + 1:
        return None
    by_binding = {binding: (uid, dtype, config, output) for uid, binding, kind, dtype, config, output in terminals
                  if kind == "aBuildDCO"}
    if by_binding.keys() != {*operands, result}:
        return None
    rows = [by_binding[binding] for binding in operands]
    aggregate = by_binding[result]
    array = aggregate[1]
    if array not in ("array<i32>", "array<f64>") or aggregate[2:] != (1, True):
        return None
    scalar = array[6:-1]
    if flags in (None, 0, 0x1000):
        if any(row[1:] != (scalar, 0, False) for row in rows):
            return None
    elif (flags != 0x10000 or count < 2 or not any(row[1] == array for row in rows)
          or any(row[1:] not in ((array, 0x50000, False), (scalar, 0, False)) for row in rows)):
        return None
    return {**{row[0]: ("array_a" if index == 1 else "array_b" if index == 2 else f"input_{index}")
               for index, row in enumerate(rows, 1)}, aggregate[0]: "result"}


def tunnel_type(dtype):
    return f"array<{dtype.removeprefix('array:')}>" if dtype.startswith("array:") else dtype


@dataclass(frozen=True)
class Connector:
    node: str
    name: str
    dtype: str
    source: bool


def user_event_priority_conversion(target, port):
    if target.get("palette_catalog_id") != "dialog.events.generate_user_event" or port != "priority":
        return None
    catalog = "numeric.conversion.to_i32"
    return operation(target["id"] + "-priority-i32", "frog.studio." + catalog, catalog)


def indexed_f64_frame(frame_id, scalar, input_name):
    frame = structure(frame_id, "for_loop")
    for side, tunnel, output, dtype in (("left", "values", False, "array<f64>"),
                                      ("right", "results", True, "f64")):
        frame["boundary"]["outputs" if output else "inputs"].append(
            {"id": tunnel, "type": dtype, "tunnel_mode": "indexing"})
        frame["structure_tunnels"].append({"id": tunnel, "side": side, "normalized_position": 0.48,
            "value_type": dtype, "output_from_structure": output, "tunnel_mode": "indexing"})
    frame["structure_terminals"] = {
        "count": {"type": "i64", "outer_visible": True, "exposed_in_body": True, "read_only": True,
                  "role": "count", "outer_port": "count", "body_port": "count_value"},
        "index": {"type": "i64", "outer_visible": False, "exposed_in_body": True, "read_only": True,
                  "role": "index", "body_port": "iteration"},
    }
    # A synthetic region needs no synthetic NI diagram UID. Its nodes and
    # wires are still identified by the original primitive in the map.
    body = draft_diagram()
    frame["regions"] = [{"id": "body", "diagram": body}]
    body["nodes"].append(scalar)
    id_ = scalar["id"]
    read = boundary_port("values", "output")
    write = boundary_port("results", "input")
    body["edges"] = [
        wire(frame_id+"-read", Connector(frame_id, read, "f64", True), Connector(id_, input_name, "f64", False)),
        wire(frame_id+"-write", Connector(id_, "result", "f64", True), Connector(frame_id, write, "f64", False)),
    ]
    return frame


class Projection:
    def __init__(self, graph):
        self.graph = graph
        self.diagrams = {uid: draft_diagram() for uid in graph.diagrams}
        self.ports = {}
        self.mapped_widgets = set()
        self.source_nodes = []
        self.source_edges = []
        self.adaptations = []
        self.sequence_carries = set()
        self.type_model_consumers = set()
        self.boundaries = set()

    def node(self, diagram, uid, payload, source_bounds=None, adaptation=None):
        self.diagrams[diagram]["nodes"].append(payload)
        record = {"id": payload["id"], "uid": uid, "diagram_uid": diagram}
        if source_bounds is not None:
            record["source_bounds"] = source_bounds
        if adaptation:
            record["adaptation"] = adaptation
        self.source_nodes.append(record)

    def port(self, uid, node, name, dtype, source):
        terminal = self.graph.terms[uid]
        resource = f"BDHb/uid:{uid}"
        require(uid not in self.ports, "terminal_duplicate", "Terminal already has a projected port.", resource)
        require(terminal.source == source, "terminal_direction",
                "The saved terminal direction differs from the modelled boundary face.", resource)
        self.ports[uid] = Connector(node, name, dtype, source)
        return self.ports[uid]

    def add_adaptation_edge(self, diagram, id_, origin, target):
        self.diagrams[diagram]["edges"].append(wire(id_, origin, target))

    def relabel_cluster(self, diagram, signal, consumer, origin, target):
        from import_labview_heap_graph import positional_cluster_wire

        source_term, target_term = self.graph.terms[signal.source], self.graph.terms[consumer]
        require(origin.dtype == source_term.dtype and target.dtype == target_term.dtype and
                positional_cluster_wire(source_term, target_term), "signal_target",
                "The projected Cluster fields do not match the ordered NI wire.", f"BDHb/uid:{signal.uid}")
        prefix = f"lv-cluster-schema-{signal.uid}-{consumer}"
        fields = target_term.cluster_fields
        # GS record identity includes field IDs. NI copies these fields by ordinal.
        # All values from the schema literal are replaced by actual source values.
        model = operation(prefix, "frog.studio.cluster.constant", "cluster.constant", cluster_constant_collapsed=True)
        self.node(diagram, signal.uid, model, adaptation="positional_cluster_schema")
        for i, (key, label, dtype) in enumerate(fields):
            component = convert_constant(f"{prefix}-{i}", dtype, initial_value(dtype), 8, 24 + i * 32)
            component.update(constant_owner_node_id=prefix, constant_field_id=key, constant_field_order=i,
                             label=label, label_visible=False)
            self.node(diagram, signal.uid, component, adaptation="positional_cluster_schema")

        source_node = self.graph.nodes[source_term.owner]
        outgoing = [s for s in self.graph.diagrams[diagram].signals if s.source == signal.source]
        if (source_node.kind == "mux" and len(outgoing) == len(signal.targets) == 1 and
                not any(not self.graph.terms[uid].source and self.graph.terms[uid].binding_uid == source_node.result_binding
                        and self.is_wired(uid) for uid in source_node.terms) and
                all(self.is_wired(uid) for uid in source_node.terms
                    if self.graph.terms[uid].binding_uid != source_node.result_binding)):
            # A fully wired positional Bundle already copies every field.
            bundle = origin.node
        else:
            unbundle, bundle = prefix + "-read", prefix + "-write"
            for node_id, op in ((unbundle, "cluster.unbundle"), (bundle, "cluster.bundle")):
                self.node(diagram, signal.uid, operation(node_id, "frog.studio." + op, op,
                          cluster_function_terminals=len(fields)), adaptation="positional_cluster_copy")
            self.add_adaptation_edge(diagram, prefix + "-read-wire", origin, Connector(unbundle, "cluster", origin.dtype, False))
            for i, (_, _, dtype) in enumerate(fields, 1):
                row = f"element{i}"
                self.add_adaptation_edge(diagram, f"{prefix}-row-{i}", Connector(unbundle, row, dtype, True),
                                         Connector(bundle, row, dtype, False))
        self.add_adaptation_edge(diagram, prefix + "-model-wire", Connector(prefix, "value", target.dtype, True),
                                 Connector(bundle, "cluster", target.dtype, False))
        self.adaptations.append({"kind": "positional_cluster_wire", "signal_uid": signal.uid,
                                 "source_terminal": signal.source, "target_terminal": consumer,
                                 "source_fields": source_term.cluster_fields, "target_fields": fields})
        return Connector(bundle, "result", target.dtype, True)

    def formula_box(self, member):
        """One real assignment. Bind by the Formula Box's own DCO names, never by panel labels."""
        location = f"BDHb/uid:{member.uid}"
        terms = [self.graph.terms[tid] for tid in member.terms]
        outputs = [t for t in terms if t.source]
        require(len(outputs) == 1 and len(terms) >= 2 and
                len({t.binding_uid for t in terms}) == len(terms) and
                all(t.binding_kind == "fBoxDCO" and t.dtype == "f64" and
                    t.binding_flags == (0x200005 if t.source else 0x200000) for t in terms),
                "formula_signature", "Expected named DBL inputs and a single DBL output.", location)
        output, = outputs
        names = {t.value: t for t in terms}
        require(len(names) == len(terms) and all(re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", k) for k in names),
                "formula_variable", "The Formula Box variables must have distinct identifiers.", location)
        assignment = re.fullmatch(r"\s*([a-zA-Z_][a-zA-Z_0-9]*)\s*=\s*([a-zA-Z_0-9.+*/() \t\r\n-]+?)\s*;\s*",
                                  member.expression)
        require(assignment and assignment[1] == output.value and
                not re.search(r"\+\+|--|//|/\*|\*/|\*\*", assignment[2]),
                "formula_assignment", "Expected one real arithmetic assignment to the saved output.", location)
        inputs = {k: t for k, t in names.items() if not t.source}
        require(all(self.is_wired(t.uid) for t in inputs.values()),
                "formula_input", "An input of the Formula Box is unwired.", location)
        source = re.sub(r"\s+", " ", assignment[2].strip())
        require(len(source) <= 512 and not re.search(r"(?<![a-zA-Z_0-9])(?:[0-9]+_[0-9]|0[xXbBoO])", source),
                "formula_assignment", "Use decimal numeric literals.", location)
        self.arithmetic(member, inputs, output, source, f"lv-formula-{member.uid}")
        self.adaptations.append({"uid": member.uid, "kind": "formula_box", "expression": member.expression,
                                 "variables": [{"name": t.value, "terminal": t.uid, "binding": t.binding_uid,
                                                "direction": "out" if t.source else "in"} for t in terms]})

    def expression(self, member):
        location = f"BDHb/uid:{member.uid}"
        terms = [self.graph.terms[i] for i in member.terms]
        require(len(terms) == 2 and {t.source for t in terms} == {False, True}
                and all(t.dtype == "f64" and t.binding_kind == "bDDCO" for t in terms),
                "expression_signature", "Expected one DBL input and one DBL output.", location)
        argument, output = sorted(terms, key=lambda term: term.source)
        # NI saves a blank Expression Node as spaces. Its DBL input is
        # forwarded unchanged. Do not accept missing text or arbitrary syntax.
        source = "x" if re.fullmatch(r" +", member.expression) else member.expression.strip()
        require(re.fullmatch(r"[xpieE0-9.()+*/ \t-]+", source) is not None, "expression_syntax",
                "Only real arithmetic in x and pi is qualified.", location)
        self.arithmetic(member, {"x": argument}, output, source, f"lv-expression-{member.uid}")
        self.adaptations.append({"uid": member.uid, "kind": "scalar_expression", "expression": source})

    def arithmetic(self, member, inputs, output, source, prefix):
        location = f"BDHb/uid:{member.uid}"
        try:
            tree = ast.parse(source, mode="eval").body
        except (ValueError, SyntaxError, RecursionError):
            require(False, "expression_syntax", "Invalid scalar arithmetic expression.", location)

        # Lower to ordinary DBL primitives. This also preserves IEEE results for
        # zero divisors and overflow, which the finite-only formula evaluator rejects.
        operators = {ast.Add: (1050, 103), ast.Sub: (1051, 104), ast.Mult: (1052, 105),
                     ast.Div: (1053, 106), ast.USub: (1069, 39)}
        uses = {name: 0 for name in inputs}
        for part in ast.walk(tree):
            if isinstance(part, ast.Name):
                if part.id in uses:
                    uses[part.id] += 1
                else:
                    require(member.kind == "exprNode" and part.id == "pi", "expression_syntax",
                            "The expression contains an unresolved operand.", location)
        require(all(uses.values()), "expression_syntax", "An input is unused in the expression.", location)
        serial = 0
        shared = {}
        for name, count in uses.items():
            if count > 1 or isinstance(tree, ast.Name):
                # Multiple uses are branches of one incoming NI terminal.
                argument = inputs[name]
                id_ = prefix + "-input" + (f"-{argument.uid}" if member.kind == "fBox" else "")
                op = "numeric.conversion.to_dbl"
                self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op))
                self.port(argument.uid, id_, "value", "f64", False)
                shared[name] = Connector(id_, "result", "f64", True)

        def emit(expr, target=None):
            nonlocal serial
            serial += 1
            index = serial
            id_ = f"{prefix}-{index}"
            if isinstance(expr, ast.Name) and expr.id in inputs:
                if expr.id not in shared:
                    self.port(inputs[expr.id].uid, target.node, target.name, "f64", False)
                    return None
                origin = shared[expr.id]
            elif isinstance(expr, ast.Constant) or isinstance(expr, ast.Name) and expr.id == "pi":
                if isinstance(expr, ast.Constant):
                    literal = ast.get_source_segment(source, expr)
                    require(re.fullmatch(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", literal)
                            and math.isfinite(float(expr.value)), "expression_literal", "Expected a finite decimal.", location)
                    value = float(expr.value)
                else:
                    value = math.pi
                constant = convert_constant(id_, "f64", value, 0, 0)
                self.node(member.diagram, member.uid, constant)
                origin = Connector(constant["id"], "value", "f64", True)
            else:
                require(isinstance(expr, (ast.UnaryOp, ast.BinOp)) and type(expr.op) in operators,
                        "expression_syntax", "The expression uses an unqualified operator or operand.", location)
                kind, palette, *_ = OPERATIONS[operators[type(expr.op)]]
                self.node(member.diagram, member.uid, operation(id_, kind, palette), member.bounds if target is None else None)
                operands = (("in", expr.operand),) if isinstance(expr, ast.UnaryOp) else (("a", expr.left), ("b", expr.right))
                for port, operand in operands:
                    emit(operand, Connector(id_, port, "f64", False))
                origin = Connector(id_, "result", "f64", True)
            if target is not None:
                self.add_adaptation_edge(member.diagram, f"{prefix}-wire-{index}", origin, target)
            return origin

        result = emit(tree)
        self.port(output.uid, result.node, result.name, "f64", True)

    def shift_registers(self, source, target):
        location = f"BDHb/uid:{source.uid}"
        body, = source.regions
        members = {item.uid: item for item in self.graph.boundaries.values() if item.owner == source.uid}
        owned = {kind: [item for item in members.values() if item.kind == kind]
                 for kind in ("lCnt", "lMax", "lSR", "rSR", "lpTun")}
        require(sum(map(len, owned.values())) == len(members) and len(owned["lCnt"]) == len(owned["lMax"]) == 1
                and len(owned["lSR"]) == len(owned["rSR"]) <= 8, "for_boundary",
                "The qualified For loop uses an index, a count and at most eight simple paired shift registers.", location)
        count = owned["lMax"][0]
        index = owned["lCnt"][0]
        require(count.dtype == index.dtype == "i32" and count.outer is not None and index.outer is None,
                "for_indices", "This profile requires the original signed 32-bit count and index terminals.", location)
        drivers = [self.graph.terms[signal.source] for signal in self.graph.diagrams[source.diagram].signals
                   if count.outer in signal.targets]
        require(len(drivers) == 1 and drivers[0].dtype == "i32", "for_count_semantics",
                "The For loop requires one signed I32 count source.", location)
        literal_count = drivers[0].value if drivers[0].binding_kind == "bDConstDCO" else None
        self.boundaries.update((count.uid, index.uid))
        for tunnel in owned["lpTun"]:
            indexed = tunnel.flags in (0x01000800, 0x01000801)
            output = bool(tunnel.flags & 1)
            require(tunnel.outer is not None and (indexed or tunnel.flags == 0x800 or
                    tunnel.flags == 0x801 and literal_count is not None and literal_count > 0),
                    "loop_tunnel_mode", "The For tunnel mode or its zero-iteration value is unverified.",
                    f"BDHb/uid:{tunnel.uid}")
            name = f"lv-tunnel-{tunnel.uid}"
            inner, outer = (self.graph.terms[uid] for uid in (tunnel.inner, tunnel.outer))
            expected_outer = f"array<{tunnel_type(inner.dtype)}>" if indexed else tunnel_type(inner.dtype)
            require(tunnel_type(outer.dtype) == expected_outer,
                    "loop_tunnel_type", "The two For tunnel faces have incompatible types.", location)
            dtype = tunnel_type(inner.dtype if output else outer.dtype)
            mode = {"tunnel_mode": "indexing"} if indexed else {}
            target["boundary"]["outputs" if output else "inputs"].append({"id": name, "type": dtype, **mode})
            target["structure_tunnels"].append({"id": name, "side": "right" if output else "left",
                "normalized_position": 0.24, "value_type": dtype, "output_from_structure": output, **mode})
            self.port(inner.uid, target["id"], boundary_port(name, "input" if output else "output"), inner.dtype, not output)
            self.port(outer.uid, target["id"], boundary_port(name, "output" if output else "input"), outer.dtype, output)
            self.boundaries.add(tunnel.uid)
        target["structure_terminals"] = {
            "count": {"type": "i64", "outer_visible": True, "exposed_in_body": True, "read_only": True,
                      "role": "count", "outer_port": "count", "body_port": "count_value"},
            "index": {"type": "i64", "outer_visible": False, "exposed_in_body": True, "read_only": True,
                      "role": "index", "body_port": "iteration"},
        }
        # The decoder records the LabVIEW wire as I32. Studio consumes it at
        # the native count terminal and handles nonpositive counts itself.
        self.port(count.outer, target["id"], "count", count.dtype, False)
        # Studio exposes the index and count value as I64. Where every receiver
        # preserves its LabVIEW I32 representation, use the receiving coercion.
        # Leave explicit adaptation for remaining consumers, including tunnels.
        for boundary, name in ((index, "iteration"), (count, "count_value")):
            receivers = [self.graph.terms[uid]
                         for signal in self.graph.diagrams[body].signals if signal.source == boundary.inner
                         for uid in signal.targets]
            if not receivers:
                continue
            if all(term.dtype == "i32" and (node := self.graph.nodes.get(term.owner))
                   and node.primitive == (1056, 108) for term in receivers):
                self.port(boundary.inner, target["id"], name, boundary.dtype, True)
                continue
            cast = f"lv-body32-{boundary.uid}"
            self.node(body, boundary.uid, operation(cast, "frog.studio.numeric.conversion.to_i32",
                                                    "numeric.conversion.to_i32"), adaptation=f"{name} retains LabVIEW I32")
            self.port(boundary.inner, cast, "result", "i32", True)
            self.add_adaptation_edge(body, f"lv-index-edge-{boundary.uid}", Connector(target["id"], name, "i64", True),
                                     Connector(cast, "value", "i64", False))

        for left in owned["lSR"]:
            right = members.get(left.mate)
            require(right and right.kind == "rSR" and right.mate == left.uid and right.dtype == left.dtype
                    and left.outer is not None and right.outer is not None and right.uid not in self.boundaries,
                    "shift_pair", "The exact shift-register faces and counterpart identities do not match.", location)
            self.boundaries.update((left.uid, right.uid))
            pair = f"lv-shift-{left.uid}-{right.uid}"
            left_name, right_name = f"lv-tunnel-{left.uid}", f"lv-tunnel-{right.uid}"
            for item, port_id, side in ((left, left_name, "left"), (right, right_name, "right")):
                output = side == "right"
                target["boundary"]["outputs" if output else "inputs"].append(
                    {"id": port_id, "type": tunnel_type(item.dtype), "shift_register_pair_id": pair})
                target["structure_tunnels"].append({"id": port_id, "side": side,
                    "normalized_position": 0.45 + 0.06 * (len(target["boundary"]["inputs"]) - 1),
                    "value_type": tunnel_type(item.dtype), "output_from_structure": output, "shift_register_pair_id": pair})
            init_port = boundary_port(left_name, "input")
            result_port = boundary_port(right_name, "output")
            self.port(left.inner, target["id"], boundary_port(left_name, "output"), left.dtype, True)
            self.port(right.inner, target["id"], boundary_port(right_name, "input"), right.dtype, False)
            self.port(right.outer, target["id"], result_port, right.dtype, True)
            if self.is_wired(left.outer):
                self.port(left.outer, target["id"], init_port, left.dtype, False)
            else:
                self.loaded_register(source.diagram, left, right, target["id"], init_port, result_port)

    def loaded_register(self, diagram, left, right, owner, init_port, result_port):
        location = f"BDHb/uid:{left.uid}"
        require(left.dtype == "array:i32", "shift_lifetime",
                "Only the loaded-instance lifetime of a dynamic rank-one I32 Array register is qualified here.", location)
        state = f"lv-loaded-state-{left.uid}"
        default = f"lv-loaded-default-{left.uid}"
        self.node(diagram, left.uid, operation(state, "frog.studio.structures.feedback_node",
                                              "structures.feedback_node", feedback_delay=1,
                                              feedback_initialization="compile_or_load", feedback_initialization_explicit=True),
                  adaptation="loaded-instance lifetime of an unwired LabVIEW shift register")
        self.node(diagram, left.uid, empty_array_constant(default, "i32"), adaptation="intrinsic empty I32 Array on load")
        for suffix, start, end in (
            ("default", Connector(default, "value", left.dtype, True), Connector(state, "initial_value", left.dtype, False)),
            ("initialize", Connector(state, "result", left.dtype, True), Connector(owner, init_port, left.dtype, False)),
            ("retain", Connector(owner, result_port, left.dtype, True), Connector(state, "value", left.dtype, False)),
        ):
            self.add_adaptation_edge(diagram, f"lv-state-{suffix}-{left.uid}", start, end)
        self.adaptations.append({"kind": "loaded_shift_register", "source_uids": [left.uid, right.uid],
                                 "frog_state_node": state, "initial_value": [],
                                 "lifetime": "loaded_instance", "state_commit": "completed_loop"})

    def is_wired(self, terminal):
        return any(terminal == signal.source or terminal in signal.targets
                   for signal in self.graph.diagrams[self.graph.terms[terminal].diagram].signals)

    def sequence(self, source, target):
        location = f"BDHb/uid:{source.uid}"
        frames = tuple(self.graph.nodes[uid] for uid in source.frames)
        require(1 <= len(frames) <= 16 and all(frame.kind == "sequenceFrame" and len(frame.regions) == 1 for frame in frames),
                "sequence_order", "The source Flat Sequence needs one decoded diagram per ordered frame.", location)
        frame_by_uid = {frame.uid: f"frame-{frame.uid}" for frame in frames}
        position = {frame.uid: index for index, frame in enumerate(frames)}
        members = {item.uid: item for item in self.graph.boundaries.values() if item.owner in frame_by_uid}
        root_signals = self.graph.diagrams[source.diagram].signals
        for transfer in members.values():
            if transfer.uid in self.boundaries:
                continue
            if transfer.kind == "seqTun":
                require(transfer.mate is None and transfer.outer is not None and transfer.flags in (0x800, 0x801),
                        "sequence_tunnel", "Unexpected external sequence tunnel configuration.", location)
                output = bool(transfer.flags & 1)
                name = f"lv-tunnel-{transfer.uid}"
                dtype = tunnel_type(transfer.dtype)
                target["boundary"]["outputs" if output else "inputs"].append({"id": name, "type": dtype})
                target["structure_tunnels"].append({"id": name, "value_type": dtype, "output_from_structure": output,
                    "side": "right" if output else "left", "normalized_position": 0.4,
                    "studio_sequence_frame": frame_by_uid[transfer.owner]})
                self.port(transfer.outer, target["id"], boundary_port(name, "output" if output else "input"), transfer.dtype, output)
                self.port(transfer.inner, target["id"], boundary_port(name, "input" if output else "output"), transfer.dtype, not output)
                self.boundaries.add(transfer.uid)
                continue
            mate = members.get(transfer.mate)
            require(mate and transfer.uid != mate.uid and mate.mate == transfer.uid
                    and transfer.kind == mate.kind == "flatSeqTun" and transfer.dtype == mate.dtype
                    and transfer.outer is not None and mate.outer is not None,
                    "sequence_tunnel_pair", "A sequence tunnel has no exact typed counterpart.", location)
            origin, destination = sorted((transfer, mate), key=lambda item: position[item.owner])
            carries = [signal for signal in root_signals if signal.source == origin.outer and signal.targets == (destination.outer,)]
            require(position[origin.owner] < position[destination.owner] and len(carries) == 1,
                    "sequence_tunnel_connection", "The source wire does not connect the exact forward frame faces.", location)
            tunnel = f"lv-seq-{origin.uid}-{destination.uid}"
            target["boundary"]["inputs"].append({"id": tunnel, "type": tunnel_type(origin.dtype)})
            target["structure_tunnels"].append({"id": tunnel, "side": "left", "normalized_position": 0.20,
                "value_type": tunnel_type(origin.dtype), "output_from_structure": False,
                "studio_sequence_outer_frame": frame_by_uid[origin.owner], "studio_sequence_frame": frame_by_uid[destination.owner]})
            self.port(origin.inner, target["id"], boundary_port(tunnel, "input"), origin.dtype, False)
            self.port(destination.inner, target["id"], boundary_port(tunnel, "output"), destination.dtype, True)
            self.boundaries.update((origin.uid, destination.uid))
            signal = carries[0]
            self.sequence_carries.add(signal.uid)
            self.source_edges.append({"signal_uid": signal.uid, "producer_uid": origin.outer,
                                      "consumer_uid": destination.outer, "sequence_tunnel": tunnel})
        target["regions"] = [{"id": frame_by_uid[frame.uid], "diagram": self.diagrams[frame.regions[0]],
                              "studio_title": "", "studio_subdiagram_label_text": ""} for frame in frames]
        return tuple(frame.regions[0] for frame in frames)

    def build_waveform(self, member):
        from import_labview_editable import timestamp_literal
        from import_labview_interfaces import F64_WAVEFORM_TYPE

        terms = [self.graph.terms[uid] for uid in member.terms]
        inputs = [term for term in terms if not term.source]
        outputs = [term for term in terms if term.source]
        wired = [term for term in outputs if self.is_wired(term.uid)]
        require(member.flags == 0xC1000 and len(inputs) == len(wired) == 1
                and len(outputs) == 2 and len(member.operand_bindings) == 1
                and inputs[0].binding_uid == member.operand_bindings[0]
                and inputs[0].dtype == "array:f64" and self.is_wired(inputs[0].uid)
                and all(term.binding_kind == "nmxDCO" and term.binding_flags == int(term.source) for term in terms)
                and all(term.waveform and term.binding_uid == member.result_binding for term in outputs),
                "waveform_build_signature", "Expected a DBL Waveform with only Y supplied.", f"BDHb/uid:{member.uid}")
        prefix = f"lv-waveform-{member.uid}"
        model, bundle, boxed = (prefix + suffix for suffix in ("-model", "-set-samples", "-build"))
        diagram = member.diagram
        self.node(diagram, member.uid, operation(model, "frog.studio.cluster.constant", "cluster.constant",
                                                 cluster_constant_collapsed=True),
                  adaptation="default DBL Waveform payload")
        for order, (key, literal) in enumerate((
            ("t0", timestamp_literal(prefix, bytes(16))),
            ("dt", convert_constant(prefix + "-dt", "f64", 1.0, 0, 0)),
            ("Y", empty_array_constant(prefix + "-empty-samples", "f64")),
        )):
            literal.update(constant_owner_node_id=model, constant_field_id=key, constant_field_order=order,
                           label=key, label_visible=False)
            self.node(diagram, member.uid, literal, adaptation="default DBL Waveform field")
        self.node(diagram, member.uid, operation(bundle, "frog.studio.cluster.bundle_by_name", "cluster.bundle_by_name",
                                                 cluster_function_terminals=1, cluster_field_names=["Y"],
                                                 cluster_field_id_paths=[["Y"]]))
        self.node(diagram, member.uid, operation(boxed, "frog.studio.variant.to_variant", "variant.to_variant"),
                  member.bounds, adaptation="DBL Waveform with a separate attribute namespace")
        for suffix, start, end in (
            ("schema", Connector(model, "value", F64_WAVEFORM_TYPE, True),
             Connector(bundle, "cluster", F64_WAVEFORM_TYPE, False)),
            ("samples", Connector(bundle, "result", F64_WAVEFORM_TYPE, True),
             Connector(boxed, "data", F64_WAVEFORM_TYPE, False)),
        ):
            self.add_adaptation_edge(diagram, prefix + "-" + suffix, start, end)
        self.port(inputs[0].uid, bundle, "element1", inputs[0].dtype, False)
        self.port(wired[0].uid, boxed, "variant", "variant", True)

    def primitive(self, member):
        location = f"BDHb/uid:{member.uid}"
        if member.primitive in ((2402, 335), (1166, 160)):
            terms = {self.graph.terms[uid].parameter or 0: self.graph.terms[uid] for uid in member.terms}
            if 0 in terms and terms[0].dtype == "f80":
                coerce = member.primitive == (2402, 335)
                model = "f80" if coerce else "string"
                require(member.flags == 0 and len(member.terms) == len(terms) == 3 and set(terms) == {0, 1, 2}
                        and all(t.dtype == ("f80" if i == 0 else model) and t.binding_kind == "parm"
                                and t.binding_flags == int(i == 2) and t.source == (i == 2)
                                and t.override is None and self.is_wired(t.uid) for i, t in terms.items()),
                        "extended_cast_signature", "Expected an exact wired EXT conversion with its type model.", location)
                ident = f"lv-operation-{member.uid}"
                op = "numeric.conversion.coerce_to_type" if coerce else "numeric.data_manipulation.adapt_to_type"
                names = ("data_in", "type", "data_out") if coerce else ("x", "type", "result")
                self.node(member.diagram, member.uid, operation(ident, "frog.studio." + op, op), member.bounds)
                for i, name in enumerate(names):
                    term = terms[i]
                    self.port(term.uid, ident, name, term.dtype, term.source)
                return
        if member.primitive == (1166, 160):
            if len(terms) == len(member.terms) == 3 and set(terms) == {0, 1, 2} and terms[2].dtype == "string":
                require(member.flags == 0x1000 and terms[0].dtype == "array:u32" and terms[1].dtype == "string"
                        and all(t.binding_kind == "parm" and t.binding_flags == int(i == 2)
                                and self.is_wired(t.uid) for i, t in terms.items()), "type_cast_signature",
                        "Only rank-one U32 Array to String with its exact NI bindings is qualified.", location)
                model = next((signal for signal in self.graph.diagrams[member.diagram].signals
                              if terms[1].uid in signal.targets), None)
                require(model is not None, "type_cast_model", "Type Cast needs its saved String type model.", location)
                literal = self.graph.terms[model.source]
                require(literal.binding_kind == "bDConstDCO" and literal.dtype == "string",
                        "type_cast_model", "This profile consumes a constant String type model.", location)
                id_ = f"lv-operation-{member.uid}"
                op = "string.conversion.flatten_to_string"
                # NI Type Cast to String serializes the data in big-endian
                # order without an Array length prefix in this flat profile.
                self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op), member.bounds,
                          adaptation="NI Type Cast flat U32 array to big-endian String without a length prefix")
                self.port(terms[0].uid, id_, "anything", terms[0].dtype, False)
                self.port(terms[2].uid, id_, "flattened_string", "string", True)
                for name, dtype, value in (("prepend_size", "bool", False), ("byte_order", "u16", 0)):
                    constant = convert_constant(f"{member.uid}-{name}", dtype, value, 0, 0)
                    self.node(member.diagram, member.uid, constant, adaptation="explicit NI Type Cast setting")
                    self.add_adaptation_edge(member.diagram, f"{id_}-{name}-wire",
                        Connector(constant["id"], "value", dtype, True), Connector(id_, name, dtype, False))
                self.type_model_consumers.add(terms[1].uid)
                self.adaptations.append({"kind": "type_only_wire", "uid": member.uid, "signal_uid": model.uid,
                                         "producer_uid": model.source, "consumer_uid": terms[1].uid, "type": "string"})
                return
        if member.primitive in ((1539, 129), (1540, 130)):
            terms = {self.graph.terms[uid].parameter or 0: self.graph.terms[uid] for uid in member.terms}
            read = member.primitive == (1539, 129)
            dtype = terms[0 if read else 2].dtype if terms.keys() >= {0, 2} else None
            names = ("array", "delimiter", "array_type", "string", "format") if read else (
                "string", "delimiter", "array", "format")
            types = (dtype, "string", dtype, "string", "string") if read else ("string", "string", dtype, "string")
            integer_vector = member.flags == 0x1000 and dtype == "array:i32"
            double_matrix = (member.flags == 0 and dtype == "array<f64,rank=2>"
                             and all(t.override is None and self.is_wired(t.uid) for t in terms.values()))
            require((integer_vector or double_matrix)
                    and len(terms) == len(names) == len(member.terms) and set(terms) == set(range(len(names)))
                    and all(t.binding_kind == "parm" and t.binding_flags == int(i == 0) and t.dtype == types[i]
                            for i, t in terms.items()), "spreadsheet_signature",
                    "Expected a rank-one I32 or fully wired rank-two DBL Spreadsheet signature.", location)
            op = ("string.conversion.spreadsheet_string_to_array" if read
                  else "string.conversion.array_to_spreadsheet_string")
            id_ = f"lv-operation-{member.uid}"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op), member.bounds)
            for i, term in terms.items():
                if self.is_wired(term.uid):
                    self.port(term.uid, id_, names[i], term.dtype, i == 0)
            return
        if member.primitive == (8101, 353):
            terms = {self.graph.terms[uid].parameter or 0: self.graph.terms[uid] for uid in member.terms}
            expected = ("i32", "string", "i32", "string", "bool", "bool",
                        "array:string", "array:string", "i32", "string")
            require(member.flags == 0x1000 and len(member.terms) == len(terms) == len(expected)
                    and set(terms) == set(range(len(expected)))
                    and all(t.binding_kind == "parm" and bool(t.binding_flags & 1) == (i < 4)
                            and t.dtype == expected[i] for i, t in terms.items())
                    and {i for i, t in terms.items() if self.is_wired(t.uid)} == {1, 9},
                    "scan_tokens_signature", "Only the default token scan with its first token wired is qualified.",
                    location)
            op = "string.scan_tokens"
            id_ = f"lv-operation-{member.uid}"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op), member.bounds)
            self.port(terms[9].uid, id_, "value", "string", False)
            self.port(terms[1].uid, id_, "result", "string", True)
            return
        if member.primitive == (3914, 454):
            terms = {self.graph.terms[i].parameter or 0: self.graph.terms[i] for i in member.terms}
            error_type = 'cluster<"status":bool,"code":i32,"source":string>'
            ports = {0: ("value", "string"), 1: ("replace_all", "bool"), 2: ("ignore_case", "bool"),
                     3: (None, "bool"), 4: ("result", "string"), 5: ("search_string", "string"),
                     7: ("replace_string", "string"), 8: ("number_of_replacements", "i32"),
                     9: ("offset", "i32"), 10: ("offset_past_replacement", "i32"),
                     11: ("error_in", error_type), 15: ("error_out", error_type)}
            outputs = {4, 8, 10, 15}
            require(member.flags in (0, 0x1000) and len(terms) == len(member.terms) and terms.keys() == ports.keys()
                    and all(t.binding_kind == "parm" and t.dtype == ports[i][1]
                            and bool(t.binding_flags & 1) == (i in outputs) for i, t in terms.items())
                    and not self.is_wired(terms[3].uid) and all(self.is_wired(terms[i].uid) for i in (0, 5))
                    and any(self.is_wired(terms[i].uid) for i in outputs),
                    "search_replace_signature", "Unqualified Search and Replace String mode or connector.", location)
            id_ = f"lv-operation-{member.uid}"
            op = "string.search_replace"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op,
                      search_replace_labview_bytes=True), member.bounds)
            for i, t in terms.items():
                if self.is_wired(t.uid):
                    self.port(t.uid, id_, ports[i][0], t.dtype, i in outputs)
            return
        if member.primitive == (1164, 523):
            terms = {self.graph.terms[i].parameter or 0: self.graph.terms[i] for i in member.terms}
            error_type = 'cluster<"status":bool,"code":i32,"source":string>'
            names = {0: "error_out", 3: "flattened_string", 8: "error_in", 9: "byte_order",
                     10: "prepend_size", 11: "anything"}
            types = {0: error_type, 2: "array:i16", 3: "string", 8: error_type,
                     9: 'enum<"byte_order",u16>', 10: "bool"}
            require(member.flags == 0 and len(terms) == len(member.terms) and terms.keys() == names.keys() | {2}
                    and all(t.binding_kind == "parm" and bool(t.binding_flags & 1) == (slot in (0, 2, 3))
                            for slot, t in terms.items()) and all(terms[slot].dtype == dtype for slot, dtype in types.items())
                    and not self.is_wired(terms[2].uid) and self.is_wired(terms[11].uid),
                    "flatten_signature", "Unqualified Flatten To String parameters, byte order or type descriptor output.", location)
            id_ = f"lv-operation-{member.uid}"
            op = "string.conversion.flatten_to_string"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op), member.bounds)
            for slot, name in names.items():
                term = terms[slot]
                if self.is_wired(term.uid):
                    self.port(term.uid, id_, name, term.dtype, slot in (0, 3))
            return
        if member.primitive == (1600, 140):
            terms = {self.graph.terms[i].parameter or 0: self.graph.terms[i] for i in member.terms}
            require(len(member.terms) == 5 and terms.keys() == {0, 1, 2, 3, 4}
                    and tuple(terms[i].dtype for i in range(4)) == ("string", "string", "bool", "timestamp")
                    and (terms[4].dtype == "u16" or (terms[4].dtype.startswith("enum<") and terms[4].dtype.endswith(",u16>")))
                    and all(t.binding_kind == "parm" and bool(t.binding_flags & 1) == (k < 2)
                            for k, t in terms.items()), "timestamp_signature",
                    "Unrecognized Get Date/Time String connector signature.", location)
            node_id = f"lv-operation-{member.uid}"
            op = "timestamp.get_date_time_string"
            self.node(member.diagram, member.uid, operation(node_id, "frog.studio." + op, op), member.bounds)
            for i, port in enumerate(("time_string", "date_string", "want_seconds", "time_stamp", "date_format")):
                term = terms[i]
                if not self.is_wired(term.uid):
                    continue
                if i == 4 and term.dtype != "u16":
                    converter = f"lv-date-format-{term.uid}"
                    cast = "numeric.conversion.to_u16"
                    self.node(member.diagram, member.uid, operation(converter, "frog.studio." + cast, cast),
                              adaptation="read the U16 ordinal of the date format selector")
                    self.port(term.uid, converter, "value", term.dtype, False)
                    self.add_adaptation_edge(member.diagram, converter + "-wire",
                        Connector(converter, "result", "u16", True), Connector(node_id, port, "u16", False))
                else:
                    self.port(term.uid, node_id, port, term.dtype, i < 2)
            return
        if member.primitive == (8100, 352):
            id_ = f"lv-operation-{member.uid}"
            op = "timestamp.format_date_time"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op), member.bounds)
            terms = {self.graph.terms[i].parameter or 0: self.graph.terms[i] for i in member.terms}
            require(len(member.terms) == 4 and terms.keys() == {0, 1, 2, 3}
                    and (terms[0].dtype, terms[1].dtype, terms[3].dtype) == ("string", "bool", "string")
                    and terms[2].dtype in ("timestamp", "f64")
                    and all(t.binding_kind == "parm" and bool(t.binding_flags & 1) == (k == 0)
                            for k, t in terms.items()), "timestamp_signature",
                    "Unrecognized Format Date/Time String signature.", location)
            for k, port in ((0, "date_time_string"), (1, "utc_format"), (3, "time_format_string")):
                t = terms[k]
                if self.is_wired(t.uid):
                    self.port(t.uid, id_, port, t.dtype, k == 0)
            seconds = terms[2]
            if self.is_wired(seconds.uid):
                if seconds.dtype == "timestamp":
                    self.port(seconds.uid, id_, "time_stamp", seconds.dtype, False)
                    return
                converter = f"lv-timestamp-{seconds.uid}"
                convert = "timestamp.to_timestamp"
                self.node(member.diagram, member.uid, operation(converter, "frog.studio." + convert, convert),
                          adaptation="convert numeric LabVIEW epoch seconds to a Timestamp")
                self.port(seconds.uid, converter, "number", seconds.dtype, False)
                self.add_adaptation_edge(member.diagram, f"lv-time-{seconds.uid}",
                    Connector(converter, "time_stamp", "timestamp", True), Connector(id_, "time_stamp", "timestamp", False))
            return
        if member.primitive in SET_PRIMITIVES or member.primitive in MAP_PRIMITIVES:
            map_call = member.primitive in MAP_PRIMITIVES
            op, ports = (MAP_PRIMITIVES if map_call else SET_PRIMITIVES)[member.primitive]
            diagnostic = "map_signature" if map_call else "set_signature"
            terms = {self.graph.terms[i].parameter or 0: self.graph.terms[i] for i in member.terms}
            require(len(member.terms) == len(ports) and terms.keys() == ports.keys(),
                    diagnostic, "Inconsistent Collection parameter identities.", location)
            if op == "collection.map.extrema":
                map_type, key = terms[11].dtype, terms[1].dtype
                require(map_type.startswith(f"map<{tunnel_type(key)},"), diagnostic,
                        "The extremum must have the Map key type.", location)
                types = {"map": map_type, "key": key}
            elif map_call:
                key = terms[10].dtype
                value = terms[9 if op == "collection.map.insert" else 1].dtype
                types = {"map": f"map<{tunnel_type(key)},{tunnel_type(value)}>", "key": key, "value": value}
            else:
                set_type = next(terms[slot].dtype for slot, (_, output, dtype) in ports.items()
                                if not output and dtype == "set")
                require(set_type.startswith("set<") and set_type.endswith(">"), diagnostic,
                        "The input is not a typed Set.", location)
                types = {"set": set_type, "element": set_type[4:-1]}
            id_ = f"lv-operation-{member.uid}"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op), member.bounds)
            self.source_nodes[-1].update(source_operation=op, primitive_identity=list(member.primitive))
            for slot, (port, output, dtype) in ports.items():
                term = terms[slot]
                require(term.binding_kind == "parm" and bool(term.binding_flags & 1) == output
                        and term.dtype == types.get(dtype, dtype), diagnostic,
                        "The Collection terminal has an inconsistent type or direction.", location)
                if self.is_wired(term.uid):
                    self.port(term.uid, id_, port, term.dtype, output)
            return
        if member.uid in self.graph.resource_nodes:
            target, endpoints = self.graph.resource_nodes[member.uid]
            self.node(member.diagram, member.uid, target, member.bounds)
            for tid, (node, port) in endpoints.items():
                if self.is_wired(tid):
                    t = self.graph.terms[tid]
                    if conversion := user_event_priority_conversion(target, port):
                        cast = conversion["id"]
                        self.node(member.diagram, tid, conversion, adaptation="User Event priority Enum U32 to I32")
                        self.add_adaptation_edge(member.diagram, cast + "-wire", Connector(cast, "result", "i32", True),
                                                 Connector(node, port, "i32", False))
                        self.port(tid, cast, "value", t.dtype, False)
                        continue
                    self.port(tid, node, port, t.dtype, t.source)
            return
        if member.primitive in ((8205,375), (8204,374), (8207,377), (8208,378)):
            get = member.primitive in ((8205,375), (8208,378))
            waveform = member.primitive in ((8207,377), (8208,378))
            slots = {0:"error_out", 2:"found" if get else "replaced", 3:"duplicate_variant" if get else "result", 4:"error_in",
                     5:"default_value" if get else "value", 6:"name", 7:"variant"}
            if get:
                slots[1] = "value"
            terms = {self.graph.terms[i].parameter or 0:self.graph.terms[i] for i in member.terms}
            require(len(terms)==len(member.terms) and terms.keys()==slots.keys() and
                    terms[7].dtype=="variant" and terms[6].dtype=="string" and (get or terms[2].dtype=="bool") and
                    (not get or not self.is_wired(terms[3].uid) or terms[3].dtype=="variant") and
                    all(t.binding_kind == "parm" and bool(t.binding_flags & 1) == (slot <= 3)
                        for slot, t in terms.items()), "variant_signature",
                    "The saved Variant attribute signature is inconsistent.", location)
            if waveform:
                error = 'cluster<"status":bool,"code":i32,"source":string>'
                require(member.flags == 0x1000 and terms[3].waveform and terms[7].waveform
                        and terms[0].dtype == terms[4].dtype == error and terms[2].dtype == "bool"
                        and terms[5].dtype == "i32" and (not get or terms[1].dtype == "i32")
                        and all(self.is_wired(terms[slot].uid) for slot in (5, 6, 7))
                        and not any(self.is_wired(terms[slot].uid) for slot in (0, 4))
                        and (not get or not self.is_wired(terms[3].uid)), "waveform_attribute_signature",
                        "Expected exact I32 Waveform attribute ports without wired Error or duplicate ports.", location)
            else:
                require(not any(term.waveform for term in terms.values()), "waveform_attribute_signature",
                        "Waveform attributes require the Waveform primitive and its saved signature.", location)
            op = "variant.get_attribute" if get else "variant.set_attribute"
            id_ = f"lv-operation-{member.uid}"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio."+op,op), member.bounds)
            if waveform:
                self.source_nodes[-1].update(source_operation="waveform.attribute.get" if get else "waveform.attribute.set",
                                             primitive_identity=list(member.primitive))
            for slot, t in terms.items():
                if self.is_wired(t.uid):
                    self.port(t.uid,id_,slots[slot],t.dtype,slot<=3)
            return
        if member.primitive in SCALAR_PORTS or member.primitive in MIXED_PORTS:
            if member.primitive in MIXED_PORTS:
                op, names, source_slots = MIXED_PORTS[member.primitive]
            else:
                op, outputs, inputs = SCALAR_PORTS[member.primitive]
                names = outputs + inputs
                source_slots = range(len(outputs))
            id_ = f"lv-operation-{member.uid}"
            terms = [self.graph.terms[uid] for uid in member.terms]
            if member.primitive in ((1200, 72), (1211, 46)) and any(
                    term.dtype.startswith("array") for term in terms):
                self.project_indexed_real_unary(member, terms)
                return
            slots = {t.parameter or 0:t for t in terms}
            expected_slots = {i for i, name in enumerate(names) if name is not None}
            require(len(slots) == len(terms) and slots.keys() == expected_slots,
                    "primitive_signature", "The saved parameter list differs from the primitive signature.", location)
            for slot, name in enumerate(names):
                if name is None:
                    continue
                term = slots[slot]
                output = slot in source_slots
                if member.primitive in ((1309, 134), (1308, 133)):
                    from import_labview_heap_graph import DATE_RECORD_NATIVE
                    expected = ((DATE_RECORD_NATIVE, "bool", "f64") if member.primitive == (1309, 134)
                                else ("timestamp", "bool", DATE_RECORD_NATIVE))
                    require(member.flags == 0x1200 and term.dtype == expected[slot]
                            and term.override is None and self.is_wired(term.uid), "calendar_signature",
                            "The saved calendar terminals differ from the qualified DBL/record/UTC signature.", location)
                if op == "array.sort_1d":
                    require(member.flags == 0x1000 and term.dtype == "array:i32"
                            and term.source == output and term.override is None,
                            "array_sort_signature", "Expected a plain rank-one I32 sort with matching terminal directions.", location)
                if op.startswith("array.matrix."):
                    dtype = "i32" if name in ("rows", "columns") else "array<f64,rank=2>"
                    require(term.dtype == dtype, "matrix_signature",
                            "The saved matrix or dimension representation has not been qualified.", location)
                if member.primitive == (1228, 93) and member.flags == 0x11000:
                    require(term.dtype == "array:f64" and self.is_wired(term.uid),
                            "atan2_signature", "Expected wired rank-one DBL ports for this atan2 variant.", location)
                elif member.primitive in REAL_MATH or member.primitive == (1228, 93):
                    binary = len(names) == 3
                    flags = (1, 0, 0x10000) if binary else (1, 0x10000)
                    require(member.flags == (0x10000 if binary else 0)
                            and term.dtype == "f64" and term.binding_flags == flags[slot]
                            and term.override is None and term.source == output and self.is_wired(term.uid),
                            "math_signature", "Expected the exact wired DBL parameter signature.", location)
                if member.primitive in ((1151, 65), (1152, 66)):
                    require(member.flags == 0 and term.dtype == ("c32" if member.primitive == (1151, 65) else "c64")
                            and term.binding_flags == int(output) and term.override is None
                            and term.source == output and self.is_wired(term.uid),
                            "complex_signature", "Expected a wired, same-precision complex conversion.", location)
                if member.primitive == (1510, 124):
                    require(member.flags == 0x1000 and term.dtype == ("i32" if slot == 1 else "string")
                            and (slot == 3 or self.is_wired(term.uid)), "pick_line_signature",
                            "The saved Pick Line connectors differ from the qualified signature.", location)
                if member.primitive == (1166, 160):
                    require(member.flags == 0 and term.dtype == ("f32" if slot == 0 else "u32")
                            and self.is_wired(term.uid), "type_cast_signature",
                            "Expected a wired SGL operand, U32 type model and U32 result.", location)
                result_override = member.primitive == (1815,147) and slot == 0
                require(term.binding_kind == ("overridableParm" if result_override else "parm")
                        and (not result_override or (term.override is None and term.dtype == "u32"))
                        and bool(term.binding_flags & 1) == output,
                        "primitive_signature", "The saved NI parameter direction is inconsistent.", location)
                if self.is_wired(term.uid):
                    self.port(term.uid, id_, name, term.dtype, output)
            type_ = ("frog.core." + op.split(".")[1] if op in ("boolean.and", "boolean.or", "boolean.xor", "boolean.not")
                     else "frog.studio." + op)
            self.node(member.diagram, member.uid, operation(id_, type_, op), member.bounds)
            return
        if member.primitive == (1056, 108):
            # The persisted GS port named "quotient" is the R socket; "remainder" is IQ.
            catalog, outputs, inputs = QUOTIENT_REMAINDER
            ports = {(slot < len(outputs), slot): name for slot, name in enumerate(outputs + inputs)}
            terms = [self.graph.terms[uid] for uid in member.terms]
            keys = [(t.source, t.parameter or 0) for t in terms]
            require(len(keys) == len(ports) and set(keys) == ports.keys() and
                    len({t.dtype for t in terms}) == 1 and
                    all(t.binding_kind == "parm" for t in terms) and
                    (terms[0].dtype in ("i32", "u32") or
                     (terms[0].dtype == "f64" and member.flags == 0x10000 and
                      all(t.binding_flags == (1 if t.source else 0x10000) and
                          t.override is None and self.is_wired(t.uid) for t in terms))), "primitive_signature",
                    "Unexpected Quotient & Remainder parameters or representation.", location)
            id_ = f"lv-operation-{member.uid}"
            # Only I32 and U32 have a fixed mode. DBL is inferred from both wired inputs.
            fixed = {} if terms[0].dtype == "f64" else {"value_type": terms[0].dtype}
            self.node(member.diagram, member.uid, operation(id_, "frog.studio.numeric.quotient_remainder",
                      catalog, **fixed), member.bounds)
            for term, key in zip(terms, keys):
                self.port(term.uid, id_, ports[key], term.dtype, term.source)
            return
        signature = OPERATIONS.get(member.primitive)
        require(signature is not None, "primitive", f"Unqualified LabVIEW primitive {member.primitive}.", location)
        target_kind, palette, _, _, parameters = signature
        terms = [self.graph.terms[uid] for uid in member.terms]
        outputs = [term for term in terms if term.source]
        inputs = [term for term in terms if not term.source]
        widened = {term.uid for term in inputs
                   if member.primitive == (1050, 103) and len(outputs) == 1 and outputs[0].dtype == "i32"
                   and term.dtype in ("i16", "u8") and term.flags & 0x40000}
        input_types = ["i32" if term.uid in widened else term.dtype for term in inputs]
        require(len(outputs) == 1 and matches_operation_types(member.primitive, input_types, outputs[0].dtype),
                "primitive_signature", "Saved terminals do not match the qualified operation's exact type and directions.", location)
        output = outputs[0]
        expected_result = result_binding(member.primitive)
        require((output.binding_kind, output.override) == expected_result,
                "primitive_result", "The saved primitive result configuration is outside this profile.", location)
        id_ = f"lv-operation-{member.uid}"
        self.node(member.diagram, member.uid, operation(id_, target_kind, palette), member.bounds)
        self.source_nodes[-1].update(source_operation=palette, primitive_identity=list(member.primitive))
        self.port(output.uid, id_, "count" if palette == "structures.tick_count" else "result", output.dtype, True)
        if inputs:
            by_parameter = {term.parameter: term for term in inputs if term.binding_kind == "parm"}
            require(by_parameter.keys() == {parameter for parameter, _ in parameters}, "primitive_input_order",
                    "The saved parameter identities do not match the qualified operation.", location)
            for parameter, name in parameters:
                term = by_parameter[parameter]
                if term.uid not in widened:
                    self.port(term.uid, id_, name, term.dtype, False)
                    continue
                cast = f"lv-widen-{term.uid}"
                self.node(member.diagram, term.uid,
                          operation(cast, "frog.studio.numeric.conversion.to_i32", "numeric.conversion.to_i32"),
                          adaptation=f"Saved {term.dtype.upper()} to I32 Add input coercion")
                self.port(term.uid, cast, "value", term.dtype, False)
                self.add_adaptation_edge(member.diagram, cast + "-edge",
                                         Connector(cast, "result", "i32", True),
                                         Connector(id_, name, "i32", False))

    def project_indexed_real_unary(self, member, terms):
        location = f"BDHb/uid:{member.uid}"
        slots = {term.parameter or 0: term for term in terms}
        require(member.flags == 0x1000 and len(terms) == 2 and slots.keys() == {0, 1}
                and all(term.dtype == "array:f64" and term.binding_kind == "parm"
                        and term.override is None and term.source == (slot == 0)
                        and bool(term.binding_flags & 1) == (slot == 0) and self.is_wired(term.uid)
                        for slot, term in slots.items()),
                "primitive_signature", "Only the exact fully wired rank-1 DBL unary math signature is supported.", location)
        # Translate elementwise application into the existing native indexed For.
        # The scalar operation is real and editable, and stays in the source region.
        palette = SCALAR_PORTS[member.primitive][0]
        id_ = f"lv-operation-{member.uid}"
        frame_id = f"{id_}-indexed"
        frame = indexed_f64_frame(frame_id, operation(id_, "frog.studio." + palette, palette), "x")
        body = frame["regions"][0]["diagram"]
        self.node(member.diagram, member.uid, frame, member.bounds, "indexed_rank1_f64")
        self.source_nodes.append({"id": id_, "uid": member.uid, "diagram_uid": member.diagram,
                                  "target_region": frame_id + "/body", "source_bounds": member.bounds,
                                  "source_operation": palette, "primitive_identity": list(member.primitive)})
        self.port(slots[1].uid, frame_id, boundary_port("values", "input"), slots[1].dtype, False)
        self.port(slots[0].uid, frame_id, boundary_port("results", "output"), slots[0].dtype, True)
        self.adaptations.append({"uid": member.uid, "kind": "indexed_rank1_f64", "frame_id": frame_id,
                                 "scalar_id": id_, "edges": [edge["id"] for edge in body["edges"]]})

    def compound_add(self, member):
        location = f"BDHb/uid:{member.uid}"
        inputs = member.operand_bindings
        ordered = (*inputs, member.result_binding)
        terms = {self.graph.terms[t].binding_uid: self.graph.terms[t] for t in member.terms}
        require(member.flags == 0x80000 and 2 <= len(inputs) <= 16 and len(member.terms) == len(ordered)
                and len(set(ordered)) == len(ordered) and terms.keys() == set(ordered),
                "compound_mode", "Expected ordered numeric addition inputs and their aggregate.", location)
        node_id = f"lv-compound-{member.uid}"
        self.node(member.diagram, member.uid, operation(node_id, "frog.core.add", "numeric.add"), member.bounds)
        for i, binding in enumerate(ordered):
            term = terms[binding]
            output = i == len(inputs)
            require(term.binding_kind == "cpdArithDCO" and term.dtype == "f64"
                    and term.binding_flags == (1 if output else 0x40000) and term.source == output
                    and self.is_wired(term.uid), "compound_operand",
                    "Only fully wired plain DBL addition without inverted terminals is qualified.", location)
            port = "result" if output else ("a", "b")[i] if i < 2 else f"input_{i+1}"
            self.port(term.uid, node_id, port, term.dtype, output)

    def append(self, member):
        location = f"BDHb/uid:{member.uid}"
        terms = [self.graph.terms[uid] for uid in member.terms]
        if member.flags == 0x200000 and any(t.dtype == "array<f64,rank=2>" for t in terms):
            bindings = (*member.operand_bindings, member.result_binding)
            by_binding = {t.binding_uid: t for t in terms}
            columns = len(member.operand_bindings)
            require(1 <= columns <= 32 and len(terms) == len(bindings) == len(set(bindings))
                    and set(bindings) == by_binding.keys(),
                    "matrix_build_signature", "Expected 1..32 ordered columns and a matrix result.", location)
            ordered = [by_binding[b] for b in bindings]
            require(all(t.binding_kind == "aBuildDCO" and t.source == (i == columns)
                        and t.binding_flags == int(i == columns)
                        and t.dtype == ("array<f64,rank=2>" if i == columns else "array:f64") and self.is_wired(t.uid)
                        for i, t in enumerate(ordered)),
                    "matrix_build_type", "Expected ordered DBL vectors connected to Build Matrix.", location)
            node_id = f"lv-build-matrix-{member.uid}"
            self.node(member.diagram, member.uid, operation(node_id, "frog.studio.array.matrix.build",
                      "array.matrix.build", array_function_terminals=columns), member.bounds)
            for i, term in enumerate(ordered):
                port = "result" if i == columns else f"element{i + 1}"
                self.port(term.uid, node_id, port, term.dtype, term.source)
            return
        ports = append_ports(member.flags, member.operand_bindings, member.result_binding,
                             [(t.uid, t.binding_uid, t.binding_kind, tunnel_type(t.dtype), t.binding_flags, t.source)
                              for t in terms])
        require(ports, "build_array_signature",
                "Build Array requires 1..32 matching scalar or rank-one rows with a rank-one result.", location)
        id_ = f"lv-build-array-{member.uid}"
        self.node(member.diagram, member.uid, operation(id_, "frog.studio.array.build", "array.build",
                  build_array_inputs=len(member.operand_bindings), build_array_concatenate=member.flags == 0x10000), member.bounds)
        self.source_nodes[-1].update(source_operation="array.build", operand_bindings=list(member.operand_bindings))
        for term in terms:
            self.port(term.uid, id_, ports[term.uid], term.dtype, term.source)

    def array_access(self, member):
        replace = member.kind == "aReplace"
        location = f"BDHb/uid:{member.uid}"
        terms = [self.graph.terms[uid] for uid in member.terms]
        if (member.kind, member.flags) in (("subset", 0x600000), ("aReplace", 0x640000)):
            self.submatrix(member, terms, replace)
            return
        roles = {t.binding_flags: t for t in terms}
        matrix_operations = {
            ("aIndx", 0x200000): "get_elements", ("aIndx", 0x400000): "get_diagonal",
            ("aReplace", 0x240000): "set_elements", ("aReplace", 0x440000): "set_diagonal",
        }
        matrix_op = matrix_operations.get((member.kind, member.flags))
        if matrix_op:
            self.matrix_access(member, terms, roles, matrix_op)
            return
        if member.kind == "subset":
            names = {0x10000:"array", 0:"index", 0x20000:"length", 1:"result"}
            require(len(terms)==4 and names.keys()==roles.keys() and roles[1].binding_uid==member.result_binding
                    and roles[1].dtype==roles[0x10000].dtype and roles[1].dtype.startswith("array:")
                    and roles[0].dtype==roles[0x20000].dtype=="i32",
                    "array_subset", "Only a rank-one Array Subset has this terminal arrangement.", location)
            id_=f"lv-subset-{member.uid}"
            self.node(member.diagram, member.uid, operation(id_, "frog.studio.array.subset", "array.subset"), member.bounds)
            for role, term in roles.items():
                if self.is_wired(term.uid):
                    self.port(term.uid, id_, names[role], term.dtype, role==1)
            return
        operands = {0x20000: "array", 0x600000: "index", 1: "result" if replace else "element"}
        if replace:
            operands[0x40000] = "subset"
        require(len(terms) == len(operands) and roles.keys() == operands.keys() and
                roles[1].binding_uid == member.result_binding and
                tuple(roles[key].binding_uid for key in ((0x40000, 0x600000) if replace else (0x600000,)))
                == member.operand_bindings,
                "array_access", "The source is not a single indexed element access.", location)
        array_type = roles[0x20000].dtype
        element_type = array_type[6:] if array_type.startswith("array:") else None
        if not replace:
            from import_labview_heap_graph import DATE_RECORD_NATIVE

            item = roles[1].dtype
            cluster_index = (member.kind == "aIndx" and member.flags == 0x81000 and item.startswith("cluster<")
                             and all(t.binding_kind == "aIDCO" and t.override is None
                                     and t.source == (role == 1) for role, t in roles.items()))
            if (item in ("path", DATE_RECORD_NATIVE) or cluster_index) and array_type == f"array<{item}>":
                element_type = item
        if not replace and array_type == "array<variant>" and roles[1].waveform:
            from import_labview_interfaces import F64_WAVEFORM_TYPE

            require(roles[0x20000].waveform_source_type == f"array<{F64_WAVEFORM_TYPE}>", "waveform_index_signature",
                    "Index Array must select a Waveform from a saved Waveform Array.", location)
            element_type = "variant"
        require(element_type is not None and roles[0x600000].dtype == "i32" and
                roles[1].dtype == (array_type if replace else element_type) and
                (not replace or roles[0x40000].dtype == array_type[6:]
                     or (member.flags == 0x41000 and array_type == "array:i32"
                         and roles[0x40000].dtype == array_type
                         and all(t.binding_kind == "aRepDCO" and t.override is None
                                 and t.source == (role == 1) for role, t in roles.items()))), "array_access_type",
                "The source Array, index and element types do not agree.", location)
        op = "array.replace_subset" if replace else "array.index"
        id_ = f"lv-array-{member.uid}"
        node = operation(id_, "frog.studio." + op, op)
        if not replace:
            node["index_default_if_out_of_bounds"] = True
        self.node(member.diagram, member.uid, node, member.bounds)
        for role, term in roles.items():
            self.port(term.uid, id_, operands[role], term.dtype, role == 1)

    def submatrix(self, member, terms, writing):
        matrix = "array<f64,rank=2>"
        # NI's termList preserves both endpoints of each inclusive range.
        signature = [("matrix", matrix, 0x20000 if writing else 0x10000), ("result", matrix, 1)]
        if writing:
            signature.append(("subset", "f64", 0x40000))
        signature.extend((("row", "i32", 0x200000 if writing else 0), ("rows", "i32", 0),
                          ("column", "i32", 0), ("columns", "i32", 0x400000 if writing else 0)))
        operand_positions = (2, 3, 4, 5, 6) if writing else (2, 4)
        require(len(terms) == len(signature) and terms[1].binding_uid == member.result_binding
                and tuple(terms[i].binding_uid for i in operand_positions) == member.operand_bindings
                and all(t.binding_kind == ("aRepDCO" if writing else "subsetDCO") and t.dtype == dtype
                        and t.binding_flags == flags and t.source == (port == "result") and self.is_wired(t.uid)
                        for t, (port, dtype, flags) in zip(terms, signature)),
                "submatrix_signature", "Expected the saved, wired DBL matrix and ordered I32 bounds.", f"BDHb/uid:{member.uid}")
        op = "array.matrix." + ("set_subset" if writing else "get_subset")
        node_id = f"lv-matrix-{member.uid}"
        self.node(member.diagram, member.uid, operation(node_id, "frog.studio." + op, op), member.bounds)
        for term, (port, dtype, _) in zip(terms, signature):
            self.port(term.uid, node_id, port, dtype, term.source)

    def matrix_access(self, member, terms, roles, matrix_op):
        location = f"BDHb/uid:{member.uid}"
        matrix_type = "array<f64,rank=2>"
        writing = member.kind == "aReplace"
        diagonal = matrix_op.endswith("diagonal")
        index_names = ("diagonal", "column") if diagonal else ("row_indices", "column_indices")
        values_name = "diagonal_values" if diagonal else "elements"
        signature = {0x20000: ("matrix", matrix_type), 0x200000: (index_names[0], "i32"),
                     0x400000: (index_names[1], "i32"),
                     1: ("result" if writing else values_name, matrix_type if writing or diagonal else "f64")}
        operand_roles = (0x200000, 0x400000)
        if writing:
            signature[0x40000] = (values_name, "f64")
            operand_roles = (0x40000, *operand_roles)
        require(len(terms) == len(signature) and roles.keys() == signature.keys()
                and roles[1].binding_uid == member.result_binding
                and tuple(roles[r].binding_uid for r in operand_roles) == member.operand_bindings
                and all(roles[r].dtype == dtype and roles[r].source == (r == 1)
                        and roles[r].binding_kind == ("aRepDCO" if writing else "aIDCO")
                        for r, (_, dtype) in signature.items()),
                "matrix_access_signature", "The saved Matrix element/diagonal connectors differ from the qualified signature.", location)
        if matrix_op == "get_elements":
            require(all(self.is_wired(roles[r].uid) for r in operand_roles), "matrix_access_indices",
                    "Scalar Matrix extraction requires two connected scalar index terminals.", location)
        op = "array.matrix." + matrix_op
        node_id = f"lv-matrix-{member.uid}"
        self.node(member.diagram, member.uid, operation(node_id, "frog.studio." + op, op), member.bounds)
        for role, (name, dtype) in signature.items():
            term = roles[role]
            if self.is_wired(term.uid):
                self.port(term.uid, node_id, name, dtype, role == 1)

    def array_transform(self, member):
        """Use saved DCO identities for repeated rows and flags for distinct terminal roles."""
        location = f"BDHb/uid:{member.uid}"
        terms = {self.graph.terms[uid].binding_uid: self.graph.terms[uid] for uid in member.terms}
        rows = member.operand_bindings
        aggregate = terms.get(member.result_binding)
        reshape_i32 = member.kind == "aReshape" and member.flags == 0x1000
        require(len(terms) == len(member.terms) and aggregate is not None
                and (aggregate.dtype.startswith("array:") or (reshape_i32 and aggregate.dtype == "array<i32,rank=2>"))
                and rows and len(rows) == len(set(rows)) and all(uid in terms for uid in rows),
                "array_transform", "Array rows or aggregate do not resolve to unique terminals.", location)
        array = aggregate.dtype
        element = array.removeprefix("array:")
        operations = {
            "aInit": ("array.initialize", "aInitDCO", 0),
            "aReshape": ("array.reshape", "aReshapeDCO", 0x40000),
            "aDelete": ("array.delete", "aDelDCO", 0x40000),
            "aInsert": ("array.insert", "aInsDCO", 0x40000),
            "decimate": ("array.decimate_1d", "decimateDCO", 0x10000),
            "interLeave": ("array.interleave_1d", "interLeaveDCO", 0),
        }
        op, dco, flags = operations[member.kind]
        observed_flags = (flags, 0x1000) if member.kind == "aInit" else (flags,)
        saved_i32 = reshape_i32 or (member.kind in ("interLeave", "decimate")
                                   and array == "array:i32" and member.flags == (flags | 0x1000))
        require((member.flags in observed_flags or saved_i32)
                and all(t.binding_kind == dco for t in terms.values())
                and (not saved_i32 or all(t.override is None for t in terms.values())),
                "array_transform", "Unexpected function configuration or terminal class.", location)
        configuration = {}
        if reshape_i32:
            data = [t for t in terms.values() if t.binding_flags == 0x20000 and not t.source]
            rank_types = ("array:i32", "array<i32,rank=2>")
            require(len(data) == 1 and data[0].dtype in rank_types and len(rows) in (1, 2)
                    and aggregate.dtype == rank_types[len(rows)-1] and aggregate.binding_flags == 1
                    and aggregate.source and len(terms) == len(rows) + 2
                    and all(not terms[k].source and terms[k].binding_flags == 0 and terms[k].dtype == "i32" for k in rows),
                    "array_transform", "Reshape requires its ordered dimensions and a matching rank and element type.", location)
            ports = {data[0].binding_uid: "array", aggregate.binding_uid: "result"}
            ports.update(zip(rows, ("dimension_size", "input_3")))
            configuration["reshape_array_dimensions"] = len(rows)
        elif member.kind in ("decimate", "interLeave"):
            decimate = member.kind == "decimate"
            require(len(rows) == 2 and set(terms) == {*rows, aggregate.binding_uid}
                    and aggregate.source != decimate and aggregate.binding_flags == int(not decimate)
                    and all(terms[k].dtype == array and terms[k].source == decimate
                            and terms[k].binding_flags == int(decimate) for k in rows),
                    "array_transform", "Expected two ordered rank-one rows and the matching aggregate.", location)
            names = ("first", "second") if decimate else ("array_a", "array_b")
            ports = {rows[0]: names[0], rows[1]: names[1], aggregate.binding_uid: "array" if decimate else "result"}
            configuration["array_function_terminals"] = len(rows)
        else:
            # Each signature describes the DCO flags, native port and exact source type.
            signatures = {
                "aInit": ((0x20000, "element", element), (0, "size", "i32")),
                "aReshape": ((0x20000, "array", array), (0, "dimension_size", "i32")),
                "aDelete": ((0x20000, "array", array), (0x600000, "index", "i32"),
                            (0x40000, "length", "i32"), (0x40001, "deleted", array)),
                "aInsert": ((0x20000, "array", array), (0x600000, "index", "i32"), (0x40000, "subset", element)),
            }
            signature = (*signatures[member.kind], (1, "result", array))
            roles = {t.binding_flags: t for t in terms.values()}
            require(len(terms) == len(roles) == len(signature) and aggregate.binding_flags == 1
                    and all(f in roles and roles[f].dtype == ty and roles[f].source == bool(f & 1)
                            for f, _, ty in signature), "array_transform", "Array terminal types or directions differ.", location)
            row_flags = {"aInit": (0,), "aReshape": (0,), "aDelete": (0x600000,), "aInsert": (0x600000, 0x40000)}
            require(rows == tuple(roles[f].binding_uid for f in row_flags[member.kind]),
                    "array_transform", "The saved array operand order differs.", location)
            ports = {roles[f].binding_uid: name for f, name, _ in signature}
        id_ = f"lv-array-{member.uid}"
        self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op, **configuration), member.bounds)
        for key, term in terms.items():
            self.port(term.uid, id_, ports[key], term.dtype, term.source)

    def cluster(self, member):
        bundle = member.kind == "mux"
        terms = [self.graph.terms[uid] for uid in member.terms]
        aggregate = [t for t in terms if t.binding_uid == member.result_binding]
        fields = {t.binding_uid: t for t in terms if t.binding_uid != member.result_binding}
        ordered = member.operand_bindings
        location = f"BDHb/uid:{member.uid}"
        require(aggregate and len(ordered) == len(set(ordered)) and set(ordered) == fields.keys(),
                "cluster_bindings", "The Cluster members do not agree with the ordered binding list.", location)
        require(tuple(fields[key].dtype for key in ordered) == member.cluster_field_types
                and all(term.source != bundle for term in fields.values())
                and len(terms) == len(aggregate) + len(ordered),
                "cluster_type", "Cluster fields or directions differ from their ordered source descriptors.", location)
        wired_aggregate = [term for term in aggregate if self.is_wired(term.uid)]
        # A Bundle result DCO may have several source terminal UIDs. Only a
        # UID present on a source signal represents a connected producer.
        roles = [term.source for term in aggregate if not bundle or not term.source or term in wired_aggregate]
        require(len(roles) == len(set(roles)), "cluster_type",
                "More than one aggregate terminal claims the same Cluster port.", location)
        op = "cluster.bundle" if bundle else "cluster.unbundle"
        id_ = f"lv-cluster-{member.uid}"
        self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op,
                  cluster_function_terminals=len(ordered)), member.bounds)
        for term in wired_aggregate:
            require(bundle or not term.source, "cluster_type", "Unbundle must read its cluster.", location)
            self.port(term.uid, id_, "result" if term.source else "cluster", term.dtype, term.source)
        for i, key in enumerate(ordered, 1):
            term = fields[key]
            self.port(term.uid, id_, f"element{i}", term.dtype, not bundle)

    def root_terminal(self, term):
        location = f"BDHb/uid:{term.uid}"
        if term.binding_kind == "fPDCO":
            widget = self.graph.widgets.get(term.binding_uid)
            require(widget and term.binding_uid not in self.mapped_widgets and term.dtype == widget.dtype
                    and term.source == (widget.role == "control"), "panel_terminal",
                    "The diagram terminal must identify one panel object with the same role and type.", location)
            self.mapped_widgets.add(term.binding_uid)
            id_ = f"lv-terminal-{term.uid}"
            self.node(term.diagram, term.uid, {"id": id_, "kind": "widget_value", "type": tunnel_type(term.dtype),
                      "widget": f"lv-widget-{term.binding_uid}", "label_visible": True}, term.bounds)
            self.port(term.uid, id_, "value", term.dtype, term.source)
        elif term.binding_kind == "bDConstDCO":
            require(term.source and term.value is not None, "diagram_constant",
                    "The constant must have a decoded value and a source port.", location)
            if isinstance(term.value, SavedNaN):
                # Construct the DBL from its original bits, including its sign and payload.
                node_id = f"lv-constant-{term.uid}"
                catalog = "numeric.data_manipulation.reinterpret_number"
                cast = operation(node_id, "frog.studio." + catalog, catalog)
                self.node(term.diagram, term.uid, cast, term.bounds)
                for port, dtype, value in (("data_in", "u64", term.value.bits), ("type", "f64", 0.0)):
                    literal = convert_constant(f"{term.uid}-{port}", dtype, value, 0, 0)
                    self.node(term.diagram, term.uid, literal)
                    self.add_adaptation_edge(term.diagram, f"{node_id}-{port}-wire",
                                             Connector(literal["id"], "value", dtype, True),
                                             Connector(node_id, port, dtype, False))
                self.port(term.uid, node_id, "data_out", term.dtype, True)
                self.adaptations.append({"uid": term.uid, "kind": "ieee_nan_literal",
                                         "bits": f"{term.value.bits:016x}"})
                return
            if term.dtype.startswith("enum<") or (isinstance(term.value, dict) and "ring_constant" in term.value):
                payload = term.value
            elif term.dtype.startswith("cluster<"):
                payload = operation(f"lv-constant-{term.uid}", "frog.studio.cluster.constant","cluster.constant",
                                    cluster_constant_collapsed=True)
                for i,(field_id,label,dtype,value) in enumerate(term.value,1):
                    child=convert_constant(f"{term.uid}-field-{i}",dtype,value,8,24+(i-1)*32)
                    child.update(constant_owner_node_id=payload["id"],constant_field_id=field_id,
                                 constant_field_order=i-1,label=label,label_visible=False)
                    self.node(term.diagram,term.uid,child)
            else:
                payload = (empty_array_constant(f"lv-constant-{term.uid}", term.dtype[6:]) if term.dtype.startswith("array:")
                           else convert_constant(term.uid, term.dtype, term.value, 0, 0))
            self.node(term.diagram, term.uid, payload, term.bounds)
            self.port(term.uid, payload["id"], "value", term.dtype, True)
        else:
            require(term.binding_uid in self.boundaries or term.uid in self.ports, "diagram_terminal",
                    f"Unsupported saved terminal class '{term.binding_kind}'.", location)

    def project_diagram(self, uid):
        for member_uid in self.graph.diagrams[uid].nodes:
            member = self.graph.nodes[member_uid]
            if member.kind == "flatSequence":
                projected = structure(f"lv-sequence-{member.uid}", "sequence_structure")
                self.node(uid, member.uid, projected, member.bounds)
                for region in self.sequence(member, projected):
                    self.project_diagram(region)
            elif member.kind == "forLoop":
                require(len(member.regions) == 1, "for_regions", "One source For body is required.", f"BDHb/uid:{member.uid}")
                projected = structure(f"lv-for-{member.uid}", "for_loop")
                self.node(uid, member.uid, projected, member.bounds)
                body, = member.regions
                projected["regions"] = [{"id": "body", "diagram": self.diagrams[body]}]
                self.shift_registers(member, projected)
                self.project_diagram(body)
            elif member.kind == "nMux" and member.uid not in self.graph.resource_nodes:
                self.build_waveform(member)
            elif member.kind == "prim" or member.uid in self.graph.resource_nodes:
                self.primitive(member)
            elif member.kind == "fBox":
                self.formula_box(member)
            elif member.kind == "exprNode":
                self.expression(member)
            elif member.kind in ("select", "whileLoop"):
                target, endpoints, notes = self.graph.region_owners[member.uid]
                location = f"BDHb/uid:{member.uid}"
                for note in notes:
                    binding = note.get("binding_uid")
                    faces = [self.graph.terms[i] for i in endpoints if self.graph.terms[i].binding_uid==binding]
                    adapted_index = (note["code"]=="native_boundary_type_differs" and len(faces)==1
                                     and faces[0].binding_kind=="lCnt" and faces[0].dtype=="i32")
                    stop = (note["code"]=="loop_condition_polarity_unqualified" and len(faces)==1
                            and faces[0].binding_kind=="lTst" and faces[0].binding_flags==0x10001)
                    initialized_pair = False
                    if note["code"]=="register_lifetime_unqualified":
                        placements = target["structure_tunnels"]
                        tunnel = next((t for t in placements if t["id"]==f"lv-tunnel-{binding}"), {})
                        pair = tunnel.get("shift_register_pair_id")
                        both = [t for t in placements if pair and t.get("shift_register_pair_id")==pair]
                        pair_ids = {int(t["id"].removeprefix("lv-tunnel-")) for t in both}
                        pair_faces = [self.graph.terms[tid] for tid in endpoints
                                      if self.graph.terms[tid].binding_uid in pair_ids]
                        initialized_pair = (
                            len(both) == 2 and len(pair_faces) == 4
                            and {t["output_from_structure"] for t in both} == {False, True}
                            and all(self.is_wired(face.uid) or
                                    (face.binding_kind == "rSR" and face.source and face.diagram == member.diagram)
                                    for face in pair_faces)
                        )
                    require(adapted_index or stop or initialized_pair, note["code"], note["message"], location)
                self.node(uid,member.uid,target,member.bounds)
                for tid,(node_id,name) in endpoints.items():
                    t=self.graph.terms[tid]
                    if name=="iteration" and self.is_wired(tid):
                        cast=f"lv-body32-{t.binding_uid}"
                        self.node(t.diagram,t.binding_uid,operation(cast,"frog.studio.numeric.conversion.to_i32","numeric.conversion.to_i32"),
                                  adaptation="While iteration remains a signed I32")
                        self.add_adaptation_edge(t.diagram,cast+"-edge",Connector(node_id,name,"i64",True),Connector(cast,"value","i64",False))
                        self.port(tid,cast,"result","i32",True)
                    else:
                        self.port(tid,node_id,name,t.dtype,t.source)
                for region, row in zip(member.regions,target["regions"]):
                    row["diagram"]=self.diagrams[region]
                    self.project_diagram(region)
            elif member.kind in ("Class0189", "Class018B"):
                is_map = member.kind == "Class018B"
                collection = "map" if is_map else "set"
                columns = ("key", "value") if is_map else ("element",)
                dco = "Class018C" if is_map else "Class018A"
                location = f"BDHb/uid:{member.uid}"
                terms = {self.graph.terms[i].binding_uid: self.graph.terms[i] for i in member.terms}
                inputs = member.operand_bindings
                result = terms.get(member.result_binding)
                require(result and result.source and inputs and len(inputs) % len(columns) == 0
                        and len(terms) == len(inputs) + 1 == len(member.terms) and len(set(inputs)) == len(inputs)
                        and all(term.binding_kind == dco for term in terms.values())
                        and all(uid in terms and not terms[uid].source for uid in inputs),
                        collection + "_signature", "Inconsistent collection builder bindings.", location)
                operands = [terms[uid] for uid in inputs]
                groups = [operands[i:i + len(columns)] for i in range(0, len(operands), len(columns))]
                for group in groups:
                    types = ",".join(tunnel_type(term.dtype) for term in group)
                    require(f"{collection}<{types}>" == result.dtype, collection + "_signature",
                            "The row types disagree with the collection output.", location)
                rows = [f"row_{index}" for index in range(len(groups))]
                op = f"collection.{collection}.build"
                id_ = f"lv-{collection}-{member.uid}"
                self.node(member.diagram, member.uid, operation(id_, "frog.studio." + op, op,
                    studio_collection_build={"profile":"frog.studio.collection@1", "rows":rows,
                                             "next_row_serial":str(len(rows))}), member.bounds)
                self.port(result.uid, id_, collection, result.dtype, True)
                for row, group in zip(rows, groups):
                    for column, term in zip(columns, group):
                        self.port(term.uid, id_, f"row:{row}:{column}", term.dtype, False)
            elif member.kind == "aBuild":
                self.append(member)
            elif member.kind == "cpdArith":
                self.compound_add(member)
            elif member.kind == "concat":
                parts = {self.graph.terms[i].binding_uid:self.graph.terms[i] for i in member.terms}
                ordered = (*member.operand_bindings, member.result_binding)
                require(len(parts) == len(ordered) == len(set(ordered)) and 3 <= len(ordered) <= 17
                        and set(ordered) == parts.keys()
                        and (member.flags in (0, 0x1000, 0x11000)
                             # The saved 0x10000 form requires wired, non-overridden
                             # scalar String inputs. Check the actual DCOs below.
                             or (member.flags == 0x10000
                                 and all(parts[key].binding_flags == 0x40000 for key in ordered[:-1])))
                        and all(parts[key].binding_kind == "concatDCO"
                                and (parts[key].binding_flags == 0 or
                                     (parts[key].binding_flags == 0x40000 and parts[key].dtype == "string"
                                      and parts[key].override is None and self.is_wired(parts[key].uid)))
                                and not parts[key].source and parts[key].dtype in ("string", "array:string")
                                for key in ordered[:-1])
                        and parts[ordered[-1]].binding_kind == "concatDCO"
                        and parts[ordered[-1]].binding_flags == 1 and parts[ordered[-1]].source
                        and parts[ordered[-1]].dtype == "string", "concatenate_signature",
                        "Expected 2 to 16 ordered String or rank-one String Array inputs and a String output.",
                        f"BDHb/uid:{member.uid}")
                id_ = f"lv-concat-{member.uid}"
                self.node(uid, member.uid, operation(id_, "frog.studio.string.concatenate", "string.concatenate"), member.bounds)
                inputs = ("a", "b", *(f"input_{i}" for i in range(3, len(ordered))))
                for key, name in zip(ordered, (*inputs, "result"), strict=True):
                    self.port(parts[key].uid, id_, name, parts[key].dtype, name == "result")
            elif member.kind in ("aIndx", "aReplace", "subset"):
                self.array_access(member)
            elif member.kind in ("aInit", "aReshape", "aDelete", "aInsert", "decimate", "interLeave"):
                self.array_transform(member)
            elif member.kind in ("mux", "demux"):
                self.cluster(member)
            elif member.kind == "sRN":
                for term_uid in member.terms:
                    self.root_terminal(self.graph.terms[term_uid])
            else:
                require(False, "diagram_node", f"Unsupported diagram class '{member.kind}'.", f"BDHb/uid:{member.uid}")

        for signal in self.graph.diagrams[uid].signals:
            if signal.uid in self.sequence_carries:
                continue
            location = f"BDHb/uid:{signal.uid}"
            origin = self.ports.get(signal.source)
            require(origin and origin.source, "signal_source", "The source wire has no projected producer.", location)
            for consumer in signal.targets:
                if consumer in self.type_model_consumers:
                    continue
                target = self.ports.get(consumer)
                require(target and not target.source, "signal_target", "The wire has no projected consumer.", location)
                driver = origin if origin.dtype == target.dtype else self.relabel_cluster(uid, signal, consumer, origin, target)
                id_ = f"lv-signal-{signal.uid}-{consumer}"
                self.diagrams[uid]["edges"].append(wire(id_, driver, target))
                self.source_edges.append({"id": id_, "signal_uid": signal.uid,
                                          "producer_uid": signal.source, "consumer_uid": consumer})


def arrange_formula_tree(diagram):
    """Place each arithmetic subtree on its own rows before the Studio layout pass."""
    nodes = {n["id"]: n for n in diagram["nodes"]}
    inputs = {uid: [] for uid in nodes}
    producers = set()
    for edge in diagram["edges"]:
        origin, target = edge["from"]["node"], edge["to"]["node"]
        if origin in producers or origin not in nodes or target not in nodes:
            return  # Keep the regular DAG placement for fan-out.
        producers.add(origin)
        inputs[target].append((edge["to"]["port"], origin))
    roots = nodes.keys() - producers
    if len(roots) != 1:
        return
    sink, = roots
    if nodes[sink]["kind"] != "widget_value" or len(inputs[sink]) != 1:
        return
    # Draw from the indicator back to its producers, in port order.
    # A second operand starts below the full subtree feeding the first.
    positions = {}
    next_row = 100

    def place(uid, depth):
        nonlocal next_row
        children = sorted(inputs[uid])
        if children:
            first = place(children[0][1], depth + 1)
            center = first + (9 if len(children) == 2 else 0)
            for _, child in children[1:]:
                place(child, depth + 1)
        else:
            center = next_row
            next_row += 66
        positions[uid] = depth, center
        return center

    place(sink, 0)
    if positions.keys() != nodes.keys():
        return
    leftmost = max(depth for depth, _ in positions.values())
    for uid, (depth, center) in positions.items():
        box = nodes[uid]["layout"]
        box["x"] = 212 + 158 * (leftmost - depth) - box["width"] / 2
        box["y"] = center - box["height"] / 2


def arrange(diagram, left, top):
    """Arrange editable nodes by signal dependencies and retain roomy region bounds."""
    nodes = {item["id"]: item for item in diagram["nodes"] if not item.get("constant_owner_node_id")}
    parents = {id_: set() for id_ in nodes}
    for edge in diagram["edges"]:
        origin, target = edge["from"]["node"], edge["to"]["node"]
        feedback_write = (target in nodes and nodes[target]["type"] == "frog.studio.structures.feedback_node"
                          and edge["to"]["port"] == "value")
        if origin in nodes and target in nodes and origin != target and not feedback_write:
            parents[target].add(origin)
    done = set()
    x = left + 28
    ceiling = top + 180
    while len(done) < len(nodes):
        group = [id_ for id_, inputs in parents.items() if id_ not in done and inputs <= done]
        require(group, "diagram_cycle", "The local chart contains an unresolved non-state cycle.", "BDHb")
        y, width = top + 70, 0
        for id_ in group:
            node = nodes[id_]
            if node["kind"] == "structure":
                region_left = x
                region_bottom = y
                for region in node["regions"]:
                    changed_right, changed_bottom = arrange(region["diagram"], region_left, y)
                    region_width = changed_right - region_left
                    if node["structure_type"] == "sequence_structure":
                        region["studio_width"] = region_width
                    region_left += region_width
                    region_bottom = max(region_bottom, changed_bottom)
                size = bounds(x, y, region_left - x, max(180, region_bottom + 24 - y))
            else:
                dimension = (66, 30) if node["kind"] == "widget_value" else (88, 31) if "constant" in node["type"] else (48, 39)
                size = bounds(x, y, *dimension)
            node["layout"] = size
            width = max(width, size["width"])
            y += size["height"] + 35
            ceiling = max(ceiling, y + 10)
        x += width + 74
        done.update(group)
    return max(left + 180, x - 32), ceiling


def project(graph, source, source_sha256):
    projection = Projection(graph)
    projection.project_diagram(graph.root)
    require(projection.mapped_widgets == graph.widgets.keys() and projection.boundaries == graph.boundaries.keys(),
            "diagram_coverage", "Some decoded panel terminals or structure boundaries were not projected.", "BDHb")
    document_diagram = projection.diagrams[graph.root]
    arrange(document_diagram, 70, 50)
    if {member.kind for member in graph.nodes.values()} == {"sRN", "fBox"}:
        arrange_formula_tree(document_diagram)
    widgets, widget_mapping = [], []
    positions = {"control": 40, "indicator": 40}
    for uid, source_widget in graph.widgets.items():
        widget = declaration(uid, source_widget)
        widget["bounds"]["y"] = positions[source_widget.role]
        positions[source_widget.role] += widget["bounds"]["height"] + 45
        widget["props"]["data.default"] = json.dumps(widget, ensure_ascii=False)
        widgets.append(widget)
        initial = ({"source_widget": source_widget.panel_declaration} if source_widget.panel_declaration is not None
                   else {"initial_value": source_widget.value})
        widget_mapping.append({"id": widget["id"], "uid": uid, "class_id": widget["classId"], "source_bounds": source_widget.bounds,
                               "role": source_widget.role, "value_type": source_widget.dtype, **initial})
    document = {"format": "frog.document.draft", "draft_revision": 3, "language": "FROG", "title": source.stem,
                "metadata": {"name": source.stem, "description": f"LabVIEW structured dataflow. Source SHA-256 {source_sha256}."},
                "frontPanel": {"widgets": widgets}, "diagram": document_diagram,
                "storage": {"version": 1, "array_mode": "automatic"}}
    mapping = {"profile": "labview-structured-dataflow-v1", "source_sha256": source_sha256,
               "widgets": widget_mapping, "nodes": projection.source_nodes, "edges": projection.source_edges,
               "adaptations": projection.adaptations,
               "scope": "Editable local dataflow. Loaded shift register state is retained after a completed loop."}
    return document, mapping

