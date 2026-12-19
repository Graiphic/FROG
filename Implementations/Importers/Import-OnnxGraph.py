# SPDX-License-Identifier: Apache-2.0
"""Import supported, schema-checked ONNX operations into an editable Studio draft."""
import argparse
import copy
from dataclasses import dataclass
import hashlib
import importlib.util
import json
import math
import mmap
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.parse import quote

import onnx
from google.protobuf.message import DecodeError
from onnx import TensorProto, checker, helper, numpy_helper, shape_inference


MAX_MODEL_GIB = 10
MAX_MODEL_BYTES = MAX_MODEL_GIB * 1024**3


def _installed_module(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name+'.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


compact = _installed_module('onnx_tensors')
MAX_NODES = 128
MAX_STRUCTURE_DEPTH = 24
MAX_DECLARATIONS = 512
MAX_FLAT_NODES = 2048
MAX_FLAT_DECLARATIONS = 2048
MAX_PROJECTED_NODES = MAX_NODES * 4
MAX_PROJECTED_DECLARATIONS = MAX_DECLARATIONS * 3
MAX_NAME_LENGTH = 48
MAX_INTERNAL_NAME_LENGTH = 1024
STRUCTURE_TUNNEL_WALL_FRACTION = 0.60
WIDE_STRUCTURE_TUNNEL_PITCH = 24
# Keep this aligned with maximumWidgets in CanonicalExecutionIr.hpp.
MAX_FRONT_PANEL_WIDGETS = 1024
MAX_TENSOR_NODE_ARITY = 64
FRONT_PANEL_GROUPS = ("inputs", "outputs")
NUMERIC_BINARY = ("Add", "Sub", "Mul")
HISTORICAL_POINTWISE = {*NUMERIC_BINARY, "Div", "Pow"}
HISTORICAL_ACTIVATIONS = {"Relu", "LeakyRelu", "Sigmoid", "Tanh"}
HISTORICAL_UNARY_MATH = {"Abs", "Ceil", "Elu", "Exp", "Floor", "Log", "Neg", "PRelu", "Selu", "Softplus", "Softsign", "Sqrt"}
FEATURE_ARITHMETIC = {*NUMERIC_BINARY, "Sum"}
UNARY_TILES = {'Exp': ('frog.studio.math.exponential.exponential', ('x',)), 'Log': ('frog.studio.math.exponential.natural_logarithm', ('x',)), 'Tanh': ('frog.studio.math.hyperbolic.tanh', ('x',)), 'Sinh': ('frog.studio.math.hyperbolic.sinh', ('x',)), 'Cosh': ('frog.studio.math.hyperbolic.cosh', ('x',)), 'Asinh': ('frog.studio.math.hyperbolic.asinh', ('x',)), 'Acosh': ('frog.studio.math.hyperbolic.acosh', ('x',)), 'Atanh': ('frog.studio.math.hyperbolic.atanh', ('x',)), 'Sin': ('frog.studio.math.trigonometric.sin', ('x',)), 'Cos': ('frog.studio.math.trigonometric.cos', ('x',)), 'Tan': ('frog.studio.math.trigonometric.tan', ('x',)), 'Asin': ('frog.studio.math.trigonometric.asin', ('x',)), 'Acos': ('frog.studio.math.trigonometric.acos', ('x',)), 'Atan': ('frog.studio.math.trigonometric.atan', ('x',)), 'Sqrt': ('frog.math.sqrt', ('in',)), 'Neg': ('frog.core.neg', ('in',)), 'Abs': ('frog.core.abs', ('in',)), 'Sign': ('frog.math.sign', ('in',))}
NATIVE_ELEMENTWISE = {'Expm1': ('frog.core.tensor.expm1.v1', ('data',)), 'Log1p': ('frog.core.tensor.log1p.v1', ('data',)), 'Ceil': ('frog.core.tensor.ceil.v1', ('data',)), 'Floor': ('frog.core.tensor.floor.v1', ('data',)), 'Round': ('frog.core.tensor.round.v1', ('data',)), 'Neg': ('frog.core.tensor.neg.v1', ('data',)), 'Abs': ('frog.core.tensor.abs.v1', ('data',)), 'Sign': ('frog.core.tensor.sign.v1', ('data',)), 'Exp': ('frog.core.tensor.exp.v1', ('data',)), 'Log': ('frog.core.tensor.log.v1', ('data',)), 'Tanh': ('frog.core.tensor.tanh.v1', ('data',)), 'Sinh': ('frog.core.tensor.sinh.v1', ('data',)), 'Cosh': ('frog.core.tensor.cosh.v1', ('data',)), 'Asinh': ('frog.core.tensor.asinh.v1', ('data',)), 'Acosh': ('frog.core.tensor.acosh.v1', ('data',)), 'Atanh': ('frog.core.tensor.atanh.v1', ('data',)), 'Sin': ('frog.core.tensor.sin.v1', ('data',)), 'Cos': ('frog.core.tensor.cos.v1', ('data',)), 'Tan': ('frog.core.tensor.tan.v1', ('data',)), 'Asin': ('frog.core.tensor.asin.v1', ('data',)), 'Acos': ('frog.core.tensor.acos.v1', ('data',)), 'Atan': ('frog.core.tensor.atan.v1', ('data',)), 'Sqrt': ('frog.core.tensor.sqrt.v1', ('data',)), 'PRelu': ('frog.core.tensor.prelu.v1', ('data', 'slope')), 'Relu': ('frog.core.tensor.relu.v1', ('data',)), 'Elu': ('frog.core.tensor.elu.v1', ('data',)), 'ThresholdedRelu': ('frog.core.tensor.thresholdedrelu.v1', ('data',)), 'Sigmoid': ('frog.core.tensor.sigmoid.v1', ('data',)), 'Softplus': ('frog.core.tensor.softplus.v1', ('data',)), 'Softsign': ('frog.core.tensor.softsign.v1', ('data',)), 'LeakyRelu': ('frog.core.tensor.prelu.v1', ('data',))}
SEQUENCES = {
    "SequenceEmpty": ("empty", ()), "SequenceConstruct": ("construct", ("data",)),
    "SequenceAt": ("at", ("data","position")), "SequenceInsert": ("insert", ("data","item","position")),
    "SequenceErase": ("erase", ("data","position")), "SequenceLength": ("length", ("data",)),
    "SplitToSequence": ("split", ("data","sizes")), "ConcatFromSequence": ("concat", ("data",))
}
STRUCTURES = {"If": "frog.studio.structures.case_structure",
              "Loop": "frog.studio.structures.for_loop",
              "Scan": "frog.studio.structures.for_loop",
              "SequenceMap": "frog.studio.structures.for_loop"}

from onnx import TensorProto as T

MAP_OPERATIONS = {
    "CastMap": "collection.onnx.cast_map",
    "DictVectorizer": "collection.onnx.dict_vectorizer",
    "ZipMap": "collection.onnx.zip_map",
}
MAP_LEAF = {T.INT64: "i64", T.STRING: "string", T.FLOAT: "f32", T.DOUBLE: "f64"}
MAP_LIMIT = 4096


@dataclass(frozen=True)
class MapCarrier:
    key: int
    value: int
    sequence: bool = False

    @property
    def canonical(self):
        item = f"map<{MAP_LEAF[self.key]},{MAP_LEAF[self.value]}>"
        return f"array<{item}>" if self.sequence else item

    @property
    def proto(self):
        item = onnx.helper.make_map_type_proto(self.key, onnx.helper.make_tensor_type_proto(self.value, []))
        return onnx.helper.make_sequence_type_proto(item) if self.sequence else item


@dataclass(frozen=True)
class Parameter:
    port: str
    dtype: int
    shape: tuple
    values: tuple
    attribute: str = ""


@dataclass(frozen=True)
class MapOperation:
    catalog: str
    element: int
    shape: tuple | None
    carrier: MapCarrier | None
    parameters: tuple


def map_carrier(type_proto):
    sequence = type_proto.HasField("sequence_type")
    item = type_proto.sequence_type.elem_type if sequence else type_proto
    if not item.HasField("map_type"):
        return None
    mapping = item.map_type
    value = mapping.value_type
    if not value.HasField("tensor_type") or (value.tensor_type.HasField("shape") and value.tensor_type.shape.dim):
        raise ValueError("ONNX Map values must be scalar tensors")
    leaf = value.tensor_type.elem_type
    if mapping.key_type not in (T.INT64, T.STRING) or leaf not in MAP_LEAF:
        raise ValueError("unsupported ONNX Map key or value type")
    return MapCarrier(mapping.key_type, leaf, sequence)


def map_attributes(node, version):
    schema = onnx.defs.get_schema(node.op_type, version, "ai.onnx.ml")
    if schema.since_version != 1 or len(node.input) != 1 or len(node.output) != 1 or not node.input[0] or not node.output[0]:
        raise ValueError("unsupported ONNX Map version or arity")
    attributes = {attribute.name: attribute for attribute in node.attribute}
    if len(attributes) != len(node.attribute):
        raise ValueError("duplicate ONNX Map attribute")
    if any(name not in schema.attributes or value.type != schema.attributes[name].type
           for name, value in attributes.items()):
        raise ValueError("unknown or incorrectly typed ONNX Map attribute")
    return attributes


def key_parameters(attributes, int_name, string_name, port):
    present = [name for name in (int_name, string_name) if name in attributes]
    if len(present) != 1:
        raise ValueError("exactly one I64 or String key attribute is required")
    name = present[0]
    attribute = attributes[name]
    if name == int_name:
        dtype, values = T.INT64, tuple(attribute.ints)
    else:
        dtype, values = T.STRING, tuple(value.decode("utf-8") for value in attribute.strings)
    if len(values) > MAP_LIMIT or len(values) != len(set(values)):
        raise ValueError("too many or duplicate ONNX Map keys")
    return Parameter(port, dtype, (len(values),), values, name)


def vector_result(element, width, output_proto):
    declared = output_proto.tensor_type if output_proto is not None and output_proto.HasField("tensor_type") else None
    if output_proto is not None and declared is None:
        raise ValueError("ONNX Map conversion expects a tensor result")
    if declared is not None and declared.elem_type not in (T.UNDEFINED, element):
        raise ValueError("ONNX Map result element type differs from its parameters")
    if declared is None or not declared.HasField("shape"):
        return (width,)
    dimensions = tuple(dim.dim_value if dim.HasField("dim_value") else None for dim in declared.shape.dim)
    if len(dimensions) not in (1, 2) or (len(dimensions) == 2 and dimensions[0] not in (None, 1)):
        raise ValueError("ONNX Map conversion result must have shape [C] or [1,C]")
    if any(dim is not None and not 0 <= dim <= MAP_LIMIT for dim in dimensions):
        raise ValueError("declared Map tensor shape is out of bounds")
    if width is not None and dimensions[-1] not in (None, width):
        raise ValueError("declared Map tensor width does not match the operator parameters")
    return ((1,) if len(dimensions) == 2 else ()) + (width if width is not None else dimensions[-1],)


def map_operation(node, version, input_proto, output_proto=None):
    attributes = map_attributes(node, version)
    operation = node.op_type
    catalog = MAP_OPERATIONS[operation]
    data = map_carrier(input_proto)
    if operation == "ZipMap":
        if not input_proto.HasField("tensor_type") or input_proto.tensor_type.elem_type != T.FLOAT:
            raise ValueError("ZipMap requires an SGL tensor")
        dims = input_proto.tensor_type.shape.dim
        if len(dims) not in (1, 2):
            raise ValueError("ZipMap requires a known rank of 1 or 2")
        labels = key_parameters(attributes, "classlabels_int64s", "classlabels_strings", "class_labels")
        if dims[-1].HasField("dim_value") and dims[-1].dim_value != len(labels.values):
            raise ValueError("ZipMap class label count differs from the tensor width")
        result = MapCarrier(labels.dtype, T.FLOAT, True)
        if output_proto is not None and map_carrier(output_proto) != result:
            raise ValueError("ZipMap output must be a sequence of Maps matching the label type")
        return MapOperation(catalog, T.FLOAT, None, result, (labels,))
    if data is None or data.sequence:
        raise ValueError(f"{operation} requires a Map input")
    if operation == "CastMap":
        packing = attributes["map_form"].s if "map_form" in attributes else b"DENSE"
        target = attributes["cast_to"].s if "cast_to" in attributes else b"TO_FLOAT"
        element = {b"TO_FLOAT": T.FLOAT, b"TO_INT64": T.INT64, b"TO_STRING": T.STRING}.get(target)
        if data.key != T.INT64 or data.value not in (T.FLOAT, T.STRING) or packing not in (b"DENSE", b"SPARSE") or element is None:
            raise ValueError("unsupported CastMap input type, packing mode or result type")
        width = None
        if packing == b"SPARSE":
            width = attributes["max_map"].i if "max_map" in attributes else 1
            if not 0 <= width <= MAP_LIMIT:
                raise ValueError("CastMap max_map is outside the native tensor budget")
        parameters = (Parameter("sparse_width", T.INT64, (), (-1 if width is None else width,), "map_form"),)
    else:
        keys = key_parameters(attributes, "int64_vocabulary", "string_vocabulary", "vocabulary")
        values = {T.INT64: (T.DOUBLE, T.FLOAT, T.STRING), T.STRING: (T.DOUBLE, T.FLOAT, T.INT64)}
        if data.key != keys.dtype or data.value not in values[keys.dtype]:
            raise ValueError("DictVectorizer vocabulary or value type does not match its Map")
        element, width = data.value, len(keys.values)
        parameters = (keys,)
    shape = vector_result(element, width, output_proto)
    prototype_shape = (0,) if len(shape) == 1 else (1, 0)
    prototype = Parameter("prototype", element, prototype_shape, (), "cast_to" if operation == "CastMap" else "")
    return MapOperation(catalog, element, shape, None, (prototype, *parameters))



def declared_map(value, where):
    try:
        return map_carrier(value.type)
    except ValueError as error:
        raise ImportRefusal("type_unavailable", where, str(error)) from error


def graph_declarations(graph):
    shapes = {value.name: value.type for group in (graph.input, graph.output, graph.value_info) for value in group}
    shapes.update({item.name: onnx.helper.make_tensor_type_proto(item.data_type, item.dims) for item in graph.initializer})
    return shapes


def native_map_operation(node, version, typed, where):
    try:
        return map_operation(node, version, typed[node.input[0]], typed.get(node.output[0]))
    except (ValueError, KeyError, UnicodeError) as error:
        raise ImportRefusal("map_signature", where, str(error)) from error


def native_map_widget(prototypes, role, carrier, ident):
    def type_schema(leaf):
        return dict(canonical=leaf, children=[], choice_kind="none", choices=[], field_names=[])

    key, value = MAP_LEAF[carrier.key], MAP_LEAF[carrier.value]
    map_type = f"map<{key},{value}>"
    state = {"profile": "frog.studio.collection@1", "comparison_policy": "frog.studio.collection.order@1",
             "kind": "map", "key_type": type_schema(key), "value_type": type_schema(value), "data": {"entries": []}}
    item = {"classId": "frog.studio.widgets.collection", "valueType": map_type,
            "id": ident if not carrier.sequence else ident + ".element", "role": role, "label": "",
            "bounds": bounds(0, 0, 194, 64),
            "props": {"collection.state": state, "label.visible": False}}
    if not carrier.sequence:
        return item, carrier.canonical
    array = copy.deepcopy(prototypes["boolean_array"])
    array.update(classId="frog.widgets.array_" + role, valueType=carrier.canonical, bounds=bounds(0, 0, 220, 100))
    array["props"].update({"dimensions.rank": 1, "dimensions.shape": [0], "dimensions.allow_resize": True,
                           "element.template": item, "element.class_id": item["classId"],
                           "element.value_type": map_type, "element.role": role,
                           "element.cell_width": 194, "element.cell_height": 64, "elements": []})
    return array, carrier.canonical


def sequence_descriptor(value):
    return value.type.sequence_type.elem_type.tensor_type if value.type.HasField("sequence_type") and value.type.sequence_type.elem_type.HasField("tensor_type") else None

def optional_values(model):
    return {value.name: value.type.optional_type.elem_type
            for group in (model.graph.input, model.graph.output, model.graph.value_info)
            for value in group if value.type.HasField("optional_type")}

def unwrapped_value(value):
    if not value.type.HasField("optional_type"):
        return value
    return onnx.helper.make_value_info(value.name, value.type.optional_type.elem_type)

def optional_carrier(payload):
    return f'cluster<"element1":bool,"element2":{payload}>'

def sequence_carrier(leaf):
    return f'array<cluster<"shape":array<u32>,"data":array<{leaf}>>>'

def _graph_regions(graph):
    pending = [graph]
    while pending:
        region = pending.pop()
        yield region
        for node in region.node:
            for attr in node.attribute:
                if attr.type == onnx.AttributeProto.GRAPH:
                    pending.append(attr.g)
                elif attr.type == onnx.AttributeProto.GRAPHS:
                    pending.extend(attr.graphs)


def _unused_compact_inputs(graph):
    # Function expansion may leave an input that supplied only a type. Preserve
    # its fixed-shape panel terminal even when no primitive consumes its value.
    used = set()
    for region in _graph_regions(graph):
        used.update(value.name for value in region.output)
        for node in region.node:
            used.update(node.input)
    result = set()
    for value in graph.input:
        if value.name in used or not value.type.HasField("tensor_type"):
            continue
        tensor = value.type.tensor_type
        if (tensor.elem_type in COMPACT_CAST_TYPES and tensor.HasField("shape")
                and all(d.HasField("dim_value") for d in tensor.shape.dim)):
            result.add(value.name)
    return result


def sequence_results(graph):
    dynamic_views = {v for n in graph.node if not n.domain and n.op_type in ("Concat", "Squeeze", "Split", "Unsqueeze", "Reshape", "Transpose", *POOL_OPS)
                     for v in (*n.input, *n.output) if v}
    dynamic_arithmetic = {v for n in graph.node if not n.domain and n.op_type in FEATURE_ARITHMETIC | {"BatchNormalization", "Pad"}
                          for v in (*n.input, *n.output) if v}
    dynamic_matrices = {v for n in graph.node if not n.domain and n.op_type in MATRIX_PRODUCTS | DYNAMIC_POINTWISE
                        for v in (*n.input, *n.output) if v}
    return (_unused_compact_inputs(graph) | dynamic_views | dynamic_arithmetic | dynamic_matrices | convolution_shapes(graph) | {v for n in graph.node if n.op_type in (*TEXT_OPS,"ImageDecoder",*CAST_OPS,*REARRANGE_OPERATORS,*SLICE_FAMILY,*TENSOR_CREATION,*PREDICATES,*AXIS_INDEX,*COMPOSED_FUNCTIONS,*NORMALIZATION_ACTIVATIONS,*LOSS_OPS,*INDEXED_OPS,*QUANTIZATION_OPS,*GEOMETRY_OPS,*SELECTION_OPS,*SPECTRAL_OPS,*RESAMPLING_OPS,*LP_POOL_OPS,"Attention") for v in [*n.input,*n.output] if v} | {n.output[0] for n in graph.node if n.op_type in ("SequenceAt","ConcatFromSequence") and n.output}
            | {v for n in graph.node if n.op_type in SEQUENCES for v in n.input if v}
            | {v for n in graph.node if n.domain == ML_DOMAIN and n.op_type in RUNTIME_SHAPED_ML
               for v in (*n.input, *n.output) if v}
            | {v for n in graph.node if n.op_type in ("Optional", "OptionalGetElement", "OptionalHasElement")
               for v in (*n.input, *n.output) if v})


def convolution_shapes(graph):
    operands, results = set(), set()
    for node in graph.node:
        if node.domain or not node.input or not node.output:
            continue
        if node.op_type == "Conv":
            operands.update(value for value in node.input if value)
            results.add(node.output[0])
        elif node.op_type == "Relu" and node.input[0] in results:
            results.add(node.output[0])
    return operands | results


def _wired_axis_view(node):
    return (not node.domain and node.op_type in ("Squeeze", "Unsqueeze")
            and len(node.input) == 2 and all(node.input) and len(node.output) == 1)


def refine_tensor_ranks(graph, version):
    values = graph_declarations(graph)

    def dimensions(name):
        value = values.get(name)
        if value is not None and value.HasField("tensor_type") and value.tensor_type.HasField("shape"):
            return value.tensor_type.shape.dim
        return None

    def extents(dims):
        return tuple(d.dim_value if d.HasField("dim_value") else None for d in dims)

    def set_extents(tensor, shape):
        tensor.shape.SetInParent()
        for value in shape:
            axis = tensor.shape.dim.add()
            if value is not None:
                axis.dim_value = value

    for index, node in enumerate(graph.node):
        if node.domain or not node.input or not node.output:
            continue
        if node.op_type == "Reshape" and len(node.input) == 1:
            src, dst = node.input[0], node.output[0]
            source_type = values.get(src)
            source_dims = dimensions(src)
            attrs = view_attributes(node)
            if source_dims is not None and None not in extents(source_dims) and "shape" in attrs:
                fixed = historical_reshape_dimensions(extents(source_dims), attrs["shape"], f"/graph/node/{index}")
                leaf = source_type.tensor_type.elem_type
                declared = values.get(dst)
                if declared is None:
                    value = graph.value_info.add()
                    value.name = dst
                    declared = values[dst] = value.type
                if declared.WhichOneof("value") not in (None, "tensor_type"):
                    continue
                if not declared.tensor_type.elem_type:
                    declared.tensor_type.elem_type = leaf
                if not declared.tensor_type.HasField("shape"):
                    set_extents(declared.tensor_type, fixed)
        if node.output[0] not in values:
            continue
        output_type = values[node.output[0]]
        if not output_type.HasField("tensor_type"):
            continue
        output = output_type.tensor_type
        if node.op_type in ("Conv", "ConvTranspose") and len(node.input) >= 2:
            data_dims, weight_dims = map(dimensions, node.input[:2])
            if (not output.HasField("shape") and data_dims is not None and weight_dims is not None
                    and len(data_dims) >= 3 and len(data_dims) == len(weight_dims)):
                output.shape.dim.add().CopyFrom(data_dims[0])
                if node.op_type == "Conv":
                    output.shape.dim.add().CopyFrom(weight_dims[0])
                else:
                    features = output.shape.dim.add()
                    if weight_dims[1].HasField("dim_value"):
                        channels = weight_dims[1].dim_value * view_attributes(node).get("group", 1)
                        if 0 < channels <= 0xffffffff:
                            features.dim_value = channels
                output.shape.dim.extend(onnx.TensorShapeProto.Dimension() for _ in data_dims[2:])
        elif node.op_type in POOL_OPS:
            dims = dimensions(node.input[0])
            if dims is not None and len(dims) >= 3:
                for name in filter(None, node.output):
                    result = values.get(name)
                    if (result is not None and result.HasField("tensor_type")
                            and not result.tensor_type.HasField("shape")):
                        target = result.tensor_type.shape
                        target.dim.extend(dims[:2])
                        target.dim.extend(onnx.TensorShapeProto.Dimension() for _ in dims[2:])
        elif node.op_type == "Reshape" and len(node.input) == 2:
            dims = dimensions(node.input[1])
            if (not output.HasField("shape") and dims is not None and len(dims) == 1
                    and dims[0].HasField("dim_value") and 0 <= dims[0].dim_value <= 16):
                output.shape.SetInParent()
                output.shape.dim.extend(onnx.TensorShapeProto.Dimension() for _ in range(dims[0].dim_value))
        elif node.op_type == "Expand" and len(node.input) == 2 and not output.HasField("shape"):
            data, shape = map(dimensions, node.input)
            if data is not None and shape is not None and len(shape) == 1 and shape[0].HasField("dim_value"):
                count = shape[0].dim_value
                if 0 <= count <= 16:
                    set_extents(output, (None,) * max(len(data), count))
        elif node.op_type in REDUCTIONS and not output.HasField("shape"):
            dims = dimensions(node.input[0])
            if dims is not None and view_attributes(node).get("keepdims", 1):
                set_extents(output, (None,) * len(dims))
        elif _wired_axis_view(node) and not output.HasField("shape"):
            data_dims, axes_dims = map(dimensions, node.input)
            if (data_dims is None or axes_dims is None or len(axes_dims) != 1
                    or values[node.input[1]].tensor_type.elem_type != TensorProto.INT64
                    or not axes_dims[0].HasField("dim_value")):
                continue
            data_shape = extents(data_dims)
            count = axes_dims[0].dim_value
            if not 0 <= count <= 16:
                continue
            # The length determines the rank; the values on the wire determine the positions.
            if count == 0:
                shape = data_shape
            elif node.op_type == "Squeeze":
                nonsingletons = tuple(extent for extent in data_shape if extent not in (None, 1))
                removable = len(data_shape) - len(nonsingletons)
                if count > removable:
                    continue
                shape = nonsingletons if count == removable else (None,) * (len(data_shape) - count)
            else:
                rank = len(data_shape) + count
                if rank > 16:
                    continue
                shape = (1 if all(extent == 1 for extent in data_shape) else None,) * rank
            set_extents(output, shape)
        elif node.op_type == "Gemm" and len(node.input) >= 2 and not output.HasField("shape"):
            left, right = map(dimensions, node.input[:2])
            if (left is not None and right is not None and len(right) == 2
                    and (len(left) == 2 or (version is not None and version >= 29 and len(left) >= 1))):
                attrs = view_attributes(node)
                output.shape.dim.extend(gemm_left_shape(left, attrs)[:-1])
                output.shape.dim.add().CopyFrom(right[int(not attrs.get("transB", 0))])
        elif node.op_type == "Transpose" and not output.HasField("shape"):
            dims = dimensions(node.input[0])
            if dims is not None:
                perm = view_attributes(node).get("perm", list(reversed(range(len(dims)))))
                if sorted(perm) == list(range(len(dims))):
                    output.shape.SetInParent()
                    output.shape.dim.extend(dims[i] for i in perm)
        elif node.op_type in FEATURE_ARITHMETIC | {"Concat"} and not output.HasField("shape"):
            inputs = [dimensions(name) for name in node.input]
            if any(dims is None for dims in inputs):
                continue
            shapes = [extents(dims) for dims in inputs]
            if node.op_type == "Concat":
                rank = len(shapes[0])
                axis = view_attributes(node).get("axis", 1)
                if not -rank <= axis < rank or any(len(shape) != rank for shape in shapes):
                    continue
                try:
                    shape = known_concat_extents(shapes, axis % rank, "")
                except ImportRefusal:
                    continue
            else:
                try:
                    shape = math_broadcast(shapes, "", runtime_extents=True)
                except ImportRefusal:
                    continue
            set_extents(output, shape)
        elif node.op_type in ("BatchNormalization", "GroupNormalization", "LayerNormalization", "RMSNormalization", "Identity", "BitCast"):
            dims = dimensions(node.input[0])
            if dims is not None:
                if not output.HasField("shape"):
                    output.shape.SetInParent()
                    output.shape.dim.extend(dims)
                if node.op_type == "LayerNormalization":
                    axis = next((a.i for a in node.attribute if a.name == "axis"), -1)
                    if -len(dims) <= axis < len(dims):
                        axis %= len(dims)
                        shape = extents(dims[:axis]) + (1,) * (len(dims) - axis)
                        for name in filter(None, node.output[1:]):
                            target = values.get(name)
                            if (target is not None and target.HasField("tensor_type")
                                    and not target.tensor_type.HasField("shape")):
                                set_extents(target.tensor_type, shape)
        elif node.op_type in DYNAMIC_POINTWISE | {"Dropout"}:
            dims = dimensions(node.input[0])
            if dims is not None:
                for name in filter(None, node.output):
                    target = values.get(name)
                    if (target is not None and target.HasField("tensor_type")
                            and not target.tensor_type.HasField("shape")):
                        target.tensor_type.shape.SetInParent()
                        target.tensor_type.shape.dim.extend(dims)

LARGE_TENSOR_FLOW_OPERATORS = frozenset({
    "Softplus", "Tanh", "Mul", "Div", "Neg",
    "Unsqueeze", "Squeeze", "Reshape", "Transpose", "Identity", "Shape",
    "Gather", "GatherElements", "Slice", "ReduceSum", "LogSoftmax",
    "NegativeLogLikelihoodLoss", "SoftmaxCrossEntropyLoss",
})
LARGE_MAXPOOL_1D_CELLS = 220_000
LARGE_WINDOW_FLOAT_CELLS = 1_048_576
LARGE_FEATURE_MAP_FLOAT_CELLS = 4_194_304
FEATURE_MAP_PRODUCERS = {"Conv", "Relu", "LRN", "BatchNormalization", "MaxPool", "AveragePool", "Concat"} | FEATURE_ARITHMETIC
FEATURE_MAP_DATA_CONSUMERS = FEATURE_MAP_PRODUCERS | {"Flatten", "Reshape", "Transpose", "GlobalAveragePool"}


def geometry_outputs(graph):
    large = ({v for n in graph.node if n.op_type in (*COMPOSED_FUNCTIONS,*NORMALIZATION_ACTIVATIONS,*LOSS_OPS,*INDEXED_OPS,*QUANTIZATION_OPS,*GEOMETRY_OPS,*SELECTION_OPS,*SPECTRAL_OPS,*RESAMPLING_OPS,"Attention") for v in [*n.input,*n.output] if v}
            | {v for n in graph.node if n.op_type in REARRANGE_OPERATORS for v in n.output}
            | {v for n in graph.node if n.op_type=="InstanceNormalization" for v in [n.input[0],*n.output] if v})
    limits = dict.fromkeys(large, 65536)
    compatible, other = set(), set()
    for node in graph.node:
        # Use the larger numeric budget only across operations qualified for
        # it. Mixed-consumer wires keep the existing policy.
        family = compatible if not node.domain and node.op_type in LARGE_TENSOR_FLOW_OPERATORS else other
        family.update(value for value in (*node.input, *node.output) if value)
    for value in compatible - other:
        limits.setdefault(value, 65536)
    for n in graph.node:
        if n.op_type == "ImageDecoder":
            limits.update({v: 65536 for v in [*n.input, *n.output] if v})
    for n in graph.node:
        if not n.domain and n.op_type in POOL_OPS:
            limits.update({v: 131072 for v in [*n.input, *n.output] if v})
    consumers = {}
    conv_outputs = set()
    for node in graph.node:
        for index, name in enumerate(node.input):
            if name:
                consumers.setdefault(name, []).append((node.domain, node.op_type, index))
        if not node.domain and node.op_type == "Conv" and node.output:
            conv_outputs.add(node.output[0])

    input_profiles = {
        ("MaxPool", 3): LARGE_MAXPOOL_1D_CELLS,
        ("MaxPool", 4): LARGE_WINDOW_FLOAT_CELLS,
        ("Conv", 4): LARGE_WINDOW_FLOAT_CELLS,
    }
    # The dense widget codec and packed Conv output cover these boundary tensors.
    # A different consumer or rank must qualify its own expanded budget.
    for value in graph.input:
        tensor = value.type.tensor_type
        uses = consumers.get(value.name, ())
        if tensor.elem_type != TensorProto.FLOAT or not uses:
            continue
        profiles = [input_profiles.get((op, len(tensor.shape.dim)), 0) if not domain and index == 0 else 0
                    for domain, op, index in uses]
        capacity = min(profiles)
        if capacity:
            limits[value.name] = max(limits.get(value.name, 0), capacity)
    for value in graph.output:
        tensor = value.type.tensor_type
        if (value.name in conv_outputs and not consumers.get(value.name)
                and tensor.elem_type == TensorProto.FLOAT and len(tensor.shape.dim) == 4):
            limits[value.name] = max(limits.get(value.name, 0), LARGE_WINDOW_FLOAT_CELLS)
    # These are internal wires. The boundary widgets and external tensors
    # retain their existing editable and serialization budgets.
    boundary = {v.name for v in (*graph.input, *graph.output)}
    declarations = {v.name: v.type.tensor_type for v in graph.value_info}
    for node in graph.node:
        if node.domain or node.op_type not in FEATURE_MAP_PRODUCERS or not node.output:
            continue
        name = node.output[0]
        tensor = declarations.get(name)
        uses = consumers.get(name)
        if (name not in boundary and tensor is not None and uses and tensor.elem_type == TensorProto.FLOAT
                and len(tensor.shape.dim) == 4
                and all(not domain and op in FEATURE_MAP_DATA_CONSUMERS
                        and (index == 0 or op in FEATURE_ARITHMETIC | {"Concat"})
                        for domain, op, index in uses)):
            limits[name] = max(limits.get(name, 0), LARGE_FEATURE_MAP_FLOAT_CELLS)
    return limits


def value_shape(v, location, dynamic, large_numeric=None):
    limits = large_numeric or {}
    if declared_map(v, location) is not None:
        require(v.name in dynamic, "type_unavailable", location, "Only native ONNX Map operators may consume Maps in this profile.")
        return None
    if v.type.HasField("optional_type"):
        v = unwrapped_value(v)
        dynamic = dynamic | {v.name}
    element=sequence_descriptor(v)
    if element is not None:
        require(element.elem_type in TENSOR_TYPES,
                "type_unavailable",location,"Unsupported sequence element type.")
        return None
    if v.name in dynamic and v.type.HasField("tensor_type"):
        t=v.type.tensor_type
        require(t.elem_type in TENSOR_TYPES and t.HasField("shape"),"type_unavailable",location,"A sequence result tensor requires a known rank and element type.")
        dims=tuple(d.dim_value if d.HasField("dim_value") else None for d in t.shape.dim)
        limit=limits.get(v.name,4096) if t.elem_type in DRAWABLE_NUMERIC else 4096
        require(len(dims)<=16 and all(0<=d<=limit for d in dims if d is not None) and math.prod(d for d in dims if d is not None)<=limit,"shape_unavailable",location,"The declared sequence result exceeds the tensor profile.")
        return dims
    drawable = v.type.HasField("tensor_type") and v.type.tensor_type.elem_type in DRAWABLE_NUMERIC
    return shape(v,location,limit=limits.get(v.name,4096) if drawable else 4096)

def sequence_ports(node,schema,where):
    supplied=list(node.input)
    while supplied and not supplied[-1]:supplied.pop()
    require(schema.min_input<=len(supplied)<=min(schema.max_input,MAX_TENSOR_NODE_ARITY) and all(supplied) and len(node.output)==1 and node.output[0],"operator_schema",where,"Invalid sequence arity.")
    attrs={a.name:a for a in node.attribute}
    require(len(attrs)==len(node.attribute) and all(k in schema.attributes and a.type==onnx.AttributeProto.INT for k,a in attrs.items()) and all(k in attrs for k,v in schema.attributes.items() if v.required),"attribute_unavailable",where,"Invalid sequence attributes.")
    require(all(attrs[k].i in (0,1) for k in ("keepdims","new_axis") if k in attrs),"attribute_unavailable",where,"Expected a binary sequence flag.")

def check_sequence(node, shapes,types,where):
    args=[v for v in node.input if v];dst=node.output[0];op=node.op_type
    require(all(v in types and v in shapes for v in [*args,dst]),"type_unavailable",where,"Sequence wire type or result rank is unresolved.")
    is_seq=lambda k:shapes[k] is None
    if op in ("SequenceConstruct","SplitToSequence"):
        require(all(not is_seq(k) for k in args),"type_unavailable",where,"Expected tensor arguments.")
    elif op!="SequenceEmpty":
        require(is_seq(args[0]) and all(not is_seq(k) for k in args[1:]),"type_unavailable",where,"Expected an input tensor sequence.")
    leaf=types[args[0]] if args else next((a.i for a in node.attribute if a.name=="dtype"),TensorProto.FLOAT)
    require(types[dst]==(TensorProto.INT64 if op=="SequenceLength" else leaf) and is_seq(dst)==(op not in ("SequenceLength","SequenceAt","ConcatFromSequence")),"type_unavailable",where,"Inconsistent sequence result.")
    if op=="SequenceConstruct":require(all(types[v]==leaf for v in args),"type_unavailable",where,"All sequence tensors must have the same element type.")
    if op=="SequenceInsert":require(types[args[1]]==leaf,"type_unavailable",where,"Inserted tensor differs from the sequence element type.")
    position=2 if op=="SequenceInsert" else 1 if op in ("SequenceAt","SequenceErase","SplitToSequence") else len(args)
    if position<len(args):
        arg=args[position]
        dims = shapes[arg]
        # The official SequenceInsert position witness supplies an I64[1].
        # Keep the source terminal's rank and adapt it to the native scalar.
        valid_shape = len(dims) <= 1 if op == "SplitToSequence" else dims == () or (
            op == "SequenceInsert" and dims == (1,))
        require(types[arg] in (TensorProto.INT32, TensorProto.INT64) and valid_shape,
                "type_unavailable", where, "Expected a signed position or split sizes.")

TEXT_OPS = {"StringNormalizer":("string-normalize",("data",)), "StringConcat":("string-concat",("data","other")),
            "StringSplit":("string-split",("data",)),
            "RegexFullMatch":("regex-full-match",("data",))}
def utf8_text(value):
    return value.decode("utf8") if isinstance(value,bytes) else str(value)

def text_ports(node,schema,location):
    required_outputs=2 if node.op_type=="StringSplit" else 1
    require(len(node.input)==len(TEXT_OPS[node.op_type][1]) and all(node.input) and
            len(node.output)==required_outputs and all(node.output),"operator_schema",location,"Incorrect number of string inputs or outputs.")
    attributes={a.name:a for a in node.attribute}
    require(len(attributes)==len(node.attribute) and all(k in schema.attributes and a.type==schema.attributes[k].type
            for k,a in attributes.items()),"attribute_unavailable",location,"Invalid text attribute.")
    if node.op_type == "RegexFullMatch":
        require("pattern" in attributes, "attribute_unavailable", location, "RegexFullMatch requires an RE2 pattern.")
    for name in ("action","case_change_action","locale","delimiter","pattern"):
        if name in attributes:utf8_text(attributes[name].s)
    if "case_change_action" in attributes:
        require(attributes["case_change_action"].s in (b"NONE",b"UPPER",b"LOWER"),"attribute_unavailable",location,"Unknown case conversion.")
    if "is_case_sensitive" in attributes:
        require(attributes["is_case_sensitive"].i in (0,1),"attribute_unavailable",location,"Expected a Boolean case comparison option.")
    if "maxsplit" in attributes:
        require(attributes["maxsplit"].i>=-1,"attribute_unavailable",location,"Invalid split limit.")

def check_text(node,shapes,types,location):
    require(all(v in types and v in shapes and shapes[v] is not None for v in [*node.input,*node.output]),"shape_unavailable",location,"Expected known tensor ranks.")
    x=shapes[node.input[0]];y=shapes[node.output[0]]
    if node.op_type == "RegexFullMatch":
        require(types[node.input[0]] == TensorProto.STRING and types[node.output[0]] == TensorProto.BOOL,
                "type_unavailable",location,"RegexFullMatch requires UTF-8 strings and produces Booleans.")
        require(len(y) == len(x) and all(a == b or a is None or b is None for a,b in zip(x,y)),
                "shape_unavailable",location,"RegexFullMatch preserves the input shape.")
        return
    require(all(types[v]==TensorProto.STRING for v in node.input) and types[node.output[0]]==TensorProto.STRING,
            "type_unavailable",location,"Expected UTF-8 string tensors.")
    def same(a,b):return len(a)==len(b) and all(x==z or x is None or z is None for x,z in zip(a,b))
    if node.op_type=="StringNormalizer":
        require(len(x) in (1,2) and (len(x)==1 or x[0] in (1,None)) and len(y)==len(x) and same(x[:-1],y[:-1]),
                "shape_unavailable",location,"String normalization needs a vector or a single-row matrix.")
    elif node.op_type=="StringSplit":
        counts=node.output[1]
        require(types[counts]==TensorProto.INT64 and same(x,shapes[counts]) and len(y)==len(x)+1 and same(x,y[:-1]),
                "shape_unavailable",location,"Split must add one string dimension and retain rank for the counts.")
    else:
        z=shapes[node.input[1]];rank=max(len(x),len(z))
        a=(1,)*(rank-len(x))+x;b=(1,)*(rank-len(z))+z
        require(all(p in (1,None) or v in (1,None) or p==v for p,v in zip(a,b)),"broadcast_unavailable",location,"Incompatible string dimensions.")
        expected=tuple(v if p==1 else p if v==1 or v==p else None for p,v in zip(a,b))
        require(same(expected,y),"shape_unavailable",location,"Unexpected string broadcast shape.")

def text_widget(prototypes,role,shape,ident,default):
    import numpy as np
    item=copy.deepcopy(prototypes["string_"+role])
    item["props"].pop("data.default",None)
    item["props"]["text.value"]=utf8_text(default) if default is not None and not shape else ""
    if not shape:return item,"string"
    rank=len(shape)
    result=copy.deepcopy(prototypes["boolean_array"]);result["classId"]="frog.widgets.array_"+role
    result["valueType"]=f"frog.array<string,rank={rank}>";item.update(id=ident+".element",label="")
    item["props"]["label.visible"]=False;item["bounds"].update(x=0,y=0)
    props=result["props"];props.update({"dimensions.rank":rank,"dimensions.shape":list(shape),"dimensions.allow_resize":False,
        "element.role":role,"element.class_id":item["classId"],"element.value_type":"string","element.template":item,
        "elements":[],"viewport.first_indices":[0]*rank,"viewport.visible_counts":[1]*rank})
    if default is not None:
        props["elements"]=[{"indices":list(k),"kind":"string","value":utf8_text(v)} for k,v in np.ndenumerate(np.asarray(default,dtype=object).reshape(shape))]
    return result, f"array<string,rank={rank}>" if rank>1 else "array:string"


def image_decoder_ports(node, schema, location):
    require(len(node.input) == len(node.output) == 1 and node.input[0] and node.output[0],
            "operator_schema", location, "ImageDecoder requires one stream and one image.")
    require(len(node.attribute) <= 1 and all(
        attr.name == "pixel_format" and attr.type == schema.attributes["pixel_format"].type
        and attr.s in (b"RGB", b"BGR", b"Grayscale") for attr in node.attribute
    ), "attribute_unavailable", location, "ImageDecoder pixel_format must be RGB, BGR or Grayscale.")


def check_image_decoder(node, shapes, types, location):
    encoded, image = node.input[0], node.output[0]
    require(types.get(encoded) == types.get(image) == TensorProto.UINT8,
            "type_unavailable", location, "ImageDecoder requires U8 stream and image.")
    source, result = shapes.get(encoded), shapes.get(image)
    channels = 1 if any(attr.s == b"Grayscale" for attr in node.attribute) else 3
    require(source is not None and len(source) == 1 and result is not None
            and len(result) == 3 and result[2] in (None, channels),
            "shape_unavailable", location, "ImageDecoder requires a U8 vector and an HWC result.")


CAST_OPS={"Cast":("cast",("data",)), "CastLike":("cast-like",("data","like"))}
REARRANGE_OPERATORS={
    "Tile":("tile",("data","repeats")),
    "SpaceToDepth":("space-to-depth",("data",)),
    "DepthToSpace":("depth-to-space",("data",)),
    "ConvTranspose":("conv-transpose",("data","weights","bias")),
}

def geometry_ports(node,schema,where):
    op=node.op_type
    n=len(node.input)
    require((n in (2,3) and all(node.input[:2]) if op=="ConvTranspose" else n==len(schema.inputs) and all(node.input))
        and len(node.output)==1 and node.output[0],"operator_schema",where,"Unexpected geometric operator connections.")
    attrs={a.name:a for a in node.attribute}
    require(len(attrs)==len(node.attribute) and all(k in schema.attributes and v.type==int(schema.attributes[k].type) for k,v in attrs.items())
        and all(k in attrs for k,v in schema.attributes.items() if v.required),"attribute_unavailable",where,"Unexpected or missing geometry attribute.")

def validate_geometry(node,shapes,types,version,where):
    op=node.op_type; x=node.input[0]; y=node.output[0]
    names=[v for v in [*node.input,y] if v]
    spatial_blocks = op in ("SpaceToDepth", "DepthToSpace")
    require(all(v in types and shapes.get(v) is not None for v in names),
            "shape_unavailable", where, "Known tensor ranks are required for this operation.")
    data,output=shapes[x],shapes[y]
    transport = types[x] in COMPLEX_TYPES and (op == "Tile" or spatial_blocks)
    require(types[x] == types[y] and (types[x] in CAST_TYPES or transport),
            "type_unavailable", where, "The result must preserve the data element type.")
    require(len(data)==len(output)<=16,"shape_unavailable",where,"The operation preserves tensor rank.")
    if op=="Tile":
        if version < 6:
            # Tile-1 registers all three inputs with the same floating-point
            # type. Tile-6 instead takes a single vector of I64 repeat counts.
            require(all(types[v] == types[x] for v in node.input[1:]),
                    "type_unavailable", where, "Tile-1 parameters must match the data element type.")
            require(bool(data) and all(shapes[v] in ((), (1,)) for v in node.input[1:]),
                    "shape_unavailable", where, "Tile-1 expects a tensor axis and scalar or singleton parameters.")
        else:
            repeats = node.input[1]
            require(types[repeats] == TensorProto.INT64 and shapes[repeats] in ((len(data),), (None,)),
                    "shape_unavailable",where,"Expected one I64 repeat per data dimension.")
        return
    a={v.name:onnx.helper.get_attribute_value(v) for v in node.attribute}
    if spatial_blocks:
        size = a["blocksize"]
        require(len(data)==4 and 0<size<=0xffffffff and a.get("mode",b"DCR") in (b"DCR",b"CRD"),
                "geometry_attribute",where,"Expected a rank-four tensor, a positive block size and DCR or CRD mode.")
        n, c, h, w = data
        area = size * size
        if op == "DepthToSpace":
            valid = c is None or c % area == 0
            expected = (n, None if c is None else c // area, None if h is None else h * size,
                        None if w is None else w * size)
        else:
            valid = all(axis is None or axis % size == 0 for axis in (h, w))
            expected = (n, None if c is None else c * area, None if h is None else h // size,
                        None if w is None else w // size)
        require(valid and all(actual is None or wanted is None or actual == wanted
                              for actual, wanted in zip(output, expected, strict=True)),
                "shape_unavailable",where,"Block size and output dimensions do not agree.")
        return
    weights = shapes[node.input[1]]
    axes = len(data) - 2
    group = a.get("group", 1)
    require(1 <= axes <= 14 and len(weights) == len(data) and 0 < group <= 0xffffffff,
            "convolution_group", where, "Expected matching tensor ranks and a positive group count.")
    channels, per_group = data[1], weights[1]
    require((channels is None or weights[0] is None or channels == weights[0])
            and all(value is None or value > 0 and value % group == 0 for value in (channels, weights[0]))
            and (per_group is None or 0 < per_group <= 0xffffffff // group),
            "convolution_group", where, "Weights must have C input channels and M/group output channels.")
    leaf = types[x]
    require(leaf in {TensorProto.FLOAT, TensorProto.DOUBLE} | COMPACT_FLOAT_TYPES
            and all(types[v] == leaf for v in names),
            "type_unavailable", where, "Expected matching floating-point convolution operands.")
    require_compact_schema_type(onnx.defs.get_schema(op, version), 0, leaf, where)
    features = None if per_group is None else group * per_group
    if len(node.input)>2 and node.input[2]:
        bias = shapes[node.input[2]]
        require(len(bias) == 1 and (bias[0] is None or features is None or bias[0] == features),
                "convolution_bias", where, "Expected one bias per output channel.")

    kernel = a.get("kernel_shape", list(weights[2:]))
    stride = a.get("strides", [1] * axes)
    dilation = a.get("dilations", [1] * axes)
    extra = a.get("output_padding", [0] * axes)
    pads = a.get("pads", [0] * (2 * axes))
    mode = a.get("auto_pad", b"NOTSET")
    if "kernel_shape" in a:
        require(len(kernel) == axes
                and all(d is None or k == d for k, d in zip(kernel, weights[2:], strict=True)),
                "convolution_geometry", where, "The declared kernel shape differs from the weights.")
    require(len(stride) == len(dilation) == len(extra) == axes and len(pads) == 2 * axes
            and all(v is None or 0 < v <= 0xffffffff for v in kernel + list(data[2:]))
            and all(0 < v <= 0xffffffff for v in stride + dilation)
            and all(0 <= v <= 0xffffffff for v in extra + pads)
            and all(e < max(s, d) for e, s, d in zip(extra, stride, dilation))
            and mode in (b"NOTSET", b"VALID", b"SAME_UPPER", b"SAME_LOWER")
            and not ("pads" in a and mode != b"NOTSET"),
            "convolution_geometry", where, "Invalid transpose convolution geometry.")
    extents = a.get("output_shape")
    if extents is None:
        extents = []
        for n, s, e, k, d, b, f in zip(data[2:], stride, extra, kernel, dilation, pads[:axes], pads[axes:]):
            extent = None
            if n is not None:
                if mode.startswith(b"SAME_"):
                    extent = n * s
                elif k is not None:
                    extent = (n - 1) * s + e + (k - 1) * d + 1 - b - f
            extents.append(extent)
    require(len(extents) == axes and all(v is None or 0 <= v <= 0xffffffff for v in extents)
            and all(actual is None or wanted is None or actual == wanted
                    for actual, wanted in zip(output, (data[0], features, *extents), strict=True)),
            "shape_unavailable", where, "The declared output shape differs from the kernel geometry.")

SLICE_FAMILY={
    "Slice":("slice",("data","starts","ends","axes","steps")),
    "Shrink":("shrink",("data",)),
    "InstanceNormalization":("instance-normalization",("data","scale","bias")),
}

def slice_family_ports(node,schema,where):
    op=node.op_type
    require(len(node.output)==1 and node.output[0] and schema.min_input<=len(node.input)<=schema.max_input,
            "operator_schema",where,"Unexpected number of inputs or outputs.")
    required=3 if op=="InstanceNormalization" or (op=="Slice" and schema.since_version>=10) else 1
    require(all(node.input[:required]) and len(node.input)>=required,"operator_schema",where,"Missing required input.")
    attrs={a.name:a for a in node.attribute}
    require(len(attrs)==len(node.attribute) and all(k in schema.attributes and v.type==int(schema.attributes[k].type) for k,v in attrs.items())
            and all(k in attrs for k,v in schema.attributes.items() if v.required),"attribute_unavailable",where,"Invalid operator attributes.")
    if op=="Slice" and schema.since_version<10:
        require(len(attrs["starts"].ints)==len(attrs["ends"].ints) and ("axes" not in attrs or len(attrs["axes"].ints)==len(attrs["starts"].ints)),
                "shape_unavailable",where,"Slice index vectors must have the same size.")
    if "consumed_inputs" in attrs:
        hints = attrs["consumed_inputs"].ints
        require(len(hints) == len(node.input) and all(flag in (0, 1) for flag in hints),
                "attribute_unavailable", where, "Expected one legacy storage hint per operand, zero or one.")

def check_slice_family(node,shapes,types,opset,where,*,scan_reversal=False):
    op=node.op_type; x=node.input[0]; y=node.output[0]
    names=[v for v in [*node.input,y] if v]
    require(all(v in types and v in shapes and shapes[v] is not None and
                (None not in shapes[v] or op in ("Shrink","InstanceNormalization") or op == "Slice" and v in (x,y)) for v in names),
            "shape_unavailable",where,"This operation needs known ranks and fixed dimensions on its parameter wires.")
    shape=shapes[x]; out=shapes[y]
    schema=onnx.defs.get_schema(op,opset,"")
    allowed=schema.type_constraints[0].allowed_type_strs
    leaf="tensor("+TensorProto.DataType.Name(types[x]).lower()+")"
    supported = types[x] in CAST_TYPES or op == "Slice" and types[x] in COMPLEX_TYPES
    require(types[x]==types[y] and (leaf in allowed or scan_reversal) and supported,
            "type_unavailable",where,"The output must preserve a supported data type.")
    if op=="Slice":
        require(0<len(shape)==len(out)<=16,"shape_unavailable",where,"Slice requires matching positive input and output ranks.")
        if len(node.input)>1:
            template=node.input[1]; vector=shapes[template]
            require(types[template] in (TensorProto.INT32,TensorProto.INT64) and len(vector)==1 and
                    vector[0] is not None and vector[0]<=len(shape) and
                    all(types[v]==types[template] and shapes[v]==vector for v in node.input[1:] if v),
                    "type_unavailable",where,"Use I32 or I64 index vectors of the same length and element type.")
        return
    if op=="InstanceNormalization":
        require(types[x] in NORMALIZATION_FORMATS,"type_unavailable",where,"Expected floating-point instance data.")
        valid_rank = len(shape) == 4 if schema.since_version == 1 else 3 <= len(shape) <= 16
        params = node.input[1:]
        require(valid_rank and same_known_extents(shape,out) and
                all(types[v]==types[x] and len(shapes[v])==1 for v in params),
                "shape_unavailable",where,"Expected per-channel scale and bias.")
        channels = {width for width in (shape[1],out[1],*(shapes[v][0] for v in params)) if width is not None}
        require(len(channels) <= 1,"shape_unavailable",where,"Scale and bias must match the channel count.")
        return
    require(types[x] in (TensorProto.FLOAT16,TensorProto.FLOAT,TensorProto.DOUBLE,TensorProto.UINT8,
                         TensorProto.UINT16,TensorProto.UINT32,TensorProto.UINT64) or types[x] in SIGNED_INTEGER_TYPES,
            "type_unavailable",where,"Expected an ONNX Shrink tensor element type.")
    require(len(shape)<=16 and same_known_extents(shape,out),"shape_unavailable",where,
            "Shrink must preserve the input shape.")

TENSOR_CREATION = {
    "ConstantOfShape": ("constant-of-shape", ("shape",)),
    "EyeLike": ("eye-like", ("data",)),
    "Shape": ("shape-of", ("data",)),
    "Size": ("size-of", ("data",)),
}
TENSOR_METADATA = {"Shape", "Size"}


def creation_ports(node, schema, where):
    require(len(node.input) == len(node.output) == 1 and node.input[0] and node.output[0],
            "operator_schema", where, "Expected one input and one output.")
    seen = set()
    for a in node.attribute:
        require(a.name not in seen and a.name in schema.attributes and a.type == int(schema.attributes[a.name].type),
                "attribute_unavailable", where, "Unexpected or duplicated attribute.")
        seen.add(a.name)
        if node.op_type == "ConstantOfShape" and a.name == "value":
            require(list(a.t.dims) == [1] and a.t.data_type in CAST_TYPES,
                    "attribute_unavailable", where, "The fill value must be a one-element tensor with a supported type.")


def check_creation(node, shapes, types, version, where):
    x, = node.input
    y, = node.output
    # Shape and Size bind the input rank and read its actual extents at Run.
    varying_input = node.op_type == "EyeLike" or node.op_type in TENSOR_METADATA
    # ConstantOfShape takes the extents from the I64 vector at Run.
    # Its fixed vector length still has to match the result rank.
    varying_output = node.op_type in ("ConstantOfShape", "EyeLike")
    require(all(v in types and shapes.get(v) is not None and
                (varying or None not in shapes[v])
                for v, varying in ((x, varying_input), (y, varying_output))),
            "shape_unavailable", where, "Expected fixed dimensions for the diagram projection.")
    schema = onnx.defs.get_schema(node.op_type, version, "")
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    for v, param in ((x, schema.inputs[0]), (y, schema.outputs[0])):
        label = "tensor(" + TensorProto.DataType.Name(types[v]).lower() + ")"
        complex_metadata = v == x and node.op_type in TENSOR_METADATA and types[v] in COMPLEX_TYPES
        require((types[v] in CAST_TYPES or complex_metadata) and label in allowed[param.type_str],
                "type_unavailable", where, "Unsupported input or output for this operator version.")
    attrs = {a.name:a for a in node.attribute}
    dims = shapes[x]
    out = shapes[y]
    if node.op_type == "ConstantOfShape":
        expected = attrs["value"].t.data_type if "value" in attrs else TensorProto.FLOAT
        require(len(dims) == 1 and dims[0] == len(out) and len(out) <= 16,
                "shape_unavailable", where, "The shape vector must supply one entry per output dimension.")
    elif node.op_type == "EyeLike":
        expected = attrs["dtype"].i if "dtype" in attrs else types[x]
        require(len(dims) == len(out) == 2 and
                all(i is None or j is None or i == j for i, j in zip(dims, out)),
                "shape_unavailable", where, "Expected a matrix of the input shape.")
    elif node.op_type == "Shape":
        expected = TensorProto.INT64
        start = attrs["start"].i if "start" in attrs else 0
        end = attrs["end"].i if "end" in attrs else None
        require(out == (len(dims[start:end]),), "shape_unavailable", where, "Expected a vector of selected dimensions.")
    else:
        expected = TensorProto.INT64
        require(out == (), "shape_unavailable", where, "Expected a scalar element count.")
    require(types[y] == expected, "type_unavailable", where, "Output element type does not match the operator attributes.")

PREDICATES = {'Equal': ('equal', ('data', 'other')), 'Greater': ('greater', ('data', 'other')), 'Less': ('less', ('data', 'other')), 'GreaterOrEqual': ('greater-or-equal', ('data', 'other')), 'LessOrEqual': ('less-or-equal', ('data', 'other')), 'Where': ('where', ('condition', 'data', 'other')), 'BitShift': ('bit-shift', ('data', 'other')), 'BitwiseAnd': ('bitwise-and', ('data', 'other')), 'BitwiseOr': ('bitwise-or', ('data', 'other')), 'BitwiseXor': ('bitwise-xor', ('data', 'other')), 'BitwiseNot': ('bitwise-not', ('data',)), 'Mod': ('mod', ('data', 'other')), 'IsNaN': ('is-nan', ('data',)), 'IsInf': ('is-inf', ('data',)), 'And': ('logical-and', ('data', 'other')), 'Or': ('logical-or', ('data', 'other')), 'Xor': ('logical-xor', ('data', 'other')), 'Not': ('logical-not', ('data',)), 'Identity': ('identity', ('data',))}

def predicate_ports(node, schema, where):
    required = PREDICATES[node.op_type][1]
    require(len(node.input) == len(required) and all(node.input) and
            len(node.output) == 1 and node.output[0], "operator_schema", where,
            "Missing tensor operands or output.")
    attrs = {}
    for a in node.attribute:
        require(a.name in schema.attributes and a.name not in attrs and
                a.type == int(schema.attributes[a.name].type), "attribute_unavailable", where,
                "Invalid or duplicated attribute " + a.name)
        attrs[a.name] = a
        if a.name == "direction":
            require(a.s in (b"LEFT", b"RIGHT"), "attribute_unavailable", where,
                    "Expected LEFT or RIGHT.")
        elif a.name in ("fmod", "detect_positive", "detect_negative", "broadcast"):
            require(a.i in (0, 1), "attribute_unavailable", where, "Expected zero or one.")
        elif a.name != "axis":
            require(False,"attribute_unavailable",where,"Unsupported attribute "+a.name)
    require(all(not a.required or k in attrs for k,a in schema.attributes.items()),
            "attribute_unavailable", where, "Missing a required attribute.")


def check_predicate(node, shapes, types, version, where):
    # These elementwise kernels bind rank at import and check the actual extents at Run.
    schema = onnx.defs.get_schema(node.op_type, version, "")
    modern_order = schema.since_version >= 7 and node.op_type in (
        "Greater", "Less", "GreaterOrEqual", "LessOrEqual")
    runtime_extents = modern_order or node.op_type in (
        "Where", "BitShift", "BitwiseAnd", "BitwiseOr", "BitwiseXor", "BitwiseNot",
        "IsInf", "IsNaN", "Mod", "Identity")
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    variables = {}
    for v,p in zip([*node.input,*node.output],[*schema.inputs,*schema.outputs],strict=True):
        require(v in shapes and v in types,"type_unavailable",where,"Unresolved operand or output type.")
        sequence = shapes[v] is None
        require((sequence and node.op_type == "Identity") or
                (not sequence and (runtime_extents or None not in shapes[v])),
                "shape_unavailable",where,"Expected supported tensor dimensions or an Identity sequence.")
        t = types[v]
        label = "tensor(" + TensorProto.DataType.Name(t).lower() + ")"
        if sequence:
            label = "seq(" + label + ")"
        complex_transport = node.op_type in ("Identity", "Where") and t in COMPLEX_TYPES
        require((t in CAST_TYPES or complex_transport) and label in allowed.get(p.type_str,[p.type_str]) and
                variables.setdefault(p.type_str,t) == t, "type_unavailable", where,
                "Incompatible operand or output type for " + node.op_type)
    attrs = {a.name:a.i for a in node.attribute}
    if node.op_type == "Identity":
        expected = shapes[node.input[0]]
    elif schema.since_version < 7 and node.op_type in ("Equal","Greater","Less","And","Or","Xor"):
        a,b = (shapes[v] for v in node.input)
        axis = attrs.get("axis",len(a)-len(b))
        scalar = math.prod(b) == 1
        if attrs.get("broadcast",0):
            require((scalar or (0 <= axis <= len(a)-len(b) and a[axis:axis+len(b)] == b)),
                    "broadcast_unavailable",where,"Incompatible historical axis.")
        else:
            require(a == b and "axis" not in attrs,"broadcast_unavailable",where,"Broadcast is disabled.")
        expected = a
    else:
        expected = math_broadcast([shapes[v] for v in node.input], where, runtime_extents=runtime_extents)
    if node.op_type=="Mod" and schema.since_version < 28:
        real = CAST_TYPES[types[node.input[0]]].startswith(("f","bf"))
        require(real == bool(attrs.get("fmod",0)), "type_unavailable",where,
                "This older Mod schema requires fmod for floating-point data and floor mode for integers.")
    actual = shapes[node.output[0]]
    matches = actual == expected or (runtime_extents and actual is not None and expected is not None
                                    and len(actual) == len(expected) and all(
        a == b or a is None or b is None for a, b in zip(actual, expected)))
    require(matches,"shape_unavailable",where,"Unexpected broadcast result dimensions.")

AXIS_INDEX = {'ArgMax': ('arg-max', ('data',)), 'ArgMin': ('arg-min', ('data',)), 'CumSum': ('cum-sum', ('data', 'axis')), 'CumProd': ('cum-prod', ('data', 'axis')), 'Trilu': ('trilu', ('data', 'k')), 'TopK': ('top-k', ('data', 'k')), 'ReverseSequence': ('reverse-sequence', ('data', 'sequence_lens'))}

def axis_index_ports(node,schema,where):
    op=node.op_type
    minimum=schema.min_input
    require(minimum<=len(node.input)<=schema.max_input and all(node.input[:minimum]),
            "operator_schema",where,"Missing or extra tensor inputs.")
    require(len(node.output)==(2 if op=="TopK" else 1) and all(node.output) and len(set(node.output))==len(node.output),
            "operator_schema",where,"Expected distinct named tensor outputs.")
    seen=set()
    for attr in node.attribute:
        require(attr.name not in seen and attr.name in schema.attributes and attr.type==onnx.AttributeProto.INT,
                "attribute_unavailable",where,"Invalid or duplicate attribute "+attr.name)
        seen.add(attr.name)
        if attr.name in ("keepdims","select_last_index","exclusive","reverse","upper","largest","sorted"):
            require(attr.i in (0,1),"attribute_unavailable",where,"Expected a Boolean flag for "+attr.name)
        else:
            require(attr.name in ("k","axis","batch_axis","time_axis"),"attribute_unavailable",where,
                    "Unsupported axis operator attribute "+attr.name)
    require(all(not a.required or k in seen for k,a in schema.attributes.items()),
            "attribute_unavailable",where,"Missing required operator attribute.")

def check_topk_shape(node, shapes, data_shape, axis, attribute_k, where):
    values, indices = (shapes[name] for name in node.output)
    rank = len(data_shape)
    require(len(values) == len(indices) == rank, "shape_unavailable", where,
            "TopK values and indices must have the rank of the data tensor.")
    for i, (data_extent, value_extent, index_extent) in enumerate(zip(data_shape, values, indices)):
        if i == axis:
            known = {n for n in (attribute_k, value_extent, index_extent) if n is not None}
            require(len(known) <= 1 and all(n > 0 and (data_extent is None or n <= data_extent) for n in known),
                    "shape_unavailable", where, "TopK result widths must agree and fit the selected axis.")
        else:
            known = {n for n in (data_extent, value_extent, index_extent) if n is not None}
            require(len(known) <= 1, "shape_unavailable", where,
                    "TopK must preserve every dimension outside the selected axis.")
    if len(node.input) == 2:
        require(shapes[node.input[1]] in ((1,), (None,)), "shape_unavailable", where,
                "K must be a one-element I64 vector.")


def check_axis_index(node,shapes,types,version,where):
    op=node.op_type
    schema=onnx.defs.get_schema(op,version,"")
    allowed={c.type_param_str:c.allowed_type_strs for c in schema.type_constraints}
    variables={}
    element_types = TENSOR_TYPES if op in ("ReverseSequence", "Trilu") else CAST_TYPES
    dynamic_extents = op in ("ArgMin", "ArgMax", "CumSum", "ReverseSequence", "TopK", "Trilu")

    def demand(actual, expected, message):
        require(len(actual) == len(expected) and
                all(a is None or b is None or a == b for a, b in zip(actual, expected)),
                "shape_unavailable", where, message)

    for names,params in ((node.input,schema.inputs),(node.output,schema.outputs)):
        for name,param in zip(names,params):
            if not name:continue
            require(name in types and shapes.get(name) is not None and (dynamic_extents or None not in shapes[name]),
                    "shape_unavailable",where,"Expected a type and the tensor dimensions required by this operator.")
            t=types[name];label="tensor("+TensorProto.DataType.Name(t).lower()+")"
            require(t in element_types and label in allowed.get(param.type_str,[param.type_str]) and
                    variables.setdefault(param.type_str,t)==t,"type_unavailable",where,"Unsupported "+op+" element type.")
    dims=shapes[node.input[0]];rank=len(dims);target=shapes[node.output[0]]
    attrs={a.name:a.i for a in node.attribute}
    if op in ("ArgMin","ArgMax","TopK"):
        axis=attrs.get("axis",-1 if op=="TopK" else 0)
        require(-rank<=axis<rank,"shape_unavailable",where,"Axis is outside the data rank.")
        axis%=rank
        require(dims[axis] is None or dims[axis]>0,"shape_unavailable",where,"The selected axis must have elements.")
        if op=="TopK":
            check_topk_shape(node, shapes, dims, axis, attrs.get("k"), where)
        else:
            expected=dims[:axis]+((1,) if attrs.get("keepdims",1) else ())+dims[axis+1:]
            demand(target, expected, "Invalid index reduction shape.")
    else:
        demand(target, dims, "Result must retain the data shape.")
        if op in ("CumSum","CumProd"):
            require(rank>0 and shapes[node.input[1]]==(),"shape_unavailable",where,"Expected data and a scalar scan axis.")
        elif op=="Trilu":
            require(rank>=2 and (len(node.input)==1 or not node.input[1] or shapes[node.input[1]]==()),
                    "shape_unavailable",where,"Expected a matrix or batch and an optional scalar offset.")
        else:
            batch=attrs.get("batch_axis",1);time=attrs.get("time_axis",0)
            require(rank >= 2 and batch in (0, 1) and time == 1 - batch,
                    "shape_unavailable", where, "Invalid sequence axes.")
            demand(shapes[node.input[1]], (dims[batch],), "Sequence needs one length per batch entry.")

COMPOSED_FUNCTIONS = {'Celu': ('celu', ('data',)), 'HardSigmoid': ('hard-sigmoid', ('data',)), 'Mish': ('mish', ('data',)), 'Swish': ('swish', ('data',)), 'MeanVarianceNormalization': ('mean-variance-normalization', ('data',))}

def composed_ports(node,schema,where):
    require(len(node.input)==len(node.output)==1 and node.input[0] and node.output[0],
            "operator_schema",where,"Expected one input and one result.")
    seen=set()
    for a in node.attribute:
        require(a.name in schema.attributes and a.name not in seen and int(schema.attributes[a.name].type)==a.type,
                "attribute_unavailable",where,"Invalid or duplicate composition attribute "+a.name)
        seen.add(a.name)
        if a.name=="consumed_inputs":
            require(list(a.ints) in ([0],[1]),"attribute_unavailable",where,"Invalid historical storage hint.")
def check_composed(node,shapes,types,version,where):
    schema=onnx.defs.get_schema(node.op_type,version,"")
    x,y=node.input[0],node.output[0]
    require(x in shapes and y in shapes and shapes[x] is not None and None not in shapes[x] and shapes[x]==shapes[y],
            "shape_unavailable",where,"Expected a shape-preserving tensor operation.")
    allowed=next(t.allowed_type_strs for t in schema.type_constraints if t.type_param_str==schema.inputs[0].type_str)
    require(types.get(x) in CAST_TYPES and types[x]==types.get(y) and
            "tensor("+TensorProto.DataType.Name(types[x]).lower()+")" in allowed,
            "type_unavailable",where,"The floating-point type is unavailable in this opset.")
    if node.op_type=="MeanVarianceNormalization":
        axes=next((list(a.ints) for a in node.attribute if a.name=="axes"),[0,2,3])
        rank=len(shapes[x])
        require(all(-rank<=a<rank for a in axes) and len({a%rank for a in axes})==len(axes),
                "shape_unavailable",where,"Normalization axes must be distinct and inside the input rank.")

NORMALIZATION_ACTIVATIONS = {'Erf': ('erf', ('data',)), 'Reciprocal': ('reciprocal', ('data',)), 'HardSwish': ('hard-swish', ('data',)), 'Gelu': ('gelu', ('data',)), 'SwiGLU': ('swiglu', ('data', 'other')), 'LpNormalization': ('lp-normalization', ('data',)), 'LayerNormalization': ('layer-normalization', ('data', 'scale', 'bias')), 'RMSNormalization': ('rms-normalization', ('data', 'scale')), 'GroupNormalization': ('group-normalization', ('data', 'scale', 'bias'))}
NORMALIZATION_FORMATS = (TensorProto.FLOAT, TensorProto.FLOAT16, TensorProto.BFLOAT16, TensorProto.DOUBLE)
LAYER_STASH_FORMATS = (TensorProto.FLOAT, TensorProto.BFLOAT16)

def normalization_ports(node,schema,where):
    attrs={}
    for a in node.attribute:
        require(a.name in schema.attributes and a.name not in attrs and int(schema.attributes[a.name].type)==a.type,
                "attribute_unavailable",where,"Unexpected or duplicate operator attribute "+a.name)
        attrs[a.name]=onnx.helper.get_attribute_value(a)
    for k,v in schema.attributes.items():
        require(not v.required or k in attrs,"attribute_unavailable",where,"Missing required attribute "+k)
    for values,fields in ((node.input,schema.inputs),(node.output,schema.outputs)):
        require(len(values)<=len(fields),"operator_schema",where,"Too many ports.")
        for i,p in enumerate(fields):
            if p.option==onnx.defs.OpSchema.FormalParameterOption.Single:
                require(i<len(values) and values[i],"operator_schema",where,"Missing required port "+p.name)
    stashes = {
        "GroupNormalization": NORMALIZATION_FORMATS,
        "LayerNormalization": LAYER_STASH_FORMATS,
        "RMSNormalization": NORMALIZATION_FORMATS,
    }.get(node.op_type, (TensorProto.FLOAT,))
    require(attrs.get("consumed_inputs",[0]) in ([0],[1]) and attrs.get("stash_type",TensorProto.FLOAT) in stashes and
            attrs.get("p",2) in (1,2) and attrs.get("approximate",b"none") in (b"none",b"tanh"),
            "attribute_unavailable",where,"Unsupported storage hint, stash type, norm order or approximation.")

def check_normalization(node,shapes,types,version,where):
    op=node.op_type
    k=node.input[0]; shape=shapes[k]; leaf=types[k]
    norm=op in ("RMSNormalization","LayerNormalization","GroupNormalization","LpNormalization")
    schema=onnx.defs.get_schema(op,version)
    schema_types=next(t.allowed_type_strs for t in schema.type_constraints if t.type_param_str==schema.inputs[0].type_str)
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    scale_type = types.get(node.input[1]) if op == "RMSNormalization" else leaf
    if op == "LayerNormalization":
        steady_type = attrs.get("stash_type", TensorProto.FLOAT)
        expected = [leaf, *([steady_type] * (len(node.output) - 1))]
    else:
        expected = [scale_type]
    formats = NORMALIZATION_FORMATS
    if op == "Erf" and schema.since_version == 9:
        formats += (TensorProto.INT8, TensorProto.INT16, TensorProto.INT32, TensorProto.INT64,
                    TensorProto.UINT8, TensorProto.UINT16, TensorProto.UINT32, TensorProto.UINT64)
    require(leaf in formats and scale_type in formats
            and "tensor("+TensorProto.DataType.Name(leaf).lower()+")" in schema_types
            and all(types.get(v) == (scale_type if i == 1 else leaf) for i,v in enumerate(node.input) if v)
            and all(types.get(v) == t for v,t in zip(node.output,expected) if v),"type_unavailable",where,
            "Unsupported element type for this version or normalization precision.")
    keys = [v for v in [*node.input,*node.output] if v]
    require(all(shapes.get(v) is not None for v in keys), "shape_unavailable", where, "Expected known tensor ranks.")
    output = shapes[node.output[0]]
    def compatible(left, right):
        return len(left) == len(right) and all(a is None or b is None or a == b for a,b in zip(left,right))

    if op in ("Erf", "GroupNormalization", "HardSwish", "LayerNormalization", "RMSNormalization"):
        require(compatible(shape, output),"shape_unavailable",where,"Expected a shape-preserving operation.")
    else:
        require(all(None not in shapes[v] for v in keys) and shape==output,
                "shape_unavailable",where,"Expected a shape-preserving operation.")
    a=attrs
    if op=="SwiGLU":
        require(shapes[node.input[1]]==shape,"shape_unavailable",where,"Gate and value tensors must have the same shape.")
    if not norm:return
    rank=len(shape)
    axis=a.get("axis",-1)
    require(rank and -rank<=axis<rank,"shape_unavailable",where,"Expected an axis inside the data rank.")
    if op=="LpNormalization":
        require(a.get("p",2) in (1,2),"attribute_unavailable",where,"LpNormalization requires p = 1 or p = 2.")
    elif op=="GroupNormalization":
        groups=a["num_groups"]
        require(rank>=2 and groups>0,"shape_unavailable",where,"Invalid channel-group partition.")
        vectors = [shapes[v] for v in node.input[1:]]
        require(all(len(s)==1 for s in vectors),"shape_unavailable",where,"Expected scale and bias vectors.")
        known_channels = {s[1] for s in (shape,output) if s[1] is not None}
        known_coefficients = {s[0] for s in vectors if s[0] is not None}
        if schema.since_version==18:
            require(known_coefficients <= {groups},"shape_unavailable",where,"Unexpected scale or bias vector.")
        else:
            known_channels |= known_coefficients
        require(len(known_channels)<=1 and all(c>0 and not c%groups for c in known_channels),
                "shape_unavailable",where,"Invalid channel-group partition or scale and bias length.")
    elif op in ("RMSNormalization","LayerNormalization"):
        for v in node.input[1:]:
            if not v:continue
            s=shapes[v]
            require(len(s)<=rank and all(x in (None,1) or y is None or x==y for x,y in zip(reversed(s),reversed(shape))),
                    "shape_unavailable",where,"Scale or bias cannot broadcast to data.")
        stats=shape[:axis%rank]+(1,)*(rank-axis%rank)
        require(all(compatible(shapes[v],stats) for v in node.output[1:] if v),
                "shape_unavailable",where,"Unexpected statistics shape.")

LOSS_OPS = {'SoftmaxCrossEntropyLoss': ('softmax-cross-entropy-loss', ('data', 'targets', 'weights')), 'NegativeLogLikelihoodLoss': ('negative-log-likelihood-loss', ('data', 'targets', 'weights'))}

def check_loss(node, shapes, types, version, where):
    data, target = node.input[:2]
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    reduction = attrs.get("reduction", b"mean")
    require(reduction in (b"none", b"mean", b"sum"), "attribute_unavailable", where, "Unknown loss reduction.")
    schema = onnx.defs.get_schema(node.op_type, version)
    formats = {item.type_param_str: item.allowed_type_strs for item in schema.type_constraints}
    leaf = types.get(data)
    def tensor_type(name):
        dtype = types.get(name)
        return f"tensor({TensorProto.DataType.Name(dtype).lower()})" if dtype is not None else ""
    require(tensor_type(data) in formats["T"] and tensor_type(target) in formats["Tind"] and
            all(types.get(v) == leaf for v in [*node.input[2:], *node.output] if v),
            "type_unavailable", where, "Expected matching floating-point operands and integer class labels for the selected schema.")
    keys = [v for v in [*node.input, *node.output] if v]
    require(all(shapes.get(v) is not None for v in keys), "shape_unavailable", where, "Loss operands require known ranks.")
    shape, labels = shapes[data], shapes[target]
    require(2 <= len(shape) <= 16 and shape[1] != 0 and same_known_extents(labels, shape[:1] + shape[2:]) and
            all(same_known_extents(shapes[v], (shape[1],)) for v in node.input[2:] if v),
            "shape_unavailable", where, "Expected class scores [N,C,...], target indices [N,...] and optional weights [C].")
    require(same_known_extents(shapes[node.output[0]], labels if reduction == b"none" else ()) and
            all(same_known_extents(shapes[v], shape) for v in node.output[1:] if v),
            "shape_unavailable", where, "Loss result dimensions disagree with reduction.")


INDEXED_OPS = {'GatherElements': ('gather-elements', ('data', 'indices')), 'GatherND': ('gather-nd', ('data', 'indices')), 'Scatter': ('scatter', ('data', 'indices', 'updates')), 'ScatterElements': ('scatter-elements', ('data', 'indices', 'updates')), 'ScatterND': ('scatter-nd', ('data', 'indices', 'updates'))}

def check_indexed(node, shapes, types, version, where):
    data, indices = node.input[:2]
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    tuples = node.op_type.endswith("ND")
    scatter = node.op_type.startswith("Scatter")
    supported = {TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.FLOAT16, TensorProto.BFLOAT16,
                 TensorProto.BOOL, TensorProto.STRING,
                 TensorProto.INT8, TensorProto.INT16, TensorProto.INT32, TensorProto.INT64,
                 TensorProto.UINT8, TensorProto.UINT16, TensorProto.UINT32, TensorProto.UINT64, *COMPLEX_TYPES}
    leaf = types.get(data)
    schema = onnx.defs.get_schema(node.op_type, version)
    index_type = schema.inputs[1].type_str
    index_constraint = next((rule for rule in schema.type_constraints if rule.type_param_str == index_type), None)
    index_names = index_constraint.allowed_type_strs if index_constraint else (index_type,)
    index_types = {kind for kind, name in ((TensorProto.INT32, "tensor(int32)"), (TensorProto.INT64, "tensor(int64)"))
                   if name in index_names}
    require(leaf in supported and types.get(indices) in index_types and
            all(types.get(v) == leaf for v in [*node.input[2:], *node.output]),
            "type_unavailable", where, "Unsupported data or index type for the indexed operator.")
    constraint = next(rule for rule in schema.type_constraints if rule.type_param_str == schema.inputs[0].type_str)
    canonical = f"tensor({TensorProto.DataType.Name(leaf).lower()})"
    require(canonical in constraint.allowed_type_strs, "type_unavailable", where,
            "The indexed schema excludes this data type.")
    allowed = {b"none"}
    if schema.since_version >= 16:
        allowed.update((b"add", b"mul"))
    if schema.since_version >= 18:
        allowed.update((b"max", b"min"))
    if schema.since_version >= 29 and node.op_type in {"ScatterND", "ScatterElements"}:
        allowed.add(b"mean")
    reduction = attrs.get("reduction", b"none")
    mean_excluded = {TensorProto.BOOL, TensorProto.STRING, *COMPLEX_TYPES}
    require(reduction in allowed and (reduction == b"none" or leaf != TensorProto.STRING) and
            (reduction != b"mean" or leaf not in mean_excluded),
            "attribute_unavailable", where, "The reduction is unavailable for this opset or data type.")
    dynamic_extents = node.op_type in ("GatherElements", "ScatterElements", "ScatterND")
    require(all(shapes.get(v) is not None and (dynamic_extents or None not in shapes[v])
                for v in [*node.input, *node.output]), "shape_unavailable", where,
            "The indexed operator requires a known rank, and this variant may require fixed dimensions.")

    def demand(actual, expected, message):
        require(len(actual) == len(expected) and
                all(a is None or b is None or a == b for a, b in zip(actual, expected)),
                "shape_unavailable", where, message)

    d, ix = shapes[data], shapes[indices]
    require(d and ix, "shape_unavailable", where, "Data and indices must have positive rank.")
    if tuples:
        batches = attrs.get("batch_dims", 0)
        width = ix[-1]
        if width is None:
            # ScatterND updates omit the indexed dimensions of the data.
            width = len(ix) - 1 + len(d) - len(shapes[node.input[2]])
        require(0 <= batches < min(len(d), len(ix)) and 0 < width <= len(d) - batches and
                d[:batches] == ix[:batches], "shape_unavailable", where, "Invalid index tuple or batch dimensions.")
        selected = ix[:-1] + d[batches + width:]
    else:
        axis = attrs.get("axis", 0)
        require(len(ix) == len(d) and -len(d) <= axis < len(d) and
                all(i == axis % len(d) or size is None or extent is None or size <= extent
                    for i, (size, extent) in enumerate(zip(ix, d))),
                "shape_unavailable", where, "Index dimensions are incompatible with the selected axis.")
        selected = ix
    if scatter:
        demand(shapes[node.input[2]], selected, "Updates must match the shape selected by the indices.")
    demand(shapes[node.output[0]], d if scatter else selected, "Result shape differs from the indexed result.")

RESAMPLING_OPS = {
    "Resize": ("resize", ("data", "roi", "scales", "sizes")),
    "GridSample": ("grid-sample", ("data", "grid")),
}
RESAMPLING_SCHEMAS = {"Resize": (10, 11, 13, 18, 19), "GridSample": (16, 20, 22)}
RESIZE_STRINGS = {
    "mode": (b"nearest", b"linear", b"cubic"),
    "coordinate_transformation_mode": (b"half_pixel", b"half_pixel_symmetric", b"pytorch_half_pixel",
                                       b"align_corners", b"asymmetric", b"tf_crop_and_resize"),
    "nearest_mode": (b"round_prefer_floor", b"round_prefer_ceil", b"floor", b"ceil"),
    "keep_aspect_ratio_policy": (b"stretch", b"not_larger", b"not_smaller"),
}
GRID_STRINGS = {"mode": RESIZE_STRINGS["mode"], "padding_mode": (b"zeros", b"border", b"reflection")}
GRID_MODES_V16 = {b"bilinear": b"linear", b"nearest": b"nearest", b"bicubic": b"cubic"}


def check_resampling(node, shapes, types, version, where):
    op = node.op_type
    schema = onnx.defs.get_schema(op, version).since_version
    require(schema in RESAMPLING_SCHEMAS[op], "operator_schema", where,
            f"{op} schema {schema} is outside the native resampling profile.")
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    enums = GRID_STRINGS if op == "GridSample" else RESIZE_STRINGS
    if op == "GridSample" and schema == 16:
        enums = {**enums, "mode": GRID_MODES_V16}
    if op == "Resize":
        mode = attrs.get("mode", b"nearest")
        coordinates = enums["coordinate_transformation_mode"]
        if schema < 19:
            coordinates = tuple(value for value in coordinates if value != b"half_pixel_symmetric")
        if schema == 11 and mode == b"nearest":
            coordinates += (b"tf_half_pixel_for_nn",)
        enums = {**enums, "coordinate_transformation_mode": coordinates}
        if schema == 10:
            enums["mode"] = (b"nearest", b"linear")
    require(all(key not in attrs or attrs[key] in valid for key, valid in enums.items()),
            "attribute_unavailable", where, f"Unsupported {op} interpolation, coordinate or padding option.")
    configuration_flags = ("align_corners",) if op == "GridSample" else ("antialias", "exclude_outside")
    require(all(attrs.get(key, 0) in (0, 1) for key in configuration_flags),
            "attribute_unavailable", where, f"Invalid {op} Boolean option.")
    signal, rest = node.input[0], list(node.input[1:])
    result = node.output[0]
    real = (TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.FLOAT16, TensorProto.BFLOAT16)
    leaf = types.get(signal)
    integers = (TensorProto.INT8, TensorProto.INT16, TensorProto.INT32, TensorProto.INT64,
                TensorProto.UINT8, TensorProto.UINT16, TensorProto.UINT32, TensorProto.UINT64)
    mode = attrs.get("mode", b"linear" if op == "GridSample" else b"nearest")
    require((leaf in (*real, *COMPLEX_TYPES, *integers)
             or mode == b"nearest" and leaf in (TensorProto.BOOL, TensorProto.STRING))
            and types.get(result) == leaf, "type_unavailable", where,
            f"{op} requires matching tensor types. Boolean and String data require nearest.")
    if op == "Resize" and leaf == TensorProto.STRING:
        require(attrs.get("coordinate_transformation_mode") != b"tf_crop_and_resize"
                or attrs.get("extrapolation_value", 0) == 0, "attribute_unavailable", where,
                "String Resize uses empty text for crop extrapolation and needs the default extrapolation value.")
    source, target = shapes.get(signal), shapes.get(result)
    require(source is not None and target is not None and len(source) == len(target) and 1 <= len(source) <= 16,
            "shape_unavailable", where, f"{op} requires known input and output ranks of the same size.")
    if op == "GridSample":
        grid = rest[0]
        require(types.get(grid) in real and
                (schema >= 22 or TensorProto.BFLOAT16 not in (types[signal], types[grid])),
                "type_unavailable", where, "GridSample requires real coordinates, with BFLOAT16 starting at schema 22.")
        rank = len(source)
        require(rank == 4 if schema == 16 else rank >= 3, "shape_unavailable", where,
                "GridSample v16 expects NCHW data. Later schemas need at least one spatial axis.")
        dims = shapes.get(grid)
        require(dims is not None and len(dims) == rank and dims[-1] in (None, rank - 2) and
                (dims[0] is None or source[0] is None or dims[0] == source[0]),
                "shape_unavailable", where, "GridSample needs one coordinate per spatial axis and the same batch count.")
        batch = source[0] if source[0] is not None else dims[0]
        expected = (batch, source[1], *dims[1:-1])
        require(all(actual is None or wanted is None or actual == wanted
                    for actual, wanted in zip(target, expected, strict=True)),
                "shape_unavailable", where, "GridSample result dimensions disagree with the grid.")
        return

    if schema < 13:
        require(types[signal] != TensorProto.BFLOAT16, "type_unavailable", where,
                "Resize supports BFLOAT16 starting with schema 13.")
    roi, scales, sizes = ("", rest[0], "") if schema == 10 else rest + [""] * (3 - len(rest))
    axes = list(attrs.get("axes", range(len(source))))
    rank = len(source)
    require(bool(axes) and all(-rank <= axis < rank for axis in axes) and
            len({axis % rank for axis in axes}) == len(axes),
            "shape_unavailable", where, "Resize axes must be distinct and inside the input rank.")
    for value, allowed_types, count in (
            (roi, (TensorProto.FLOAT16, TensorProto.FLOAT, TensorProto.DOUBLE), 2 * len(axes)),
            (scales, (TensorProto.FLOAT,), len(axes)), (sizes, (TensorProto.INT64,), len(axes))):
        if not value:
            continue
        require(types.get(value) in allowed_types and shapes.get(value) in ((0,), (count,)),
                "shape_unavailable", where, "Resize ROI, scales and sizes must match the selected axes and types.")
    has_sizes = bool(sizes and shapes[sizes] != (0,))
    has_scales = bool(scales and shapes[scales] != (0,))
    require(has_sizes != has_scales, "operator_schema", where,
            "Resize requires one nonempty scales or sizes tensor.")
    require(attrs.get("keep_aspect_ratio_policy", b"stretch") == b"stretch" or has_sizes,
            "attribute_unavailable", where, "Resize aspect ratio policies require sizes.")
    require(attrs.get("coordinate_transformation_mode", b"half_pixel") != b"tf_crop_and_resize" or
            bool(roi and shapes[roi] != (0,)),
            "operator_schema", where, "Resize crop coordinates require an ROI.")
    require(not attrs.get("antialias", 0) or attrs.get("mode", b"nearest") != b"nearest",
            "attribute_unavailable", where, "Resize antialias needs linear or cubic interpolation.")
    require(math.isfinite(attrs.get("cubic_coeff_a", -0.75)),
            "attribute_unavailable", where, "Resize cubic coefficient must be finite.")
    selected = {axis % rank for axis in axes}
    require(all(i in selected or dst is None or src is None or dst == src
                for i, (src, dst) in enumerate(zip(source, target, strict=True))),
            "shape_unavailable", where, "Resize changed the length of an unselected axis.")

# Each adapter preserves the declared rank and uses real data-dependent output extents at Run.
GEOMETRY_OPS = {
    "AffineGrid": ("affine-grid", ("data", "size")),
    "CenterCropPad": ("center-crop-pad", ("data", "shape")),
    "Col2Im": ("col2im", ("data", "image_shape", "block_shape")),
    "MaxUnpool": ("max-unpool", ("data", "indices", "output_shape")),
    "RoiAlign": ("roi-align", ("data", "rois", "batch_indices")),
    "Einsum": ("einsum", ("data",)),
    "RotaryEmbedding": ("rotary-embedding", ("data", "cos_cache", "sin_cache", "position_ids")),
    "MelWeightMatrix": ("mel-weight-matrix", ("num_mel_bins", "dft_length", "sample_rate", "lower_edge_hertz", "upper_edge_hertz")),
    "Det": ("det", ("data",)),
    "LRN": ("lrn", ("data",)),
    "MaxRoiPool": ("max-roi-pool", ("data", "rois")),
    "TensorScatter": ("tensor-scatter", ("data", "update", "write_indices")),
    "Upsample": ("upsample", ("data", "scales")),
}
GEOMETRY_SCHEMAS = {
    "AffineGrid": (20,), "CenterCropPad": (18,), "Col2Im": (18,),
    "MaxUnpool": (9, 11, 22), "RoiAlign": (10, 16, 22), "Upsample": (1, 7, 9, 10),
    "Det": (11, 22), "LRN": (1, 13), "MaxRoiPool": (1, 22), "TensorScatter": (24,),
    "Einsum": (12, 28), "RotaryEmbedding": (23,), "MelWeightMatrix": (17,),
}


def window_geometry_ports(node, schema, where):
    attrs = {a.name: a for a in node.attribute}
    require(schema.since_version in GEOMETRY_SCHEMAS[node.op_type] and
            schema.min_input <= len(node.input) <= schema.max_input and
            all(node.input[:schema.min_input]) and len(node.output) == 1 and node.output[0],
            "operator_schema", where, "Unexpected geometry operator version or arity.")
    if node.op_type == "Einsum":
        require(1 <= len(node.input) <= MAX_TENSOR_NODE_ARITY and all(node.input), "operator_schema", where,
                f"Einsum requires between one and {MAX_TENSOR_NODE_ARITY} ordered operands.")
    require(len(attrs) == len(node.attribute) and
            all(k in schema.attributes and a.type == schema.attributes[k].type for k, a in attrs.items()) and
            all(not a.required or k in attrs for k, a in schema.attributes.items()),
            "attribute_unavailable", where, "Unexpected geometry attribute.")
    allowed_strings = {
        ("RoiAlign", "coordinate_transformation_mode"): (b"half_pixel", b"output_half_pixel"),
        ("RoiAlign", "mode"): (b"avg", b"max"),
        ("Upsample", "mode"): (b"nearest", b"bilinear" if schema.since_version == 1 else b"linear"),
        ("TensorScatter", "mode"): (b"linear", b"circular"),
    }
    for key, field in attrs.items():
        if field.type == onnx.AttributeProto.STRING and (node.op_type, key) != ("Einsum", "equation"):
            require(field.s in allowed_strings.get((node.op_type, key), ()),
                    "attribute_unavailable", where, f"Unsupported {node.op_type} {key}.")
    if "align_corners" in attrs:
        require(attrs["align_corners"].i in (0, 1), "attribute_unavailable", where, "align_corners must be zero or one.")


def upsample_scales(attrs, schema_version):
    if schema_version == 1:
        return [1.0, 1.0, attrs["height_scale"], attrs["width_scale"]]
    return attrs["scales"]


def window_geometry_options(node, version):
    options = []
    attrs = {field.name: onnx.helper.get_attribute_value(field) for field in node.attribute}
    if node.op_type == "Upsample" and onnx.defs.get_schema("Upsample", version).since_version == 1:
        scales = upsample_scales(attrs, 1)
        options.append(("scales", TensorProto.FLOAT, (len(scales),), scales, "height_scale"))
        if "mode" in attrs:
            options.append(("linear", TensorProto.BOOL, (), [attrs["mode"] == b"bilinear"], "mode"))
        return options
    for key, value in attrs.items():
        name, dtype, vector = key, TensorProto.INT64, False
        if node.op_type == "Einsum" and key == "equation":
            dtype = TensorProto.STRING
        elif key in ("align_corners", "interleaved"):
            dtype, value = TensorProto.BOOL, bool(value)
        elif key == "output_datatype":
            if value == TensorProto.FLOAT:
                continue
            name, dtype, value = "type_model", value, (0. if value in (TensorProto.FLOAT16, TensorProto.BFLOAT16, TensorProto.FLOAT, TensorProto.DOUBLE) else 0)
        elif key == "coordinate_transformation_mode":
            name, dtype, value = "half_pixel", TensorProto.BOOL, value == b"half_pixel"
        elif key == "mode":
            mode, enabled = {"RoiAlign": ("maximum", b"max"), "TensorScatter": ("circular", b"circular"),
                             "Upsample": ("linear", b"linear")}[node.op_type]
            name, dtype, value = mode, TensorProto.BOOL, value == enabled
        elif key in ("spatial_scale", "alpha", "beta", "bias"):
            dtype = TensorProto.FLOAT
        elif key == "scales":
            dtype, vector = TensorProto.FLOAT, True
        elif isinstance(value, list):
            vector = True
        options.append((name, dtype, (len(value),) if vector else (), value if vector else [value], key))
    if node.op_type == "RoiAlign" and onnx.defs.get_schema("RoiAlign", version).since_version == 10:
        options.append(("half_pixel", TensorProto.BOOL, (), [False], "opset"))
    return options


def validate_einsum(node, shapes, types, attrs, where):
    equation = attrs["equation"].decode("ascii", errors="replace").replace(" ", "")
    parts = equation.split("->")
    terms = parts[0].split(",")
    require(len(parts) <= 2 and len(terms) == len(node.input) <= MAX_TENSOR_NODE_ARITY and
            all(types.get(name) == types[node.output[0]] for name in node.input),
            "operator_schema", where, "Einsum expects matching numeric tensors and one equation term per operand.")

    def expand(term, rank, ellipsis=None):
        require(term.count("...") <= 1, "attribute_unavailable", where, "Repeated Einsum ellipsis.")
        letters = term.replace("...", "")
        require(all("A" <= label <= "Z" or "a" <= label <= "z" for label in letters),
                "attribute_unavailable", where, "Einsum labels must be ASCII letters.")
        unnamed = rank - len(letters)
        require(0 <= unnamed <= 16 and (unnamed == 0 or "..." in term),
                "shape_unavailable", where, "Einsum equation and operand rank differ.")
        if "..." not in term:
            return tuple(letters), ellipsis
        require(ellipsis is None or unnamed == ellipsis,
                "shape_unavailable", where, "Einsum ellipses must cover the same number of axes.")
        before, after = term.split("...")
        return (*before, *range(unnamed), *after), unnamed

    occurrences, dimensions, ellipsis = {}, {}, None
    for term, name in zip(terms, node.input, strict=True):
        shape = shapes.get(name)
        require(shape is not None, "shape_unavailable", where, "Einsum requires the rank of each operand.")
        labels, ellipsis = expand(term, len(shape), ellipsis)
        operand = {}
        for label, extent in zip(labels, shape, strict=True):
            previous = operand.get(label)
            require(previous is None or extent is None or previous == extent,
                    "shape_unavailable", where, "Repeated labels select a square diagonal.")
            if previous is None:
                operand[label] = extent
            occurrences[label] = 1 + occurrences.get(label, 0)
        for label, extent in operand.items():
            previous = dimensions.get(label)
            require(previous in (None, 1) or extent in (None, 1) or previous == extent,
                    "shape_unavailable", where, "Einsum dimensions cannot broadcast.")
            if previous in (None, 1) and extent is not None:
                dimensions[label] = extent
    target = shapes[node.output[0]]
    if len(parts) == 1:
        labels = (*range(ellipsis or 0), *sorted(k for k, count in occurrences.items()
                                                 if isinstance(k, str) and count == 1))
    else:
        require("..." not in parts[1] or ellipsis is not None,
                "attribute_unavailable", where, "Einsum result ellipsis requires an input ellipsis.")
        labels, _ = expand(parts[1], len(target), ellipsis)
    require(len(labels) == len(target) and len(labels) == len(set(labels)) and
            all(label in occurrences for label in labels) and
            all(dim is None or dimensions.get(label) in (None, dim)
                for label, dim in zip(labels, target, strict=True)),
            "shape_unavailable", where, "Einsum result shape contradicts the equation.")


def validate_window_geometry(node, shapes, types, version, where):
    op = node.op_type
    element_types = TENSOR_TYPES if op in ("CenterCropPad", "TensorScatter", "Col2Im", "Upsample") else CAST_TYPES
    schema = onnx.defs.get_schema(op, version)
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    formals = [schema.inputs[0]] * len(node.input) if op == "Einsum" else schema.inputs
    for actual, formal in [*zip(node.input, formals), *zip(node.output, schema.outputs)]:
        if not actual:
            continue
        dtype = types.get(actual)
        require(dtype in element_types, "type_unavailable", where, "Geometry requires a native tensor element type.")
        canonical = f"tensor({TensorProto.DataType.Name(dtype).lower()})"
        require(canonical in allowed.get(formal.type_str, [formal.type_str]), "type_unavailable", where,
                "The connected tensor type is outside the operator schema.")
        require(actual in shapes and shapes[actual] is not None, "shape_unavailable", where,
                "Geometry requires known tensor ranks.")

    source, result = node.input[0], node.output[0]
    shape, output = shapes[source], shapes[result]
    rank, result_rank = len(shape), len(output)
    leaf = element_types[types[source]]
    attrs = {field.name: onnx.helper.get_attribute_value(field) for field in node.attribute}
    real = leaf in ("f16", "bf16", "f32", "f64")

    def demand(actual, expected):
        require(len(actual) == len(expected) and all(a is None or b is None or a == b for a, b in zip(actual, expected)),
                "shape_unavailable", where, "Geometry dimensions contradict the operator.")

    if op == "Einsum":
        validate_einsum(node, shapes, types, attrs, where)
        return

    if op == "MelWeightMatrix":
        first, length, rate, lo, hi = node.input
        require(all(shapes[name] == () for name in node.input) and types[first] == types[length] == types[rate] and
                types[lo] == types[hi], "type_unavailable", where, "MelWeightMatrix requires three matching integer and two matching real scalars.")
        target = attrs.get("output_datatype", TensorProto.FLOAT)
        require(target == types[result], "type_unavailable", where, "MelWeightMatrix output_datatype must match the result.")
        demand(output, (None, None))
        return

    compact = leaf in ("i4", "u4", "i2", "u2") or leaf.startswith(("f8", "f4"))
    require(types[source] == types[result] and (op == "TensorScatter" or not compact),
            "type_unavailable", where, "The dense native geometry profile must preserve the element type.")
    if op == "AffineGrid":
        require(real and rank == 3 and result_rank in (4, 5), "shape_unavailable", where,
                "AffineGrid expects batched homogeneous 2D or 3D transforms.")
        spatial = result_rank - 2
        demand(shape, (None, spatial, spatial + 1))
        demand(shapes[node.input[1]], (result_rank,))
        demand(output, (shape[0], *([None] * spatial), spatial))
    elif op == "CenterCropPad":
        axes = attrs.get("axes", list(range(rank)))
        require(all(-rank <= a < rank for a in axes), "shape_unavailable", where, "Crop axes are outside the tensor.")
        axes = {a % rank for a in axes}
        require(len(axes) == len(attrs.get("axes", range(rank))), "shape_unavailable", where, "Repeated crop axis.")
        demand(shapes[node.input[1]], (len(axes),))
        demand(output, tuple(None if i in axes else n for i, n in enumerate(shape)))
    elif op == "Col2Im":
        require(rank == 3 and 3 <= result_rank <= 16, "shape_unavailable", where, "Unsupported input or output rank for Col2Im.")
        spatial = result_rank - 2
        demand(shapes[node.input[1]], (spatial,))
        demand(shapes[node.input[2]], (spatial,))
        demand(output, (shape[0], *([None] * (result_rank - 1))))
    elif op == "MaxUnpool":
        require(real and 3 <= rank <= 16, "shape_unavailable", where, "MaxUnpool expects N, C and spatial axes.")
        demand(shapes[node.input[1]], shape)
        demand(output, (*shape[:2], *([None] * (rank - 2))))
        if len(node.input) > 2 and node.input[2]:
            demand(shapes[node.input[2]], (rank,))
    elif op == "RoiAlign":
        require(real and rank == 4 and types[node.input[1]] == types[source],
                "type_unavailable", where, "ROI Align expects NCHW data and coordinates of the same real type.")
        rois = shapes[node.input[1]]
        demand(rois, (None, 4))
        demand(shapes[node.input[2]], (rois[0],))
        demand(output, (rois[0], shape[1], attrs.get("output_height", 1), attrs.get("output_width", 1)))
    elif op == "RotaryEmbedding":
        cos, sin = node.input[1:3]
        require(rank in (3, 4) and types[cos] == types[sin] == types[source] and real,
                "type_unavailable", where, "RotaryEmbedding needs matching real data and caches with rank three or four.")
        heads = attrs.get("num_heads")
        rotation = attrs.get("rotary_embedding_dim", 0)
        require(attrs.get("interleaved", 0) in (0, 1) and rotation >= 0 and rotation % 2 == 0,
                "attribute_unavailable", where, "Rotary embedding dimension must be even and interleaved must be Boolean.")
        if rank == 3:
            require(heads is not None and heads > 0 and (shape[2] is None or shape[2] % (2 * heads) == 0),
                    "shape_unavailable", where, "Rank-three RotaryEmbedding requires an even head size and a valid num_heads.")
            head_size = None if shape[2] is None else shape[2] // heads
        else:
            head_size = shape[3]
        require(head_size is None or (head_size % 2 == 0 and rotation <= head_size),
                "shape_unavailable", where, "Invalid RotaryEmbedding dimensions.")
        half = rotation // 2 if rotation else (None if head_size is None else head_size // 2)
        sequence = shape[1] if rank == 3 else shape[2]
        if len(node.input) == 4 and node.input[3]:
            demand(shapes[node.input[3]], (shape[0], sequence))
            demand(shapes[cos], (None, half))
        else:
            demand(shapes[cos], (shape[0], sequence, half))
        demand(shapes[sin], shapes[cos])
        demand(output, shape)
    elif op == "Det":
        require(real and 2 <= rank <= 16, "shape_unavailable", where, "Det requires square real matrices.")
        demand(shape[-1:], shape[-2:-1])
        demand(output, shape[:-2])
    elif op == "LRN":
        require(real and 2 <= rank <= 16, "shape_unavailable", where, "LRN requires a channel axis.")
        require(attrs["size"] > 0, "attribute_unavailable", where, "LRN size must be positive.")
        demand(output, shape)
    elif op == "MaxRoiPool":
        require(real and rank == 4 and types[node.input[1]] == types[source],
                "type_unavailable", where, "MaxRoiPool expects NCHW data and RoIs of the same real type.")
        rois = shapes[node.input[1]]
        demand(rois, (None, 5))
        pool = attrs["pooled_shape"]
        require(len(pool) == 2 and all(0 < dim <= 0xffffffff for dim in pool),
                "attribute_unavailable", where, "MaxRoiPool requires two positive pooled dimensions.")
        scale = attrs.get("spatial_scale", 1.0)
        require(math.isfinite(scale) and scale > 0, "attribute_unavailable", where,
                "MaxRoiPool spatial_scale must be positive and finite.")
        demand(output, (rois[0], shape[1], *pool))
    elif op == "TensorScatter":
        update = node.input[1]
        require(types[update] == types[source], "type_unavailable", where,
                "TensorScatter requires an update with the cache element type.")
        axis = attrs.get("axis", -2)
        require(2 <= rank <= 16 and -rank < axis < rank and axis != 0,
                "shape_unavailable", where, "TensorScatter axis must be a non-batch tensor axis.")
        axis %= rank
        patch = shapes[update]
        demand(patch, tuple(None if i == axis else n for i, n in enumerate(shape)))
        require(shape[axis] is None or patch[axis] is None or patch[axis] <= shape[axis],
                "shape_unavailable", where, "TensorScatter update exceeds the cache capacity.")
        if len(node.input) > 2 and node.input[2]:
            demand(shapes[node.input[2]], (shape[0],))
        demand(output, shape)
    else:
        historical = schema.since_version == 1
        require(rank == 4 if historical else rank > 0, "shape_unavailable", where,
                "Upsample v1 expects NCHW data. Later schemas expect at least one axis.")
        if len(node.input) > 1:
            demand(shapes[node.input[1]], (rank,))
            demand(output, (None,) * rank)
        else:
            scales = upsample_scales(attrs, schema.since_version)
            require(len(scales) == rank and all(math.isfinite(x) and x >= 1 for x in scales),
                    "shape_unavailable", where, "Upsample scales must be finite and at least one.")
            require(all(size is None or size * factor < 2**32 for size, factor in zip(shape, scales, strict=True)),
                    "shape_unavailable", where, "Upsample output dimension exceeds the native extent limit.")
            demand(output, tuple(None if size is None else math.floor(size * factor)
                                 for size, factor in zip(shape, scales, strict=True)))
        numeric = real or types[source] in COMPLEX_TYPES or leaf in (
            "i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64")
        require(attrs.get("mode") not in (b"linear", b"bilinear") or numeric, "type_unavailable", where,
                "Native linear Upsample requires numeric tensor cells.")


RECURRENT_OPS = {"RNN", "GRU", "LSTM"}
RECURRENT_INPUTS = ("data", "weight", "recurrent_weight", "bias", "sequence_lens", "initial_hidden")
EXPLICIT_RANDOM_SHAPE = {"RandomUniform", "RandomNormal"}
RANDOM_LIKE = {"RandomUniformLike", "RandomNormalLike"}
RANDOM_OPS = EXPLICIT_RANDOM_SHAPE | RANDOM_LIKE | {"Bernoulli", "Multinomial"}
DETECTION_OPS = {"NonMaxSuppression", "DeformConv"}
ML_DOMAIN = 'ai.onnx.ml'
ML_TENSOR_OPS = {'Binarizer': ('ml-binarizer', ('data',)), 'Normalizer': ('ml-normalizer', ('data',)), 'Scaler': ('ml-scaler', ('data',)), 'Imputer': ('ml-imputer', ('data',)), 'ArrayFeatureExtractor': ('ml-array-feature-extractor', ('data', 'indices'))}

ML_CATEGORY_OPS = {"LabelEncoder": ("ml-label-encoder", ("data",)),
                   "CategoryMapper": ("ml-category-mapper", ("data",)),
                   "OneHotEncoder": ("ml-one-hot-encoder", ("data",))}
ML_TENSOR_OPS.update(ML_CATEGORY_OPS)

ML_LINEAR_OPS = {"LinearRegressor": ("ml-linear-regressor", ("data",)),
                 "LinearClassifier": ("ml-linear-classifier", ("data",))}
ML_TENSOR_OPS.update(ML_LINEAR_OPS)

ML_TENSOR_OPS["FeatureVectorizer"] = ("ml-feature-vectorizer", ("data",))

ML_TREE_OPS = {'TreeEnsemble': ('ml-tree-ensemble', ('data',)), 'TreeEnsembleRegressor': ('ml-tree-ensemble-regressor', ('data',)), 'TreeEnsembleClassifier': ('ml-tree-ensemble-classifier', ('data',))}
ML_TENSOR_OPS.update(ML_TREE_OPS)
ML_SVM_OPS = {'SVMRegressor': ('ml-svm-regressor', ('data',)), 'SVMClassifier': ('ml-svm-classifier', ('data',))}
ML_TENSOR_OPS.update(ML_SVM_OPS)
RUNTIME_SHAPED_ML = MAP_OPERATIONS.keys() | ML_TENSOR_OPS.keys()

TRAINING_DOMAIN = "ai.onnx.preview.training"
TRAINING_REAL_TYPES = {TensorProto.FLOAT, TensorProto.DOUBLE}
TRAINING_OPTIMIZERS = {
    "Adagrad": ("training-adagrad", ("data", "gradient", "accumulator"), ("result", "next_accumulator")),
    "Adam": ("training-adam", ("data", "gradient", "momentum", "accumulator"),
             ("result", "next_momentum", "next_accumulator")),
    "Momentum": ("training-momentum", ("data", "gradient", "momentum"), ("result", "next_momentum")),
}


def training_optimizer_configuration(operator, version, where):
    schema = onnx.defs.get_schema(operator.op_type, version, TRAINING_DOMAIN)
    require(version == 1, "operator_schema", where, "The native optimizer contract uses preview training opset 1.")
    _, input_ports, output_ports = TRAINING_OPTIMIZERS[operator.op_type]
    count, remainder = divmod(len(operator.input) - 2, len(input_ports))
    require(count >= 1 and remainder == 0 and len(operator.output) == count * len(output_ports) and
            all(operator.input) and all(operator.output), "operator_schema", where,
            "The optimizer expects R, T and equally sized groups of parameters, gradients and state.")
    given = {a.name: a for a in operator.attribute}
    require(len(given) == len(operator.attribute) and
            all(k in schema.attributes and a.type == int(schema.attributes[k].type) for k, a in given.items()) and
            all(not a.required or k in given for k, a in schema.attributes.items()), "attribute_unavailable", where,
            "Unknown, duplicate, missing or incorrectly typed optimizer attribute.")
    options = {name: onnx.helper.get_attribute_value(given[name] if name in given else value.default_value)
               for name, value in schema.attributes.items()}
    require("mode" not in options or options["mode"] in (b"standard", b"nesterov"), "attribute_unavailable", where,
            "Momentum mode must be standard or nesterov.")
    require(all(math.isfinite(value) for value in options.values() if isinstance(value, float)),
            "attribute_unavailable", where, "A floating optimizer attribute needs a finite editable literal.")
    return count, options


def training_optimizer_shapes(operator, version, shapes, types, where):
    from numpy import broadcast_shapes

    count, _ = training_optimizer_configuration(operator, version, where)
    rate, step, *groups = operator.input
    require(types.get(rate) in TRAINING_REAL_TYPES and types.get(step) == TensorProto.INT64 and
            shapes.get(rate) == shapes.get(step) == (), "type_unavailable", where,
            "R must be a FLOAT or DOUBLE scalar and T an INT64 scalar.")
    for index in range(count):
        x, g, *states = groups[index::count]
        inputs = (x, g, *states)
        require(all(types.get(key) in TRAINING_REAL_TYPES for key in inputs), "type_unavailable", where,
                "Optimizer parameters, gradients and state need native FLOAT or DOUBLE carriers.")
        require(all(shapes.get(key) is not None and None not in shapes[key] for key in inputs),
                "shape_unavailable", where, "Optimizer groups need fixed tensor extents.")
        try:
            gradient = broadcast_shapes(shapes[x], shapes[g])
            state_shapes = [broadcast_shapes(gradient, shapes[state]) for state in states]
            updated = broadcast_shapes(shapes[x], *state_shapes)
        except ValueError as error:
            raise ImportRefusal("broadcast_unavailable", where, "Incompatible optimizer group extents.") from error
        expected = [(types[x], updated), *[(types[s], shape) for s, shape in zip(states, state_shapes, strict=True)]]
        for key, (leaf, dims) in zip(operator.output[index::count], expected, strict=True):
            require(types.get(key) == leaf and shapes.get(key) == dims, "shape_unavailable", where,
                    f"Optimizer result {key!r} must match its state type and broadcast shape.")


SELECTION_OPS = {
    **ML_TENSOR_OPS,
    "TfIdfVectorizer": ("tf-idf-vectorizer", ("data",)),
    "NonMaxSuppression": ("non-max-suppression", ("boxes", "scores", "max_output_boxes_per_class",
                                                 "iou_threshold", "score_threshold")),
    "DeformConv": ("deform-conv", ("data", "weight", "offset", "bias", "mask")),
    "RandomUniform": ("random-uniform", ()),
    "RandomNormal": ("random-normal", ()),
    "RandomUniformLike": ("random-uniform-like", ("data",)),
    "RandomNormalLike": ("random-normal-like", ("data",)),
    "Bernoulli": ("bernoulli", ("data",)),
    "Multinomial": ("multinomial", ("data",)),
    "RNN": ("rnn", RECURRENT_INPUTS),
    "GRU": ("gru", RECURRENT_INPUTS),
    "LSTM": ("lstm", (*RECURRENT_INPUTS, "initial_cell", "peepholes")),
    "BitCast": ("bit-cast", ("data",)),
    "DequantizePacked": ("dequantize-packed", ("data",)),
    "GeGLU": ('geglu', ('data', 'other')),
    "GroupedMatMul": ('grouped-mat-mul', ('data', 'weights', 'group_indices', 'bias')),
    "LogCumSumExp": ('log-cum-sum-exp', ('data',)),
    "Pack": ("pack", ('data',)),
    "Unpack": ("unpack", ('data', 'count')),
    "Compress": ("compress", ("data", "condition")),
    "NonZero": ("nonzero", ("data",)),
    "OneHot": ("one-hot", ("indices", "depth", "values")),
    "Range": ("range", ("start", "limit", "delta")),
    "Unique": ("unique", ("data",)),
    "Dropout": ("dropout", ("data", "ratio", "training_mode")),
    "CausalConvWithState": ("causal-conv-with-state", ("data", "weight", "bias", "past_state")),
    "LinearAttention": ("linear-attention", ("query", "key", "value", "past_state", "decay", "beta")),
}
SELECTION_SCHEMAS = {
    **dict.fromkeys(ML_TENSOR_OPS, (1,)),
    **{'TreeEnsemble': (5,), 'TreeEnsembleRegressor': (1, 3, 5), 'TreeEnsembleClassifier': (1, 3, 5)},
    "LabelEncoder": (1, 2, 4),
    "TfIdfVectorizer": (9,),
    "NonMaxSuppression": (10, 11), "DeformConv": (19, 22),
    **{op: (1, 22) for op in EXPLICIT_RANDOM_SHAPE | RANDOM_LIKE},
    "Bernoulli": (15, 22), "Multinomial": (7, 22),
    "RNN": (1, 7, 14, 22),
    "GRU": (1, 3, 7, 14, 22),
    "LSTM": (1, 7, 14, 22),
    "DequantizePacked": (29,), "Pack": (29,), "Unpack": (29,),
    "GeGLU": (29,),
    "GroupedMatMul": (29,),
    "LogCumSumExp": (29,),
    "BitCast": (26,), "Compress": (9, 11, 28), "NonZero": (9, 13),
    "OneHot": (9, 11, 28), "Range": (11, 27), "Unique": (11, 28), "Dropout": (1, 6, 7, 10, 12, 13, 22),
    "CausalConvWithState": (27,29), "LinearAttention": (27,29),
}
SELECTION_OUTPUTS = {
    "LinearClassifier": ("labels", "result"),
    "TreeEnsembleClassifier": ("labels", "result"),
    "SVMClassifier": ("labels", "result"),
    "RNN": ("result", "hidden_state"),
    "GRU": ("result", "hidden_state"),
    "LSTM": ("result", "hidden_state", "cell_state"),
    "Unique": ("result", "indices", "inverse_indices", "counts"),
    "CausalConvWithState": ("result", "present_state"), "LinearAttention": ("result", "present_state", "states"),
}
SELECTION_OPTIONAL_INPUTS = {"GroupedMatMul", "Dropout", "CausalConvWithState", "LinearAttention"} | RECURRENT_OPS | DETECTION_OPS


def selection_ports(node, schema, where):
    attrs = {a.name: a for a in node.attribute}
    required_inputs = sum(f.option == onnx.defs.OpSchema.FormalParameterOption.Single for f in schema.inputs)
    required_outputs = (index for index, formal in enumerate(schema.outputs)
                        if formal.option == onnx.defs.OpSchema.FormalParameterOption.Single)
    inputs_valid = (schema.min_input <= len(node.input) <= schema.max_input and all(node.input[:required_inputs])
                    if node.op_type in SELECTION_OPTIONAL_INPUTS else len(node.input) == len(schema.inputs) and all(node.input))
    if node.op_type == "FeatureVectorizer":
        inputs_valid = schema.min_input <= len(node.input) <= MAX_TENSOR_NODE_ARITY and all(node.input)
    require(schema.since_version in SELECTION_SCHEMAS[node.op_type] and inputs_valid and
             schema.min_output <= len(node.output) <= schema.max_output and
             all(index < len(node.output) and node.output[index] for index in required_outputs),
            "operator_schema", where, "Unexpected selection operator version or arity.")
    supplied = [value for value in node.output if value]
    require(len(supplied) == len(set(supplied)), "operator_schema", where, "Repeated selection output.")
    if node.op_type in RECURRENT_OPS:
        require(supplied, "operator_schema", where, "At least one recurrent output must be named.")
    require(len(attrs) == len(node.attribute) and
            all(k in schema.attributes and a.type == schema.attributes[k].type for k, a in attrs.items()) and
            all(not a.required or k in attrs for k, a in schema.attributes.items()),
            "attribute_unavailable", where, "Unexpected selection attribute.")
    if node.op_type in RECURRENT_OPS and "output_sequence" in attrs:
        mode = attrs["output_sequence"].i
        require(mode in (0, 1), "attribute_unavailable", where, "output_sequence must be zero or one.")
        require(not mode or node.output[0], "operator_schema", where,
                "The recurrent sequence output is required when output_sequence is one.")
    if node.op_type == "Dropout":
        if "ratio" in attrs:
            require(0.0 <= attrs["ratio"].f < 1.0, "attribute_unavailable", where,
                    "Dropout ratio must be in [0, 1).")
        if schema.since_version < 7 and len(node.output) > 1 and node.output[1]:
            test = attrs.get("is_test")
            require(test is None or not test.i, "operator_schema", where,
                    "This historical Dropout schema leaves its mask undefined in test mode.")
    if node.op_type == "CausalConvWithState":
        if "activation" in attrs:
            require(attrs["activation"].s in (b"none", b"silu", b"swish"), "attribute_unavailable", where,
                    "Causal convolution activation must be none, silu or swish.")
        if "dilation" in attrs:
            require(attrs["dilation"].i >= 1, "attribute_unavailable", where,
                    "Causal convolution dilation must be positive.")
    if node.op_type == "LinearAttention":
        mode = attrs["update_rule"].s if "update_rule" in attrs else b"gated_delta"
        require(mode in (b"linear", b"gated", b"delta", b"gated_delta"), "attribute_unavailable", where,
                "Invalid linear attention update rule.")
        have_decay = len(node.input) > 4 and bool(node.input[4])
        have_beta = len(node.input) > 5 and bool(node.input[5])
        require(have_decay == (mode in (b"gated", b"gated_delta")) and
                have_beta == (mode in (b"delta", b"gated_delta")), "operator_schema", where,
                "Linear attention decay and beta inputs must match the update rule.")
        q_heads, kv_heads = attrs["q_num_heads"].i, attrs["kv_num_heads"].i
        require(0 < kv_heads <= q_heads <= 0xFFFFFFFF and q_heads % kv_heads == 0,
                "attribute_unavailable", where, "Query heads must be a positive multiple of key/value heads.")
        value_heads = attrs["v_num_heads"].i if "v_num_heads" in attrs else 0
        require(0 <= value_heads <= 0xFFFFFFFF and
                (not value_heads or (q_heads == kv_heads and value_heads % kv_heads == 0)),
                "attribute_unavailable", where,
                "Value heads must be zero or a multiple of key heads when query and key head counts match.")
    if "sorted" in attrs:
        require(attrs["sorted"].i in (0, 1), "attribute_unavailable", where, "Unique sorted must be zero or one.")
    if "stash_type" in attrs:
        require(attrs["stash_type"].i in (TensorProto.FLOAT, TensorProto.DOUBLE), "attribute_unavailable", where,
                "Range intermediate precision must be FLOAT or DOUBLE.")


def ml_linear_attributes(node, where):
    attrs = view_attributes(node)
    mode = attrs.get("post_transform", b"NONE")
    require(mode in (b"NONE", b"LOGISTIC", b"SOFTMAX", b"SOFTMAX_ZERO", b"PROBIT"),
            "attribute_unavailable", where, "Unknown linear model score transform.")
    weights = attrs.get("coefficients", [])
    bias = attrs.get("intercepts", [])
    require(0 < len(weights) <= 4096 and len(bias) <= 4096,
            "attribute_unavailable", where, "Expected a nonempty editable coefficient table.")
    options = [
        ("coefficients", TensorProto.FLOAT, weights, "coefficients"),
        ("post_transform", TensorProto.STRING, mode, "post_transform"),
    ]
    if bias:
        options.append(("intercepts", TensorProto.FLOAT, bias, "intercepts"))
    labels = None
    if node.op_type == "LinearRegressor":
        count = attrs.get("targets", 1)
        require(0 < count <= 4096, "attribute_unavailable", where, "Expected a positive target count.")
        options.append(("targets", TensorProto.INT64, count, "targets"))
    else:
        strings = "classlabels_strings" in attrs
        integers = "classlabels_ints" in attrs
        require(strings != integers, "attribute_unavailable", where, "Expected one class label table.")
        name = "classlabels_strings" if strings else "classlabels_ints"
        labels = TensorProto.STRING if strings else TensorProto.INT64
        values = attrs[name]
        count = len(values)
        require(0 < count <= 4096 and attrs.get("multi_class", 0) in (0, 1),
                "attribute_unavailable", where, "Expected an editable label table and a valid multi_class flag.")
        options.extend([("class_labels", labels, values, name),
                        ("multi_class", TensorProto.BOOL, bool(attrs.get("multi_class", 0)), "multi_class")])
    return count, labels, options


def ml_linear_shapes(node, shapes, types, where, version):
    selection_ports(node, onnx.defs.get_schema(node.op_type, version, ML_DOMAIN), where)
    src, = node.input
    dims = shapes[src]
    require(dims is not None and len(dims) in (1, 2) and dims[-1] is not None and dims[-1] > 0,
            "shape_unavailable", where, "A linear model expects [C] or [N,C] with a fixed positive C.")
    require(types[src] in (TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.INT32, TensorProto.INT64),
            "type_unavailable", where, "A linear model expects FLOAT, DOUBLE, INT32 or INT64.")
    count, labels, options = ml_linear_attributes(node, where)
    attrs = {name: value for name, _, value, _ in options}
    weights, width = len(attrs["coefficients"]), dims[-1]
    require(weights % width == 0, "shape_unavailable", where, "Coefficient rows must match the feature count.")
    rows = weights // width
    require(rows == count or labels is not None and rows == 1 and count == 2,
            "shape_unavailable", where, "Expected one coefficient row per target or a single binary classifier row.")
    require("intercepts" not in attrs or len(attrs["intercepts"]) == rows,
            "shape_unavailable", where, "Expected one intercept per coefficient row.")
    batch = dims[0] if len(dims) == 2 else 1
    scores = (TensorProto.FLOAT, (batch, count))
    return (scores,) if labels is None else ((labels, (batch,)), scores)


def ml_category_options(node, schema, leaf, where):
    """Translate ONNX attributes into the native, editable category connectors."""
    attrs = view_attributes(node)
    op = node.op_type
    version = schema.since_version
    string, integer = TensorProto.STRING, TensorProto.INT64
    floats = (TensorProto.FLOAT, TensorProto.DOUBLE)
    legacy_types = (string, integer, TensorProto.FLOAT)
    label_types = (*legacy_types, TensorProto.INT16, TensorProto.INT32, TensorProto.DOUBLE)

    def option(port, dtype, value, attr):
        return port, dtype, value, attr

    def select(names, required=True):
        found = [name for name in names if name in attrs]
        require(len(found) == 1 or (not required and not found), "attribute_unavailable", where,
                "Expected a single matching category attribute from " + ", ".join(names) + ".")
        return found[0] if found else None

    if op == "OneHotEncoder":
        name = select(("cats_strings", "cats_int64s"))
        require(leaf in (*legacy_types, TensorProto.INT32, TensorProto.DOUBLE)
                and (leaf == string) == (name == "cats_strings"), "type_unavailable", where,
                "String inputs need string categories; numeric inputs need INT64 categories.")
        values = attrs[name]
        zeros = attrs.get("zeros", 1)
        require(zeros in (0, 1), "attribute_unavailable", where, "zeros must be zero or one.")
        return TensorProto.FLOAT, [
            option("categories", string if leaf == string else integer, values, name),
            option("zeros", TensorProto.BOOL, bool(zeros), "zeros"),
        ]

    if op == "CategoryMapper" or version == 1:
        require(leaf in (string, integer), "type_unavailable", where, "Expected STRING or INT64 categories.")
        names = "cats_strings" if op == "CategoryMapper" else "classes_strings"
        require(names in attrs, "attribute_unavailable", where, f"Missing {names}.")
        strings = attrs[names]
        integers = attrs.get("cats_int64s") if op == "CategoryMapper" else list(range(len(strings)))
        require(integers is not None and len(integers) == len(strings), "attribute_unavailable", where,
                "The integer and string category tables must have the same length.")
        require(len(strings) <= 4096, "shape_unavailable", where, "Category table exceeds the editable literal limit.")
        numbers = "cats_int64s" if op == "CategoryMapper" else names
        key_attr, value_attr = (names, numbers) if leaf == string else (numbers, names)
        keys, values = (strings, integers) if leaf == string else (integers, strings)
        out = integer if leaf == string else string
        defaults = ("default_int64", "default_string")
        fallback_attr = defaults[0] if out == integer else defaults[1]
        require(select(defaults, required=False) in (None, fallback_attr), "attribute_unavailable", where,
                "The category fallback must match the output type.")
        return out, [
            option("keys", leaf, keys, key_attr),
            option("values", out, values, value_attr),
            option("fallback", out, attrs.get(fallback_attr, -1 if out == integer else b"_Unused"), fallback_attr),
        ]

    def table(prefix):
        candidates = {f"{prefix}_strings": string, f"{prefix}_int64s": integer,
                      f"{prefix}_floats": TensorProto.FLOAT}
        if version >= 4:
            candidates[f"{prefix}_tensor"] = None
        name = select(candidates)
        value = attrs[name]
        dtype = candidates[name]
        if dtype is None:
            dtype = value.data_type
            require(dtype in label_types and len(value.dims) == 1 and value.dims[0] <= 4096,
                    "attribute_unavailable", where, "Expected a supported one-dimensional category tensor.")
            value = numpy_helper.to_array(value).tolist()
        require(len(value) <= 4096, "shape_unavailable", where, "Category table exceeds the editable literal limit.")
        return name, dtype, value

    key_attr, key_type, keys = table("keys")
    value_attr, out, values = table("values")
    require(len(keys) == len(values), "attribute_unavailable", where,
            "The category keys and values must have the same length.")
    require(key_type == leaf, "type_unavailable", where, "The category key type must match the input type.")
    defaults = {"default_string": string, "default_int64": integer, "default_float": TensorProto.FLOAT}
    if version >= 4:
        defaults["default_tensor"] = None
    default_attr = select(defaults, required=False)
    if default_attr == "default_tensor":
        value = attrs[default_attr]
        require(value.data_type == out and tuple(value.dims) == (1,), "attribute_unavailable", where,
                "The fallback tensor must be a one-element vector matching the value type.")
        fallback = numpy_helper.to_array(value).item()
    elif default_attr:
        require(defaults[default_attr] == out, "attribute_unavailable", where, "The category fallback must match the output type.")
        fallback = attrs[default_attr]
    else:
        fallback = b"_Unused" if out == string else -0.0 if out in floats else -1
    options = [
        option("keys", leaf, keys, key_attr),
        option("values", out, values, value_attr),
        option("fallback", out, fallback, default_attr),
    ]
    if version == 2:
        options.append(option("bitwise_keys", TensorProto.BOOL, True, None))
    return out, options


def ml_feature_widths(node, where):
    widths = view_attributes(node).get("inputdimensions", [])
    require(len(widths) == len(node.input) and 1 <= len(widths) <= MAX_TENSOR_NODE_ARITY and
            all(0 <= width <= 0xffffffff for width in widths) and sum(widths) <= 0xffffffff,
            "attribute_unavailable", where, "FeatureVectorizer needs one nonnegative width per input.")
    return widths


def ml_feature_shape(node, shapes, types, where):
    widths = ml_feature_widths(node, where)
    leaf = types[node.input[0]]
    require(leaf in (TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.INT32, TensorProto.INT64) and
            all(types[key] == leaf for key in node.input), "type_unavailable", where,
            "FeatureVectorizer inputs must share one FLOAT, DOUBLE, INT32 or INT64 type.")
    batches = set()
    for key in node.input:
        dims = shapes[key]
        require(dims is not None and len(dims) in (1, 2), "shape_unavailable", where,
                "FeatureVectorizer expects input shapes [C] or [N,C].")
        batch = dims[0] if len(dims) == 2 else 1
        if batch is not None:
            batches.add(batch)
    require(len(batches) <= 1, "shape_unavailable", where,
            "FeatureVectorizer inputs must have equal batch lengths.")
    return TensorProto.FLOAT, (next(iter(batches), None), sum(widths))


from collections import defaultdict
from dataclasses import dataclass
import math

from onnx import TensorProto, helper, numpy_helper


TREE_AGGREGATES = ("AVERAGE", "SUM", "MIN", "MAX")
TREE_TRANSFORMS = ("NONE", "SOFTMAX", "LOGISTIC", "SOFTMAX_ZERO", "PROBIT")
TREE_BRANCH_MODES = ("BRANCH_LEQ", "BRANCH_LT", "BRANCH_GTE", "BRANCH_GT", "BRANCH_EQ", "BRANCH_NEQ")
TREE_FLOATS = (TensorProto.FLOAT16, TensorProto.FLOAT, TensorProto.DOUBLE)


@dataclass(frozen=True)
class TreeBranch:
    feature: int
    mode: int
    yes: int
    no: int
    missing: int
    threshold: float
    members: tuple = ()


@dataclass(frozen=True)
class TreeParameters:
    targets: int
    aggregate: int
    transform: int
    roots: tuple
    branches: tuple
    leaves: tuple
    base: tuple
    label_type: int | None = None
    labels: tuple = ()

    def descriptor(self):
        votes = [vote for leaf in self.leaves for vote in leaf]
        indices = [1, self.targets, self.aggregate, self.transform,
                   len(self.roots), len(self.branches), len(self.leaves), len(votes), *self.roots]
        for node in self.branches:
            indices.extend((node.feature, node.mode, node.yes, node.no, node.missing, len(node.members)))
        indices.extend(len(leaf) for leaf in self.leaves)
        indices.extend(target for target, _ in votes)
        values = [branch.threshold for branch in self.branches] + [weight for _, weight in votes] + list(self.base)
        values.extend(member for branch in self.branches for member in branch.members)
        return indices, values

    def validate(self, features):
        if not self.roots or not self.leaves or self.targets < 1 or len(self.base) != self.targets:
            raise ValueError("The forest must have a root, a leaf and a positive target count.")
        for leaf in self.leaves:
            if any(not 0 <= target < self.targets for target, _ in leaf):
                raise ValueError("A leaf vote targets a class or output outside the declared range.")
        parents = [0 for _ in self.branches]
        for root in self.roots:
            self.check_ref(root)
        for branch in self.branches:
            if not 0 <= branch.feature < features:
                raise ValueError(f"Feature {branch.feature} is outside the input width {features}.")
            if not 0 <= branch.mode <= 6 or branch.missing not in (0, 1):
                raise ValueError("Invalid comparison mode or missing value direction.")
            for child in (branch.yes, branch.no):
                self.check_ref(child)
                if child >= 0:
                    parents[child] += 1
        ready = [index for index, count in enumerate(parents) if count == 0]
        for index in ready:
            node = self.branches[index]
            for child in (node.yes, node.no):
                if child >= 0:
                    parents[child] -= 1
                    if not parents[child]:
                        ready.append(child)
        if len(ready) != len(parents):
            raise ValueError("The forest contains a cycle.")
        return self

    def check_ref(self, ref):
        if not -len(self.leaves) <= ref < len(self.branches):
            raise ValueError("A branch references an unknown node or leaf.")


def tree_attr_tensor(attrs, name, allowed_types):
    value = attrs[name]
    if not isinstance(value, TensorProto) or value.data_type not in allowed_types or len(value.dims) != 1:
        raise ValueError(f"{name} must be a rank 1 tensor with the declared element type.")
    return numpy_helper.to_array(value).tolist()


def tree_attr_numbers(attrs, name):
    alternate = f"{name}_as_tensor"
    if alternate in attrs:
        if name in attrs:
            raise ValueError(f"Supply {name} or {alternate} once.")
        return tree_attr_tensor(attrs, alternate, TREE_FLOATS)
    return attrs.get(name, ())


def tree_equal_lengths(count, **vectors):
    for name, vector in vectors.items():
        if len(vector) != count:
            raise ValueError(f"{name} has {len(vector)} values, expected {count}.")


def tree_flags(attrs, name, count, required=False):
    flags = attrs[name] if required else attrs.get(name, [0] * count)
    tree_equal_lengths(count, **{name: flags})
    if any(flag not in (0, 1) for flag in flags):
        raise ValueError(f"{name} must contain only 0 or 1.")
    return flags


def tree_memberships(attrs, modes, dtype):
    groups = []
    current = []
    if "membership_values" in attrs:
        for value in tree_attr_tensor(attrs, "membership_values", (dtype,)):
            if math.isnan(value):
                groups.append(tuple(sorted(set(current))))
                current = []
            else:
                current.append(value)
    if current or len(groups) != modes.count(6):
        raise ValueError("membership_values must delimit one set with NaN for every BRANCH_MEMBER in node order.")
    cursor = iter(groups)
    return [next(cursor) if mode == 6 else () for mode in modes]


def tree_from_modern(attrs, dtype, parameter_budget):
    modes = tree_attr_tensor(attrs, "nodes_modes", (TensorProto.UINT8,))
    if any(not 0 <= mode <= 6 for mode in modes):
        raise ValueError("Invalid comparison mode.")
    splits = tree_attr_tensor(attrs, "nodes_splits", (dtype,))
    features, yes, no = (attrs[key] for key in ("nodes_featureids", "nodes_truenodeids", "nodes_falsenodeids"))
    size = len(modes)
    tree_equal_lengths(size, nodes_splits=splits, nodes_featureids=features, nodes_truenodeids=yes, nodes_falsenodeids=no)
    if "nodes_hitrates" in attrs:
        tree_equal_lengths(size, nodes_hitrates=tree_attr_tensor(attrs, "nodes_hitrates", (dtype,)))
    yes_leaf = tree_flags(attrs, "nodes_trueleafs", size, required=True)
    no_leaf = tree_flags(attrs, "nodes_falseleafs", size, required=True)
    missing = tree_flags(attrs, "nodes_missing_value_tracks_true", size)
    targets = attrs.get("n_targets")
    leaf_targets = attrs["leaf_targetids"]
    if targets is None:
        targets = max(leaf_targets, default=-1) + 1
    weights = tree_attr_tensor(attrs, "leaf_weights", (dtype,))
    tree_equal_lengths(len(leaf_targets), leaf_weights=weights)
    roots = attrs["tree_roots"]
    aggregate, transform = attrs.get("aggregate_function", 1), attrs.get("post_transform", 0)
    if not 0 <= aggregate < len(TREE_AGGREGATES) or not 0 <= transform < len(TREE_TRANSFORMS):
        raise ValueError("Invalid aggregate_function or post_transform.")
    if not 0 < targets <= parameter_budget:
        raise ValueError("n_targets exceeds the forest parameter budget or is not positive.")
    if any(not 0 <= root < size for root in roots):
        raise ValueError("A tree_roots entry references an unknown node.")
    memberships = tree_memberships(attrs, modes, dtype)
    compact_ids = {}
    leaf_branches = {}
    for i, (left, right) in enumerate(zip(yes, no, strict=True)):
        if not 0 <= left < (len(weights) if yes_leaf[i] else size) or not 0 <= right < (len(weights) if no_leaf[i] else size):
            raise ValueError("A branch references an unknown node or leaf.")
        if yes_leaf[i] and no_leaf[i] and left == right:
            leaf_branches[i] = -1 - left
        else:
            compact_ids[i] = len(compact_ids)

    def ref(node, is_leaf):
        return -1 - node if is_leaf else (leaf_branches[node] if node in leaf_branches else compact_ids[node])

    branches = tuple(TreeBranch(features[i], modes[i], ref(yes[i], yes_leaf[i]), ref(no[i], no_leaf[i]),
                                missing[i], 0.0 if modes[i] == 6 else splits[i], memberships[i])
                     for i in compact_ids)
    leaves = tuple(((target, weight),) for target, weight in zip(leaf_targets, weights, strict=True))
    return TreeParameters(targets, aggregate, transform, tuple(ref(node, 0) for node in roots), branches, leaves,
                          (0.0,) * targets)


def tree_from_legacy(attrs, classifier, parameter_budget):
    tree_ids, node_ids, features, modes, yes, no = (attrs[f"nodes_{key}"] for key in
        ("treeids", "nodeids", "featureids", "modes", "truenodeids", "falsenodeids"))
    splits = tree_attr_numbers(attrs, "nodes_values")
    missing = tree_flags(attrs, "nodes_missing_value_tracks_true", len(tree_ids))
    tree_equal_lengths(len(tree_ids), nodes_nodeids=node_ids, nodes_featureids=features, nodes_modes=modes,
                       nodes_truenodeids=yes, nodes_falsenodeids=no, nodes_values=splits)
    hitrates = tree_attr_numbers(attrs, "nodes_hitrates")
    if len(hitrates):
        tree_equal_lengths(len(tree_ids), nodes_hitrates=hitrates)
    label_type = None
    labels = ()
    if classifier:
        names = attrs.get("classlabels_strings", ())
        ids = attrs.get("classlabels_int64s", ())
        if bool(names) == bool(ids):
            raise ValueError("Supply exactly one nonempty list of class labels.")
        label_type = TensorProto.STRING if names else TensorProto.INT64
        labels = tuple(name.decode("utf-8") for name in names) if names else tuple(ids)
    prefix = "class" if classifier else "target"
    targets = len(labels) if classifier else attrs.get("n_targets", 0)
    if not 0 < targets <= parameter_budget:
        raise ValueError("The target count exceeds the forest parameter budget or is not positive.")
    base = tree_attr_numbers(attrs, "base_values")
    if len(base):
        tree_equal_lengths(targets, base_values=base)
    else:
        base = (0.0,) * targets
    aggregate = TREE_AGGREGATES.index(attrs.get("aggregate_function", b"SUM").decode("ascii"))
    transform = TREE_TRANSFORMS.index(attrs.get("post_transform", b"NONE").decode("ascii"))

    nodes = tuple(zip(tree_ids, node_ids, strict=True))
    if len(set(nodes)) != len(nodes) or any(t < 0 or n < 0 for t, n in nodes):
        raise ValueError("Legacy trees must have unique nonnegative (tree id, node id) pairs.")
    node_refs = {}
    branch_count = leaf_count = 0
    for key, mode in zip(nodes, modes, strict=True):
        if mode == b"LEAF":
            leaf_count += 1
            node_refs[key] = -leaf_count
        else:
            node_refs[key] = branch_count
            branch_count += 1
    vote_trees, vote_nodes, vote_targets = (attrs.get(f"{prefix}_{key}", ()) for key in ("treeids", "nodeids", "ids"))
    weights = tree_attr_numbers(attrs, f"{prefix}_weights")
    tree_equal_lengths(len(weights), vote_treeids=vote_trees, vote_nodeids=vote_nodes, vote_targets=vote_targets)
    leaves = [[] for _ in range(leaf_count)]
    for tree, node, target, weight in zip(vote_trees, vote_nodes, vote_targets, weights, strict=True):
        key = (tree, node)
        if key not in node_refs or node_refs[key] >= 0:
            raise ValueError(f"Vote attributed to nonleaf node {node} of tree {tree}.")
        leaves[-1 - node_refs[key]].append((target, weight))
    tree_nodes = defaultdict(set)
    inbound = set()
    branches = []
    for tree, node in nodes:
        tree_nodes[tree].add(node)
    for i, (tree, node) in enumerate(nodes):
        if node_refs[tree, node] < 0:
            continue
        y, n = (tree, yes[i]), (tree, no[i])
        if y not in node_refs or n not in node_refs:
            raise ValueError(f"Node {node} of tree {tree} references a missing child.")
        inbound.update((y, n))
        branches.append(TreeBranch(features[i], TREE_BRANCH_MODES.index(modes[i].decode("ascii")),
                                   node_refs[y], node_refs[n], missing[i], splits[i]))
    roots = []
    for tree, group in sorted(tree_nodes.items()):
        possible = [node for node in group if (tree, node) not in inbound]
        if len(possible) != 1:
            raise ValueError(f"Tree {tree} must have exactly one root.")
        if not classifier and (min(group) != 0 or max(group) != len(group) - 1):
            raise ValueError(f"Regressor tree {tree} must number its nodes consecutively from zero.")
        roots.append(node_refs[tree, possible[0]])
    return TreeParameters(targets, aggregate, transform, tuple(roots), tuple(branches), tuple(map(tuple, leaves)),
                          tuple(base), label_type, labels)


def tree_parameters(node, dtype, features, parameter_budget):
    attrs = {item.name: helper.get_attribute_value(item) for item in node.attribute}
    if node.op_type == "TreeEnsemble":
        forest = tree_from_modern(attrs, dtype, parameter_budget)
    elif node.op_type in ("TreeEnsembleRegressor", "TreeEnsembleClassifier"):
        forest = tree_from_legacy(attrs, node.op_type == "TreeEnsembleClassifier", parameter_budget)
    else:
        raise ValueError(f"Unknown forest operator {node.op_type}.")
    forest.validate(features)
    if any(len(part) > parameter_budget for part in forest.descriptor()):
        raise ValueError("The encoded forest exceeds the tensor parameter budget.")
    return forest


def ml_tree_configuration(node, leaf, features, where):
    allowed = TREE_FLOATS if node.op_type == "TreeEnsemble" else (
        TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.INT32, TensorProto.INT64)
    require(leaf in allowed, "type_unavailable", where, "Unsupported input type for this tree ensemble schema.")
    try:
        return tree_parameters(node, leaf, features, 4096)
    except (ValueError, KeyError, TypeError, UnicodeError) as error:
        require(False, "attribute_unavailable", where, f"Invalid decision forest: {error}")


def ml_tree_shapes(node, shapes, types, where, version):
    schema = onnx.defs.get_schema(node.op_type, version, ML_DOMAIN)
    selection_ports(node, schema, where)
    data = node.input[0]
    dims = shapes[data]
    require(dims is not None and len(dims) == 2 and dims[1] is not None, "shape_unavailable", where,
            "The forest input must have rank two and a fixed feature count.")
    configuration = ml_tree_configuration(node, types[data], dims[1], where)
    result_leaf = types[data] if node.op_type == "TreeEnsemble" else TensorProto.FLOAT
    scores = (result_leaf, (dims[0], configuration.targets))
    return ((configuration.label_type, (dims[0],)), scores) if configuration.labels else (scores,)


SVM_KERNELS = ("LINEAR", "POLY", "RBF", "SIGMOID")
SVM_TRANSFORMS = ("NONE", "SOFTMAX", "LOGISTIC", "SOFTMAX_ZERO", "PROBIT")
SVM_INPUTS = (TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.INT32, TensorProto.INT64)


@dataclass(frozen=True)
class SvmParameters:
    config: tuple
    numeric: tuple
    label_type: int
    labels: tuple
    score_width: int


def svm_parameters(node, features, budget):
    attrs = {item.name: helper.get_attribute_value(item) for item in node.attribute}
    classifier = node.op_type == "SVMClassifier"
    coefficients = attrs.get("coefficients", [])
    rho = attrs.get("rho", [])
    vectors = attrs.get("support_vectors", [])
    literals = attrs.get("kernel_params", [0.0, 0.0, 0.0])
    kernel = SVM_KERNELS.index(attrs.get("kernel_type", b"LINEAR").decode("ascii"))
    transform = SVM_TRANSFORMS.index(attrs.get("post_transform", b"NONE").decode("ascii"))
    if len(literals) != 3 or not all(math.isfinite(value) for value in literals):
        raise ValueError("kernel_params must contain finite gamma, coef0 and degree.")
    gamma, offset, degree = literals
    if kernel == 1 and (degree != math.trunc(degree) or not 0 <= degree <= 32767):
        raise ValueError("A polynomial SVM needs a nonnegative integer degree.")
    degree = int(degree) if kernel == 1 else 0
    if features is None or features < 0:
        raise ValueError("The fixed input feature width is required.")

    labels, counts, probs_a, probs_b = (), (), (), ()
    label_type, classes, one_class = TensorProto.UNDEFINED, 0, 0
    if classifier:
        strings, integers = attrs.get("classlabels_strings"), attrs.get("classlabels_ints")
        if (strings is None) == (integers is None) or not (strings or integers):
            raise ValueError("Exactly one nonempty list of class labels is required.")
        if strings is not None:
            labels = tuple(value.decode("utf-8") for value in strings)
            label_type = TensorProto.STRING
        else:
            labels = tuple(integers)
            label_type = TensorProto.INT64
        classes = len(labels)
        counts = tuple(attrs.get("vectors_per_class", [0] * classes))
        if len(counts) != classes or any(value < 0 for value in counts):
            raise ValueError("vectors_per_class needs one nonnegative count per class.")
        supports = sum(counts)
        pairs = classes * (classes - 1) // 2
        if supports and not pairs:
            raise ValueError("A support-vector classifier needs at least two classes.")
        probs_a, probs_b = attrs.get("prob_a", ()), attrs.get("prob_b", ())
        if (probs_a or probs_b) and (len(probs_a) != pairs or len(probs_b) != pairs or not supports):
            raise ValueError("Both probability coefficient arrays must match the class-pair count.")
        coefficient_count = (classes - 1) * supports if supports else classes * features
        offsets = pairs if supports else 1
        score_width = classes if probs_a or not supports else max(2, pairs)
    else:
        one_class = attrs.get("one_class", 0)
        supports = attrs.get("n_supports", 0)
        if one_class not in (0, 1) or supports < 0:
            raise ValueError("Invalid one_class flag or support-vector count.")
        coefficient_count = supports if supports else features
        offsets, score_width = 1, 1

    if len(vectors) != supports * features:
        raise ValueError("support_vectors does not match the support count and feature width.")
    if len(coefficients) != coefficient_count or len(rho) != offsets:
        raise ValueError("coefficients or rho do not match the SVM dimensions.")
    config = (1, kernel if supports else 0, transform, one_class, supports, classes, int(bool(probs_a)), degree, *counts)
    numeric = (gamma, offset, *rho, *coefficients, *vectors, *probs_a, *probs_b)
    if max(len(config), len(numeric), classes * classes) > budget:
        raise ValueError("The SVM parameter budget is exceeded.")
    if not all(math.isfinite(value) for value in numeric):
        raise ValueError("The SVM model parameters must be finite.")
    return SvmParameters(config, numeric, label_type, labels, score_width)


def ml_svm_configuration(node, leaf, features, where):
    require(leaf in SVM_INPUTS, "type_unavailable", where, "Unsupported input type for this support vector machine.")
    try:
        return svm_parameters(node, features, 4096)
    except (ValueError, KeyError, TypeError, UnicodeError) as error:
        require(False, "attribute_unavailable", where, f"Invalid support vector machine: {error}")


def ml_svm_shapes(node, shapes, types, where, version):
    schema = onnx.defs.get_schema(node.op_type, version, ML_DOMAIN)
    selection_ports(node, schema, where)
    data = node.input[0]
    dims = shapes[data]
    require(dims is not None and len(dims) in (1, 2) and dims[-1] is not None, "shape_unavailable", where,
            "SVM data must be [features] or [batch, features], with a fixed feature count.")
    configuration = ml_svm_configuration(node, types[data], dims[-1], where)
    batch = dims[0] if len(dims) == 2 else 1
    scores = (TensorProto.FLOAT, (batch, configuration.score_width))
    return ((configuration.label_type, (batch,)), scores) if configuration.labels else (scores,)


def selection_options(node, version, leaf=None, where="", input_shape=None):
    attrs = {a.name: a.i for a in node.attribute}
    source = node.op_type
    options = []
    if source == "NonMaxSuppression":
        return [("center_point_box", TensorProto.BOOL, bool(attrs["center_point_box"]), "center_point_box")] \
            if "center_point_box" in attrs else []
    if node.domain == ML_DOMAIN:
        if source in ML_SVM_OPS:
            svm = ml_svm_configuration(node, leaf, input_shape[-1], where)
            ports = [("config", TensorProto.INT64, svm.config, ""),
                     ("values", TensorProto.DOUBLE, svm.numeric, "")]
            if svm.labels:
                ports.append(("class_labels", svm.label_type, svm.labels,
                              "classlabels_strings" if svm.label_type == TensorProto.STRING else "classlabels_ints"))
            return ports
        if source in ML_TREE_OPS:
            tree = ml_tree_configuration(node, leaf, input_shape[1], where)
            forest, values = tree.descriptor()
            ports = [("forest", TensorProto.INT64, forest, ""),
                     ("values", TensorProto.DOUBLE, values, "")]
            if tree.labels:
                ports.append(("class_labels", tree.label_type, tree.labels,
                              "classlabels_strings" if tree.label_type == TensorProto.STRING else "classlabels_int64s"))
            return ports
        if source == "FeatureVectorizer":
            return [("widths", TensorProto.INT64, ml_feature_widths(node, where), "inputdimensions")]
        if source in ML_LINEAR_OPS:
            return ml_linear_attributes(node, where)[2]
        if source in ML_CATEGORY_OPS:
            schema = onnx.defs.get_schema(source, version, ML_DOMAIN)
            return ml_category_options(node, schema, leaf, where)[1]
        formats = {"threshold": TensorProto.FLOAT, "norm": TensorProto.STRING,
                   "offset": TensorProto.FLOAT, "scale": TensorProto.FLOAT,
                   "imputed_value_floats": TensorProto.FLOAT, "replaced_value_float": TensorProto.FLOAT}
        return [(name, formats.get(name, TensorProto.INT64), value, name)
                for name, value in view_attributes(node).items()]
    if source == "TfIdfVectorizer":
        formats = {"mode": TensorProto.STRING, "pool_strings": TensorProto.STRING, "weights": TensorProto.FLOAT}
        return [(name, formats.get(name, TensorProto.INT64), value, name)
                for name, value in view_attributes(node).items()]
    if source == "DeformConv":
        return [(name, TensorProto.INT64, value, name) for name, value in view_attributes(node).items()]
    if source in RANDOM_OPS:
        values = view_attributes(node)
        formats = {"shape": TensorProto.INT64, "sample_size": TensorProto.INT64, "seed": TensorProto.FLOAT,
                   "low": TensorProto.FLOAT, "high": TensorProto.FLOAT,
                   "mean": TensorProto.FLOAT, "scale": TensorProto.FLOAT}
        options.extend((key, formats[key], values[key], key) for key in formats if key in values)
        if "dtype" in attrs:
            options.append(("prototype", attrs["dtype"], 0, "dtype"))
        return options
    if source in RECURRENT_OPS:
        formats = {
            "hidden_size": TensorProto.INT64, "direction": TensorProto.STRING, "layout": TensorProto.INT64,
            "activations": TensorProto.STRING, "activation_alpha": TensorProto.FLOAT,
            "activation_beta": TensorProto.FLOAT, "clip": TensorProto.FLOAT,
            "linear_before_reset": TensorProto.INT64, "input_forget": TensorProto.INT64,
        }
        return [(name, formats[name], value, name) for name, value in view_attributes(node).items()
                if name != "output_sequence"]
    if source == "Dropout":
        onnx_schema = onnx.defs.get_schema(source, version).since_version
        values = {a.name: a for a in node.attribute}
        if "ratio" in values:
            options.append(("ratio", TensorProto.FLOAT, values["ratio"].f, "ratio"))
        if onnx_schema < 7:
            options.append(("training_mode", TensorProto.BOOL, "is_test" not in values or not values["is_test"].i, "is_test"))
        if "seed" in values:
            options.append(("seed", TensorProto.INT64, values["seed"].i, "seed"))
        return options
    if source == "LinearAttention":
        values = {a.name: a for a in node.attribute}
        options.extend((key, TensorProto.INT64, values[key].i, key)
                       for key in ("q_num_heads", "kv_num_heads", "chunk_size") if key in values)
        if version >= 29:
            # Keep the v29 width contract even when the source uses default head counts.
            options.append(("v_num_heads", TensorProto.INT64, attrs.get("v_num_heads", 0), "v_num_heads"))
        if "update_rule" in values:
            options.append(("update_rule", TensorProto.STRING, values["update_rule"].s, "update_rule"))
        if "scale" in values:
            options.append(("scale", TensorProto.FLOAT, values["scale"].f, "scale"))
        return options
    if source == "CausalConvWithState":
        for arg in node.attribute:
            if arg.name == "activation":
                options.append(("activation", TensorProto.STRING, arg.s, "activation"))
            elif arg.name == "dilation":
                options.append(("dilation", TensorProto.INT64, arg.i, "dilation"))
        return options
    if source == "GeGLU":
        return [("approximate", TensorProto.STRING, a.s, a.name)
                for a in node.attribute if a.name == "approximate"]
    if source == "GroupedMatMul":
        return [("trans_b", TensorProto.INT64, attrs["transB"], "transB")] if "transB" in attrs else []
    if source == "LogCumSumExp":
        return [("axis", TensorProto.INT64, attrs["axis"], "axis")] if "axis" in attrs else []
    if source == "DequantizePacked":
        values = {a.name: a for a in node.attribute}
        options = [("format", TensorProto.STRING, values["format"].s, "format"),
                   ("shape", TensorProto.INT64, list(values["shape"].ints), "shape")]
        if "output_dtype" in attrs:
            options.append(("prototype", attrs["output_dtype"], 0, "output_dtype"))
        return options
    if source in {"Pack", "Unpack"}:
        options = [(name, TensorProto.INT64, attrs[name], name)
                   for name in ("bits", "radix", "group_size", "axis") if name in attrs]
        if source == "Pack" and "output_type" in attrs:
            options.append(("prototype", attrs["output_type"], 0, "output_type"))
        return options
    if source == "BitCast":
        dtype = attrs["to"]
        options.append(("prototype", dtype, 0j if dtype in COMPLEX_TYPES else 0, "to"))
    if "axis" in attrs:
        options.append(("axis", TensorProto.INT64, attrs["axis"], "axis"))
    if "sorted" in attrs:
        options.append(("sorted", TensorProto.BOOL, bool(attrs["sorted"]), "sorted"))
    if "stash_type" in attrs:
        options.append(("stash_type", TensorProto.INT64, attrs["stash_type"], "stash_type"))
    if source == "OneHot" and onnx.defs.get_schema(source, version).since_version == 9:
        options.append(("allow_negative", TensorProto.BOOL, False, "opset"))
    return options


def selection_width(tensor_type):
    if tensor_type in COMPLEX_TYPES:
        return 64 if tensor_type == TensorProto.COMPLEX64 else 128
    leaf = CAST_TYPES[tensor_type]
    if leaf == "bool":
        return 8  # TensorProto stores each Boolean in one byte.
    if leaf == "bf16":
        return 16
    if leaf.startswith("f8"):
        return 8
    if leaf.startswith("f4"):
        return 4
    return int(leaf[1:])


def recurrent_hidden_width(attributes, weight_shape, recurrence_shape, gates):
    hidden = attributes.get("hidden_size", recurrence_shape[2])
    if hidden is None and weight_shape[1] is not None:
        hidden = weight_shape[1] // gates
    return hidden


def recurrent_output_shapes(data_shape, layout, directions, hidden):
    sequence, batch = data_shape[layout], data_shape[1 - layout]
    state = (batch, directions, hidden) if layout else (directions, batch, hidden)
    history = (batch, sequence, directions, hidden) if layout else (sequence, directions, batch, hidden)
    return history, state


def validate_recurrent(node, shapes, types, where, demand):
    op = node.op_type
    attributes = view_attributes(node)
    direction = attributes.get("direction", b"forward")
    layout = attributes.get("layout", 0)
    require(direction in (b"forward", b"reverse", b"bidirectional") and layout in (0, 1),
            "attribute_unavailable", where, "Invalid recurrent layout or direction.")
    for name in ("linear_before_reset", "input_forget"):
        require(attributes.get(name, 0) in (0, 1), "attribute_unavailable", where,
                f"{name} must be zero or one.")
    if "clip" in attributes:
        limit = attributes["clip"]
        require(math.isfinite(limit) and limit >= 0, "attribute_unavailable", where,
                "Recurrent clipping must be finite and nonnegative.")
    directions = 2 if direction == b"bidirectional" else 1
    gate_count, activation_count = {"RNN": (1, 1), "GRU": (3, 2), "LSTM": (4, 3)}[op]
    setting_count = directions * activation_count
    activation_names = attributes.get("activations")
    if activation_names is not None:
        allowed = {b"Relu", b"Tanh", b"Sigmoid", b"Affine", b"LeakyRelu", b"ThresholdedRelu",
                   b"ScaledTanh", b"HardSigmoid", b"Elu", b"Softsign", b"Softplus"}
        require(len(activation_names) == setting_count and all(name in allowed for name in activation_names),
                "attribute_unavailable", where, "Invalid recurrent activation list.")
    for name in ("activation_alpha", "activation_beta"):
        values = attributes.get(name, ())
        require(len(values) <= setting_count and all(math.isfinite(value) for value in values),
                "attribute_unavailable", where, "Invalid recurrent activation parameters.")

    x, w, r, bias, lengths, initial_h, initial_c, peepholes = (list(node.input) + [""] * 8)[:8]
    require(all(types[t] == types[x] for t in (w, r, bias, initial_h, initial_c, peepholes, *node.output) if t),
            "type_unavailable", where, "Recurrent tensors must have the same element type.")
    demand(shapes[x], (None, None, None))
    demand(shapes[r], (directions, None, None))
    demand(shapes[w], (directions, None, shapes[x][2]))
    hidden = recurrent_hidden_width(attributes, shapes[w], shapes[r], gate_count)
    require(hidden is None or 0 < hidden <= 0xFFFFFFFF // (2 * gate_count),
            "shape_unavailable", where, "Invalid recurrent hidden width.")
    rows = None if hidden is None else hidden * gate_count
    demand(shapes[r], (directions, rows, hidden))
    demand(shapes[w], (directions, rows, shapes[x][2]))
    batch = shapes[x][1 - layout]
    result_shape, state_shape = recurrent_output_shapes(shapes[x], layout, directions, hidden)
    for name, expected in ((bias, (directions, None if rows is None else 2 * rows)), (lengths, (batch,)),
                           (peepholes, (directions, None if hidden is None else 3 * hidden)),
                           (initial_h, state_shape), (initial_c, state_shape)):
        if name:
            demand(shapes[name], expected)
    for name, expected in zip(node.output, (result_shape, state_shape, state_shape)):
        if name:
            demand(shapes[name], expected)


def validate_random(node, shapes, types, where, demand):
    op = node.op_type
    attrs = view_attributes(node)
    output = node.output[0]
    for key in ("seed", "low", "high", "mean", "scale"):
        require(key not in attrs or math.isfinite(attrs[key]), "attribute_unavailable", where,
                f"{key} must be finite.")
    if op.startswith("RandomUniform"):
        require(attrs.get("low", 0.0) <= attrs.get("high", 1.0), "attribute_unavailable", where,
                "The uniform lower bound must not exceed the upper bound.")
    if op.startswith("RandomNormal"):
        require(attrs.get("scale", 1.0) >= 0.0, "attribute_unavailable", where,
                "The normal standard deviation cannot be negative.")

    if op in EXPLICIT_RANDOM_SHAPE:
        shape = attrs["shape"]
        require(len(shape) <= 16 and all(0 <= dim <= 0xFFFFFFFF for dim in shape),
                "shape_unavailable", where, "The explicit shape requires at most sixteen nonnegative dimensions.")
        default_type = TensorProto.FLOAT
    elif op == "Multinomial":
        logits = shapes[node.input[0]]
        samples = attrs.get("sample_size", 1)
        require(len(logits) == 2 and 0 <= samples <= 0xFFFFFFFF,
                "shape_unavailable", where, "Multinomial expects rank-2 logits and a nonnegative sample count.")
        require(not samples or logits[0] == 0 or logits[1] != 0, "shape_unavailable", where,
                "A nonempty set of draws requires at least one class.")
        shape = (logits[0], samples)
        default_type = TensorProto.INT32
    else:
        shape = shapes[node.input[0]]
        default_type = types[node.input[0]]

    require(types[output] == attrs.get("dtype", default_type), "type_unavailable", where,
            "The sampling output type does not match dtype or the operator default.")
    demand(shapes[output], shape)


def validate_detection(node, shapes, types, where, demand):
    attributes = view_attributes(node)
    output = node.output[0]
    if node.op_type == "NonMaxSuppression":
        boxes, scores, *options = node.input
        box_shape = shapes[boxes]
        demand(box_shape, (None, None, 4))
        demand(shapes[scores], (box_shape[0], None, box_shape[1]))
        demand(shapes[output], (None, 3))
        require(attributes.get("center_point_box", 0) in (0, 1),
                "attribute_unavailable", where, "Center box format must be zero or one.")
        for option in options:
            if option:
                require(shapes[option] in ((), (1,), (None,)), "shape_unavailable", where,
                        "Suppression thresholds and maximum must be scalars or single-element tensors.")
        return

    data, weights, offsets, bias, mask = (list(node.input) + ["", ""])[:5]
    connected = (weights, offsets, bias, mask, output)
    require(all(not name or types[name] == types[data] for name in connected),
            "type_unavailable", where, "DeformConv uses one floating element type.")
    source = shapes[data]
    require(len(source) >= 3, "shape_unavailable", where, "DeformConv needs at least one spatial axis.")
    weight = shapes[weights]
    rank = len(source) - 2
    demand(weight, (None,) * len(source))

    def parameter(name, length, default, minimum):
        values = attributes.get(name, default)
        require(len(values) == length and
                all(x is None or minimum <= x <= 0xFFFFFFFF for x in values),
                "attribute_unavailable", where, f"Invalid DeformConv {name}.")
        return values

    kernel = parameter("kernel_shape", rank, weight[2:], 1)
    demand(weight[2:], kernel)
    strides = parameter("strides", rank, (1,) * rank, 1)
    dilations = parameter("dilations", rank, (1,) * rank, 1)
    pads = parameter("pads", 2 * rank, (0,) * (2 * rank), 0)
    groups = attributes.get("group", 1)
    offset_groups = attributes.get("offset_group", 1)
    require(all(0 < n <= 0xFFFFFFFF for n in (groups, offset_groups)),
            "attribute_unavailable", where, "Group counts must be positive.")
    channels, outputs = source[1], weight[0]
    require((channels is None or channels > 0 and channels % groups == channels % offset_groups == 0) and
            (outputs is None or outputs > 0 and outputs % groups == 0),
            "shape_unavailable", where, "Tensor channels must divide by their respective group counts.")
    demand(weight[:2], (outputs, None if channels is None else channels // groups))

    spatial = []
    kernel_cells = offset_groups if None not in kernel else None
    for axis, (length, taps, stride, dilation) in enumerate(zip(source[2:], kernel, strides, dilations)):
        padded = None if length is None else length + pads[axis] + pads[rank + axis]
        effective = None if taps is None else (taps - 1) * dilation + 1
        spatial.append(None if padded is None or effective is None else max(0, (padded - effective) // stride + 1))
        if kernel_cells is not None:
            kernel_cells *= taps
    offset_channels = None if kernel_cells is None else kernel_cells * rank
    demand(shapes[offsets], (source[0], offset_channels, *spatial))
    if mask:
        demand(shapes[mask], (source[0], kernel_cells, *spatial))
    if bias:
        demand(shapes[bias], (outputs,))
    demand(shapes[output], (source[0], outputs, *spatial))


def validate_tfidf(node, shapes, types, where, demand):
    attrs = view_attributes(node)
    low, high, skips = (attrs[key] for key in ("min_gram_length", "max_gram_length", "max_skip_count"))
    require(1 <= low <= high and skips >= 0 and attrs["mode"] in (b"TF", b"IDF", b"TFIDF"),
            "attribute_unavailable", where, "Invalid n-gram length, skip count or weighting mode.")
    source, result = node.input[0], node.output[0]
    pool = "pool_strings" if types[source] == TensorProto.STRING else "pool_int64s"
    require(sum(name in attrs for name in ("pool_strings", "pool_int64s")) == 1 and attrs.get(pool),
            "attribute_unavailable", where, "A single nonempty vocabulary must match the tensor element type.")
    vocabulary = attrs[pool]
    offsets, indices = attrs["ngram_counts"], attrs["ngram_indexes"]
    require(offsets and offsets[0] == 0 and indices and min(indices) >= 0 and max(indices) < 0xFFFFFFFF,
            "attribute_unavailable", where, "Invalid n-gram offsets or output indices.")
    total = 0
    for length, (start, end) in enumerate(zip(offsets, [*offsets[1:], len(vocabulary)], strict=True), 1):
        require(0 <= start <= end <= len(vocabulary) and (end - start) % length == 0,
                "attribute_unavailable", where, "N-gram offsets must partition the vocabulary into whole entries.")
        total += (end - start) // length
    require(total == len(indices) and len(attrs.get("weights", ())) in (0, total),
            "attribute_unavailable", where, "Output indices and weights must align with the n-grams.")
    shape = shapes[source]
    require(len(shape) <= 2, "shape_unavailable", where, "TfIdfVectorizer accepts a vector or a matrix of tokens.")
    demand(shapes[result], (*shape[:-1], max(indices) + 1))


def validate_packing(op, shape, output, attrs, node, shapes, types, constants, where):
    rank = len(shape)
    axis = attrs.get("axis", -1)
    require(1 <= rank <= 16 and len(output) == rank and -rank <= axis < rank,
            "shape_unavailable", where, "Pack and Unpack require a valid axis in a rank 1 to 16 tensor.")
    axis %= rank
    require(all(i == axis or a is None or b is None or a == b
                for i, (a, b) in enumerate(zip(shape, output, strict=True))),
            "shape_unavailable", where, "Packing must preserve all non-selected dimensions.")
    bits, radix, size = (attrs.get(name) for name in ("bits", "radix", "group_size"))
    if bits is not None:
        require(1 <= bits <= 8 and radix is None and size is None, "attribute_unavailable", where,
                "Use bits from 1 to 8, or radix and group_size.")
        size, width = 1, bits
    else:
        require(radix is not None and 2 <= radix <= 256 and size is not None and 1 <= size <= 62,
                "attribute_unavailable", where, "Use bits, or radix from 2 to 256 and a positive group_size.")
        cardinality = radix ** size
        require(cardinality <= (1 << 63) - 1, "attribute_unavailable", where,
                "radix raised to group_size exceeds the signed 64-bit limit.")
        width = (cardinality - 1).bit_length()

    def word_count(length, dtype):
        word_bits = 8 if dtype == TensorProto.UINT8 else 32
        groups = (length + size - 1) // size
        return (groups * width + word_bits - 1) // word_bits

    source, result = node.input[0], node.output[0]
    if op == "Pack":
        dtype = attrs.get("output_type", TensorProto.UINT8)
        require(dtype in (TensorProto.UINT8, TensorProto.UINT32) and dtype == types[result],
                "type_unavailable", where, "Pack output must match output_type (UINT8 or UINT32).")
        if shape[axis] is not None and output[axis] is not None:
            require(output[axis] == word_count(shape[axis], dtype), "shape_unavailable", where,
                    "Pack output extent disagrees with the packing attributes.")
        return
    count = node.input[1]
    require(shapes[count] == (), "shape_unavailable", where, "Unpack count must be an INT64 scalar.")
    length = output[axis]
    if count in constants:
        length = int(numpy_helper.to_array(constants[count]).item())
        require(0 <= length < (1 << 32), "shape_unavailable", where,
                "Unpack count is outside the native tensor extent range.")
        require(output[axis] in (None, length), "shape_unavailable", where,
                "Unpack output extent disagrees with count.")
    if shape[axis] is not None and length is not None:
        require(shape[axis] == word_count(length, types[source]), "shape_unavailable", where,
                "Unpack input extent disagrees with the requested count and packing attributes.")


DEQUANTIZE_PACKED_LAYOUTS = {
    b"gguf:q4_0": (32, 18),
    b"gguf:q4_1": (32, 20),
    b"gguf:q5_0": (32, 22),
    b"gguf:q5_1": (32, 24),
    b"gguf:q8_0": (32, 34),
    b"gguf:q8_1": (32, 36),
    b"gguf:q2_k": (256, 84),
    b"gguf:q3_k": (256, 110),
    b"gguf:q4_k": (256, 144),
    b"gguf:q5_k": (256, 176),
    b"gguf:q6_k": (256, 210),
    b"gguf:q8_k": (256, 292),
    b"gguf:iq2_xxs": (256, 66),
    b"gguf:iq2_xs": (256, 74),
    b"gguf:iq3_xxs": (256, 98),
    b"gguf:iq1_s": (256, 50),
    b"gguf:iq4_nl": (32, 18),
    b"gguf:iq3_s": (256, 110),
    b"gguf:iq2_s": (256, 82),
    b"gguf:iq4_xs": (256, 136),
    b"gguf:iq1_m": (256, 56),
    b"gguf:tq1_0": (256, 54),
    b"gguf:tq2_0": (256, 66),
    b"gguf:mxfp4": (32, 17),
    b"gguf:nvfp4": (64, 36),
    b"gguf:q1_0": (128, 18),
    b"gguf:q2_0": (64, 18),
}


def validate_dequantize_packed(node, shape, output, dtype, where, demand):
    attrs = {a.name: a for a in node.attribute}
    layout = DEQUANTIZE_PACKED_LAYOUTS.get(attrs["format"].s)
    require(layout is not None, "attribute_unavailable", where, "Unknown DequantizePacked format.")
    dimensions = tuple(attrs["shape"].ints)
    require(len(shape) == 1 and 1 <= len(dimensions) <= 16 and
            all(0 <= extent < (1 << 32) for extent in dimensions),
            "shape_unavailable", where, "DequantizePacked requires a byte vector and 1 to 16 output extents.")
    demand(output, dimensions)
    cells, block_bytes = layout
    require(dimensions[-1] % cells == 0, "shape_unavailable", where,
            "DequantizePacked requires whole GGUF blocks on the last axis.")
    expected = math.prod(dimensions) // cells * block_bytes
    require(expected < (1 << 63) and shape[0] in (None, expected),
            "shape_unavailable", where, "DequantizePacked input length disagrees with format and shape.")
    requested = attrs["output_dtype"].i if "output_dtype" in attrs else TensorProto.FLOAT
    require(dtype == requested, "type_unavailable", where, "DequantizePacked output must match output_dtype.")


def validate_selection(node, shapes, types, version, where, constants):
    op = node.op_type
    schema = onnx.defs.get_schema(op, version)
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    for actual, formal in [*zip(node.input, schema.inputs), *zip(node.output, schema.outputs)]:
        if not actual:
            continue
        dtype = types.get(actual)
        element_types = TENSOR_TYPES if op in {"BitCast", "Compress", "NonZero", "OneHot", "Unique"} | RANDOM_LIKE else CAST_TYPES
        require(dtype in element_types, "type_unavailable", where, "Selection requires a native tensor element type.")
        canonical = f"tensor({TensorProto.DataType.Name(dtype).lower()})"
        require(canonical in allowed.get(formal.type_str, [formal.type_str]), "type_unavailable", where,
                "The connected tensor type is outside the operator schema.")
        require(actual in shapes and shapes[actual] is not None, "shape_unavailable", where,
                "Selection requires known tensor ranks.")

    def demand(actual, expected):
        require(len(actual) == len(expected) and all(a is None or b is None or a == b for a, b in zip(actual, expected)),
                "shape_unavailable", where, "Selection output dimensions contradict the operator.")

    if op == "TfIdfVectorizer":
        validate_tfidf(node, shapes, types, where, demand)
        return
    if op in DETECTION_OPS:
        validate_detection(node, shapes, types, where, demand)
        return
    if op in RANDOM_OPS:
        validate_random(node, shapes, types, where, demand)
        return
    if op in RECURRENT_OPS:
        validate_recurrent(node, shapes, types, where, demand)
        return
    attrs = {a.name: a.i for a in node.attribute}
    source, result = node.input[0], node.output[0]
    shape = shapes[source]
    output = shapes[result]
    rank = len(shape)
    if op in {"GeGLU", "GroupedMatMul", "LogCumSumExp"}:
        require(types[result] == types[source], "type_unavailable", where,
                "The output element type must match the data input.")
        if op == "GeGLU":
            other = node.input[1]
            require(types[other] == types[source], "type_unavailable", where,
                    "Both GeGLU inputs must have the same element type.")
            mode = next((a.s for a in node.attribute if a.name == "approximate"), b"none")
            require(mode in (b"none", b"tanh"), "attribute_unavailable", where, "Invalid GeGLU approximation.")
            demand(shapes[other], shape)
            demand(output, shape)
            demand(output, shapes[other])
        elif op == "LogCumSumExp":
            require(-rank <= attrs.get("axis", 0) < rank, "shape_unavailable", where,
                    "LogCumSumExp needs a non-scalar input and an in-range axis.")
            demand(output, shape)
        else:
            weights, indices = node.input[1:3]
            bias = node.input[3] if len(node.input) > 3 else ""
            require(types[weights] == types[source] and (not bias or types[bias] == types[source]),
                    "type_unavailable", where, "GroupedMatMul data, weights, and bias require one floating type.")
            weight_shape, index_shape = shapes[weights], shapes[indices]
            demand(shape, (None, None))
            demand(weight_shape, (None, None, None))
            demand(index_shape, (shape[0], None))
            group, inner, width = weight_shape
            if attrs.get("transB", 0):
                inner, width = width, inner
            demand((inner,), (shape[1],))
            demand(output, (shape[0] if shape[0] is not None else index_shape[0], index_shape[1], width))
            if bias:
                demand(shapes[bias], (group, width))
                demand(output[-1:], shapes[bias][-1:])
        return
    if op == "DequantizePacked":
        validate_dequantize_packed(node, shape, output, types[result], where, demand)
        return
    if op in {"Pack", "Unpack"}:
        validate_packing(op, shape, output, attrs, node, shapes, types, constants, where)
        return
    if op == "LinearAttention":
        query, key, value, past, decay, beta = (list(node.input) + [""] * 6)[:6]
        for connected in (key, value, decay, beta, result):
            if connected:
                require(types[connected] == types[query], "type_unavailable", where,
                        "Linear attention activation tensors must use the query element type.")
        present = node.output[1]
        trajectory = node.output[2] if len(node.output) > 2 else ""
        require(all(types[name] == types[past or query] for name in (present, trajectory) if name),
                "type_unavailable", where,
                "Linear attention state outputs use the past state element type, or the query type for a zero state.")
        demand(shape, (None, None, None))
        batch, steps, query_width = shape
        key_shape, value_shape = shapes[key], shapes[value]
        demand(key_shape, (batch, steps, None))
        demand(value_shape, (batch, steps, None))
        q_heads, kv_heads = attrs["q_num_heads"], attrs["kv_num_heads"]
        value_heads = attrs.get("v_num_heads", 0)
        state_heads = value_heads or kv_heads
        output_heads = value_heads or q_heads
        known_widths = ((query_width, q_heads), (key_shape[2], kv_heads), (value_shape[2], state_heads))
        require(all(width is None or width % heads == 0 for width, heads in known_widths),
                "shape_unavailable", where, "Linear attention packed dimensions must divide by their head counts.")
        q_depth, k_depth, v_depth = (None if width is None else width // heads for width, heads in known_widths)
        demand((q_depth,), (k_depth,))
        key_depth = k_depth if k_depth is not None else q_depth
        if schema.since_version >= 29:
            require(key_depth != 0 and v_depth != 0, "shape_unavailable", where,
                    "Linear attention requires positive key and value head widths.")
        if decay:
            demand(shapes[decay], (batch, steps, None))
            decay_width = shapes[decay][2]
            require(decay_width is None or key_depth is None or decay_width in (state_heads, state_heads * key_depth),
                    "shape_unavailable", where, "Linear attention decay may be per head or per key feature.")
        if beta:
            demand(shapes[beta], (batch, steps, None))
            require(shapes[beta][2] in (None, 1, state_heads), "shape_unavailable", where,
                    "Linear attention beta may be shared or per state head.")
        state = (batch, state_heads, key_depth, v_depth)
        if past:
            demand(shapes[past], state)
        demand(shapes[present], state)
        if trajectory:
            demand(shapes[trajectory], (batch, steps, *state[1:]))
        demand(output, (batch, steps, None if v_depth is None else output_heads * v_depth))
    elif op == "CausalConvWithState":
        connected = [v for v in [*node.input, *node.output] if v]
        require(all(types[v] == types[source] for v in connected), "type_unavailable", where,
                "Causal convolution uses a single element type for all tensors.")
        weight = shapes[node.input[1]]
        demand(shape, (None, None, None))
        demand(weight, (shape[1], 1, None))
        require(shape[1] != 0 and weight[2] != 0, "shape_unavailable", where,
                "Causal convolution requires a nonzero channel count and kernel width.")
        history = None if weight[2] is None else (weight[2] - 1) * attrs.get("dilation", 1)
        require(history is None or history < (1 << 63) - 1, "shape_unavailable", where,
                "Causal convolution effective kernel size exceeds signed 64-bit range.")
        state = (shape[0], shape[1], history)
        if len(node.input) > 2 and node.input[2]:
            demand(shapes[node.input[2]], (shape[1],))
        if len(node.input) > 3 and node.input[3]:
            demand(shapes[node.input[3]], state)
        demand(output, shape)
        demand(shapes[node.output[1]], state)
    elif op == "Dropout":
        require(types[source] == types[result], "type_unavailable", where,
                "Dropout must preserve the data element type.")
        demand(output, shape)
        for option in node.input[1:]:
            if option:
                require(shapes[option] == (), "shape_unavailable", where,
                        "Dropout ratio and training mode must be scalars.")
        if len(node.output) > 1 and node.output[1]:
            mask = node.output[1]
            required_type = types[source] if schema.since_version < 10 else TensorProto.BOOL
            require(types[mask] == required_type, "type_unavailable", where,
                    "Dropout mask type must match the selected schema.")
            demand(shapes[mask], shape)
    elif op == "BitCast":
        source_type, target_type = types[source], attrs["to"]
        require(target_type == types[result] and TensorProto.STRING not in (source_type, target_type) and
                selection_width(source_type) == selection_width(target_type), "type_unavailable", where,
                "BitCast requires equal physical widths and the declared target type.")
        demand(output, shape)
    elif op == "NonZero":
        demand(output, (rank, None))
    elif op == "Range":
        require(not any(shapes[v] for v in node.input) and all(types[v] == types[source] for v in [*node.input, result]),
                "type_unavailable", where, "Range uses three scalar inputs of the same type.")
        demand(output, (None,))
    elif op == "OneHot":
        _, depth, values = node.input
        require(shapes[depth] in ((), (1,), (None,)), "shape_unavailable", where,
                "OneHot depth must be a scalar or a one-element vector.")
        require(types[result] == types[values], "type_unavailable", where,
                "OneHot preserves the element type of values.")
        demand(shapes[values], (2,))
        axis = attrs.get("axis", -1)
        require(-rank-1 <= axis <= rank, "shape_unavailable", where, "OneHot axis is outside the output rank.")
        axis %= rank + 1
        demand(output, (*shape[:axis], None, *shape[axis:]))
    elif op in ("Compress", "Unique"):
        require(types[source] == types[result], "type_unavailable", where, "Selection must preserve the data element type.")
        if op == "Compress":
            demand(shapes[node.input[1]], (None,))
        axis = attrs.get("axis")
        if axis is None:
            demand(output, (None,))
        else:
            require(-rank <= axis < rank, "shape_unavailable", where, "Selection axis is outside the input rank.")
            axis %= rank
            demand(output, (*shape[:axis], None, *shape[axis+1:]))
        for optional in node.output[1:]:
            if optional:
                demand(shapes[optional], (None,))


SPECTRAL_OPS = {
    "DFT": ("dft", ("data", "dft_length", "axis")),
    "STFT": ("stft", ("data", "frame_step", "window", "frame_length")),
    "BlackmanWindow": ("blackman-window", ("size",)),
    "HammingWindow": ("hamming-window", ("size",)),
    "HannWindow": ("hann-window", ("size",)),
}
SPECTRAL_SCHEMAS = {"DFT": (17, 20), **{op: (17,) for op in SPECTRAL_OPS if op != "DFT"}}
SPECTRAL_BOOLEAN_ATTRS = {"inverse", "onesided", "periodic"}
SPECTRAL_MAX_LENGTH = 262144


def spectral_attrs(op, version):
    attributes = {a.name: onnx.helper.get_attribute_value(a) for a in op.attribute}
    schema = onnx.defs.get_schema(op.op_type, version)
    if op.op_type == "DFT" and schema.since_version == 17:
        attributes.setdefault("axis", 1)
    return attributes


def check_spectral(node, shapes, types, version, where, constants):
    op = node.op_type
    schema = onnx.defs.get_schema(op, version)
    require(schema.since_version in SPECTRAL_SCHEMAS[op], "operator_schema", where,
            f"Unsupported {op} schema {schema.since_version}.")
    attrs = spectral_attrs(node, version)
    require(all(attrs[key] in (0, 1) for key in SPECTRAL_BOOLEAN_ATTRS & attrs.keys()),
            "attribute_unavailable", where, f"Invalid {op} Boolean option.")

    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    operand_types = {}
    for value, parameter in (*zip(node.input, schema.inputs), *zip(node.output, schema.outputs)):
        if not value:
            continue
        leaf = types.get(value)
        label = "tensor(" + TensorProto.DataType.Name(leaf).lower() + ")" if leaf is not None else ""
        shared = operand_types.setdefault(parameter.type_str, leaf)
        require(leaf in CAST_TYPES and label in allowed.get(parameter.type_str, [parameter.type_str])
                and shared == leaf, "type_unavailable", where, f"Incompatible type on {parameter.name}.")
    args = dict(zip(SPECTRAL_OPS[op][1], node.input))
    target = shapes.get(node.output[0])
    require(target is not None, "shape_unavailable", where, f"Missing {op} output rank.")

    def scalar(port, default=None):
        value = args.get(port)
        if not value:
            return default
        require(shapes.get(value) == (), "shape_unavailable", where, f"{port} must be a scalar.")
        if value in constants:
            return int(numpy_helper.to_array(constants[value]).item())
        return None

    def match(expected):
        require(len(expected) == len(target) and all(a is None or b is None or a == b
                for a, b in zip(expected, target, strict=True)), "shape_unavailable", where,
                f"{op} output dimensions disagree with its signal or parameters.")

    if op.endswith("Window"):
        require(types[node.output[0]] == attrs.get("output_datatype", TensorProto.FLOAT),
                "type_unavailable", where, "The window output must match output_datatype.")
        size = scalar("size")
        require(size is None or size >= 0, "shape_unavailable", where, "Window size must be nonnegative.")
        match((size,))
        return

    signal = shapes.get(args["data"])
    require(signal is not None and len(signal) >= 2 and signal[-1] in (1, 2, None),
            "shape_unavailable", where, "Expected real and imaginary components on the final axis.")
    inverse = attrs.get("inverse", 0)
    onesided = attrs.get("onesided", int(op == "STFT"))
    require(not onesided or signal[-1] in (1 + inverse, None), "shape_unavailable", where,
            "The signal representation is incompatible with a one-sided transform.")
    if op == "DFT":
        rank = len(signal)
        axis = scalar("axis", attrs.get("axis", -2))
        length = scalar("dft_length")
        require(length is None or 0 < length <= SPECTRAL_MAX_LENGTH,
                "shape_unavailable", where, "DFT length must be positive and within the native limit.")
        components = 1 if inverse and onesided else 2
        if axis is None:
            match((None,) * (rank - 1) + (components,))
            return
        require(-rank <= axis < rank and axis % rank != rank - 1,
                "shape_unavailable", where, "DFT axis cannot address the component dimension.")
        axis %= rank
        if not args.get("dft_length") and signal[axis] is not None:
            length = 2 * (signal[axis] - 1) if inverse and onesided else signal[axis]
        require(length is None or 0 < length <= SPECTRAL_MAX_LENGTH,
                "shape_unavailable", where, "DFT length must be positive and within the native limit.")
        expected = list(signal)
        expected[axis] = length if length is None or not onesided or inverse else length // 2 + 1
        expected[-1] = components
        match(expected)
        return

    require(len(signal) == 3, "shape_unavailable", where, "STFT requires a rank-three signal.")
    step, length = scalar("frame_step"), scalar("frame_length")
    window = args.get("window")
    extent = None
    if window:
        window_shape = shapes.get(window)
        require(window_shape is not None and len(window_shape) == 1, "shape_unavailable", where,
                "The STFT window must be one dimensional.")
        extent = window_shape[0]
    if not args.get("frame_length"):
        length = extent if window else signal[1]
    require(step is None or step > 0, "shape_unavailable", where, "STFT frame step must be positive.")
    require(length is None or 0 < length <= SPECTRAL_MAX_LENGTH,
            "shape_unavailable", where, "STFT frame length must be positive and within the native limit.")
    require(extent is None or length is None or extent == length, "shape_unavailable", where,
            "Window size must match STFT frame length.")
    frames = max(0, 1 + (signal[1] - length) // step) if None not in (signal[1], length, step) else None
    bins = length if length is None or not onesided else length // 2 + 1
    match((signal[0], frames, bins, 2))


ATTENTION_INPUTS = ("query", "key", "value", "mask", "past_key", "past_value", "valid_lengths")
ATTENTION_OUTPUTS = ("result", "present_key", "present_value", "scores")
ATTENTION_PARAMS = {
    "q_num_heads": ("query_heads", TensorProto.INT64),
    "kv_num_heads": ("key_value_heads", TensorProto.INT64),
    "scale": ("scale", TensorProto.FLOAT),
    "softcap": ("softcap", TensorProto.FLOAT),
    "is_causal": ("causal", TensorProto.BOOL),
    "softmax_precision": ("softmax_precision", TensorProto.INT64),
    "qk_matmul_output_mode": ("score_mode", TensorProto.INT64),
    "left_window_size": ("left_window", TensorProto.INT64),
    "right_window_size": ("right_window", TensorProto.INT64),
}

def check_attention(node, shapes, types, version, where):
    schema = onnx.defs.get_schema("Attention", version)
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    ins = tuple(node.input) + ("",) * (7 - len(node.input))
    outs = tuple(node.output) + ("",) * (4 - len(node.output))
    for value, formal in (list(zip(ins, schema.inputs)) + list(zip(outs, schema.outputs))):
        if not value:
            continue
        require(value in shapes and shapes[value] is not None and None not in shapes[value],
                "shape_unavailable", where, "Attention requires known tensor dimensions.")
        constraints = {p.type_param_str: p.allowed_type_strs for p in schema.type_constraints}
        leaf = TensorProto.DataType.Name(types.get(value, 0)).lower()
        require(f"tensor({leaf})" in constraints.get(formal.type_str, (formal.type_str,)),
                "type_unavailable", where, "Attention terminal type is outside the operator schema.")
    q, k, v, mask, past_key, past_value, lengths = ins
    y, present_key, present_value, scores = outs
    require(all(types[x] == types[q] for x in (k, y, past_key, present_key, scores) if x)
            and all(types[x] == types[v] for x in (past_value, present_value) if x),
            "type_unavailable", where, "Attention Q/K, score and cache types disagree.")
    require(bool(past_key) == bool(past_value) and bool(present_key) == bool(present_value)
            and not (lengths and (past_key or present_key)),
            "operator_schema", where, "Attention needs paired internal cache terminals or external valid lengths.")
    number_types = (0, TensorProto.FLOAT, TensorProto.FLOAT16, TensorProto.BFLOAT16, TensorProto.DOUBLE)
    require(attrs.get("is_causal", 0) in (0, 1)
            and attrs.get("qk_matmul_output_mode", 0) in range(4)
            and attrs.get("softmax_precision", 0) in number_types
            and all(attrs.get(name, -1) >= -1 for name in ("left_window_size", "right_window_size"))
            and all(math.isfinite(attrs.get(name, 0.)) and attrs.get(name, 0.) >= 0
                    for name in ("softcap", "scale")),
            "attribute_unavailable", where, "Invalid Attention scale, precision, score mode or window.")
    qs, ks, vs = (shapes[x] for x in (q, k, v))
    require(len(qs) in (3, 4) and len(ks) == len(vs) == len(qs),
            "shape_unavailable", where, "Attention inputs must share rank three or four.")
    batch = qs[0]
    require(batch == ks[0] == vs[0], "shape_unavailable", where, "Attention batch dimensions disagree.")
    fused = len(qs) == 3
    if fused:
        qh, kh = attrs.get("q_num_heads", 0), attrs.get("kv_num_heads", 0)
        require(0 < qh <= 0xffffffff and 0 < kh <= 0xffffffff and
                qs[2] % qh == ks[2] % kh == vs[2] % kh == 0,
                "shape_unavailable", where, "Packed Attention requires valid head dimensions.")
        nq, nk, nv = qs[1], ks[1], vs[1]
        dq, dk, dv = qs[2] // qh, ks[2] // kh, vs[2] // kh
    else:
        require(schema.since_version < 25 or not {"q_num_heads", "kv_num_heads"} & attrs.keys(),
                "attribute_unavailable", where, "Attention with rank four obtains the head counts from its inputs.")
        qh, kh = qs[1], ks[1]
        require(kh == vs[1], "shape_unavailable", where, "The key and value head counts differ.")
        nq, nk, nv = qs[2], ks[2], vs[2]
        dq, dk, dv = qs[3], ks[3], vs[3]
    require(qh > 0 and kh > 0 and qh % kh == 0 and dq > 0 and dq == dk and nk == nv,
            "shape_unavailable", where, "Attention requires compatible query and key heads and key/value sequence lengths.")
    previous = 0
    if past_key:
        ps = shapes[past_key]
        require(len(ps) == 4, "shape_unavailable", where, "Attention past tensors have rank four.")
        previous = ps[2]
        require(ps == (batch, kh, previous, dq) and shapes[past_value] == (batch, kh, previous, dv),
                "shape_unavailable", where, "Attention cache dimensions disagree with the current input.")
    total = nk + previous
    score_shape = (batch, qh, nq, total)
    expected = ((batch, nq, qh * dv) if fused else (batch, qh, nq, dv),
                (batch, kh, total, dq), (batch, kh, total, dv), score_shape)
    require(all(shapes[value] == target for value, target in zip(outs, expected) if value),
            "shape_unavailable", where, "Attention output dimensions disagree with the inferred axes.")
    if mask:
        dims = shapes[mask]
        require(len(dims) <= 4 and (not dims or dims[-1] <= total) and
                all(x in (1, t) for x, t in zip(reversed(dims[:-1]), reversed(score_shape[:-1]))),
                "shape_unavailable", where, "The Attention mask cannot broadcast to the score dimensions.")
    if lengths:
        require(shapes[lengths] == (batch,), "shape_unavailable", where, "Attention expects one valid KV length per batch.")

QUANTIZATION_OPS = {'QuantizeLinear': ('quantize-linear', ('data', 'scale', 'zero_point')), 'DequantizeLinear': ('dequantize-linear', ('data', 'scale', 'zero_point')), 'DynamicQuantizeLinear': ('dynamic-quantize-linear', ('data',)), 'MatMulInteger': ('matmul-integer', ('data', 'weights', 'a_zero', 'b_zero')), 'ConvInteger': ('conv-integer', ('data', 'weights', 'a_zero', 'b_zero')), 'QLinearMatMul': ('qlinear-matmul', ('data', 'a_scale', 'a_zero', 'weights', 'b_scale', 'b_zero', 'y_scale', 'y_zero')), 'QLinearConv': ('qlinear-conv', ('data', 'a_scale', 'a_zero', 'weights', 'b_scale', 'b_zero', 'y_scale', 'y_zero', 'bias'))}

def check_quantization(node, shapes, types, where, main_version):
    op=node.op_type
    ins=list(node.input)
    outs=list(node.output)
    values=[v for v in ins+outs if v]
    require(all(shapes.get(v) is not None and types.get(v) in DRAWABLE_NUMERIC for v in values),
            "shape_unavailable", where, "Expected supported dense numeric tensors with known ranks.")
    dims=lambda k: tuple(shapes[k])
    scalar=lambda k: dims(k) in ((), (1,), (None,))
    def compatible(left, right):
        return len(left) == len(right) and all(a == b or None in (a, b) for a, b in zip(left, right))
    same=lambda a,b: compatible(dims(a), dims(b)) or (scalar(a) and scalar(b))
    def check(ok,msg): require(ok,"quantization_profile",where,msg)
    attrs={a.name:onnx.helper.get_attribute_value(a) for a in node.attribute}
    real={TensorProto.FLOAT,TensorProto.FLOAT16,TensorProto.BFLOAT16}
    byte={TensorProto.UINT8,TensorProto.INT8}
    qtypes={*byte,TensorProto.UINT16,TensorProto.INT16,TensorProto.UINT4,TensorProto.INT4,TensorProto.UINT2,TensorProto.INT2,
            TensorProto.FLOAT4E2M1, *ONNX_FLOAT6_TYPES, *ONNX_FLOAT8_PRODUCT_TYPES}
    if op=="DynamicQuantizeLinear":
        check(types[ins[0]]==TensorProto.FLOAT and [types[v] for v in outs]==[TensorProto.UINT8,TensorProto.FLOAT,TensorProto.UINT8],
              "Dynamic quantization requires FLOAT data and returns UINT8, FLOAT and UINT8.")
        check(compatible(dims(ins[0]), dims(outs[0])) and all(not dims(v) for v in outs[1:]),
              "Unexpected dynamic quantization output shapes.")
        return
    if op in ("QuantizeLinear","DequantizeLinear"):
        deq=op=="DequantizeLinear"
        x,s=ins[:2]; out=outs[0]
        zero=ins[2] if len(ins)>2 else ""
        qtype=types[x] if deq else types[out]
        check(qtype in (qtypes|{TensorProto.INT32} if deq else qtypes),"Unsupported quantized tensor element type.")
        check(types[s] in (real|{TensorProto.FLOAT8E8M0}|(set() if deq else {TensorProto.INT32})),
              "Unsupported quantization scale type.")
        check(types[out] in real if deq else types[x] in real|{TensorProto.INT32},"Unsupported full precision tensor element type.")
        check(not zero or types[zero]==qtype and same(zero,s),"Zero point and scale grid must agree.")
        inferred=attrs.get("output_dtype") or (types[s] if deq else types[zero] if zero else TensorProto.UINT8)
        check(inferred == types[out] and compatible(dims(x), dims(out)), "Unexpected quantization output type or shape.")
        check(attrs.get("precision",0) in (real|{0}) and attrs.get("saturate",1) in (0,1),"Unsupported precision or saturation mode.")
        block=attrs.get("block_size",0)
        check(block>=0,"Negative block size.")
        if block or not scalar(s):
            axis=attrs.get("axis",1)
            check(-len(dims(x))<=axis<len(dims(x)),"Quantization axis outside data rank.")
            axis%=len(dims(x))
            expected = list(dims(x))
            if block and expected[axis] is not None:
                expected[axis] = (expected[axis] + block - 1) // block
            grid = expected if block else (expected[axis],)
            check(compatible(dims(s), grid), "Scale shape does not match quantization grid.")
        return
    scaled=op.startswith("QLinear")
    conv=op.endswith("Conv") or op=="ConvInteger"
    a,b=ins[0],ins[3 if scaled else 1]
    carriers = byte | ONNX_FLOAT8_PRODUCT_TYPES if op == "QLinearMatMul" and main_version >= 21 else byte
    check(types[a] in carriers and types[b] in carriers,
          "This product profile accepts signed and unsigned 8-bit operands." if carriers == byte else
          "This product profile accepts signed and unsigned 8-bit integers and the four Float8 operand types.")
    da,db=dims(a),dims(b)
    check(bool(da) and bool(db),"Product requires positive rank.")
    if conv:
        bias = ins[8] if scaled and len(ins) > 8 else ""
        if bias:
            check(types[bias] == TensorProto.INT32, "Expected an I32 bias per output channel.")
        validate_convolution_geometry(da, db, dims(outs[0]), dims(bias) if bias else None, attrs, where)
        ap,bp=(),(db[0],)
    else:
        def parameter_shape(shape,left):
            if len(shape)==1:return ()
            if len(shape)==2:return (shape[0 if left else 1],)
            return (*shape[:-2],shape[-2],1) if left else (*shape[:-2],1,shape[-1])
        ap,bp=parameter_shape(da,True),parameter_shape(db,False)
        inner = db[-2] if len(db) > 1 else db[0]
        check(compatible((da[-1],), (inner,)), "Contracting dimensions differ.")
        batch = math_broadcast((da[:-2], db[:-2]), where, runtime_extents=True)
        expected = batch + da[-2:-1] + (db[-1:] if len(db) > 1 else ())
        check(compatible(dims(outs[0]), expected), "Unexpected quantized matrix output shape.")
    for i,typ,shape in ([(1,None,ap),(2,types[a],ap),(4,None,bp),(5,types[b],bp),(6,None,()),(7,types[outs[0]],())] if scaled
                        else [(2,types[a],ap),(3,types[b],bp)]):
        if i>=len(ins) or not ins[i]:continue
        v=ins[i]
        check((types[v]==typ if typ else types[v] in ({TensorProto.FLOAT} if conv else real)) and
              (scalar(v) or compatible(dims(v), shape)),"Unsupported scale or zero-point type or shape.")
    if scaled:
        check(types[outs[0]] in carriers and types[ins[1]]==types[ins[4]]==types[ins[6]] and
              all(same(ins[i],ins[i+1]) for i in [1,4,6]),"Scale and zero-point pairs must match.")
    else:check(types[outs[0]]==TensorProto.INT32,"Integer products require an I32 result.")

OPERATIONS = {
    **{op: ("frog.studio." + catalog, ("data",)) for op, catalog in MAP_OPERATIONS.items()},
    "Optional": ("frog.studio.cluster.bundle", ()),
    "OptionalHasElement": ("frog.core.tensor.optional-has.v1", ("data",)),
    "OptionalGetElement": ("frog.core.tensor.optional-get.v1", ("data",)),
    **{op: ("frog.core.tensor." + slug + ".v1", ports) for op, (slug, ports) in GEOMETRY_OPS.items()},
    **{op: ("frog.core.tensor." + slug + ".v1", ports) for op, (slug, ports) in SELECTION_OPS.items()},
    **{op: ("frog.core.tensor." + slug + ".v1", ports) for op, (slug, ports) in SPECTRAL_OPS.items()},
    **{op: ("frog.core.tensor." + slug + ".v1", ports) for op, (slug, ports) in RESAMPLING_OPS.items()},
    "Attention": ("frog.core.tensor.attention.v1", ATTENTION_INPUTS),
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in QUANTIZATION_OPS.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in INDEXED_OPS.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in LOSS_OPS.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in NORMALIZATION_ACTIVATIONS.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in COMPOSED_FUNCTIONS.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in AXIS_INDEX.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in PREDICATES.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in TENSOR_CREATION.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in SLICE_FAMILY.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in REARRANGE_OPERATORS.items()},
    **{op:("frog.core.tensor."+slug+".v1",ports) for op,(slug,ports) in CAST_OPS.items()},
    "ImageDecoder": ("frog.core.tensor.image-decoder.v1", ("encoded_stream",)),
    **{k:("frog.core.tensor."+a+".v1",ports) for k,(a,ports) in TEXT_OPS.items()},
    **{k:("frog.core.tensor.sequence-"+a+".v1",ports) for k,(a,ports) in SEQUENCES.items()},
    **UNARY_TILES,
    **NATIVE_ELEMENTWISE,
    "MatMul": ("frog.core.tensor.matmul.v1",("data","other")),
    "Gemm": ("frog.core.tensor.gemm.v1",("data","other","bias")),
    "ReduceSum": ("frog.core.tensor.reducesum.v1",("data",)),
    "ReduceMean": ("frog.core.tensor.reducemean.v1",("data",)),
    "ReduceProd": ("frog.core.tensor.reduceprod.v1",("data",)),
    "ReduceMin": ("frog.core.tensor.reducemin.v1",("data",)),
    "ReduceMax": ("frog.core.tensor.reducemax.v1",("data",)),
    "ReduceL1": ("frog.core.tensor.reducel1.v1",("data",)),
    "ReduceL2": ("frog.core.tensor.reducel2.v1",("data",)),
    "ReduceLogSum": ("frog.core.tensor.reducelogsum.v1",("data",)),
    "ReduceLogSumExp": ("frog.core.tensor.reducelogsumexp.v1",("data",)),
    "ReduceSumSquare": ("frog.core.tensor.reducesumsquare.v1",("data",)),
    "Div": ("frog.core.tensor.div.v1",("data",)),
    "Pow": ("frog.core.tensor.pow.v1",("data",)),
    "Min": ("frog.core.tensor.min.v1",("data",)),
    "Max": ("frog.core.tensor.max.v1",("data",)),
    "Sum": ("frog.core.tensor.sum.v1",("data",)),
    "Mean": ("frog.core.tensor.mean.v1",("data",)),
    "Clip": ("frog.core.tensor.clip.v1",("data",)),
    "Selu": ("frog.core.tensor.selu.v1",("data",)),

    "Expand": ("frog.core.tensor.expand.v1",("data",)),
    "Flatten": ("frog.core.tensor.flatten.v1",("data",)),
    "Squeeze": ("frog.core.tensor.squeeze.v1",("data",)),
    "Transpose": ("frog.core.tensor.transpose.v1",("data",)),
    "Gather": ("frog.core.tensor.gather.v1",("data",)),
    "Concat": ("frog.core.tensor.concat.v1",("data",)),
    "Split": ("frog.core.tensor.split.v1",("data",)),

    "Softmax": ("frog.core.tensor.softmax.v1",("data",)),
    "LogSoftmax": ("frog.core.tensor.log-softmax.v1",("data",)),
    "Hardmax": ("frog.core.tensor.hardmax.v1",("data",)),

    "Pad": ("frog.core.tensor.pad.v1",("data","pads","fill","axes")),
    "BatchNormalization": ("frog.core.tensor.batch-normalization.v1",("data","scale","bias","mean","variance")),
    "Constant": (None, ()),
    "LpPool": ("frog.core.tensor.lp-pool.v1", ("data",)),
    "GlobalLpPool": ("frog.core.tensor.global-lp-pool.v1", ("data",)),
    "MaxPool": ("frog.core.tensor.max-pool.v1", ("data",)),
    "AveragePool": ("frog.core.tensor.average-pool.v1", ("data",)),
    "GlobalMaxPool": ("frog.core.tensor.global-max-pool.v1", ("data",)),
    "GlobalAveragePool": ("frog.core.tensor.global-average-pool.v1", ("data",)),
    "Conv": ("frog.core.tensor.conv.v1", ("data", "weights", "bias")),
    "Reshape": ("frog.core.tensor.reshape.v1", ("data", "shape")),
    "Unsqueeze": ("frog.core.tensor.unsqueeze.v1", ("data", "axes")),
    **{op: (f"frog.core.{op.lower()}.onnx-multidirectional.v1", ("a", "b"))
       for op in NUMERIC_BINARY},
}
NUMERIC_TYPES = {
    TensorProto.INT8: "i8", TensorProto.INT16: "i16", TensorProto.INT32: "i32", TensorProto.INT64: "i64",
    TensorProto.UINT8: "u8", TensorProto.UINT16: "u16", TensorProto.UINT32: "u32", TensorProto.UINT64: "u64",
    TensorProto.FLOAT: "f32", TensorProto.DOUBLE: "f64",
}
COMPACT_FLOAT_TYPES = {TensorProto.FLOAT16, TensorProto.BFLOAT16}
ONNX_FLOAT6_TYPES = {TensorProto.FLOAT6E2M3, TensorProto.FLOAT6E3M2}
ONNX_FLOAT6_OPERATORS = {"Cast", "QuantizeLinear", "DequantizeLinear",
                        "Optional", "OptionalGetElement", "OptionalHasElement"}
ONNX_FLOAT8_PRODUCT_TYPES = {TensorProto.FLOAT8E4M3FN, TensorProto.FLOAT8E4M3FNUZ,
                            TensorProto.FLOAT8E5M2, TensorProto.FLOAT8E5M2FNUZ}
ONNX_ARITHMETIC_TYPES = NUMERIC_TYPES.keys() | COMPACT_FLOAT_TYPES
SIGNED_INTEGER_TYPES = {TensorProto.INT8, TensorProto.INT16, TensorProto.INT32, TensorProto.INT64}
NUMERIC_NAMES = {leaf: {"i": "Int", "u": "UInt", "f": "Float"}[leaf[0]] + leaf[1:]
                 for leaf in NUMERIC_TYPES.values()}
# Visible size names mirror Studio's numeric widget representations.
COMPACT_CAST_TYPES = {
    TensorProto.FLOAT16: ("f16","Float16"), TensorProto.BFLOAT16: ("bf16","BFloat16"),
    TensorProto.FLOAT8E4M3FN: ("f8e4m3fn","Float8E4M3FN"), TensorProto.FLOAT8E4M3FNUZ: ("f8e4m3fnuz","Float8E4M3FNUZ"),
    TensorProto.FLOAT8E5M2: ("f8e5m2","Float8E5M2"), TensorProto.FLOAT8E5M2FNUZ: ("f8e5m2fnuz","Float8E5M2FNUZ"),
    TensorProto.FLOAT8E8M0: ("f8e8m0","Float8E8M0"), TensorProto.FLOAT4E2M1: ("f4e2m1","Float4E2M1"),
    TensorProto.FLOAT6E2M3: ("f6e2m3","Float6E2M3"), TensorProto.FLOAT6E3M2: ("f6e3m2","Float6E3M2"),
    TensorProto.INT2: ("i2","Int2"), TensorProto.UINT2: ("u2","UInt2"),
    TensorProto.INT4: ("i4","Int4"), TensorProto.UINT4: ("u4","UInt4"),
}
DRAWABLE_NUMERIC={**NUMERIC_TYPES,**{kind:fields[0] for kind,fields in COMPACT_CAST_TYPES.items()}}
CAST_TYPES={TensorProto.STRING:"string",TensorProto.BOOL:"bool",**DRAWABLE_NUMERIC}
NUMERIC_NAMES.update(COMPACT_CAST_TYPES.values())
COMPLEX_TYPES = {TensorProto.COMPLEX64: "c32", TensorProto.COMPLEX128: "c64"}
TENSOR_TYPES = {**CAST_TYPES, **COMPLEX_TYPES}
COMPLEX_REPRESENTATION = {
    "c32": ("Complex<Float32>", "complex_float32"),
    "c64": ("Complex<Float64>", "complex_float64"),
}


def tensor_array(tensor):
    if tensor.data_type not in COMPLEX_TYPES or tensor.HasField("raw_data"):
        return numpy_helper.to_array(tensor)

    import numpy as np
    field, carrier = ("float_data", "<c8") if tensor.data_type == TensorProto.COMPLEX64 else ("double_data", "<c16")
    count = math.prod(tensor.dims)
    if len(getattr(tensor, field)) != 2 * count:
        raise ValueError("The packed complex tensor has a different number of components than its shape.")
    if count == 0:
        return np.empty(tuple(tensor.dims), dtype=carrier)

    # Accessing a protobuf float component as a Python float can quiet a
    # signaling Float32 NaN. Keep the original little-endian component bytes.
    packed = TensorProto()
    packed.CopyFrom(tensor)
    packed.DiscardUnknownFields()
    for descriptor, _ in packed.ListFields():
        if descriptor.name != field:
            packed.ClearField(descriptor.name)
    encoded = packed.SerializeToString()
    payload_size = count * np.dtype(carrier).itemsize
    return np.frombuffer(encoded, dtype=carrier, count=count,
                         offset=len(encoded) - payload_size).reshape(tuple(tensor.dims))


def complex_lexeme(value):
    if math.isfinite(value.real) and math.isfinite(value.imag):
        return f"{value.real:.17g}{value.imag:+.17g}i"
    import numpy as np
    scalar = np.asarray(value)
    size = scalar.dtype.itemsize // 2
    real, imaginary = scalar.reshape(1).view(f"u{size}")
    return f"ieee:{int(real):0{size * 2}x},{int(imaginary):0{size * 2}x}"


def complex_tensor_lexemes(values):
    import numpy as np
    return np.asarray([complex_lexeme(value) for value in values.flat], dtype=object).reshape(values.shape).tolist()


def cast_target(node):
    attr=next(a for a in node.attribute if a.name=="to")
    if attr.type==onnx.AttributeProto.INT:return attr.i
    try:return TensorProto.DataType.Value(attr.s.decode("ascii").upper())
    except (UnicodeDecodeError,ValueError):return None

def cast_ports(node,schema,where):
    require(len(node.input)==len(schema.inputs) and all(node.input) and len(node.output)==1 and node.output[0],
            "operator_schema",where,"Unexpected cast connector count.")
    attrs={a.name:a for a in node.attribute}
    require(len(attrs)==len(node.attribute) and all(k in schema.attributes for k in attrs)
            and all(k in attrs for k,v in schema.attributes.items() if v.required),
            "attribute_unavailable",where,"Missing or unsupported cast attribute for the selected opset.")
    if "to" in attrs:
        a=attrs["to"]
        require(a.type==(onnx.AttributeProto.STRING if schema.since_version==1 else onnx.AttributeProto.INT) and cast_target(node) in CAST_TYPES,"type_unavailable",where,"Unsupported Cast destination type.")
    if "saturate" in attrs:
        a=attrs["saturate"]
        require(a.type==onnx.AttributeProto.INT and a.i in (0,1),"attribute_unavailable",where,"Expected saturate 0 or 1.")
    if "round_mode" in attrs:
        a=attrs["round_mode"]
        require(a.type==onnx.AttributeProto.STRING and a.s in (b"up",b"down",b"nearest"),"attribute_unavailable",where,"Unknown exponent rounding mode.")

def check_cast(node,shapes,types,opset,where):
    schema=onnx.defs.get_schema(node.op_type,opset,"")
    allowed={t.type_param_str:set(t.allowed_type_strs) for t in schema.type_constraints}
    for wire,formal in zip([*node.input,*node.output],[*schema.inputs,*schema.outputs]):
        kind=types.get(wire)
        require(kind in CAST_TYPES and shapes.get(wire) is not None and
                f"tensor({TensorProto.DataType.Name(kind).lower()})" in allowed[formal.type_str],
                "type_unavailable",where,"The cast connector type is outside the selected schema.")
    target=cast_target(node) if node.op_type=="Cast" else types[node.input[1]]
    require(target==types[node.output[0]] and shapes[node.input[0]]==shapes[node.output[0]],"cast_result",where,
            "Cast must preserve the data dimensions and produce the selected element type.")

MIN_IR, MAX_IR = 3, min(14, onnx.IR_VERSION)
MIN_OPSET, MAX_OPSET = 6, min(28, onnx.defs.onnx_opset_version())
UI = {
    "en": ("Inputs", "Outputs", "Suggested control — ONNX input: ", "Suggested indicator — ONNX output: "),
    "fr": ("Entrées", "Sorties", "Contrôle suggéré — entrée ONNX : ", "Indicateur suggéré — sortie ONNX : "),
    "it": ("Ingressi", "Uscite", "Controllo suggerito — ingresso ONNX: ", "Indicatore suggerito — uscita ONNX: "),
    "zh": ("输入", "输出", "建议控件 — ONNX 输入：", "建议指示器 — ONNX 输出："),
    "ja": ("入力", "出力", "推奨コントロール — ONNX 入力: ", "推奨インジケーター — ONNX 出力: "),
    "de": ("Eingänge", "Ausgänge", "Vorgeschlagenes Bedienelement — ONNX-Eingang: ", "Vorgeschlagener Indikator — ONNX-Ausgang: "),
    "es": ("Entradas", "Salidas", "Control sugerido — entrada ONNX: ", "Indicador sugerido — salida ONNX: "),
}


class ImportRefusal(ValueError):
    def __init__(self, code, location, message):
        super().__init__(message)
        self.diagnostic = {"code": "onnx_import." + code, "source": location, "message": message}


class _RegionalRangeLimits(Exception):
    def __init__(self, indices):
        self.indices = indices


class _RegionalSingletonReturns(Exception):
    def __init__(self, returns):
        self.returns = returns


def require(condition, code, location, message):
    if not condition:
        raise ImportRefusal(code, location, message)


def open_model_source(path):
    # Check the opened file before touching its contents. A read of
    # MAX_MODEL_BYTES + 1 would allocate 10 GiB even for a tiny graph.
    with path.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        require(size <= MAX_MODEL_BYTES, "model_budget", "/",
                f"Maximum ONNX size is {MAX_MODEL_GIB} GiB.")
        require(size > 0, "decode", "/", "The ONNX file is empty.")
        return mmap.mmap(stream.fileno(), size, access=mmap.ACCESS_READ)


def source_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stable_id(kind, name):
    digest = hashlib.sha256(name.encode("utf-8")).hexdigest()
    return f"onnx-{kind}-{digest[:24]}"


def bounds(x, y, width, height):
    return {"x": x, "y": y, "width": width, "height": height}


def shape(value, location, limit=compact.PREVIEW):
    typ = value.type
    require(typ.HasField("tensor_type"), "type_unavailable", location, "Expected a tensor declaration.")
    tensor = typ.tensor_type
    require(tensor.elem_type in TENSOR_TYPES, "type_unavailable", location,
            "Expected BOOL or a supported numeric tensor.")
    require(tensor.HasField("shape"), "shape_unavailable", location, "An explicit shape is required; unknown rank is not a scalar.")
    dimensions = tensor.shape.dim
    if not (len(dimensions) <= 16 and all(d.HasField("dim_value") and 0 <= d.dim_value <= limit for d in dimensions)
            and math.prod(d.dim_value for d in dimensions) <= limit):
        sizes = [d.dim_value if d.HasField("dim_value") else "?" for d in dimensions[:16]]
        cells = f" ({math.prod(sizes)} cells)" if len(dimensions) <= 16 and "?" not in sizes else ""
        raise ImportRefusal("shape_unavailable", location,
                            f"Tensor {value.name!r} has shape {sizes}{'...' if len(dimensions) > 16 else ''}{cells}. "
                            f"The inline editor needs fixed rank up to 16 and at most {limit} preview cells.")
    return tuple(d.dim_value for d in dimensions)


def describe(model):
    if isinstance(model, (ConditionalImport, GradientImport)):
        model = model.original
    def declaration(v):
        payload = unwrapped_value(v)
        carrier = declared_map(payload, "/graph/value/" + v.name)
        if carrier is not None:
            return dict(name=v.name, type=carrier.canonical, sequence=carrier.sequence, shape=None)
        t = (sequence_descriptor(payload) if v.type.HasField("optional_type") else None)
        result = {}
        if v.type.HasField("optional_type"):
            result.update(optional=True, sequence=t is not None)
        if t is None:
            t = payload.type.tensor_type
        return dict(result, name=v.name,
                    type=TensorProto.DataType.Name(t.elem_type) if t.elem_type else "UNDEFINED",
                    shape=[d.dim_value if d.HasField("dim_value") else d.dim_param or "?" for d in t.shape.dim]
                    if t.HasField("shape") else None)
    return {"ir_version": model.ir_version,
            "opsets": [{"domain": x.domain or "ai.onnx", "version": x.version} for x in model.opset_import],
            "inputs": [declaration(v) for v in model.graph.input],
            "outputs": [declaration(v) for v in model.graph.output],
            "operations": [{"name": n.name, "domain": n.domain or "ai.onnx", "operator": n.op_type} for n in model.graph.node],
            "initializers": [{"name": t.name, "type": TensorProto.DataType.Name(t.data_type), "shape": list(t.dims),
                              "encoding": "external" if t.data_location == TensorProto.EXTERNAL else "raw_data" if t.HasField("raw_data") else "typed_fields"}
                             for t in model.graph.initializer],
            "available_profile": {"cast_only_legacy_opsets": [1, MIN_OPSET-1], "ir": [MIN_IR, MAX_IR], "ai.onnx_opset": [MIN_OPSET, MAX_OPSET],
                                  "operators": [op for op in OPERATIONS if op not in ML_TENSOR_OPS and op not in MAP_OPERATIONS],
                                  "structures": STRUCTURES,
                                  TRAINING_DOMAIN: {"opsets": [1], "operators": list(TRAINING_OPTIMIZERS),
                                                    "graph_transformations": ["Gradient"]},
                                  FLEX_DOMAIN: {"opsets": [1], "graph_transformations": ["FlexAttention"],
                                                "modifier_structure": "frog.studio.structures.sequence_structure"},
                                  "loop_without_trip_count": "frog.studio.structures.while_loop",
                                  "ai.onnx.ml": {"opsets": [1, 5], "operators": [*ML_TENSOR_OPS, *MAP_OPERATIONS]}, "types": ["BOOL", *(TensorProto.DataType.Name(t) for t in NUMERIC_TYPES)],
                                  "shape_profiles": {"BOOL": "fixed tensors on typed reductions and views; legacy logical gates accept scalar or rank-1 length 1..64",
                                  "numeric_binary": "matching numeric types, rank 0..16, 10 GiB per tensor, 4096 inline preview cells"}}}


def model_shapes(model, conditional_values=frozenset(), reduction_shapes=None):
    if reduction_shapes is None:
        reduction_shapes = _reduction_wire_shapes(model.graph)
    opset = next((entry.version for entry in model.opset_import if not entry.domain), 0)
    range_extents = _range_wire_extents(model.graph, opset)
    dynamic=sequence_results(model.graph) | conditional_values | reduction_shapes.keys() | range_extents.keys()
    large=geometry_outputs(model.graph)
    result = {}
    for group in (model.graph.input, model.graph.output, model.graph.value_info):
        for value in group:
            location = "/graph/value/" + value.name
            if value.name in reduction_shapes:
                proven = reduction_shapes[value.name]
                tensor = value.type.tensor_type
                if tensor.HasField("shape"):
                    declared = value_shape(value, location, dynamic, large)
                    require(len(declared) == len(proven) and
                            all(a is None or b is None or a == b for a, b in zip(declared, proven)),
                            "shape_unavailable", location, "The declaration disagrees with the proven reduction shape.")
                value = onnx.helper.make_tensor_value_info(value.name, tensor.elem_type, proven)
            dims = value_shape(value, location, dynamic, large)
            if value.name in range_extents:
                require(dims is not None and len(dims) == 1, "shape_unavailable", location,
                        "A varying Range result and its pointwise derivatives have rank one.")
                dims = (None,)
            result[value.name] = dims
    result.update({t.name: tuple(t.dims) for t in model.graph.initializer})
    return result


def name(value, location, maximum=MAX_NAME_LENGTH):
    require(bool(value) and len(value) <= maximum and all(ch.isprintable() for ch in value),
            "name_unavailable", location, "Expected a nonempty printable name within the preview size budget.")


IEEE_FLOAT_WORDS = {
    TensorProto.FLOAT8E4M3FN: (TensorProto.UINT8, "uint8", "E4M3FN"),
    TensorProto.FLOAT8E4M3FNUZ: (TensorProto.UINT8, "uint8", "E4M3FNUZ"),
    TensorProto.FLOAT8E5M2: (TensorProto.UINT8, "uint8", "E5M2"),
    TensorProto.FLOAT8E5M2FNUZ: (TensorProto.UINT8, "uint8", "E5M2FNUZ"),
    TensorProto.FLOAT16: (TensorProto.UINT16, "uint16", "FP16"),
    TensorProto.BFLOAT16: (TensorProto.UINT16, "uint16", "BF16"),
    TensorProto.FLOAT: (TensorProto.UINT32, "uint32", "SGL"),
    TensorProto.DOUBLE: (TensorProto.UINT64, "uint64", "DBL"),
}


def has_nonfinite_float(tensor, values):
    import numpy as np
    return ((values.dtype.kind == "f" or tensor.data_type in IEEE_FLOAT_WORDS)
            and not np.isfinite(values).all())


def constant_tensor(op, location, *, resource=False):
    """Decode literals into the native scalar or array carrier, preserving their element type."""
    import numpy as np
    require(len(op.attribute) == 1, "constant_attribute", location, "Constant requires exactly one value attribute.")
    attr = op.attribute[0]
    types = onnx.AttributeProto
    if attr.name == "value" and attr.type == types.TENSOR:
        tensor = attr.t
    elif attr.name in ("value_string","value_strings"):
        single=attr.name=="value_string"
        require(attr.type==(types.STRING if single else types.STRINGS),"constant_attribute",location,"Invalid string constant encoding.")
        vals=[attr.s] if single else list(attr.strings)
        tensor=onnx.helper.make_tensor("literal",TensorProto.STRING,[] if single else [len(vals)],[utf8_text(v) for v in vals])
    elif attr.name == "sparse_value" and attr.type == types.SPARSE_TENSOR:
        item = attr.sparse_tensor
        dims = list(item.dims)
        shape(onnx.helper.make_tensor_value_info("dense", item.values.data_type, dims), location)
        for part in (item.values, item.indices):
            require(not part.external_data and part.data_location != TensorProto.EXTERNAL, "external_initializer_unavailable",
                    location, "A constant must embed its tensor data.")
        require(len(item.values.dims) == 1 and 0 <= item.values.dims[0] <= math.prod(dims), "constant_sparse",
                location, "Invalid sparse element count.")
        count = item.values.dims[0]
        require(item.indices.data_type == TensorProto.INT64 and list(item.indices.dims) in ([count], [count, len(dims)]),
                "constant_sparse", location, "Expected flattened indices or coordinate rows.")
        values = numpy_helper.to_array(item.values)
        indices = numpy_helper.to_array(item.indices)
        dense = np.zeros(dims, dtype=values.dtype)
        if indices.ndim == 1:
            linear = indices
        else:
            require(all(0 <= int(k) < dims[i] for row in indices for i,k in enumerate(row)),
                    "constant_sparse", location, "A sparse coordinate is outside the tensor.")
            linear = [sum(int(k) * math.prod(dims[i+1:]) for i,k in enumerate(row)) for row in indices]
        require(all(0 <= int(k) < dense.size for k in linear) and all(a < b for a,b in zip(linear,linear[1:])),
                "constant_sparse", location, "Sparse positions must increase strictly within the tensor.")
        for index, value in zip(linear,values,strict=True):
            dense.flat[int(index)] = value
        tensor = numpy_helper.from_array(dense)
    else:
        abbreviations = {
            "value_float": (types.FLOAT, "float32", "f"), "value_floats": (types.FLOATS, "float32", "floats"),
            "value_int": (types.INT, "int64", "i"), "value_ints": (types.INTS, "int64", "ints")
        }
        descriptor = abbreviations.get(attr.name)
        require(descriptor is not None and attr.type == descriptor[0], "constant_attribute", location,
                f"Constant attribute {attr.name!r} has no qualified native carrier for this encoding.")
        tensor = numpy_helper.from_array(np.asarray(getattr(attr, descriptor[2]), dtype=descriptor[1]))
    require(not tensor.external_data and tensor.data_location != TensorProto.EXTERNAL, "external_initializer_unavailable",
            location, "A constant must embed its tensor data.")
    if resource:
        compact.logical_bytes("literal",tensor.dims,tensor.data_type)
    else:
        shape(onnx.helper.make_tensor_value_info("literal", tensor.data_type, list(tensor.dims)), location)
    arr = tensor_array(tensor)
    require(not has_nonfinite_float(tensor, arr) or tensor.data_type in IEEE_FLOAT_WORDS, "initializer_value", location,
            "A non-finite constant requires an exact draft encoding.")
    return tensor



LP_POOL_OPS = {"LpPool": (1,2,11,18,22), "GlobalLpPool": (1,2,22)}
POOL_OPS={"MaxPool","AveragePool","GlobalMaxPool","GlobalAveragePool",*LP_POOL_OPS}

AXIS_NORMALIZATIONS={"Softmax","LogSoftmax","Hardmax"}
PAD_BATCH={"Pad","BatchNormalization"}
PAD_MODES=(b"constant",b"edge",b"reflect",b"wrap")

def pad_batch_settings(node,schema):
    values={a.name:onnx.helper.get_attribute_value(a) for a in node.attribute}
    if node.op_type=="Pad":return values,None
    if schema.since_version<=6:training=not bool(values.get("is_test",0))
    elif schema.since_version<14:training=any(node.output[1:])
    else:training=bool(values.get("training_mode",0))
    return values,training

TENSOR_VIEWS = {
    "Expand": ("shape",), "Flatten": (), "Squeeze": ("axes",), "Transpose": (),
    "Gather": ("indices",), "Concat": (), "Split": ("sizes",)
}

def view_connector(first, index):
    return first if index == 0 else f"{first}_{index + 1}"

def view_attributes(node):
    return {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}


def uses_split_v1_lengths(node, version):
    return (version == 1 and not node.domain and node.op_type == "Split"
            and len(node.input) == 2 and bool(node.input[1]))

REDUCTIONS = {"Reduce"+k for k in ("Sum","Mean","Prod","Min","Max","L1","L2","LogSum","LogSumExp","SumSquare")}
ROUNDING_OPERATORS = {"Ceil", "Floor", "Round"}
REDUCTION_SHAPE_PRESERVING = UNARY_TILES.keys() | ROUNDING_OPERATORS | {"Cast", "CastLike"} | {"Expm1", "Log1p"}
VARIADIC_MATH = {"Min","Max","Sum","Mean"}
MATRIX_PRODUCTS = {"MatMul","Gemm"}
DYNAMIC_POINTWISE = ROUNDING_OPERATORS | AXIS_NORMALIZATIONS | {"Abs", "Elu", "Neg", "Relu", "Sign"} | {"Expm1", "Log1p"}
TENSOR_MATH = MATRIX_PRODUCTS | REDUCTIONS | VARIADIC_MATH | {"Div","Pow","Clip","Selu"}

def validate_math_ports(node, schema, where):
    ins = list(node.input)
    require(schema.min_input <= len(ins) <= schema.max_input and ins and ins[0] and
            len(node.output)==1 and node.output[0], "operator_schema", where, "Invalid tensor math connector count.")
    if node.op_type == "Gemm":
        require(all(ins[:schema.min_input]), "operator_schema", where, "A required matrix product operand is missing.")
    if node.op_type in VARIADIC_MATH:
        require(len(ins)<=MAX_TENSOR_NODE_ARITY, "terminal_count", where, f"This tile supports up to {MAX_TENSOR_NODE_ARITY} ordered inputs.")
    require(all(ins) or node.op_type in REDUCTIONS or node.op_type in ("Clip","Gemm"),
            "operator_schema",where,"A required operand is missing.")
    attrs=view_attributes(node)
    require(len(attrs)==len(node.attribute) and all(a.name in schema.attributes and
            a.type==int(schema.attributes[a.name].type) for a in node.attribute) and
            all(not a.required or k in attrs for k,a in schema.attributes.items()),
            "attribute_unavailable",where,"Unknown, repeated or missing math attribute.")
    if "consumed_inputs" in attrs:
        hints = attrs["consumed_inputs"]
        require(len(hints) == len(ins) and all(flag in (0, 1) for flag in hints),
                "attribute_unavailable", where, "Expected one legacy storage hint per operand, zero or one.")
    for key in ("keepdims", "noop_with_empty_axes"):
        require(attrs.get(key, 0) in (0, 1), "attribute_unavailable", where, key + " must be 0 or 1.")
    if node.op_type != "Gemm":
        require(attrs.get("broadcast", 0) in (0, 1), "attribute_unavailable", where, "broadcast must be 0 or 1.")

def historical_rhs_shape(left, right, attrs, where):
    if not attrs.get("broadcast", 0):
        require(left == right and "axis" not in attrs, "broadcast_unavailable", where,
                "Historical operands require equal shapes or explicit broadcasting.")
        return right
    trailing = len(left) - len(right)
    axis = attrs.get("axis", trailing)
    require(0 <= axis <= trailing, "broadcast_unavailable", where, "Invalid historical broadcast axis.")
    require(math.prod(right) == 1 or right == left[axis:axis + len(right)],
            "broadcast_unavailable", where,
            "Historical broadcasting requires one element or an exact contiguous slice of the left shape.")
    return (1,) * axis + right + (1,) * (trailing - axis)


def math_broadcast(shapes, where, *, runtime_extents=False):
    shape=()
    for dims in shapes:
        n=max(len(shape),len(dims))
        a=(1,)*(n-len(shape))+shape
        b=(1,)*(n-len(dims))+dims
        require(all(x == y or x == 1 or y == 1 or (runtime_extents and (x is None or y is None))
                    for x, y in zip(a, b)), "broadcast_unavailable", where, "The operand shapes cannot broadcast.")
        shape = tuple(y if x == 1 or (runtime_extents and x is None and y != 1) else x for x, y in zip(a, b))
    return shape

def require_compact_schema_type(schema, index, leaf, where):
    token = "tensor(" + TensorProto.DataType.Name(leaf).lower() + ")"
    param = schema.inputs[index].type_str
    allowed = next((t.allowed_type_strs for t in schema.type_constraints if t.type_param_str == param), (param,))
    require(token in allowed, "type_unavailable", where, "This operator revision does not admit the element type.")


def gemm_left_shape(shape, attrs):
    if len(shape) > 1 and attrs.get("transA", 0):
        return (*shape[:-2], shape[-1], shape[-2])
    return shape


def validate_math(node,schema,shapes,types,where,inferred):
    op=node.op_type
    ins=list(node.input)
    require(all(k in shapes and k in types for k in ins if k),"shape_unavailable",where,"A concrete operand declaration is required.")
    var_types={}
    constraints={tc.type_param_str:tc.allowed_type_strs for tc in schema.type_constraints}
    for i,k in enumerate(ins):
        if not k:continue
        param=schema.inputs[min(i,len(schema.inputs)-1)].type_str
        typ="tensor("+TensorProto.DataType.Name(types[k]).lower()+")"
        if param in constraints:
            require(typ in constraints[param] and var_types.setdefault(param,typ)==typ,
                    "type_unavailable",where,"Inconsistent ONNX operand types.")
        else:
            require(typ==param,"type_unavailable",where,"Parameter type differs from its schema.")
    attrs=view_attributes(node)
    src=shapes[ins[0]]
    out=node.output[0]
    leaf=types[ins[0]]
    dims=src
    runtime_extents = False
    if op in MATRIX_PRODUCTS:
        a,b=(shapes[k] for k in ins[:2])
        require(bool(a) and bool(b),"shape_unavailable",where,"A matrix product requires two non-scalar operands.")
        if op=="Gemm":
            if schema.since_version < 29:
                require(len(a) == 2, "shape_unavailable", where, "Historical Gemm requires a rank-two left operand.")
            require(len(b) == 2, "shape_unavailable", where, "Gemm requires a rank-two right operand.")
            a = gemm_left_shape(a, attrs)
            if attrs.get("transB", 0): b = b[::-1]
            dims = (*a[:-1], b[1])
            runtime_extents = None in a or None in b
            require(a[-1] == b[0] or None in (a[-1], b[0]),
                    "shape_unavailable", where, "The two inner matrix dimensions must agree.")
            if len(ins)>2 and ins[2]:
                bias=shapes[ins[2]]
                if "broadcast" in schema.attributes and not attrs.get("broadcast",0):
                    require(None not in dims and bias == dims, "broadcast_unavailable", where,
                            "This historical Gemm requires equal bias and result shapes.")
                else:
                    require(len(bias) <= len(dims) and all(value == 1 or None in (value, extent) or value == extent
                            for value, extent in zip(reversed(bias), reversed(dims))),
                            "broadcast_unavailable", where, "Bias must broadcast into the Gemm result shape.")
        else:
            left=(1,*a) if len(a)==1 else a
            right=(*b,1) if len(b)==1 else b
            runtime_extents = None in a or None in b
            require(left[-1] == right[-2] or None in (left[-1], right[-2]),
                    "shape_unavailable", where, "The two inner matrix dimensions must agree.")
            batch = math_broadcast([left[:-2], right[:-2]], where, runtime_extents=runtime_extents)
            dims = batch + (left[-2],) * (len(a) > 1) + (right[-1],) * (len(b) > 1)
    elif op in REDUCTIONS:
        keep=attrs.get("keepdims",1)
        noop=attrs.get("noop_with_empty_axes",0)
        axes=attrs.get("axes",[])
        if len(ins)>1 and ins[1]:
            k=ins[1]
            count = shapes[k][0] if shapes[k] is not None and len(shapes[k]) == 1 else -1
            require((count is None and keep) or (count is not None and 0 <= count <= len(src)),
                    "shape_unavailable", where, "Axes need a bounded I64 vector or a result with keepdims.")
            # A graph input also listed as an initializer can be overridden at Run.
            axes=None
            if not any(v.name==k for v in inferred.graph.input):
                literal=next((v for v in inferred.graph.initializer if v.name==k),None)
                if literal is None:
                    literal=next((constant_tensor(n,where) for n in inferred.graph.node if n.op_type=="Constant" and n.output[0]==k),None)
                if literal is not None:axes=numpy_helper.to_array(literal).tolist()
            if shapes[k][0]==0:axes=[]
        if axes is not None:
            axes=axes if axes or noop else list(range(len(src)))
            sel={a if a>=0 else a+len(src) for a in axes}
            require(len(sel)==len(axes) and all(0<=j<len(src) for j in sel),"shape_unavailable",where,"Invalid or duplicate reduction axes.")
            dims=tuple(1 if i in sel else d for i,d in enumerate(src) if keep or i not in sel)
        else:
            # At Run the values on the axes wire select the dimensions.
            rank=len(src) if keep else len(src)-shapes[ins[1]][0]
            require(out in shapes and len(shapes[out])==rank,"shape_unavailable",where,"A runtime axes vector needs a fixed output rank.")
            dims=shapes[out]
    elif op=="Clip":
        require(all(not k or shapes[k]==() for k in ins[1:]),"shape_unavailable",where,"Clip bounds must be scalars.")
    elif op in VARIADIC_MATH:
        operands=[shapes[k] for k in ins]
        if schema.since_version<8:
            require(all(d==src for d in operands),"broadcast_unavailable",where,"This variadic revision requires equal shapes.")
        runtime_extents = op == "Sum" and schema.since_version >= 8 and any(None in shape for shape in operands)
        dims=math_broadcast(operands,where,runtime_extents=runtime_extents)
    elif op in HISTORICAL_POINTWISE:
        rhs=shapes[ins[1]]
        if "broadcast" in schema.attributes:
            historical_rhs_shape(src, rhs, attrs, where)
        else:
            dims=math_broadcast([src,rhs],where)
    if out not in types and out not in shapes:
        inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(out,leaf,dims))
        types[out],shapes[out]=leaf,dims
    declared = shapes.get(out)
    compatible = (runtime_extents and declared is not None and len(declared) == len(dims) and
                  all(want is None or actual is None or want == actual for want, actual in zip(dims, declared)))
    require(types.get(out) == leaf and (declared == dims or compatible),
            "shape_unavailable", where, "Unexpected math result type or shape.")

def validate_view_ports(node, schema, where):
    ins, outs = node.input, node.output
    require(schema.min_input <= len(ins) <= schema.max_input and ins and ins[0] and
            schema.min_output <= len(outs) <= schema.max_output and all(outs) and len(set(outs)) == len(outs),
            "operator_schema", where, "Invalid tensor transformation connectors.")
    if node.op_type in ("Concat","Split"):
        require(len(ins if node.op_type=="Concat" else outs)<=MAX_TENSOR_NODE_ARITY,"terminal_count",where,
                f"This Studio tile supports up to {MAX_TENSOR_NODE_ARITY} ordered terminals.")
    if node.op_type not in ("Squeeze", "Split"):
        require(all(ins), "operator_schema", where, "A required tensor input is missing.")
    attrs = view_attributes(node)
    require(len(attrs) == len(node.attribute) and
            all(a.name in schema.attributes and int(schema.attributes[a.name].type) == a.type for a in node.attribute) and
            all(not a.required or k in attrs for k,a in schema.attributes.items()),
            "attribute_unavailable", where, "Required, repeated or unknown tensor attribute.")
    if node.op_type == "Split":
        sizes = len(ins) == 2 and bool(ins[1])
        require(not (sizes and "split" in attrs), "operator_schema", where, "Split has two size specifications.")
        if schema.since_version >= 18:
            require(sizes != ("num_outputs" in attrs) and attrs.get("num_outputs", len(outs)) == len(outs),
                    "operator_schema", where, "Supply section sizes or the actual number of output sections.")

def historical_reshape_dimensions(source, target, where):
    require(len(target) <= 16 and target.count(-1) <= 1 and
            all(extent >= -1 and (extent != 0 or axis < len(source))
                for axis, extent in enumerate(target)),
            "shape_unavailable", where, "Invalid historical Reshape dimensions.")
    shape = [source[axis] if extent == 0 else extent for axis, extent in enumerate(target)]
    count = math.prod(source)
    known = math.prod(extent for extent in shape if extent != -1)
    if -1 in shape:
        require(known > 0 and count % known == 0,
                "shape_unavailable", where, "Cannot infer the historical Reshape dimension.")
        shape[shape.index(-1)] = count // known
    else:
        require(known == count, "shape_unavailable", where,
                "Historical Reshape must preserve the element count.")
    return tuple(shape)


def _singleton_axes_compatible(smaller, larger):
    """Check whether the two shapes differ only by singleton axes, in order."""
    consumed = {0}
    for extent in larger:
        advanced = {axis + 1 for axis in consumed if axis < len(smaller)
                    and (extent is None or smaller[axis] is None or extent == smaller[axis])}
        consumed = consumed | advanced if extent in (None, 1) else advanced
    return len(smaller) in consumed


def known_concat_extents(tensors, axis, where):
    shape = []
    for index, extents in enumerate(zip(*tensors)):
        if index == axis:
            shape.append(None if None in extents else sum(extents))
        else:
            known = {extent for extent in extents if extent is not None}
            require(len(known) <= 1, "shape_unavailable", where,
                    "Concat requires matching dimensions outside its axis.")
            shape.append(next(iter(known), None))
    return tuple(shape)


def validate_view(node, schema, shapes, types, where, inferred):
    op, attrs = node.op_type, view_attributes(node)
    data = node.input[0]
    require(all(v in shapes and v in types for v in node.input if v), "shape_unavailable", where,
            "An input needs an exact tensor type and fixed dimensions.")
    leaf, src = types[data], shapes[data]
    token = "tensor(" + TensorProto.DataType.Name(leaf).lower() + ")"
    admitted = next((t.allowed_type_strs for t in schema.type_constraints if t.type_param_str == schema.inputs[0].type_str), ())
    require(token in admitted, "type_unavailable", where, "The data type is outside this revision of the ONNX schema.")
    rank = len(src)
    axis = attrs.get("axis", 1 if op in ("Flatten","Concat") else 0)
    if op in ("Gather","Split","Concat","Flatten"):
        require(-rank <= axis < rank + (op == "Flatten"), "transformation_axis", where, "Axis is outside the data rank.")
        if op == "Flatten" and schema.since_version < 11:
            require(axis >= 0, "transformation_axis", where, "This revision of Flatten requires a nonnegative axis.")
        if axis < 0: axis += rank
    def declare(name, dims):
        if name not in types and name not in shapes and dims is not None:
            inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(name, leaf, dims))
            shapes[name],types[name] = dims,leaf
        declared = shapes.get(name)
        dynamic_view = (op in ("Concat", "Transpose") and declared is not None and dims is not None
                        and same_known_extents(declared, dims))
        require(types.get(name)==leaf and name in shapes and (dims is None or declared==dims or dynamic_view),
                "shape_unavailable", where, f"Unexpected or unknown shape/type for {name}.")
    second = node.input[1] if len(node.input)>1 else ""
    if op in ("Squeeze", "Split", "Expand") and second:
        historical_lengths = uses_split_v1_lengths(node, schema.since_version)
        parameter_type = leaf if historical_lengths else TensorProto.INT64
        message = ("Split v1 requires a one-dimensional size tensor of the data type." if historical_lengths else
                   "The dimensions, sizes or axes must be a one-dimensional I64 tensor.")
        require(types[second] == parameter_type and shapes[second] is not None and len(shapes[second]) == 1,
                "type_unavailable", where, message)
    dims = None
    if op == "Flatten":
        dims = (math.prod(src[:axis]), math.prod(src[axis:]))
    elif op == "Transpose":
        perm = attrs.get("perm",list(reversed(range(rank))))
        require(sorted(perm)==list(range(rank)), "transformation_permutation", where, "Invalid axis permutation.")
        dims = tuple(src[i] for i in perm)
    elif op == "Gather":
        require(types[second] in (TensorProto.INT32, TensorProto.INT64), "type_unavailable", where, "Gather needs I32 or I64 indices.")
        dims = src[:axis] + shapes[second] + src[axis+1:]
    elif op == "Concat":
        tensors = [shapes[v] for v in node.input]
        require(all(types[v]==leaf for v in node.input) and all(len(s)==rank for s in tensors),
                "shape_unavailable",where,"Concat requires matching types and ranks.")
        dims = known_concat_extents(tensors, axis, where)
    elif op == "Split":
        n = len(node.output)
        sizes = attrs.get("split")
        extent = src[axis]
        if sizes is None and not second and extent is not None:
            chunk, remainder = divmod(extent, n)
            if "num_outputs" in attrs and remainder:
                chunk += 1
                sizes = [chunk] * (n - 1) + [extent - chunk * (n - 1)]
            else:
                require(not remainder, "shape_unavailable", where, "Equal split requires a divisible dimension.")
                sizes = [chunk] * n
        if sizes is not None:
            require(len(sizes) == n and min(sizes) >= 0 and (extent is None or sum(sizes) == extent),
                    "shape_unavailable", where, "Invalid section lengths.")
        outside = src[:axis] + src[axis + 1:]
        for i, result in enumerate(node.output):
            width = sizes[i] if sizes is not None else None
            inferred_shape = src[:axis] + (width,) + src[axis + 1:]
            declare(result, inferred_shape if sizes is not None or result not in shapes else None)
        sections = [shapes[result] for result in node.output]
        require(all(len(s) == rank and s[:axis] + s[axis + 1:] == outside for s in sections)
                and (not second or shapes[second] == (n,)),
                "shape_unavailable", where, "Split outputs must preserve axes outside the partition.")
        widths = [s[axis] for s in sections]
        known_width = sum(width for width in widths if width is not None)
        require(extent is None or (known_width <= extent if None in widths else known_width == extent),
                "shape_unavailable", where, "Outputs do not form the complete axis partition.")
        return
    elif op == "Squeeze":
        if not second:
            axes=attrs.get("axes")
            if axes is None:dims=tuple(d for d in src if d!=1)
            else:
                require(schema.since_version >= 11 or all(a >= 0 for a in axes), "transformation_axis", where, "This revision of Squeeze requires nonnegative axes.")
                norm={a if a>=0 else a+rank for a in axes}
                require(len(norm)==len(axes) and all(0<=a<rank and src[a]==1 for a in norm),
                        "shape_unavailable",where,"Only distinct singleton axes can be squeezed.")
                dims=tuple(d for i,d in enumerate(src) if i not in norm)
    declare(node.output[0],dims)
    dst=shapes[node.output[0]]
    if op=="Expand":
        require(len(dst)==max(rank,shapes[second][0]) and all(a in (None, 1, b) or b is None
                    for a,b in zip(reversed(src),reversed(dst))),
                "shape_unavailable",where,"Declared Expand output cannot be obtained by broadcasting.")
    if op == "Squeeze" and second:
        axes_count = shapes[second][0]
        require(axes_count is not None and dst is not None and len(dst) == rank - axes_count
                and _singleton_axes_compatible(dst, src),
                "shape_unavailable", where, "Invalid squeeze result rank or dimensions.")

def validate_pad_batch_ports(node,schema,where):
    attrs,training=pad_batch_settings(node,schema)
    require(len(attrs)==len(node.attribute) and all(a.name in schema.attributes and int(schema.attributes[a.name].type)==a.type for a in node.attribute),
            "attribute_unavailable",where,"Unexpected or repeated tensor attribute.")
    if node.op_type=="Pad":
        limit=1 if schema.since_version<11 else 3 if schema.since_version<18 else 4
        require(1<=len(node.input)<=limit and node.input[0] and len(node.output)==1 and node.output[0] and
                (schema.since_version<11 or len(node.input)>1 and bool(node.input[1])),"operator_schema",where,"Invalid Pad connectors.")
        require(attrs.get("mode",b"constant") in PAD_MODES[:4 if schema.since_version>=19 else 3],"pad_mode",where,"Boundary mode unavailable in this opset.")
    else:
        if schema.since_version == 1:
            hints = attrs.get("consumed_inputs", [])
            require(len(hints) == 5 and all(flag in (0, 1) for flag in hints),
                    "attribute_unavailable", where, "Expected five legacy storage hints, zero or one.")
        require(all(attrs.get(a,0) in (0,1) for a in ("spatial","is_test","training_mode")),"operator_schema",where,"Expected a binary mode.")
        require(len(node.input)==5 and all(node.input) and 1<=len(node.output)<=schema.max_output and node.output[0],
                "operator_schema",where,"BatchNormalization requires five input tensors and a primary result.")
        if not training:
            require(not any(node.output[1:]),"operator_schema",where,"Inference exposes the normalized tensor.")
        elif schema.since_version>=14:
            require(len(node.output)==3 and all(node.output),"operator_schema",where,"Training requires the two updated statistics.")

def same_known_extents(left, right):
    return len(left) == len(right) and all(a is None or b is None or a == b for a, b in zip(left, right))


def validate_pad_batch(node,schema,shapes,types,where,inferred):
    attrs,training=pad_batch_settings(node,schema);x=node.input[0]
    require(all(v in types and v in shapes for v in node.input if v),"shape_unavailable",where,"Known input shapes and types are required.")
    dtype=types[x];dims=shapes[x];rank=len(dims);y=node.output[0]
    def declare(name,leaf,shape,*,dynamic=False):
        if not name:return
        if name not in types and name not in shapes and shape is not None:
            inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(name,leaf,shape))
            types[name],shapes[name]=leaf,tuple(shape)
        declared=shapes.get(name)
        compatible=dynamic and declared is not None and same_known_extents(declared, shape)
        require(types.get(name)==leaf and name in shapes and (shape is None or declared==tuple(shape) or compatible),
                "shape_unavailable",where,"Output type or dimensions disagree with the native tensor operation.")
    if node.op_type=="BatchNormalization":
        floating = {TensorProto.FLOAT16, TensorProto.BFLOAT16, TensorProto.FLOAT, TensorProto.DOUBLE}
        require(rank >= 1 and all(types[v] in floating for v in node.input),
                "type_unavailable", where, "Batch normalization requires dense F16, BF16, FLOAT or DOUBLE tensors.")
        scale,bias,mean,var=node.input[1:]
        require(types[scale]==types[bias] and types[mean]==types[var] and
                (schema.since_version>=15 or types[x]==types[scale]) and (schema.since_version>=14 or types[x]==types[mean]),
                "type_unavailable",where,"The parameter types must match this normalization schema.")
        statshape=dims[1:] if not attrs.get("spatial",1) and rank>1 else (dims[1] if rank>1 else 1,)
        parameter_shape=statshape
        for value in node.input[1:]:
            actual=shapes[value]
            require(same_known_extents(parameter_shape, actual), "normalization_geometry", where,
                    "Input statistics do not cover the expected channels.")
            parameter_shape=tuple(a if a is not None else b for a,b in zip(parameter_shape,actual))
        declare(y,dtype,dims,dynamic=True)
        for i,k in enumerate(node.output[1:]):declare(k,types[mean if i%2==0 else var],parameter_shape,dynamic=True)
        return
    require(dtype in TENSOR_TYPES, "type_unavailable", where, "Unsupported Pad element type.")
    require_compact_schema_type(schema, 0, dtype, where)
    editable = {value.name for value in inferred.graph.input}
    tensors = {tensor.name: tensor for tensor in inferred.graph.initializer if tensor.name not in editable}
    def ints(k):
        return list(map(int,numpy_helper.to_array(tensors[k]).ravel())) if k in tensors else None
    if schema.since_version<11:
        pads=attrs.get("pads",attrs.get("paddings"));axes=list(range(rank))
        require(pads is not None and len(pads)==2*rank,"pad_geometry",where,"Historical Pad requires two extents for every axis.")
    else:
        p=node.input[1]; require(types[p]==TensorProto.INT64 and len(shapes[p])==1,"type_unavailable",where,"Pads must be an INT64 vector.")
        axes=list(range(rank));n=rank
        if len(node.input)>3 and node.input[3]:
            a=node.input[3];require(types[a] in (TensorProto.INT64,TensorProto.INT32) and len(shapes[a])==1,"type_unavailable",where,"Axes must be a signed integer vector.")
            axes=ints(a);n=shapes[a][0]
        if len(node.input)>2 and node.input[2]:
            fill=node.input[2]
            require(types[fill]==dtype and shapes[fill] in ((), (1,)), "type_unavailable", where,
                    "Pad fill must be a scalar or a one-element vector of the data element type.")
        require(n<=rank and shapes[p]==(2*n,),"pad_geometry",where,"Pad expects a start and end extent for each selected axis.")
        pads=ints(p)
    expected=None
    if axes is not None:
        axes=[i+rank if i<0 else i for i in axes]
        require(len(set(axes))==len(axes) and all(0<=i<rank for i in axes),"pad_geometry",where,"Invalid or duplicate Pad axis.")
    if pads is not None and axes is not None:
        n=len(axes);expected=list(dims);empty=False
        for j,i in enumerate(axes):
            if dims[i] is None:
                continue
            l,r=int(pads[j]),int(pads[n+j]);retained=dims[i]+min(0,l)+min(0,r)
            require(retained>=0,"pad_geometry",where,"Negative padding exceeds the input extent.")
            expected[i]=dims[i]+l+r; empty |= retained==0
        require(not empty or None in expected or 0 in expected or attrs.get("mode",b"constant")==b"constant","pad_geometry",where,"Nonconstant padding needs a source cell.")
    declare(y,dtype,expected,dynamic=expected is not None and None in expected)
    require(len(shapes[y])==rank,"shape_unavailable",where,"Pad preserves rank.")


def validate_pool(node,shapes,types,where,version):
    attrs={a.name:onnx.helper.get_attribute_value(a) for a in node.attribute}
    data=node.input[0]
    names=[data,*(name for name in node.output if name)]
    require(all(shapes.get(v) is not None and v in types for v in names),"shape_unavailable",where,"Pooling requires known ranks and types.")
    shape=shapes[data]; n=len(shape)-2
    require(1<=n<=14,"shape_unavailable",where,"Pooling requires at least one spatial axis.")
    leaf=types[data]
    types_allowed={TensorProto.FLOAT,TensorProto.DOUBLE,*COMPACT_FLOAT_TYPES}
    if node.op_type=="MaxPool":
        types_allowed.update((TensorProto.INT8, TensorProto.UINT8))
    if leaf in COMPACT_FLOAT_TYPES or leaf in (TensorProto.INT8, TensorProto.UINT8):
        schema=onnx.defs.get_schema(node.op_type, version)
        require_compact_schema_type(schema, 0, leaf, where)
    if node.op_type in LP_POOL_OPS:
        order=attrs.get("p",2)
        require(math.isfinite(order) and order>0,"pool_geometry",where,"Lp pooling needs a finite positive order.")
    require(leaf in types_allowed and types[node.output[0]]==leaf,"type_unavailable",where,"Unsupported pooling element type.")
    if node.op_type.startswith("Global"):
        require(all(extent is None or extent > 0 for extent in shape[2:]),
                "pool_geometry",where,"A global reduction needs non-empty spatial axes.")
        sizes=[1]*n
    else:
        strides=attrs.get("strides",[1]*n); dilations=attrs.get("dilations",[1]*n)
        kernel=attrs.get("kernel_shape",[]); pads=attrs.get("pads",[0]*(2*n))
        mode=attrs.get("auto_pad",b"NOTSET")
        require(mode in (b"NOTSET",b"VALID",b"SAME_UPPER",b"SAME_LOWER") and (mode==b"NOTSET" or "pads" not in attrs),
                "pool_geometry",where,"Inconsistent automatic and explicit pads.")
        require(len(kernel)==len(strides)==len(dilations)==n and len(pads)==2*n and
                all(0<v<=0xffffffff for v in kernel+strides+dilations) and all(0<=v<=0xffffffff for v in pads) and
                all(attrs.get(f,0) in (0,1) for f in ("ceil_mode","count_include_pad","storage_order")),
                "pool_geometry",where,"Invalid pool window, step, padding or flag.")
        sizes=[]
        for i,k in enumerate(kernel):
            size=shape[i+2]; stride=strides[i]
            if size is None: out=None
            elif mode.startswith(b"SAME"): out=(size+stride-1)//stride
            else:
                available=size+pads[i]+pads[n+i]-(k-1)*dilations[i]-1
                ceil=attrs.get("ceil_mode",0)
                out=(available+(stride-1 if ceil else 0))//stride+1
                if ceil: out=min(out,(size+pads[i]+stride-1)//stride)
            sizes.append(out)
    expected=(*shape[:2],*sizes)
    for name in names[1:]:
        actual = shapes[name]
        require(len(actual) == len(expected) and all(a is None or b is None or a == b for a, b in zip(actual, expected)),
                "shape_unavailable",where,"Output shape disagrees with pooling geometry.")
    if len(node.output)>1 and node.output[1]:
        require(types[node.output[1]]==TensorProto.INT64,"type_unavailable",where,"MaxPool indices require INT64.")


def validate_conv(node, shapes, types, location, opset):
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    data, weights = node.input[:2]
    output = node.output[0]
    names = [name for name in (*node.input, output) if name]
    require(all(shapes.get(v) is not None and v in types for v in names), "shape_unavailable", location,
            "Convolution requires concrete connector types and ranks.")
    x, w = shapes[data], shapes[weights]
    leaf = types[data]
    if leaf in COMPACT_FLOAT_TYPES:
        require_compact_schema_type(onnx.defs.get_schema("Conv", opset, ""), 0, leaf, location)
    require(leaf in (TensorProto.FLOAT, TensorProto.DOUBLE, *COMPACT_FLOAT_TYPES) and
            all(types[v] == leaf for v in names),
            "type_unavailable", location, "The native convolution requires matching floating-point types.")
    bias = shapes[node.input[2]] if len(node.input) == 3 and node.input[2] else None
    validate_convolution_geometry(x, w, shapes[output], bias, attrs, location)


def validate_convolution_geometry(x, w, actual, bias, attrs, location):
    dimensions = len(x) - 2
    require(1 <= dimensions <= 14 and len(w) == len(x), "shape_unavailable", location,
            "Convolution requires matching data and weight ranks of at least three.")
    group = attrs.get("group", 1)
    channels, outputs, weights_per_group = x[1], w[0], w[1]
    require(0 < group <= 0xffffffff and
            (channels is None or channels > 0 and channels % group == 0) and
            (outputs is None or outputs > 0 and outputs % group == 0) and
            (weights_per_group is None or weights_per_group > 0) and
            (channels is None or weights_per_group is None or channels == group * weights_per_group),
            "convolution_group", location, "Channel counts and groups must agree.")
    if bias is not None:
        require(len(bias) == 1 and (outputs is None or bias[0] is None or bias[0] == outputs),
                "convolution_bias", location, "One bias per output channel is required.")
    kernel = attrs.get("kernel_shape", w[2:])
    require(len(kernel) == dimensions and all(k is None or 0 < k <= 0xffffffff for k in kernel) and
            all(a is None or b is None or a == b for a, b in zip(kernel, w[2:])),
            "convolution_kernel", location, "The declared kernel must match the spatial shape of the weights.")
    mode = attrs.get("auto_pad", b"NOTSET")
    require(mode in (b"NOTSET",b"VALID",b"SAME_UPPER",b"SAME_LOWER") and (mode==b"NOTSET" or "pads" not in attrs),
            "convolution_padding", location, "Explicit pads and automatic padding cannot both be active.")
    strides=attrs.get("strides",[1]*dimensions)
    dilations=attrs.get("dilations",[1]*dimensions)
    pads=attrs.get("pads",[0]*(2*dimensions))
    require(len(strides)==len(dilations)==dimensions and len(pads)==2*dimensions and
            all(0 < v <= 0xffffffff for v in strides+dilations) and all(0 <= v <= 0xffffffff for v in pads),
            "convolution_geometry", location, "Invalid convolution strides, dilation factors or pads.")
    extents=[]
    for i, size in enumerate(x[2:]):
        if size is None:
            extent = None
        elif mode in (b"SAME_UPPER",b"SAME_LOWER"):
            extent = (size + strides[i]-1)//strides[i]
        elif kernel[i] is None:
            extent = None
        else:
            window = (kernel[i]-1)*dilations[i]+1
            extent = (size+pads[i]+pads[i+dimensions]-window)//strides[i]+1
        extents.append(extent)
    expected = (x[0], outputs, *extents)
    require(len(actual) == len(expected) and all(a is None or b is None or a == b for a, b in zip(actual, expected)),
            "shape_unavailable",location,
            "The declared output shape differs from the native convolution geometry.")


def validate_ml_tensor(node, shapes, types, where, version):
    if node.op_type == "FeatureVectorizer":
        return ml_feature_shape(node, shapes, types, where)
    allowed = (TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.INT32, TensorProto.INT64)
    op = node.op_type
    src = node.input[0]
    leaf = types[src]
    dims = shapes[src]
    require(dims is not None, "shape_unavailable", where, "An ONNX ML tensor requires a known rank.")
    if op in ML_CATEGORY_OPS:
        schema = onnx.defs.get_schema(op, version, ML_DOMAIN)
        selection_ports(node, schema, where)
        out, options = ml_category_options(node, schema, leaf, where)
        if op == "CategoryMapper":
            require(len(dims) in (1, 2), "shape_unavailable", where, "Expected [C] or [N,C].")
        if op == "OneHotEncoder":
            dims += (len(options[0][2]),)
        return out, dims
    require(leaf in allowed or (op == "ArrayFeatureExtractor" and leaf == TensorProto.STRING),
            "type_unavailable", where, "Expected an ONNX ML tensor element type.")
    attrs = view_attributes(node)
    if op in ("Normalizer", "Imputer"):
        require(len(dims) in (1, 2), "shape_unavailable", where, "Expected [C] or [N,C].")
    if op == "Binarizer":
        return leaf, dims
    if op == "Normalizer":
        require(attrs.get("norm", b"MAX") in (b"MAX", b"L1", b"L2"),
                "attribute_unavailable", where, "norm must be MAX, L1 or L2.")
        return TensorProto.FLOAT, dims
    if op == "Scaler":
        offset, scale = attrs.get("offset", []), attrs.get("scale", [])
        require(len(offset) == len(scale) and len(scale) in (1, dims[-1] if dims else 1)
                and bool(scale), "attribute_unavailable", where,
                "Nonempty scale and offset must have the same size, one or the feature count.")
        return TensorProto.FLOAT, dims
    if op == "Imputer":
        floating = leaf in (TensorProto.FLOAT, TensorProto.DOUBLE)
        value, wrong_value = ("imputed_value_floats", "imputed_value_int64s") if floating else (
                              "imputed_value_int64s", "imputed_value_floats")
        missing, wrong_missing = ("replaced_value_float", "replaced_value_int64") if floating else (
                                  "replaced_value_int64", "replaced_value_float")
        replacements = attrs.get(value, [])
        require(wrong_value not in attrs and wrong_missing not in attrs and bool(replacements)
                and len(replacements) in (1, dims[-1]), "attribute_unavailable", where,
                "Expected one replacement or a vector of feature replacements, with a matching types of attributes.")
        if leaf == TensorProto.INT32:
            require(all(-(1 << 31) <= k < (1 << 31) for k in (*replacements, attrs.get(missing, 0))),
                    "attribute_unavailable", where, "Imputation values must fit the input INT32 type.")
        return leaf, dims
    assert op == "ArrayFeatureExtractor"
    indices = node.input[1]
    require(types[indices] == TensorProto.INT64, "type_unavailable", where, "Expected INT64 feature indices.")
    index_shape = shapes[indices]
    require(bool(dims) and index_shape is not None and None not in index_shape, "shape_unavailable", where,
            "The feature axis and the index tensor need fixed extents.")
    return leaf, (dims[:-1] if len(dims) > 1 else (1,)) + (math.prod(index_shape),)


def complete_ml_shapes(model, opsets):
    """Supply ONNX ML tensor shapes omitted by upstream shape inference."""
    graph = model.graph
    records = {v.name: v for group in (graph.input, graph.output, graph.value_info) for v in group}
    data = {t.name: t for t in graph.initializer}
    typed = {key: value.type for key, value in records.items()}
    for key, tensor in data.items():
        typed[key] = onnx.helper.make_tensor_type_proto(tensor.data_type, list(tensor.dims))
    newly_typed = set()

    def assign(key, typ):
        if key in records:
            records[key].type.CopyFrom(typ)
        else:
            record = graph.value_info.add(name=key)
            record.type.CopyFrom(typ)
            records[key] = record
        typed[key] = records[key].type
        newly_typed.add(key)

    def tensor_extents(key, typ, where, variable):
        value = onnx.ValueInfoProto(name=key, type=typ)
        return value_shape(value, where, {key}) if variable else shape(value, where)

    for i, node in enumerate(graph.node):
        where = f"/graph/node/{i}"
        if node.domain == ML_DOMAIN and node.op_type in MAP_OPERATIONS:
            operation = native_map_operation(node, opsets[ML_DOMAIN], typed, where)
            output = node.output[0]
            schema = (operation.carrier.proto if operation.carrier else
                      onnx.helper.make_tensor_type_proto(operation.element, operation.shape))
            if output not in typed or typed[output] != schema:
                # Preserve symbolic dimension names already supplied by ONNX.
                existing = typed.get(output)
                if operation.carrier or existing is None or not existing.tensor_type.HasField("shape"):
                    assign(output, schema)
            continue
        if node.domain == ML_DOMAIN:
            shapes, types = {}, {}
            variable = node.op_type in ML_TENSOR_OPS
            for key in node.input:
                require(key in typed, "shape_unavailable", where, "ONNX ML input needs an inferred tensor declaration.")
                shapes[key] = tensor_extents(key, typed[key], where, variable)
                types[key] = typed[key].tensor_type.elem_type
            if node.op_type in ML_SVM_OPS:
                declarations = ml_svm_shapes(node, shapes, types, where, opsets[ML_DOMAIN])
            elif node.op_type in ML_TREE_OPS:
                declarations = ml_tree_shapes(node, shapes, types, where, opsets[ML_DOMAIN])
            elif node.op_type in ML_LINEAR_OPS:
                declarations = ml_linear_shapes(node, shapes, types, where, opsets[ML_DOMAIN])
            else:
                declarations = (validate_ml_tensor(node, shapes, types, where, opsets[ML_DOMAIN]),)
            for key, (leaf, dims) in zip(node.output, declarations, strict=True):
                current = typed.get(key)
                if current is None or not current.tensor_type.HasField("shape"):
                    require(current is None or current.HasField("tensor_type") and current.tensor_type.elem_type in (0, leaf),
                            "type_unavailable", where, "The result type differs from the ONNX ML schema.")
                    result_type = onnx.helper.make_tensor_type_proto(leaf, dims)
                    tensor_extents(key, result_type, where, variable)
                    assign(key, result_type)
                else:
                    declared = tensor_extents(key, current, where, variable)
                    same_shape = same_known_extents(declared, dims) if variable and declared is not None else declared == dims
                    require(current.tensor_type.elem_type == leaf and same_shape,
                            "shape_unavailable", where, "The result type or shape differs from the ONNX ML schema.")
        elif any(key in newly_typed for key in node.input):
            # Descendants can now use the same schema inferencer as an ordinary ONNX graph.
            schema = onnx.defs.get_schema(node.op_type, opsets[node.domain], node.domain)
            outputs = shape_inference.infer_node_outputs(schema, node, typed, input_data=data,
                                                        opset_imports=list(model.opset_import), ir_version=model.ir_version)
            for key, typ in outputs.items():
                current = typed.get(key)
                if current is None or current.HasField("tensor_type") and not current.tensor_type.HasField("shape"):
                    assign(key, typ)
                elif typ.HasField("tensor_type") and typ.tensor_type.HasField("shape") and current.HasField("tensor_type"):
                    require(typ.tensor_type == current.tensor_type, "shape_unavailable", where,
                            "The declared result differs from the inference with resolved ONNX ML inputs.")
        if not node.domain and node.op_type == "Constant":
            data[node.output[0]] = constant_tensor(node, where)


@dataclass(frozen=True)
class IfBranch:
    scope: str
    results: tuple[str, ...]


@dataclass(frozen=True)
class IfRegion:
    source: str
    parent: str
    condition: str
    results: tuple[str, ...]
    arms: dict[str, IfBranch]
    operation: str = "If"
    selected_branch: str | None = None
    input_shape_guard: bool = False
    proven_input_shapes: tuple[tuple[str, tuple[int | None, ...]], ...] = ()


@dataclass(frozen=True)
class StaticCaseChoice:
    branch: str
    input_shapes: tuple[tuple[str, tuple[int | None, ...]], ...]
    inactive_extents: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class LoopRegion:
    source: str
    parent: str
    body: str
    operation: str
    initial: tuple[str, ...]
    state_parameters: tuple[str, ...]
    yielded: tuple[str, ...]
    results: tuple[str, ...]
    count: str | None = None
    index: str | None = None
    continuation: str | None = None
    indexed_inputs: tuple[tuple[str, str], ...] = ()
    kind: str = "for_loop"
    scan_accumulators: int = 0


FLEX_DOMAIN = "ai.onnx.preview"
FLEX_MODIFIERS = ("score_mod", "prob_mod")
FLEX_REAL_TYPES = (TensorProto.FLOAT, TensorProto.DOUBLE)
FLEX_INPUT_TYPES = (*FLEX_REAL_TYPES, TensorProto.FLOAT16, TensorProto.BFLOAT16)


@dataclass(frozen=True)
class SequenceRegion:
    source: str
    parent: str
    body: str
    title: str
    incoming: str
    parameter: str
    yielded: str
    result: str
    element: int
    dimensions: tuple[int | None, ...]


def describe_modifier_ranges(graph, dimensions, path):
    """Keep authored Range nodes and prove only lengths with statically known bounds."""
    import numpy as np

    data = {}
    shape_values = {}
    for tensor in graph.initializer:
        if (tensor.data_type in (TensorProto.INT32, TensorProto.INT64) and not tensor.external_data
                and tensor.data_location != TensorProto.EXTERNAL and len(tensor.dims) <= 1
                and math.prod(tensor.dims) <= 16):
            try:
                data[tensor.name] = numpy_helper.to_array(tensor)
            except (ValueError, TypeError, OverflowError) as error:
                raise ImportRefusal("initializer_value", path, str(error)) from error
    source = graph.input[0].name
    declarations = {item.name: item for item in (*graph.value_info, *graph.output)}
    for node in graph.node:
        attrs = {item.name: item.i for item in node.attribute}
        if node.op_type == "Shape" and list(node.input) == [source]:
            output, = node.output
            extents = dimensions[attrs.get("start"):attrs.get("end")]
            if None in extents:
                shape_values[output] = extents
            else:
                data[output] = np.asarray(extents, dtype=np.int64)
        elif (node.op_type == "Gather" and len(node.input) == 2 and node.input[0] in shape_values
              and node.input[1] in data and data[node.input[1]].ndim == 0 and attrs.get("axis", 0) in (0, -1)):
            extents = shape_values[node.input[0]]
            position = int(data[node.input[1]])
            require(-len(extents) <= position < len(extents), "flex_modifier_shape", path,
                    "A modifier Gather index is outside the declared tensor shape.")
            if extents[position] is not None:
                data[node.output[0]] = np.asarray(extents[position], dtype=np.int64)
        elif node.op_type == "Gather" and len(node.input) == 2 and all(value in data for value in node.input):
            values, index = (data[value] for value in node.input)
            if values.ndim == 1 and index.ndim == 0 and attrs.get("axis", 0) in (0, -1):
                position = int(index)
                require(-len(values) <= position < len(values), "flex_modifier_shape", path,
                        "A modifier Gather index is outside the declared tensor shape.")
                data[node.output[0]] = values[position]
        elif node.op_type == "Range" and len(node.input) == 3 and all(value in data for value in node.input):
            operands = [data[value] for value in node.input]
            if not all(value.ndim == 0 and value.dtype == operands[0].dtype for value in operands):
                continue
            start, limit, step = map(int, operands)
            require(step != 0, "flex_modifier_shape", path, "A modifier Range step cannot be zero.")
            span = (limit - start) if step > 0 else (start - limit)
            size = max(0, (span + abs(step) - 1) // abs(step))
            require(size <= 4096, "flex_modifier_shape", path, "A modifier Range exceeds the native cell budget.")
            output, = node.output
            if output not in declarations:
                dtype = helper.np_dtype_to_tensor_dtype(operands[0].dtype)
                graph.value_info.append(helper.make_tensor_value_info(output, dtype, [size]))


def project_flex_attention(node, inputs, outputs, types, version, scope, path,
                           qualified, append_node, literal, visit, frames, varying_gather_inputs):
    import numpy as np

    require(len(inputs) == 3 and all(inputs) and len(outputs) == 1 and outputs[0],
            "flex_ports", path, "FlexAttention needs Q, K, V and one result.")
    require(version >= 13, "flex_schema", path, "FlexAttention projection requires ai.onnx opset 13 or later.")
    attrs = {item.name: (index, item) for index, item in enumerate(node.attribute)}
    schema = onnx.defs.get_schema("FlexAttention", 1, FLEX_DOMAIN)
    require(len(attrs) == len(node.attribute) and attrs.keys() <= schema.attributes.keys()
            and all(item.type == schema.attributes[key].type for key, (_, item) in attrs.items()),
            "flex_attributes", path, "FlexAttention requires typed scale, precision and modifier attributes.")

    def tensor_contract(value):
        require(value in types, "flex_shape", path, "FlexAttention needs typed rank-four inputs.")
        tensor = types[value].tensor_type
        dims = tensor.shape.dim
        require(tensor.HasField("shape") and len(dims) == 4 and
                all(not d.HasField("dim_value") or 0 < d.dim_value <= 4096 for d in dims),
                "flex_shape", path, "FlexAttention needs positive declared extents and rank four.")
        return tensor.elem_type, tuple(d.dim_value if d.HasField("dim_value") else d.dim_param or None for d in dims)

    (element, q), (ke, k), (ve, v) = (tensor_contract(value) for value in inputs)
    require(element == ke == ve and element in FLEX_INPUT_TYPES, "flex_type", path,
            "FlexAttention needs matching floating-point inputs.")
    require(q[0] is not None and q[0] == k[0] == v[0] and q[3] is not None and q[3] == k[3]
            and k[1] is not None and k[1:3] == v[1:3] and k[2] is not None,
            "flex_shape", path, "Shared batch, key embedding and key/value sequence axes must match.")
    fixed_heads = isinstance(q[1], int) and isinstance(k[1], int)
    require(not fixed_heads or q[1] % k[1] == 0, "flex_shape", path,
            "Grouped attention requires the query head count to be divisible by the key head count.")
    dimensions = tuple(d if isinstance(d, int) else None for d in q[:3] + (k[2],))
    require(math.prod(d for d in dimensions if d is not None) <= 4096
            and math.prod(d for d in (*dimensions[:3], v[3]) if isinstance(d, int)) <= 4096,
            "flex_shape", path, "Scores and the result must fit the native tensor cell budget.")
    default_precision = TensorProto.DOUBLE if element == TensorProto.DOUBLE else TensorProto.FLOAT
    precision = attrs["softmax_precision"][1].i if "softmax_precision" in attrs else default_precision
    require(precision in FLEX_REAL_TYPES, "flex_precision", path, "Use FLOAT or DOUBLE for softmax precision.")
    scale = attrs["scale"][1].f if "scale" in attrs else None
    require(scale is None or math.isfinite(scale) and scale >= 0, "flex_scale", path,
            "FlexAttention needs a finite, nonnegative scale.")

    def emit(op, operands, label, result=None, **options):
        value = result or qualified(scope, label)
        append_node(helper.make_node(op, operands, [value], **options), scope, f"{path}/attention/{label}")
        return value

    def cast(value, old, new, label, result=None):
        if old != new:
            return emit("Cast", [value], label, result, to=new)
        return emit("Identity", [value], label, result) if result else value

    def scalar(label, value, element=TensorProto.INT64):
        output = qualified(scope, label)
        literal(scope, path + "/attention/" + label, output, element, [], [value])
        return output

    def extent(value, axis, label):
        shape = emit("Shape", [value], label + "_shape")
        return emit("Gather", [shape, axis], label, axis=0)

    def modifier(tag, value):
        if tag not in attrs:
            return value
        index, item = attrs[tag]
        body = f"{path}/attribute/{index}/g"
        graph = copy.deepcopy(item.g)
        require(len(graph.input) == len(graph.output) == 1, "flex_modifier_signature", body,
                "A modifier needs one input and one output.")
        for field in (graph.input[0], graph.output[0]):
            tensor = field.type.tensor_type
            dims = tensor.shape.dim
            require(tensor.elem_type == precision and tensor.HasField("shape") and len(dims) == 4
                    and all(not d.HasField("dim_value") or d.dim_value == size
                            for d, size in zip(dims, dimensions, strict=True)),
                    "flex_modifier_signature", body, "A modifier preserves the score shape and softmax precision.")
        defined = {graph.input[0].name} | {item.name for item in graph.initializer}
        for inner in graph.node:
            require(not inner.domain and inner.op_type not in STRUCTURES and
                    all(not value or value in defined for value in inner.input),
                    "flex_modifier_scope", body, "A modifier must be a self-contained native tensor graph.")
            defined.update(output for output in inner.output if output)
        require(graph.output[0].name in defined, "flex_modifier_scope", body, "A modifier must yield its own result.")
        describe_modifier_ranges(graph, dimensions, body)
        local = qualified(body, graph.input[0].name)
        append_node(helper.make_node("Identity", [value], [local]), scope, body + "/input/0")
        yielded, = visit(graph, body, {}, 1, {graph.input[0].name: local})
        result = emit("Identity", [yielded], tag)
        frames.append(SequenceRegion(body, scope, body, tag, value, local, yielded, result, precision, dimensions))
        return result

    work_type = element if element in FLEX_REAL_TYPES else TensorProto.FLOAT
    query = cast(inputs[0], element, work_type, "query_float")
    key = cast(inputs[1], element, work_type, "key_float")
    values = cast(inputs[2], element, precision, "values_precision")
    if q[1] != k[1]:
        if fixed_heads:
            indices = qualified(scope, "head_indices")
            groups = [head // (q[1] // k[1]) for head in range(q[1])]
            literal(scope, path + "/attention/head_indices", indices, TensorProto.INT64, (q[1],), groups)
        else:
            axis = scalar("head_axis", 1)
            query_heads = extent(inputs[0], axis, "query_heads")
            key_heads = extent(inputs[1], axis, "key_heads")
            group_size = emit("Div", [query_heads, key_heads], "head_group_size")
            query_indices = emit("Range", [scalar("first_head", 0), query_heads, scalar("head_step", 1)],
                                 "query_indices")
            # A nondivisible head count produces an out-of-range index; Gather reports it at Run.
            indices = emit("Div", [query_indices, group_size], "head_indices")
            varying_gather_inputs.add(indices)
        if not fixed_heads or any(not isinstance(d, int) for d in (*k, *v)):
            varying_gather_inputs.update((key, values))
        key = emit("Gather", [key, indices], "grouped_keys", axis=1)
        values = emit("Gather", [values, indices], "grouped_values", axis=1)
    # The ONNX function computes the factor in FLOAT before casting to the Q/K carrier.
    if scale is None and not isinstance(q[3], int):
        width = extent(inputs[0], scalar("embedding_axis", 3), "embedding_width")
        width = cast(width, TensorProto.INT64, TensorProto.FLOAT, "embedding_float")
        root = emit("Sqrt", [width], "sqrt_embedding_width")
        one = scalar("scale_numerator", 1.0, TensorProto.FLOAT)
        default_scale = emit("Div", [one, root], "default_scale")
        factor = emit("Sqrt", [default_scale], "sqrt_scale")
        factor = cast(factor, TensorProto.FLOAT, element, "carrier_sqrt_scale")
        factor = cast(factor, element, work_type, "working_sqrt_scale")
    else:
        effective_scale = scale if scale is not None else 1 / math.sqrt(q[3])
        rounded = np.asarray(np.sqrt(np.float32(effective_scale)), dtype=helper.tensor_dtype_to_np_dtype(element))
        factor = qualified(scope, "sqrt_scale")
        literal(scope, path + "/attention/sqrt_scale", factor, work_type, [], [float(rounded)])

    def rounded_product(value, label):
        value = emit("Mul", [value, factor], f"scaled_{label}")
        if work_type != element:
            value = cast(value, work_type, element, f"rounded_{label}")
            value = cast(value, element, work_type, f"widened_{label}")
        return value

    query = rounded_product(query, "query")
    key = rounded_product(key, "key")
    reordered = emit("Transpose", [key], "transposed_key", perm=[0, 1, 3, 2])
    scores = emit("MatMul", [query, reordered], "scores")
    scores = cast(scores, work_type, element, "rounded_scores")
    scores = cast(scores, element, precision, "scores_precision")
    scores = modifier("score_mod", scores)
    probabilities = emit("Softmax", [scores], "probabilities", axis=-1)
    probabilities = modifier("prob_mod", probabilities)
    weighted = emit("MatMul", [probabilities, values], "weighted_values",
                    outputs[0] if element == precision else None)
    if element != precision:
        cast(weighted, precision, element, "result_precision", outputs[0])


@dataclass(frozen=True)
class ConditionalImport:
    original: onnx.ModelProto
    flat: onnx.ModelProto
    regions: list[IfRegion]
    loops: list[LoopRegion]
    frames: list[SequenceRegion]
    source_paths: dict[str, tuple[str, str]]
    branch_names: dict[str, str]
    conditional_values: frozenset[str]
    capture_aliases: dict[str, str]


def _regional_projection_operation(node, index, markers):
    # Tunnel markers are consumed when the editable regions are restored.
    # Constants materialize data and share the total projected node budget.
    return index not in markers and (bool(node.domain) or node.op_type != "Constant")


def _conditional_projection(model, resource_base, normalize_conditions=frozenset(), *, static_cases=None,
                            range_limit_adapters=frozenset(), singleton_returns=frozenset(),
                            gradient_extents=frozenset()):
    """Validate regional operations with the existing checks, then restore their ownership."""
    try:
        version = next((entry.version for entry in model.opset_import if not entry.domain), None)
        checked, _ = _retired_index_and_resize_verifier(model, version)
        _check_with_retired_ml(checked)
    except (ValueError, checker.ValidationError) as error:
        raise ImportRefusal("checker", "/graph", str(error)) from error
    original = model
    version = next(entry.version for entry in model.opset_import if not entry.domain)
    static_cases = static_cases or {}
    model = _complete_iteration_shapes(original, version)
    flat = copy.deepcopy(model)
    del flat.graph.node[:]
    regions = []
    loops = []
    frames = []
    sources = {}
    markers = {}
    verification_inputs = []
    verification_mask = None
    verification_trip_count = None
    capture_aliases = {}
    root_tensors = {value.name: value.type.tensor_type.elem_type for value in model.graph.input
                    if value.type.HasField("tensor_type")}
    branch_names = {}
    scan_results = {}
    scan8_outputs = {}
    scan_inputs = set()
    dynamic_scan_order_outputs = set()
    scan_reversal_nodes = set()
    scan_permutation_nodes = {}
    sequence_tensor_values = set()
    sequence_loop_bodies = set()
    map_declarations = None
    declarations_by_value = {}
    squeeze_split_ranks = {}
    source_node_count = 0
    projected_operation_count = 0
    flex_types = {}
    flex_varying_gather_inputs = set()
    if any(node.domain == FLEX_DOMAIN and node.op_type == "FlexAttention" for node in model.graph.node):
        require([entry.version for entry in model.opset_import if entry.domain == FLEX_DOMAIN] == [1],
                "flex_schema", "/opset_import", "FlexAttention is admitted for preview opset 1.")
        try:
            typed = shape_inference.infer_shapes(model, strict_mode=False).graph
        except (ValueError, shape_inference.InferenceError) as error:
            raise ImportRefusal("flex_shape", "/graph", str(error)) from error
        flex_types = {item.name: item.type for item in (*typed.input, *typed.value_info, *typed.output)}
        flex_types.update((item.name, helper.make_tensor_type_proto(item.data_type, item.dims))
                          for item in typed.initializer)
        retained = [item for item in flat.opset_import if item.domain != FLEX_DOMAIN]
        del flat.opset_import[:]
        flat.opset_import.extend(retained)
    reserved = {value for node in model.graph.node for value in (*node.input, *node.output)}
    for declarations in (model.graph.input, model.graph.output, model.graph.value_info, model.graph.initializer):
        reserved.update(value.name for value in declarations)
    for index in range(len(flat.graph.initializer)):
        path = f"/graph/initializer/{index}"
        sources[path] = ("/graph", path)

    def qualified(scope, name):
        ordinal = len(branch_names)
        candidate = "frog_if_" + hashlib.sha256(f"{scope}/{ordinal}/{name}".encode()).hexdigest()[:24]
        while candidate in reserved:
            candidate += "_"
        reserved.add(candidate)
        branch_names[candidate] = name
        return candidate

    def append_node(node, scope, path):
        nonlocal projected_operation_count
        index = len(flat.graph.node)
        require(index < MAX_FLAT_NODES, "graph_budget", path,
                "The expanded native regions exceed the projected node budget.")
        if _regional_projection_operation(node, index, markers):
            projected_operation_count += 1
            require(projected_operation_count <= MAX_PROJECTED_NODES, "graph_budget", path,
                    "The expanded native regions exceed the operation budget.")
        sources[f"/graph/node/{index}"] = (scope, path)
        flat.graph.node.append(node)

    def literal(scope, path, value, element, dims, cells):
        tensor = onnx.helper.make_tensor(value, element, dims, cells)
        if version < 9 and element not in (TensorProto.FLOAT16, TensorProto.FLOAT, TensorProto.DOUBLE):
            # The historical Constant schema does not carry integers or
            # booleans. Initializers project to the same native constants.
            flat.ir_version = max(flat.ir_version, 4)
            sources[f"/graph/initializer/{len(flat.graph.initializer)}"] = (scope, path)
            flat.graph.initializer.append(tensor)
        else:
            append_node(onnx.helper.make_node("Constant", [], [value], value=tensor), scope, path)

    def scan_axis(axis, rank, path):
        require(-rank <= axis < rank, "scan_axis", path, "The scan axis lies outside the tensor rank.")
        return axis % rank

    def transpose(scope, path, value, order, element):
        if order == list(range(len(order))):
            return value
        output = qualified(scope, "axis_order")
        transpose_types = onnx.defs.get_schema("Transpose", version).type_constraints[0].allowed_type_strs
        if f"tensor({TensorProto.DataType.Name(element).lower()})" not in transpose_types:
            scan_permutation_nodes[len(flat.graph.node)] = element
        append_node(onnx.helper.make_node("Transpose", [value], [output], perm=order), scope, path)
        return output

    def scan_order(scope, path, value, reverse, element):
        if not reverse:
            return value
        if version == 9:
            return scan9_order(scope, path, value)
        indices = []
        for label, number in (("start", -1), ("end", -(1 << 63)), ("axis", 0), ("step", -1)):
            index = qualified(scope, "reverse_" + label)
            literal(scope, path, index, TensorProto.INT64, [1], [number])
            indices.append(index)
        result = qualified(scope, "reverse_scan_axis")
        slice_types = onnx.defs.get_schema("Slice", version).type_constraints[0].allowed_type_strs
        if f"tensor({TensorProto.DataType.Name(element).lower()})" not in slice_types:
            # Scan's traversal direction works with every element type of its own schema.
            # This generated full-axis reversal preserves both shape and element type.
            scan_reversal_nodes.add(len(flat.graph.node))
        append_node(onnx.helper.make_node("Slice", [value, *indices], [result]), scope, path)
        dynamic_scan_order_outputs.add(result)
        return result

    def scan9_order(scope, path, value):
        # Scan-9 has reverse flags but neither stepped Slice nor Range. Use
        # the coordinates of a nonzero vector to construct reversed indices.
        axis = qualified(scope, "leading_axis")
        axis_vector = qualified(scope, "leading_axis_vector")
        one = qualified(scope, "one")
        literal(scope, path, axis, TensorProto.INT64, [], [0])
        literal(scope, path, axis_vector, TensorProto.INT64, [1], [0])
        literal(scope, path, one, TensorProto.INT64, [], [1])
        dimensions = emit(scope, path, "Shape", "sequence_shape", [value])
        extent = emit(scope, path, "Gather", "sequence_extent", [dimensions, axis_vector], axis=0)
        fill = helper.make_tensor("", TensorProto.INT64, [1], [1])
        mask = emit(scope, path, "ConstantOfShape", "sequence_mask", [extent], value=fill)
        coordinates = emit(scope, path, "NonZero", "sequence_coordinates", [mask])
        forward = emit(scope, path, "Gather", "forward_indices", [coordinates, axis], axis=0)
        dynamic_scan_order_outputs.add(forward)
        last = emit(scope, path, "Sub", "last_index", [extent, one])
        reverse = emit(scope, path, "Sub", "reverse_indices", [last, forward])
        result = emit(scope, path, "Gather", "reverse_scan_axis", [value, reverse], axis=0)
        dynamic_scan_order_outputs.add(result)
        return result

    def scan_length(scope, path, indexed):
        axis = qualified(scope, "leading_axis")
        literal(scope, path, axis, TensorProto.INT64, [], [0])
        lengths = []
        for value, _ in indexed:
            dims = qualified(scope, "shape")
            length = qualified(scope, "scan_length")
            append_node(onnx.helper.make_node("Shape", [value], [dims]), scope, path)
            append_node(onnx.helper.make_node("Gather", [dims, axis], [length], axis=0), scope, path)
            lengths.append(length)
        return equal_length_count(scope, path, lengths)

    def equal_length_count(scope, path, lengths):
        count = lengths[0]
        if len(lengths) == 1:
            return count
        matches = None
        for length in lengths[1:]:
            equal = qualified(scope, "same_scan_length")
            append_node(onnx.helper.make_node("Equal", [count, length], [equal]), scope, path)
            if matches is None:
                matches = equal
            else:
                combined = qualified(scope, "all_scan_lengths_match")
                append_node(onnx.helper.make_node("And", [matches, equal], [combined]), scope, path)
                matches = combined
        return checked_count(scope, path, count, matches)

    def scan8_input(value, path, suffix):
        info = declarations_by_value.get(value)
        require(info is not None, "scan8_input_shape", path, "Provide a tensor declaration for each Scan-8 input.")
        tensor = info.type.tensor_type
        require(info.type.HasField("tensor_type") and tensor.HasField("shape"), "scan8_input_shape", path,
                "A Scan-8 input requires a known rank.")
        dimensions = tuple(d.dim_value if d.HasField("dim_value") else None for d in tensor.shape.dim)
        require(len(dimensions) == 1 + len(suffix) and all(expect is None or actual == expect
                for actual, expect in zip(dimensions[1:], suffix, strict=True)), "scan8_input_shape", path,
                "A batch input adds one leading dimension to its sequence or state.")
        return tensor.elem_type, dimensions

    def checked_count(scope, path, count, accepted):
        # A checked lookup provides a failing dependency before entering a
        # For, which would otherwise silently truncate its indexed inputs.
        mismatch, index, allowed, checked, valid_count = [qualified(scope, name) for name in (
            "scan_length_mismatch", "validation_index", "equal_lengths_only", "checked_scan_length", "valid_scan_length")]
        append_node(onnx.helper.make_node("Not", [accepted], [mismatch]), scope, path)
        append_node(onnx.helper.make_node("Cast", [mismatch], [index], to=TensorProto.INT64), scope, path)
        literal(scope, path, allowed, TensorProto.INT64, [1], [0])
        append_node(onnx.helper.make_node("Gather", [allowed, index], [checked], axis=0), scope, path)
        append_node(onnx.helper.make_node("Add", [count, checked], [valid_count]), scope, path)
        return valid_count

    def emit(scope, path, operation, label, operands, **attributes):
        value = qualified(scope, label)
        append_node(onnx.helper.make_node(operation, operands, [value], **attributes), scope, path)
        return value

    def checked_shape_selector(scope, path, contracts):
        def fixed(label, dtype, dims, cells):
            value = qualified(scope, label)
            literal(scope, path, value, dtype, dims, cells)
            return value

        accepted = None
        for value, dimensions in contracts:
            actual_shape = emit(scope, path, "Shape", "Shape of " + value, [value])
            for axis, extent in enumerate(dimensions):
                if extent is None:
                    continue
                index = fixed("Axis", TensorProto.INT64, [], [axis])
                expected = fixed("Declared extent", TensorProto.INT64, [], [extent])
                actual = emit(scope, path, "Gather", "Actual extent", [actual_shape, index], axis=0)
                match = emit(scope, path, "Equal", "Matching extent", [actual, expected])
                accepted = match if accepted is None else emit(scope, path, "And", "Matching axes", [accepted, match])
        # A mismatch cannot enter a branch or publish a value. The checked
        # lookup faults in both native modes and in the standalone executable.
        mismatch = emit(scope, path, "Not", "Input shape mismatch", [accepted])
        index = emit(scope, path, "Cast", "Shape check index", [mismatch], to=TensorProto.INT64)
        permitted = fixed("Accepted shape", TensorProto.INT64, [1], [0])
        return emit(scope, path, "Gather", "Require ONNX input shapes", [permitted, index], axis=0)

    def fill_tensor(scope, path, label, element, dims):
        require(len(dims) <= 16 and all(0 <= dimension <= 4096 for dimension in dims)
                and math.prod(dims) <= 4096, "shape_unavailable", path,
                "A Scan-8 intermediate requires fixed rank up to 16 and at most 4096 cells.")
        value = qualified(scope, label)
        literal(scope, path, value, element, dims, [b"" if element == TensorProto.STRING else 0] * math.prod(dims))
        return value

    def entry_selector(scope, path, count, *, loop_count=False):
        zero = qualified(scope, "zero")
        literal(scope, path, zero, TensorProto.INT64, [], [0])
        if version < 9 and loop_count:
            # The historical Greater schema accepts only floating-point inputs.
            # Comparing to zero requires the sign only, including for large I64 counts.
            target = "DOUBLE" if version < 6 else TensorProto.DOUBLE
            count, zero = tuple(emit(scope, path, "Cast", "trip_count_sign", [value], to=target)
                                for value in (count, zero))
            flat.graph.value_info.extend(helper.make_tensor_value_info(value, TensorProto.DOUBLE, [])
                                         for value in (count, zero))
        if version == 8 and not loop_count:
            empty = emit(scope, path, "Equal", "no_iterations", [count, zero])
            return emit(scope, path, "Not", "has_iterations", [empty])
        selector = qualified(scope, "has_iterations")
        append_node(onnx.helper.make_node("Greater", [count, zero], [selector]), scope, path)
        if version < 9 and loop_count:
            flat.graph.value_info.append(helper.make_tensor_value_info(selector, TensorProto.BOOL, []))
        return selector

    def scan8_compare(scope, path, operation, label, left, right):
        # Scan-8 bounds and indices are small exact integers. The old Less
        # and Greater schemas only expose real operands. Comparing to their
        # exact f64 representations gives the same answer for all I64 lengths.
        operands = [emit(scope, path, "Cast", "length_comparison_operand", [value], to=TensorProto.DOUBLE)
                    for value in (left, right)]
        return emit(scope, path, operation, label, operands)

    def legacy_indexed_shape(scope, source, output, axis):
        # If-1 inference requires equal branch shapes. Compress-9 with an
        # unknown mask lets the verifier represent a varying axis instead.
        nonlocal verification_mask
        if verification_mask is None:
            verification_mask = qualified(scope, "verification_mask")
            verification_inputs.append(onnx.helper.make_tensor_value_info(verification_mask, TensorProto.BOOL, [1]))
        return onnx.helper.make_node("Compress", [source, verification_mask], [output], axis=axis)

    def declared_marker(scope, path, original, result, element, dimensions):
        # The flattened verifier has no native tunnel. Supply its type and
        # rank as an input of the verification copy only. Restoration removes
        # the Identity that stands for this tunnel from the editable diagram.
        verifier = qualified(scope, "tunnel_type")
        verification_inputs.append(onnx.helper.make_tensor_value_info(verifier, element, dimensions))
        markers[len(flat.graph.node)] = onnx.helper.make_node("Identity", [verifier], [result])
        append_node(onnx.helper.make_node("Identity", [original], [result]), scope, path)

    def verification_carrier(scope, value_type):
        nonlocal verification_trip_count
        token = _container_schema_type(value_type)
        if token is None:
            return None
        operation = "SequenceErase" if version == 13 else "Identity"
        accepts = lambda schema: any(token in c.allowed_type_strs for c in schema.type_constraints)
        if accepts(onnx.defs.get_schema(operation, version)) or not accepts(onnx.defs.get_schema("Loop", version)):
            return None
        if verification_trip_count is None:
            verification_trip_count = qualified(scope, "verification_trip_count")
            verification_inputs.append(helper.make_tensor_value_info(verification_trip_count, TensorProto.INT64, []))
        return verification_trip_count, value_type

    def projected_passthrough(scope, path, source, result, is_sequence, value_type=None):
        legacy_sequence = version == 13 and is_sequence
        carrier = verification_carrier(scope, value_type)
        if legacy_sequence or carrier:
            markers[len(flat.graph.node)] = _verify_passthrough(source, result, legacy_sequence, carrier)
        append_node(onnx.helper.make_node("Identity", [source], [result]), scope, path)

    def entry_case(path, scope, selector, outputs, entered, running, skipped, empty, operation,
                   sequence_outputs=frozenset(), indexed_contracts=None, state_types=None):
        for output, yes, no in zip(outputs, running, empty, strict=True):
            if version < 11 and indexed_contracts and output in indexed_contracts:
                # The historical If schema cannot infer a varying trip axis.
                # The source body and the zero-trip value declare this tunnel.
                leaf, suffix = indexed_contracts[output]
                declared_marker(scope, path, yes, output, leaf, (None, *suffix))
                continue
            carrier = verification_carrier(scope, (state_types or {}).get(output))
            marker = (selector, yes, no, version == 13 and output in sequence_outputs, carrier)
            if operation == "Scan" and version < 11 and output in scan_results:
                marker = legacy_indexed_shape(scope, yes, output, scan_results[output][1])
            markers[len(flat.graph.node)] = marker
            append_node(onnx.helper.make_node("Identity", [yes], [output]), scope, path)
        regions.append(IfRegion(path, scope, selector, tuple(outputs),
                       {"then_branch": IfBranch(entered, running), "else_branch": IfBranch(skipped, empty)},
                       operation=operation + " entry"))

    def index_result(entered, skipped, path, selector, value, declaration, *, historical_loop=False):
        leaf = declaration.type.tensor_type.elem_type
        suffix = shape(declaration, path)
        require(len(suffix) < 16, "loop_scan_rank", path, "An indexed result adds one dimension.")
        empty = qualified(skipped, declaration.name)
        literal(skipped, path, empty, leaf, [0, *suffix], [])
        if historical_loop:
            declared_marker(entered, path, empty, value, leaf, (None, *suffix))
            return empty, suffix
        if version < 11:
            markers[len(flat.graph.node)] = legacy_indexed_shape(entered, empty, value, 0)
            flat.graph.value_info.append(onnx.helper.make_tensor_value_info(value, leaf, [None, *suffix]))
        else:
            markers[len(flat.graph.node)] = _verify_indexed_result(selector, value, leaf, suffix)
        append_node(onnx.helper.make_node("Identity", [empty], [value]), entered, path)
        return empty, suffix

    def visit(graph, scope, inherited, depth, parameters=None, *, infer_returns=False):
        nonlocal source_node_count
        require(depth <= MAX_STRUCTURE_DEPTH, "graph_budget", scope, "Structure nesting exceeds the depth budget.")
        source_node_count += len(graph.node)
        require(source_node_count <= MAX_NODES, "graph_budget", scope, "The source regions exceed the operation budget.")
        values = inherited | (parameters or {})
        if version == 8:
            specs = {value.name: value for field in (graph.input, graph.value_info, graph.output) for value in field}
            specs.update((value.name, onnx.helper.make_tensor_value_info(value.name, value.data_type, value.dims))
                         for value in graph.initializer)
            declarations_by_value.update((values.get(key, key), declaration) for key, declaration in specs.items())
        if depth:
            require(parameters is not None or not graph.input, "if_branch_input", scope,
                    "If branches capture values from enclosing graphs.")
            require(not graph.sparse_initializer and not graph.quantization_annotation,
                    "profile_unavailable", scope, "Sparse or annotated branch data are outside the admitted profile.")
            for index, initializer in enumerate(graph.initializer):
                path = f"{scope}/initializer/{index}"
                name(initializer.name, path + "/name", MAX_INTERNAL_NAME_LENGTH)
                item = copy.deepcopy(initializer)
                item.name = values[initializer.name] = qualified(scope, initializer.name)
                sources[f"/graph/initializer/{len(flat.graph.initializer)}"] = (scope, path)
                flat.graph.initializer.append(item)

        for index, node in enumerate(graph.node):
            path = f"{scope}/node/{index}"
            inputs = [values.get(value, value) for value in node.input]
            outputs = [qualified(scope, value) if depth and value else value for value in node.output]
            if not node.domain and node.op_type == "If":
                require(len(inputs) == 1 and inputs[0] and 0 < len(outputs) and all(outputs),
                        "if_ports", path, "If needs one condition and at least one result.")
                arms = {}
                sequence_outputs = {}
                branch_types = {}
                proof = static_cases.get(path)
                for attr_index, attr in enumerate(node.attribute):
                    arm_path = f"{path}/attribute/{attr_index}/g"
                    require(attr.name in ("then_branch", "else_branch") and attr.type == onnx.AttributeProto.GRAPH
                            and len(attr.g.output) == len(outputs), "if_branch_outputs", arm_path,
                            "Each branch must provide all results of the If.")
                    for j, value in enumerate(attr.g.output):
                        if version >= 16 and value.type.WhichOneof("value") is None:
                            # The verification graph infers omitted types from the
                            # branch producers. Identity can carry any admitted
                            # Case value starting at opset 16.
                            continue
                        payload = unwrapped_value(value)
                        is_optional = value.type.HasField("optional_type")
                        is_sequence = sequence_descriptor(payload) is not None
                        require((not is_optional or version >= 16) and
                                (payload.type.HasField("tensor_type") or (version >= 13 and is_sequence)),
                                "if_result_type", f"{arm_path}/output/{j}",
                                "Case supports tensors, sequences from opset 13, and optional carriers from opset 16.")
                        kind = (is_optional, is_sequence)
                        branch_types.setdefault(j, value.type)
                        require(sequence_outputs.setdefault(j, kind) == kind,
                                "if_result_type", f"{arm_path}/output/{j}",
                                "Both Case branches must agree on the result carrier.")
                    inherited = values.copy()
                    if proof and proof.inactive_extents and attr.name == "then_branch":
                        referenced = {value for subgraph in _graph_regions(attr.g)
                                      for operation in subgraph.node for value in operation.input}
                        referenced.update(value.name for value in attr.g.output)
                        for capture, extent in proof.inactive_extents:
                            source = values.get(capture, capture)
                            if capture not in referenced or source != capture:
                                continue
                            proxy = qualified(arm_path, capture)
                            declared_marker(arm_path, arm_path, source, proxy, root_tensors[capture], (extent,))
                            capture_aliases[proxy] = source
                            inherited[capture] = proxy
                    results = visit(attr.g, arm_path, inherited, depth + 1, infer_returns=version >= 16)
                    for j, value in enumerate(results):
                        if (path, attr.name, j) not in singleton_returns:
                            continue
                        axes = qualified(arm_path, "axis_0")
                        adapter_path = f"{arm_path}/output/{j}/singleton_rank"
                        literal(arm_path, adapter_path, axes, TensorProto.INT64, [1], [0])
                        expanded = emit(arm_path, adapter_path, "Unsqueeze", "singleton_result", [value, axes])
                        results = (*results[:j], expanded, *results[j + 1:])
                    arms[attr.name] = IfBranch(arm_path, results)
                require(arms.keys() == {"then_branch", "else_branch"}, "if_branches", path,
                        "If needs a true branch and a false branch.")
                condition = inputs[0]
                selected = proof.branch if proof else None
                contracts = proof.input_shapes if proof else ()
                parent = scope
                inner_outputs = outputs
                if contracts:
                    guard_path = path + "/input_shape_contract"
                    parent = guard_path + "/accepted"
                    guard_selector = checked_shape_selector(scope, guard_path, contracts)
                    inner_outputs = [qualified(parent, value) for value in node.output]
                if path in normalize_conditions:
                    condition = qualified(scope, "condition")
                    append_node(onnx.helper.make_node("Squeeze", inputs, [condition]), scope, path + "/input/0")
                for j, (result, positive, negative) in enumerate(zip(inner_outputs, arms["then_branch"].results,
                                                                     arms["else_branch"].results, strict=True)):
                    # The marker reserves a value in the editor projection. A separate ONNX
                    # verification copy infers its type and dimensions from both arms.
                    chosen = negative if selected == "else_branch" else positive
                    is_legacy_sequence = version == 13 and sequence_outputs[j][1]
                    carrier = verification_carrier(parent, branch_types.get(j))
                    markers[len(flat.graph.node)] = (
                        _verify_passthrough(chosen, result, is_legacy_sequence, carrier)
                        if selected else (condition, positive, negative, is_legacy_sequence, carrier))
                    append_node(onnx.helper.make_node("Identity", [chosen], [result]), parent, path)
                regions.append(IfRegion(path, parent, condition, tuple(inner_outputs), arms,
                                        selected_branch=selected, proven_input_shapes=contracts))
                if contracts:
                    for j, (checked, result) in enumerate(zip(inner_outputs, outputs, strict=True)):
                        is_legacy_sequence = version == 13 and sequence_outputs[j][1]
                        carrier = verification_carrier(parent, branch_types.get(j))
                        markers[len(flat.graph.node)] = _verify_passthrough(checked, result, is_legacy_sequence, carrier)
                        append_node(onnx.helper.make_node("Identity", [checked], [result]), scope, guard_path)
                    regions.append(IfRegion(guard_path, scope, guard_selector, tuple(outputs),
                        {"then_branch": IfBranch(parent, tuple(inner_outputs))},
                        operation="ONNX input shape contract", input_shape_guard=True))
            elif node.domain == FLEX_DOMAIN and node.op_type == "FlexAttention":
                require(depth == 0, "flex_scope", path, "FlexAttention is admitted at the root of the ONNX graph.")
                project_flex_attention(node, inputs, outputs, flex_types, version, scope, path,
                                       qualified, append_node, literal, visit, frames, flex_varying_gather_inputs)
            elif not node.domain and node.op_type == "Loop":
                project_loop(node, scope, path, inputs, outputs, values, depth)
            elif not node.domain and node.op_type == "Scan":
                if version == 8:
                    project_scan8(node, scope, path, inputs, outputs, values, depth)
                else:
                    project_scan(node, scope, path, inputs, outputs, values, depth)
            elif not node.domain and node.op_type == "SequenceMap":
                project_sequence_map(node, scope, path, inputs, outputs, values, depth)
            else:
                operation = copy.deepcopy(node)
                if path in range_limit_adapters:
                    scalar = qualified(scope, "range_limit")
                    append_node(onnx.helper.make_node("Squeeze", [inputs[1]], [scalar]), scope, path + "/input/1")
                    inputs[1] = scalar
                del operation.input[:]
                del operation.output[:]
                operation.input.extend(inputs)
                operation.output.extend(outputs)
                append_node(operation, scope, path)
            values.update((original, value) for original, value in zip(node.output, outputs, strict=True) if original)
            if version == 8:
                declarations_by_value.update((value, specs[original]) for original, value in zip(node.output, outputs, strict=True)
                                             if original in specs)

        if depth:
            for field in ("input", "value_info", "output") if parameters is not None else ("value_info", "output"):
                for index, value in enumerate(getattr(graph, field)):
                    name(value.name, f"{scope}/{field}/{index}/name", MAX_INTERNAL_NAME_LENGTH)
                    if value.name not in values or values[value.name] not in branch_names:
                        continue
                    if infer_returns and field == "output" and value.type.WhichOneof("value") is None:
                        continue
                    info = copy.deepcopy(value)
                    info.name = values[value.name]
                    if not any(item.name == info.name for item in flat.graph.value_info):
                        flat.graph.value_info.append(info)
        squeeze_split_ranks.update((values[local], rank) for local, rank in _split_consumed_squeezes(graph).items())
        return tuple(values.get(value.name, value.name) for value in graph.output)

    def map_input_type(scope, value, path):
        nonlocal map_declarations

        def declaration_graph(graph, pointer, inherited):
            declared = inherited | {v: None for node in graph.node for v in node.output if v}
            declared.update((v.name, v.type) for group in (graph.input, graph.value_info, graph.output) for v in group)
            declared.update((v.name, onnx.helper.make_tensor_type_proto(v.data_type, v.dims))
                            for v in graph.initializer if v.name not in declared)
            map_declarations[pointer] = declared
            for node_index, node in enumerate(graph.node):
                for attr_index, attr in enumerate(node.attribute):
                    if attr.type == onnx.AttributeProto.GRAPH:
                        child = f"{pointer}/node/{node_index}/attribute/{attr_index}/g"
                        declaration_graph(attr.g, child, declared)

        if map_declarations is None:
            # Only the input carrier kind is needed here. The flattened graph
            # below still runs the regular strict inference and validation.
            try:
                inferred = shape_inference.infer_shapes(model, check_type=False, strict_mode=False, data_prop=False)
            except (ValueError, shape_inference.InferenceError):
                inferred = model
            map_declarations = {}
            declaration_graph(inferred.graph, "/graph", {})
        declaration = map_declarations.get(scope, {}).get(value)
        require(declaration is not None, "type_unavailable", path,
                "Unable to resolve whether this SequenceMap input is a sequence or a tensor.")
        return declaration

    def project_sequence_map(node, scope, path, inputs, outputs, values, depth):
        require(version >= 17 and 0 < len(inputs) and 0 < len(outputs)
                and all(inputs) and all(outputs), "sequence_map_ports", path,
                "SequenceMap needs a first sequence input and at least one result, with all ports named.")
        require(len(node.attribute) == 1 and node.attribute[0].name == "body"
                and node.attribute[0].type == onnx.AttributeProto.GRAPH, "sequence_map_body", path,
                "SequenceMap needs one body graph.")
        body = node.attribute[0].g
        body_path = path + "/attribute/0/g"
        require(len(body.input) == len(inputs) and len(body.output) == len(outputs),
                "sequence_map_body_ports", body_path, "Body parameters and results must match SequenceMap.")
        index = qualified(body_path, "sequence_index")
        literal(body_path, path, index, TensorProto.INT64, [], [0])
        parameters = {}
        lengths = []
        for ordinal, (source, parameter) in enumerate(zip(inputs, body.input, strict=True)):
            location = f"{path}/input/{ordinal}"
            actual = map_input_type(scope, node.input[ordinal], location)
            sequence = actual.HasField("sequence_type") and actual.sequence_type.elem_type.HasField("tensor_type")
            require(sequence or (ordinal > 0 and actual.HasField("tensor_type")), "type_unavailable", location,
                    "The first input must be a tensor sequence; later inputs may also be plain tensors.")
            leaf = actual.sequence_type.elem_type.tensor_type.elem_type if sequence else actual.tensor_type.elem_type
            require(parameter.type.HasField("tensor_type") and parameter.type.tensor_type.elem_type == leaf,
                    "type_unavailable", f"{body_path}/input/{ordinal}", "The body parameter needs the input tensor type.")
            if sequence:
                lengths.append(emit(scope, location, "SequenceLength", "sequence_length", [source]))
                local = qualified(body_path, parameter.name)
                append_node(onnx.helper.make_node("SequenceAt", [source, index], [local]),
                            body_path, f"{body_path}/input/{ordinal}")
            else:
                local = source
            parameters[parameter.name] = local
            sequence_tensor_values.add(local)
        count = equal_length_count(scope, path, lengths)
        schema = onnx.defs.get_schema("SequenceMap", version, "")
        output_constraint = schema.outputs[0].type_str
        allowed = next(rule.allowed_type_strs for rule in schema.type_constraints
                       if rule.type_param_str == output_constraint)
        initial, previous = [], []
        for ordinal, result in enumerate(body.output):
            location = f"{body_path}/output/{ordinal}"
            kind = result.type.tensor_type.elem_type
            require(result.type.HasField("tensor_type") and kind in TENSOR_TYPES and
                    f"seq(tensor({TensorProto.DataType.Name(kind).lower()}))" in allowed,
                    "type_unavailable", location, "The body must produce a supported tensor for each result sequence.")
            empty = emit(scope, location, "SequenceEmpty", "empty_result", [], dtype=kind)
            initial.append(empty)
            previous.append(emit(body_path, location, "Identity", "previous_result", [empty]))
        items = visit(body, body_path, values, depth + 1, parameters)
        yielded = []
        for ordinal, (accumulator, item, result) in enumerate(zip(previous, items, outputs, strict=True)):
            location = f"{body_path}/output/{ordinal}"
            updated = emit(body_path, location, "SequenceInsert", "append_result", [accumulator, item])
            yielded.append(updated)
            projected_passthrough(scope, path, updated, result, True)
        loops.append(LoopRegion(path, scope, body_path, "SequenceMap", tuple(initial), tuple(previous),
                                tuple(yielded), tuple(outputs), count=count, index=index))

    def project_loop(node, scope, path, inputs, outputs, values, depth):
        require(len(inputs) >= 2 and any(inputs[:2]) and all(inputs[2:]) and
                max(1, len(inputs) - 2) <= len(outputs) and all(outputs), "loop_ports", path,
                "Loop requires a trip count or an initial condition, and complete states and results.")
        count, initial_condition, *initial = inputs
        state_count = len(initial)
        require(len(node.attribute) == 1 and node.attribute[0].name == "body" and
                node.attribute[0].type == onnx.AttributeProto.GRAPH, "loop_body", path, "Loop needs one body graph.")
        body = node.attribute[0].g
        body_path = path + "/attribute/0/g"
        require(len(body.input) == 2 + state_count and len(body.output) == 1 + len(outputs),
                "loop_body_ports", body_path, "Body parameters and results must match the Loop.")
        if any(not operation.domain and operation.op_type == "SequenceAt" for operation in body.node):
            sequence_loop_bodies.add(body_path)
        for field in ("input", "output"):
            for index, value in enumerate(getattr(body, field)):
                state_field = (field == "input" and index >= 2 or field == "output" and 1 <= index <= state_count)
                payload = unwrapped_value(value)
                is_optional = value.type.HasField("optional_type")
                require((not is_optional or version >= 16 and state_field) and
                        (payload.type.HasField("tensor_type") or
                         version >= 13 and state_field and sequence_descriptor(payload) is not None),
                        "loop_tensor_required", f"{body_path}/{field}/{index}",
                        "Loop supports tensors, sequences from opset 13, and Optional states from opset 16.")
        body_index, body_condition = body.input[:2]
        for value, expected in ((body_index, TensorProto.INT64), (body_condition, TensorProto.BOOL),
                                (body.output[0], TensorProto.BOOL)):
            require(value.type.tensor_type.elem_type == expected and shape(value, body_path) == (),
                    "loop_control_type", body_path, "The iteration index is scalar I64 and the conditions scalar BOOL.")

        # A Case handles the ONNX pre-test before entering a native loop and
        # returns the initial registers and shaped empty scans on zero trips.
        skipped, entered = path + "/entry/false", path + "/entry/true"
        boundary = initial_condition
        if count:
            positive = entry_selector(scope, path + "/input/0", count, loop_count=True)
            boundary = emit(scope, path + "/input/1", "And", "enter_loop", [positive, initial_condition]) \
                if initial_condition else positive
            if version < 9 and initial_condition:
                flat.graph.value_info.append(helper.make_tensor_value_info(boundary, TensorProto.BOOL, []))
        parameters = {value.name: qualified(body_path, value.name) for value in body.input}
        literal(body_path, body_path + "/input/0", parameters[body_index.name], TensorProto.INT64, [], [0])
        literal(body_path, body_path + "/input/1", parameters[body_condition.name], TensorProto.BOOL, [], [True])
        for index, (parameter, source) in enumerate(zip(body.input[2:], initial, strict=True), 2):
            projected_passthrough(body_path, f"{body_path}/input/{index}", source, parameters[parameter.name],
                                  sequence_descriptor(parameter) is not None, parameter.type)
        continuation, *yielded = visit(body, body_path, values, depth + 1, parameters)
        raw_results = tuple(qualified(entered, value) for value in outputs)
        running_results = list(raw_results)
        skipped_results = list(initial)
        state_parameters = list(parameters.values())[2:]
        sequence_outputs = set()
        state_types = {}
        indexed_contracts = {}
        for index, (value, raw) in enumerate(zip(yielded, raw_results, strict=True)):
            output_path = f"{body_path}/output/{index + 1}"
            declaration = body.output[index + 1]
            if index < state_count:
                is_sequence = sequence_descriptor(unwrapped_value(declaration)) is not None
                if is_sequence:
                    sequence_outputs.add(outputs[index])
                parameter_optional = body.input[index + 2].type.HasField("optional_type")
                result_optional = declaration.type.HasField("optional_type")
                require(parameter_optional or not result_optional, "loop_state_type", output_path,
                        "An Optional update requires an Optional body parameter.")
                if parameter_optional and not result_optional:
                    yielded[index] = emit(body_path, output_path, "Optional", "present_state", [value])
                state_types[outputs[index]] = declaration.type
                state_type = body.input[index + 2].type if parameter_optional else declaration.type
                projected_passthrough(entered, path, yielded[index], raw, is_sequence, state_type)
                if parameter_optional and not result_optional:
                    running_results[index] = emit(entered, output_path, "OptionalGetElement", "final_state", [raw])
                    skipped_results[index] = emit(skipped, output_path, "OptionalGetElement", "initial_state",
                                                  [initial[index]])
                continue
            leaf = declaration.type.tensor_type.elem_type
            if count:
                empty, suffix = index_result(entered, skipped, output_path, boundary, raw, declaration,
                                             historical_loop=version < 11)
            else:
                # FROG While supports shift registers. Keep the growing array
                # in one register and append a leading-axis item each trip.
                suffix = shape(declaration, output_path)
                require(len(suffix) < 16, "loop_scan_rank", output_path, "A collected result adds one dimension.")
                empty = qualified(scope, "empty_" + declaration.name)
                literal(scope, output_path, empty, leaf, (0, *suffix), [])
                previous = qualified(body_path, "accumulator_" + declaration.name)
                declared_marker(body_path, output_path, empty, previous, leaf, (None, *suffix))
                if version < 13:
                    item = emit(body_path, output_path, "Unsqueeze", "scan_item", [value], axes=[0])
                else:
                    axis = qualified(body_path, "scan_axis")
                    literal(body_path, output_path, axis, TensorProto.INT64, (1,), [0])
                    item = emit(body_path, output_path, "Unsqueeze", "scan_item", [value, axis])
                accumulated = emit(body_path, output_path, "Concat", "scan_accumulated", [previous, item], axis=0)
                if version < 4:
                    # Concat-1 does not infer a result shape. The accumulator
                    # keeps the declared suffix and grows only along axis zero.
                    flat.graph.value_info.append(helper.make_tensor_value_info(accumulated, leaf, [None, *suffix]))
                append_node(onnx.helper.make_node("Identity", [accumulated], [raw]), entered, output_path)
                initial.append(empty)
                state_parameters.append(previous)
                yielded[index] = accumulated
            skipped_results.append(empty)
            scan_results[outputs[index]] = (len(suffix) + 1, 0)
            indexed_contracts[outputs[index]] = (leaf, suffix)
        loops.append(LoopRegion(path, entered, body_path, "Loop", tuple(initial), tuple(state_parameters),
                                tuple(yielded), raw_results, count=count or None, index=parameters[body_index.name],
                                continuation=continuation, kind="for_loop" if count else "while_loop",
                                scan_accumulators=len(initial) - state_count))
        entry_case(path, scope, boundary, outputs, entered, tuple(running_results), skipped, tuple(skipped_results), "Loop",
                   sequence_outputs, indexed_contracts, state_types)

    def project_scan(node, scope, path, inputs, outputs, values, depth):
        require(version >= 9, "scan_legacy_batch", path, "Scan-8 requires the historical batch and sequence-length contract.")
        attrs = {attr.name: attr for attr in node.attribute}
        require("body" in attrs and "num_scan_inputs" in attrs, "scan_body", path,
                "Scan needs a body and the number of indexed inputs.")
        body = attrs["body"].g
        body_path = f"{path}/attribute/{list(attrs).index('body')}/g"
        indexed_count = attrs["num_scan_inputs"].i
        state_count = len(inputs) - indexed_count
        require(0 < indexed_count <= len(inputs) and state_count <= len(outputs)
                and len(body.input) == len(inputs) and len(body.output) == len(outputs)
                and all(inputs) and all(outputs), "scan_body_ports", path,
                "Scan state and indexed ports must match the complete body interface.")

        def flags(name, count):
            entries = list(attrs[name].ints) if name in attrs else [0] * count
            require(len(entries) == count, "scan_attribute", f"{path}/attribute/{name}",
                    "Expected one attribute value per indexed port.")
            return entries

        input_axes = flags("scan_input_axes", indexed_count)
        output_axes = flags("scan_output_axes", len(outputs) - state_count)
        input_directions = flags("scan_input_directions", indexed_count)
        output_directions = flags("scan_output_directions", len(output_axes))
        require(all(value in (0, 1) for value in input_directions + output_directions), "scan_direction", path,
                "Each traversal flag must be 0 (forward) or 1 (reverse).")
        entered, skipped = path + "/entry/true", path + "/entry/false"
        parameters = {value.name: qualified(body_path, value.name) for value in body.input}
        initial = tuple(inputs[:state_count])
        for index, (parameter, source) in enumerate(zip(body.input[:state_count], initial, strict=True)):
            append_node(onnx.helper.make_node("Identity", [source], [parameters[parameter.name]]), body_path,
                        f"{body_path}/input/{index}")

        indexed = []
        for index, (value, parameter, axis, reverse) in enumerate(zip(inputs[state_count:], body.input[state_count:],
                                                                    input_axes, input_directions, strict=True), state_count):
            location = f"{path}/input/{index}"
            inner = shape(parameter, f"{body_path}/input/{index}")
            rank = len(inner) + 1
            axis = scan_axis(axis, rank, location)
            scan_inputs.add(value)
            leaf = parameter.type.tensor_type.elem_type
            ordered = transpose(scope, location, value, [axis, *(i for i in range(rank) if i != axis)], leaf)
            ordered = scan_order(scope, location, ordered, reverse, leaf)
            # The placeholder is replaced by the indexed tunnel. E8M0 has no zero.
            fill = {TensorProto.STRING: b"", TensorProto.FLOAT8E8M0: 1}.get(leaf, 0)
            local = parameters[parameter.name]
            literal(body_path, f"{body_path}/input/{index}", local, leaf, inner, [fill] * math.prod(inner))
            indexed.append((ordered, local))

        boundary = entry_selector(scope, path + "/input", scan_length(scope, path + "/input", indexed))
        yielded = visit(body, body_path, values, depth + 1, parameters)
        raw_results = tuple(qualified(entered, output) for output in outputs)
        running, empty = [], list(initial)
        for index, (value, raw) in enumerate(zip(yielded, raw_results, strict=True)):
            location = f"{path}/output/{index}"
            if index < state_count:
                append_node(onnx.helper.make_node("Identity", [value], [raw]), entered, location)
                running.append(raw)
                continue
            blank, suffix = index_result(entered, skipped, location, boundary, raw, body.output[index])
            rank = 1 + len(suffix)
            axis = scan_axis(output_axes[index - state_count], rank, location)
            order = list(range(1, rank))
            order.insert(axis, 0)
            element = body.output[index].type.tensor_type.elem_type
            ordered = scan_order(entered, location, raw, output_directions[index - state_count], element)
            running.append(transpose(entered, location, ordered, order, element))
            empty.append(transpose(skipped, location, blank, order, element))
            scan_results[outputs[index]] = (rank, axis)
        loops.append(LoopRegion(path, entered, body_path, "Scan", initial, tuple(parameters.values())[:state_count],
                               yielded, raw_results, indexed_inputs=tuple(indexed)))
        entry_case(path, scope, boundary, outputs, entered, tuple(running), skipped, tuple(empty), "Scan")

    def project_scan8(node, scope, path, inputs, outputs, values, depth):
        attrs = {attr.name: attr for attr in node.attribute}
        require(len(inputs) >= 2 and "body" in attrs and "num_scan_inputs" in attrs,
                "scan_body", path, "Scan-8 requires sequence inputs and a body graph.")
        lengths, *batched = inputs
        body = attrs["body"].g
        body_path = f"{path}/attribute/{list(attrs).index('body')}/g"
        n_indexed = attrs["num_scan_inputs"].i
        n_states = len(batched) - n_indexed
        require(0 < n_indexed <= len(batched) and n_states <= len(outputs)
                and len(body.input) == len(batched) and len(body.output) == len(outputs)
                and all(batched) and all(outputs), "scan_body_ports", path,
                "Scan-8 state and sequence ports must match the complete body interface.")
        directions = list(attrs["directions"].ints) if "directions" in attrs else [0] * n_indexed
        require(len(directions) == n_indexed and all(direction in (0, 1) for direction in directions),
                "scan_direction", path, "Each input has one forward or reverse traversal flag.")

        location = path + "/input"
        entered, skipped, batch_body = path + "/entry/true", path + "/entry/false", path + "/batch"
        max_time = None
        batch_inputs = []
        index_elements = []
        for index, (outer, parameter) in enumerate(zip(batched, body.input, strict=True)):
            dims = shape(parameter, f"{body_path}/input/{index}")
            is_state = index < n_states
            element, batch_shape = scan8_input(outer, location, dims if is_state else (None, *dims))
            require(element == parameter.type.tensor_type.elem_type, "scan8_input_type", location,
                    "Each batch input must preserve its body element type.")
            if not is_state:
                time = batch_shape[1]
                require(time is not None and (max_time is None or max_time == time), "scan8_time_shape", location,
                        "Scan-8 needs one declared maximum sequence length for its padding.")
                max_time = time
                index_elements.append((element, dims))
            inner = fill_tensor(batch_body, location, parameter.name + " batch slice", element, batch_shape[1:])
            scan_inputs.add(outer)
            batch_inputs.append((outer, inner))

        maximum = qualified(scope, "maximum_sequence_length")
        literal(scope, location, maximum, TensorProto.INT64, [], [max_time])
        one = qualified(scope, "sequence_axis")
        literal(scope, location, one, TensorProto.INT64, [], [1])
        matches_time = []
        for source in batched[n_states:]:
            dims = emit(scope, location, "Shape", "sequence_shape", [source])
            time = emit(scope, location, "Gather", "padded_length", [dims, one], axis=0)
            matches_time.append(emit(scope, location, "Equal", "matches_maximum_length", [time, maximum]))
        correct_time = matches_time[0]
        for matches in matches_time[1:]:
            correct_time = emit(scope, location, "And", "shared_maximum_length", [correct_time, matches])
        if lengths:
            element, _ = scan8_input(lengths, location, ())
            require(element == TensorProto.INT64, "scan8_length_type", location, "Sequence lengths use INT64.")
            entry = fill_tensor(batch_body, location, "sequence_length", element, ())
            batch_inputs.append((lengths, entry))
            scan_inputs.add(lengths)
        else:
            entry = maximum
        batch_count = scan_length(scope, location, batch_inputs)
        batch_count = checked_count(scope, location, batch_count, correct_time)
        batch_selector = entry_selector(scope, location, batch_count)

        sequence = path + "/sequence"
        active, inactive, step = sequence + "/nonempty", sequence + "/empty", sequence + "/step"
        padded = sequence + "/padding"
        initial = tuple(value for _, value in batch_inputs[:n_states])
        time_inputs = [value for _, value in batch_inputs[n_states:n_states + n_indexed]]
        effective = maximum
        if lengths:
            zero = fill_tensor(batch_body, location, "zero", TensorProto.INT64, ())
            negative = scan8_compare(batch_body, location, "Less", "negative_length", entry, zero)
            overflow = scan8_compare(batch_body, location, "Greater", "length_exceeds_maximum", entry, maximum)
            invalid = emit(batch_body, location, "Or", "invalid_sequence_length", [negative, overflow])
            accepted = emit(batch_body, location, "Not", "length_within_padding", [invalid])
            effective = checked_count(batch_body, location, maximum, accepted)
        time_selector = entry_selector(batch_body, location, effective)
        iteration = fill_tensor(step, location, "time_index", TensorProto.INT64, ())
        execute = scan8_compare(step, location, "Less", "inside_this_sequence", iteration, entry)
        parameters = {parameter.name: qualified(body_path, parameter.name) for parameter in body.input}
        for index, (parameter, source) in enumerate(zip(body.input[:n_states], initial, strict=True)):
            append_node(onnx.helper.make_node("Identity", [source], [parameters[parameter.name]]), step,
                        f"{body_path}/input/{index}")
        time_indexed = []
        reverse_index = None
        for index, (source, parameter, (element, dims), direction) in enumerate(zip(
                time_inputs, body.input[n_states:], index_elements, directions, strict=True), n_states):
            port_path = f"{body_path}/input/{index}"
            local = parameters[parameter.name]
            if direction:
                if reverse_index is None:
                    last = emit(body_path, port_path, "Sub", "last_active_index", [entry, one])
                    reverse_index = emit(body_path, port_path, "Sub", "reverse_time_index", [last, iteration])
                append_node(onnx.helper.make_node("Gather", [source, reverse_index], [local], axis=0), body_path, port_path)
            else:
                literal(step, port_path, local, element, dims, [b"" if element == TensorProto.STRING else 0] * math.prod(dims))
                time_indexed.append((source, local))
        yielded = visit(body, body_path, values, depth + 1, parameters)
        metadata = [(value.type.tensor_type.elem_type, shape(value, f"{body_path}/output/{j}"))
                    for j, value in enumerate(body.output)]
        step_results = tuple(qualified(step, value) for value in outputs)
        padding = tuple(parameters[value.name] for value in body.input[:n_states]) + tuple(
            fill_tensor(padded, path, "padding", element, dims) for element, dims in metadata[n_states:])
        entry_case(sequence + "/active-element", step, execute, step_results, body_path, yielded, padded, padding, "Scan-8 element")

        time_results = tuple(qualified(active, value) for value in outputs)
        batch_results = tuple(qualified(batch_body, value) for value in outputs)
        empty_time = []
        for index, (local, result, (element, dims)) in enumerate(zip(step_results, time_results, metadata, strict=True)):
            result_path = f"{path}/output/{index}"
            if index < n_states:
                append_node(onnx.helper.make_node("Identity", [local], [result]), active, result_path)
                empty_time.append(initial[index])
            else:
                empty_time.append(fill_tensor(inactive, result_path, "empty_sequence", element, (0, *dims)))
                declared_marker(active, result_path, empty_time[-1], result, element, (None, *dims))
        loops.append(LoopRegion(sequence, active, step, "Scan sequence", initial,
                               tuple(parameters.values())[:n_states], step_results, time_results,
                               count=effective, index=iteration, indexed_inputs=tuple(time_indexed)))

        time_case = sequence + "/entry"
        for index, (result, yes, (element, dims)) in enumerate(zip(batch_results, time_results, metadata, strict=True)):
            if index < n_states:
                markers[len(flat.graph.node)] = (time_selector, yes, empty_time[index], False, None)
                append_node(onnx.helper.make_node("Identity", [yes], [result]), batch_body, path)
            else:
                declared_marker(batch_body, path, yes, result, element, (None, *dims))
        regions.append(IfRegion(time_case, batch_body, time_selector, batch_results,
            {"then_branch": IfBranch(active, time_results), "else_branch": IfBranch(inactive, tuple(empty_time))},
            operation="Scan-8 sequence entry"))

        batch_results_raw = tuple(qualified(entered, value) for value in outputs)
        empty_batch = []
        for index, (result, returned, (element, suffix)) in enumerate(zip(
                batch_results_raw, outputs, metadata, strict=True)):
            state = index < n_states
            location = f"{path}/output/{index}"
            dims = suffix if state else (None, *suffix)
            require(len(dims) < 16, "loop_scan_rank", location, "A batched result adds one dimension.")
            empty_dims = (0, *suffix) if state else (0, max_time, *suffix)
            empty_batch.append(fill_tensor(skipped, location, "empty_batch", element, empty_dims))
            declared_marker(entered, location, empty_batch[-1], result, element, (None, *dims))
            declared_marker(scope, location, result, returned, element, (None, *dims))
            scan8_outputs[returned] = (len(dims) + 1, (0,) if state else (0, 1))
        loops.append(LoopRegion(path, entered, batch_body, "Scan", (), (), batch_results, batch_results_raw,
                               indexed_inputs=tuple(batch_inputs)))
        regions.append(IfRegion(path, scope, batch_selector, tuple(outputs),
            {"then_branch": IfBranch(entered, batch_results_raw), "else_branch": IfBranch(skipped, tuple(empty_batch))},
            operation="Scan-8 batch entry"))

    visit(model.graph, "/graph", {}, 0)
    # Cast and CastLike preserve the data input's axes, including axes whose
    # lengths come from the number of iterations rather than an ONNX sample.
    variable_axes = dict(scan8_outputs)
    variable_axes.update((name, (rank, (axis,))) for name, (rank, axis) in scan_results.items())
    for node in flat.graph.node:
        if not node.domain and node.op_type in CAST_OPS and node.input and node.output:
            extent = variable_axes.get(node.input[0])
            if extent is not None:
                variable_axes[node.output[0]] = extent
    for declarations in (flat.graph.value_info, flat.graph.output):
        for value in declarations:
            extent = variable_axes.get(value.name)
            if extent is None:
                continue
            rank, axes = extent
            tensor = value.type.tensor_type
            require(value.type.HasField("tensor_type") and tensor.HasField("shape") and
                    len(tensor.shape.dim) == rank, "loop_scan_rank", "/graph/value/" + value.name,
                    "The indexed result has the body result rank plus one.")
            for axis in axes:
                tensor.shape.dim[axis].Clear()
    conditional_values = scan_inputs | sequence_tensor_values | flex_varying_gather_inputs | gradient_extents
    gradient_values = set(gradient_extents)
    loop_extents = set()
    body_scopes = tuple(loop.body + "/" for loop in loops)
    for index, node in enumerate(flat.graph.node):
        scope, source = sources[f"/graph/node/{index}"]
        if (any(value in dynamic_scan_order_outputs for value in node.output) or
                (node.op_type == "Slice" and source.startswith(body_scopes)) or
                any(value in loop_extents for value in node.input)):
            loop_extents.update(value for value in node.output if value)
        if gradient_extents and (index in markers or any(value in gradient_values for value in node.input)):
            gradient_values.update(value for value in node.output if value)
        if index in markers or any(value in conditional_values for value in node.input):
            conditional_values.update(value for value in node.output if value)
        # Loop bodies can select tensors with different extents from a sequence.
        # Rank stays known and native broadcasting checks the actual extents.
        in_sequence_loop = not node.domain and scope in sequence_loop_bodies
        if ((in_sequence_loop and node.op_type == "SequenceAt") or
                any(value in sequence_tensor_values for value in node.input)):
            sequence_tensor_values.update(value for value in node.output if value)
        if in_sequence_loop and node.op_type == "Identity":
            conditional_values.update(value for value in node.output if value)
    conditional_values = frozenset(conditional_values | loop_extents | sequence_tensor_values)
    try:
        checked = _load_flat_model(flat, resource_base, markers, conditional_values, frozenset(loop_extents),
                                   verification_inputs, frozenset(sequence_tensor_values | flex_varying_gather_inputs | gradient_values),
                                   gradient_runtime_extents=frozenset(gradient_values),
                                   projected=bool(flex_types),
                                   propagate_shapes=bool(flex_types), squeeze_split_ranks=squeeze_split_ranks,
                                   detect_regional_range_limits=True, case_joins=(regions, loops, frames),
                                   scan_reversal_nodes=scan_reversal_nodes,
                                   scan_permutation_nodes=scan_permutation_nodes)
    except _RegionalSingletonReturns as adapters:
        repeated = adapters.returns & singleton_returns
        require(not repeated, "if_result_rank", min(repeated)[0] if repeated else "/graph",
                "Could not represent the internal singleton return as a vector.")
        return _conditional_projection(original, resource_base, normalize_conditions, static_cases=static_cases,
                                       range_limit_adapters=range_limit_adapters,
                                       singleton_returns=singleton_returns | adapters.returns,
                                       gradient_extents=gradient_extents)
    except _RegionalRangeLimits as adapters:
        paths = frozenset(sources[f"/graph/node/{index}"][1] for index in adapters.indices)
        require(not paths & range_limit_adapters, "shape_unavailable", min(paths),
                "Could not normalize the singleton Range limit to a scalar.")
        return _conditional_projection(original, resource_base, normalize_conditions, static_cases=static_cases,
                                       range_limit_adapters=range_limit_adapters | paths,
                                       singleton_returns=singleton_returns, gradient_extents=gradient_extents)
    except ImportRefusal as error:
        pointer = error.diagnostic["source"]
        prefix = "/".join(pointer.split("/")[:4])
        if prefix not in sources:
            raise
        raise ImportRefusal(error.diagnostic["code"].removeprefix("onnx_import."),
                            sources[prefix][1] + pointer[len(prefix):], error.diagnostic["message"]) from error
    shapes, types = model_shapes(checked, conditional_values), model_types(checked)
    optionals = optional_values(checked)
    consumed = {value for node in checked.graph.node for value in node.input}
    terminal_results = {value.name: value for value in checked.graph.output
                        if value.name not in consumed and value.type.HasField("tensor_type")}
    to_normalize = set()
    for region in regions:
        dims = shapes.get(region.condition)
        if region.input_shape_guard:
            require(types.get(region.condition) == TensorProto.INT64 and dims == (),
                    "if_condition_type", region.source, "The checked shape gate needs a scalar I64 selector.")
            for outer, accepted in zip(region.results, region.arms["then_branch"].results, strict=True):
                require(outer in shapes and accepted in shapes and outer in types and types[outer] == types.get(accepted)
                        and (outer in optionals) == (accepted in optionals), "if_result_type", region.source,
                        "A shape guard must preserve the admitted output type.")
                declared, computed = shapes[outer], shapes[accepted]
                if declared == computed:
                    continue
                # The guard checks input rank and extents, while the selected
                # arm can derive a final tensor shape from runtime input values.
                # Preserve the source descriptor, and let the native indicator
                # resize to the verified arm's shape on the projected graph.
                require(outer in terminal_results and declared is not None and computed is not None
                        and len(declared) == len(computed)
                        and all(x is None or y is None or x == y for x, y in zip(declared, computed)),
                        "if_result_shape", region.source, "A shape guard must preserve the admitted output rank and known extents.")
                target = terminal_results[outer].type.tensor_type.shape
                target.CopyFrom(onnx.helper.make_tensor_type_proto(types[outer], computed).tensor_type.shape)
                shapes[outer] = computed
            continue
        require(types.get(region.condition) == TensorProto.BOOL and dims is not None
                and all(d == 1 for d in dims),
                "if_condition_type", region.source + "/input/0", "If requires exactly one BOOL element.")
        if dims:
            require(region.source not in normalize_conditions, "if_condition_type", region.source + "/input/0",
                    "Could not normalize the selector to a scalar.")
            to_normalize.add(region.source)
        for index, (outer, yes, no) in enumerate(zip(
                region.results, region.arms["then_branch"].results, region.arms["else_branch"].results, strict=True)):
            path = f"{region.source}/output/{index}"
            require(all(value in types and value in shapes for value in (outer, yes, no))
                    and types[outer] == types[yes] == types[no]
                    and (outer in optionals) == (yes in optionals) == (no in optionals), "if_result_type", path,
                    "Both branches must agree on the element type.")
            actual, positive, negative = (shapes[value] for value in (outer, yes, no))
            if region.selected_branch:
                require(actual == (positive if region.selected_branch == "then_branch" else negative),
                        "if_result_shape", path, "The selected subdiagram must preserve the output shape.")
                continue
            if actual is None and positive is None and negative is None:
                continue
            require(actual is not None and positive is not None and negative is not None
                    and len(actual) == len(positive) == len(negative), "if_result_rank", path,
                    "A Case tunnel needs the same known rank in both branches.")
            require(region.operation != "If" or version >= 11 or positive == negative and None not in positive, "if_result_shape", path,
                    "This historical If schema requires the same fixed shape in both branches.")
            joined = tuple(a if a == b else None for a, b in zip(positive, negative, strict=True))
            require(actual == joined, "if_result_shape", path,
                    "The declared result is incompatible with the dimensions of at least one branch.")
    for loop in loops:
        if loop.count is not None:
            require(types.get(loop.count) == TensorProto.INT64 and shapes.get(loop.count) == (),
                    "loop_count_type", loop.source + "/input/0", "For count requires a scalar INT64.")
        if loop.continuation is not None:
            require(types.get(loop.continuation) == TensorProto.BOOL and shapes.get(loop.continuation) == (),
                    "loop_condition_type", loop.source, "The loop continuation must be a scalar BOOL.")
        lengths = set()
        for source, parameter in loop.indexed_inputs:
            dims = shapes.get(source)
            require(dims and dims[1:] == shapes.get(parameter) and types.get(source) == types.get(parameter),
                    "scan_input_type", loop.source, "An indexed input must match the body parameter after removing its axis.")
            if dims[0] is not None:
                lengths.add(dims[0])
        require(len(lengths) <= 1, "scan_input_length", loop.source, "All indexed inputs must have equal sequence lengths.")
        for ordinal, (start, result) in enumerate(zip(loop.initial, loop.yielded[:len(loop.initial)], strict=True)):
            initial_shape, final_shape = shapes.get(start), shapes.get(result)
            expected = initial_shape
            if ordinal >= len(loop.initial) - loop.scan_accumulators:
                expected = (None, *initial_shape[1:])
            require(start in types and result in types and start in shapes and result in shapes
                    and types[start] == types[result] and expected == final_shape
                    and (start in optionals) == (result in optionals) == (loop.state_parameters[ordinal] in optionals),
                    "loop_state_type", f"{loop.source}/output/{ordinal}",
                    "The initial state and its update must have the same storage type and shape.")
        for value, raw in zip(loop.yielded[len(loop.initial):], loop.results[len(loop.initial):], strict=True):
            dims = shapes.get(value)
            require(dims is not None and types.get(value) == types.get(raw) and (None, *dims) == shapes[raw],
                    "loop_scan_type", loop.source, "The indexed tunnel adds one axis to a fixed body result shape.")
    for frame in frames:
        require(all(types.get(value) == frame.element and shapes.get(value) == frame.dimensions
                    for value in (frame.incoming, frame.parameter, frame.yielded, frame.result)),
                "flex_modifier_result", frame.source,
                "The modifier must preserve the inferred score shape and element type.")
    if to_normalize:
        return _conditional_projection(original, resource_base, normalize_conditions | to_normalize,
                                       static_cases=static_cases, range_limit_adapters=range_limit_adapters,
                                       singleton_returns=singleton_returns, gradient_extents=gradient_extents)
    return ConditionalImport(original, checked, regions, loops, frames, sources, branch_names, conditional_values,
                             capture_aliases)


GRADIENT_FLOATS = (TensorProto.FLOAT16, TensorProto.FLOAT, TensorProto.DOUBLE)
GRADIENT_ACTIVATIONS = {"Abs", "Cos", "LogSoftmax", "Reciprocal", "Relu", "Sigmoid",
                        "Sin", "Softmax", "Softplus", "Sqrt", "Tanh"}
GRADIENT_PRIMITIVES = {"Add", "Sub", "Mul", "Div", "Identity", "Neg", "Exp", "Log", "ReduceSum",
              "Reshape", "Expand", "Constant", "Gemm", "MatMul", "Transpose", "Conv"} | GRADIENT_ACTIVATIONS | {"ReduceMean", "Pow"}


@dataclass(frozen=True)
class GradientTensor:
    dtype: int
    shape: tuple[int | str | None, ...]


def describe_tensors(model):
    graph = onnx.shape_inference.infer_shapes(model, strict_mode=False).graph
    result = {tensor.name: GradientTensor(tensor.data_type, tuple(tensor.dims)) for tensor in graph.initializer}
    for row in (*graph.input, *graph.output, *graph.value_info):
        if not row.type.HasField("tensor_type"):
            continue
        value = row.type.tensor_type
        if value.HasField("shape"):
            dims = tuple(axis.dim_value if axis.HasField("dim_value") else axis.dim_param or None
                         for axis in value.shape.dim)
            result[row.name] = GradientTensor(value.elem_type, dims)
    return result


class GradientProjectionError(ValueError):
    def __init__(self, path, detail):
        super().__init__(detail)
        self.path = path


class GradientDerivative:
    def __init__(self, model, prior, node, source, names, node_limit):
        self.model = model
        self.opset = next(item.version for item in model.opset_import if not item.domain)
        self.prior = prior
        self.source = source
        self.names = names
        self.node_limit = node_limit
        self.types = describe_tensors(model)
        self.generated = []
        self.initializers = {item.name: item for item in model.graph.initializer}
        self.producers = {output: primal for primal in prior for output in primal.output if output}
        self.adjoints = {}
        self.constants = {}
        self.runtime_shapes = {}

        schema = onnx.defs.get_schema("Gradient", 1, TRAINING_DOMAIN)
        attrs = {item.name: item for item in node.attribute}
        self.require(len(attrs) == len(node.attribute) and {"xs", "y"} <= attrs.keys() <= set(schema.attributes) and
                     all(item.type == schema.attributes[name].type for name, item in attrs.items()),
                     "Gradient requires typed xs and y, with optional zs.")
        try:
            xs = [item.decode("utf-8") for item in attrs["xs"].strings]
            zs = [item.decode("utf-8") for item in attrs["zs"].strings] if "zs" in attrs else []
            self.y = attrs["y"].s.decode("utf-8")
        except UnicodeDecodeError as error:
            raise GradientProjectionError(source, "Gradient symbols must be valid UTF-8.") from error
        symbols = xs + zs
        self.require(xs and len(symbols) == len(node.input) and 0 < len(node.output) <= len(xs) and
                     len(set(symbols)) == len(symbols) and all(symbols) and all(node.input) and any(node.output),
                     "Gradient operands are ordered xs then zs, with one optional output per xs.")
        self.loss = self.value_type(self.y)
        self.require(self.loss.dtype in GRADIENT_FLOATS,
                     "Gradient requires a FLOAT16, FLOAT or DOUBLE target.")
        self.require(all(not isinstance(size, int) or size >= 0 for size in self.loss.shape),
                     "Gradient dimensions cannot be negative.")
        self.substitutions = dict(zip(symbols, node.input, strict=True))
        for symbol, operand in self.substitutions.items():
            spec = self.value_type(symbol)
            self.require(spec == self.value_type(operand),
                         "Gradient inputs must match their symbols in type and shape.")
        self.require(all(self.value_type(symbol).dtype == self.loss.dtype for symbol in xs),
                     "Gradient differentiated inputs must have the same floating-point type as the loss.")
        self.check_independent_symbols()
        self.outputs = dict(zip(xs, node.output))

    def check_independent_symbols(self):
        independent = set(self.substitutions)
        computed = set(self.initializers) - independent
        derived = set()
        for node in self.prior:
            inputs = set(node.input) - {""}
            if not inputs <= computed | derived | independent:
                continue
            outputs = set(node.output) - {""}
            if inputs & (independent | derived):
                overlap = independent & outputs
                self.require(not overlap, f"Gradient symbols must be independent: {sorted(overlap)!r} can be computed from the others.")
                derived.update(outputs)
            else:
                computed.update(outputs - independent)

    def require(self, condition, message):
        if not condition:
            raise GradientProjectionError(self.source, message)

    def value_type(self, value):
        self.require(value in self.types, f"Gradient requires a known tensor rank for {value!r}.")
        return self.types[value]

    def name(self):
        index = len(self.generated)
        prefix = "_frog_gradient_" + self.source.rsplit("/", 1)[-1]
        while f"{prefix}_{index}" in self.names:
            index += 1
        result = f"{prefix}_{index}"
        self.names.add(result)
        return result

    def emit(self, op, inputs, output=None, **attrs):
        self.require(len(self.prior) + len(self.generated) < self.node_limit,
                     "Expanded gradient exceeds the projected diagram budget.")
        result = output or self.name()
        tag = self.source + "/derivative/" + str(len(self.generated))
        self.generated.append(helper.make_node(op, inputs, [result], name=tag, **attrs))
        return result

    def literal(self, dtype, values, shape):
        key = (dtype, tuple(values), shape)
        if key not in self.constants:
            tensor = helper.make_tensor("gradient_constant", dtype, shape, values)
            self.constants[key] = self.emit("Constant", [], value=tensor)
        return self.constants[key]

    def axes(self, values):
        return self.literal(TensorProto.INT64, values, (len(values),))

    def zeros_or_ones(self, target, value):
        literal = self.literal(target.dtype, [value], ())
        return self.emit("Expand", [literal, self.axes(target.shape)]) if target.shape else literal

    def expand(self, value, target):
        return self.emit("Expand", [value, self.axes(target)])

    def reshape_adjoint(self, value, target):
        if self.opset >= 14:
            return self.emit("Reshape", [value, self.axes(target.shape)], allowzero=1)
        if 0 in target.shape:
            # Earlier Reshape copies input dimensions at zero. An empty
            # adjoint already has a fully determined result.
            return self.literal(target.dtype, [], target.shape)
        return self.emit("Reshape", [value, self.axes(target.shape)])

    def runtime_shape(self, reference):
        if reference not in self.runtime_shapes:
            self.runtime_shapes[reference] = self.emit("Shape", [reference])
        return self.runtime_shapes[reference]

    def sum_adjoint(self, value, axes, keepdims):
        if self.opset < 13:
            return self.emit("ReduceSum", [value], axes=axes, keepdims=keepdims)
        return self.emit("ReduceSum", [value, self.axes(axes)], keepdims=keepdims)

    def unbroadcast_symbolic(self, value, source, target, reference, exact_trailing):
        offset = len(source) - len(target.shape)
        self.require(offset >= 0, "Gradient could not reverse the observed symbolic broadcast.")
        pairs = tuple(zip(source[offset:], target.shape, strict=True))
        self.require(all(not isinstance(actual, int) or not isinstance(want, int) or want in (1, actual)
                         for actual, want in pairs),
                     "Gradient could not reverse the observed symbolic broadcast.")
        pairs = pairs[:len(pairs) - exact_trailing]
        if offset:
            value = self.sum_adjoint(value, list(range(offset)), 0)
        if any(not isinstance(want, int) and not (actual == 1 or (want is not None and want == actual))
               for actual, want in pairs):
            self.require(self.opset >= 13, "Gradient needs opset 13 for runtime broadcast axes.")
            one = self.literal(TensorProto.INT64, [1], ())
            units = self.emit("Equal", [self.runtime_shape(reference), one])
            axes = self.emit("Squeeze", [self.emit("NonZero", [units]), self.axes([0])])
            return self.emit("ReduceSum", [value, axes], keepdims=1, noop_with_empty_axes=1)
        axes = [index for index, (actual, want) in enumerate(pairs) if want == 1 and actual != 1]
        return self.sum_adjoint(value, axes, 1) if axes else value

    def reverse_sum_symbolic(self, node, incoming, target, reference):
        dims, keep = self.reduce_axes(node, len(target.shape))
        if not dims:
            return incoming
        if not keep:
            axes = sorted(dims)
            if self.opset < 13:
                incoming = self.emit("Unsqueeze", [incoming], axes=axes)
            else:
                incoming = self.emit("Unsqueeze", [incoming, self.axes(axes)])
        return self.emit("Expand", [incoming, self.runtime_shape(reference)])

    def unbroadcast(self, value, source, target, reference=None, *, exact_trailing=0):
        if not all(isinstance(extent, int) for extent in (*source, *target.shape)):
            self.require(reference is not None, "Gradient needs the original runtime broadcast shape.")
            return self.unbroadcast_symbolic(value, source, target, reference, exact_trailing)
        if source == target.shape:
            return value
        offset = len(source) - len(target.shape)
        self.require(offset >= 0 and all(want in (1, actual) for actual, want in zip(source[offset:], target.shape)),
                     "Gradient could not reverse the observed broadcast.")
        axes = [*range(offset), *(index + offset for index, (actual, want) in enumerate(zip(source[offset:], target.shape))
                                  if want == 1 and actual != 1)]
        if axes:
            if self.opset < 13:
                value = self.emit("ReduceSum", [value], axes=axes, keepdims=1)
            else:
                value = self.emit("ReduceSum", [value, self.axes(axes)], keepdims=1)
        return self.reshape_adjoint(value, target) if offset else value

    def add_adjoint(self, value, contribution):
        if value in self.adjoints:
            contribution = self.emit("Add", [self.adjoints[value], contribution])
        self.adjoints[value] = contribution

    def slice(self):
        needed, selected = {self.y}, []
        for node in reversed(self.prior):
            outputs = [name for name in node.output if name]
            affected = [name for name in outputs if name in needed and name not in self.substitutions]
            if not affected:
                continue
            self.require(len(outputs) == 1 and not node.domain,
                         f"Gradient cannot replay the forward node {node.domain or 'ai.onnx'}::{node.op_type}.")
            needed.update(name for name in node.input if name)
            selected.append(node)
        unresolved = needed - self.substitutions.keys() - self.producers.keys() - self.initializers.keys()
        self.require(not unresolved, f"Gradient is missing independent input {sorted(unresolved)!r}.")
        return reversed(selected)

    def forward(self, selected):
        evaluated = dict(self.substitutions)
        for node in selected:
            result, = node.output
            inputs = [evaluated.get(value, value) for value in node.input]
            attrs = {attr.name: helper.get_attribute_value(attr) for attr in node.attribute}
            name = self.emit(node.op_type, inputs, **attrs)
            if node.op_type == "Conv" and any(not isinstance(size, int)
                                             for size in self.value_type(result).shape):
                tensor = self.value_type(result)
                self.declare_generated_tensor(name, tensor.dtype, (None,) * len(tensor.shape))
            evaluated[result] = name
        return evaluated

    def reduce_axes(self, node, extent):
        attrs = {attr.name: helper.get_attribute_value(attr) for attr in node.attribute}
        if len(node.input) > 1 and node.input[1]:
            key = node.input[1]
            self.require(all(value.name != key for value in self.model.graph.input),
                         f"Gradient requires constant {node.op_type} axes.")
            tensor = self.initializers.get(key)
            if tensor is None and (producer := self.producers.get(key)) is not None and producer.op_type == "Constant":
                tensor = constant_tensor(producer, self.source)
            self.require(tensor is not None, f"Gradient requires constant {node.op_type} axes.")
            dims = list(numpy_helper.to_array(tensor).ravel())
        else:
            dims = attrs.get("axes", [])
        if not dims and not attrs.get("noop_with_empty_axes", 0):
            dims = list(range(extent))
        self.require(all(-extent <= index < extent for index in dims), f"Gradient found invalid {node.op_type} axes.")
        dims = {index % extent for index in dims}
        return dims, attrs.get("keepdims", 1)

    def transpose_matrix(self, value, rank):
        return self.emit("Transpose", [value], perm=[*range(rank - 2), rank - 1, rank - 2])

    def matrix_rank_axis(self, operation, value, axes):
        if self.opset < 13:
            return self.emit(operation, [value], axes=axes)
        return self.emit(operation, [value, self.axes(axes)])

    def matrix_adjoint(self, value, batch, promoted, original, transposed, reference, vector_axis, symbolic):
        value = self.unbroadcast(value, (*batch, *promoted[-2:]), GradientTensor(original.dtype, promoted),
                                 reference, exact_trailing=2)
        if len(original.shape) == 1:
            if symbolic:
                return self.matrix_rank_axis("Squeeze", value, [vector_axis])
            return self.reshape_adjoint(value, original)
        return self.transpose_matrix(value, len(promoted)) if transposed else value

    def reverse_matrix_product(self, node, incoming, evaluated, differentiable, source):
        a, b = node.input[:2]
        left, right = self.value_type(a), self.value_type(b)
        left_shape, right_shape = left.shape, right.shape
        self.require(left_shape and right_shape, "Gradient matrix products need non-scalar operands.")
        attrs = view_attributes(node) if node.op_type == "Gemm" else {}
        trans_a = bool(attrs.get("transA", 0)) and len(left_shape) > 1
        trans_b = bool(attrs.get("transB", 0))
        left_vector, right_vector = len(left_shape) == 1, len(right_shape) == 1
        av, bv = evaluated.get(a, a), evaluated.get(b, b)
        symbolic = any(not isinstance(size, int) for size in (*left_shape, *right_shape, *source.shape))
        if trans_a:
            left_shape = (*left_shape[:-2], left_shape[-1], left_shape[-2])
            av = self.transpose_matrix(av, len(left_shape))
        if trans_b:
            right_shape = (*right_shape[:-2], right_shape[-1], right_shape[-2])
            bv = self.transpose_matrix(bv, len(right_shape))
        if left_vector:
            left_shape = (1, *left_shape)
            av = (self.matrix_rank_axis("Unsqueeze", av, [0]) if symbolic else
                  self.reshape_adjoint(av, GradientTensor(left.dtype, left_shape)))
        if right_vector:
            right_shape = (*right_shape, 1)
            bv = (self.matrix_rank_axis("Unsqueeze", bv, [1]) if symbolic else
                  self.reshape_adjoint(bv, GradientTensor(right.dtype, right_shape)))

        # Reverse the MatMul rank promotions and any batch broadcasting.
        batch = source.shape[:max(len(left_shape), len(right_shape)) - 2]
        product_adjoint = incoming
        if left_vector or right_vector:
            matrix_shape = (*batch, left_shape[-2], right_shape[-1])
            if symbolic:
                axes = [len(batch) + axis for axis, vector in enumerate((left_vector, right_vector)) if vector]
                product_adjoint = self.matrix_rank_axis("Unsqueeze", incoming, axes)
            else:
                product_adjoint = self.reshape_adjoint(incoming, GradientTensor(source.dtype, matrix_shape))
        alpha = attrs.get("alpha", 1.0)
        if alpha != 1.0:
            product_adjoint = self.emit("Mul", [product_adjoint, self.literal(source.dtype, [alpha], ())])
        contributions = []
        if a in differentiable:
            value = self.emit("MatMul", [product_adjoint, self.transpose_matrix(bv, len(right_shape))])
            contributions.append((a, self.matrix_adjoint(value, batch, left_shape, left, trans_a, av, 0, symbolic)))
        if b in differentiable:
            value = self.emit("MatMul", [self.transpose_matrix(av, len(left_shape)), product_adjoint])
            contributions.append((b, self.matrix_adjoint(value, batch, right_shape, right, trans_b, bv, 1, symbolic)))
        if len(node.input) == 3 and node.input[2] in differentiable:
            c = node.input[2]
            beta = attrs.get("beta", 1.0)
            value = incoming if beta == 1.0 else self.emit("Mul", [incoming, self.literal(source.dtype, [beta], ())])
            contributions.append((c, self.unbroadcast(value, source.shape, self.value_type(c), evaluated.get(c, c))))
        return contributions

    def convolution_weights_adjoint(self, value, incoming, data, weights, output, pads, strides, dilations, group):
        spatial = data.shape[2:]
        kernel = weights.shape[2:]
        permutation = [1, 0, *range(2, len(data.shape))]
        if group == 1:
            value = self.emit("Transpose", [value], perm=permutation)
        else:
            # Fold the group and original batch into the correlation channels.
            # The batch of the correlation indexes the input channel within a group.
            batch, channels_per_group = data.shape[0], weights.shape[1]
            grouped = GradientTensor(data.dtype, (batch, group, channels_per_group, math.prod(spatial)))
            folded = GradientTensor(data.dtype, (channels_per_group, group * batch, *spatial))
            value = self.reshape_adjoint(value, grouped)
            value = self.emit("Transpose", [value], perm=[2, 1, 0, 3])
            value = self.reshape_adjoint(value, folded)
        filter_value = self.emit("Transpose", [incoming], perm=permutation)
        value = self.emit("Conv", [value, filter_value], strides=dilations, dilations=strides, pads=pads, group=group)
        value = self.emit("Transpose", [value], perm=permutation)
        dimensions = len(kernel)
        cropped = tuple(1 + (n + lo + hi - 1 - (o - 1) * stride) // dilate
                        for n, lo, hi, o, stride, dilate in zip(spatial, pads[:dimensions], pads[dimensions:],
                                                                 output.shape[2:], strides, dilations, strict=True))
        if cropped != kernel:
            value = self.emit("Slice", [value, self.axes([0] * dimensions), self.axes(kernel),
                                        self.axes(range(2, len(data.shape)))])
        return value

    def declare_generated_tensor(self, name, dtype, shape):
        self.model.graph.value_info.append(helper.make_tensor_value_info(name, dtype, shape))
        return name

    def convolution_shape_slice(self, shape, start, end):
        value = self.emit("Slice", [shape, self.axes([start]), self.axes([end])])
        return self.declare_generated_tensor(value, TensorProto.INT64, (end - start,))

    def convolution_runtime_pads(self, input_sizes, kernel_sizes, output_sizes, dimensions, attrs, strides, dilations):
        mode = attrs.get("auto_pad", b"NOTSET")
        if mode not in (b"SAME_UPPER", b"SAME_LOWER"):
            pads = attrs.get("pads", [0] * (2 * dimensions))
            return self.axes(pads[:dimensions]), self.axes(pads[dimensions:])
        one = self.axes([1] * dimensions)
        span = self.emit("Mul", [self.emit("Sub", [kernel_sizes, one]), self.axes(dilations)])
        reached = self.emit("Mul", [self.emit("Sub", [output_sizes, one]), self.axes(strides)])
        full = self.emit("Add", [self.emit("Add", [span, reached]), one])
        difference = self.emit("Sub", [full, input_sizes])
        zero = self.axes([0] * dimensions)
        total = self.emit("Where", [self.emit("Less", [difference, zero]), zero, difference])
        numerator = self.emit("Add", [total, one]) if mode == b"SAME_LOWER" else total
        low = self.emit("Div", [numerator, self.axes([2] * dimensions)])
        return low, self.emit("Sub", [total, low])

    def convolution_runtime_weights(self, x, incoming, low, high, extension, kernel, dimensions, dtype,
                                    strides, dilations, group):
        high = self.emit("Add", [high, self.emit("Mul", [extension, self.axes(strides)])])
        pads = self.emit("Concat", [self.axes([0, 0]), low, self.axes([1, 0]), high], axis=0)
        x = self.emit("Pad", [x, pads])
        permutation = [1, 0, *range(2, dimensions + 2)]
        if group == 1:
            x = self.emit("Transpose", [x], perm=permutation)
        else:
            shape = self.runtime_shape(x)
            batch = self.convolution_shape_slice(shape, 0, 1)
            channels = self.convolution_shape_slice(shape, 1, 2)
            spatial = self.convolution_shape_slice(shape, 2, dimensions + 2)
            groups = self.axes([group])
            per_group = self.emit("Div", [channels, groups])
            grouped = self.emit("Concat", [batch, groups, per_group, spatial], axis=0)
            x = self.emit("Reshape", [x, grouped])
            x = self.emit("Transpose", [x], perm=[2, 1, 0, *range(3, dimensions + 3)])
            grouped_batch = self.emit("Mul", [batch, groups])
            folded = self.emit("Concat", [per_group, grouped_batch, spatial], axis=0)
            x = self.emit("Reshape", [x, folded])
        filters = self.emit("Transpose", [incoming], perm=permutation)
        value = self.emit("Conv", [x, filters], strides=dilations, dilations=strides, group=group)
        self.declare_generated_tensor(value, dtype, (None,) * (dimensions + 2))
        value = self.emit("Transpose", [value], perm=permutation)
        return self.emit("Slice", [value, self.axes([0] * dimensions), kernel,
                                   self.axes(range(2, dimensions + 2))])

    def reverse_runtime_convolution(self, node, incoming, evaluated, differentiable, data, weights, output):
        x, w = node.input[:2]
        bias = node.input[2] if len(node.input) == 3 else ""
        attrs = view_attributes(node)

        def partial_shape(tensor):
            return tuple(value if isinstance(value, int) else None for value in tensor.shape)

        validate_convolution_geometry(partial_shape(data), partial_shape(weights), partial_shape(output),
                                      partial_shape(self.value_type(bias)) if bias else None, attrs, self.source)
        dimensions = len(data.shape) - 2
        strides = attrs.get("strides", [1] * dimensions)
        dilations = attrs.get("dilations", [1] * dimensions)
        group = attrs.get("group", 1)
        xv, wv = evaluated.get(x, x), evaluated.get(w, w)
        contributions = []
        if x in differentiable or w in differentiable:
            shape = self.runtime_shape(xv)
            spatial = self.convolution_shape_slice(shape, 2, dimensions + 2)
            kernel = self.convolution_shape_slice(self.runtime_shape(wv), 2, dimensions + 2)
            output_sizes = self.convolution_shape_slice(self.runtime_shape(incoming), 2, dimensions + 2)
            low, high = self.convolution_runtime_pads(spatial, kernel, output_sizes, dimensions, attrs, strides, dilations)
            empty_axes = self.emit("Equal", [output_sizes, self.axes([0] * dimensions)])
            extension = self.emit("Cast", [empty_axes], to=TensorProto.INT64)
            # Pad one zero batch and only the spatial dimensions that would be empty.
            padding = self.emit("Concat", [self.axes([0] * (dimensions + 2) + [1, 0]), extension], axis=0)
            padded = self.emit("Pad", [incoming, padding])
            zero_integer = self.literal(TensorProto.INT64, [0], ())
            empty = self.emit("Equal", [self.emit("Size", [incoming]), zero_integer])
            zero = self.literal(data.dtype, [0], ())
            if x in differentiable:
                wv = self.emit("Where", [empty, zero, wv])
                value = self.emit("ConvTranspose", [padded, wv], strides=strides, dilations=dilations,
                                  output_padding=[stride - 1 for stride in strides], group=group)
                self.declare_generated_tensor(value, data.dtype, (None,) * (dimensions + 2))
                starts = self.emit("Concat", [self.axes([0, 0]), low], axis=0)
                ends = self.emit("Add", [starts, shape])
                value = self.emit("Slice", [value, starts, ends, self.axes(range(dimensions + 2))])
                contributions.append((x, value))
            if w in differentiable:
                xv = self.emit("Where", [empty, zero, xv])
                value = self.convolution_runtime_weights(xv, padded, low, high, extension, kernel, dimensions, data.dtype,
                                                         strides, dilations, group)
                contributions.append((w, value))
        if bias in differentiable:
            contributions.append((bias, self.sum_adjoint(incoming, [0, *range(2, dimensions + 2)], 0)))
        return contributions

    def reverse_convolution(self, node, incoming, evaluated, differentiable, output):
        x, w = node.input[:2]
        data, weights = self.value_type(x), self.value_type(w)
        dimensions = len(data.shape) - 2
        attrs = view_attributes(node)
        bias = node.input[2] if len(node.input) == 3 else ""
        extents = (*data.shape, *weights.shape, *output.shape,
                   *(self.value_type(bias).shape if bias else ()))
        if any(not isinstance(size, int) for size in extents):
            return self.reverse_runtime_convolution(node, incoming, evaluated, differentiable,
                                                    data, weights, output)
        validate_convolution_geometry(data.shape, weights.shape, output.shape,
                                      self.value_type(bias).shape if bias else None, attrs, self.source)
        if 0 in output.shape:
            return [(name, self.zeros_or_ones(self.value_type(name), 0))
                    for name in node.input if name in differentiable]
        strides = attrs.get("strides", [1] * dimensions)
        dilations = attrs.get("dilations", [1] * dimensions)
        group = attrs.get("group", 1)
        mode = attrs.get("auto_pad", b"NOTSET")
        span = tuple((size - 1) * dilation + 1 for size, dilation in zip(weights.shape[2:], dilations, strict=True))
        reach = tuple((out - 1) * stride + extent
                      for out, stride, extent in zip(output.shape[2:], strides, span, strict=True))
        pads = attrs.get("pads", [0] * (2 * dimensions))
        if mode in (b"SAME_UPPER", b"SAME_LOWER"):
            necessary = [max(0, end - size) for end, size in zip(reach, data.shape[2:], strict=True)]
            low = [(pad + (mode == b"SAME_LOWER")) // 2 for pad in necessary]
            pads = low + [pad - start for pad, start in zip(necessary, low, strict=True)]
        contributions = []
        if x in differentiable:
            padding = [size - end + lo + hi for size, end, lo, hi in
                       zip(data.shape[2:], reach, pads[:dimensions], pads[dimensions:], strict=True)]
            self.require(all(0 <= extra < stride for extra, stride in zip(padding, strides, strict=True)),
                         "Gradient could not recover the stride remainder of Conv.")
            contribution = self.emit("ConvTranspose", [incoming, evaluated.get(w, w)], strides=strides,
                                     dilations=dilations, pads=pads, output_padding=padding, group=group)
            contributions.append((x, contribution))
        if w in differentiable:
            contribution = self.convolution_weights_adjoint(evaluated.get(x, x), incoming, data, weights, output,
                                                            pads, strides, dilations, group)
            contributions.append((w, contribution))
        if bias in differentiable:
            axes = [0, *range(2, len(output.shape))]
            if self.opset < 13:
                value = self.emit("ReduceSum", [incoming], axes=axes, keepdims=0)
            else:
                value = self.emit("ReduceSum", [incoming, self.axes(axes)], keepdims=0)
            contributions.append((bias, value))
        return contributions

    def reverse_activation(self, node, incoming, operand, primal, target):
        op = node.op_type
        if op == "Relu":
            zero = self.literal(target.dtype, [0], ())
            positive = self.emit("Greater", [operand, zero])
            return self.emit("Where", [positive, incoming, zero])
        if op == "Abs":
            return self.emit("Mul", [incoming, self.emit("Sign", [operand])])
        if op == "Sin":
            return self.emit("Mul", [incoming, self.emit("Cos", [operand])])
        if op == "Cos":
            return self.emit("Neg", [self.emit("Mul", [incoming, self.emit("Sin", [operand])])])
        if op == "Softplus":
            return self.emit("Mul", [incoming, self.emit("Sigmoid", [operand])])
        if op == "Reciprocal":
            square = self.emit("Mul", [primal, primal])
            return self.emit("Neg", [self.emit("Mul", [incoming, square])])
        if op == "Sqrt":
            doubled = self.emit("Add", [primal, primal])
            return self.emit("Div", [incoming, doubled])
        if op in ("Sigmoid", "Tanh"):
            one = self.literal(target.dtype, [1], ())
            term = primal if op == "Sigmoid" else self.emit("Mul", [primal, primal])
            difference = self.emit("Sub", [one, term])
            factor = self.emit("Mul", [primal, difference]) if op == "Sigmoid" else difference
            return self.emit("Mul", [incoming, factor])
        # Up to opset 12 these two schemas normalize a 2D view formed
        # by flattening from the axis. Modern schemas normalize one axis.
        rank = len(target.shape)
        axis = view_attributes(node).get("axis", 1 if self.opset < 13 else -1)
        self.require(-rank <= axis < rank, f"Gradient found an invalid axis for {op}.")
        axis %= rank
        axes = list(range(axis, rank)) if self.opset < 13 else [axis]
        if op == "Softmax":
            weighted = self.emit("Mul", [incoming, primal])
            total = self.sum_adjoint(weighted, axes, 1)
            return self.emit("Mul", [primal, self.emit("Sub", [incoming, total])])
        total = self.sum_adjoint(incoming, axes, 1)
        probabilities = self.emit("Exp", [primal])
        return self.emit("Sub", [incoming, self.emit("Mul", [probabilities, total])])

    def mean_adjoint(self, incoming, target, reference, dimensions):
        sizes = tuple(target.shape[index] for index in sorted(dimensions))
        work_dtype = TensorProto.FLOAT if target.dtype == TensorProto.FLOAT16 else target.dtype
        if all(isinstance(size, int) for size in sizes):
            count = self.literal(work_dtype, [float(math.prod(sizes))], ())
        else:
            reduced_shape = self.emit("Gather", [self.runtime_shape(reference), self.axes(sorted(dimensions))], axis=0)
            reduced_count = self.emit("ReduceProd", [reduced_shape], keepdims=0)
            count = self.emit("Cast", [reduced_count], to=work_dtype)
        one = self.literal(work_dtype, [1], ())
        reciprocal = self.emit("Div", [one, count])
        if work_dtype == target.dtype:
            return self.emit("Mul", [incoming, reciprocal])
        wide_incoming = self.emit("Cast", [incoming], to=work_dtype)
        scaled = self.emit("Mul", [wide_incoming, reciprocal])
        return self.emit("Cast", [scaled], to=target.dtype)

    def reverse_power_base(self, operand, primal, exponent, exponent_type, target):
        # Form p-1 in the exponent type so that large integer parity is not
        # lost by first converting the exponent to the floating-point base.
        integer = exponent_type not in (*GRADIENT_FLOATS, TensorProto.BFLOAT16)
        if integer and exponent_type != TensorProto.UINT64:
            exponent_type = TensorProto.INT64
            exponent = self.emit("Cast", [exponent], to=exponent_type)
        zero = self.literal(exponent_type, [0], ())
        one = self.literal(exponent_type, [1], ())
        zero_exponent = self.emit("Equal", [exponent, zero])
        safe = self.emit("Where", [zero_exponent, one, exponent])
        minimum = None
        if exponent_type == TensorProto.INT64:
            minimum = self.emit("Equal", [exponent, self.literal(exponent_type, [-(1 << 63)], ())])
            safe = self.emit("Where", [minimum, one, safe])
        shifted = self.emit("Sub", [safe, one])
        power = self.emit("Pow", [operand, shifted])
        if minimum is not None:
            unit = self.literal(target.dtype, [1], ())
            divisor = self.emit("Where", [minimum, operand, unit])
            power = self.emit("Where", [minimum, self.emit("Div", [primal, divisor]), power])
        scale = exponent if exponent_type == target.dtype else self.emit("Cast", [exponent], to=target.dtype)
        slope = self.emit("Mul", [scale, power])
        return self.emit("Where", [zero_exponent, self.literal(target.dtype, [0], ()), slope])

    def reverse_power(self, node, incoming, evaluated, differentiable, source):
        self.require(self.opset >= 11, "Gradient needs opset 11 for the numeric zero-exponent branch of Pow.")
        a, b = node.input
        av, bv = evaluated.get(a, a), evaluated.get(b, b)
        base, exponent = self.value_type(a), self.value_type(b)
        primal = evaluated[node.output[0]]
        result = []
        if a in differentiable:
            slope = self.reverse_power_base(av, primal, bv, exponent.dtype, base)
            gradient = self.emit("Mul", [incoming, slope])
            result.append((a, self.unbroadcast(gradient, source.shape, base, av)))
        if b in differentiable:
            zero = self.literal(base.dtype, [0], ())
            one = self.literal(base.dtype, [1], ())
            zero_base = self.emit("Equal", [av, zero])
            positive_exponent = self.emit("Greater", [bv, zero])
            positive_power_at_zero = self.emit("And", [zero_base, positive_exponent])
            log_operand = self.emit("Where", [positive_power_at_zero, one, av])
            slope = self.emit("Mul", [primal, self.emit("Log", [log_operand])])
            gradient = self.emit("Mul", [incoming, slope])
            result.append((b, self.unbroadcast(gradient, source.shape, exponent, bv)))
        return tuple(result)


    def reverse(self, node, incoming, evaluated, differentiable):
        op = node.op_type
        if op == "Constant":
            return ()
        inputs = list(node.input)
        a = inputs[0]
        av = evaluated.get(a, a)
        source = self.value_type(node.output[0])
        target = self.value_type(a)
        if op in GRADIENT_ACTIVATIONS:
            return ((a, self.reverse_activation(node, incoming, av, evaluated[node.output[0]], target)),)
        if op == "Conv":
            return self.reverse_convolution(node, incoming, evaluated, differentiable, source)
        if op in ("Gemm", "MatMul"):
            return self.reverse_matrix_product(node, incoming, evaluated, differentiable, source)
        if op == "Transpose":
            permutation = view_attributes(node).get("perm", list(reversed(range(len(target.shape)))))
            inverse = [permutation.index(axis) for axis in range(len(permutation))]
            return ((a, self.emit("Transpose", [incoming], perm=inverse)),)
        if op == "Pow":
            return self.reverse_power(node, incoming, evaluated, differentiable, source)
        if op in ("ReduceSum", "ReduceMean"):
            dims, keep = self.reduce_axes(node, len(target.shape))
            if op == "ReduceMean" and dims:
                incoming = self.mean_adjoint(incoming, target, av, dims)
            if not all(isinstance(size, int) for size in target.shape):
                return ((a, self.reverse_sum_symbolic(node, incoming, target, av)),)
            if dims and not keep:
                shape = tuple(1 if index in dims else size for index, size in enumerate(target.shape))
                incoming = self.reshape_adjoint(incoming, GradientTensor(target.dtype, shape))
            return ((a, self.expand(incoming, target.shape) if dims else incoming),)
        if op == "Expand":
            return ((a, self.unbroadcast(incoming, source.shape, target, av)),)
        if op == "Reshape":
            if not all(isinstance(size, int) for size in target.shape):
                self.require(self.opset >= 14, "Gradient needs opset 14 for symbolic Reshape with empty dimensions.")
                return ((a, self.emit("Reshape", [incoming, self.runtime_shape(av)], allowzero=1)),)
            return ((a, self.reshape_adjoint(incoming, target)),)
        if op == "Identity":
            return ((a, incoming),)
        if op == "Neg":
            return ((a, self.emit("Neg", [incoming])),)
        if op == "Exp":
            return ((a, self.emit("Mul", [incoming, evaluated[node.output[0]]])),)
        if op == "Log":
            return ((a, self.emit("Div", [incoming, av])),)
        b = inputs[1]
        bv = evaluated.get(b, b)
        ga, gb = incoming, incoming
        if op == "Sub":
            gb = self.emit("Neg", [incoming])
        if op == "Mul":
            ga, gb = self.emit("Mul", [incoming, bv]), self.emit("Mul", [incoming, av])
        if op == "Div":
            ga = self.emit("Div", [incoming, bv])
            gb = self.emit("Neg", [self.emit("Div", [self.emit("Mul", [ga, av]), bv])])
        return ((a, self.unbroadcast(ga, source.shape, target, av)),
                (b, self.unbroadcast(gb, source.shape, self.value_type(b), bv)))

    def propagate_gradient(self, selected, evaluated, differentiable, seed):
        self.adjoints.clear()
        if self.y in differentiable:
            self.adjoints[self.y] = seed()
        for node in reversed(selected):
            result, = node.output
            if result not in self.adjoints:
                continue
            self.require(node.op_type in GRADIENT_PRIMITIVES,
                         f"Gradient has no derivative rule for ai.onnx::{node.op_type}.")
            for value, contribution in self.reverse(node, self.adjoints[result], evaluated, differentiable):
                if value in differentiable:
                    self.add_adjoint(value, contribution)

    def zero_jacobian(self, symbol, evaluated, trailing=()):
        target = self.value_type(symbol)
        shape = (*target.shape, *trailing)
        if all(isinstance(size, int) for size in shape):
            return self.zeros_or_ones(GradientTensor(target.dtype, shape), 0)
        sizes = self.runtime_shape(evaluated[symbol])
        if trailing:
            sizes = self.emit("Concat", [sizes, self.axes(trailing)], axis=0)
        return self.emit("Expand", [self.literal(target.dtype, [0], ()), sizes])

    def jacobian_concat(self, values, axis):
        while len(values) > 1:
            chunks = [values[start:start + MAX_TENSOR_NODE_ARITY]
                      for start in range(0, len(values), MAX_TENSOR_NODE_ARITY)]
            values = [self.emit("Concat", chunk, axis=axis) if len(chunk) > 1 else chunk[0] for chunk in chunks]
        return values[0]

    def stack_jacobian(self, columns):
        # The input indices precede the target indices. The last target
        # index runs fastest in the one-hot seeds and in the result.
        for len_suffix, extent in enumerate(reversed(self.loss.shape)):
            columns = [self.jacobian_concat(
                [self.matrix_rank_axis("Unsqueeze", name, [-len_suffix - 1]) for name in columns[start:start + extent]],
                -len_suffix - 1) for start in range(0, len(columns), extent)]
        return columns[0]

    def check_jacobian_outputs(self, active):
        for symbol, output in active.items():
            derivative_shape = (*self.value_type(symbol).shape, *self.loss.shape)
            if output in self.types:
                declared = self.types[output]
                self.require(declared.dtype == self.loss.dtype and len(declared.shape) == len(derivative_shape) and
                             all(not isinstance(expected, int) or not isinstance(given, int) or expected == given
                                 for given, expected in zip(declared.shape, derivative_shape)),
                             f"Gradient output {output!r} must have input axes followed by target axes.")

    def lower_jacobian(self, selected, evaluated, differentiable):
        active = {symbol: output for symbol, output in self.outputs.items() if output}
        cells = math.prod(self.loss.shape)
        self.require(cells <= self.node_limit - len(self.prior),
                     "Tensor Gradient target exceeds the projected diagram budget.")
        self.check_jacobian_outputs(active)
        if not cells or self.y not in differentiable:
            for symbol, output in active.items():
                value = self.zero_jacobian(symbol, evaluated, self.loss.shape)
                self.emit("Identity", [value], output)
            return
        columns = {symbol: [] for symbol in active}
        zero_columns = {}
        for index in range(cells):
            one_hot = [0] * cells
            one_hot[index] = 1
            self.propagate_gradient(selected, evaluated, differentiable,
                                    lambda: self.literal(self.loss.dtype, one_hot, self.loss.shape))
            for symbol, pieces in columns.items():
                gradient = self.adjoints.get(symbol)
                if gradient is None:
                    if symbol not in zero_columns:
                        zero_columns[symbol] = self.zero_jacobian(symbol, evaluated)
                    gradient = zero_columns[symbol]
                pieces.append(gradient)
        for symbol, output in active.items():
            self.emit("Identity", [self.stack_jacobian(columns[symbol])], output)

    def runtime_jacobian_body(self, selected, evaluated, differentiable, index, condition, count, sizes,
                              zero_one, sequence_parameters, indexed):
        parent_nodes = self.generated
        parent_constants = self.constants
        parent_shapes = self.runtime_shapes
        parent_budget = self.node_limit
        first_declaration = len(self.model.graph.value_info)
        self.generated = []
        self.constants = dict(self.constants)
        self.runtime_shapes = dict(self.runtime_shapes)
        self.node_limit -= len(parent_nodes)
        used_budget = 0
        try:
            def seed():
                vector = self.matrix_rank_axis("Unsqueeze", index, [0])
                selected_component = self.emit("OneHot", [vector, count, zero_one])
                self.declare_generated_tensor(selected_component, TensorProto.INT64, (1, None))
                selected_component = self.emit("Cast", [selected_component], to=self.loss.dtype)
                return self.emit("Reshape", [selected_component, sizes], allowzero=1)

            self.propagate_gradient(selected, evaluated, differentiable, seed)
            continuation = self.emit("Identity", [condition])
            inputs = [helper.make_tensor_value_info(index, TensorProto.INT64, ()),
                      helper.make_tensor_value_info(condition, TensorProto.BOOL, ())]
            outputs = [helper.make_tensor_value_info(continuation, TensorProto.BOOL, ())]
            for symbol in (*sequence_parameters, *indexed):
                spec = self.value_type(symbol)
                gradient = self.adjoints.get(symbol)
                if gradient is None:
                    gradient = self.zero_jacobian(symbol, evaluated)
                if symbol in sequence_parameters:
                    prior = sequence_parameters[symbol]
                    result = self.emit("SequenceInsert", [prior, gradient])
                    inputs.append(helper.make_tensor_sequence_value_info(prior, spec.dtype, spec.shape))
                    outputs.append(helper.make_tensor_sequence_value_info(result, spec.dtype, spec.shape))
                else:
                    result = self.emit("Identity", [gradient])
                    outputs.append(helper.make_tensor_value_info(result, spec.dtype, spec.shape))
            body = helper.make_graph(self.generated, "gradient_target_components", inputs, outputs,
                                     value_info=self.model.graph.value_info[first_declaration:])
            used_budget = len(body.node)
            return body
        finally:
            self.generated = parent_nodes
            self.constants = parent_constants
            self.runtime_shapes = parent_shapes
            self.node_limit = parent_budget - used_budget
            del self.model.graph.value_info[first_declaration:]

    def lower_runtime_jacobian(self, selected, evaluated, differentiable):
        self.require(self.opset >= 14, "A runtime-shaped Gradient target needs Reshape with allowzero (opset 14).")
        active = {symbol: output for symbol, output in self.outputs.items() if output}
        self.require(all(len(self.value_type(symbol).shape) + len(self.loss.shape) <= 16 for symbol in active),
                     "A Gradient result has at most 16 axes.")
        self.check_jacobian_outputs(active)
        target = evaluated.get(self.y, self.y)
        sizes = self.runtime_shape(target)
        count = self.emit("Size", [target])
        zero_one = self.axes([0, 1])
        continue_loop = self.literal(TensorProto.BOOL, [True], ())
        index, condition = self.name(), self.name()
        sequence_parameters = {}
        initial = []
        indexed = []
        for symbol in active:
            spec = self.value_type(symbol)
            if all(isinstance(size, int) for size in spec.shape):
                indexed.append(symbol)
            else:
                sequence_parameters[symbol] = self.name()
                # Starting with one array preserves the element shape even when
                # the target has no cells and the loop never runs.
                dummy = self.zero_jacobian(symbol, evaluated)
                state = self.emit("SequenceConstruct", [dummy])
                self.model.graph.value_info.append(helper.make_tensor_sequence_value_info(state, spec.dtype, spec.shape))
                initial.append(state)
        body = self.runtime_jacobian_body(selected, evaluated, differentiable, index, condition, count, sizes,
                                          zero_one, sequence_parameters, indexed)
        buffers = [self.name() for _ in active]
        self.require(len(self.prior) + len(self.generated) < self.node_limit,
                     "Expanded gradient exceeds the projected diagram budget.")
        tag = self.source + "/derivative/" + str(len(self.generated))
        self.generated.append(helper.make_node("Loop", [count, continue_loop, *initial], buffers, name=tag, body=body))
        for symbol, buffer in zip((*sequence_parameters, *indexed), buffers, strict=True):
            spec = self.value_type(symbol)
            if symbol in sequence_parameters:
                self.model.graph.value_info.append(helper.make_tensor_sequence_value_info(buffer, spec.dtype, spec.shape))
                buffer = self.emit("ConcatFromSequence", [buffer], axis=len(spec.shape), new_axis=1)
                self.declare_generated_tensor(buffer, spec.dtype, (*spec.shape, None))
                buffer = self.emit("Slice", [buffer, self.axes([1]), self.axes([2**63 - 1]), self.axes([len(spec.shape)])])
                dimensions = self.runtime_shape(evaluated[symbol])
            else:
                self.declare_generated_tensor(buffer, spec.dtype, (None, *spec.shape))
                if spec.shape:
                    buffer = self.emit("Transpose", [buffer], perm=[*range(1, len(spec.shape) + 1), 0])
                dimensions = self.axes(spec.shape) if spec.shape else None
            shape = self.emit("Concat", [dimensions, sizes], axis=0) if dimensions else sizes
            self.emit("Reshape", [buffer, shape], active[symbol], allowzero=1)

    def lower(self):
        selected = tuple(self.slice())
        evaluated = self.forward(selected)
        differentiable = {symbol for symbol, output in self.outputs.items() if output}
        for node in selected:
            if differentiable.intersection(node.input):
                differentiable.update(node.output)
        if any(not isinstance(size, int) for size in self.loss.shape):
            self.lower_runtime_jacobian(selected, evaluated, differentiable)
        elif self.loss.shape:
            self.lower_jacobian(selected, evaluated, differentiable)
        else:
            self.propagate_gradient(selected, evaluated, differentiable,
                                    lambda: self.literal(self.loss.dtype, [1], ()))
            for symbol, output in self.outputs.items():
                if output:
                    gradient = self.adjoints.get(symbol)
                    if gradient is None:
                        gradient = self.zero_jacobian(symbol, evaluated)
                    self.emit("Identity", [gradient], output)
        return self.generated


def require_gradient_tensor_data(model):
    tensors = list(model.graph.initializer)
    for node in model.graph.node:
        tensors.extend(attr.t for attr in node.attribute if attr.type == onnx.AttributeProto.TENSOR)
    if any(tensor.external_data or tensor.data_location == TensorProto.EXTERNAL for tensor in tensors):
        raise GradientProjectionError("/graph", "Gradient projection requires tensor data embedded in the model.")


def expand_gradients(model, node_limit):
    """Keep primal nodes, replace each Gradient, and record its generated diagram provenance."""
    versions = {item.domain: item.version for item in model.opset_import}
    if versions.get(TRAINING_DOMAIN) != 1 or versions.get("", 0) < 11:
        raise GradientProjectionError("/opset_import", "Gradient needs training opset 1 and ai.onnx opset 11 or later.")
    if len(model.graph.node) > node_limit:
        raise GradientProjectionError("/graph", "Gradient source exceeds the diagram node budget.")
    require_gradient_tensor_data(model)
    flattened = copy.deepcopy(model)
    original = list(flattened.graph.node)
    names = {name for node in original for name in (*node.input, *node.output)}
    names.update(value.name for value in (*flattened.graph.input, *flattened.graph.output,
                                          *flattened.graph.value_info, *flattened.graph.initializer))
    prior, origins = [], {}
    for index, node in enumerate(original):
        path = f"/graph/node/{index}"
        if node.domain == TRAINING_DOMAIN and node.op_type == "Gradient":
            del flattened.graph.node[:]
            flattened.graph.node.extend(prior)
            expanded = GradientDerivative(flattened, prior, node, path, names, node_limit).lower()
            origins.update((len(prior) + pos, (path, pos)) for pos in range(len(expanded)))
        else:
            expanded = [node]
            origins[len(prior)] = (path, None)
        if len(prior) + len(expanded) > node_limit:
            raise GradientProjectionError(path, "Expanded gradient exceeds the projected diagram budget.")
        prior.extend(expanded)
    del flattened.graph.node[:]
    flattened.graph.node.extend(prior)
    return flattened, origins


@dataclass(frozen=True)
class GradientImport:
    original: onnx.ModelProto
    flat: onnx.ModelProto
    origins: dict[int, tuple[str, int | None]]
    runtime_extents: frozenset[str]
    regional: ConditionalImport | None = None


def _gradient_projection(model, resource_base):
    require(len(model.graph.node) <= MAX_NODES and not any(
        not node.domain and node.op_type in STRUCTURES for node in model.graph.node),
        "gradient_profile", "/graph", "The Gradient profile currently starts from a flat graph.")
    try:
        require_gradient_tensor_data(model)
    except GradientProjectionError as error:
        raise ImportRefusal("gradient_profile", error.path, str(error)) from error
    try:
        checker.check_model(model)
    except (ValueError, checker.ValidationError) as error:
        raise ImportRefusal("checker", "/graph", str(error)) from error
    try:
        expanded, origins = expand_gradients(model, MAX_PROJECTED_NODES)
    except GradientProjectionError as error:
        raise ImportRefusal("gradient_profile", error.path, str(error)) from error
    except (ValueError, shape_inference.InferenceError) as error:
        raise ImportRefusal("gradient_profile", "/graph", str(error)) from error
    try:
        varying = {name for name, spec in describe_tensors(expanded).items()
                   if any(not isinstance(size, int) for size in spec.shape)}
    except (ValueError, shape_inference.InferenceError) as error:
        raise ImportRefusal("gradient_profile", "/graph", str(error)) from error
    for node in expanded.graph.node:
        if varying.intersection(node.input):
            varying.update(filter(None, node.output))
    runtime_extents = frozenset(varying)
    if any(not node.domain and node.op_type == "Loop" for node in expanded.graph.node):
        projected = _conditional_projection(expanded, resource_base, gradient_extents=runtime_extents)
        return GradientImport(model, projected.flat, origins, runtime_extents, projected)
    flat = _load_flat_model(expanded, resource_base, conditional_values=runtime_extents,
                            variable_broadcast_values=runtime_extents, projected=True,
                            gradient_runtime_extents=runtime_extents)
    return GradientImport(model, flat, origins, runtime_extents)


def _legacy_pytorch_add_upgrade(model, diagnostic):
    if (diagnostic["code"] != "onnx_import.broadcast_unavailable"
            or diagnostic["source"] != "/graph/node/0"
            or (model.producer_name, model.producer_version) != ("pytorch", "0.3")
            or [(item.domain, item.version) for item in model.opset_import] != [("", 6)]
            or model.functions or model.training_info or len(model.graph.node) != 1):
        return None

    node = model.graph.node[0]
    if node.domain or node.op_type != "Add":
        return None
    attrs = view_attributes(node)
    if attrs.get("broadcast") != 1:
        return None
    declarations = _shape_declarations(model.graph)
    if len(node.input) != 2 or any(name not in declarations for name in node.input):
        return None
    left, right = (_known_tensor_dimensions(declarations[name]) for name in node.input)
    if left is None or right is None or None in (*left, *right):
        return None
    trailing = len(left) - len(right)
    axis = attrs.get("axis", trailing)
    if not 0 <= axis <= trailing:
        return None
    target = left[axis:axis + len(right)]
    if not all(source == extent or source == 1 for source, extent in zip(right, target, strict=True)):
        return None

    # This producer used singleton expansion before the Add-7 schema defined
    # it. The converter materializes the axis alignment on an in-memory copy.
    return onnx.version_converter.convert_version(model, 7)


def _retired_index_and_resize_replacement(node, version):
    if not node.domain and version is not None:
        if node.op_type == "Scatter" and version >= 11:
            return "ScatterElements"
        if node.op_type == "Upsample" and version >= 10:
            return "Resize"
    return None


def _retired_index_and_resize_verifier(model, version):
    # Validate retired nodes with their ONNX successors without changing the model opset.
    if version is None or version < 10:
        return model, None
    nodes = (node for region in _graph_regions(model.graph) for node in region.node)
    if not any(_retired_index_and_resize_replacement(node, version) for node in nodes):
        return model, None
    verified = copy.deepcopy(model)
    regions = tuple(_graph_regions(verified.graph))
    roi = None
    if 11 <= version <= 12 and any(not n.domain and n.op_type == "Upsample" for region in regions for n in region.node):
        names = {value.name for region in regions for field in ("input", "output", "initializer", "value_info")
                 for value in getattr(region, field)}
        names.update(name for region in regions for node in region.node for name in (*node.input, *node.output))
        names.update(init.values.name for region in regions for init in region.sparse_initializer)
        roi = "frog.validation.upsample.roi"
        suffix = 0
        while roi in names:
            suffix += 1
            roi = f"frog.validation.upsample.roi.{suffix}"
        # Resize-11 requires an ROI slot. An empty tensor is ignored in asymmetric mode.
        verified.graph.initializer.append(helper.make_tensor(roi, TensorProto.FLOAT, [0], []))
    for region in regions:
        for i, node in enumerate(region.node):
            replacement = _retired_index_and_resize_replacement(node, version)
            if not replacement:
                continue
            schema = onnx.defs.get_schema(node.op_type, version)
            where = f"/graph/node/{i}"
            if replacement == "Resize":
                window_geometry_ports(node, schema, where)
                if version >= 11:
                    node.input.insert(1, roi or "")
                    node.attribute.extend((helper.make_attribute("coordinate_transformation_mode", "asymmetric"),
                                           helper.make_attribute("nearest_mode", "floor")))
            else:
                normalization_ports(node, schema, where)
            node.op_type = replacement
    return verified, roi


def _check_with_retired_ml(model, *, full_check=False):
    opsets = {item.domain: item.version for item in model.opset_import}

    def retired(node):
        return node.domain == ML_DOMAIN and node.op_type in ("TreeEnsembleClassifier", "TreeEnsembleRegressor")

    if opsets.get(ML_DOMAIN) != 5 or not any(retired(node) for region in _graph_regions(model.graph) for node in region.node):
        checker.check_model(model, full_check=full_check)
        return
    # The v5 deprecation preserves the v3 ports and attributes. Check those
    # nodes individually at v3 while the surrounding graph keeps its own opsets.
    context = checker.C.CheckerContext()
    context.ir_version = model.ir_version
    context.opset_imports = {**opsets, ML_DOMAIN: 3}
    verified = copy.deepcopy(model)
    validation_domain = "frog.validation.retired-ml"
    while validation_domain in opsets:
        validation_domain += ".internal"
    verified.opset_import.append(helper.make_opsetid(validation_domain, 1))
    for region in _graph_regions(verified.graph):
        for node in region.node:
            if retired(node):
                checker.check_node(node, context)
                node.domain = validation_domain
    checker.check_model(verified)
    # The flat importer performs strict shape inference on the actual model
    # immediately afterwards, with the original ML operation and schema intact.


def decode_model(data):
    require(len(data) <= compact.PROTO_LIMIT, "protobuf_limit", "/",
            f"Model protobuf has {len(data)} bytes, limit {compact.PROTO_LIMIT}. Use external weights.")
    available = compact.memory_limit()
    require(4*len(data) <= available, "memory", "/",
            f"Model preparation needs up to {4*len(data)} bytes, memory budget {available}.")
    try:
        if isinstance(data, mmap.mmap):
            # The ONNX string helper accepts only bytes. Use its protobuf
            # decoder directly so the source can stay file-backed.
            with memoryview(data) as view:
                return onnx.ModelProto.FromString(view)
        return onnx.load_model_from_string(data)
    except (ValueError, DecodeError, OverflowError) as error:
        raise ImportRefusal("decode", "/", str(error)) from error


@dataclass
class NativeTensorGraph:
    model: object
    shapes: dict
    resources: dict


NATIVE_RESOURCE_PROFILE = "onnx.native.resources.v1"
# Only expose profiles with a typed Studio projection. The ONNX checker
# validates the original schema, including the optional input positions.
RESOURCE_OPERATIONS = frozenset("""
    Add And ArgMax Cast Concat Constant ConstantOfShape Conv ConvTranspose Div Equal
    Expand Gather GatherND Greater GreaterOrEqual Less MatMul MaxPool Mul
    NonMaxSuppression NonZero Range ReduceMax Reshape Resize ScatterND Shape
    Sigmoid Slice Softmax Split Squeeze Sub Transpose Unsqueeze Where Relu
""".split())


def mapping_attribute(a):
    # A tensor has no protobuf integer slot. Keep its type and shape in the
    # correspondence report, including the single fill element of ConstantOfShape.
    if a.type == onnx.AttributeProto.TENSOR:
        value = {"name": a.name, "type": TensorProto.DataType.Name(a.t.data_type),
                 "shape": list(a.t.dims)}
        if not a.t.external_data and math.prod(a.t.dims) == 1 and a.t.data_type in CAST_TYPES:
            cell = tensor_array(a.t).item()
            value["value"] = utf8_text(cell) if isinstance(cell, bytes) else cell
        return value
    if a.type == onnx.AttributeProto.STRINGS:
        v = [utf8_text(t) for t in a.strings]
    elif a.type == onnx.AttributeProto.STRING:
        v = utf8_text(a.s)
    elif a.type in (onnx.AttributeProto.INTS, onnx.AttributeProto.FLOATS):
        v = list(a.ints) if a.type == onnx.AttributeProto.INTS else list(a.floats)
    else:
        v = a.f if a.type == onnx.AttributeProto.FLOAT else a.i
    return {"name": a.name, "value": v}


def native_tensor_graph(raw):
    if (next((o.version for o in raw.opset_import if not o.domain),0) != 17 or
            any(n.domain or n.op_type not in RESOURCE_OPERATIONS for n in raw.graph.node) or
            any(t.external_data or t.data_location == TensorProto.EXTERNAL
                for t in compact.tensor_items(raw.graph))):
        return None
    # Inference here is for leaf type and rank, not for specializing data-dependent extents.
    # No external data or custom schemas can be opened by this step.
    model = shape_inference.infer_shapes(raw, strict_mode=True, check_type=True, data_prop=True)
    graph = model.graph
    shapes = {}
    types = model_types(model)
    leaves = {TensorProto.FLOAT,TensorProto.INT64,TensorProto.BOOL}
    for v in (*graph.input,*graph.output,*graph.value_info):
        dims = compact.dims(v)
        if dims is None or types[v.name] not in leaves:
            return None
        compact.logical_bytes(v.name,dims,types[v.name])
        shapes[v.name] = dims
    for v in graph.input:
        if None in shapes[v.name] or math.prod(shapes[v.name]) > 4294967295:
            return None
    for t in graph.initializer:
        if t.name in shapes and any(v.name==t.name for v in graph.input):
            return None
        if t.data_type not in leaves:
            return None
        shapes[t.name] = tuple(t.dims)
    for n in graph.node:
        if any(v and v not in shapes for v in (*n.input,*n.output)):
            return None
        attrs = {a.name:helper.get_attribute_value(a) for a in n.attribute}
        if n.op_type in ('Conv','ConvTranspose','MaxPool') and (
                len(shapes[n.input[0]])!=4 or types[n.input[0]]!=TensorProto.FLOAT or
                len(n.output)!=1 or attrs.get('auto_pad',b'NOTSET')!=b'NOTSET'):
            return None
        if n.op_type=='Resize' and (len(shapes[n.input[0]])!=4 or
                attrs.get('mode',b'nearest') not in (b'linear',b'nearest') or
                attrs.get('coordinate_transformation_mode',b'half_pixel') not in (b'half_pixel',b'asymmetric') or
                attrs.get('exclude_outside',0) or (len(n.input)>1 and n.input[1])):
            return None
        if n.op_type=='ScatterND' and attrs.get('reduction',b'none')!=b'none':
            return None
        if n.op_type=='GatherND' and attrs.get('batch_dims',0)!=0:
            return None
        if n.op_type in ('Concat','Split') and max(len(n.input),len(n.output))>MAX_TENSOR_NODE_ARITY:
            return None
    return NativeTensorGraph(model, shapes, {})


def tensor_resource(array, leaf, resources):
    # The array codec and its cumulative byte counter use unsigned 32-bit sizes.
    if array.size < 256 or leaf not in ("f32","i64"):
        return None
    require(array.nbytes <= 0xffffffff, "resource_budget", "/graph",
            "A single numeric constant exceeds the native resource envelope.")
    raw = array.astype(array.dtype.newbyteorder("<"), copy=False).tobytes(order="C")
    key = hashlib.sha256(raw).hexdigest()
    resources.setdefault(key,raw)
    return dict(encoding="numeric-resource-le-v1",count=array.size,decoded_bytes=len(raw),
                element_type=leaf,sha256=key)


def layout_tensor_graph(nodes, edges):
    # Place constants beside their first user instead of one distant column.
    # Literal and functional columns alternate. Shared values have one producer.
    from collections import defaultdict, deque
    table = {n['id']:n for n in nodes if n['kind']!='comment'}
    parents, children = defaultdict(list), defaultdict(list)
    for edge in edges:
        a,b = edge['from']['node'],edge['to']['node']
        parents[b].append(a)
        children[a].append(b)
    degree = {i:len(parents[i]) for i in table}
    queue = deque(i for i in table if not degree[i])
    level, order = {}, []
    while queue:
        i = queue.popleft()
        order.append(i)
        level[i] = 1+max((level[p] for p in parents[i]),default=-1)
        for t in children[i]:
            degree[t]-=1
            if not degree[t]:
                queue.append(t)
    require(len(order)==len(table),"cycle","/graph","Cyclic native projection.")
    # Schedule auxiliary calculations (shape, mask indices, etc.) as late
    # as their first consumer allows. Otherwise every unrelated ConstantOfShape
    # lands in the first few columns, burying the input and the first layers.
    for i in reversed(order):
        if children[i]:
            level[i] = min(level[t] for t in children[i])-1
    original = {key:index for index,key in enumerate(table)}
    def row_priority(key):
        if parents[key] or table[key]["kind"]=="widget_value":
            return (0,original[key])
        return (1,min((original[t] for t in children[key]),default=len(table)),original[key])
    columns = defaultdict(list)
    for i in order:
        columns[level[i]].append(i)
    for k in sorted(columns):
        cursor = 100
        for i in sorted(columns[k],key=row_priority):
            node = table[i]
            box = node['layout']
            box.update(x=150+k*366,y=cursor)
            if node.get("array_constant"):
                node['label'] = node['label'] if len(node['label'])<=22 else '…'+node['label'][-20:]
                array = node["array_constant"]
                if isinstance(array.get("values"),dict) and array["values"].get("encoding")=="numeric-resource-le-v1":
                    array["cell_size"]["width"]=142
                    node["constant_array_cell_bounds_automatic"]=False
                    box["width"]=226
            cursor += max(138, int(box['height'])+85, 24*len(parents[i])+68)
    for n in nodes:
        if n['kind']=='comment' and n['id'].removesuffix('-note') in table:
            at = table[n['id'].removesuffix('-note')]['layout']
            n['layout'].update(x=at['x'],y=at['y']+54)


@dataclass
class CompactGraph:
    model: object
    identity: str


def prepare_model(raw, digest, base, transformations):
    try:
        large = compact.inspect_sizes(raw.graph,base)
        # A large inferred feature map can still be valid for the standard
        # projector. Do not divert older opsets just for intermediate shapes.
        if not large or (len(raw.graph.node)<=MAX_NODES and
                         all(not t.external_data and t.data_location!=TensorProto.EXTERNAL and
                             math.prod(t.dims)<=compact.PREVIEW for t in compact.tensor_items(raw.graph)) and
                         all(compact.dims(v) is not None and None not in compact.dims(v)
                             and math.prod(compact.dims(v))<=compact.PREVIEW
                             for v in (*raw.graph.input,*raw.graph.output) if v.type.HasField("tensor_type"))):
            try:
                return project_model(raw,base,transformations=transformations)
            except ImportRefusal as problem:
                # Shape inference can reveal a large intermediate or dynamic
                # boundary that had no explicit value_info in the protobuf.
                if problem.diagnostic["code"] != "onnx_import.shape_unavailable":
                    raise
                if not all(n.op_type in compact.OPS and not n.domain for n in raw.graph.node):
                    raise
        compact.verify_graph(raw,base)
        native = native_tensor_graph(raw)
        if native is not None:
            return native
        return CompactGraph(raw,compact.graph_identity(raw,digest,base))
    except compact.Refusal as err:
        raise ImportRefusal(err.reason,str(err.where),str(err)) from err
    except (onnx.checker.ValidationError,onnx.shape_inference.InferenceError,ValueError,OverflowError) as err:
        raise ImportRefusal("checker","/graph",str(err)) from err


def load_model(data, resource_base=None, *, transformations=None):
    return prepare_model(decode_model(data),hashlib.sha256(data).hexdigest(),resource_base,transformations)


def project_model(model, resource_base=None, *, transformations=None):
    if any(node.domain == TRAINING_DOMAIN and node.op_type == "Gradient" for node in model.graph.node):
        return _gradient_projection(model, resource_base)
    if any(node.domain == FLEX_DOMAIN and node.op_type == "FlexAttention" for node in model.graph.node):
        return _conditional_projection(model, resource_base)
    if any(not node.domain and node.op_type in STRUCTURES for node in model.graph.node):
        try:
            return _conditional_projection(model, resource_base)
        except ImportRefusal as original:
            # Keep ordinary Cases wherever the native tunnel can express both
            # arms. A shape proof is only a fallback for an incompatible join.
            if original.diagnostic["code"] not in {
                "onnx_import.type_unavailable", "onnx_import.shape_unavailable",
                "onnx_import.if_result_rank", "onnx_import.if_result_shape",
            }:
                raise
            version = next((entry.version for entry in model.opset_import if not entry.domain), 0)
            cases = _proven_static_cases(model.graph, version)
            if not cases:
                raise
            try:
                return _conditional_projection(model, resource_base, static_cases=cases)
            except ImportRefusal:
                raise original from None
    try:
        return _load_flat_model(model, resource_base, propagate_shapes=True)
    except ImportRefusal as original:
        try:
            upgraded = _legacy_pytorch_add_upgrade(model, original.diagnostic)
            if upgraded is not None:
                normalized = _load_flat_model(upgraded, resource_base, propagate_shapes=True)
                if transformations is not None:
                    transformations.append({
                        "source": "/graph/node/0",
                        "operation": "pytorch_0_3_add_singleton_broadcast",
                        "original_opset": 6,
                        "normalized_opset": 7,
                    })
                return normalized
        except (RuntimeError, ImportRefusal):
            pass
        raise


def _verify_indexed_result(condition, output, element, suffix):
    # This verifier-only If exposes the rank/element contract of the indexed
    # tunnel with a nonconstant leading axis. The editor restores the real For.
    arms = {}
    for arm, count in (("else_branch", 0), ("then_branch", 1)):
        value = output + "_" + arm
        dims = [count, *suffix]
        zero = b"" if element == TensorProto.STRING else 0
        tensor = onnx.helper.make_tensor(value, element, dims, [zero] * math.prod(dims))
        arms[arm] = onnx.helper.make_graph([onnx.helper.make_node("Constant", [], [value], value=tensor)], arm,
            [], [onnx.helper.make_tensor_value_info(value, element, dims)])
    return onnx.helper.make_node("If", [condition], [output], **arms)


def _container_schema_type(value_type):
    if value_type is None or value_type.HasField("tensor_type"):
        return None
    if value_type.HasField("optional_type"):
        tensor = value_type.optional_type.elem_type
        container = "optional"
    elif value_type.HasField("sequence_type"):
        tensor = value_type.sequence_type.elem_type
        container = "seq"
    else:
        return None
    if tensor.HasField("tensor_type"):
        leaf = TensorProto.DataType.Name(tensor.tensor_type.elem_type).lower()
        return f"{container}(tensor({leaf}))"
    nested = _container_schema_type(tensor)
    return f"{container}({nested})" if nested else None


def _verify_passthrough(source, result, legacy_sequence, carrier=None):
    # Some Loop/If schemas carry types that the same opset's Identity cannot
    # express. The verifier only sees an exact Loop state, never a converted
    # surrogate type. The editor restores a native tunnel with no extra loop.
    if carrier:
        count, value_type = carrier
        feedback = [helper.make_tensor_value_info("condition", TensorProto.BOOL, []),
                    helper.make_value_info("state", value_type)]
        body = helper.make_graph([], "carrier", [helper.make_tensor_value_info("index", TensorProto.INT64, []),
                                                *feedback], feedback)
        return helper.make_node("Loop", [count, "", source], [result], body=body)
    # SequenceErase-11 copies the sequence descriptor during inference.
    return helper.make_node("SequenceErase" if legacy_sequence else "Identity", [source], [result])


def _if_verification_graph(model, markers, verification_inputs):
    verification = copy.deepcopy(model)
    verification.graph.input.extend(verification_inputs)
    names = {value for node in model.graph.node for value in (*node.input, *node.output)}
    for index, marker in markers.items():
        if isinstance(marker, onnx.NodeProto):
            verification.graph.node[index].CopyFrom(marker)
            continue
        cond, positive, negative, legacy_sequence, carrier = marker
        arms = {}
        output, = model.graph.node[index].output
        for arm, value in (("then_branch", positive), ("else_branch", negative)):
            result = f"_frog_if_result_{index}_{arm}"
            while result in names:
                result += "_"
            names.add(result)
            arms[arm] = onnx.helper.make_graph([_verify_passthrough(value, result, legacy_sequence, carrier)],
                arm, [], [onnx.helper.make_empty_tensor_value_info(result)])
        verification.graph.node[index].CopyFrom(onnx.helper.make_node("If", [cond], [output], **arms))
    return verification


SHAPE_VALUE_CELLS = 32
SHAPE_INTEGER_TYPES = {TensorProto.INT8, TensorProto.INT16, TensorProto.INT32, TensorProto.INT64,
                       TensorProto.UINT8, TensorProto.UINT16, TensorProto.UINT32, TensorProto.UINT64,
                       TensorProto.BOOL}
SHAPE_VALUE_OPS = {"Add", "And", "Cast", "Concat", "Div", "Equal", "Gather", "Greater", "GreaterOrEqual",
                   "Identity", "Less", "LessOrEqual", "Mod", "Mul", "Neg", "Not", "Or", "Range",
                   "Slice", "Squeeze", "Sub", "Unsqueeze", "Where", "Xor", "Constant", "Shape", "Size"}


def _shape_declarations(graph):
    return {value.name: value for field in (graph.value_info, graph.output, graph.input) for value in field}


def _known_tensor_dimensions(value):
    if not value.type.HasField("tensor_type") or not value.type.tensor_type.HasField("shape"):
        return None
    return tuple(dim.dim_value if dim.HasField("dim_value") else None
                 for dim in value.type.tensor_type.shape.dim)


def _check_case_singleton_returns(graph, markers, regions, loops, frames):
    """Use a singleton carrier only when downstream operations erase the rank difference."""
    declarations = _shape_declarations(graph)
    dimensions = {wire: _known_tensor_dimensions(value) for wire, value in declarations.items()}
    dimensions.update((value.name, tuple(value.dims)) for value in graph.initializer)
    candidate_sites = {}
    result_wires = set()
    joins = {}
    guard_wires = set()
    sensitive = {value.name for value in graph.output}
    for region in regions:
        sensitive.add(region.condition)
        if region.input_shape_guard:
            guard_wires.update(region.results)
            continue
        if region.operation != "If":
            sensitive.update(value for arm in region.arms.values() for value in arm.results)
            continue
        yes, no = region.arms["then_branch"].results, region.arms["else_branch"].results
        for ordinal, (result, positive, negative) in enumerate(zip(region.results, yes, no, strict=True)):
            result_wires.add(result)
            for value in (positive, negative):
                joins.setdefault(value, []).append(result)
            if region.selected_branch:
                continue
            if dimensions.get(positive) == () and dimensions.get(negative) == (1,):
                candidate_sites[result] = (region.source, "then_branch", ordinal)
            elif dimensions.get(positive) == (1,) and dimensions.get(negative) == ():
                candidate_sites[result] = (region.source, "else_branch", ordinal)
    if not candidate_sites:
        return
    for loop in loops:
        sensitive.update((*loop.initial, *loop.yielded, loop.count, loop.continuation))
        sensitive.update(value for value, _ in loop.indexed_inputs)
    for frame in frames:
        sensitive.update((frame.incoming, frame.yielded))

    pointwise = {"Add", "Sub", "Mul", "Div"}
    copies_shape = {"Identity", "Cast", "CastLike"}
    has_axis = {wire for wire, dims in dimensions.items() if dims}
    uses = {}
    for index, node in enumerate(graph.node):
        if len(node.output) == 1 and node.output[0] in result_wires:
            # Its real inputs are the regional returns recorded in joins.
            continue
        for port, wire in enumerate(node.input):
            uses.setdefault(wire, []).append((index, port, node))
        if node.domain or index in markers or len(node.output) != 1:
            continue
        if ((node.op_type in copies_shape and node.input[0] in has_axis) or
                (node.op_type in pointwise and has_axis.intersection(node.input))):
            has_axis.add(node.output[0])

    def rank_unobserved(wire):
        pending = [wire]
        seen = set()
        while pending:
            current = pending.pop()
            if current in seen:
                continue
            seen.add(current)
            if current in sensitive:
                return False
            pending.extend(joins.get(current, ()))
            for index, port, node in uses.get(current, ()):
                if node.domain or len(node.output) != 1:
                    return False
                result, = node.output
                if index in markers:
                    if result not in guard_wires:
                        return False
                elif node.op_type == "CastLike" and port == 1:
                    continue
                elif node.op_type in pointwise:
                    other = node.input[1 - port]
                    if other != current and other in has_axis:
                        continue
                elif node.op_type not in copies_shape:
                    return False
                pending.append(result)
        return True

    proven = frozenset(site for wire, site in candidate_sites.items() if rank_unobserved(wire))
    if proven:
        raise _RegionalSingletonReturns(proven)


def _split_consumed_squeezes(graph):
    """Find automatic Squeeze results consumed only by Split in this region."""
    candidates = {node.output[0] for node in graph.node
                  if not node.domain and node.op_type == "Squeeze" and not node.attribute
                  and len(node.input) == 1 and len(node.output) == 1}
    if not candidates:
        return {}
    blocked = {value.name for value in graph.output}
    minimum = {}
    for node in graph.node:
        for port, value in enumerate(node.input):
            if value not in candidates:
                continue
            if not node.domain and node.op_type == "Split" and port == 0:
                axis = next((attr.i for attr in node.attribute if attr.name == "axis"), 0)
                minimum[value] = max(minimum.get(value, 0), axis + 1 if axis >= 0 else -axis)
            else:
                blocked.add(value)
    # A branch may observe a different Squeeze rank through a lexical capture.
    # Only unconditional, same-region consumers can constrain this wire.
    for region in _graph_regions(graph):
        if region is not graph:
            blocked.update(value.name for value in region.output)
            blocked.update(value for node in region.node for value in node.input)
    return {value: lower for value, lower in minimum.items() if value not in blocked}


def _constrain_squeeze_ranks(inferred, lower_bounds, *, data_prop):
    """Seed a wire rank only when its upper and lower bounds coincide."""
    if not lower_bounds:
        return inferred, set()
    declarations = _shape_declarations(inferred.graph)
    constrained = set()
    changed = False
    for node in inferred.graph.node:
        if node.domain or node.op_type != "Squeeze" or node.output[0] not in lower_bounds:
            continue
        source, result = (declarations.get(value) for value in (node.input[0], node.output[0]))
        if source is None or result is None:
            continue
        source_dims = _known_tensor_dimensions(source)
        if source_dims is None or None not in source_dims:
            continue
        upper = tuple(extent for extent in source_dims if extent != 1)
        if len(upper) != lower_bounds[result.name]:
            continue
        actual = _known_tensor_dimensions(result)
        if actual is None:
            leaf = source.type.tensor_type.elem_type
            result.CopyFrom(helper.make_tensor_value_info(result.name, leaf, upper))
            changed = True
        elif actual != upper:
            continue
        constrained.add(result.name)
    if changed:
        inferred = _infer_without_input_defaults(inferred, data_prop=data_prop)
    return inferred, constrained


def _range_wire_extents(graph, opset):
    """Track varying rank-one lengths through native pointwise tensor operations."""
    if not opset or opset < 11 or not any(not n.domain and n.op_type == "Range" for n in graph.node):
        return {}
    dimensions = {name: _known_tensor_dimensions(value)
                  for name, value in _shape_declarations(graph).items()}
    dimensions.update({value.name: tuple(value.dims) for value in graph.initializer})
    extents = {}
    for node in graph.node:
        if node.domain or not node.input or len(node.output) != 1:
            continue
        out = node.output[0]
        if node.op_type == "Range" and dimensions.get(out) in (None, (None,)):
            extents[out] = out
        elif node.op_type in CAST_OPS or (len(node.input) == 1 and node.op_type in UNARY_TILES.keys() | ROUNDING_OPERATORS):
            if node.input[0] in extents:
                extents[out] = extents[node.input[0]]
        elif node.op_type == "Div" and len(node.input) == 2:
            data, divisor = node.input
            if data in extents and dimensions.get(divisor) == ():
                extents[out] = extents[data]
        elif node.op_type in NUMERIC_BINARY and len(node.input) == 2:
            left, right = node.input
            for vector, other in ((left, right), (right, left)):
                origin = extents.get(vector)
                singleton = other not in extents and dimensions.get(other) in ((), (1,))
                if origin is not None and (extents.get(other) == origin or singleton):
                    extents[out] = origin
                    break
    return extents


def _reduction_wire_shapes(graph):
    """Prove reduction result ranks and fixed extents without reading editable axes."""
    declarations = _shape_declarations(graph)
    dimensions = {name: _known_tensor_dimensions(value) for name, value in declarations.items()}
    graph_inputs = {value.name for value in graph.input}
    immutable = ({tensor.name for tensor in graph.initializer} - graph_inputs
                 | {node.output[0] for node in graph.node
                    if not node.domain and node.op_type == "Constant" and node.output})
    recovered = {}
    for node in graph.node:
        if node.domain or not node.input or len(node.output) != 1:
            continue
        data, output = node.input[0], node.output[0]
        if data in recovered and node.op_type in REDUCTION_SHAPE_PRESERVING:
            recovered[output] = recovered[data]
            continue
        if node.op_type not in REDUCTIONS or len(node.input) != 2 or not node.input[1]:
            continue
        # A symbolic declaration has rank but still needs a proof of runtime extents.
        declared = dimensions.get(output)
        if declared is not None and None not in declared and data not in recovered:
            continue
        axes = node.input[1]
        data_shape = recovered.get(data, dimensions.get(data))
        axes_shape = dimensions.get(axes)
        if data_shape is None or not axes_shape or len(axes_shape) != 1:
            continue
        count = axes_shape[0]
        if count is None or not 0 <= count <= len(data_shape) or (count and axes in immutable):
            continue
        attrs = view_attributes(node)
        keep = attrs.get("keepdims", 1)
        rank = len(data_shape)
        if not count and attrs.get("noop_with_empty_axes", 0):
            recovered[output] = data_shape
        elif not count or count == rank:
            recovered[output] = (1,) * rank if keep else ()
        else:
            recovered[output] = (None,) * (rank if keep else rank - count)
    return recovered


def _shape_integer_literal(tensor):
    if (tensor.data_type in SHAPE_INTEGER_TYPES and not tensor.external_data
            and tensor.data_location != TensorProto.EXTERNAL and len(tensor.dims) <= 1
            and all(0 <= dim <= SHAPE_VALUE_CELLS for dim in tensor.dims)):
        return numpy_helper.to_array(tensor)
    return None


def _bounded_integer_range(arguments):
    import numpy as np

    if len(arguments) != 3 or arguments[0] is None:
        return None
    dtype = arguments[0].dtype
    if dtype.name not in {"int16", "int32", "int64"} or any(
            item is None or item.ndim or item.dtype != dtype for item in arguments):
        return None
    start, limit, step = map(int, arguments)
    if not step:
        return None
    span = limit - start if step > 0 else start - limit
    length = max(0, (span + abs(step) - 1) // abs(step))
    if length > SHAPE_VALUE_CELLS:
        return None
    return np.fromiter(range(start, limit, step), dtype=dtype, count=length)


def _evaluate_shape_value(node, dimensions, values, version):
    import numpy as np

    kind = node.op_type
    if kind not in SHAPE_VALUE_OPS:
        return None
    attributes = {entry.name: helper.get_attribute_value(entry) for entry in node.attribute}
    if kind == "Constant":
        if "value" in attributes:
            return _shape_integer_literal(attributes["value"])
        if "value_int" in attributes:
            return np.asarray(attributes["value_int"], dtype=np.int64)
        if "value_ints" in attributes and len(attributes["value_ints"]) <= SHAPE_VALUE_CELLS:
            return np.asarray(attributes["value_ints"], dtype=np.int64)
        return None
    if kind in {"Shape", "Size"}:
        shape = dimensions.get(node.input[0])
        if shape is None:
            return None
        if kind == "Shape":
            selected = shape[attributes.get("start"):attributes.get("end")]
            return np.asarray(selected, dtype=np.int64) if None not in selected else None
        if None not in shape and (cells := math.prod(shape)) < 2**31:
            return np.asarray(cells, dtype=np.int64)
        return None
    if any(name and name not in values for name in node.input):
        return None
    if kind == "Cast" and attributes.get("to") not in SHAPE_INTEGER_TYPES:
        return None
    arguments = [values[name] if name else None for name in node.input]
    if kind == "Range":
        return _bounded_integer_range(arguments)
    if kind in {"Add", "Div", "Mod", "Mul", "Neg", "Sub"}:
        if any(abs(int(cell)) >= 2**30 for value in arguments for cell in value.flat):
            return None
        if kind in {"Div", "Mod"} and (arguments[1] == 0).any():
            return None
    from onnx.reference.ops import load_op
    return load_op("", kind, version=version).eval(*arguments, **attributes)


def _proven_static_cases(graph, version):
    """Carry immutable integer values and their input-shape proofs through If."""
    input_shapes = {value.name: _known_tensor_dimensions(value) for value in graph.input}
    choices = {}

    root_vectors = {name for name, dims in input_shapes.items() if dims is not None and len(dims) == 1}

    def visit(region, scope, dimensions, values, dependencies, depth, vectors, queries, equalities):
        if depth > MAX_STRUCTURE_DEPTH:
            return {}
        inputs = {value.name for value in region.input}
        if depth:
            local = (inputs | {tensor.name for tensor in region.initializer}
                     | {tensor.values.name for tensor in region.sparse_initializer}
                     | {output for node in region.node for output in node.output if output})
            vectors = vectors - local
            queries = {wire: source for wire, source in queries.items() if wire not in local and source in vectors}
            equalities = {wire: proof for wire, proof in equalities.items()
                          if wire not in local and proof[0] in vectors}
        for tensor in region.initializer:
            if tensor.name not in inputs and (value := _shape_integer_literal(tensor)) is not None:
                values[tensor.name] = value
                dimensions[tensor.name] = value.shape

        for index, node in enumerate(region.node):
            if node.domain:
                continue
            used_inputs = frozenset().union(*(dependencies.get(name, ()) for name in node.input))
            if node.op_type == "If" and len(node.input) == 1:
                path = f"{scope}/node/{index}"
                condition = values.get(node.input[0])
                selected = None
                if condition is not None and condition.size == 1 and condition.dtype.kind == "b":
                    selected = "then_branch" if condition.item() else "else_branch"
                    contracts = tuple((name, input_shapes[name]) for name in sorted(used_inputs)
                                      if any(extent is not None for extent in input_shapes[name]))
                    extent = equalities.get(node.input[0]) if selected == "else_branch" else None
                    inactive = (extent,) if extent is not None and extent[0] in dict(contracts) else ()
                    choices[path] = StaticCaseChoice(selected, contracts, inactive)
                selected_results = {}
                for ordinal, attribute in enumerate(node.attribute):
                    if attribute.type != onnx.AttributeProto.GRAPH or attribute.g.input:
                        continue
                    arm = visit(attribute.g, f"{path}/attribute/{ordinal}/g", dimensions.copy(),
                                values.copy(), dependencies.copy(), depth + 1, vectors,
                                queries.copy(), equalities.copy())
                    if attribute.name == selected and len(attribute.g.output) == len(node.output):
                        selected_results = {output: arm[result.name] for result, output in
                                            zip(attribute.g.output, node.output, strict=True) if result.name in arm}
                for output, (value, sources) in selected_results.items():
                    values[output] = value
                    dimensions[output] = value.shape
                    dependencies[output] = used_inputs | sources
            elif len(node.output) == 1:
                # The true arm of Size(vector) == k describes a vector of
                # length k, even when the admitted root input selects false.
                if version >= 18 and node.op_type == "Size" and node.input[0] in vectors:
                    queries[node.output[0]] = node.input[0]
                if version >= 18 and node.op_type == "Equal" and len(node.input) == 2:
                    for query, operand in (node.input, node.input[::-1]):
                        target = values.get(operand)
                        if (query in queries and not dependencies.get(operand) and target is not None
                                and target.size == 1 and target.dtype.kind in "iu" and 0 <= target.item() <= 4096):
                            equalities[node.output[0]] = (queries[query], int(target.item()))
                            break
                try:
                    value = _evaluate_shape_value(node, dimensions, values, version)
                except (IndexError, ValueError, TypeError, NotImplementedError, OverflowError, RuntimeError):
                    continue
                if value is not None and value.ndim <= 1 and value.size <= SHAPE_VALUE_CELLS and value.dtype.kind in "biu":
                    output, = node.output
                    values[output] = value
                    dimensions[output] = value.shape
                    dependencies[output] = used_inputs
        return {result.name: (values[result.name], dependencies.get(result.name, frozenset()))
                for result in region.output if result.name in values}

    visit(graph, "/graph", input_shapes.copy(), {}, {name: frozenset((name,)) for name in input_shapes}, 0,
          root_vectors, {}, {})
    return choices


def _substitute_proven_shape_values(graph, inferred_graph, version):
    dimensions = {name: _known_tensor_dimensions(value) for name, value in _shape_declarations(inferred_graph).items()}
    inputs = {value.name for value in graph.input}
    values = {}
    for tensor in graph.initializer:
        if tensor.name not in inputs and (value := _shape_integer_literal(tensor)) is not None:
            values[tensor.name] = value
            dimensions[tensor.name] = value.shape
    changed = False
    for node in graph.node:
        if node.domain or len(node.output) != 1:
            continue
        try:
            value = _evaluate_shape_value(node, dimensions, values, version)
        except (IndexError, ValueError, TypeError, NotImplementedError, OverflowError, RuntimeError):
            continue
        if value is None or value.ndim > 1 or value.size > SHAPE_VALUE_CELLS or value.dtype.kind not in "biu":
            continue
        name, = node.output
        values[name] = value
        dimensions[name] = value.shape
        if node.op_type != "Constant":
            node.CopyFrom(helper.make_node("Constant", [], [name], value=numpy_helper.from_array(value)))
            changed = True
    return changed


def _refine_tensor_dimensions(original, proof):
    declarations = _shape_declarations(original)
    for name, value in _shape_declarations(proof).items():
        refined = _known_tensor_dimensions(value)
        if refined is None:
            continue
        old = declarations.get(name)
        if old is None:
            if None not in refined:
                original.value_info.add().CopyFrom(value)
            continue
        if not old.type.HasField("tensor_type"):
            continue
        tensor = old.type.tensor_type
        if tensor.elem_type != value.type.tensor_type.elem_type:
            continue
        current = _known_tensor_dimensions(old)
        if current is None:
            if None not in refined:
                tensor.shape.CopyFrom(value.type.tensor_type.shape)
        elif len(current) == len(refined) and all(a is None or b is None or a == b for a, b in zip(current, refined)):
            for dim, known in zip(tensor.shape.dim, refined):
                if not dim.HasField("dim_value") and known is not None:
                    dim.dim_value = known


def _infer_without_input_defaults(model, *, data_prop):
    inputs = {value.name for value in model.graph.input}
    fixed = [tensor for tensor in model.graph.initializer if tensor.name not in inputs]
    if len(fixed) == len(model.graph.initializer):
        return shape_inference.infer_shapes(model, check_type=True, strict_mode=True, data_prop=data_prop)
    # An initializer sharing a graph input is only its default value. ONNX
    # data propagation can otherwise use that default as a constant shape.
    proxy = onnx.ModelProto()
    proxy.CopyFrom(model)
    del proxy.graph.initializer[:]
    proxy.graph.initializer.extend(fixed)
    inferred = shape_inference.infer_shapes(proxy, check_type=True, strict_mode=True, data_prop=data_prop)
    del inferred.graph.initializer[:]
    inferred.graph.initializer.extend(model.graph.initializer)
    return inferred


def _historical_output_shapes(node, shapes):
    attrs = view_attributes(node)
    if node.op_type == "Tile":
        data_shape = shapes.get(node.input[0])
        return (tuple(None for _ in data_shape),) if data_shape is not None else None
    if node.op_type == "Compress":
        data_shape = shapes.get(node.input[0])
        axis = attrs.get("axis")
        if data_shape is None:
            return None
        if axis is None:
            return ((None,),)
        if not -len(data_shape) <= axis < len(data_shape):
            return None
        axis %= len(data_shape)
        return ((*data_shape[:axis], None, *data_shape[axis + 1:]),)

    x, w, r = (shapes.get(name) for name in node.input[:3])
    if any(dims is None or len(dims) != 3 for dims in (x, w, r)):
        return None
    directions = 2 if attrs.get("direction") == b"bidirectional" else 1
    hidden = recurrent_hidden_width(attrs, w, r, 3)
    return recurrent_output_shapes(x, 0, directions, hidden)


def _infer_historical_outputs(model, operator, *, data_prop):
    # These schema revisions lack upstream shape inference. Seed only missing
    # declarations so the standard pass can infer downstream tensor types.
    pending = [node for node in model.graph.node if not node.domain and node.op_type == operator]
    while pending:
        graph = model.graph
        records = _shape_declarations(graph)
        shapes = {name: _known_tensor_dimensions(value) for name, value in records.items()}
        types = {name: value.type.tensor_type.elem_type for name, value in records.items()}
        for tensor in graph.initializer:
            shapes.setdefault(tensor.name, tuple(tensor.dims))
            types.setdefault(tensor.name, tensor.data_type)
        deferred = []
        changed = False
        for node in pending:
            leaf = types.get(node.input[0])
            output_shapes = _historical_output_shapes(node, shapes)
            if not leaf or output_shapes is None:
                deferred.append(node)
                continue
            for name, dims in zip(node.output, output_shapes):
                if not name or (shapes.get(name) is not None and types.get(name)):
                    continue
                value = records.get(name)
                if value is not None and value.type.WhichOneof("value") not in (None, "tensor_type"):
                    continue
                if value is None:
                    value = graph.value_info.add(name=name)
                tensor = value.type.tensor_type
                if not tensor.elem_type:
                    tensor.elem_type = leaf
                if not tensor.HasField("shape"):
                    tensor.shape.CopyFrom(onnx.helper.make_tensor_type_proto(tensor.elem_type, dims).tensor_type.shape)
                shapes[name] = _known_tensor_dimensions(value)
                types[name] = tensor.elem_type
                changed = True
        if not changed:
            break
        model = _infer_without_input_defaults(model, data_prop=data_prop)
        pending = deferred
    return model


def _incomplete_iteration_body(node, version):
    if node.domain or not (node.op_type == "Scan" and version >= 9 or node.op_type == "Loop" and version >= 11):
        return None
    body = next((attr.g for attr in node.attribute
                 if attr.name == "body" and attr.type == onnx.AttributeProto.GRAPH), None)
    if body is None:
        return None
    ports = (*body.input, *body.output)
    if node.op_type == "Loop" and any(port.HasField("type") and port.type.WhichOneof("value")
                                      not in (None, "tensor_type") for port in ports):
        return None
    if all(_fixed_tensor_dimensions(value) for value in ports):
        return None
    return body


def _seed_loop_state(body, node, declarations):
    if len(node.input) != len(body.input) or len(node.input) < 2:
        return False
    for formal, initial in zip(body.input[2:], node.input[2:], strict=True):
        source = declarations.get(initial)
        if source is None or not _fixed_tensor_dimensions(source):
            return False
        actual = _known_tensor_dimensions(source)
        expected = _known_tensor_dimensions(formal)
        if formal.type.HasField("tensor_type") and formal.type.tensor_type.elem_type not in (
                TensorProto.UNDEFINED, source.type.tensor_type.elem_type):
            return False
        if expected is not None and (len(expected) != len(actual) or
                                     any(a is not None and a != b for a, b in zip(expected, actual, strict=True))):
            return False
        formal.type.CopyFrom(source.type)
    return True


def _fixed_tensor_dimensions(value):
    dims = _known_tensor_dimensions(value)
    return dims is not None and None not in dims


def _infer_iteration_body(model, index, body):
    # ONNX's subgraph inference does not propagate all data from captures.
    # In a disposable standalone body, give captures their enclosing types
    # and supply values only for proven, immutable integer literals.
    graph = model.graph
    local = ({value.name for value in (*body.input, *body.initializer)}
             | {name for node in body.node for name in node.output if name})
    captures = ({name for node in body.node for name in node.input if name}
                | {value.name for value in body.output}) - local
    declarations = _shape_declarations(graph)
    inputs = {value.name for value in graph.input}
    prefix = graph.node[:index]
    available = inputs | {item.name for item in graph.initializer}
    available.update(name for node in prefix for name in node.output if name)
    if not captures <= available:
        return None
    literals = {item.name: item for item in graph.initializer
                if item.name in captures and item.name not in inputs}
    for node in prefix:
        if not node.domain and node.op_type == "Constant" and node.output[0] in captures:
            attrs = {entry.name: helper.get_attribute_value(entry) for entry in node.attribute}
            value = attrs.get("value")
            if value is not None:
                literals[node.output[0]] = value
            elif "value_int" in attrs:
                literals[node.output[0]] = helper.make_tensor("", TensorProto.INT64, [], [attrs["value_int"]])
            elif "value_ints" in attrs and len(attrs["value_ints"]) <= SHAPE_VALUE_CELLS:
                cells = attrs["value_ints"]
                literals[node.output[0]] = helper.make_tensor("", TensorProto.INT64, [len(cells)], cells)
    proof = copy.deepcopy(body)
    node = graph.node[index]
    if node.op_type == "Loop":
        initializers = {item.name: helper.make_tensor_value_info(item.name, item.data_type, list(item.dims))
                        for item in graph.initializer if item.name not in declarations}
        if not _seed_loop_state(proof, node, declarations | initializers):
            return None
    for name in sorted(captures):
        literal = literals.get(name)
        if literal is not None and _shape_integer_literal(literal) is not None:
            captured = proof.initializer.add()
            captured.CopyFrom(literal)
            captured.name = name
        elif name in declarations:
            proof.input.add().CopyFrom(declarations[name])
        else:
            return None
    standalone = helper.make_model(proof, opset_imports=model.opset_import, ir_version=model.ir_version)
    inferred = _infer_without_input_defaults(standalone, data_prop=True).graph
    if node.op_type == "Loop":
        # The initial declaration is a proof for every iteration only when
        # the body returns the same type and dimensions for each register.
        states = inferred.input[2:len(body.input)]
        final = inferred.output[1:1 + len(states)]
        if len(final) != len(states) or any(
                parameter.type.tensor_type.elem_type != yielded.type.tensor_type.elem_type or
                _known_tensor_dimensions(parameter) != _known_tensor_dimensions(yielded)
                for parameter, yielded in zip(states, final, strict=True)):
            return None
    return inferred


def _complete_iteration_shapes(original, version):
    if version < 9 or len(original.graph.node) > MAX_NODES or original.ByteSize() > MAX_MODEL_BYTES:
        return original
    incomplete = {index: body for index, node in enumerate(original.graph.node)
                  if (body := _incomplete_iteration_body(node, version)) is not None}
    if not incomplete:
        return original
    # The current proof covers a flat iteration body. A nested graph can have its
    # own free names, so keep its existing validation until it has a proof.
    incomplete = {index: body for index, body in incomplete.items()
                  if len(body.node) + len(original.graph.node) <= MAX_NODES
                  and not any(attr.type in (onnx.AttributeProto.GRAPH, onnx.AttributeProto.GRAPHS)
                              for node in body.node for attr in node.attribute)}
    if not incomplete:
        return original

    try:
        proof = _infer_without_input_defaults(original, data_prop=True)
        for _ in range(3):
            if not _substitute_proven_shape_values(proof.graph, proof.graph, version):
                break
            proof = _infer_without_input_defaults(proof, data_prop=True)
    except (ValueError, shape_inference.InferenceError):
        return original

    result = copy.deepcopy(original)
    completed = False
    for index in incomplete:
        try:
            proof_body = next(attr.g for attr in proof.graph.node[index].attribute if attr.name == "body")
            inferred = _infer_iteration_body(proof, index, proof_body)
        except (ValueError, shape_inference.InferenceError):
            continue
        if inferred is None:
            continue
        body = _incomplete_iteration_body(result.graph.node[index], version)
        ports = (*body.input, *body.output)
        proof_ports = (*inferred.input[:len(body.input)], *inferred.output)
        if not all(_fixed_tensor_dimensions(port) for port in proof_ports):
            continue
        for port, typed in zip(ports, proof_ports, strict=True):
            port.type.CopyFrom(typed.type)
        names = {port.name for port in ports}
        # Inference may return the same output in value_info with stale
        # dimensions. Keep one declaration per port, from the interface.
        keep = [value for value in body.value_info if value.name not in names]
        del body.value_info[:]
        body.value_info.extend(keep)
        body_shapes = onnx.GraphProto()
        body_shapes.value_info.extend(value for value in inferred.value_info if value.name not in names)
        _refine_tensor_dimensions(body, body_shapes)
        completed = True

    if not completed:
        return original
    # Only refine flat producers before the first structure. Later indexed
    # outputs retain their variable extent and are checked by the runtime.
    prefix = set()
    for node in original.graph.node:
        if (not node.domain and node.op_type in STRUCTURES) or node.domain == FLEX_DOMAIN:
            break
        prefix.update(name for name in node.output if name)
    prefix_shapes = onnx.GraphProto()
    prefix_shapes.value_info.extend(value for value in proof.graph.value_info if value.name in prefix)
    _refine_tensor_dimensions(result.graph, prefix_shapes)
    return result


def _prove_integer_dimensions(inferred, version):
    graph = inferred.graph
    if not any(node.op_type in {"Shape", "Size", "Range"} and not node.domain for node in graph.node):
        return
    dimensions = (_known_tensor_dimensions(value) for value in _shape_declarations(graph).values()
                  if value.type.HasField("tensor_type"))
    if not any(dims is None or None in dims for dims in dimensions):
        return
    # Evaluate bounded shape expressions on a disposable verification graph.
    # The input values remain unknown, including defaults for overridable inputs.
    proxy = onnx.ModelProto()
    proxy.CopyFrom(inferred)
    proof = inferred
    try:
        for _ in range(3):
            if not _substitute_proven_shape_values(proxy.graph, proof.graph, version):
                break
            try:
                proof = _infer_without_input_defaults(proxy, data_prop=True)
            except shape_inference.InferenceError:
                # The proxy already contains proven constants. Shape inference
                # does not need to propagate data to use their dimensions.
                proof = _infer_without_input_defaults(proxy, data_prop=False)
    except shape_inference.InferenceError:
        return
    if proof is not inferred:
        _refine_tensor_dimensions(graph, proof.graph)


SCAN_PERMUTATION_OPSET = 25
SCAN_PERMUTATION_DOMAIN = "frog.validation.scan"


def _check_scan_permutations(model, source, permutations, opset):
    # Older Transpose schemas cannot infer the new carriers added by Scan-19.
    # A verification-only pair of casts preserves the source and result types
    # and lets the same opset check the permutation and every extent.
    model.opset_import.append(helper.make_opsetid(SCAN_PERMUTATION_DOMAIN, 1))
    for index, element in sorted(permutations.items()):
        node = source.node[index]
        name = f"ScanAxes{index}"
        body = [helper.make_node("Cast", ["data"], ["decoded"], to=TensorProto.FLOAT),
                helper.make_node("Transpose", ["decoded"], ["permuted"], **view_attributes(node)),
                helper.make_node("Cast", ["permuted"], ["result"], to=element)]
        model.functions.append(helper.make_function(SCAN_PERMUTATION_DOMAIN, name, ["data"], ["result"],
                                                  body, [helper.make_opsetid("", opset)]))
        model.graph.node[index].CopyFrom(helper.make_node(name, node.input, node.output,
                                                         domain=SCAN_PERMUTATION_DOMAIN))


def _load_flat_model(model, resource_base, markers=None, conditional_values=frozenset(), loop_extents=frozenset(),
                     verification_inputs=(), variable_broadcast_values=frozenset(), projected=False,
                     propagate_shapes=False, squeeze_split_ranks=None, detect_regional_range_limits=False,
                     case_joins=None, scan_reversal_nodes=frozenset(), scan_permutation_nodes=None,
                     gradient_runtime_extents=frozenset()):
    scan_permutation_nodes = scan_permutation_nodes or {}

    versions = [(item.domain, item.version) for item in model.opset_import]
    opsets = dict(versions)
    main_version = opsets.get("")
    legacy = {"Cast", "Equal", "Less", "Greater", "TopK", "ArgMin", "ArgMax", "HardSigmoid", "Reciprocal",
              "LpNormalization", "And", "Or", "Xor", "Not", "Identity", "Dropout", "Conv", "ConvTranspose",
              "Slice", "Pad", "Clip", "Reshape", "Squeeze", "Unsqueeze", "Upsample", "SpaceToDepth", "DepthToSpace",
              "BatchNormalization", "InstanceNormalization", "LRN", "MaxRoiPool", "Tile",
              "Flatten", "Transpose", "Concat", "Split", "Gather", "Constant", "Shape", "Size"} | (
                  EXPLICIT_RANDOM_SHAPE | RANDOM_LIKE | HISTORICAL_POINTWISE | HISTORICAL_ACTIVATIONS |
                  HISTORICAL_UNARY_MATH | REDUCTIONS | VARIADIC_MATH | MATRIX_PRODUCTS | POOL_OPS |
                   AXIS_NORMALIZATIONS | RECURRENT_OPS)
    if case_joins and any(loop.operation == "Loop" for loop in case_joins[1]):
        legacy.add("Neg")
    valid_main = main_version is None or MIN_OPSET <= main_version <= MAX_OPSET or (
        1 <= main_version < MIN_OPSET and all(n.op_type in legacy for n in model.graph.node if not n.domain))
    admitted_domains = {"", ML_DOMAIN, TRAINING_DOMAIN}
    # The upstream FlexAttention expansion retains its preview opset import.
    # Keep that declaration as provenance when the graph uses no preview node.
    if opsets.get(FLEX_DOMAIN) == 1 and not any(
            node.domain == FLEX_DOMAIN for region in _graph_regions(model.graph) for node in region.node):
        admitted_domains.add(FLEX_DOMAIN)
    require(MIN_IR <= model.ir_version <= MAX_IR and bool(versions) and len(versions) == len(opsets) and
            opsets.keys() <= admitted_domains and valid_main and
            1 <= opsets.get(ML_DOMAIN, 1) <= 5 and opsets.get(TRAINING_DOMAIN, 1) == 1,
            "profile_unavailable", "/opset_import",
            f"Found IR {model.ir_version}, opsets {versions}. This host covers IR {MIN_IR}..{MAX_IR}, "
            f"ai.onnx opsets {MIN_OPSET}..{MAX_OPSET}, a subset of {ML_DOMAIN} opsets 1..5, "
            f"and tensor optimizers in {TRAINING_DOMAIN} opset 1.")
    require(model.HasField("graph") and not model.functions and not model.training_info,
            "regions_unavailable", "/graph", "Functions and training subgraphs are outside the admitted profile.")
    graph = model.graph
    require(not model.configuration, "profile_unavailable", "/configuration",
            "Device configurations are outside the admitted profile.")
    require(not graph.sparse_initializer, "initializer_unavailable", "/graph/sparse_initializer",
            "Sparse initializers require a different resource profile.")
    require(not graph.quantization_annotation, "profile_unavailable", "/graph/quantization_annotation",
            "Quantization annotations are outside this Boolean profile.")
    # Flat graphs have no region expansion. Bound their serialized nodes and
    # declarations independently of the source and projected region budgets.
    regional_projection = markers is not None
    projected_graph = regional_projection or projected
    node_limit = MAX_PROJECTED_NODES if projected and not regional_projection else MAX_FLAT_NODES
    if regional_projection:
        operation_count = sum(_regional_projection_operation(node, index, markers)
                              for index, node in enumerate(graph.node))
        require(operation_count <= MAX_PROJECTED_NODES, "graph_budget", "/graph",
                "The expanded native regions exceed the operation budget.")
    declaration_limit = MAX_PROJECTED_DECLARATIONS if projected_graph else MAX_FLAT_DECLARATIONS
    require(0 < len(graph.node) <= node_limit and 0 < len(graph.output) and
            sum(len(x) for x in (graph.input, graph.output, graph.value_info, graph.initializer)) <= declaration_limit,
            "graph_budget", "/graph", "Expected a bounded graph with inputs, outputs and operations.")
    # The converter creates a widget for each declared input, including
    # overridable initializers, each output and each front panel heading.
    panel_widget_count = len(graph.input) + len(graph.output) + len(FRONT_PANEL_GROUPS)
    require(panel_widget_count <= MAX_FRONT_PANEL_WIDGETS, "graph_budget", "/graph",
            f"ONNX would create {panel_widget_count} front panel widgets; the FROG limit is {MAX_FRONT_PANEL_WIDGETS}.")
    input_names = {item.name for item in graph.input}
    for i, tensor in enumerate(graph.initializer):
        path = f"/graph/initializer/{i}"
        if tensor.external_data or tensor.data_location == TensorProto.EXTERNAL:
            location = next((x.value for x in tensor.external_data if x.key == "location"), "")
            if resource_base is not None and location:
                root = Path(resource_base).resolve()
                candidate = (root / location).resolve()
                require(not Path(location).is_absolute() and candidate.is_relative_to(root),
                        "external_resource_path", path, f"External initializer {tensor.name!r} references a resource outside the selected model's bounded directory: {location!r}.")
                require(candidate.is_file(), "external_resource_missing", path,
                        f"External initializer {tensor.name!r} requires missing file {location!r} beside the model. No resource was downloaded or replaced.")
        require(not tensor.external_data and tensor.data_location != TensorProto.EXTERNAL,
                "external_initializer_unavailable", path,
                f"Initializer {tensor.name!r} declares external resources {[(x.key, x.value) for x in tensor.external_data]}. This host does not activate external tensor resources; supply an explicitly embedded model. Nothing is downloaded.")
        shape(onnx.helper.make_tensor_value_info(tensor.name, tensor.data_type, list(tensor.dims)), path)
        try:
            array = tensor_array(tensor)
            dtype = onnx.helper.tensor_dtype_to_np_dtype(tensor.data_type).name
            require(array.dtype.name == dtype and array.shape == tuple(tensor.dims), "initializer_value", path,
                    "The decoded initializer differs from the declared tensor.")
            if has_nonfinite_float(tensor, array):
                require(tensor.data_type in IEEE_FLOAT_WORDS and tensor.name not in input_names, "initializer_value", path,
                        "A non-finite initializer needs a native IEEE carrier and cannot default a graph input.")
        except (ValueError, TypeError, OverflowError) as error:
            raise ImportRefusal("initializer_value", path, f"{tensor.name}: {error}") from error
    for i, node in enumerate(graph.node):
        path = f"/graph/node/{i}"
        ml_operators = ML_TENSOR_OPS.keys() | MAP_OPERATIONS.keys()
        supported = node.op_type in ml_operators if node.domain == ML_DOMAIN else (
            not node.domain and node.op_type in OPERATIONS and node.op_type not in ml_operators)
        if node.domain == TRAINING_DOMAIN:
            supported = node.op_type in TRAINING_OPTIMIZERS
        require(node.domain in opsets and supported,
                "operation_unavailable", path,
                f"Unsupported operator {node.domain or 'ai.onnx'}::{node.op_type} ({node.name}).")
        version = opsets[node.domain]
        try:
            schema = onnx.defs.get_schema(node.op_type, version, node.domain)
        except onnx.defs.SchemaError as error:
            raise ImportRefusal("operator_schema", path, f"{node.op_type} is undefined at opset {version}.") from error
        if node.domain == TRAINING_DOMAIN:
            training_optimizer_configuration(node, version, path)
            continue
        if node.domain == ML_DOMAIN and node.op_type in MAP_OPERATIONS:
            try:
                map_attributes(node, version)
            except ValueError as error:
                raise ImportRefusal("map_signature", path, str(error)) from error
            continue
        if node.op_type == "OptionalGetElement":
            require(len(node.input) == len(node.output) == 1 and node.input[0] and node.output[0] and not node.attribute,
                    "operator_schema", path, "OptionalGetElement requires one input and one result.")
            continue
        if node.op_type in ("Optional", "OptionalHasElement"):
            supplied = bool(node.input and node.input[0])
            require(len(node.input) <= 1 and len(node.output) == 1 and bool(node.output[0]),
                    "operator_schema", path, "Expected one result and at most one input.")
            if node.op_type == "Optional":
                require(len(node.attribute) <= 1 and all(a.name == "type" and a.type == onnx.AttributeProto.TYPE_PROTO
                                                         for a in node.attribute) and (supplied or node.attribute),
                        "attribute_unavailable", path, "An empty Optional requires its payload type.")
            else:
                require(not node.attribute and (supplied or schema.since_version >= 18),
                        "operator_schema", path, "This OptionalHasElement revision requires an input.")
            continue
        if node.op_type == "Constant":
            require(not node.input and len(node.output) == 1, "operator_schema", path, "Constant has no inputs and one output.")
            literal = constant_tensor(node, path)
            dtype = TensorProto.DataType.Name(literal.data_type).lower()
            require(f"tensor({dtype})" in schema.type_constraints[0].allowed_type_strs, "type_unavailable", path,
                    "The literal type is outside the selected Constant schema.")
            continue
        if node.op_type in GEOMETRY_OPS:
            window_geometry_ports(node, schema, path)
            continue
        if node.op_type in SELECTION_OPS:
            selection_ports(node, schema, path)
            continue
        if node.op_type in SPECTRAL_OPS:
            normalization_ports(node, schema, path)
            continue
        if node.op_type in RESAMPLING_OPS:
            normalization_ports(node, schema, path)
            continue
        if node.op_type == "Attention":
            normalization_ports(node, schema, path)
            continue
        if node.op_type in QUANTIZATION_OPS:
            normalization_ports(node,schema,path)
            continue
        if node.op_type in INDEXED_OPS:
            normalization_ports(node,schema,path)
            continue
        if node.op_type in LOSS_OPS:
            normalization_ports(node,schema,path)
            continue
        if node.op_type in NORMALIZATION_ACTIVATIONS:
            normalization_ports(node,schema,path)
            continue
        if node.op_type in COMPOSED_FUNCTIONS:
            composed_ports(node,schema,path)
            continue
        if node.op_type in AXIS_INDEX:
            axis_index_ports(node,schema,path)
            continue
        if node.op_type in PREDICATES:
            predicate_ports(node,schema,path)
            continue
        if node.op_type in TENSOR_CREATION:
            creation_ports(node,schema,path)
            continue
        if node.op_type in SLICE_FAMILY:
            slice_family_ports(node,schema,path)
            continue
        if node.op_type in REARRANGE_OPERATORS:
            geometry_ports(node,schema,path)
            continue
        if node.op_type in CAST_OPS:
            cast_ports(node,schema,path)
            continue
        if node.op_type == "ImageDecoder":
            image_decoder_ports(node, schema, path)
            continue
        if node.op_type in TEXT_OPS:
            text_ports(node,schema,path)
            continue
        if node.op_type in SEQUENCES:
            sequence_ports(node,schema,path)
            continue
        if node.op_type in TENSOR_MATH or (main_version <= 6 and node.op_type in HISTORICAL_POINTWISE):
            validate_math_ports(node,schema,path)
            continue
        if node.op_type in TENSOR_VIEWS:
            validate_view_ports(node,schema,path)
            continue
        if node.op_type in AXIS_NORMALIZATIONS:
            require(len(node.input)==len(node.output)==1 and node.input[0] and node.output[0],"operator_schema",path,"Expected one input and one output tensor.")
            require(len(node.attribute)<=1 and all(a.name=="axis" and a.type==onnx.AttributeProto.INT for a in node.attribute),"attribute_unavailable",path,"Expected a single optional integer axis.")
            continue
        if node.op_type in PAD_BATCH:
            validate_pad_batch_ports(node,schema,path)
            continue
        if node.op_type in NATIVE_ELEMENTWISE or node.op_type in UNARY_TILES:
            op = node.op_type
            definition = NATIVE_ELEMENTWISE.get(op) or UNARY_TILES[op]
            require(len(node.input)==len(definition[1]) and all(node.input) and
                    len(node.output)==1 and node.output[0],"operator_schema",path,"Invalid elementwise connectors.")
            allow_storage_hint = "consumed_inputs" in schema.attributes
            for attribute in node.attribute:
                valid_float = (attribute.name == "alpha" and op in ("LeakyRelu", "Elu", "ThresholdedRelu")
                               and "alpha" in schema.attributes and attribute.type == onnx.AttributeProto.FLOAT)
                valid_storage_hint = (allow_storage_hint and attribute.name == "consumed_inputs" and
                                      attribute.type == onnx.AttributeProto.INTS and
                                      len(attribute.ints) == len(node.input) and
                                      all(flag in (0, 1) for flag in attribute.ints))
                require(valid_float or valid_storage_hint, "attribute_unavailable", path, "Unexpected activation attribute.")
            require(len({a.name for a in node.attribute}) == len(node.attribute),
                    "attribute_unavailable", path, "Duplicate activation attribute.")
            continue
        if node.op_type in POOL_OPS:
            if node.op_type in LP_POOL_OPS:
                require(schema.since_version in LP_POOL_OPS[node.op_type],"operator_schema",path,
                        "Unsupported Lp pooling schema version.")
                require(all(a.name in schema.attributes and a.type == int(schema.attributes[a.name].type)
                            for a in node.attribute),"operator_schema",path,"Invalid Lp pooling attributes.")
            require(len(node.input)==1 and node.input[0] and node.output and node.output[0] and
                    len(node.output)<=(2 if node.op_type=="MaxPool" and schema.since_version>=8 else 1),
                    "operator_schema",path,"Invalid native pooling ports.")
            continue
        if node.op_type == "Conv":
            require(schema.since_version in (1,11,22) and len(node.input) in (2,3) and
                    all(node.input[:2]) and len(node.output)==1, "operator_schema", path,
                    "Expected data and weights, optional bias and one result.")
            allowed = {"auto_pad":onnx.AttributeProto.STRING,"group":onnx.AttributeProto.INT,
                       **dict.fromkeys(("kernel_shape","strides","dilations","pads"),onnx.AttributeProto.INTS)}
            require(all(allowed.get(a.name)==a.type for a in node.attribute) and
                    len({a.name for a in node.attribute})==len(node.attribute),
                    "attribute_unavailable",path,"Unexpected convolution attribute.")
            continue
        if node.op_type in ("Reshape", "Unsqueeze"):
            legacy_axes = node.op_type == "Unsqueeze" and schema.since_version < 13
            legacy_shape = node.op_type == "Reshape" and schema.since_version == 1
            require(len(node.input) == (1 if legacy_axes or legacy_shape else 2) and all(node.input)
                    and len(node.output) == 1 and node.output[0],
                    "operator_schema", path, "Unexpected input or output count for this tensor shape revision.")
            if legacy_shape:
                attrs = view_attributes(node)
                require(len(attrs) == len(node.attribute) and "shape" in attrs and
                        all(a.name in schema.attributes and a.type == int(schema.attributes[a.name].type)
                            for a in node.attribute) and attrs.get("consumed_inputs", [0]) in ([0], [1]),
                        "attribute_unavailable", path, "Historical Reshape requires a shape and a valid storage hint.")
            elif legacy_axes:
                require(len(node.attribute) == 1 and node.attribute[0].name == "axes" and
                        node.attribute[0].type == onnx.AttributeProto.INTS, "attribute_unavailable", path,
                        "Historical Unsqueeze requires its axes attribute.")
            elif node.attribute:
                require(node.op_type == "Reshape" and schema.since_version >= 14 and len(node.attribute) == 1 and
                        node.attribute[0].name == "allowzero" and node.attribute[0].type == onnx.AttributeProto.INT and
                        node.attribute[0].i in (0, 1), "attribute_unavailable", path, "Expected only allowzero=0 or 1.")
            continue
        require(not node.attribute, "attribute_unavailable", path + "/attribute",
                "This operator revision does not accept attributes.")
        admitted = (7, 13, 14) if node.op_type in NUMERIC_BINARY else (1,) if node.op_type == "Not" else (7,)
        require(schema.since_version in admitted and
                len(node.input) == len(OPERATIONS[node.op_type][1]) and len(node.output) == 1,
                "operator_schema", path, "The selected version/arity has no native realization in this profile.")
    lower_bounds = _split_consumed_squeezes(graph) if squeeze_split_ranks is None else squeeze_split_ranks
    wired_axis_results = {node.output[0] for node in graph.node if _wired_axis_view(node)}
    inferred_rank_values = (conditional_values | _reduction_wire_shapes(graph).keys()
                            | lower_bounds.keys() | wired_axis_results)
    dynamic = sequence_results(graph) | inferred_rank_values | _range_wire_extents(graph, main_version).keys()
    bounds = geometry_outputs(graph)
    for field in ("input", "output", "value_info"):
        for i, value in enumerate(getattr(graph, field)):
            path = f"/graph/{field}/{i}"
            infer_rank = (field == "value_info" and value.name in inferred_rank_values and
                          value.type.HasField("tensor_type") and not value.type.tensor_type.HasField("shape"))
            if not infer_rank:
                value_shape(value,path,dynamic,bounds)
            if field in ("input", "output") and (sequence := sequence_descriptor(unwrapped_value(value))) is not None:
                require(sequence.elem_type in TENSOR_TYPES, "sequence_widget", path,
                        "A front panel sequence needs a native element control or indicator.")
            name(value.name, path + "/name", MAX_INTERNAL_NAME_LENGTH)
    # The upstream function-body checker substitutes referenced attributes on this copy.
    # Supply schema defaults there while retaining the original node attributes for import provenance.
    borrowed={}
    checked=_if_verification_graph(model, markers, verification_inputs) if markers else model
    if (scan_reversal_nodes or scan_permutation_nodes) and checked is model:
        checked = copy.deepcopy(model)
    for index in scan_reversal_nodes:
        node = graph.node[index]
        checked.graph.node[index].CopyFrom(helper.make_node("Identity", node.input[:1], node.output))
    if scan_permutation_nodes:
        _check_scan_permutations(checked, graph, scan_permutation_nodes, main_version)
    for i,op in enumerate(model.graph.node):
        if op.op_type not in COMPOSED_FUNCTIONS:continue
        attrs={a.name for a in op.attribute}
        spec=onnx.defs.get_schema(op.op_type,main_version,"")
        defaults=[a.default_value for k,a in spec.attributes.items() if k not in attrs and a.default_value.type]
        if not defaults:continue
        if checked is model:
            checked=onnx.ModelProto()
            checked.CopyFrom(model)
        borrowed[i]=len(op.attribute)
        checked.graph.node[i].attribute.extend(defaults)
    unbiased_classifiers = {}
    for i, op in enumerate(model.graph.node):
        if op.domain != ML_DOMAIN or op.op_type != "LinearClassifier":
            continue
        count, _, options = ml_linear_attributes(op, f"/graph/node/{i}")
        if any(port == "intercepts" for port, _, _, _ in options):
            continue
        # Upstream infers the class count from the optional bias table. Give
        # its checker a zero table, then restore the actual node attributes.
        if checked is model:
            checked = onnx.ModelProto()
            checked.CopyFrom(model)
        proxy = checked.graph.node[i]
        for index, attribute in enumerate(proxy.attribute):
            if attribute.name == "intercepts":
                del proxy.attribute[index]
                break
        proxy.attribute.append(onnx.helper.make_attribute("intercepts", [0.0] * count))
        unbiased_classifiers[i] = op
    norm_proxies = {}
    validation_domain = "frog.validation.onnx"
    for i, op in enumerate(model.graph.node):
        if op.domain or op.op_type not in ("GroupNormalization", "RMSNormalization"):
            continue
        spec = onnx.defs.get_schema(op.op_type, main_version)
        groups_v18 = op.op_type == "GroupNormalization" and spec.since_version == 18
        rms_v23 = op.op_type == "RMSNormalization" and spec.since_version == 23
        if not (groups_v18 or rms_v23):
            continue
        if checked is model:
            checked = onnx.ModelProto()
            checked.CopyFrom(model)
        if not norm_proxies:
            checked.opset_import.append(onnx.helper.make_opsetid(validation_domain, 1))
        tensor = onnx.helper.make_tensor_type_proto(TensorProto.FLOAT, None).SerializeToString()
        body = onnx.FunctionProto.FromString(spec.get_context_dependent_function(op.SerializeToString(), [tensor] * len(op.input)))
        require(body.node, "operator_schema", f"/graph/node/{i}", "The official normalization function is unavailable.")
        for operation in body.node:
            if rms_v23 and operation.op_type == "Cast" and operation.output[0] == "NormalizedT":
                # ONNX 1.23.2's function casts to X, while its schema ties Y to scale.
                operation.op_type = "CastLike"
                operation.input.append(body.input[1])
                del operation.attribute[:]
            if groups_v18 and operation.op_type == "Cast" and operation.output[0] in ("Epsilon", "ScaleT", "BiasT"):
                # The input may be an unannotated intermediate value.
                operation.op_type = "CastLike"
                operation.input.append(body.input[0])
                del operation.attribute[:]
            if groups_v18 and operation.op_type == "Reshape" and operation.input[1] in ("NewShape", "XShape"):
                operation.attribute.append(onnx.helper.make_attribute("allowzero", 1))
        body.domain = validation_domain
        body.name = f"{op.op_type}{spec.since_version}_{i}"
        norm_proxies[i] = op
        checked.functions.append(body)
        checked.graph.node[i].domain = validation_domain
        checked.graph.node[i].op_type = body.name
    checked, verification_roi = _retired_index_and_resize_verifier(checked, main_version)
    try:
        try:
            _check_with_retired_ml(checked, full_check=True)
            inferred=_infer_without_input_defaults(checked,data_prop=propagate_shapes)
        except shape_inference.InferenceError as error:
            # ONNX 1.23.2's MVN function body hard-codes an f32 epsilon in Add.
            # The operator schema admits f64/f16 and preserves shape and element type.
            mvn=[i for i,n in enumerate(checked.graph.node) if n.op_type=="MeanVarianceNormalization"]
            if not mvn or "op_type:MeanVarianceNormalization" not in str(error) or "inconsistent type tensor(float)" not in str(error):
                raise
            _check_with_retired_ml(checked)
            probe=onnx.ModelProto()
            probe.CopyFrom(checked)
            for i in mvn:
                n=probe.graph.node[i]
                n.op_type="Identity"
                del n.attribute[:]
            _check_with_retired_ml(probe,full_check=True)
            inferred=_infer_without_input_defaults(probe,data_prop=False)
            for i in mvn:inferred.graph.node[i].CopyFrom(checked.graph.node[i])
        if main_version in (1, 2):
            inferred = _infer_historical_outputs(inferred, "GRU", data_prop=propagate_shapes)
        if main_version is not None and main_version < 6:
            inferred = _infer_historical_outputs(inferred, "Tile", data_prop=propagate_shapes)
        if main_version in (9, 10):
            inferred = _infer_historical_outputs(inferred, "Compress", data_prop=propagate_shapes)
        inferred, constrained_squeezes = _constrain_squeeze_ranks(inferred, lower_bounds, data_prop=propagate_shapes)
        if norm_proxies:
            for i, op in norm_proxies.items():
                inferred.graph.node[i].CopyFrom(op)
            for i, function in reversed(tuple(enumerate(inferred.functions))):
                if function.domain == validation_domain:
                    del inferred.functions[i]
            for i, opset in reversed(tuple(enumerate(inferred.opset_import))):
                if opset.domain == validation_domain:
                    del inferred.opset_import[i]
        for i, op in unbiased_classifiers.items():
            inferred.graph.node[i].CopyFrom(op)
        for i, op in enumerate(model.graph.node):
            if _retired_index_and_resize_replacement(op, main_version):
                inferred.graph.node[i].CopyFrom(op)
        if verification_roi is not None:
            for field in (inferred.graph.initializer, inferred.graph.value_info):
                for i, value in reversed(tuple(enumerate(field))):
                    if value.name == verification_roi:
                        del field[i]
        for i,count in borrowed.items():del inferred.graph.node[i].attribute[count:]
        for i in set(markers or ()) | scan_reversal_nodes | scan_permutation_nodes.keys():
            inferred.graph.node[i].CopyFrom(graph.node[i])
        if scan_permutation_nodes:
            for index in reversed(range(len(inferred.functions))):
                if inferred.functions[index].domain == SCAN_PERMUTATION_DOMAIN:
                    del inferred.functions[index]
            for index in reversed(range(len(inferred.opset_import))):
                if inferred.opset_import[index].domain == SCAN_PERMUTATION_DOMAIN:
                    del inferred.opset_import[index]
        if verification_inputs:
            del inferred.graph.input[len(graph.input):]
    except (ValueError, checker.ValidationError, shape_inference.InferenceError) as error:
        raise ImportRefusal("checker", "/graph", str(error)) from error
    if case_joins and main_version is not None and main_version >= 18:
        _check_case_singleton_returns(inferred.graph, markers, *case_joins)
    if not markers:
        _prove_integer_dimensions(inferred, main_version)
    refine_tensor_ranks(inferred.graph, main_version)
    if ML_DOMAIN in opsets:
        try:
            complete_ml_shapes(inferred, opsets)
        except ImportRefusal:
            raise
        except (ValueError, shape_inference.InferenceError) as error:
            raise ImportRefusal("checker", "/graph", str(error)) from error
    reduction_shapes = _reduction_wire_shapes(inferred.graph)
    shapes = model_shapes(inferred, conditional_values, reduction_shapes)
    range_extents = _range_wire_extents(inferred.graph, main_version)
    types = model_types(inferred)
    if detect_regional_range_limits:
        # The expanded ONNX AffineGrid body passes a one-element vector
        # from Split to Range's scalar limit. Keep the conversion explicit.
        adapters = []
        for index, node in enumerate(inferred.graph.node):
            if node.domain or node.op_type != "Range":
                continue
            start, limit, delta = node.input
            if (shapes.get(start) == shapes.get(delta) == () and shapes.get(limit) == (1,)
                    and start in types and types[start] == types.get(limit) == types.get(delta)):
                adapters.append(index)
        if adapters:
            raise _RegionalRangeLimits(adapters)
    map_wires = {name for name, value in graph_declarations(inferred.graph).items() if map_carrier(value)}
    for i, node in enumerate(inferred.graph.node):
        if not (node.domain == ML_DOMAIN and node.op_type in MAP_OPERATIONS):
            require(not map_wires.intersection((*node.input, *node.output)), "map_signature", f"/graph/node/{i}",
                    "This operator does not have a native Map signature.")
    optionals = optional_values(inferred)
    constants = {t.name: t for t in inferred.graph.initializer}
    if any(n.op_type in SPECTRAL_OPS for n in inferred.graph.node):
        for i, n in enumerate(inferred.graph.node):
            if n.op_type == "Constant":
                constants[n.output[0]] = constant_tensor(n, f"/graph/node/{i}")
    graph_inputs = {value.name for value in inferred.graph.input}
    packing_counts = {n.input[1] for n in inferred.graph.node
                      if not n.domain and n.op_type == "Unpack" and len(n.input) == 2} - graph_inputs
    packing_constants = {name: constants[name] for name in packing_counts & constants.keys()}
    for i, n in enumerate(inferred.graph.node):
        if not n.domain and n.op_type == "Constant" and n.output[0] in packing_counts:
            packing_constants[n.output[0]] = constant_tensor(n, f"/graph/node/{i}")
    varying_window_values = set()
    varying_geometry_values = set()
    varying_selection_values = set()
    for i, node in enumerate(inferred.graph.node):
        names = [*node.input, node.output[0]]
        where = f"/graph/node/{i}"
        if markers and i in markers:
            continue
        if any(types.get(value) in COMPLEX_TYPES for value in (*node.input, *node.output)):
            require(not node.domain and (node.op_type in TENSOR_VIEWS or
                    node.op_type in ("Constant", "ReverseSequence", "Reshape", "Unsqueeze", "Slice") or
                    node.op_type in TENSOR_METADATA or node.op_type in SEQUENCES or
                    node.op_type in INDEXED_OPS or node.op_type in RESAMPLING_OPS or node.op_type in RANDOM_LIKE or node.op_type == "BitCast" or
                    node.op_type in ("Tile", "DepthToSpace", "SpaceToDepth", "Where", "Trilu", "Compress", "NonZero", "OneHot", "CenterCropPad", "TensorScatter", "Pad", "Col2Im", "Unique", "Upsample") or
                    node.op_type in ("Identity", "Optional", "OptionalHasElement", "OptionalGetElement")),
                    "type_unavailable", where, "This operation does not accept a complex tensor.")
        if any(types.get(value) in ONNX_FLOAT6_TYPES for value in (*node.input, *node.output)):
            require(node.domain in ("", "ai.onnx") and main_version >= 28 and node.op_type in ONNX_FLOAT6_OPERATORS,
                    "type_unavailable", where, "This operator revision does not admit Float6 tensors.")
        if node.domain == TRAINING_DOMAIN:
            training_optimizer_shapes(node, opsets[TRAINING_DOMAIN], shapes, types, where)
            continue
        if node.op_type == "OptionalGetElement":
            source, = node.input
            output, = node.output
            require(source in shapes and output in shapes and source in types and output in types and
                    (source in optionals or main_version >= 18) and output not in optionals and
                    types[source] == types[output] and (shapes[source] is None) == (shapes[output] is None),
                    "type_unavailable", where, "OptionalGetElement requires the exact native payload type.")
            if shapes[source] is not None:
                require(len(shapes[source]) == len(shapes[output]) and
                        all(a is None or b is None or a == b for a,b in zip(shapes[source], shapes[output])),
                        "shape_unavailable", where, "OptionalGetElement must preserve the payload shape.")
            continue
        if node.op_type in ("Optional", "OptionalHasElement"):
            source = next((name for name in node.input if name), "")
            output = node.output[0]
            if node.op_type == "Optional":
                require(output in optionals and (not source or
                        (source not in optionals and types.get(source) == types[output] and
                         (shapes[source] is None) == (shapes[output] is None))), "type_unavailable", where,
                        "Optional needs a native payload of the declared kind and type.")
                if source and shapes[source] is not None:
                    require(len(shapes[source]) == len(shapes[output]) and
                            all(a is None or b is None or a == b for a, b in zip(shapes[source], shapes[output])),
                            "shape_unavailable", where, "Optional must preserve the payload shape.")
            else:
                require((not source or source in shapes) and output not in optionals and
                        types.get(output) == TensorProto.BOOL and shapes.get(output) == () and
                        (not source or source in optionals or main_version >= 18),
                        "type_unavailable", where, "OptionalHasElement requires an admissible input and a scalar Bool result.")
            continue
        if node.op_type == "Identity" and any(value in optionals for value in names):
            source, = node.input
            result, = node.output
            require(main_version >= 16 and source in optionals and result in optionals and
                    types.get(source) == types.get(result) and shapes[source] == shapes[result],
                    "type_unavailable", where, "Identity must preserve the native Optional payload.")
            continue
        require(not any(value in optionals for value in names), "type_unavailable", where,
                "This operation does not accept a native Optional carrier.")
        conditional_input = (any(v in conditional_values for v in node.input) or
                             (node.op_type == "Identity" and (node.output[0] in conditional_values or
                                                            node.input[0] in varying_geometry_values)))
        if node.op_type == "Constant":
            literal = constant_tensor(node, where)
            output = node.output[0]
            if output not in shapes and output not in types:
                inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(output,literal.data_type,list(literal.dims)))
                shapes[output], types[output] = tuple(literal.dims), literal.data_type
            require(shapes.get(output) == tuple(literal.dims) and types.get(output) == literal.data_type,
                    "constant_declaration", where, "The declared output differs from the literal.")
            continue
        if node.domain == ML_DOMAIN:
            if node.op_type in ML_TENSOR_OPS and any(None in shapes[key] for key in node.input):
                varying_geometry_values.update(key for key in node.output if key)
            continue  # Validated while completing the missing ML shapes.
        if node.op_type in GEOMETRY_OPS:
            validate_window_geometry(node, shapes, types, main_version, where)
            if node.op_type in {"Det", "Einsum"}:
                varying_geometry_values.add(node.output[0])
            continue
        if node.op_type in SELECTION_OPS:
            validate_selection(node, shapes, types, main_version, where, packing_constants)
            if node.op_type in {"Unique", "Pack", "Unpack"}:
                varying_selection_values.update(v for v in node.output if v)
            continue
        if node.op_type in SPECTRAL_OPS:
            check_spectral(node, shapes, types, main_version, where, constants)
            continue
        if node.op_type in RESAMPLING_OPS:
            check_resampling(node, shapes, types, main_version, where)
            continue
        if node.op_type == "Attention":
            check_attention(node, shapes, types, main_version, where)
            continue
        if node.op_type in QUANTIZATION_OPS:
            check_quantization(node,shapes,types,where,main_version)
            if None in shapes[node.output[0]]:
                varying_geometry_values.add(node.output[0])
            continue
        if node.op_type in INDEXED_OPS:
            check_indexed(node,shapes,types,main_version,where)
            continue
        if node.op_type in LOSS_OPS:
            check_loss(node, shapes, types, main_version, where)
            varying_geometry_values.update(v for v in node.output if v)
            continue
        if node.op_type in NORMALIZATION_ACTIVATIONS:
            check_normalization(node,shapes,types,main_version,where)
            continue
        if node.op_type in COMPOSED_FUNCTIONS:
            check_composed(node,shapes,types,main_version,where)
            continue
        if node.op_type in AXIS_INDEX:
            check_axis_index(node,shapes,types,main_version,where)
            continue
        if node.op_type in PREDICATES:
            check_predicate(node,shapes,types,main_version,where)
            if node.op_type == "Identity" and node.input[0] in varying_geometry_values:
                varying_geometry_values.add(node.output[0])
            continue
        if node.op_type in TENSOR_CREATION:
            check_creation(node, shapes, types, main_version, where)
            if node.op_type == "EyeLike":
                varying_geometry_values.add(node.output[0])
            continue
        if node.op_type in SLICE_FAMILY:
            output = node.output[0]
            check_slice_family(node, shapes, types, main_version, where, scan_reversal=i in scan_reversal_nodes)
            if node.op_type == "Slice" and None in shapes[output]:
                varying_window_values.add(output)
            continue
        if node.op_type in REARRANGE_OPERATORS:
            validate_geometry(node,shapes,types,main_version,where)
            if node.op_type == "Tile" or (node.op_type == "ConvTranspose" and None in shapes[node.output[0]]):
                varying_geometry_values.add(node.output[0])
            continue
        if node.op_type in CAST_OPS:
            check_cast(node,shapes,types,main_version,where)
            continue
        if node.op_type == "ImageDecoder":
            check_image_decoder(node, shapes, types, where)
            continue
        if node.op_type in TEXT_OPS:
            check_text(node,shapes,types,where)
            continue
        if node.op_type in SEQUENCES:
            check_sequence(node,shapes,types,where)
            continue
        if node.op_type == "Conv":
            validate_conv(node, shapes, types, where, main_version)
            continue
        if node.op_type in POOL_OPS:
            validate_pool(node,shapes,types,where,main_version)
            continue
        reshape = node.op_type == "Reshape" and main_version >= 5
        dynamic_view = (node.op_type in ("Concat", "Split", "Unsqueeze", "Transpose") or
                        (node.op_type == "Squeeze" and
                         (len(node.input) == 2 and bool(node.input[1]) or node.output[0] in constrained_squeezes
                          or (node.input[0] in gradient_runtime_extents and "axes" in view_attributes(node)))))
        # A Range axis may broadcast into a grid whose rank is known but
        # whose extents come from a different live wire. Native arithmetic
        # checks equal-or-singleton extents when combining the actual arrays.
        range_broadcast = (node.op_type in NUMERIC_BINARY and
                           any(value in range_extents for value in node.input) and
                           all(shapes.get(value) is not None and
                               (None not in shapes[value] or value in conditional_values or value in range_extents)
                               for value in node.input))
        runtime_arithmetic = main_version >= 8 and node.op_type in FEATURE_ARITHMETIC
        if any(v in shapes and (shapes[v] is None or (None in shapes[v] and not
               (dynamic_view or (reshape and v == node.input[0]) or
                (v in gradient_runtime_extents and node.op_type in REDUCTIONS | {"Expand"}) or
                node.op_type in MATRIX_PRODUCTS | DYNAMIC_POINTWISE or range_broadcast or
                (node.op_type == "Gather" and
                 (node.output[0] in loop_extents or v in variable_broadcast_values)) or
                node.op_type in ("BatchNormalization", "Pad") or runtime_arithmetic or
                (v in conditional_values and main_version >= 7 and
                 (node.op_type in NUMERIC_BINARY or node.op_type in ("Concat", "Transpose"))) or
                (v in reduction_shapes and node.op_type in REDUCTION_SHAPE_PRESERVING | REDUCTIONS) or
                (v in varying_selection_values and node.op_type in REDUCTIONS) or
                (v in range_extents and node.output[0] in range_extents))))
               for v in node.input if v):
            raise ImportRefusal("shape_unavailable",where,"This operation requires fixed tensor extents.")
        if node.op_type in TENSOR_MATH or (main_version <= 6 and node.op_type in HISTORICAL_POINTWISE):
            validate_math(node,onnx.defs.get_schema(node.op_type,main_version,""),shapes,types,where,inferred)
            continue
        if node.op_type in TENSOR_VIEWS:
            version = SCAN_PERMUTATION_OPSET if i in scan_permutation_nodes else main_version
            validate_view(node,onnx.defs.get_schema(node.op_type,version,""),shapes,types,where,inferred)
            continue
        if node.op_type in PAD_BATCH:
            validate_pad_batch(node, onnx.defs.get_schema(node.op_type, main_version, ""), shapes, types, where, inferred)
            # Pad fixes the rank even when the wired margins determine the extents at Run.
            if node.op_type == "Pad" and None in shapes[node.output[0]]:
                varying_window_values.add(node.output[0])
            continue
        if node.op_type=="PRelu":
            x,slope=node.input
            require(x in shapes and slope in shapes and types[x]==types[slope],"type_unavailable",where,"Input and slope must have the same leaf type.")
            data_shape, param=shapes[x],shapes[slope]
            schema = onnx.defs.get_schema("PRelu", main_version, "")
            require_compact_schema_type(schema, 0, types[x], where)
            rev = schema.since_version
            if rev<=6:
                require(param in ((),(1,)) or (len(data_shape)>=2 and param==(data_shape[1],)),
                        "broadcast_unavailable",where,"Historical PRelu expects a singleton or one slope per channel.")
            else:
                require(len(param)<=len(data_shape) and all(b==1 or b==a for a,b in zip(reversed(data_shape),reversed(param))),
                        "broadcast_unavailable",where,"The slope cannot expand the data shape.")
        if node.op_type in AXIS_NORMALIZATIONS:
            dimensions = shapes.get(node.input[0])
            require(dimensions, "shape_unavailable", where, "Axis normalization requires a known positive input rank.")
            rank = len(dimensions)
            revision=onnx.defs.get_schema(node.op_type,main_version,"")
            axis=next((a.i for a in node.attribute if a.name=="axis"),revision.attributes["axis"].default_value.i)
            require(-rank<=axis<rank,"normalization_axis",where,"Axis is outside the input rank.")
        if node.op_type in UNARY_TILES or node.op_type in NATIVE_ELEMENTWISE or node.op_type in AXIS_NORMALIZATIONS:
            src, dst = node.input[0], node.output[0]
            leaf=types.get(src)
            compact_activation = (leaf in COMPACT_FLOAT_TYPES and
                                  (node.op_type in AXIS_NORMALIZATIONS | {"Elu"} or
                                   (node.op_type in NATIVE_ELEMENTWISE and
                                    node.op_type != "PRelu")))
            exact_unary = node.op_type in {"Abs", "Sign"} and leaf in ONNX_ARITHMETIC_TYPES
            exact_negation_or_relu = node.op_type in {"Neg", "Relu"} and leaf in SIGNED_INTEGER_TYPES
            if compact_activation or exact_unary or exact_negation_or_relu:
                schema = onnx.defs.get_schema(node.op_type, main_version, "")
                require_compact_schema_type(schema, 0, leaf, where)
            prelu = node.op_type == "PRelu" and leaf in {
                TensorProto.FLOAT16, TensorProto.BFLOAT16, TensorProto.INT32, TensorProto.INT64,
                TensorProto.UINT32, TensorProto.UINT64,
            }
            require(compact_activation or exact_unary or exact_negation_or_relu or prelu or leaf in (TensorProto.FLOAT, TensorProto.DOUBLE),
                    "type_unavailable", where, "Expected a supported native input for this elementwise operation.")
            require(src in shapes,"shape_unavailable",where,"Missing input shape.")
            if dst not in shapes and dst not in types:
                inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(dst,leaf,shapes[src]))
                shapes[dst],types[dst]=shapes[src],leaf
            actual = shapes.get(dst)
            expected = shapes[src]
            compatible = (node.op_type in DYNAMIC_POINTWISE and actual is not None
                          and len(actual) == len(expected) and all(a is None or b is None or a == b
                              for a, b in zip(actual, expected)))
            require(types.get(dst) == leaf and (actual == expected or compatible), "shape_unavailable", where,
                    "Elementwise result must preserve the input type and shape.")
            continue
        if node.op_type in ("Reshape", "Unsqueeze"):
            src, dst = node.input[0], node.output[0]
            schema = onnx.defs.get_schema(node.op_type, main_version, "")
            if node.op_type == "Reshape" and schema.since_version == 1:
                require(src in types and shapes.get(src) is not None and None not in shapes[src],
                        "shape_unavailable", where, "Historical Reshape needs fixed input extents.")
                leaf = types[src]
                expected = historical_reshape_dimensions(shapes[src], view_attributes(node)["shape"], where)
                require(f"tensor({TensorProto.DataType.Name(leaf).lower()})" in
                        schema.type_constraints[0].allowed_type_strs,
                        "type_unavailable", where, "Unsupported historical Reshape element type.")
                require(types.get(dst) == leaf and shapes.get(dst) == expected, "shape_unavailable", where,
                        "Declared output disagrees with the historical Reshape dimensions.")
                continue
            require(all(v in shapes and v in types for v in names), "shape_unavailable", where,
                    "Tensor shape connectors require a declared rank and an available FROG carrier.")
            leaf = types[src]
            require(types[dst] == leaf and f"tensor({TensorProto.DataType.Name(leaf).lower()})" in
                    schema.type_constraints[0].allowed_type_strs, "type_unavailable", where,
                    "The shape operation must preserve an admitted data type.")
            if len(node.input) == 2:
                param = node.input[1]
                scalar_axes = node.op_type == "Unsqueeze" and schema.since_version == 13 and shapes[param] == ()
                require(types[param] == TensorProto.INT64 and
                        (scalar_axes or shapes[param] is not None and len(shapes[param]) == 1), "type_unavailable", where,
                        "The dimensions or axes input must be an I64 vector.")
                count = 1 if scalar_axes else shapes[param][0]
            else:
                axes = node.attribute[0].ints
                count = len(axes)
                require(shapes[src] is not None and shapes[dst] is not None, "shape_unavailable", where,
                        "Historical Unsqueeze needs known input and output ranks.")
                rank = len(shapes[dst])
                normalized = [a + rank if a < 0 else a for a in axes]
                require(len(set(normalized)) == count and all(0 <= a < rank for a in normalized)
                        and (schema.since_version >= 11 or all(a >= 0 for a in axes)),
                        "shape_unavailable", where, "Invalid historical Unsqueeze axes.")
                source_axes = iter(shapes[src])
                require(rank == len(shapes[src]) + count, "shape_unavailable", where,
                        "Result rank differs from the historical Unsqueeze axes.")
                expected = tuple(1 if axis in normalized else next(source_axes) for axis in range(rank))
                require(same_known_extents(expected, shapes[dst]), "shape_unavailable", where,
                        "Result dimensions differ from the historical Unsqueeze axes.")
            data_shape, output_shape = shapes[src], shapes[dst]
            require(count is not None and data_shape is not None and output_shape is not None,
                    "shape_unavailable", where, "Data rank, result rank and the dimension vector length must be known.")
            expected_rank = count if node.op_type == "Reshape" else len(data_shape) + count
            require(len(output_shape) == expected_rank, "shape_unavailable", where,
                    "Result rank differs from the shape operation.")
            if node.op_type == "Unsqueeze" and (None in data_shape or None in output_shape):
                require(_singleton_axes_compatible(data_shape, output_shape), "shape_unavailable", where,
                        "Unsqueeze must preserve the order of the input axes and insert singleton axes.")
                continue
            # The native shape primitive checks the actual element count and result rank.
            require((reshape and (None in data_shape or None in output_shape)) or
                    (None not in output_shape and math.prod(output_shape) == math.prod(data_shape)),
                    "shape_unavailable", where, "Result element count differs from the shape operation.")
            continue
        require(all(v in shapes and v in types for v in names), "shape_unavailable", where,
                "An input or output has no fully inferred tensor declaration.")
        input_shapes = [shapes[v] for v in node.input]
        if node.op_type in NUMERIC_BINARY:
            leaf = types[names[0]]
            require(leaf in ONNX_ARITHMETIC_TYPES and all(types[v] == leaf for v in names),
                    "type_unavailable", where, f"{node.op_type} requires matching supported numeric tensors.")
            if leaf in COMPACT_FLOAT_TYPES:
                require_compact_schema_type(onnx.defs.get_schema(node.op_type, main_version, ""), 0, leaf, where)
            rank = max(map(len, input_shapes))
            left, right = [(1,) * (rank - len(s)) + s for s in input_shapes]
            expected = []
            common_range = (node.output[0] in range_extents and
                            range_extents.get(names[0]) == range_extents.get(names[1]))
            variable_broadcast = (range_broadcast or any(value in variable_broadcast_values for value in node.input)
                                  or runtime_arithmetic and any(None in shape for shape in input_shapes))
            for a, b in zip(left, right):
                if variable_broadcast and (a is None or b is None):
                    known = b if a is None else a
                    expected.append(None if known == 1 else known)
                    continue
                require(a is not None or b is not None or names[0] == names[1] or common_range,
                        "broadcast_unavailable", where, "Independent varying dimensions need a common extent.")
                require(a == b or a == 1 or b == 1, "broadcast_unavailable", where, f"Incompatible {node.op_type} dimensions.")
                expected.append(b if a == 1 else a)
            result = shapes[node.output[0]]
            declared_loop_result = (node.output[0] in loop_extents or variable_broadcast) and len(expected) == len(result) and all(
                dim is None or dim == declared for dim, declared in zip(expected, result))
            require(tuple(expected) == result or declared_loop_result or
                    runtime_arithmetic and variable_broadcast and same_known_extents(result, expected),
                    "shape_unavailable", where,
                    "The declared result differs from the ONNX broadcast shape.")
            continue
        require(all(types[v] == TensorProto.BOOL for v in names), "type_unavailable", where,
                "Logical native operations require BOOL tensors.")
        require(all(len(s)<=1 and all(1<=n<=64 for n in s) for s in input_shapes), "shape_unavailable", where,
                "Native logical gates accept scalar or rank-one BOOL of length 1 through 64.")
        arrays = {s for s in input_shapes if s}
        require(len(arrays) <= 1, "broadcast_unavailable", f"/graph/node/{i}",
                f"Shapes {input_shapes} need tensor-to-tensor broadcasting; the covered native profile supports equal rank-1 shapes or scalar-to-array broadcasting only.")
        expected = next(iter(arrays), ())
        require(shapes[node.output[0]] == expected, "shape_unavailable", f"/graph/node/{i}",
                "The inferred result shape differs from the exact native Boolean operation.")
    return inferred


def model_types(model):
    def leaf(v):
        carrier = map_carrier(v.type)
        if carrier is not None:
            return carrier.value
        sequence = sequence_descriptor(v)
        return sequence.elem_type if sequence is not None else v.type.tensor_type.elem_type

    types = {v.name: leaf(v)
             for group in (model.graph.input, model.graph.output, model.graph.value_info)
             for value in group for v in (unwrapped_value(value),)}
    types.update({t.name: t.data_type for t in model.graph.initializer})
    return types


def numeric_widget(prototypes, role, leaf, shape, ident, default):
    item = copy.deepcopy(prototypes["numeric_" + role])
    item["valueType"] = leaf
    is_complex = leaf in COMPLEX_REPRESENTATION
    type_name, representation = (COMPLEX_REPRESENTATION[leaf] if is_complex
                                 else (NUMERIC_NAMES[leaf], NUMERIC_NAMES[leaf].lower()))
    item["props"].update({"data_type.representation": leaf, "data_type.named_numeric_size": type_name,
                          "representation.kind": representation})
    if is_complex:
        item["props"].pop("value", None)
        item["state"].pop("value", None)
        item["state"].update(initial_value="0+0i", numeric_value_present=True)
    item["props"].pop("data.default", None)
    if leaf=="f8e8m0":
        item["state"]["value"]=item["props"]["value"]=2.0**-127
    if not shape and is_complex:
        item["state"]["initial_value"] = complex_lexeme(default) if default is not None else "0+0i"
        return item, leaf
    if not shape:
        item["state"]["value"] = default if default is not None else (2.0**-127 if leaf=="f8e8m0" else 0)
        item["props"]["value"] = item["state"]["value"]
        return item, leaf
    array = copy.deepcopy(prototypes["boolean_array"])
    array["classId"] = "frog.widgets.array_" + role
    rank = len(shape)
    array["valueType"] = f"frog.array<{leaf},rank={rank}>"
    item.update(id=ident + ".element", label="")
    item["props"]["label.visible"] = False
    item["bounds"].update(x=0, y=0)
    props = array["props"]
    props.update({"dimensions.allow_resize": False, "dimensions.rank": rank, "dimensions.shape": list(shape),
                  "element.role": role, "element.class_id": item["classId"], "element.template": item,
                  "element.value_type": leaf, "viewport.first_indices": [0] * rank, "viewport.visible_counts": [1] * rank})
    if default is not None:
        import numpy as np
        props["elements"] = [{"indices": list(index), "kind": "number",
                              "value": complex_lexeme(v) if is_complex else v.item()}
                             for index, v in np.ndenumerate(np.asarray(default).reshape(shape))]
    return array, f"array<{leaf},rank={rank}>" if rank > 1 else f"array:{leaf}"

def sequence_widget(prototypes, role, leaf, ident):
    def array_of_boolean(widget_id):
        array = copy.deepcopy(prototypes["boolean_array"])
        array["classId"] = "frog.widgets.array_" + role
        props = array["props"]
        element = copy.deepcopy(prototypes["boolean_" + role])
        element.update(id=widget_id + ".element", label="")
        element["props"]["label.visible"] = False
        props.update({"element.template": element, "element.class_id": element["classId"],
                      "element.role": role, "element.value_type": "bool"})
        return array

    fields = []
    for order, (label, element) in enumerate((("shape", "u32"), ("data", leaf))):
        field_id = f"{ident}.element.{label}"
        if element == "bool":
            array = array_of_boolean(field_id)
        elif element == "string":
            array, _ = text_widget(prototypes, role, (0,), field_id, None)
        else:
            array, _ = numeric_widget(prototypes, role, element, (0,), field_id, None)
        array.update(id=field_id, label=label, role=role, bounds=bounds(10, 21 + 70 * order, 172, 58))
        array["props"].update({"dimensions.allow_resize": True, "dimensions.shape": [0], "label.visible": True,
                               "elements": []})
        fields.append({"field_id": label, "technical_name": label, "logical_order": order, "widget": array})
    cluster = {
        "id": ident + ".element", "role": role, "label": "", "classId": "frog.widgets.cluster_" + role,
        "valueType": f"cluster:array:u32|array:{leaf}", "bounds": bounds(0, 0, 192, 162),
        "props": {"cluster.elements": fields, "cluster.next_field_serial": "2",
                  "cluster.padding": 8, "cluster.auto_sizing": "none", "label.visible": False},
    }
    array = copy.deepcopy(prototypes["boolean_array"])
    array.update(classId="frog.widgets.array_" + role, valueType=f"frog.array<{cluster['valueType']},rank=1>",
                 bounds=bounds(0, 0, 248, 170))
    array["props"].update({"dimensions.rank": 1, "dimensions.shape": [0], "dimensions.allow_resize": True,
                           "element.template": cluster, "element.class_id": cluster["classId"],
                           "element.value_type": cluster["valueType"], "element.role": role,
                           "element.cell_width": 192, "element.cell_height": 162, "elements": []})
    return array, sequence_carrier(leaf)

def convert(model, digest, language="en"):
    if isinstance(model,NativeTensorGraph):
        return _convert_flat_model(model.model,digest,language,resources=model)
    if isinstance(model,CompactGraph):
        return _installed_module('import_onnx_tensor_graph').draft(model,compact,digest,language)
    if isinstance(model, ConditionalImport):
        return _convert_flat_model(model.flat, digest, language, model)
    if isinstance(model, GradientImport):
        draft, receipt = _convert_flat_model(model.flat, digest, language, model.regional, model.runtime_extents)
        for record in (*receipt["objects"], *receipt["initializers"], *receipt["transformations"]):
            fields = record["source"].split("/", 4)
            if len(fields) >= 4 and fields[1:3] == ["graph", "node"] and fields[3].isdigit():
                source, generated = model.origins[int(fields[3])]
                suffix = "/" + fields[4] if len(fields) == 5 else ""
                if generated is None:
                    record["source"] = source + suffix
                else:
                    record.update(source=source + f"/derivative/{generated}" + suffix,
                                  original_source=source, source_operator="Gradient",
                                  source_domain=TRAINING_DOMAIN, source_opset=1)
        receipt["compatibility"] = describe(model)
        return draft, receipt
    return _convert_flat_model(model, digest, language)


def _convert_flat_model(model, digest, language, projection=None, runtime_extents=frozenset(), resources=None):
    layout_started = time.perf_counter()
    graph = model.graph
    opsets = {entry.domain: entry.version for entry in model.opset_import}
    main_version = opsets.get('')
    source_opsets = opsets
    if projection and any(item.domain == FLEX_DOMAIN for item in projection.original.opset_import):
        source_opsets = {item.domain: item.version for item in projection.original.opset_import}
    opset_summary = ', '.join(f'{key or "ai.onnx"} opset {version}' for key, version in source_opsets.items())
    title = graph.name or "ONNX Boolean graph"
    require(title.isprintable(), "name_unavailable", "/graph/name", "Expected a printable graph title.")
    inputs = {v.name for v in graph.input}
    initial = {}
    shapes = (graph.input, graph.output, graph.value_info)
    tensor_names = [item.name for group in shapes for item in group]
    tensor_names.extend(name for operation in graph.node for name in operation.output)
    note_width = 210
    lane_height = 110
    first_row = 96
    operations_x = 270
    shapes_by_name = resources.shapes if resources else model_shapes(
        model, projection.conditional_values if projection else runtime_extents)
    types_by_name = model_types(model)
    typed = graph_declarations(graph)
    maps = {name: carrier for name, value in typed.items() if (carrier := map_carrier(value)) is not None}
    optionals = optional_values(model)
    markers = _structure_markers(projection) if projection and optionals else frozenset()

    def historical_alignment(op):
        if main_version is None or op.domain:
            return None
        if op.op_type in ("Equal","Greater","Less","And","Or","Xor") and main_version < 7:
            attrs = {a.name:a.i for a in op.attribute}
            if not attrs.get("broadcast"): return None
            a,b = (shapes_by_name[v] for v in op.input)
            if math.prod(b)==1 and len(b)>len(a): return (1,)*len(a)
            if math.prod(b)==1: return None
            axis=attrs.get("axis",len(a)-len(b))
            padded=(1,)*axis+b+(1,)*(len(a)-len(b)-axis)
            return padded if padded != (1,)*(len(a)-len(b))+b else None
        if op.op_type=="PRelu" and onnx.defs.get_schema("PRelu",main_version,"").since_version<=6:
            data,slope=(shapes_by_name[v] for v in op.input)
            if len(data)>2 and len(slope)==1 and slope[0]!=1:
                return (1,)+slope+(1,)*(len(data)-2)
            return () if not data and slope==(1,) else None
        if main_version > 6 or op.op_type not in HISTORICAL_POINTWISE: return None
        left, right = (shapes_by_name[v] for v in op.input)
        aligned = historical_rhs_shape(left, right, view_attributes(op), "/graph/node")
        return aligned if aligned != (1,) * (len(left) - len(right)) + right else None

    depth = {v.name: 0 for v in graph.input}
    depth.update({v.name: 0 for v in graph.initializer})
    layers = {}
    for op in graph.node:
        extra_levels = 2 if historical_alignment(op) is not None else 0
        if uses_split_v1_lengths(op, main_version):
            extra_levels = 4
        elif op.op_type == "Tile" and main_version < 6:
            extra_levels = 6
        level = 1 + extra_levels + max((depth[v] for v in op.input if v), default=0)
        for value in op.output:
            if value: depth[value] = level
        layers.setdefault(level, []).append(op)
    output_x = operations_x + 132 * max(layers, default=0) + 80
    last_row = first_row + lane_height * (min(len(graph.node), len(inputs)) - 1)
    nodes, edges, widgets, mapping, transformations = [], [], [], [], []
    producers = {}
    prototypes = json.loads(Path(__file__).with_name("Import-WidgetPrototypes.json").read_text(encoding="utf-8"))
    positions = {v.name: first_row + lane_height * i for i, v in enumerate(graph.input)}
    for i, v in enumerate(graph.initializer):
        positions.setdefault(v.name, first_row + lane_height * (len(inputs) + i))
    for level, group in (() if resources else layers.items()):
        group.sort(key=lambda op: ((sum(positions[v] for v in op.input if v) / sum(bool(v) for v in op.input) if any(op.input) else first_row), list(graph.node).index(op)))
        previous, gap = 0, 90
        for op in group:
            target = (sum(positions[v] for v in op.input if v) / sum(bool(v) for v in op.input) if any(op.input) else first_row)
            previous = max(first_row, target, previous + gap)
            gap = max(90, 52 + 18 * len(op.input)) if op.op_type == "FeatureVectorizer" else 90
            for value in op.output:
                if value:
                    positions[value] = previous
    if resources:
        positions.update(dict.fromkeys(shapes_by_name,first_row))
    # Different values from a multi-output node can share a source lane.
    # Give their distinct indicator terminals separate lanes in that column.
    output_rows = {}
    next_output_row = first_row
    for value in sorted(graph.output, key=lambda value: positions[value.name]):
        y = max(next_output_row, positions[value.name])
        output_rows[value.name] = y
        next_output_row = y + lane_height
    layout_ms = (time.perf_counter() - layout_started) * 1000

    def node(ident, kind, location, layout, **properties):
        nodes.append({"id": ident, "kind": kind, "layout": layout, **properties})
        mapping.append({"frog_id": ident, "source": location})

    def link(value, target, port, location):
        source, out = producers[value]
        ident = stable_id("wire", target + "/" + port)
        edge = {"id": ident, "from": {"node": source, "port": out},
                "to": {"node": target, "port": port}}
        # Long source identities are retained in the mapping, not repeated as
        # overlapping painted labels on every internal wire.
        edges.append(edge)
        mapping.append({"frog_id": ident, "source": location, "onnx_value": value,
                        "type": TensorProto.DataType.Name(types_by_name[value]), "sequence": shapes_by_name[value] is None, "shape": shapes_by_name[value]})
        if value in maps:
            mapping[-1].update(type=maps[value].canonical, sequence=maps[value].sequence)
        if value in optionals:
            mapping[-1]["optional"] = True

    def derived_wire(origin, out, target, port, location, leaf, shape, reason="historical_axis"):
        ident = stable_id("wire", target + "/" + port)
        edges.append({"id": ident, "from": {"node": origin, "port": out}, "to": {"node": target, "port": port}})
        mapping.append({"frog_id": ident, "source": location, "derived": reason,
                        "type": leaf, "shape": list(shape)})

    def align_right(value, operation, dims, x, y, location):
        reshape = stable_id("align", operation)
        layout = bounds(x - 118, y + 50, 72, max(54, 22 * (len(dims) + 1)))
        if dims:
            node(reshape, "primitive", location, layout, type="frog.studio.array.reshape",
                 reshape_array_dimensions=len(dims), label="Reshape", label_visible=True)
            data_port, projection = "array", "reshape_for_historical_axis"
        else:
            node(reshape, "primitive", location, layout, type=OPERATIONS["Squeeze"][0],
                 reshape_array_dimensions=0, label="Squeeze", label_visible=True)
            data_port, projection = "data", "squeeze_for_historical_axis"
        mapping[-1].update(derived="historical_axis", shape=list(dims), onnx_value=value)
        link(value, reshape, data_port, location)
        for i, size in enumerate(dims):
            dimension = stable_id("extent", operation + "/" + str(i))
            node(dimension, "primitive", location, bounds(x - 178, y + 86 + 32 * i, 42, 24),
                 type="frog.studio.numeric.numeric_constant", value_type="i32", text=str(size))
            port = "dimension_size" if i == 0 else "input_" + str(i + 2)
            derived_wire(dimension, "value", reshape, port, location, "INT32", ())
        transformations.append({"source": location, "onnx_value": value, "opset": main_version,
                                "operation": projection, "frog_node": reshape,
                                "original_shape": list(shapes_by_name[value]), "aligned_shape": list(dims)})
        return reshape

    def checked_historical_integer(value, key_prefix, location, x, y, invalid_value, invalid_label, reason):
        dimensions = shapes_by_name[value]
        float_type = types_by_name[value]
        changes = (
            ("integer", "frog.core.tensor.cast.v1", "To I64", {"value_type": "i64"}),
            ("round_trip", "frog.core.tensor.cast.v1", "To source type", {"value_type": CAST_TYPES[float_type]}),
            ("exact", "frog.core.tensor.equal.v1", "Exact length?", {}),
            ("checked", "frog.core.tensor.where.v1", "Checked lengths", {}),
        )
        adapters = {}
        for index, (key, definition, label, configuration) in enumerate(changes):
            adapter = stable_id(reason, key_prefix + "/" + key)
            node(adapter, "primitive", location, bounds(x - (4 - index) * 132, y, 56, 38),
                 type=definition, label=label, label_visible=True, **configuration)
            adapters[key] = adapter
        integer, round_trip, exact, checked = adapters.values()
        # A cast alone truncates fractions and converts nonfinite or
        # out-of-range values to zero. A failed round trip selects a sentinel.
        invalid = stable_id(reason, key_prefix + "/invalid")
        emit_literal(invalid, location, onnx.helper.make_tensor(invalid_label.lower(), TensorProto.INT64,
                                                               [], [invalid_value]),
                     y + 56, None, invalid_label, x - 222)
        link(value, integer, "data", location)
        derived_wire(integer, "result", round_trip, "data", location, "INT64", dimensions, reason)
        link(value, exact, "data", location)
        derived_wire(round_trip, "result", exact, "other", location,
                     TensorProto.DataType.Name(float_type), dimensions, reason)
        derived_wire(exact, "result", checked, "condition", location, "BOOL", dimensions, reason)
        derived_wire(integer, "result", checked, "data", location, "INT64", dimensions, reason)
        derived_wire(invalid, "value", checked, "other", location, "INT64", (), reason)
        transformations.append({"source": location, "onnx_value": value, "opset": main_version,
                                "operation": reason, "frog_node": checked})
        return checked

    def wire_split_v1_lengths(value, target, output, location):
        reason = "split_v1_checked_lengths"
        x = operations_x + 132 * (depth[output] - 1)
        checked = checked_historical_integer(value, output, location, x, positions[output] + 58,
                                             -1, "Invalid length", reason)
        derived_wire(checked, "result", target, "sizes", location, "INT64", shapes_by_name[value], reason)

    def wire_tile_v1(operation, target, output, path):
        data, tiles, axis = operation.input
        rank = len(shapes_by_name[data])
        x = operations_x + 132 * (depth[output] - 1)
        y = positions[output]
        reason = "tile_v1_repeat_vector"
        scatter = stable_id(reason, output + "/repeats")
        ones = stable_id(reason, output + "/ones")
        node(scatter, "primitive", path, bounds(x - 132, y + 95, 56, 38),
             type=OPERATIONS["ScatterElements"][0], label="Repeat vector", label_visible=True)
        emit_literal(ones, path, onnx.helper.make_tensor("repeats", TensorProto.INT64, [rank], [1] * rank),
                     y + 44, None, "Repeats", x - 245)
        derived_wire(ones, "value", scatter, "data", path, "INT64", (rank,), reason)
        for index, (value, port, sentinel, label) in enumerate((
                (tiles, "updates", -1, "Invalid count"), (axis, "indices", rank, "Invalid axis")), 1):
            location = f"{path}/input/{index}"
            lane = y + 62 + 92 * index
            key = output + "/" + port
            checked = checked_historical_integer(value, key, location, x - 264, lane, sentinel, label, reason)
            if not shapes_by_name[value]:
                expand = stable_id(reason, key + "/vector")
                dim = stable_id(reason, key + "/dimension")
                node(expand, "primitive", location, bounds(x - 262, lane, 48, 34),
                     type=OPERATIONS["Unsqueeze"][0], reshape_array_dimensions=1, label="Unsqueeze", label_visible=True)
                emit_literal(dim, location, onnx.helper.make_tensor("axis", TensorProto.INT64, [1], [0]),
                             lane + 40, None, "Axis", x - 272)
                derived_wire(checked, "result", expand, "data", location, "INT64", (), reason)
                derived_wire(dim, "value", expand, "axes", location, "INT64", (1,), reason)
                checked = expand
            derived_wire(checked, "result", scatter, port, location, "INT64", (1,), reason)
        link(data, target, "data", path + "/input/0")
        derived_wire(scatter, "result", target, "repeats", path, "INT64", (rank,), reason)

    panel_next_y = {"control": 90, "indicator": 90}

    def widget(value, role, index, default=None):
        source = f"/graph/{'input' if role == 'control' else 'output'}/{index}"
        ident = stable_id(role, value)
        terminal = ident + "-value"
        note = UI[language][2 if role == "control" else 3] + value
        # Logical diagram lanes leave space for the native comments.
        x, y = ((120, first_row + lane_height * index) if role == "control"
                else (output_x, output_rows[value]))
        px, py = (40 if role == "control" else 340), panel_next_y[role]
        shape = shapes_by_name[value]
        tensor_shape = None if shape is None else tuple(0 if d is None else d for d in shape)
        element_type = types_by_name[value]
        leaf = DRAWABLE_NUMERIC.get(element_type) or COMPLEX_TYPES.get(element_type)
        if value in maps:
            declaration, terminal_type = native_map_widget(prototypes, role, maps[value], ident)
            declaration["bounds"].update(x=px, y=py)
        elif shape is None:
            leaf = TENSOR_TYPES[element_type]
            declaration, terminal_type = sequence_widget(prototypes, role, leaf, ident)
        elif types_by_name[value]==TensorProto.STRING:
            leaf="string"
            declaration,terminal_type=text_widget(prototypes,role,tensor_shape,ident,default)
        elif leaf:
            declaration, terminal_type = numeric_widget(prototypes, role, leaf, tensor_shape, ident, default)
        else:
            declaration = copy.deepcopy(prototypes["boolean_array" if tensor_shape else "boolean_" + role])
            terminal_type = "array:bool" if tensor_shape else "bool"
        declaration.update(id=ident, role=role, label=value)
        declaration["props"].pop("data.default", None)
        declaration["props"].update({"label.visible": True, "caption.independent": True,
                                     "caption.text": note, "caption.visible": False})
        if leaf:
            declaration["bounds"] = bounds(px, py, declaration["bounds"]["width"], declaration["bounds"]["height"])
        elif tensor_shape:
            declaration["classId"] = "frog.widgets.array_" + role
            declaration["bounds"] = bounds(px, py, 182, 80)
            props = declaration["props"]
            props.update({"dimensions.allow_resize": False, "dimensions.shape": list(tensor_shape),
                          "element.role": role, "element.class_id": "frog.widgets.boolean_" + role,
                          "elements": [{"indices": [i], "value": bool(v)} for i, v in enumerate(default or [False] * tensor_shape[0])]})
            if len(tensor_shape)>1 or not all(1 <= dim <= 64 for dim in tensor_shape):
                import numpy as np
                rank=len(tensor_shape)
                declaration["valueType"]=f"frog.array<bool,rank={rank}>"
                terminal_type=f"array<bool,rank={rank}>" if rank>1 else "array:bool"
                values=np.zeros(tensor_shape,dtype=bool) if default is None else np.asarray(default,dtype=bool).reshape(tensor_shape)
                props.update({"dimensions.rank":rank,"viewport.first_indices":[0]*rank,"viewport.visible_counts":[1]*rank,
                              "element.value_type":"bool","elements":[{"indices":list(index),"value":bool(cell)} for index,cell in np.ndenumerate(values)]})
            props["element.template"].update(id=ident+".element", role=role, classId="frog.widgets.boolean_" + role)
        else:
            declaration["bounds"] = bounds(px, py, declaration["bounds"]["width"], declaration["bounds"]["height"])
            declaration.setdefault("state", {})["value"] = bool(default)
            declaration["props"]["value"] = bool(default)
        if shape is not None and any(d is None for d in shape):
            declaration["props"]["dimensions.allow_resize"]=True
        if value in optionals:
            present = copy.deepcopy(prototypes["boolean_" + role])
            present.update(id=ident + ".present", role=role, label="present")
            present["props"].update({"label.visible": True, "value": False})
            present["bounds"].update(x=10, y=18)
            declaration.update(id=ident + ".payload", label="value")
            declaration["bounds"].update(x=10, y=65)
            fields = [
                {"field_id": field, "technical_name": field, "logical_order": order, "widget": item}
                for order, (field, item) in enumerate((("element1", present), ("element2", declaration)))
            ]
            width = max(present["bounds"]["width"], declaration["bounds"]["width"]) + 20
            height = declaration["bounds"]["height"] + 75
            declaration = {
                "id": ident, "role": role, "label": value, "classId": "frog.widgets.cluster_" + role,
                "valueType": f"cluster:bool|{declaration['valueType']}", "bounds": bounds(px, py, width, height),
                "props": {"cluster.elements": fields, "cluster.next_field_serial": "2",
                          "cluster.padding": 8, "cluster.auto_sizing": "none", "label.visible": True,
                          "caption.independent": True, "caption.text": note, "caption.visible": False},
            }
            if terminal_type.startswith("array:"):
                terminal_type = f"array<{terminal_type.split(':', 1)[1]}>"
            terminal_type = optional_carrier(terminal_type)
        panel_next_y[role] = py + max(100, declaration["bounds"]["height"] + 30)
        declaration["props"]["data.default"] = json.dumps(copy.deepcopy(declaration), ensure_ascii=False)
        widgets.append(declaration)
        node(terminal, "widget_value", source, bounds(x, y, 66.3, 29.75), type=terminal_type, widget=ident)
        node(terminal + "-note", "comment", source, bounds(x, y + 35, note_width, 32), hidden=True,
             text=note, comment_auto_size=False, vertical_arrangement="none",
             font={"family": "", "style": "plain", "point_size": 15,
                   "use_default_size": True, "geometry_initialized": False})
        mapping[-2].update(onnx_value=value, type=TensorProto.DataType.Name(types_by_name[value]),
                           shape=None if tensor_shape is None else list(tensor_shape), widget=ident, suggestion=note)
        if shape is None:
            mapping[-2]["sequence"] = True
        if value in optionals:
            mapping[-2]["optional"] = True
        if role == "control":
            producers[value] = (terminal, "value")
            mapping[-2]["default_origin"] = "initializer" if value in initial else "editor_placeholder"
        else:
            link(value, terminal, "value", source)

    def emit_literal(ident, path, tensor, y, output, label=None, x=120):
        native = TENSOR_TYPES[tensor.data_type]
        arr = tensor_array(tensor)
        is_complex = native in COMPLEX_REPRESENTATION

        def editor_literal(value):
            if is_complex:
                return complex_lexeme(value)
            return utf8_text(value) if native == "string" else str(value.item()).lower()
        title = output if label is None else label
        payload = tensor_resource(arr,native,resources.resources) if resources else None
        if tensor.dims:
            sizes = list(tensor.dims)
            kind = "frog.studio.numeric.numeric_array_constant"
            if label is not None:
                preset = "boolean" if native == "bool" else "double_precision" if native.startswith("f") else "integer"
                kind = "frog.studio.array.other_constants." + preset
            if native=="string":kind="frog.studio.string.string_array_constant"
            node(ident, "primitive", path, bounds(x - 20, y, 130, 60),
                 type=kind, value_type=native,
                 label=title, label_visible=True,
                 array_constant={"rank": len(sizes), "shape": sizes,
                                 "values": payload or [editor_literal(v) for v in arr.flat],
                                 "first_indices": [0] * len(sizes), "visible_counts": [1] * len(sizes),
                                 "one_dimensional_vertical": False,
                                 "cell_size": {"width": 46.2, "height": 46.2, "element_gap": 0}})
        else:
            token = complex_lexeme(arr[()]) if is_complex else (
                utf8_text(arr.item()) if native == "string" else str(arr.item()).lower())
            kind = f"frog.studio.boolean.{token}_constant" if native == "bool" else "frog.studio.numeric.numeric_constant"
            if native=="string":kind="frog.studio.string.constant"
            node(ident, "primitive", path, bounds(x, y, 34, 24), type=kind, value_type=native,
                 text=token, label=title, label_visible=True)
        if output is not None:
            producers[output] = (ident, "value")
        if payload:
            mapping[-1].update(onnx_value=output,type=TensorProto.DataType.Name(tensor.data_type),
                               shape=list(tensor.dims),resource=payload["sha256"]+".frogdata",
                               sha256=payload["sha256"],bytes=arr.nbytes)
            return
        value = arr.tolist()
        if is_complex:
            value = complex_tensor_lexemes(arr)
        elif native == "string" and not tensor.dims:
            value = utf8_text(arr.item())
        mapping[-1].update(onnx_value=output, type=TensorProto.DataType.Name(tensor.data_type),
                           shape=list(tensor.dims), value=value)

    def emit_exact_float(ident, path, tensor, y, output, label, x=250, kind="initializer"):
        import numpy as np

        dtype = tensor.data_type
        word_type, carrier, prototype_label = IEEE_FLOAT_WORDS[dtype]
        words = numpy_helper.to_array(tensor).view(np.dtype(carrier)).ravel().tolist()
        dims = tuple(tensor.dims)
        bits, prototype = stable_id("literal-bits", output), stable_id("literal-type", output)
        emit_literal(bits, path, helper.make_tensor("bits", word_type, dims, words), y, None, "IEEE bits", x - 150)
        emit_literal(prototype, path, helper.make_tensor("type", dtype, [], [0.0]),
                     y + 34, None, prototype_label, x - 150)
        node(ident, "primitive", path, bounds(x, y, 46, 40),
             type="frog.core.tensor.bit-cast.v1", label=label, label_visible=True)
        record = mapping[-1]
        record.update(derived="exact_float_" + kind, onnx_value=output, bits=words)
        derived_wire(bits, "value", ident, "data", path, TensorProto.DataType.Name(word_type), dims, kind + "_bits")
        derived_wire(prototype, "value", ident, "prototype", path, TensorProto.DataType.Name(dtype), (), kind + "_bits")
        producers[output] = (ident, "result")
        if kind == "constant":
            record.update(type=TensorProto.DataType.Name(dtype), shape=list(dims))
        return words, record

    exact_bits = {}
    def emit_optional(operation, ident, path, output, label):
        source = next((name for name in operation.input if name), "")
        x = operations_x + 132 * (depth[output] - 1)
        y = positions[output]
        node(ident, "primitive", path, bounds(x, y, 66, 65),
             type="frog.studio.cluster.bundle", palette_catalog_id="cluster.bundle",
             cluster_function_terminals=2, label=label, label_visible=True)
        present = stable_id("optional-presence", output)
        emit_literal(present, path, onnx.helper.make_tensor("present", TensorProto.BOOL, (), [bool(source)]),
                     y + 44, None, "Present", x - 94)
        derived_wire(present, "value", ident, "element1", path, "BOOL", (), "optional_presence")
        if source:
            link(source, ident, "element2", path + "/input/0")
        else:
            payload = stable_id("optional-placeholder", output)
            dtype = types_by_name[output]
            leaf = TensorProto.DataType.Name(dtype)
            dims = shapes_by_name[output]
            if dims is None:
                node(payload, "primitive", path, bounds(x - 100, y + 83, 64, 42),
                     type=OPERATIONS["SequenceEmpty"][0], label="Empty sequence", label_visible=True)
                prototype = stable_id("optional-placeholder-type", output)
                # SequenceEmpty reads the element type only. A one-cell array also
                # carries compact numeric formats through composed Record operations.
                prototype_shape = (1,)
                zero = b"" if dtype == TensorProto.STRING else 0
                emit_literal(prototype, path, onnx.helper.make_tensor("prototype", dtype, prototype_shape, [zero]),
                             y + 83, None, "Type", x - 197)
                derived_wire(prototype, "value", payload, "data", path, leaf, prototype_shape, "optional_payload_type")
                derived_wire(payload, "result", ident, "element2", path, leaf, (), "optional_absent_placeholder")
            else:
                dims = tuple(0 if d is None else d for d in dims)
                zero = "" if dtype == TensorProto.STRING else 0
                emit_literal(payload, path, onnx.helper.make_tensor("value", dtype, dims, [zero] * math.prod(dims)),
                             y + 83, None, "Absent payload", x - 130)
                derived_wire(payload, "value", ident, "element2", path, leaf, dims, "optional_absent_placeholder")
        producers[output] = (ident, "result")

    for i, tensor in enumerate(graph.initializer):
        path = f"/graph/initializer/{i}"
        name(tensor.name, path + "/name", MAX_INTERNAL_NAME_LENGTH)
        values = tensor_array(tensor)
        if has_nonfinite_float(tensor, values):
            ident = stable_id("initializer", tensor.name)
            label = projection.branch_names.get(tensor.name, tensor.name) if projection else tensor.name
            exact_bits[tensor.name], _ = emit_exact_float(ident, path, tensor, positions[tensor.name], tensor.name, label)
            continue
        if tensor.data_type in COMPLEX_TYPES:
            initial[tensor.name] = values if values.ndim else values[()]
        else:
            initial[tensor.name] = (None if resources and values.size>=256 else values.tolist())
        if tensor.name not in inputs:
            ident = stable_id("initializer", tensor.name)
            emit_literal(ident, path, tensor, positions[tensor.name], tensor.name)
    for i, value in enumerate(graph.input):
        widget(value.name, "control", i, initial.get(value.name))
    for i, operation in enumerate(graph.node):
        path = f"/graph/node/{i}"
        if operation.name:
            name(operation.name, path + "/name")
        main_output_index = next(i for i, value in enumerate(operation.output) if value)
        output = operation.output[main_output_index]
        name(output, f"{path}/output/{main_output_index}", MAX_INTERNAL_NAME_LENGTH)
        ident = stable_id("op", output)
        if operation.domain == TRAINING_DOMAIN:
            version = opsets[TRAINING_DOMAIN]
            count, attributes = training_optimizer_configuration(operation, version, path)
            key, inputs_ports, result_ports = TRAINING_OPTIMIZERS[operation.op_type]
            x = operations_x + 132 * (depth[output] - 1)
            explicit = {a.name for a in operation.attribute}
            literals = {}
            for index, (parameter, value) in enumerate(sorted(attributes.items())):
                port_location = path + "/attribute/" + parameter if parameter in explicit else path
                dtype = TensorProto.STRING if isinstance(value, bytes) else TensorProto.FLOAT
                literal = onnx.helper.make_tensor(parameter, dtype, [], [value])
                auxiliary = stable_id("optimizer-parameter", output + "/" + parameter)
                y = max(positions[output] + (index + 1) * lane_height,
                        first_row + (len(graph.input) + len(graph.initializer) + index) * lane_height)
                emit_literal(auxiliary, port_location, literal, y, None, parameter, x - 145)
                literals[parameter] = auxiliary, dtype, port_location
            for group in range(count):
                group_outputs = operation.output[group::count]
                group_id = stable_id("op", group_outputs[0])
                group_inputs = [(0, "rate"), (1, "step"),
                                *((2 + index * count + group, port) for index, port in enumerate(inputs_ports))]
                group_label = f"{operation.op_type} {i + 1}"
                if count > 1:
                    group_label += f" · {group + 1}/{count}"
                node(group_id, "primitive", path, bounds(x, positions[group_outputs[0]], 64, 46),
                     type="frog.core.tensor." + key + ".v1", palette_catalog_id="array.tensor." + key,
                     label=group_label, label_visible=True)
                mapping[-1].update(onnx_name=operation.name, op_type=operation.op_type, domain=TRAINING_DOMAIN,
                                   opset=version, group=group, group_count=count, inputs=list(operation.input),
                                   outputs=list(group_outputs))
                for index, port in group_inputs:
                    link(operation.input[index], group_id, port, f"{path}/input/{index}")
                for port, (auxiliary, dtype, where) in literals.items():
                    derived_wire(auxiliary, "value", group_id, port, where, TensorProto.DataType.Name(dtype),
                                 (), "optimizer_attribute")
                for value, port in zip(group_outputs, result_ports, strict=True):
                    producers[value] = (group_id, port)
            continue
        operation_type, ports = OPERATIONS[operation.op_type]
        label = operation.name if operation.name and len(operation.name) <= 14 else operation.op_type + " " + str(i + 1)
        if operation.op_type == "Constant":
            source = constant_tensor(operation, path, resource=bool(resources))
            x = operations_x + 132 * (depth[output] - 1)
            if has_nonfinite_float(source, tensor_array(source)):
                _, record = emit_exact_float(ident, path, source, positions[output], output, label, x, "constant")
            else:
                emit_literal(ident, path, source, positions[output], output, label, x)
                record = mapping[-1]
            record.update(op_type=operation.op_type, onnx_name=operation.name, domain=operation.domain,
                          opset=main_version, attribute=operation.attribute[0].name,
                          inputs=[], outputs=list(operation.output))
            continue
        if operation.op_type == "Optional":
            record_index = len(mapping)
            emit_optional(operation, ident, path, output, label)
            mapping[record_index].update(op_type=operation.op_type, onnx_name=operation.name, domain=operation.domain,
                                         opset=main_version, inputs=list(operation.input), outputs=list(operation.output))
            continue
        if operation.op_type == "Identity" and output in optionals and output not in markers:
            source, = operation.input
            x = operations_x + 132 * (depth[output] - 1)
            y = positions[output]
            split = stable_id("optional-identity-unbundle", output)
            node(split, "primitive", path, bounds(x - 84, y, 56, 65),
                 type="frog.studio.cluster.unbundle", palette_catalog_id="cluster.unbundle",
                 cluster_function_terminals=2, label_visible=False)
            link(source, split, "cluster", path + "/input/0")
            presence = stable_id("optional-identity-presence", output)
            node(presence, "primitive", path, bounds(x - 84, y + 72, 48, 34),
                 type=OPERATIONS["OptionalHasElement"][0], palette_catalog_id="array.tensor.optional-has",
                 label_visible=False)
            link(source, presence, "data", path + "/input/0")
            node(ident, "primitive", path, bounds(x, y, 66, 65),
                 type="frog.studio.cluster.bundle", palette_catalog_id="cluster.bundle",
                 cluster_function_terminals=2, label=label, label_visible=True)
            mapping[-1].update(op_type=operation.op_type, onnx_name=operation.name, domain=operation.domain,
                               opset=main_version, inputs=list(operation.input), outputs=list(operation.output))
            reason = "optional_identity"
            derived_wire(presence, "result", ident, "element1", path, "BOOL", (), reason)
            leaf = TensorProto.DataType.Name(types_by_name[output])
            dims = shapes_by_name[output]
            derived_wire(split, "element2", ident, "element2", path, leaf, dims or (), reason)
            if dims is None:
                mapping[-1]["sequence"] = True
                mapping[-1]["shape"] = None
            producers[output] = (ident, "result")
            continue
        if operation.op_type == "OptionalHasElement":
            x = operations_x + 132 * (depth[output] - 1)
            node(ident, "primitive", path, bounds(x, positions[output], 46, 40),
                 type=operation_type, palette_catalog_id="array.tensor.optional-has", label=label, label_visible=True)
            mapping[-1].update(op_type=operation.op_type, onnx_name=operation.name, domain=operation.domain,
                               opset=main_version, inputs=list(operation.input), outputs=list(operation.output))
            if operation.input and operation.input[0]:
                link(operation.input[0], ident, ports[0], path + "/input/0")
            producers[output] = (ident, "result")
            continue
        configuration = {}
        if operation.op_type in {"AffineGrid", "Col2Im", "DequantizePacked"} | EXPLICIT_RANDOM_SHAPE:
            configuration["reshape_array_dimensions"] = len(shapes_by_name[output])
        if operation.op_type in ("ArgMin","ArgMax","ConstantOfShape","GatherND"):
            configuration["reshape_array_dimensions"]=len(shapes_by_name[output])
        if operation.op_type=="Cast":
            configuration["value_type"]=CAST_TYPES[cast_target(operation)]
        if operation.op_type in ("SequenceAt","ConcatFromSequence"):
            configuration["reshape_array_dimensions"]=len(shapes_by_name[output])
        if operation.op_type in ("SequenceConstruct", "FeatureVectorizer"):
            configuration["array_function_terminals"] = len(operation.input)
        if operation.op_type in REDUCTIONS:
            configuration["reshape_array_dimensions"]=len(shapes_by_name[output])
        if operation.op_type == "Einsum":
            configuration["reshape_array_dimensions"] = len(shapes_by_name[output])
        if operation.op_type in VARIADIC_MATH or operation.op_type == "Einsum":
            configuration["array_function_terminals"]=len(operation.input)
        if operation.op_type in TENSOR_VIEWS:
            configuration["reshape_array_dimensions"]=len(shapes_by_name[output])
            if operation.op_type in ("Concat","Split"):
                configuration["array_function_terminals"]=len(operation.input if operation.op_type=="Concat" else operation.output)
        if operation.op_type in ("Reshape", "Unsqueeze"):
            configuration["reshape_array_dimensions"] = len(shapes_by_name[output])
            if operation.op_type == "Reshape" and any(a.name == "allowzero" and a.i for a in operation.attribute):
                operation_type = "frog.core.tensor.reshape-literal-zero.v1"
        width, height = (64, 34 + 18 * len(operation.input)) if operation.op_type in ("Einsum", "FeatureVectorizer") else (46, 40)
        node(ident, "primitive", path, bounds(operations_x + 132 * (depth[output] - 1), positions[output], width, height),
             type=operation_type, label=label, label_visible=True, **configuration)
        mapping[-1].update(onnx_name=operation.name, op_type=operation.op_type,
                           domain=operation.domain, opset=opsets[operation.domain],
                           attributes=[mapping_attribute(a) for a in operation.attribute],
                           inputs=list(operation.input), outputs=list(operation.output), shape=shapes_by_name[output])
        if operation.domain == ML_DOMAIN and operation.op_type in MAP_OPERATIONS:
            descriptor = native_map_operation(operation, opsets[ML_DOMAIN], typed, path)
            nodes[-1]["palette_catalog_id"] = descriptor.catalog
            for index, parameter in enumerate(descriptor.parameters):
                literal = onnx.helper.make_tensor(parameter.port, parameter.dtype, parameter.shape, parameter.values)
                auxiliary = stable_id("map-parameter", output + "/" + parameter.port)
                location = path + "/attribute/" + parameter.attribute if parameter.attribute else path
                y = max(positions[output] + (index + 1) * lane_height,
                        first_row + (len(graph.input) + len(graph.initializer) + index) * lane_height)
                x = operations_x + 132 * (depth[output] - 1) - 145
                emit_literal(auxiliary, location, literal, y, None, parameter.port, x)
                derived_wire(auxiliary, "value", ident, parameter.port, location,
                             TensorProto.DataType.Name(parameter.dtype), parameter.shape, "map_attribute")
        if operation.op_type in CAST_OPS:
            for idx,a in enumerate(operation.attribute):
                if a.name=="to":continue
                dtype=TensorProto.BOOL if a.name=="saturate" else TensorProto.STRING
                vals=[bool(a.i)] if a.name=="saturate" else [utf8_text(a.s)]
                aux=stable_id("cast-parameter",output+"/"+a.name);location=path+"/attribute/"+a.name
                emit_literal(aux,location,onnx.helper.make_tensor(a.name,dtype,[],vals),
                             positions[output]+(idx+1)*lane_height,None,a.name,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(dtype),(),"cast_attribute")
        if operation.op_type == "ImageDecoder":
            nodes[-1]["palette_catalog_id"] = "array.tensor.image-decoder"
            for idx, attribute in enumerate(operation.attribute):
                port = "pixel_format"
                auxiliary = stable_id("image-parameter", output + "/" + port)
                location = path + "/attribute/" + port
                literal = onnx.helper.make_tensor(port, TensorProto.STRING, [], [utf8_text(attribute.s)])
                emit_literal(auxiliary, location, literal, positions[output] + (idx + 1) * lane_height,
                             None, port, operations_x + 132 * (depth[output] - 1) - 145)
                derived_wire(auxiliary, "value", ident, port, location, "STRING", (), "image_attribute")
        if operation.op_type in TEXT_OPS:
            if operation.op_type == "RegexFullMatch":
                nodes[-1]["palette_catalog_id"] = "array.tensor.regex-full-match"
            if operation.op_type=="StringSplit":
                producers[operation.output[1]]=(ident,"lengths")
            for idx,a in enumerate(operation.attribute):
                port={"case_change_action":"action","is_case_sensitive":"case_sensitive"}.get(a.name,a.name)
                dims=()
                if a.type==onnx.AttributeProto.STRINGS:
                    dtype=TensorProto.STRING;vals=[utf8_text(v) for v in a.strings];dims=(len(vals),)
                elif a.type==onnx.AttributeProto.STRING:
                    dtype=TensorProto.STRING;vals=[utf8_text(a.s)]
                else:
                    dtype=TensorProto.BOOL if port=="case_sensitive" else TensorProto.INT64;vals=[a.i]
                aux=stable_id("text-parameter",output+"/"+port);location=path+"/attribute/"+a.name
                emit_literal(aux,location,onnx.helper.make_tensor(port,dtype,list(dims),vals),
                             positions[output]+(idx+1)*lane_height,None,port,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,port,location,TensorProto.DataType.Name(dtype),dims,"text_attribute")
        if operation.op_type in SEQUENCES:
            action,inputs=SEQUENCES[operation.op_type]
            ports=tuple(view_connector("data",i) for i in range(len(operation.input))) if action=="construct" else inputs[:len(operation.input)]
            fields=[]
            if action=="empty":
                # A normal, wired FROG prototype gives the empty sequence a static leaf type.
                elem=types_by_name[output]
                prototype = {TensorProto.STRING: b"", TensorProto.BOOL: False}.get(elem, 0)
                fields.append(("data", elem, prototype, "dtype"))
            for attribute in operation.attribute:
                if attribute.name!="dtype":fields.append((attribute.name,TensorProto.INT64,attribute.i,attribute.name))
            for idx,(port,dtype,scalar,attribute) in enumerate(fields):
                aux=stable_id("sequence-parameter",output+"/"+port)
                location=path+"/attribute/"+attribute if any(a.name==attribute for a in operation.attribute) else path
                literal=onnx.helper.make_tensor(port,dtype,[],[scalar])
                emit_literal(aux,location,literal,positions[output]+(idx+1)*lane_height,None,port,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,port,location,TensorProto.DataType.Name(dtype),(),"sequence_attribute")
        if operation.op_type in ("Reshape", "Unsqueeze") and len(operation.input) == 1:
            parameter = "shape" if operation.op_type == "Reshape" else "axes"
            values = view_attributes(operation)[parameter]
            aux = stable_id(parameter, output)
            location = path + "/attribute/" + parameter
            tensor = onnx.helper.make_tensor(parameter, TensorProto.INT64, [len(values)], values)
            emit_literal(aux, location, tensor, positions[output] + lane_height, None, parameter.title(),
                         operations_x + 132 * (depth[output] - 1) - 128)
            derived_wire(aux, "value", ident, parameter, location, "INT64", (len(values),), parameter + "_attribute")
            ports = ("data",)
        if operation.op_type in ("LeakyRelu","Elu","ThresholdedRelu"):
            schema=onnx.defs.get_schema(operation.op_type,main_version,"")
            alpha=next((a.f for a in operation.attribute if a.name=="alpha"),schema.attributes["alpha"].default_value.f)
            dtype=types_by_name[operation.input[0]]
            if operation.op_type == "Elu" and dtype in COMPACT_FLOAT_TYPES:
                dtype = TensorProto.FLOAT
            aux=stable_id("activation-alpha",output)
            location=path+"/attribute/alpha"
            literal=onnx.helper.make_tensor("alpha",dtype,[],[alpha])
            emit_literal(aux,location,literal,positions[output]+lane_height,None,"Alpha",operations_x+132*(depth[output]-1)-145)
            derived_wire(aux,"value",ident,"slope",location,TensorProto.DataType.Name(dtype),(),"activation_attribute")
        if operation.op_type in TENSOR_MATH:
            op=operation.op_type
            attrs=view_attributes(operation)
            schema=onnx.defs.get_schema(op,main_version,"")
            parts=["data"]
            if op in VARIADIC_MATH:parts=[view_connector("data",i) for i in range(len(operation.input))]
            elif op in REDUCTIONS:parts.append("axes")
            elif op in ("Div","Pow"):parts.append("other")
            elif op in MATRIX_PRODUCTS:parts+=["other","bias"]
            elif op=="Clip":parts+=["min","max"]
            ports=parts[:len(operation.input)]
            fields=[]
            if op in REDUCTIONS:
                if "axes" in attrs:fields.append(("axes",TensorProto.INT64,list(attrs["axes"])))
                for k,default in (("keepdims",1),("noop_with_empty_axes",0)):
                    if k in attrs:fields.append((k,TensorProto.INT64,attrs[k]))
            if op=="Gemm":
                for attr,port in (("transA","trans_a"),("transB","trans_b"),("alpha","alpha"),("beta","beta")):
                    if attr in attrs:fields.append((port,TensorProto.INT64 if port.startswith("trans_") else TensorProto.DOUBLE,attrs[attr]))
            if op=="Selu":
                if schema.since_version == 1:
                    # The native tile uses the more precise defaults introduced by Selu-6.
                    for coefficient in ("alpha", "gamma"):
                        attrs.setdefault(coefficient, schema.attributes[coefficient].default_value.f)
                fields.extend((k,TensorProto.DOUBLE,attrs[k]) for k in ("alpha","gamma") if k in attrs)
            if op == "Clip":
                dtype = types_by_name[operation.input[0]]
                for port in ("min", "max"):
                    if port in attrs:
                        fields.append((port, dtype, attrs[port]))
                    elif port in schema.attributes:
                        default = schema.attributes[port].default_value
                        if default.type == onnx.AttributeProto.FLOAT:
                            fields.append((port, dtype, default.f))
            for i,(k,dtype,v) in enumerate(fields):
                ds=(len(v),) if isinstance(v,list) else ()
                values=v if ds else [v]
                aux=stable_id("math-parameter",output+"/"+k);location=path+"/attribute/"+k
                parameter_x = operations_x + 132 * (depth[output] - 1) - 145
                parameter_y = positions[output] + (i + 1) * lane_height
                if op == "Clip" and schema.since_version <= 6 and dtype == TensorProto.FLOAT16:
                    # The attributes are F32. Keep their precision in the diagram and let the
                    # compiled Cast narrow to F16, including overflow to signed infinity.
                    adapter = stable_id("legacy-clip-bound-cast", output + "/" + k)
                    node(adapter, "primitive", location, bounds(parameter_x, parameter_y, 58, 34),
                         type="frog.core.tensor.cast.v1", value_type="f16", label="To FLOAT16", label_visible=True)
                    if math.isinf(v):
                        sign = "negative" if v < 0 else "positive"
                        node(aux, "primitive", location, bounds(parameter_x - 112, parameter_y, 40, 32),
                             type=f"frog.studio.numeric.constant.{sign}-infinity.ieee64.v1", value_type="f64",
                             label=k, label_visible=True)
                        source_dtype = "DOUBLE"
                    else:
                        emit_literal(aux, location, onnx.helper.make_tensor(k, TensorProto.FLOAT, [], [v]),
                                     parameter_y, None, k, parameter_x - 112)
                        source_dtype = "FLOAT"
                    derived_wire(aux, "value", adapter, "data", location, source_dtype, (), "math_attribute")
                    derived_wire(adapter, "result", ident, k, location, "FLOAT16", (), "math_attribute")
                else:
                    literal = onnx.helper.make_tensor(k, dtype, ds, values)
                    emit_literal(aux, location, literal, parameter_y, None, k, parameter_x)
                    derived_wire(aux, "value", ident, k, location, TensorProto.DataType.Name(dtype), ds, "math_attribute")
        if operation.op_type in TENSOR_VIEWS:
            op = operation.op_type
            attrs = view_attributes(operation)
            schema = onnx.defs.get_schema(op,main_version,"")
            ports = tuple(view_connector("data",i) for i in range(len(operation.input))) if op=="Concat" else ("data",*TENSOR_VIEWS[op])[:len(operation.input)]
            config = []
            if "axis" in attrs or op=="Concat":
                config.append(("axis",attrs.get("axis",1),"axis"))
            for k,port in (("axes","axes"),("perm","perm"),("split","sizes")):
                if k in attrs:config.append((port,attrs[k],k))
            if op=="Split":
                config.append(("parts",len(operation.output),"num_outputs" if "num_outputs" in attrs else None))
                if schema.since_version>=18 and "num_outputs" in attrs:config.append(("smaller_last",1,"num_outputs"))
                for i,key in enumerate(operation.output[1:],1):producers[key]=(ident,view_connector("result",i))
            for i,(key,value,attr) in enumerate(config):
                ds=(len(value),) if isinstance(value,list) else ()
                values=value if ds else [value]
                aux=stable_id("view-parameter",output+"/"+key)
                location=path+"/attribute/"+attr if attr in attrs else path
                literal=onnx.helper.make_tensor(key,TensorProto.INT64,ds,values)
                emit_literal(aux,location,literal,positions[output]+(i+1)*lane_height,None,key,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,"INT64",ds,"tensor_transformation")
        if operation.op_type in AXIS_NORMALIZATIONS:
            schema=onnx.defs.get_schema(operation.op_type,main_version,"")
            axis=next((a.i for a in operation.attribute if a.name=="axis"),schema.attributes["axis"].default_value.i)
            config=[]
            if axis!=-1 or operation.attribute: config.append(("axis",axis,path+"/attribute/axis" if any(a.name=="axis" for a in operation.attribute) else path))
            if schema.since_version<13: config.append(("flatten_tail",1,path))
            for index,(key,value,location) in enumerate(config):
                aux=stable_id("axis-parameter",output+"/"+key)
                literal=onnx.helper.make_tensor(key,TensorProto.INT64,[],[value])
                emit_literal(aux,location,literal,positions[output]+(index+1)*lane_height,None,key,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,"INT64",(),"axis_normalization")
        if operation.op_type in PAD_BATCH:
            schema=onnx.defs.get_schema(operation.op_type,main_version,"")
            attrs,training=pad_batch_settings(operation,schema)
            config=[]
            if operation.op_type=="Pad":
                ports=ports[:len(operation.input)]
                if schema.since_version<11:
                    k="pads" if "pads" in attrs else "paddings";p=attrs[k]
                    config.append(("pads",k,TensorProto.INT64,[len(p)],p))
                    if attrs.get("value",0)!=0:
                        config.append(("fill","value",types_by_name[operation.input[0]],[],[attrs["value"]]))
                mode=PAD_MODES.index(attrs.get("mode",b"constant"))
                if mode:config.append(("mode","mode",TensorProto.INT64,[],[mode]))
            else:
                for k,default in (("epsilon",1e-5),("momentum",.9)):
                    if k in attrs and attrs[k]!=default:config.append((k,k,TensorProto.DOUBLE,[],[attrs[k]]))
                if training:config.append(("training","training_mode" if schema.since_version>=14 else "is_test" if schema.since_version<=6 else "output_count",TensorProto.INT64,[],[1]))
                if not attrs.get("spatial",1):config.append(("spatial","spatial",TensorProto.INT64,[],[0]))
                for key,stat_output in zip(("running_mean","running_variance","saved_mean","saved_variance"),operation.output[1:]):
                    if stat_output:producers[stat_output]=(ident,key)
            for index,(key,attr,leaf,ds,vector) in enumerate(config):
                aux=stable_id("tensor-parameter",output+"/"+key)
                location=path+"/attribute/"+attr if attr in attrs else path+"/output" if attr=="output_count" else path
                literal=onnx.helper.make_tensor(key,leaf,ds,vector)
                emit_literal(aux,location,literal,positions[output]+(index+1)*lane_height,None,key,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,TensorProto.DataType.Name(leaf),tuple(ds),"tensor_attribute")
        if operation.op_type in POOL_OPS:
            for index,a in enumerate(operation.attribute):
                field=a.name
                if field=="auto_pad":
                    value=(b"NOTSET",b"VALID",b"SAME_UPPER",b"SAME_LOWER").index(a.s)
                    key="padding_mode"
                else:
                    value=onnx.helper.get_attribute_value(a)
                    key=field
                vector=isinstance(value,list)
                if field!="kernel_shape" and ((not vector and value==0) or (vector and all(v==(0 if field=="pads" else 1) for v in value))): continue
                dims=(len(value),) if vector else ()
                floating_order=(operation.op_type in LP_POOL_OPS and field=="p" and a.type==onnx.AttributeProto.FLOAT)
                leaf=TensorProto.DOUBLE if floating_order else TensorProto.INT64
                tensor=onnx.helper.make_tensor(key,leaf,dims,value if vector else [value])
                aux=stable_id("pool-attr", output+"/"+key)
                location=path+"/attribute/"+field
                emit_literal(aux,location,tensor,positions[output]+(index+1)*lane_height,None,key,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,TensorProto.DataType.Name(leaf),dims,"pool_attribute")
            if len(operation.output)>1 and operation.output[1]:
                producers[operation.output[1]]=(ident,"indices")
        if operation.op_type in GEOMETRY_OPS:
            ports = (tuple(view_connector("data", i) for i in range(len(operation.input)))
                     if operation.op_type == "Einsum" else ports[:len(operation.input)])
            for index, (field, dtype, dims, values, attribute) in enumerate(window_geometry_options(operation, main_version)):
                literal = onnx.helper.make_tensor(field, dtype, dims, values)
                aux = stable_id("geometry-param", output + "/" + field)
                location = path + "/attribute/" + attribute
                emit_literal(aux, location, literal, positions[output] + (index + 1) * lane_height, None, field,
                             operations_x + 132 * (depth[output] - 1) - 145)
                derived_wire(aux, "value", ident, field, location, TensorProto.DataType.Name(dtype), dims,
                             "operator_attribute")
        if operation.op_type in SELECTION_OPS:
            if operation.op_type == "FeatureVectorizer":
                ports = tuple(view_connector("data", i) for i in range(len(operation.input)))
            else:
                ports = ports[:len(operation.input)]
            leaf = types_by_name[operation.input[0]] if operation.domain == ML_DOMAIN else None
            input_shape = (shapes_by_name[operation.input[0]]
                           if operation.op_type in ML_TREE_OPS or operation.op_type in ML_SVM_OPS else None)
            options = selection_options(operation, opsets[operation.domain], leaf, path, input_shape)
            for index, (field, dtype, value, attribute) in enumerate(options):
                vector = isinstance(value, (tuple, list))
                dims = (len(value),) if vector else ()
                literal = onnx.helper.make_tensor(field, dtype, dims, value if vector else [value])
                aux = stable_id("selection-param", output + "/" + field)
                location = path + "/attribute/" + attribute if attribute else path
                y = positions[output] + (index + 1) * lane_height
                if operation.op_type in SELECTION_OPTIONAL_INPUTS | RANDOM_OPS | {"TfIdfVectorizer", "Pack", "Unpack", "DequantizePacked", "GeGLU", "LogCumSumExp"} | ML_TENSOR_OPS.keys() and depth[output] == 1:
                    # In this column the generated options share lanes with graph inputs.
                    y = max(y, first_row + (len(graph.input) + len(graph.initializer) + index) * lane_height)
                x = operations_x + 132 * (depth[output] - 1) - 145
                values = value if vector else [value]
                real = dtype in (TensorProto.FLOAT, TensorProto.DOUBLE)
                category = operation.op_type in ML_CATEGORY_OPS
                if operation.domain == ML_DOMAIN and real and any(
                        not math.isfinite(v) or (category and v == 0.0 and math.copysign(1.0, v) < 0)
                        for v in values):
                    # Transport IEEE words as unsigned constants and restore their type with native BitCast.
                    import struct
                    narrow = dtype == TensorProto.FLOAT
                    word_type = TensorProto.UINT32 if narrow else TensorProto.UINT64
                    word_name = TensorProto.DataType.Name(word_type)
                    real_name = TensorProto.DataType.Name(dtype)
                    word_fmt, real_fmt = ("<I", "<f") if narrow else ("<Q", "<d")
                    words = [struct.unpack(word_fmt, struct.pack(real_fmt, v))[0] for v in values]
                    bits = stable_id("selection-param-bits", output + "/" + field)
                    prototype = stable_id("selection-param-type", output + "/" + field)
                    emit_literal(bits, location, onnx.helper.make_tensor(field, word_type, dims, words),
                                 y, None, field + " bits", x - 150)
                    emit_literal(prototype, location, onnx.helper.make_tensor(field, dtype, (), [0.0]),
                                 y + 36, None, "SGL" if narrow else "DBL", x - 150)
                    node(aux, "primitive", location, bounds(x, y, 46, 40),
                         type="frog.core.tensor.bit-cast.v1", label=field, label_visible=True)
                    mapping[-1].update(derived="exact_float_attribute", bits=words)
                    derived_wire(bits, "value", aux, "data", location, word_name, dims, "attribute_bits")
                    derived_wire(prototype, "value", aux, "prototype", location, real_name, (), "attribute_bits")
                    source_port = "result"
                else:
                    emit_literal(aux, location, literal, y, None, field, x)
                    source_port = "value"
                derived_wire(aux, source_port, ident, field, location, TensorProto.DataType.Name(dtype), dims,
                             "operator_attribute")
            output_ports = SELECTION_OUTPUTS.get(operation.op_type, ("result",))
            if operation.op_type == "Dropout":
                schema = onnx.defs.get_schema("Dropout", main_version).since_version
                output_ports = ("result", "legacy_mask" if schema < 10 else "mask")
            for key, wire in zip(output_ports, operation.output):
                if wire:
                    producers[wire] = (ident, key)
        if operation.op_type in SPECTRAL_OPS:
            ports = ports[:len(operation.input)]
            for index, (field, value) in enumerate(spectral_attrs(operation, main_version).items()):
                if field == "output_datatype":
                    key, dtype, literal_value = "prototype", value, 0
                else:
                    key = field
                    dtype = TensorProto.BOOL if field in SPECTRAL_BOOLEAN_ATTRS else TensorProto.INT64
                    literal_value = value
                tensor = onnx.helper.make_tensor(key, dtype, (), [literal_value])
                aux = stable_id("spectral-param", output + "/" + key)
                location = path + "/attribute/" + field
                emit_literal(aux, location, tensor, positions[output] + (index + 1) * lane_height, None, key,
                             operations_x + 132 * (depth[output] - 1) - 145)
                derived_wire(aux, "value", ident, key, location, TensorProto.DataType.Name(dtype),
                             (), "operator_attribute")
        if operation.op_type in RESAMPLING_OPS:
            ports = ports[:len(operation.input)]
            historical_resize = operation.op_type == "Resize" and main_version == 10
            historical_grid = operation.op_type == "GridSample" and main_version < 20
            if historical_resize:
                ports = ("data", "scales")
            parameters = []
            for attribute in operation.attribute:
                field = attribute.name
                value = onnx.helper.get_attribute_value(attribute)
                dtype = {
                    onnx.AttributeProto.INT: TensorProto.BOOL,
                    onnx.AttributeProto.INTS: TensorProto.INT64,
                    onnx.AttributeProto.FLOAT: TensorProto.FLOAT,
                    onnx.AttributeProto.STRING: TensorProto.STRING,
                }[attribute.type]
                if historical_grid and field == "mode":
                    value = GRID_MODES_V16[value]
                values = value if attribute.type == onnx.AttributeProto.INTS else [value]
                dimensions = (len(values),) if attribute.type == onnx.AttributeProto.INTS else ()
                parameters.append((field, dtype, dimensions, values, path + "/attribute/" + field))
            if historical_resize:
                parameters.extend((key, TensorProto.STRING, (), [value], path + "/opset")
                                  for key, value in (("coordinate_transformation_mode", "asymmetric"),
                                                     ("nearest_mode", "floor")))
            for index, (field, dtype, dimensions, values, location) in enumerate(parameters):
                tensor = onnx.helper.make_tensor(field, dtype, dimensions, values)
                aux = stable_id("resampling-param", output + "/" + field)
                emit_literal(aux, location, tensor, positions[output] + (index + 1) * lane_height, None, field,
                             operations_x + 132 * (depth[output] - 1) - 145)
                derived_wire(aux, "value", ident, field, location, TensorProto.DataType.Name(dtype),
                             dimensions, "operator_attribute")
        if operation.op_type == "Attention":
            ports = ATTENTION_INPUTS[:len(operation.input)]
            for key, source in zip(ATTENTION_OUTPUTS[1:], operation.output[1:]):
                if source:
                    producers[source] = (ident, key)
            schema = onnx.defs.get_schema("Attention", main_version).since_version
            params = [("schema", TensorProto.INT64, schema, path + "/opset")]
            for attribute in operation.attribute:
                key, dtype = ATTENTION_PARAMS[attribute.name]
                value = onnx.helper.get_attribute_value(attribute)
                params.append((key, dtype, value, path + "/attribute/" + attribute.name))
            for i, (key, dtype, value, location) in enumerate(params):
                aux = stable_id("attention-param", output + "/" + key)
                tensor = onnx.helper.make_tensor(key, dtype, [], [value])
                emit_literal(aux, location, tensor, positions[output] + (i + 1) * lane_height, None, key,
                             operations_x + 132 * (depth[output] - 1) - 145)
                derived_wire(aux, "value", ident, key, location, TensorProto.DataType.Name(dtype), (),
                             "operator_attribute")
        if operation.op_type in QUANTIZATION_OPS:
            ports=ports[:len(operation.input)]
            if operation.op_type=="DynamicQuantizeLinear":
                for key,v in zip(("scale_out","zero_out"),operation.output[1:]): producers[v]=(ident,key)
            for i,a in enumerate(operation.attribute):
                field=a.name
                value=onnx.helper.get_attribute_value(a)
                if field=="output_dtype":
                    if not value:continue
                    key="prototype"; dtype=value; ds=[]; values=[0]
                elif field=="auto_pad":
                    key="padding_mode"; dtype=TensorProto.INT64; ds=[]
                    values=[(b"NOTSET",b"VALID",b"SAME_UPPER",b"SAME_LOWER").index(value)]
                else:
                    key=field; dtype=TensorProto.BOOL if field=="saturate" else TensorProto.INT64
                    vector=a.type==onnx.AttributeProto.INTS
                    values=list(value) if vector else [value]
                    ds=[len(values)] if vector else []
                location=path+"/attribute/"+field
                aux=stable_id("quantization-attribute",output+"/"+field)
                emit_literal(aux,location,onnx.helper.make_tensor(key,dtype,ds,values),positions[output]+(i+1)*lane_height,
                             None,key,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,TensorProto.DataType.Name(dtype),tuple(ds),"operator_attribute")
        if operation.op_type in INDEXED_OPS:
            ports=ports[:len(operation.input)]
            for i,a in enumerate(operation.attribute):
                dtype=TensorProto.STRING if a.name=="reduction" else TensorProto.INT64
                location=path+"/attribute/"+a.name
                aux=stable_id("indexed-param",output+"/"+a.name)
                tensor=onnx.helper.make_tensor(a.name,dtype,[],[onnx.helper.get_attribute_value(a)])
                emit_literal(aux,location,tensor,positions[output]+(i+1)*lane_height,None,a.name,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(dtype),(),"operator_attribute")
        if operation.op_type in LOSS_OPS:
            ports=ports[:len(operation.input)]
            if len(operation.output)>1 and operation.output[1]:
                producers[operation.output[1]]=(ident,"log_prob")
            for i,a in enumerate(operation.attribute):
                dtype=TensorProto.STRING if a.name=="reduction" else TensorProto.INT64
                location=path+"/attribute/"+a.name
                aux=stable_id("loss-param",output+"/"+a.name)
                tensor=onnx.helper.make_tensor(a.name,dtype,[],[onnx.helper.get_attribute_value(a)])
                emit_literal(aux,location,tensor,positions[output]+(i+1)*lane_height,None,a.name,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(dtype),(),"operator_attribute")
        if operation.op_type in NORMALIZATION_ACTIVATIONS:
            ports=ports[:len(operation.input)]
            for key,source in zip(("mean","inv_stddev"),operation.output[1:]):
                if source:producers[source]=(ident,key)
            params=[]
            for a in operation.attribute:
                if a.name=="consumed_inputs":continue
                dtype={onnx.AttributeProto.INT:TensorProto.INT64,onnx.AttributeProto.STRING:TensorProto.STRING,
                       onnx.AttributeProto.FLOAT:TensorProto.FLOAT}[a.type]
                params.append((a.name,dtype,onnx.helper.get_attribute_value(a),path+"/attribute/"+a.name))
            if operation.op_type=="GroupNormalization" and onnx.defs.get_schema(operation.op_type,main_version).since_version==18:
                params.append(("per_group",TensorProto.BOOL,True,path+"/opset"))
            for i,(key,dtype,v,location) in enumerate(params):
                aux=stable_id("normalization-param",output+"/"+key)
                emit_literal(aux,location,onnx.helper.make_tensor(key,dtype,[],[v]),positions[output]+(i+1)*lane_height,None,key,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,TensorProto.DataType.Name(dtype),(),"operator_attribute")
        if operation.op_type in COMPOSED_FUNCTIONS:
            attributes = list(operation.attribute)
            if operation.op_type == "MeanVarianceNormalization" and main_version >= 29:
                # Persist the selected arithmetic independently of the optional epsilon wire.
                attributes.append(onnx.helper.make_attribute("centered", 1))
            for index,a in enumerate(attributes):
                if a.name=="consumed_inputs":continue
                vector=a.name=="axes";ds=(len(a.ints),) if vector else ()
                if a.name == "centered":
                    leaf, values = TensorProto.BOOL, [True]
                    location = path + "/opset"
                else:
                    leaf = TensorProto.INT64 if vector else TensorProto.FLOAT
                    values = list(a.ints) if vector else [a.f]
                    location = path + "/attribute/" + a.name
                literal = onnx.helper.make_tensor(a.name, leaf, ds, values)
                aux = stable_id("composed-attribute", output + "/" + a.name)
                emit_literal(aux,location,literal,positions[output]+(index+1)*lane_height,None,a.name,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(leaf),ds,"operator_attribute")
        if operation.op_type in AXIS_INDEX:
            ports=ports[:len(operation.input)]
            if operation.op_type=="TopK":
                producers[operation.output[1]]=(ident,"indices")
            for index,a in enumerate(operation.attribute):
                is_boolean=a.name in ("keepdims","select_last_index","upper","reverse","exclusive","largest","sorted")
                ds=(1,) if a.name=="k" and operation.op_type=="TopK" else ()
                leaf=TensorProto.BOOL if is_boolean else TensorProto.INT64
                literal=onnx.helper.make_tensor(a.name,leaf,ds,[bool(a.i) if is_boolean else a.i])
                aux=stable_id("axis-index-attribute",output+"/"+a.name);location=path+"/attribute/"+a.name
                emit_literal(aux,location,literal,positions[output]+(index+1)*lane_height,None,a.name,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(leaf),ds,"operator_attribute")
        if operation.op_type in PREDICATES:
            for index,a in enumerate(operation.attribute):
                if a.name in ("axis","broadcast"): continue
                text = a.name=="direction"
                param = onnx.helper.make_tensor(a.name,TensorProto.STRING if text else TensorProto.BOOL,[],
                                                [a.s if text else bool(a.i)])
                aux = stable_id("tensor-parameter",output+"/"+a.name)
                location = path+"/attribute/"+a.name
                emit_literal(aux,location,param,positions[output]+(index+1)*lane_height,None,a.name,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(param.data_type),(),"operator_attribute")
        if operation.op_type in TENSOR_CREATION:
            for index,a in enumerate(operation.attribute):
                port = "prototype" if a.name == "dtype" else a.name
                if a.name == "dtype":
                    param = onnx.helper.make_tensor(port,a.i,[],[0])
                elif a.name == "value":
                    param = onnx.TensorProto()
                    param.CopyFrom(a.t)
                    del param.dims[:]
                else:
                    param = onnx.helper.make_tensor(a.name,TensorProto.INT64,[],[a.i])
                aux = stable_id("tensor-parameter",output+"/"+a.name)
                location = path+"/attribute/"+a.name
                emit_literal(aux,location,param,positions[output]+(index+1)*lane_height,None,port,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,port,location,TensorProto.DataType.Name(param.data_type),(),"operator_attribute")
        if operation.op_type in SLICE_FAMILY:
            ports=ports[:len(operation.input)]
            parameters = [a for a in operation.attribute if a.name != "consumed_inputs"]
            for index,a in enumerate(parameters):
                vector=a.type==onnx.AttributeProto.INTS
                dtype=TensorProto.INT64 if vector else TensorProto.DOUBLE
                values=list(a.ints) if vector else [a.f]
                dims=[len(values)] if vector else []
                aux=stable_id("tensor-parameter",output+"/"+a.name);location=path+"/attribute/"+a.name
                emit_literal(aux,location,onnx.helper.make_tensor(a.name,dtype,dims,values),
                             positions[output]+(index+1)*lane_height,None,a.name,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(dtype),dims,"operator_attribute")
        if operation.op_type in ("SpaceToDepth","DepthToSpace"):
            attrs={a.name:onnx.helper.get_attribute_value(a) for a in operation.attribute}
            config=[("blocksize",attrs["blocksize"])]
            if "mode" in attrs:config.append(("channel_first",int(attrs["mode"]==b"CRD")))
            for index,(key,value) in enumerate(config):
                aux=stable_id("geometry-attr",output+"/"+key)
                location=path+"/attribute/"+("mode" if key=="channel_first" else key)
                tensor=onnx.helper.make_tensor(key,TensorProto.INT64,[],[value])
                emit_literal(aux,location,tensor,positions[output]+(index+1)*lane_height,None,key,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,"INT64",(),"geometry_attribute")
        if operation.op_type in ("Conv","ConvTranspose"):
            ports = ports[:len(operation.input)]
            attrs = {a.name: onnx.helper.get_attribute_value(a) for a in operation.attribute}
            config = []
            if attrs.get("group", 1) != 1:
                config.append(("group", (), [attrs["group"]]))
            mode = attrs.get("auto_pad", b"NOTSET")
            if mode != b"NOTSET":
                config.append(("padding_mode", (), [(b"NOTSET",b"VALID",b"SAME_UPPER",b"SAME_LOWER").index(mode)]))
            for key, default in (("strides",1),("dilations",1),("pads",0)):
                values = attrs.get(key, [])
                if any(v != default for v in values):
                    config.append((key, (len(values),), values))
            if "kernel_shape" in attrs and (operation.op_type == "ConvTranspose"
                                            or None in shapes_by_name[operation.input[1]][2:]):
                values = attrs["kernel_shape"]
                config.append(("kernel_shape", (len(values),), values))
            if operation.op_type=="ConvTranspose":
                for key in ("output_padding","output_shape"):
                    if key in attrs:
                        values=attrs[key]
                        config.append((key,(len(values),),values))
            for index, (key,dims,values) in enumerate(config):
                aux = stable_id("conv-attr", output + "/" + key)
                field = "auto_pad" if key == "padding_mode" else key
                location = path + "/attribute/" + field
                tensor = onnx.helper.make_tensor(key, TensorProto.INT64, dims, values)
                emit_literal(aux,location,tensor,positions[output]+(index+1)*lane_height,None,key,
                             operations_x + 132*(depth[output]-1)-145)
                derived_wire(aux, "value", ident, key, location, "INT64", dims, "convolution_attribute")
        if operation.op_type == "Tile" and main_version < 6:
            wire_tile_v1(operation, ident, output, path)
            producers[output] = (ident, "result")
            continue
        alignment = historical_alignment(operation)
        for input_index, (value, port) in enumerate(zip(operation.input, ports, strict=True)):
            if (operation.op_type in GEOMETRY_OPS or operation.op_type in SELECTION_OPTIONAL_INPUTS or operation.op_type in SEQUENCES or operation.op_type in ("Slice","Conv","ConvTranspose","Pad","Split","Squeeze","Clip","Gemm","Trilu") or operation.op_type=="LayerNormalization" or operation.op_type in LOSS_OPS or operation.op_type in SPECTRAL_OPS or operation.op_type in RESAMPLING_OPS or operation.op_type == "Attention" or operation.op_type in QUANTIZATION_OPS or operation.op_type in REDUCTIONS) and not value: continue
            location = f"{path}/input/{input_index}"
            if port == "sizes" and uses_split_v1_lengths(operation, main_version):
                wire_split_v1_lengths(value, ident, output, location)
            elif port == "position" and operation.op_type == "SequenceInsert" and shapes_by_name[value] == (1,):
                adapter = stable_id("sequence-position-scalar", output)
                x = operations_x + 132 * (depth[output] - 1)
                node(adapter, "primitive", location, bounds(x - 72, positions[output] + 42, 48, 34),
                     type=OPERATIONS["Squeeze"][0], reshape_array_dimensions=0, label="Squeeze", label_visible=True)
                link(value, adapter, "data", location)
                leaf = TensorProto.DataType.Name(types_by_name[value])
                derived_wire(adapter, "result", ident, port, location, leaf, (), "singleton_sequence_position")
                transformations.append({"source": location, "onnx_value": value, "opset": main_version,
                                        "operation": "singleton_sequence_position", "frog_node": adapter})
            elif port == "axes" and operation.op_type == "Unsqueeze" and shapes_by_name[value] == ():
                # Official Loop witnesses using Unsqueeze-13 supply a scalar
                # axis. Convert it to the native singleton axis vector.
                adapter = stable_id("axes-vector", output)
                x = operations_x + 132 * (depth[output] - 1)
                node(adapter, "primitive", location, bounds(x - 70, positions[output] + 42, 48, 34),
                     type="frog.core.tensor.unsqueeze.v1", reshape_array_dimensions=1, label="Unsqueeze", label_visible=True)
                axis = stable_id("axes-vector-axis", output)
                emit_literal(axis, location, onnx.helper.make_tensor("axes", TensorProto.INT64, [1], [0]),
                             positions[output] + 80, None, "Axes", x - 165)
                link(value, adapter, "data", location)
                derived_wire(axis, "value", adapter, "axes", location, "INT64", (1,), "scalar_unsqueeze_axis")
                derived_wire(adapter, "result", ident, port, location, "INT64", (1,), "scalar_unsqueeze_axis")
                transformations.append({"source": location, "onnx_value": value, "opset": main_version,
                                        "operation": "scalar_unsqueeze_axis", "frog_node": adapter})
            elif input_index == 1 and alignment is not None:
                x = operations_x + 132 * (depth[output] - 1)
                reshape = align_right(value, output, alignment, x, positions[output], location)
                derived_wire(reshape, "result", ident, port, location,
                             TensorProto.DataType.Name(types_by_name[value]), alignment)
            else:
                link(value, ident, port, location)
        if operation.op_type not in SELECTION_OPS:
            producers[output] = (ident, "result")
    for i, value in enumerate(graph.output):
        widget(value.name, "indicator", i)
    for role, text_value, x in zip(FRONT_PANEL_GROUPS, UI[language][:2], (40, 340), strict=True):
        widgets.append({"id": stable_id("group", role), "classId": "frog.widgets.label", "role": "support",
                        "valueType": "support_text", "label": text_value, "bounds": bounds(x, 24, 220, 32),
                        "props": {"text.value": text_value, "label.visible": False}})

    document = {"format": "frog.document.draft", "draft_revision": 2, "language": "FROG",
                "title": title, "metadata": {"name": title, "description": f"ONNX IR {model.ir_version}, {opset_summary}. SHA-256 {digest}."},
                "interface": {"inputs": [], "outputs": []},
                "frontPanel": {"canvas": {"coordinate_space": "panel_pixels", "width": 2 * note_width + 120,
                                          "height": max(150 + 112 * max(len(graph.input), len(graph.output)),
                                                        *panel_next_y.values())},
                               "widgets": widgets},
                # The native producer omits a neutral viewport origin. Keeping
                # an explicit zero that normalization omits would later make
                # the lossless save guard treat camera movement as a conflict.
                "diagram": {"zoom_percent": 100,
                            "nodes": nodes, "edges": edges}}
    initializer_records = [
        {"name": item.name, "type": TensorProto.DataType.Name(item.data_type), "shape": list(item.dims),
         **({"bits": exact_bits[item.name]} if item.name in exact_bits else
            {"value": complex_tensor_lexemes(initial[item.name]) if item.data_type in COMPLEX_TYPES
             else initial[item.name]}),
         "overridable": item.name in inputs, "source": f"/graph/initializer/{i}"}
        for i, item in enumerate(graph.initializer)
    ]
    receipt = {"onnx_sha256": digest, "onnx_library": onnx.__version__, "ir_version": model.ir_version,
               "opset_import": {x.domain: x.version for x in model.opset_import}, "graph": graph.name, "objects": mapping,
               "initializers": initializer_records, "compatibility": describe(model), "transformations": transformations,
               "shape_inference": "ONNX strict; original bytes retained", "language": language,
               "layout": "dependency ranks; native Studio cleanup measures final footprints and routes",
               "timings": {"initial_layout_ms": layout_ms}}
    if resources:
        document.update(draft_revision=3,storage={"version":1,"array_mode":"automatic"})
        layout_tensor_graph(nodes,edges)
        descriptors = {r["source"]:r for r in mapping if "resource" in r}
        for item in initializer_records:
            if item["source"] in descriptors:
                item.pop("value",None)
                entry = descriptors[item["source"]]
                item.update(resource=entry["resource"],sha256=entry["sha256"],bytes=entry["bytes"])
        require(sum(r["bytes"] for r in descriptors.values())<=0xffffffff,
                "resource_budget","/graph","Cumulative native resource budget exceeded.")
        receipt.update(profile=NATIVE_RESOURCE_PROFILE,layout="typed dependency ranks with adjacent literals",
                       resources={key+".frogdata":len(data) for key,data in resources.resources.items()})
    if projection is not None:
        _restore_structures(document, receipt, projection, producers, shapes_by_name, types_by_name, optionals)
    return document, receipt


def _structure_markers(projection):
    markers = {value for region in projection.regions for value in region.results} | projection.capture_aliases.keys()
    for loop in projection.loops:
        markers.update((*loop.results, *loop.state_parameters))
        markers.update(parameter for _, parameter in loop.indexed_inputs)
        if loop.index is not None:
            markers.add(loop.index)
    for frame in projection.frames:
        markers.update((frame.parameter, frame.result))
    return markers


def _restore_structures(document, receipt, projection, producers, shapes, types, optionals):
    root = "/graph"
    diagram = document["diagram"]
    flat_nodes = {node["id"]: node for node in diagram["nodes"]}
    flat_edges = diagram["edges"]
    diagram.update(nodes=[], edges=[])
    diagrams = {root: diagram}
    owners = {}
    enclosing = {}
    case_nodes = {}
    loop_nodes = {}
    frame_nodes = {}
    replacement = {}
    local_ports = {}
    records = {record["frog_id"]: record for record in receipt["objects"]}
    markers = {producers[value][0] for value in _structure_markers(projection)}
    discarded = markers | {edge["id"] for edge in flat_edges if edge["to"]["node"] in markers}

    def context(pointer):
        prefix = "/".join(pointer.split("/")[:4])
        scope, source = projection.source_paths.get(prefix, (root, prefix))
        return scope, source + pointer[len(prefix):]

    def terminal_type(value):
        leaf = TENSOR_TYPES.get(types.get(value))
        require(leaf and value in shapes, "if_capture_type", "/graph/value/" + value,
                "Structure tunnels need a native carrier.")
        shape = shapes[value]
        if shape is None:
            payload = sequence_carrier(leaf)
        elif not shape:
            payload = leaf
        elif len(shape) == 1:
            payload = f"array<{leaf}>"
        else:
            payload = f"array<{leaf},rank={len(shape)}>"
        return optional_carrier(payload) if value in optionals else payload

    def wire(scope, ident, source, target):
        diagrams[scope]["edges"].append({"id": ident, "from": {"node": source[0], "port": source[1]},
                                          "to": {"node": target[0], "port": target[1]}})

    for region in projection.regions:
        ident = stable_id("case", region.source)
        first = flat_nodes[producers[region.results[0]][0]]
        node = {
            "id": ident, "kind": "structure", "type": "frog.studio.structures.case_structure",
            "structure_type": "case", "layout": dict(first["layout"], width=275, height=180),
            "palette_catalog_id": "structures.case_structure", "binding_profile": "frog.typed-binding@1",
            "case_profile": "frog.case-editing@1", "case_structure_visible_region_id": "true",
            "case_structure_true_visible": True, "case_structure_selector_normalized_y": 0.18,
            "structure_terminals": {"selector": {"body_port": "selected_case", "exposed_in_body": True,
                "outer_port": "selector", "outer_visible": True, "read_only": True, "role": "selector", "type": "bool"}},
            "boundary": {"inputs": [], "outputs": []}, "structure_tunnels": [], "regions": [],
        }
        if region.selected_branch:
            for key in ("case_profile", "case_structure_visible_region_id", "case_structure_true_visible",
                        "case_structure_selector_normalized_y"):
                del node[key]
            node.update(type="frog.studio.structures.disabled_structure", structure_type="disabled_structure",
                        palette_catalog_id="structures.disabled_structure", structure_terminals={},
                        disabled_structure_enabled_visible=True, structure_subdiagram_label_visible=True,
                        studio_disabled_regions=[])
        if region.input_shape_guard:
            node.update(label="Check ONNX input shapes", label_visible=True, case_structure_visible_region_id="accepted")
            node["structure_terminals"]["selector"]["type"] = "i64"
        case_nodes[region.source] = node
        owners[ident] = region.parent
        arm_order = ("then_branch",) if region.input_shape_guard else ("else_branch", "then_branch")
        for branch in arm_order:
            scope = region.arms[branch].scope
            body = {"nodes": [], "edges": [], "wire_fragments": [], "zoom_percent": 100}
            diagrams[scope] = body
            enclosing[scope] = (region.parent, node)
            if region.selected_branch:
                active = branch == region.selected_branch
                activation = "enabled" if active else "disabled"
                node["regions"].append({"id": activation, "activation": activation, "studio_region_id": branch,
                                        "diagram": body})
                node["studio_disabled_regions"].append({"id": branch, "enabled": active,
                                                         "subdiagram_label_text": branch})
            elif region.input_shape_guard:
                # The only legal selector is the verified token. An out-of-
                # range lookup fails before this single arm can execute.
                node["regions"].append({"id": "accepted", "default": True, "diagram": body})
            else:
                selected = branch == "then_branch"
                node["regions"].append({"id": str(selected).lower(),
                    "matches": [{"kind": "boolean_exact", "value": selected}], "diagram": body})
        if region.selected_branch:
            node["regions"].sort(key=lambda item: item["activation"] != "enabled")
        for ordinal, value in enumerate(region.results):
            port = f"result-{ordinal + 1}"
            node["boundary"]["outputs"].append({"id": port, "type": terminal_type(value)})
            replacement[producers[value]] = (ident, f"tunnel:{port}:output")

    for region in projection.loops:
        ident = stable_id("loop", region.source)
        first = flat_nodes[producers[region.results[0]][0]]
        diagrams[region.body] = {"nodes": [], "edges": [], "wire_fragments": [], "zoom_percent": 100}
        node = {
            "id": ident, "kind": "structure", "type": f"frog.studio.structures.{region.kind}",
            "structure_type": region.kind, "palette_catalog_id": f"structures.{region.kind}",
            "layout": dict(first["layout"], width=275, height=180),
            "binding_profile": "frog.typed-binding@1", "boundary": {"inputs": [], "outputs": []},
            "structure_tunnels": [], "regions": [{"id": "body", "diagram": diagrams[region.body]}],
            "structure_terminals": {
                "index": {"body_port": "iteration", "exposed_in_body": True, "outer_visible": False,
                          "read_only": True, "role": "index", "type": "i64"},
            },
        }
        if region.kind == "while_loop":
            node["while_loop_stop_if_true"] = False
        else:
            node["for_loop_conditional_terminal"] = region.continuation is not None
            node["for_loop_stop_if_true"] = False
            node["structure_terminals"]["count"] = {"body_port": "count_value", "exposed_in_body": True,
                "outer_port": "count", "outer_visible": True, "read_only": True, "role": "count", "type": "i64"}
        if region.continuation is not None:
            node["structure_terminals"]["condition"] = {"body_port": "condition", "exposed_in_body": True,
                "outer_visible": False, "read_only": False, "role": "continue_while_true", "type": "bool"}
        loop_nodes[region.source] = node
        owners[ident] = region.parent
        enclosing[region.body] = (region.parent, node)
        if region.index is not None:
            replacement[producers[region.index]] = (ident, "iteration")
            local_ports[(ident, "iteration")] = region.body
        for index, value in enumerate(region.results):
            output = f"result-{index + 1}"
            port = {"id": output, "type": terminal_type(value)}
            if index < len(region.initial):
                initial = f"initial-{index + 1}"
                pair = f"state-{index + 1}"
                port["shift_register_pair_id"] = pair
                node["boundary"]["inputs"].append({"id": initial, "type": terminal_type(region.initial[index]),
                                                  "shift_register_pair_id": pair})
                read_port = (ident, f"tunnel:{initial}:output")
                replacement[producers[region.state_parameters[index]]] = read_port
                local_ports[read_port] = region.body
            else:
                port["tunnel_mode"] = "indexing"
            node["boundary"]["outputs"].append(port)
            replacement[producers[value]] = (ident, f"tunnel:{output}:output")
        for ordinal, (source, parameter) in enumerate(region.indexed_inputs, 1):
            port = f"indexed-{ordinal}"
            node["boundary"]["inputs"].append({"id": port, "type": terminal_type(source), "tunnel_mode": "indexing"})
            read_port = (ident, f"tunnel:{port}:output")
            replacement[producers[parameter]] = read_port
            local_ports[read_port] = region.body

    for frame in projection.frames:
        ident = stable_id("sequence", frame.source)
        first = flat_nodes[producers[frame.result][0]]
        diagrams[frame.body] = {"nodes": [], "edges": [], "wire_fragments": [], "zoom_percent": 100}
        data_type = terminal_type(frame.result)
        node = {
            "id": ident, "kind": "structure", "type": "frog.studio.structures.sequence_structure",
            "structure_type": "sequence_structure", "palette_catalog_id": "structures.sequence_structure",
            "layout": dict(first["layout"], width=275, height=180), "label": frame.title, "label_visible": True,
            "binding_profile": "frog.typed-binding@1", "studio_sequence_profile": "flat_sequence",
            "studio_sequence_selected_frame": "modifier", "structure_tunnels": [],
            "boundary": {"inputs": [{"id": "data", "type": data_type}],
                         "outputs": [{"id": "result", "type": data_type}]},
            "regions": [{"id": "modifier", "studio_title": frame.title, "studio_width": 275,
                         "diagram": diagrams[frame.body]}],
        }
        frame_nodes[frame.source] = node
        owners[ident] = frame.parent
        enclosing[frame.body] = (frame.parent, node)
        parameter = (ident, "tunnel:data:output")
        replacement[producers[frame.parameter]] = parameter
        local_ports[parameter] = frame.body
        replacement[producers[frame.result]] = (ident, "tunnel:result:output")

    for ident, node in flat_nodes.items():
        if ident not in discarded:
            record = records[ident]
            scope, _ = context(record["source"])
            label = node.get("label")
            if label == record.get("onnx_value") and label in projection.branch_names:
                node["label"] = projection.branch_names[label]
            diagrams[scope]["nodes"].append(node)
            owners[ident] = scope
    for region in projection.regions:
        diagrams[region.parent]["nodes"].append(case_nodes[region.source])
    for region in projection.loops:
        diagrams[region.parent]["nodes"].append(loop_nodes[region.source])

    for frame in projection.frames:
        diagrams[frame.parent]["nodes"].append(frame_nodes[frame.source])

    structures = [*case_nodes.values(), *loop_nodes.values(), *frame_nodes.values()]
    captures = {node["id"]: {} for node in structures}
    replacement.update((producers[alias], producers[source]) for alias, source in projection.capture_aliases.items())

    def visible(endpoint, scope, value):
        endpoint = replacement.get(endpoint, endpoint)
        if local_ports.get(endpoint, owners[endpoint[0]]) == scope:
            return endpoint
        require(scope in enclosing, "if_scope", scope, "An If value refers to a different branch.")
        parent, case = enclosing[scope]
        source = visible(endpoint, parent, value)
        cache = captures[case["id"]]
        if source not in cache:
            port = f"capture-{len(cache) + 1}"
            cache[source] = port
            case["boundary"]["inputs"].append({"id": port, "type": terminal_type(value)})
            wire(parent, stable_id("wire", f"{case['id']}/{port}"), source, (case["id"], f"tunnel:{port}:input"))
        return case["id"], f"tunnel:{cache[source]}:output"

    for edge in flat_edges:
        if edge["id"] in discarded:
            continue
        scope = owners[edge["to"]["node"]]
        origin = edge["from"]
        source = visible((origin["node"], origin["port"]), scope, records[edge["id"]].get("onnx_value"))
        wire(scope, edge["id"], source, (edge["to"]["node"], edge["to"]["port"]))
    for region in projection.regions:
        case = case_nodes[region.source]
        ident = case["id"]
        if not region.selected_branch:
            source = visible(producers[region.condition], region.parent, region.condition)
            wire(region.parent, stable_id("wire", ident + "/selector"), source, (ident, "selector"))
        for branch in region.arms.values():
            for ordinal, value in enumerate(branch.results):
                source = visible(producers[value], branch.scope, value)
                wire(branch.scope, stable_id("wire", f"{branch.scope}/result/{ordinal}"), source,
                     (ident, f"tunnel:result-{ordinal + 1}:input"))
    for region in projection.loops:
        ident = loop_nodes[region.source]["id"]
        if region.count is not None:
            wire(region.parent, stable_id("wire", ident + "/count"),
                 visible(producers[region.count], region.parent, region.count), (ident, "count"))
        for ordinal, value in enumerate(region.initial, 1):
            wire(region.parent, stable_id("wire", f"{ident}/initial/{ordinal}"),
                 visible(producers[value], region.parent, value), (ident, f"tunnel:initial-{ordinal}:input"))
        for ordinal, (value, _) in enumerate(region.indexed_inputs, 1):
            wire(region.parent, stable_id("wire", f"{ident}/indexed/{ordinal}"),
                 visible(producers[value], region.parent, value), (ident, f"tunnel:indexed-{ordinal}:input"))
        if region.continuation is not None:
            value = region.continuation
            wire(region.body, stable_id("wire", f"{ident}/body/0"),
                 visible(producers[value], region.body, value), (ident, "condition"))
        for ordinal, value in enumerate(region.yielded, 1):
            wire(region.body, stable_id("wire", f"{ident}/body/{ordinal}"),
                 visible(producers[value], region.body, value), (ident, f"tunnel:result-{ordinal}:input"))

    for frame in projection.frames:
        ident = frame_nodes[frame.source]["id"]
        wire(frame.parent, stable_id("wire", ident + "/input"),
             visible(producers[frame.incoming], frame.parent, frame.incoming), (ident, "tunnel:data:input"))
        wire(frame.body, stable_id("wire", ident + "/output"),
             visible(producers[frame.yielded], frame.body, frame.yielded), (ident, "tunnel:result:input"))

    sequence_ids = {node["id"] for node in frame_nodes.values()}
    for case in structures:
        for side, direction in (("left", "inputs"), ("right", "outputs")):
            ports = case["boundary"][direction]
            for index, port in enumerate(ports, 1):
                contract = {k: v for k, v in port.items() if k not in ("id", "type")}
                case["structure_tunnels"].append({"id": port["id"], "value_type": port["type"], **contract,
                    "normalized_position": 0.30 + STRUCTURE_TUNNEL_WALL_FRACTION * index / (len(ports) + 1),
                    "side": side, "output_from_structure": side == "right"})
                if case["id"] in sequence_ids:
                    case["structure_tunnels"][-1]["studio_sequence_frame"] = "modifier"

    def pack(body, x, y):
        """Allocate nested frames using each region's own columns."""
        columns = {}
        for node in body["nodes"]:
            columns.setdefault(node["layout"]["x"], []).append(node)
        max_y = y
        for column in sorted(columns):
            next_y = y
            width = 0
            for node in sorted(columns[column], key=lambda item: item["layout"]["y"]):
                layout = node["layout"]
                layout.update(x=x, y=next_y)
                if node["kind"] == "structure":
                    size = [pack(region["diagram"], x + 70, next_y + 72) for region in node["regions"]]
                    layout["width"] = max(275, 60 + max(end_x - x for end_x, _ in size))
                    layout["height"] = max(180, 34 + max(end_y - next_y for _, end_y in size))
                    wall_ports = max(len(node["boundary"][side]) for side in ("inputs", "outputs"))
                    if wall_ports > 8:
                        # Short bodies can still have many tunnels. Keep enough wall
                        # space for the 13-unit tunnel and the taller shift register.
                        tunnel_height = math.ceil(WIDE_STRUCTURE_TUNNEL_PITCH * (wall_ports + 1)
                                                  / STRUCTURE_TUNNEL_WALL_FRACTION)
                        layout["height"] = max(layout["height"], tunnel_height)
                    if node["id"] in sequence_ids:
                        node["regions"][0]["studio_width"] = layout["width"]
                width = max(width, layout["width"])
                next_y += layout["height"] + 34
            x += width + 76
            max_y = max(max_y, next_y)
        return x, max_y

    pack(diagram, 100, 96)
    names = projection.branch_names
    receipt["objects"] = [record for record in receipt["objects"] if record["frog_id"] not in discarded]
    for record in (*receipt["objects"], *receipt["initializers"], *receipt["transformations"]):
        record["source"] = context(record["source"])[1]
        for key in ("onnx_value", "name"):
            if key in record:
                record[key] = names.get(record[key], record[key])
        for key in ("inputs", "outputs"):
            if key in record:
                record[key] = [names.get(value, value) for value in record[key]]
    for region in projection.regions:
        node = case_nodes[region.source]
        record = {"frog_id": node["id"], "source": region.source, "op_type": region.operation,
                  "representation": node["type"], "regions": {branch: arm.scope for branch, arm in region.arms.items()}}
        if region.selected_branch:
            record["selected_branch"] = region.selected_branch
            record["selection_basis"] = "ONNX input shape contract" if region.proven_input_shapes else "Immutable ONNX values"
            if region.proven_input_shapes:
                record["input_shape_contracts"] = dict(region.proven_input_shapes)
        receipt["objects"].append(record)
    for region in projection.loops:
        node = loop_nodes[region.source]
        receipt["objects"].append({"frog_id": node["id"], "source": region.source,
            "op_type": region.operation, "representation": node["type"], "body": region.body,
            "state_registers": len(region.initial) - region.scan_accumulators,
            "indexed_outputs": len(region.results) - len(region.initial)})
        if region.scan_accumulators:
            receipt["objects"][-1]["scan_accumulators"] = region.scan_accumulators
        if region.indexed_inputs:
            receipt["objects"][-1]["indexed_inputs"] = len(region.indexed_inputs)
    for frame in projection.frames:
        node = frame_nodes[frame.source]
        receipt["objects"].append({"frog_id": node["id"], "source": frame.source, "op_type": frame.title,
            "representation": node["type"], "body": frame.body, "source_operator": "FlexAttention",
            "original_source": frame.source.split("/attribute/", 1)[0],
            "source_domain": FLEX_DOMAIN, "source_opset": 1})
    for record in (*receipt["objects"], *receipt["initializers"], *receipt["transformations"]):
        if "/attention/" in record["source"]:
            record.update(original_source=record["source"].split("/attention/", 1)[0],
                          source_operator="FlexAttention", source_domain=FLEX_DOMAIN, source_opset=1)
    if projection.frames or any(node.domain == FLEX_DOMAIN for node in projection.original.graph.node):
        receipt["opset_import"] = {item.domain: item.version for item in projection.original.opset_import}
    receipt["compatibility"] = describe(projection)
    receipt["layout"] = "dependency columns within native structure regions"


def validate(frontend, stage, document_name):
    document = stage / document_name
    revision = json.loads(document.read_text(encoding="utf-8"))["draft_revision"]
    result = subprocess.run([str(frontend), "validate", "--source", str(document),
                             "--source-uri", "import:/onnx/" + quote(document_name), "--document-id", "onnx:studio:draft",
                             "--fir-document-id", "onnx:studio:fir", "--source-format", "frog.document.draft",
                             "--source-version", str(revision), "--fir-version", "0.1",
                             "--max-source-bytes", str(16 * 1024 * 1024), "--diagnostics-output",
                             str(stage / "frontend-diagnostics.json")],
                            check=False, capture_output=True, timeout=90)
    if result.returncode:
        diagnostics = stage / "frontend-diagnostics.json"
        detail = diagnostics.read_text(encoding="utf-8") if diagnostics.exists() else result.stderr.decode(errors="replace")
        raise ImportRefusal("frontend_refused", "/", detail)


def analyze(data, resource_base=None):
    report = {"format": "frog.import.analysis.v1", "kind": "onnx", "sha256": hashlib.sha256(data).hexdigest(),
              "status": "out_of_profile", "diagnostics": [], "transformations": []}
    try:
        raw = decode_model(data)
        report["content"] = describe(raw)
        model = prepare_model(raw, report["sha256"], resource_base, report["transformations"])
        if isinstance(model,NativeTensorGraph):
            draft, receipt = convert(model,report["sha256"])
            report.update(status="compatible",profile=NATIVE_RESOURCE_PROFILE,
                          execution="native",objects=len(draft["diagram"]["nodes"]),
                          resources=len(model.resources))
            return report
        if isinstance(model,CompactGraph):
            report.update(execution="Python / NumPy (Python Nodes)")
            report.update(status="compatible",profile="onnx.tensor.v1",resource_sha256=model.identity)
            return report
        if isinstance(model, (ConditionalImport, GradientImport)):
            convert(model, report["sha256"])
        report.update(status="compatible", content=describe(model))
    except ImportRefusal as error:
        report["diagnostics"].append(error.diagnostic)
        report["status"] = "invalid" if error.diagnostic["code"] in ("onnx_import.decode", "onnx_import.checker") else "out_of_profile"
        if "content" in report and report["status"] != "invalid":
            # Independent compatibility facts can be reported together. Do not
            # infer secondary type errors from an invalid/missing intermediate.
            for i, n in enumerate(raw.graph.node):
                if n.domain == FLEX_DOMAIN and n.op_type == "FlexAttention":
                    continue
                if n.domain or (n.op_type not in OPERATIONS and n.op_type not in STRUCTURES):
                    d = {"code": "onnx_import.operation_unavailable", "source": f"/graph/node/{i}",
                         "message": f"Unsupported operator {n.domain or 'ai.onnx'}::{n.op_type} ({n.name})."}
                    if not any(x["source"] == d["source"] for x in report["diagnostics"]): report["diagnostics"].append(d)
            for field in ("input", "output"):
                for i, v in enumerate(getattr(raw.graph, field)):
                    try: shape(v, f"/graph/{field}/{i}")
                    except ImportRefusal as problem:
                        if not any(x["source"] == problem.diagnostic["source"] for x in report["diagnostics"]): report["diagnostics"].append(problem.diagnostic)
    except (ValueError, DecodeError) as error:
        report.update(status="invalid", diagnostics=[{"code": "onnx_import.decode", "source": "/", "message": str(error)}])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("onnx_file", type=Path)
    parser.add_argument("--frontend", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--analyze", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--expected-sha256", default="")
    parser.add_argument("--language", choices=tuple(UI), default="en")
    args = parser.parse_args()
    if not args.analyze and (args.frontend is None or args.output is None):
        parser.error("--frontend and --output are required for conversion")
    output = args.output.resolve() if args.output else None
    data = None
    try:
        require(output is None or not output.exists(), "destination_exists", "/", "The destination must be new.")
        start = time.perf_counter()
        data = open_model_source(args.onnx_file)
        if args.analyze:
            report = analyze(data, args.onnx_file.parent)
            if args.report: args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(report, ensure_ascii=False))
            return 0
        digest = hashlib.sha256(data).hexdigest()
        require(not args.expected_sha256 or digest == args.expected_sha256,
                "source_changed", "/", "The selected source differs from its analyzed bytes. Analyze the file again.")
        transformations = []
        model = prepare_model(decode_model(data), digest, args.onnx_file.parent, transformations)
        checked = time.perf_counter()
        draft, receipt = convert(model, digest, args.language)
        if transformations:
            receipt["transformations"][:0] = transformations
        document_name = args.onnx_file.stem + ".frog"
        # A legal .onnx filename can be one unit too long for the .frog extension.
        if (len(document_name.encode("utf-16-le")) > 510 if os.name == "nt"
                else len(os.fsencode(document_name)) > 255):
            document_name = "onnx-" + digest[:12] + ".frog"
        metadata = draft["metadata"]
        draft["title"] = metadata["name"] = Path(document_name).stem
        metadata["description"] = f"Source (ONNX): {args.onnx_file.resolve()}\n{metadata['description']}"
        converted = time.perf_counter()
        output.parent.mkdir(parents=True, exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix=".onnx-import-", dir=output.parent))
        try:
            for filename, value in ((document_name, draft), ("onnx-mapping.json", receipt)):
                (stage / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (stage / "original.onnx").write_bytes(data)
            if isinstance(model,CompactGraph):
                require(compact.graph_identity(model.model,digest,args.onnx_file.parent,stage)==model.identity,
                        "source_changed","/graph","An external tensor changed during conversion.")
            if isinstance(model,NativeTensorGraph):
                for key, raw in model.resources.items():
                    dest=stage/(key+".frogdata")
                    dest.write_bytes(raw)
                    require(source_digest(dest)==key,"resource_digest","/graph","Numeric resource changed.")
            validate(args.frontend.resolve(strict=True), stage, document_name)
            validated = time.perf_counter()
            receipt["timings"].update(analysis_ms=(checked-start)*1000, conversion_ms=(converted-checked)*1000,
                                      frontend_ms=(validated-converted)*1000)
            (stage / "onnx-mapping.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if isinstance(model,NativeTensorGraph):
                report = dict(format="frog.import.analysis.v1",kind="onnx",status="compatible",
                              profile=NATIVE_RESOURCE_PROFILE,sha256=digest,execution="native",
                              resources=len(model.resources),content=describe(model.model),
                              diagnostics=[],transformations=transformations)
            elif isinstance(model,CompactGraph):
                report = dict(format="frog.import.analysis.v1",kind="onnx",status="compatible",
                              profile="onnx.tensor.v1",sha256=digest,resource_sha256=model.identity,
                              content=describe(model.model),diagnostics=[],transformations=[])
            else:
                report = analyze(data, args.onnx_file.parent)
            report.update(frontend_admitted=True, root_document=document_name,
                          objects=len(draft["diagram"]["nodes"]), wires=len(draft["diagram"]["edges"]))
            (stage / "import-analysis.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            require(source_digest(args.onnx_file) == digest and source_digest(stage / "original.onnx") == digest,
                    "source_changed", "/", "The selected model changed during preparation. Analyze the current file again; no result was published.")
            os.rename(stage, output)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
        end = time.perf_counter()
        print(f"ONNX_IMPORT_PASS checker_ms={(checked-start)*1000:.3f} "
              f"prepare_publish_ms={(end-checked)*1000:.3f} "
              f"nodes={len(draft['diagram']['nodes'])} edges={len(draft['diagram']['edges'])}")
    except ImportRefusal as error:
        print(json.dumps(error.diagnostic, ensure_ascii=False))
        return 2
    except MemoryError:
        print(json.dumps({"code": "onnx_import.memory", "source": "/",
                          "message": "Insufficient memory to decode or convert this ONNX model."}))
        return 2
    except (OSError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"code": "onnx_import.io_or_timeout", "source": "/", "message": str(error)}))
        return 2
    finally:
        if data is not None:
            data.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
