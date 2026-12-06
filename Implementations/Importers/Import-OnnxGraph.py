# SPDX-License-Identifier: Apache-2.0
"""Import supported, schema-checked ONNX operations into an editable Studio draft."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.parse import quote

import onnx
from google.protobuf.message import DecodeError
from onnx import TensorProto, checker, numpy_helper, shape_inference


MAX_MODEL_BYTES = 1024 * 1024
MAX_NODES = 24
MAX_DECLARATIONS = 64
MAX_NAME_LENGTH = 48
MAX_PORTS = 8
NUMERIC_BINARY = ("Add", "Sub", "Mul")
UNARY_TILES = {'Exp': ('frog.studio.math.exponential.exponential', ('x',)), 'Log': ('frog.studio.math.exponential.natural_logarithm', ('x',)), 'Tanh': ('frog.studio.math.hyperbolic.tanh', ('x',)), 'Sinh': ('frog.studio.math.hyperbolic.sinh', ('x',)), 'Cosh': ('frog.studio.math.hyperbolic.cosh', ('x',)), 'Asinh': ('frog.studio.math.hyperbolic.asinh', ('x',)), 'Acosh': ('frog.studio.math.hyperbolic.acosh', ('x',)), 'Atanh': ('frog.studio.math.hyperbolic.atanh', ('x',)), 'Sin': ('frog.studio.math.trigonometric.sin', ('x',)), 'Cos': ('frog.studio.math.trigonometric.cos', ('x',)), 'Tan': ('frog.studio.math.trigonometric.tan', ('x',)), 'Asin': ('frog.studio.math.trigonometric.asin', ('x',)), 'Acos': ('frog.studio.math.trigonometric.acos', ('x',)), 'Atan': ('frog.studio.math.trigonometric.atan', ('x',)), 'Sqrt': ('frog.math.sqrt', ('in',)), 'Neg': ('frog.core.neg', ('in',)), 'Abs': ('frog.core.abs', ('in',)), 'Ceil': ('frog.math.ceil', ('in',)), 'Floor': ('frog.math.floor', ('in',)), 'Round': ('frog.math.round', ('in',)), 'Sign': ('frog.math.sign', ('in',))}
NATIVE_ELEMENTWISE = {'Exp': ('frog.core.tensor.exp.v1', ('data',)), 'Log': ('frog.core.tensor.log.v1', ('data',)), 'Tanh': ('frog.core.tensor.tanh.v1', ('data',)), 'Sinh': ('frog.core.tensor.sinh.v1', ('data',)), 'Cosh': ('frog.core.tensor.cosh.v1', ('data',)), 'Asinh': ('frog.core.tensor.asinh.v1', ('data',)), 'Acosh': ('frog.core.tensor.acosh.v1', ('data',)), 'Atanh': ('frog.core.tensor.atanh.v1', ('data',)), 'Sin': ('frog.core.tensor.sin.v1', ('data',)), 'Cos': ('frog.core.tensor.cos.v1', ('data',)), 'Tan': ('frog.core.tensor.tan.v1', ('data',)), 'Asin': ('frog.core.tensor.asin.v1', ('data',)), 'Acos': ('frog.core.tensor.acos.v1', ('data',)), 'Atan': ('frog.core.tensor.atan.v1', ('data',)), 'Sqrt': ('frog.core.tensor.sqrt.v1', ('data',)), 'PRelu': ('frog.core.tensor.prelu.v1', ('data', 'slope')), 'Relu': ('frog.core.tensor.relu.v1', ('data',)), 'Elu': ('frog.core.tensor.elu.v1', ('data',)), 'ThresholdedRelu': ('frog.core.tensor.thresholdedrelu.v1', ('data',)), 'Sigmoid': ('frog.core.tensor.sigmoid.v1', ('data',)), 'Softplus': ('frog.core.tensor.softplus.v1', ('data',)), 'Softsign': ('frog.core.tensor.softsign.v1', ('data',)), 'LeakyRelu': ('frog.core.tensor.prelu.v1', ('data',))}
SEQUENCES = {
    "SequenceEmpty": ("empty", ()), "SequenceConstruct": ("construct", ("data",)),
    "SequenceAt": ("at", ("data","position")), "SequenceInsert": ("insert", ("data","item","position")),
    "SequenceErase": ("erase", ("data","position")), "SequenceLength": ("length", ("data",)),
    "SplitToSequence": ("split", ("data","sizes")), "ConcatFromSequence": ("concat", ("data",))
}

def sequence_descriptor(value):
    return value.type.sequence_type.elem_type.tensor_type if value.type.HasField("sequence_type") and value.type.sequence_type.elem_type.HasField("tensor_type") else None

def sequence_results(graph):
    return ({v for n in graph.node if n.op_type in (*TEXT_OPS,*CAST_OPS,*REARRANGE_OPERATORS,*SLICE_FAMILY,*TENSOR_CREATION,*PREDICATES,*AXIS_INDEX,*COMPOSED_FUNCTIONS,*NORMALIZATION_ACTIVATIONS,*LOSS_OPS,*INDEXED_OPS,*QUANTIZATION_OPS,*GEOMETRY_OPS,*SELECTION_OPS,*SPECTRAL_OPS,*RESAMPLING_OPS,*LP_POOL_OPS,"Attention") for v in [*n.input,*n.output] if v} | {n.output[0] for n in graph.node if n.op_type in ("SequenceAt","ConcatFromSequence") and n.output}
            | {v for n in graph.node if n.op_type in SEQUENCES for v in n.input if v})

def geometry_outputs(graph):
    large = ({v for n in graph.node if n.op_type in (*COMPOSED_FUNCTIONS,*NORMALIZATION_ACTIVATIONS,*LOSS_OPS,*INDEXED_OPS,*QUANTIZATION_OPS,*GEOMETRY_OPS,*SELECTION_OPS,*SPECTRAL_OPS,*RESAMPLING_OPS,"Attention","MaxPool") for v in [*n.input,*n.output] if v}
            | {v for n in graph.node if n.op_type in REARRANGE_OPERATORS for v in n.output}
            | {v for n in graph.node if n.op_type=="InstanceNormalization" for v in [n.input[0],*n.output] if v})
    limits = dict.fromkeys(large, 65536)
    for n in graph.node:
        if n.op_type in LP_POOL_OPS:
            limits.update({v: 131072 for v in [*n.input, *n.output] if v})
    return limits


def value_shape(v, location, dynamic, large_numeric=None):
    limits = large_numeric or {}
    element=sequence_descriptor(v)
    if element is not None:
        require(element.elem_type in {TensorProto.BOOL,*NUMERIC_TYPES},"type_unavailable",location,"Unsupported sequence element type.")
        return None
    if v.name in dynamic and v.type.HasField("tensor_type"):
        t=v.type.tensor_type
        require(t.elem_type in CAST_TYPES and t.HasField("shape"),"type_unavailable",location,"A sequence result tensor requires a known rank and element type.")
        dims=tuple(d.dim_value if d.HasField("dim_value") else None for d in t.shape.dim)
        limit=limits.get(v.name,4096) if t.elem_type in DRAWABLE_NUMERIC else 4096
        require(len(dims)<=16 and all(0<=d<=limit for d in dims if d is not None) and math.prod(d for d in dims if d is not None)<=limit,"shape_unavailable",location,"The declared sequence result exceeds the tensor profile.")
        return dims
    drawable = v.type.HasField("tensor_type") and v.type.tensor_type.elem_type in DRAWABLE_NUMERIC
    return shape(v,location,limit=limits.get(v.name,4096) if drawable else 4096)

def sequence_ports(node,schema,where):
    supplied=list(node.input)
    while supplied and not supplied[-1]:supplied.pop()
    require(schema.min_input<=len(supplied)<=min(schema.max_input,32) and all(supplied) and len(node.output)==1 and node.output[0],"operator_schema",where,"Invalid sequence arity.")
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
        require(types[arg] in (TensorProto.INT32,TensorProto.INT64) and (len(shapes[arg])<=1 if op=="SplitToSequence" else shapes[arg]==()),"type_unavailable",where,"Expected a signed scalar position or split sizes.")

TEXT_OPS = {"StringNormalizer":("string-normalize",("data",)), "StringConcat":("string-concat",("data","other")),
            "StringSplit":("string-split",("data",))}
def utf8_text(value):
    return value.decode("utf8") if isinstance(value,bytes) else str(value)

def text_ports(node,schema,location):
    required_outputs=2 if node.op_type=="StringSplit" else 1
    require(len(node.input)==len(TEXT_OPS[node.op_type][1]) and all(node.input) and
            len(node.output)==required_outputs and all(node.output),"operator_schema",location,"Incorrect number of string inputs or outputs.")
    attributes={a.name:a for a in node.attribute}
    require(len(attributes)==len(node.attribute) and all(k in schema.attributes and a.type==schema.attributes[k].type
            for k,a in attributes.items()),"attribute_unavailable",location,"Invalid text attribute.")
    for name in ("action","case_change_action","locale","delimiter"):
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


CAST_OPS={"Cast":("cast",("data",)), "CastLike":("cast-like",("data","like"))}
REARRANGE_OPERATORS={
    "Tile":("tile",("data","repeats")),
    "SpaceToDepth":("space-to-depth",("data",)),
    "DepthToSpace":("depth-to-space",("data",)),
    "ConvTranspose":("conv-transpose",("data","weights","bias")),
}

def geometry_ports(node,schema,where):
    op=node.op_type
    if op=="Tile":
        require(schema.since_version>=6,"operator_schema",where,"Historical Tile uses scalar axis and tiles inputs.")
    n=len(node.input)
    require((n in (2,3) and all(node.input[:2]) if op=="ConvTranspose" else n==len(schema.inputs) and all(node.input))
        and len(node.output)==1 and node.output[0],"operator_schema",where,"Unexpected geometric operator connections.")
    attrs={a.name:a for a in node.attribute}
    require(len(attrs)==len(node.attribute) and all(k in schema.attributes and v.type==int(schema.attributes[k].type) for k,v in attrs.items())
        and all(k in attrs for k,v in schema.attributes.items() if v.required),"attribute_unavailable",where,"Unexpected or missing geometry attribute.")

def validate_geometry(node,shapes,types,where):
    op=node.op_type; x=node.input[0]; y=node.output[0]
    names=[v for v in [*node.input,y] if v]
    require(all(v in types and v in shapes and shapes[v] is not None and None not in shapes[v] for v in names),
            "shape_unavailable",where,"Concrete tensor dimensions are required for diagram projection.")
    data,output=shapes[x],shapes[y]
    require(types[x]==types[y] and types[x] in CAST_TYPES,"type_unavailable",where,"The result must preserve the data element type.")
    require(len(data)==len(output)<=16,"shape_unavailable",where,"The operation preserves tensor rank.")
    if op=="Tile":
        require(types[node.input[1]]==TensorProto.INT64 and shapes[node.input[1]]==(len(data),),
                "shape_unavailable",where,"Expected one I64 repeat per data dimension.")
        return
    a={v.name:onnx.helper.get_attribute_value(v) for v in node.attribute}
    if op in ("SpaceToDepth","DepthToSpace"):
        size=a["blocksize"];require(len(data)==4 and 0<size<=0xffffffff and a.get("mode",b"DCR") in (b"DCR",b"CRD"),
                "geometry_attribute",where,"Expected a rank-four tensor, a positive block size and DCR or CRD mode.")
        n,c,h,w=data
        if op=="DepthToSpace":
            valid=c%(size*size)==0;expected=(n,c//(size*size),h*size,w*size)
        else:
            valid=h%size==w%size==0;expected=(n,c*size*size,h//size,w//size)
        require(valid and expected==output,"shape_unavailable",where,"Block size and output dimensions do not agree.")
        return
    weights=shapes[node.input[1]];axes=len(data)-2;group=a.get("group",1)
    require(1<=axes<=14 and len(weights)==len(data) and group>0 and data[1]==weights[0] and data[1]%group==0 and weights[1]>0,
            "convolution_group",where,"Weights must have C input channels and M/group output channels.")
    require(types[x] in (TensorProto.FLOAT,TensorProto.DOUBLE) and all(types[v]==types[x] for v in names),
            "type_unavailable",where,"Expected matching FLOAT or DOUBLE convolution operands.")
    if len(node.input)>2 and node.input[2]:
        require(shapes[node.input[2]]==(group*weights[1],),"convolution_bias",where,"Expected one bias per output channel.")
    kernel=list(weights[2:]);stride=a.get("strides",[1]*axes);dil=a.get("dilations",[1]*axes)
    extra=a.get("output_padding",[0]*axes);pads=a.get("pads",[0]*(2*axes));mode=a.get("auto_pad",b"NOTSET")
    require(a.get("kernel_shape",kernel)==kernel and len(stride)==len(dil)==len(extra)==axes and len(pads)==2*axes
            and all(0<v<=0xffffffff for v in kernel+stride+dil) and all(0<=v<=0xffffffff for v in extra+pads)
            and all(e<max(s,d) for e,s,d in zip(extra,stride,dil)) and mode in (b"NOTSET",b"VALID",b"SAME_UPPER",b"SAME_LOWER")
            and not ("pads" in a and mode!=b"NOTSET"),"convolution_geometry",where,"Invalid transpose convolution geometry.")
    extents=a.get("output_shape")
    if extents is None:
        extents=[n*s if mode.startswith(b"SAME_") else (n-1)*s+e+(k-1)*d+1-b-f
                 for n,s,e,k,d,b,f in zip(data[2:],stride,extra,kernel,dil,pads[:axes],pads[axes:])]
    require((data[0],weights[1]*group,*extents)==output,"shape_unavailable",where,"The declared output shape differs from the kernel geometry.")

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
    require("consumed_inputs" not in attrs,"attribute_unavailable",where,"Legacy destructive alias declarations are outside this profile.")

def check_slice_family(node,shapes,types,opset,where):
    op=node.op_type; x=node.input[0]; y=node.output[0]
    names=[v for v in [*node.input,y] if v]
    require(all(v in types and v in shapes and shapes[v] is not None and None not in shapes[v] for v in names),
            "shape_unavailable",where,"Native diagram projection requires concrete tensor dimensions.")
    shape=shapes[x]; out=shapes[y]
    schema=onnx.defs.get_schema(op,opset,"")
    allowed=schema.type_constraints[0].allowed_type_strs
    leaf="tensor("+TensorProto.DataType.Name(types[x]).lower()+")"
    require(types[x]==types[y] and leaf in allowed and types[x] in CAST_TYPES,"type_unavailable",where,"The output must preserve a supported data type.")
    if op=="Slice":
        require(0<len(shape)==len(out)<=16,"shape_unavailable",where,"Slice requires matching positive input and output ranks.")
        if len(node.input)>1:
            template=node.input[1]; vector=shapes[template]
            require(types[template] in (TensorProto.INT32,TensorProto.INT64) and len(vector)==1 and vector[0]<=len(shape) and
                    all(types[v]==types[template] and shapes[v]==vector for v in node.input[1:] if v),
                    "type_unavailable",where,"Use I32 or I64 index vectors of the same length and element type.")
        return
    require(out==shape and types[x] in (TensorProto.FLOAT,TensorProto.DOUBLE),"type_unavailable",where,"Expected FLOAT or DOUBLE data with shape-preserving output.")
    if op=="InstanceNormalization":
        require(len(shape)>=3 and all(types[v]==types[x] and shapes[v]==(shape[1],) for v in node.input[1:]),
                "shape_unavailable",where,"Expected per-channel scale and bias.")

TENSOR_CREATION = {
    "ConstantOfShape": ("constant-of-shape", ("shape",)),
    "EyeLike": ("eye-like", ("data",)),
    "Shape": ("shape-of", ("data",)),
    "Size": ("size-of", ("data",)),
}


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
    require(all(v in types and v in shapes and shapes[v] is not None and None not in shapes[v] for v in (x,y)),
            "shape_unavailable", where, "Expected fixed dimensions for the diagram projection.")
    schema = onnx.defs.get_schema(node.op_type, version, "")
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    for v, param in ((x, schema.inputs[0]), (y, schema.outputs[0])):
        label = "tensor(" + TensorProto.DataType.Name(types[v]).lower() + ")"
        require(types[v] in CAST_TYPES and label in allowed[param.type_str],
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
        require(len(dims) == 2 and dims == out, "shape_unavailable", where, "Expected a matrix of the input shape.")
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
    schema = onnx.defs.get_schema(node.op_type, version, "")
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    variables = {}
    for v,p in zip([*node.input,*node.output],[*schema.inputs,*schema.outputs],strict=True):
        require(v in shapes and v in types,"type_unavailable",where,"Unresolved operand or output type.")
        sequence = shapes[v] is None
        require((sequence and node.op_type == "Identity") or (not sequence and None not in shapes[v]),
                "shape_unavailable",where,"Expected fixed tensor dimensions or an Identity sequence.")
        t = types[v]
        label = "tensor(" + TensorProto.DataType.Name(t).lower() + ")"
        if sequence:
            label = "seq(" + label + ")"
        require(t in CAST_TYPES and label in allowed.get(p.type_str,[p.type_str]) and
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
        expected = math_broadcast([shapes[v] for v in node.input],where)
    if node.op_type=="Mod" and schema.since_version < 28:
        real = CAST_TYPES[types[node.input[0]]].startswith(("f","bf"))
        require(real == bool(attrs.get("fmod",0)), "type_unavailable",where,
                "This older Mod schema requires fmod for floating-point data and floor mode for integers.")
    require(shapes[node.output[0]]==expected,"shape_unavailable",where,"Unexpected broadcast result dimensions.")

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

def check_axis_index(node,shapes,types,version,where):
    op=node.op_type
    schema=onnx.defs.get_schema(op,version,"")
    allowed={c.type_param_str:c.allowed_type_strs for c in schema.type_constraints}
    variables={}
    for names,params in ((node.input,schema.inputs),(node.output,schema.outputs)):
        for name,param in zip(names,params):
            if not name:continue
            require(name in types and name in shapes and shapes[name] is not None and None not in shapes[name],
                    "shape_unavailable",where,"Expected fixed tensor type and extents.")
            t=types[name];label="tensor("+TensorProto.DataType.Name(t).lower()+")"
            require(t in CAST_TYPES and label in allowed.get(param.type_str,[param.type_str]) and
                    variables.setdefault(param.type_str,t)==t,"type_unavailable",where,"Unsupported "+op+" element type.")
    dims=shapes[node.input[0]];rank=len(dims);target=shapes[node.output[0]]
    attrs={a.name:a.i for a in node.attribute}
    if op in ("ArgMin","ArgMax","TopK"):
        axis=attrs.get("axis",-1 if op=="TopK" else 0)
        require(-rank<=axis<rank,"shape_unavailable",where,"Axis is outside the data rank.")
        axis%=rank
        require(dims[axis]>0,"shape_unavailable",where,"The selected axis must have elements.")
        if op=="TopK":
            require(len(target)==rank and target==shapes[node.output[1]] and 0<target[axis]<=dims[axis]
                    and dims[:axis]+dims[axis+1:]==target[:axis]+target[axis+1:],"shape_unavailable",where,"Invalid TopK result shape.")
            if len(node.input)>1:
                require(shapes[node.input[1]]==(1,),"shape_unavailable",where,"K must be a one-element I64 vector.")
            else:require(attrs["k"]==target[axis],"shape_unavailable",where,"K does not match the output width.")
        else:
            expected=dims[:axis]+((1,) if attrs.get("keepdims",1) else ())+dims[axis+1:]
            require(target==expected,"shape_unavailable",where,"Invalid index reduction shape.")
    else:
        require(target==dims,"shape_unavailable",where,"Result must retain the data shape.")
        if op in ("CumSum","CumProd"):
            require(rank>0 and shapes[node.input[1]]==(),"shape_unavailable",where,"Expected data and a scalar scan axis.")
        elif op=="Trilu":
            require(rank>=2 and (len(node.input)==1 or not node.input[1] or shapes[node.input[1]]==()),
                    "shape_unavailable",where,"Expected a matrix or batch and an optional scalar offset.")
        else:
            batch=attrs.get("batch_axis",1);time=attrs.get("time_axis",0)
            require(rank>=2 and batch in (0,1) and time==1-batch and shapes[node.input[1]]==(dims[batch],),
                    "shape_unavailable",where,"Invalid sequence axes or length-vector shape.")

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
    require(attrs.get("consumed_inputs",[0]) in ([0],[1]) and attrs.get("stash_type",1)==1 and
            attrs.get("p",2) in (1,2) and attrs.get("approximate",b"none") in (b"none",b"tanh"),
            "attribute_unavailable",where,"Unsupported storage hint, stash type, norm order or approximation.")

def check_normalization(node,shapes,types,version,where):
    op=node.op_type
    k=node.input[0]; shape=shapes[k]; leaf=types[k]
    norm=op in ("RMSNormalization","LayerNormalization","GroupNormalization","LpNormalization")
    allowed=(TensorProto.FLOAT,) if norm else (TensorProto.FLOAT,TensorProto.FLOAT16,TensorProto.BFLOAT16,TensorProto.DOUBLE)
    schema=onnx.defs.get_schema(op,version)
    schema_types=next(t.allowed_type_strs for t in schema.type_constraints if t.type_param_str==schema.inputs[0].type_str)
    require(leaf in allowed and "tensor("+TensorProto.DataType.Name(leaf).lower()+")" in schema_types and
            all(types.get(v)==leaf for v in [*node.input,*node.output] if v),"type_unavailable",where,
            "Unsupported element type for this version or normalization precision.")
    require(all(v in shapes and shapes[v] is not None and None not in shapes[v] for v in [*node.input,*node.output] if v)
            and shape==shapes[node.output[0]],"shape_unavailable",where,"Expected a shape-preserving operation.")
    a={v.name:onnx.helper.get_attribute_value(v) for v in node.attribute}
    if op=="SwiGLU":
        require(shapes[node.input[1]]==shape,"shape_unavailable",where,"Gate and value tensors must have the same shape.")
    if not norm:return
    rank=len(shape)
    axis=a.get("axis",-1)
    require(rank and -rank<=axis<rank,"shape_unavailable",where,"Expected an axis inside the data rank.")
    if op=="GroupNormalization":
        groups=a["num_groups"]
        require(rank>=3 and groups>0 and shape[1]>0 and not shape[1]%groups,"shape_unavailable",where,"Invalid channel-group partition.")
        count=groups if schema.since_version==18 else shape[1]
        require(all(shapes[v]==(count,) for v in node.input[1:]),"shape_unavailable",where,"Unexpected scale or bias vector.")
    elif op in ("RMSNormalization","LayerNormalization"):
        for v in node.input[1:]:
            if not v:continue
            s=shapes[v]
            require(len(s)<=rank and all(x==1 or x==y for x,y in zip(reversed(s),reversed(shape))),
                    "shape_unavailable",where,"Scale or bias cannot broadcast to data.")
        stats=shape[:axis%rank]+(1,)*(rank-axis%rank)
        require(all(shapes[v]==stats for v in node.output[1:] if v),"shape_unavailable",where,"Unexpected statistics shape.")

LOSS_OPS = {'SoftmaxCrossEntropyLoss': ('softmax-cross-entropy-loss', ('data', 'targets', 'weights')), 'NegativeLogLikelihoodLoss': ('negative-log-likelihood-loss', ('data', 'targets', 'weights'))}

def check_loss(node,shapes,types,where):
    data,target=node.input[:2]
    attrs={a.name:onnx.helper.get_attribute_value(a) for a in node.attribute}
    reduction=attrs.get("reduction",b"mean")
    require(reduction in (b"none",b"mean",b"sum"),"attribute_unavailable",where,"Unknown loss reduction.")
    require(types.get(data)==TensorProto.FLOAT and types.get(target) in (TensorProto.INT64,TensorProto.INT32) and
            all(types.get(v)==TensorProto.FLOAT for v in [*node.input[2:],*node.output] if v),"type_unavailable",where,
            "Expected FLOAT data and weights and integer class labels.")
    keys=[v for v in [*node.input,*node.output] if v]
    require(all(v in shapes and shapes[v] is not None and None not in shapes[v] for v in keys),
            "shape_unavailable",where,"Loss operands require known ranks and dimensions.")
    shape=shapes[data];labels=shapes[target]
    require(len(shape)>=2 and shape[1]>0 and labels==shape[:1]+shape[2:] and
            all(shapes[v]==(shape[1],) for v in node.input[2:] if v),"shape_unavailable",where,
            "Expected class scores [N,C,...], target indices [N,...] and optional weights [C].")
    require(shapes[node.output[0]]==(labels if reduction==b"none" else ()) and
            all(shapes[v]==shape for v in node.output[1:] if v),"shape_unavailable",where,"Loss result dimensions disagree with reduction.")

INDEXED_OPS = {'GatherElements': ('gather-elements', ('data', 'indices')), 'GatherND': ('gather-nd', ('data', 'indices')), 'Scatter': ('scatter', ('data', 'indices', 'updates')), 'ScatterElements': ('scatter-elements', ('data', 'indices', 'updates')), 'ScatterND': ('scatter-nd', ('data', 'indices', 'updates'))}

def check_indexed(node, shapes, types, version, where):
    data, indices = node.input[:2]
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    tuples = node.op_type.endswith("ND")
    scatter = node.op_type.startswith("Scatter")
    supported = {TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.BOOL, TensorProto.STRING,
                 TensorProto.INT8, TensorProto.INT16, TensorProto.INT32, TensorProto.INT64,
                 TensorProto.UINT8, TensorProto.UINT16, TensorProto.UINT32, TensorProto.UINT64}
    leaf = types.get(data)
    index_types = {TensorProto.INT64} if tuples else {TensorProto.INT32, TensorProto.INT64}
    require(leaf in supported and types.get(indices) in index_types and
            all(types.get(v) == leaf for v in [*node.input[2:], *node.output]),
            "type_unavailable", where, "Unsupported data or index type for the indexed operator.")
    allowed = {b"none"}
    if version >= 16:
        allowed.update((b"add", b"mul"))
    if version >= 18:
        allowed.update((b"max", b"min"))
    reduction = attrs.get("reduction", b"none")
    require(reduction in allowed and (reduction == b"none" or leaf != TensorProto.STRING),
            "attribute_unavailable", where, "The reduction is unavailable for this opset or data type.")
    require(all(v in shapes and shapes[v] is not None and None not in shapes[v]
                for v in [*node.input, *node.output]), "shape_unavailable", where,
            "The indexed operator requires known ranks and dimensions.")
    d, ix = shapes[data], shapes[indices]
    require(d and ix, "shape_unavailable", where, "Data and indices must have positive rank.")
    if tuples:
        batches = attrs.get("batch_dims", 0)
        width = ix[-1]
        require(0 <= batches < min(len(d), len(ix)) and 0 < width <= len(d) - batches and
                d[:batches] == ix[:batches], "shape_unavailable", where, "Invalid index tuple or batch dimensions.")
        selected = ix[:-1] + d[batches + width:]
    else:
        axis = attrs.get("axis", 0)
        require(len(ix) == len(d) and -len(d) <= axis < len(d) and
                all(i == axis % len(d) or size <= d[i] for i, size in enumerate(ix)),
                "shape_unavailable", where, "Index dimensions are incompatible with the selected axis.")
        selected = ix
    require(not scatter or shapes[node.input[2]] == selected, "shape_unavailable", where,
            "Updates must match the shape selected by the indices.")
    require(shapes[node.output[0]] == (d if scatter else selected), "shape_unavailable", where,
            "Result shape differs from the indexed result.")

RESAMPLING_OPS = {
    "Resize": ("resize", ("data", "roi", "scales", "sizes")),
    "GridSample": ("grid-sample", ("data", "grid")),
}
RESAMPLING_SCHEMAS = {"Resize": 19, "GridSample": 22}
RESIZE_STRINGS = {
    "mode": (b"nearest", b"linear", b"cubic"),
    "coordinate_transformation_mode": (b"half_pixel", b"half_pixel_symmetric", b"pytorch_half_pixel",
                                       b"align_corners", b"asymmetric", b"tf_crop_and_resize"),
    "nearest_mode": (b"round_prefer_floor", b"round_prefer_ceil", b"floor", b"ceil"),
    "keep_aspect_ratio_policy": (b"stretch", b"not_larger", b"not_smaller"),
}
GRID_STRINGS = {"mode": RESIZE_STRINGS["mode"], "padding_mode": (b"zeros", b"border", b"reflection")}


def check_resampling(node, shapes, types, version, where):
    op = node.op_type
    schema = onnx.defs.get_schema(op, version).since_version
    require(schema == RESAMPLING_SCHEMAS[op], "operator_schema", where,
            f"{op} schema {schema} is outside the native resampling profile.")
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    enums = GRID_STRINGS if op == "GridSample" else RESIZE_STRINGS
    require(all(key not in attrs or attrs[key] in valid for key, valid in enums.items()),
            "attribute_unavailable", where, f"Unsupported {op} interpolation, coordinate or padding option.")
    configuration_flags = ("align_corners",) if op == "GridSample" else ("antialias", "exclude_outside")
    require(all(attrs.get(key, 0) in (0, 1) for key in configuration_flags),
            "attribute_unavailable", where, f"Invalid {op} Boolean option.")
    signal, rest = node.input[0], list(node.input[1:])
    result = node.output[0]
    real = (TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.FLOAT16, TensorProto.BFLOAT16)
    require(types.get(signal) in real and types.get(result) == types[signal],
            "type_unavailable", where, f"{op} requires a real tensor and a result of the same type.")
    source, target = shapes.get(signal), shapes.get(result)
    require(source is not None and target is not None and None not in source and
            len(source) == len(target) and 1 <= len(source) <= 16,
            "shape_unavailable", where, f"{op} requires known input dimensions and a result of the same rank.")
    if op == "GridSample":
        grid = rest[0]
        require(types.get(grid) in real, "type_unavailable", where, "GridSample coordinates must be real.")
        dims = shapes.get(grid)
        require(len(source) >= 3 and dims is not None and None not in dims and len(dims) == len(source) and
                dims[0] == source[0] and dims[-1] == len(source) - 2,
                "shape_unavailable", where, "GridSample needs one coordinate per spatial axis and the same batch count.")
        expected = (*source[:2], *dims[1:-1])
        require(all(actual is None or actual == wanted for actual, wanted in zip(target, expected, strict=True)),
                "shape_unavailable", where, "GridSample result dimensions disagree with the grid.")
        return

    roi, scales, sizes = rest + [""] * (3 - len(rest))
    axes = list(attrs.get("axes", range(len(source))))
    rank = len(source)
    require(bool(axes) and all(-rank <= axis < rank for axis in axes) and
            len({axis % rank for axis in axes}) == len(axes),
            "shape_unavailable", where, "Resize axes must be distinct and inside the input rank.")
    for value, type_id, count in ((roi, TensorProto.FLOAT, 2 * len(axes)),
                                  (scales, TensorProto.FLOAT, len(axes)), (sizes, TensorProto.INT64, len(axes))):
        if not value:
            continue
        require(types.get(value) == type_id and shapes.get(value) in ((0,), (count,)),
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
    require(all(i in selected or dst is None or dst == src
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
    "MaxUnpool": (9, 11, 22), "RoiAlign": (10, 16, 22), "Upsample": (7, 9),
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
        require(1 <= len(node.input) <= 32 and all(node.input), "operator_schema", where,
                "Einsum requires between one and 32 ordered operands.")
    require(len(attrs) == len(node.attribute) and
            all(k in schema.attributes and a.type == schema.attributes[k].type for k, a in attrs.items()) and
            all(not a.required or k in attrs for k, a in schema.attributes.items()),
            "attribute_unavailable", where, "Unexpected geometry attribute.")
    allowed_strings = {
        ("RoiAlign", "coordinate_transformation_mode"): (b"half_pixel", b"output_half_pixel"),
        ("RoiAlign", "mode"): (b"avg", b"max"),
        ("Upsample", "mode"): (b"nearest", b"linear"),
        ("TensorScatter", "mode"): (b"linear", b"circular"),
    }
    for key, field in attrs.items():
        if field.type == onnx.AttributeProto.STRING and (node.op_type, key) != ("Einsum", "equation"):
            require(field.s in allowed_strings.get((node.op_type, key), ()),
                    "attribute_unavailable", where, f"Unsupported {node.op_type} {key}.")
    if "align_corners" in attrs:
        require(attrs["align_corners"].i in (0, 1), "attribute_unavailable", where, "align_corners must be zero or one.")


def window_geometry_options(node, version):
    options = []
    attrs = {field.name: onnx.helper.get_attribute_value(field) for field in node.attribute}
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
    require(len(parts) <= 2 and len(terms) == len(node.input) <= 32 and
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
    schema = onnx.defs.get_schema(op, version)
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    formals = [schema.inputs[0]] * len(node.input) if op == "Einsum" else schema.inputs
    for actual, formal in [*zip(node.input, formals), *zip(node.output, schema.outputs)]:
        if not actual:
            continue
        dtype = types.get(actual)
        require(dtype in CAST_TYPES, "type_unavailable", where, "Geometry requires a native tensor element type.")
        canonical = f"tensor({TensorProto.DataType.Name(dtype).lower()})"
        require(canonical in allowed.get(formal.type_str, [formal.type_str]), "type_unavailable", where,
                "The connected tensor type is outside the operator schema.")
        require(actual in shapes and shapes[actual] is not None, "shape_unavailable", where,
                "Geometry requires known tensor ranks.")

    source, result = node.input[0], node.output[0]
    shape, output = shapes[source], shapes[result]
    rank, result_rank = len(shape), len(output)
    leaf = CAST_TYPES[types[source]]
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

    require(types[source] == types[result] and leaf not in ("i4", "u4", "i2", "u2") and
            not leaf.startswith(("f8", "f4")), "type_unavailable", where,
            "The dense native geometry profile must preserve the element type.")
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
        require(leaf not in ("bool", "string"), "type_unavailable", where, "Column accumulation needs numeric tensor cells.")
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
        require(rank > 0, "shape_unavailable", where, "Upsample expects at least one axis.")
        if len(node.input) > 1:
            demand(shapes[node.input[1]], (rank,))
        else:
            require(len(attrs["scales"]) == rank and all(math.isfinite(x) and x >= 1 for x in attrs["scales"]),
                    "shape_unavailable", where, "Upsample scales must be finite and at least one.")
        require(attrs.get("mode") != b"linear" or real, "type_unavailable", where,
                "Native linear Upsample requires real tensor cells.")
        demand(output, (None,) * rank)


RECURRENT_OPS = {"RNN", "GRU", "LSTM"}
RECURRENT_INPUTS = ("data", "weight", "recurrent_weight", "bias", "sequence_lens", "initial_hidden")
EXPLICIT_RANDOM_SHAPE = {"RandomUniform", "RandomNormal"}
RANDOM_LIKE = {"RandomUniformLike", "RandomNormalLike"}
RANDOM_OPS = EXPLICIT_RANDOM_SHAPE | RANDOM_LIKE | {"Bernoulli", "Multinomial"}
DETECTION_OPS = {"NonMaxSuppression", "DeformConv"}
ML_DOMAIN = 'ai.onnx.ml'
ML_TENSOR_OPS = {'Binarizer': ('ml-binarizer', ('data',)), 'Normalizer': ('ml-normalizer', ('data',)), 'Scaler': ('ml-scaler', ('data',)), 'Imputer': ('ml-imputer', ('data',)), 'ArrayFeatureExtractor': ('ml-array-feature-extractor', ('data', 'indices'))}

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
    "TfIdfVectorizer": (9,),
    "NonMaxSuppression": (10, 11), "DeformConv": (19, 22),
    **{op: (1, 22) for op in EXPLICIT_RANDOM_SHAPE | RANDOM_LIKE},
    "Bernoulli": (15, 22), "Multinomial": (7, 22),
    **{op: (7, 14, 22) for op in RECURRENT_OPS},
    "BitCast": (26,), "Compress": (9, 11, 28), "NonZero": (9, 13),
    "OneHot": (9, 11, 28), "Range": (11, 27), "Unique": (11, 28), "Dropout": (1, 6, 7, 10, 12, 13, 22),
    "CausalConvWithState": (27,), "LinearAttention": (27,),
}
SELECTION_OUTPUTS = {
    "RNN": ("result", "hidden_state"),
    "GRU": ("result", "hidden_state"),
    "LSTM": ("result", "hidden_state", "cell_state"),
    "Unique": ("result", "indices", "inverse_indices", "counts"),
    "CausalConvWithState": ("result", "present_state"), "LinearAttention": ("result", "present_state"),
}
SELECTION_OPTIONAL_INPUTS = {"Dropout", "CausalConvWithState", "LinearAttention"} | RECURRENT_OPS | DETECTION_OPS


def selection_ports(node, schema, where):
    attrs = {a.name: a for a in node.attribute}
    required_inputs = sum(f.option == onnx.defs.OpSchema.FormalParameterOption.Single for f in schema.inputs)
    required_outputs = sum(f.option == onnx.defs.OpSchema.FormalParameterOption.Single for f in schema.outputs)
    inputs_valid = (schema.min_input <= len(node.input) <= schema.max_input and all(node.input[:required_inputs])
                    if node.op_type in SELECTION_OPTIONAL_INPUTS else len(node.input) == len(schema.inputs) and all(node.input))
    require(schema.since_version in SELECTION_SCHEMAS[node.op_type] and inputs_valid and
            schema.min_output <= len(node.output) <= schema.max_output and all(node.output[:required_outputs]),
            "operator_schema", where, "Unexpected selection operator version or arity.")
    supplied = [value for value in node.output if value]
    require(len(supplied) == len(set(supplied)), "operator_schema", where, "Repeated selection output.")
    if node.op_type in RECURRENT_OPS:
        require(supplied, "operator_schema", where, "At least one recurrent output must be named.")
    require(len(attrs) == len(node.attribute) and
            all(k in schema.attributes and a.type == schema.attributes[k].type for k, a in attrs.items()) and
            all(not a.required or k in attrs for k, a in schema.attributes.items()),
            "attribute_unavailable", where, "Unexpected selection attribute.")
    if node.op_type == "Dropout":
        if "ratio" in attrs:
            require(0.0 <= attrs["ratio"].f < 1.0, "attribute_unavailable", where,
                    "Dropout ratio must be in [0, 1).")
        if schema.since_version < 7 and len(node.output) > 1 and node.output[1]:
            test = attrs.get("is_test")
            require(test is None or not test.i, "operator_schema", where,
                    "This historical Dropout schema leaves its mask undefined in test mode.")
    if node.op_type == "CausalConvWithState" and "activation" in attrs:
        require(attrs["activation"].s in (b"none", b"silu", b"swish"), "attribute_unavailable", where,
                "Causal convolution activation must be none, silu or swish.")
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
    if "sorted" in attrs:
        require(attrs["sorted"].i in (0, 1), "attribute_unavailable", where, "Unique sorted must be zero or one.")
    if "stash_type" in attrs:
        require(attrs["stash_type"].i in (TensorProto.FLOAT, TensorProto.DOUBLE), "attribute_unavailable", where,
                "Range intermediate precision must be FLOAT or DOUBLE.")


def selection_options(node, version):
    attrs = {a.name: a.i for a in node.attribute}
    source = node.op_type
    options = []
    if source == "NonMaxSuppression":
        return [("center_point_box", TensorProto.BOOL, bool(attrs["center_point_box"]), "center_point_box")] \
            if "center_point_box" in attrs else []
    if node.domain == ML_DOMAIN:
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
        return [(name, formats[name], value, name) for name, value in view_attributes(node).items()]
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
        if "update_rule" in values:
            options.append(("update_rule", TensorProto.STRING, values["update_rule"].s, "update_rule"))
        if "scale" in values:
            options.append(("scale", TensorProto.FLOAT, values["scale"].f, "scale"))
        return options
    if source == "CausalConvWithState":
        return [("activation", TensorProto.STRING, arg.s, "activation")
                for arg in node.attribute if arg.name == "activation"]
    if source == "BitCast":
        options.append(("prototype", attrs["to"], 0, "to"))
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
    hidden = attributes.get("hidden_size", shapes[r][2])
    if hidden is None and shapes[w][1] is not None:
        hidden = shapes[w][1] // gate_count
    require(hidden is None or 0 < hidden <= 0xFFFFFFFF // (2 * gate_count),
            "shape_unavailable", where, "Invalid recurrent hidden width.")
    rows = None if hidden is None else hidden * gate_count
    demand(shapes[r], (directions, rows, hidden))
    demand(shapes[w], (directions, rows, shapes[x][2]))
    sequence, batch = shapes[x][layout], shapes[x][1 - layout]
    state_shape = (batch, directions, hidden) if layout else (directions, batch, hidden)
    result_shape = (batch, sequence, directions, hidden) if layout else (sequence, directions, batch, hidden)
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


def validate_selection(node, shapes, types, version, where):
    op = node.op_type
    schema = onnx.defs.get_schema(op, version)
    allowed = {c.type_param_str: c.allowed_type_strs for c in schema.type_constraints}
    for actual, formal in [*zip(node.input, schema.inputs), *zip(node.output, schema.outputs)]:
        if not actual:
            continue
        dtype = types.get(actual)
        require(dtype in CAST_TYPES, "type_unavailable", where, "Selection requires a native tensor element type.")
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
    if op == "LinearAttention":
        query, key, value, past, decay, beta = (list(node.input) + [""] * 6)[:6]
        for connected in (key, value, decay, beta, result):
            if connected:
                require(types[connected] == types[query], "type_unavailable", where,
                        "Linear attention activation tensors must use the query element type.")
        present = node.output[1]
        require(types[present] == types[past or query], "type_unavailable", where,
                "Linear attention state output uses the past state element type, or the query type for a zero state.")
        demand(shape, (None, None, None))
        batch, steps, query_width = shape
        key_shape, value_shape = shapes[key], shapes[value]
        demand(key_shape, (batch, steps, None))
        demand(value_shape, (batch, steps, None))
        q_heads, kv_heads = attrs["q_num_heads"], attrs["kv_num_heads"]
        known_widths = ((query_width, q_heads), (key_shape[2], kv_heads), (value_shape[2], kv_heads))
        require(all(width is None or width % heads == 0 for width, heads in known_widths),
                "shape_unavailable", where, "Linear attention packed dimensions must divide by their head counts.")
        q_depth, k_depth, v_depth = (None if width is None else width // heads for width, heads in known_widths)
        demand((q_depth,), (k_depth,))
        key_depth = k_depth if k_depth is not None else q_depth
        if decay:
            demand(shapes[decay], (batch, steps, None))
            decay_width = shapes[decay][2]
            require(decay_width is None or key_depth is None or decay_width in (kv_heads, kv_heads * key_depth),
                    "shape_unavailable", where, "Linear attention decay may be per head or per key feature.")
        if beta:
            demand(shapes[beta], (batch, steps, None))
            require(shapes[beta][2] in (None, 1, kv_heads), "shape_unavailable", where,
                    "Linear attention beta may be shared or per key/value head.")
        state = (batch, kv_heads, key_depth, v_depth)
        if past:
            demand(shapes[past], state)
        demand(shapes[present], state)
        demand(output, (batch, steps, None if v_depth is None else q_heads * v_depth))
    elif op == "CausalConvWithState":
        connected = [v for v in [*node.input, *node.output] if v]
        require(all(types[v] == types[source] for v in connected), "type_unavailable", where,
                "Causal convolution uses a single element type for all tensors.")
        weight = shapes[node.input[1]]
        demand(shape, (None, None, None))
        demand(weight, (shape[1], 1, None))
        require(shape[1] != 0 and weight[2] != 0, "shape_unavailable", where,
                "Causal convolution requires a nonzero channel count and kernel width.")
        history = None if weight[2] is None else weight[2] - 1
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
        require(not shapes[depth] and types[result] == types[values], "type_unavailable", where,
                "OneHot requires a scalar depth and preserves the element type of values.")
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

def check_quantization(node, shapes, types, where):
    op=node.op_type
    ins=list(node.input)
    outs=list(node.output)
    values=[v for v in ins+outs if v]
    require(all(v in shapes and shapes[v] is not None and None not in shapes[v] and types.get(v) in DRAWABLE_NUMERIC
                for v in values),"shape_unavailable",where,"Expected supported dense numeric tensors with known shapes.")
    dims=lambda k: tuple(shapes[k])
    scalar=lambda k: dims(k) in ((),(1,))
    same=lambda a,b: dims(a)==dims(b) or (scalar(a) and scalar(b))
    def check(ok,msg): require(ok,"quantization_profile",where,msg)
    attrs={a.name:onnx.helper.get_attribute_value(a) for a in node.attribute}
    real={TensorProto.FLOAT,TensorProto.FLOAT16,TensorProto.BFLOAT16}
    byte={TensorProto.UINT8,TensorProto.INT8}
    qtypes={*byte,TensorProto.UINT16,TensorProto.INT16,TensorProto.UINT4,TensorProto.INT4,TensorProto.UINT2,TensorProto.INT2,
            TensorProto.FLOAT4E2M1, TensorProto.FLOAT8E4M3FN, TensorProto.FLOAT8E5M2,
            TensorProto.FLOAT8E4M3FNUZ,TensorProto.FLOAT8E5M2FNUZ}
    if op=="DynamicQuantizeLinear":
        check(types[ins[0]]==TensorProto.FLOAT and [types[v] for v in outs]==[TensorProto.UINT8,TensorProto.FLOAT,TensorProto.UINT8],
              "Dynamic quantization requires FLOAT data and returns UINT8, FLOAT and UINT8.")
        check(dims(ins[0])==dims(outs[0]) and all(not dims(v) for v in outs[1:]),"Unexpected dynamic quantization output shapes.")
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
        check(inferred==types[out] and dims(x)==dims(out),"Unexpected quantization output type or shape.")
        check(attrs.get("precision",0) in (real|{0}) and attrs.get("saturate",1) in (0,1),"Unsupported precision or saturation mode.")
        block=attrs.get("block_size",0)
        check(block>=0,"Negative block size.")
        if block or not scalar(s):
            axis=attrs.get("axis",1)
            check(-len(dims(x))<=axis<len(dims(x)),"Quantization axis outside data rank.")
            axis%=len(dims(x))
            expected=list(dims(x))
            expected[axis]=(expected[axis]+block-1)//block if block else expected[axis]
            check(dims(s)==(tuple(expected) if block else (expected[axis],)),"Scale shape does not match quantization grid.")
        return
    scaled=op.startswith("QLinear")
    conv=op.endswith("Conv") or op=="ConvInteger"
    a,b=ins[0],ins[3 if scaled else 1]
    check(types[a] in byte and types[b] in byte,"This product profile accepts signed and unsigned 8-bit operands.")
    da,db=dims(a),dims(b)
    check(bool(da) and bool(db),"Product requires positive rank.")
    if conv:
        check(len(da)>=3 and len(da)==len(db),"Convolution data and filters must have the same rank of at least three.")
        ap,bp=(),(db[0],)
    else:
        def parameter_shape(shape,left):
            if len(shape)==1:return ()
            if len(shape)==2:return (shape[0 if left else 1],)
            return (*shape[:-2],shape[-2],1) if left else (*shape[:-2],1,shape[-1])
        ap,bp=parameter_shape(da,True),parameter_shape(db,False)
        check(da[-1]==(db[-2] if len(db)>1 else db[0]),"Contracting dimensions differ.")
    for i,typ,shape in ([(1,None,ap),(2,types[a],ap),(4,None,bp),(5,types[b],bp),(6,None,()),(7,types[outs[0]],())] if scaled
                        else [(2,types[a],ap),(3,types[b],bp)]):
        if i>=len(ins) or not ins[i]:continue
        v=ins[i]
        check((types[v]==typ if typ else types[v] in ({TensorProto.FLOAT} if conv else real)) and
              (scalar(v) or dims(v)==shape),"Unsupported scale or zero-point type or shape.")
    if scaled:
        check(types[outs[0]] in byte and types[ins[1]]==types[ins[4]]==types[ins[6]] and
              all(same(ins[i],ins[i+1]) for i in [1,4,6]),"Scale and zero-point pairs must match.")
        if conv and len(ins)>8 and ins[8]:
            check(types[ins[8]]==TensorProto.INT32 and dims(ins[8])==bp,"Expected an I32 bias per output channel.")
    else:check(types[outs[0]]==TensorProto.INT32,"Integer products require an I32 result.")

OPERATIONS = {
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
NUMERIC_NAMES = {leaf: {"i": "Int", "u": "UInt", "f": "Float"}[leaf[0]] + leaf[1:]
                 for leaf in NUMERIC_TYPES.values()}
# Visible size names mirror Studio's numeric widget representations.
COMPACT_CAST_TYPES = {
    TensorProto.FLOAT16: ("f16","Float16"), TensorProto.BFLOAT16: ("bf16","BFloat16"),
    TensorProto.FLOAT8E4M3FN: ("f8e4m3fn","Float8E4M3FN"), TensorProto.FLOAT8E4M3FNUZ: ("f8e4m3fnuz","Float8E4M3FNUZ"),
    TensorProto.FLOAT8E5M2: ("f8e5m2","Float8E5M2"), TensorProto.FLOAT8E5M2FNUZ: ("f8e5m2fnuz","Float8E5M2FNUZ"),
    TensorProto.FLOAT8E8M0: ("f8e8m0","Float8E8M0"), TensorProto.FLOAT4E2M1: ("f4e2m1","Float4E2M1"),
    TensorProto.INT2: ("i2","Int2"), TensorProto.UINT2: ("u2","UInt2"),
    TensorProto.INT4: ("i4","Int4"), TensorProto.UINT4: ("u4","UInt4"),
}
DRAWABLE_NUMERIC={**NUMERIC_TYPES,**{kind:fields[0] for kind,fields in COMPACT_CAST_TYPES.items()}}
CAST_TYPES={TensorProto.STRING:"string",TensorProto.BOOL:"bool",**DRAWABLE_NUMERIC}
NUMERIC_NAMES.update(COMPACT_CAST_TYPES.values())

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


def require(condition, code, location, message):
    if not condition:
        raise ImportRefusal(code, location, message)


def stable_id(kind, name):
    digest = hashlib.sha256(name.encode("utf-8")).hexdigest()
    return f"onnx-{kind}-{digest[:24]}"


def bounds(x, y, width, height):
    return {"x": x, "y": y, "width": width, "height": height}


def shape(value, location, limit=4096):
    typ = value.type
    require(typ.HasField("tensor_type"), "type_unavailable", location, "Expected a tensor declaration.")
    tensor = typ.tensor_type
    require(tensor.elem_type in {TensorProto.STRING, TensorProto.BOOL, *NUMERIC_TYPES}, "type_unavailable", location,
            "Expected BOOL or a supported numeric tensor.")
    require(tensor.HasField("shape"), "shape_unavailable", location, "An explicit shape is required; unknown rank is not a scalar.")
    dimensions = tensor.shape.dim
    require(len(dimensions) <= 16 and all(d.HasField("dim_value") and 0 <= d.dim_value <= limit for d in dimensions)
            and math.prod(d.dim_value for d in dimensions) <= limit, "shape_unavailable", location,
            f"An editable tensor requires fixed rank up to 16 and at most {limit} cells.")
    return tuple(d.dim_value for d in dimensions)


def describe(model):
    def declaration(v):
        t = v.type.tensor_type
        return {"name": v.name, "type": TensorProto.DataType.Name(t.elem_type) if t.elem_type else "UNDEFINED",
                "shape": [d.dim_value if d.HasField("dim_value") else d.dim_param or "?" for d in t.shape.dim]
                         if t.HasField("shape") else None}
    return {"ir_version": model.ir_version,
            "opsets": [{"domain": x.domain or "ai.onnx", "version": x.version} for x in model.opset_import],
            "inputs": [declaration(v) for v in model.graph.input],
            "outputs": [declaration(v) for v in model.graph.output],
            "operations": [{"name": n.name, "domain": n.domain or "ai.onnx", "operator": n.op_type} for n in model.graph.node],
            "initializers": [{"name": t.name, "type": TensorProto.DataType.Name(t.data_type), "shape": list(t.dims),
                              "encoding": "external" if t.data_location == TensorProto.EXTERNAL else "raw_data" if t.HasField("raw_data") else "typed_fields"}
                             for t in model.graph.initializer],
            "available_profile": {"cast_only_legacy_opsets": [1, MIN_OPSET-1], "ir": [MIN_IR, MAX_IR], "ai.onnx_opset": [MIN_OPSET, MAX_OPSET],
                                  "operators": [op for op in OPERATIONS if op not in ML_TENSOR_OPS],
                                  "ai.onnx.ml": {"opsets": [1, 5], "operators": list(ML_TENSOR_OPS)}, "types": ["BOOL", *(TensorProto.DataType.Name(t) for t in NUMERIC_TYPES)],
                                  "shape_profiles": {"BOOL": "fixed tensors on typed reductions and views; legacy logical gates accept scalar or rank-1 length 1..64",
                                                     "numeric_binary": "matching numeric types, fixed rank 0..16, up to 4096 cells"}}}


def model_shapes(model):
    dynamic=sequence_results(model.graph)
    large=geometry_outputs(model.graph)
    result = {v.name: value_shape(v, "/graph/value/" + v.name,dynamic,large)
              for group in (model.graph.input, model.graph.output, model.graph.value_info) for v in group}
    result.update({t.name: tuple(t.dims) for t in model.graph.initializer})
    return result


def name(value, location, maximum=MAX_NAME_LENGTH):
    require(bool(value) and len(value) <= maximum and all(ch.isprintable() for ch in value),
            "name_unavailable", location, "Expected a nonempty printable name within the preview size budget.")


def constant_tensor(op, location):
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
    shape(onnx.helper.make_tensor_value_info("literal", tensor.data_type, list(tensor.dims)), location)
    arr = numpy_helper.to_array(tensor)
    require(arr.dtype.kind != "f" or np.isfinite(arr).all(), "initializer_value", location,
            "A non-finite constant requires an exact draft encoding.")
    return tensor



LP_POOL_OPS = {"LpPool": (2,11,18,22), "GlobalLpPool": (2,22)}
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

REDUCTIONS = {"Reduce"+k for k in ("Sum","Mean","Prod","Min","Max","L1","L2","LogSum","LogSumExp","SumSquare")}
VARIADIC_MATH = {"Min","Max","Sum","Mean"}
MATRIX_PRODUCTS = {"MatMul","Gemm"}
TENSOR_MATH = MATRIX_PRODUCTS | REDUCTIONS | VARIADIC_MATH | {"Div","Pow","Clip","Selu"}

def validate_math_ports(node, schema, where):
    ins = list(node.input)
    require(schema.min_input <= len(ins) <= schema.max_input and ins and ins[0] and
            len(node.output)==1 and node.output[0], "operator_schema", where, "Invalid tensor math connector count.")
    if node.op_type in VARIADIC_MATH:
        require(len(ins)<=32, "terminal_count", where, "This tile supports up to 32 ordered inputs.")
    require(all(ins) or node.op_type in REDUCTIONS or node.op_type in ("Clip","Gemm"),
            "operator_schema",where,"A required operand is missing.")
    attrs=view_attributes(node)
    require(len(attrs)==len(node.attribute) and all(a.name in schema.attributes and
            a.type==int(schema.attributes[a.name].type) for a in node.attribute) and
            all(not a.required or k in attrs for k,a in schema.attributes.items()),
            "attribute_unavailable",where,"Unknown, repeated or missing math attribute.")
    for key in ("keepdims","noop_with_empty_axes","broadcast"):
        require(attrs.get(key,0) in (0,1),"attribute_unavailable",where,key+" must be 0 or 1.")

def math_broadcast(shapes,where):
    shape=()
    for dims in shapes:
        n=max(len(shape),len(dims))
        a=(1,)*(n-len(shape))+shape
        b=(1,)*(n-len(dims))+dims
        require(all(x==y or x==1 or y==1 for x,y in zip(a,b)),"broadcast_unavailable",where,"The operand shapes cannot broadcast.")
        shape=tuple(y if x==1 else x for x,y in zip(a,b))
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
    if op in MATRIX_PRODUCTS:
        a,b=(shapes[k] for k in ins[:2])
        require(bool(a) and bool(b),"shape_unavailable",where,"A matrix product requires two non-scalar operands.")
        if op=="Gemm":
            require(len(a)==len(b)==2,"shape_unavailable",where,"Gemm requires two rank-two matrices.")
            if attrs.get("transA",0):a=a[::-1]
            if attrs.get("transB",0):b=b[::-1]
            dims=(a[0],b[1])
            require(a[1]==b[0],"shape_unavailable",where,"The two inner matrix dimensions must agree.")
            if len(ins)>2 and ins[2]:
                bias=shapes[ins[2]]
                if "broadcast" in schema.attributes and not attrs.get("broadcast",0):
                    require(bias==dims,"broadcast_unavailable",where,"This historical Gemm requires equal bias and result shapes.")
                else:
                    require(len(bias)<=2 and math_broadcast([dims,bias],where)==dims,"broadcast_unavailable",where,"Bias must broadcast into the result matrix.")
        else:
            left=(1,*a) if len(a)==1 else a
            right=(*b,1) if len(b)==1 else b
            require(left[-1]==right[-2],"shape_unavailable",where,"The two inner matrix dimensions must agree.")
            dims=math_broadcast([left[:-2],right[:-2]],where)+(left[-2],)*(len(a)>1)+(right[-1],)*(len(b)>1)
    elif op in REDUCTIONS:
        keep=attrs.get("keepdims",1)
        noop=attrs.get("noop_with_empty_axes",0)
        axes=attrs.get("axes",[])
        if len(ins)>1 and ins[1]:
            k=ins[1]
            require(len(shapes[k])==1 and shapes[k][0]<=len(src),"shape_unavailable",where,"Axes require an I64 vector of length up to the data rank.")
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
        dims=math_broadcast(operands,where)
    elif op in ("Div","Pow"):
        rhs=shapes[ins[1]]
        if "broadcast" in schema.attributes:
            if attrs.get("broadcast",0):
                trailing=len(src)-len(rhs)
                axis=attrs.get("axis",trailing)
                require(0<=axis<=trailing,"broadcast_unavailable",where,"Invalid historical broadcast axis.")
                rhs=(1,)*axis+rhs+(1,)*(trailing-axis)
                require(math_broadcast([src,rhs],where)==src,"broadcast_unavailable",where,"The left operand would expand.")
            else:require(rhs==src and "axis" not in attrs,"broadcast_unavailable",where,"Historical operands require equal shapes or explicit broadcasting.")
        dims=math_broadcast([src,rhs],where)
    if out not in types and out not in shapes:
        inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(out,leaf,dims))
        types[out],shapes[out]=leaf,dims
    require(types.get(out)==leaf and shapes.get(out)==dims,"shape_unavailable",where,"Unexpected math result type or shape.")

def validate_view_ports(node, schema, where):
    ins, outs = node.input, node.output
    require(schema.min_input <= len(ins) <= schema.max_input and ins and ins[0] and
            schema.min_output <= len(outs) <= schema.max_output and all(outs) and len(set(outs)) == len(outs),
            "operator_schema", where, "Invalid tensor transformation connectors.")
    if node.op_type in ("Concat","Split"):
        require(len(ins if node.op_type=="Concat" else outs)<=32,"terminal_count",where,"This Studio tile supports up to 32 ordered terminals.")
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
        require(types.get(name)==leaf and name in shapes and (dims is None or shapes[name]==dims),
                "shape_unavailable", where, f"Unexpected or unknown shape/type for {name}.")
    second = node.input[1] if len(node.input)>1 else ""
    if op in ("Squeeze", "Split", "Expand") and second:
        require(types[second] == TensorProto.INT64 and len(shapes[second]) == 1, "type_unavailable", where,
                "The dimensions, sizes or axes must be a one-dimensional I64 tensor.")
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
        require(all(types[v]==leaf for v in node.input) and
                all(len(s)==rank and s[:axis]+s[axis+1:]==src[:axis]+src[axis+1:] for s in tensors),
                "shape_unavailable",where,"Concat requires matching types and dimensions outside its axis.")
        dims=src[:axis]+(sum(s[axis] for s in tensors),)+src[axis+1:]
    elif op == "Split":
        n=len(node.output)
        sizes=attrs.get("split")
        if sizes is None and not second:
            chunk,remainder=divmod(src[axis],n)
            if "num_outputs" in attrs and remainder:
                chunk+=1
                sizes=[chunk]*(n-1)+[src[axis]-chunk*(n-1)]
            else:
                require(not remainder,"shape_unavailable",where,"Equal split requires a divisible dimension.")
                sizes=[chunk]*n
        if sizes is not None:
            require(len(sizes)==n and min(sizes)>=0 and sum(sizes)==src[axis],"shape_unavailable",where,"Invalid section lengths.")
        for i,k in enumerate(node.output):
            declare(k,None if sizes is None else src[:axis]+(sizes[i],)+src[axis+1:])
        ds=[shapes[k] for k in node.output]
        require(all(len(s)==rank and s[:axis]+s[axis+1:]==src[:axis]+src[axis+1:] for s in ds)
                and sum(s[axis] for s in ds)==src[axis] and (not second or shapes[second]==(n,)),
                "shape_unavailable",where,"Outputs do not form the complete axis partition.")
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
        require(len(dst)==max(rank,shapes[second][0]) and all(a==1 or a==b for a,b in zip(reversed(src),reversed(dst))),
                "shape_unavailable",where,"Declared Expand output cannot be obtained by broadcasting.")
    if op=="Squeeze" and second:
        possible = {0}
        for d in src:
            possible={j+1 for j in possible if j<len(dst) and dst[j]==d} | (possible if d==1 else set())
        require(len(dst) in possible and len(dst)==rank-shapes[second][0],"shape_unavailable",where,"Invalid squeeze result rank or dimensions.")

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
        require(all(attrs.get(a,0) in (0,1) for a in ("spatial","is_test","training_mode")),"operator_schema",where,"Expected a binary mode.")
        require(len(node.input)==5 and all(node.input) and 1<=len(node.output)<=schema.max_output and node.output[0],
                "operator_schema",where,"BatchNormalization requires five input tensors and a primary result.")
        if not training:
            require(not any(node.output[1:]),"operator_schema",where,"Inference exposes the normalized tensor.")
        elif schema.since_version>=14:
            require(len(node.output)==3 and all(node.output),"operator_schema",where,"Training requires the two updated statistics.")

def validate_pad_batch(node,schema,shapes,types,where,inferred):
    attrs,training=pad_batch_settings(node,schema);x=node.input[0]
    require(all(v in types and v in shapes for v in node.input if v),"shape_unavailable",where,"Known input shapes and types are required.")
    dtype=types[x];dims=shapes[x];rank=len(dims);y=node.output[0]
    def declare(name,leaf,shape):
        if not name:return
        if name not in types and name not in shapes and shape is not None:
            inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(name,leaf,shape))
            types[name],shapes[name]=leaf,tuple(shape)
        require(types.get(name)==leaf and name in shapes and (shape is None or shapes[name]==tuple(shape)),
                "shape_unavailable",where,"Output type or dimensions disagree with the native tensor operation.")
    if node.op_type=="BatchNormalization":
        require(rank>=1 and all(types[v] in (TensorProto.FLOAT,TensorProto.DOUBLE) for v in node.input),
                "type_unavailable",where,"Batch normalization uses dense FLOAT or DOUBLE tensors.")
        scale,bias,mean,var=node.input[1:]
        require(types[scale]==types[bias] and types[mean]==types[var] and
                (schema.since_version>=15 or types[x]==types[scale]) and (schema.since_version>=14 or types[x]==types[mean]),
                "type_unavailable",where,"The parameter types must match this normalization schema.")
        statshape=dims[1:] if not attrs.get("spatial",1) and rank>1 else (dims[1] if rank>1 else 1,)
        require(all(shapes[v]==statshape for v in node.input[1:]),"normalization_geometry",where,"Input statistics do not cover the expected channels.")
        declare(y,dtype,dims)
        for i,k in enumerate(node.output[1:]):declare(k,types[mean if i%2==0 else var],statshape)
        return
    require(dtype in (*NUMERIC_TYPES,TensorProto.BOOL),"type_unavailable",where,"Unsupported Pad element type.")
    tensors={t.name:t for t in inferred.graph.initializer}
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
            fill=node.input[2];require(types[fill]==dtype and shapes[fill]==(),"type_unavailable",where,"Fill must be a scalar of the data element type.")
        require(n<=rank and shapes[p]==(2*n,),"pad_geometry",where,"Pad expects a start and end extent for each selected axis.")
        pads=ints(p)
    expected=None
    if axes is not None:
        axes=[i+rank if i<0 else i for i in axes]
        require(len(set(axes))==len(axes) and all(0<=i<rank for i in axes),"pad_geometry",where,"Invalid or duplicate Pad axis.")
    if pads is not None and axes is not None:
        n=len(axes);expected=list(dims);empty=False
        for j,i in enumerate(axes):
            l,r=int(pads[j]),int(pads[n+j]);retained=dims[i]+min(0,l)+min(0,r)
            require(retained>=0,"pad_geometry",where,"Negative padding exceeds the input extent.")
            expected[i]=dims[i]+l+r; empty |= retained==0
        require(not empty or math.prod(expected)==0 or attrs.get("mode",b"constant")==b"constant","pad_geometry",where,"Nonconstant padding needs a source cell.")
    declare(y,dtype,expected)
    require(len(shapes[y])==rank,"shape_unavailable",where,"Pad preserves rank.")


def validate_pool(node,shapes,types,where,version):
    attrs={a.name:onnx.helper.get_attribute_value(a) for a in node.attribute}
    data=node.input[0]
    names=[data,*(name for name in node.output if name)]
    require(all(v in shapes and v in types for v in names),"shape_unavailable",where,"Pooling requires known ranks and dimensions.")
    shape=shapes[data]; n=len(shape)-2
    require(1<=n<=14,"shape_unavailable",where,"Pooling requires at least one spatial axis.")
    types_allowed=[TensorProto.FLOAT,TensorProto.DOUBLE]
    if node.op_type=="MaxPool": types_allowed += [TensorProto.INT8,TensorProto.UINT8]
    if node.op_type in LP_POOL_OPS:
        types_allowed.append(TensorProto.FLOAT16)
        if onnx.defs.get_schema(node.op_type, version).since_version >= 22:
            types_allowed.append(TensorProto.BFLOAT16)
        require(attrs.get("p",2) > 0,"pool_geometry",where,"Lp pooling needs a positive integral order.")
    require(types[data] in types_allowed and types[node.output[0]]==types[data],"type_unavailable",where,"Unsupported pooling element type.")
    if node.op_type.startswith("Global"):
        require(all(shape[2:]),"pool_geometry",where,"A global reduction needs non-empty spatial axes.")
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
            if mode.startswith(b"SAME"): out=(size+stride-1)//stride
            else:
                available=size+pads[i]+pads[n+i]-(k-1)*dilations[i]-1
                ceil=attrs.get("ceil_mode",0)
                out=(available+(stride-1 if ceil else 0))//stride+1
                if ceil: out=min(out,(size+pads[i]+stride-1)//stride)
            sizes.append(out)
    expected=(*shape[:2],*sizes)
    require(all(shapes[v]==expected for v in names[1:]),"shape_unavailable",where,"Output shape disagrees with pooling geometry.")
    if len(node.output)>1 and node.output[1]:
        require(types[node.output[1]]==TensorProto.INT64,"type_unavailable",where,"MaxPool indices require INT64.")


def validate_conv(node, shapes, types, location):
    attrs = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
    data, weights = node.input[:2]
    output = node.output[0]
    names = [name for name in (*node.input, output) if name]
    require(all(v in shapes and v in types for v in names), "shape_unavailable", location,
            "Convolution requires concrete connector types and ranks.")
    x, w = shapes[data], shapes[weights]
    dimensions = len(x) - 2
    require(1 <= dimensions <= 14 and len(w) == len(x), "shape_unavailable", location,
            "Convolution requires matching data and weight ranks of at least three.")
    require(types[data] in (TensorProto.FLOAT, TensorProto.DOUBLE) and all(types[v]==types[data] for v in names),
            "type_unavailable", location, "The native convolution currently accepts matching FLOAT or DOUBLE.")
    group = attrs.get("group", 1)
    require(group > 0 and x[1] > 0 and w[0] > 0 and x[1] == group*w[1] and w[0] % group == 0,
            "convolution_group", location, "Channel counts and groups must agree.")
    if len(node.input) == 3 and node.input[2]:
        require(shapes[node.input[2]] == (w[0],), "convolution_bias", location, "One bias per output channel is required.")
    kernel = list(w[2:])
    require(all(k > 0 for k in kernel) and attrs.get("kernel_shape",kernel) == kernel,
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
        if mode in (b"SAME_UPPER",b"SAME_LOWER"):
            extent = (size + strides[i]-1)//strides[i]
        else:
            window = (kernel[i]-1)*dilations[i]+1
            extent = (size+pads[i]+pads[i+dimensions]-window)//strides[i]+1
        extents.append(extent)
    require((x[0],w[0],*extents)==shapes[output],"shape_unavailable",location,
            "The declared output shape differs from the native convolution geometry.")


def validate_ml_tensor(node, shapes, types, where):
    allowed = (TensorProto.FLOAT, TensorProto.DOUBLE, TensorProto.INT32, TensorProto.INT64)
    op = node.op_type
    src = node.input[0]
    leaf = types[src]
    dims = shapes[src]
    require(dims is not None and None not in dims, "shape_unavailable", where,
            "An ONNX ML tensor requires fixed input extents.")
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

    for i, node in enumerate(graph.node):
        where = f"/graph/node/{i}"
        if node.domain == ML_DOMAIN:
            shapes, types = {}, {}
            for key in node.input:
                require(key in typed, "shape_unavailable", where, "ONNX ML input needs an inferred tensor declaration.")
                value = onnx.ValueInfoProto(name=key, type=typed[key])
                shapes[key] = shape(value, where)
                types[key] = value.type.tensor_type.elem_type
            leaf, dims = validate_ml_tensor(node, shapes, types, where)
            key = node.output[0]
            current = typed.get(key)
            if current is None or not current.tensor_type.HasField("shape"):
                require(current is None or current.HasField("tensor_type") and current.tensor_type.elem_type in (0, leaf),
                        "type_unavailable", where, "The result type differs from the ONNX ML schema.")
                result_type = onnx.helper.make_tensor_type_proto(leaf, dims)
                shape(onnx.ValueInfoProto(name=key, type=result_type), where)
                assign(key, result_type)
            else:
                value = onnx.ValueInfoProto(name=key, type=current)
                require(current.tensor_type.elem_type == leaf and shape(value, where) == dims,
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


def load_model(data, resource_base=None):
    try:
        model = onnx.load_model_from_string(data)
    except (ValueError, DecodeError) as error:
        raise ImportRefusal("decode", "/", str(error)) from error
    versions = [(item.domain, item.version) for item in model.opset_import]
    opsets = dict(versions)
    main_version = opsets.get("")
    legacy = {"Cast", "Equal", "Less", "Greater", "TopK", "ArgMin", "ArgMax", "HardSigmoid", "Reciprocal",
              "LpNormalization", "And", "Or", "Xor", "Not", "Identity", "Dropout"} | EXPLICIT_RANDOM_SHAPE | RANDOM_LIKE
    valid_main = main_version is None or MIN_OPSET <= main_version <= MAX_OPSET or (
        1 <= main_version < MIN_OPSET and all(n.op_type in legacy for n in model.graph.node if not n.domain))
    require(MIN_IR <= model.ir_version <= MAX_IR and bool(versions) and len(versions) == len(opsets) and
            opsets.keys() <= {"", ML_DOMAIN} and valid_main and 1 <= opsets.get(ML_DOMAIN, 1) <= 5,
            "profile_unavailable", "/opset_import",
            f"Found IR {model.ir_version}, opsets {versions}. This host covers IR {MIN_IR}..{MAX_IR}, "
            f"ai.onnx opsets {MIN_OPSET}..{MAX_OPSET} and a subset of {ML_DOMAIN} opsets 1..5.")
    require(model.HasField("graph") and not model.functions and not model.training_info,
            "regions_unavailable", "/graph", "Functions and training subgraphs are outside the admitted profile.")
    graph = model.graph
    require(not model.configuration, "profile_unavailable", "/configuration",
            "Device configurations are outside the admitted profile.")
    require(not graph.sparse_initializer, "initializer_unavailable", "/graph/sparse_initializer",
            "Sparse initializers require a different resource profile.")
    require(not graph.quantization_annotation, "profile_unavailable", "/graph/quantization_annotation",
            "Quantization annotations are outside this Boolean profile.")
    require(0 < len(graph.node) <= MAX_NODES and len(graph.input) <= MAX_PORTS and
            0 < len(graph.output) <= MAX_PORTS and
            sum(len(x) for x in (graph.input, graph.output, graph.value_info, graph.initializer)) <= MAX_DECLARATIONS,
            "graph_budget", "/graph", "Expected a bounded graph with inputs, outputs and operations.")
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
            array = numpy_helper.to_array(tensor)
            dtype = onnx.helper.tensor_dtype_to_np_dtype(tensor.data_type).name
            require(array.dtype.name == dtype and array.shape == tuple(tensor.dims), "initializer_value", path,
                    "The decoded initializer differs from the declared tensor.")
            if array.dtype.kind == "f":
                require(all(math.isfinite(v) for v in array.flat), "initializer_value", path,
                        "A non-finite initializer requires an exact draft encoding.")
        except (ValueError, TypeError, OverflowError) as error:
            raise ImportRefusal("initializer_value", path, f"{tensor.name}: {error}") from error
    for i, node in enumerate(graph.node):
        path = f"/graph/node/{i}"
        supported = node.op_type in ML_TENSOR_OPS if node.domain == ML_DOMAIN else (
            not node.domain and node.op_type in OPERATIONS and node.op_type not in ML_TENSOR_OPS)
        require(node.domain in opsets and supported,
                "operation_unavailable", path,
                f"Unsupported operator {node.domain or 'ai.onnx'}::{node.op_type} ({node.name}).")
        version = opsets[node.domain]
        try:
            schema = onnx.defs.get_schema(node.op_type, version, node.domain)
        except onnx.defs.SchemaError as error:
            raise ImportRefusal("operator_schema", path, f"{node.op_type} is undefined at opset {version}.") from error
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
        if node.op_type in TEXT_OPS:
            text_ports(node,schema,path)
            continue
        if node.op_type in SEQUENCES:
            sequence_ports(node,schema,path)
            continue
        if node.op_type in TENSOR_MATH:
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
        if node.op_type in NATIVE_ELEMENTWISE:
            require(len(node.input)==len(NATIVE_ELEMENTWISE[node.op_type][1]) and all(node.input) and
                    len(node.output)==1 and node.output[0],"operator_schema",path,"Invalid elementwise connectors.")
            allowed={"alpha"} if node.op_type in ("LeakyRelu","Elu","ThresholdedRelu") else set()
            require(all(a.name in allowed and a.type==onnx.AttributeProto.FLOAT for a in node.attribute) and
                    len({a.name for a in node.attribute})==len(node.attribute),"attribute_unavailable",path,"Unexpected activation attribute.")
            continue
        if node.op_type in UNARY_TILES:
            require(len(node.input)==len(node.output)==1 and bool(node.input[0]) and bool(node.output[0]) and not node.attribute,
                    "operator_schema",path,"Expected one input, one result and no attributes.")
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
            require(len(node.input) == (1 if legacy_axes else 2) and len(node.output) == 1,
                    "operator_schema", path, "Unexpected input or output count for this tensor shape revision.")
            if legacy_axes:
                require(len(node.attribute) == 1 and node.attribute[0].name == "axes" and
                        node.attribute[0].type == onnx.AttributeProto.INTS, "attribute_unavailable", path,
                        "Historical Unsqueeze requires its axes attribute.")
            elif node.attribute:
                require(node.op_type == "Reshape" and schema.since_version >= 14 and len(node.attribute) == 1 and
                        node.attribute[0].name == "allowzero" and node.attribute[0].type == onnx.AttributeProto.INT and
                        node.attribute[0].i in (0, 1), "attribute_unavailable", path, "Expected only allowzero=0 or 1.")
            continue
        if main_version == 6:
            require(node.op_type in NUMERIC_BINARY and schema.since_version == 6, "operator_schema", path,
                    "Opset 6 requires a qualified native implementation of the historical schema.")
            for attr in node.attribute:
                require(attr.name in {"axis", "broadcast"} and attr.type == onnx.AttributeProto.INT,
                        "attribute_unavailable", path + "/attribute", "Expected an integer axis or broadcast flag.")
            admitted = (6,)
        else:
            require(not node.attribute, "attribute_unavailable", path + "/attribute",
                    "This operator revision does not accept attributes.")
            admitted = (7, 13, 14) if node.op_type in NUMERIC_BINARY else (1,) if node.op_type == "Not" else (7,)
        require(schema.since_version in admitted and
                len(node.input) == len(OPERATIONS[node.op_type][1]) and len(node.output) == 1,
                "operator_schema", path, "The selected version/arity has no native realization in this profile.")
    dynamic, bounds = sequence_results(graph), geometry_outputs(graph)
    for field in ("input", "output", "value_info"):
        for i, value in enumerate(getattr(graph, field)):
            path = f"/graph/{field}/{i}"
            value_shape(value,path,dynamic,bounds)
            if field in ("input","output") and sequence_descriptor(value) is not None:
                raise ImportRefusal("sequence_widget",path,"This sequence interface needs an Array of tensor records in the front panel.")
            name(value.name, path + "/name")
    # The upstream function-body checker substitutes referenced attributes on this copy.
    # Supply schema defaults there while retaining the original node attributes for import provenance.
    borrowed={}
    checked=model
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
    # Reuse the official v18 function body to check historical per-group scaling.
    # A local name on the verification copy lets the current checker validate this retired schema.
    legacy_groups={}
    for i,op in enumerate(model.graph.node):
        if op.op_type!="GroupNormalization" or onnx.defs.get_schema(op.op_type,main_version).since_version!=18:continue
        if checked is model:
            checked=onnx.ModelProto()
            checked.CopyFrom(model)
        domain="frog.validation.onnx"
        if not legacy_groups:checked.opset_import.append(onnx.helper.make_opsetid(domain,1))
        spec=onnx.defs.get_schema(op.op_type,18)
        # The candidate accepts the f32 specialization; check_normalization checks the actual edge types.
        tensor=onnx.helper.make_tensor_type_proto(TensorProto.FLOAT,None).SerializeToString()
        body=onnx.FunctionProto.FromString(spec.get_context_dependent_function(op.SerializeToString(),[tensor]*3))
        require(body.node,"operator_schema",f"/graph/node/{i}","The official historical function is unavailable.")
        body.domain=domain;body.name="GroupNormalization18_"+str(i)
        legacy_groups[i]=op
        checked.functions.append(body)
        checked.graph.node[i].domain=domain
        checked.graph.node[i].op_type=body.name
    try:
        try:
            checker.check_model(checked, full_check=True)
            inferred=shape_inference.infer_shapes(checked,check_type=True,strict_mode=True,data_prop=False)
        except shape_inference.InferenceError as error:
            # ONNX 1.23.2's MVN function body hard-codes an f32 epsilon in Add.
            # The operator schema admits f64/f16 and preserves shape and element type.
            mvn=[i for i,n in enumerate(checked.graph.node) if n.op_type=="MeanVarianceNormalization"]
            if not mvn or "op_type:MeanVarianceNormalization" not in str(error) or "inconsistent type tensor(float)" not in str(error):
                raise
            checker.check_model(checked)
            probe=onnx.ModelProto()
            probe.CopyFrom(checked)
            for i in mvn:
                n=probe.graph.node[i]
                n.op_type="Identity"
                del n.attribute[:]
            checker.check_model(probe,full_check=True)
            inferred=shape_inference.infer_shapes(probe,check_type=True,strict_mode=True,data_prop=False)
            for i in mvn:inferred.graph.node[i].CopyFrom(checked.graph.node[i])
        if legacy_groups:
            for i,op in legacy_groups.items():inferred.graph.node[i].CopyFrom(op)
            del inferred.functions[:]
            del inferred.opset_import[-1]
        for i,count in borrowed.items():del inferred.graph.node[i].attribute[count:]
    except (ValueError, checker.ValidationError, shape_inference.InferenceError) as error:
        raise ImportRefusal("checker", "/graph", str(error)) from error
    if ML_DOMAIN in opsets:
        try:
            complete_ml_shapes(inferred, opsets)
        except ImportRefusal:
            raise
        except (ValueError, shape_inference.InferenceError) as error:
            raise ImportRefusal("checker", "/graph", str(error)) from error
    shapes = model_shapes(inferred)
    types = model_types(inferred)
    constants = {t.name: t for t in inferred.graph.initializer}
    if any(n.op_type in SPECTRAL_OPS for n in inferred.graph.node):
        for i, n in enumerate(inferred.graph.node):
            if n.op_type == "Constant":
                constants[n.output[0]] = constant_tensor(n, f"/graph/node/{i}")
    for i, node in enumerate(inferred.graph.node):
        names = [*node.input, node.output[0]]
        where = f"/graph/node/{i}"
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
            continue  # Validated while completing the missing ML shapes.
        if node.op_type in GEOMETRY_OPS:
            validate_window_geometry(node, shapes, types, main_version, where)
            continue
        if node.op_type in SELECTION_OPS:
            validate_selection(node, shapes, types, main_version, where)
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
            check_quantization(node,shapes,types,where)
            continue
        if node.op_type in INDEXED_OPS:
            check_indexed(node,shapes,types,main_version,where)
            continue
        if node.op_type in LOSS_OPS:
            check_loss(node,shapes,types,where)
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
            continue
        if node.op_type in TENSOR_CREATION:
            check_creation(node,shapes,types,main_version,where)
            continue
        if node.op_type in SLICE_FAMILY:
            check_slice_family(node,shapes,types,main_version,where)
            continue
        if node.op_type in REARRANGE_OPERATORS:
            validate_geometry(node,shapes,types,where)
            continue
        if node.op_type in CAST_OPS:
            check_cast(node,shapes,types,main_version,where)
            continue
        if node.op_type in TEXT_OPS:
            check_text(node,shapes,types,where)
            continue
        if node.op_type in SEQUENCES:
            check_sequence(node,shapes,types,where)
            continue
        if any(v in shapes and (shapes[v] is None or None in shapes[v]) for v in node.input if v):
            raise ImportRefusal("shape_unavailable",where,"This operation requires fixed tensor extents.")
        if node.op_type in TENSOR_MATH:
            validate_math(node,onnx.defs.get_schema(node.op_type,main_version,""),shapes,types,where,inferred)
            continue
        if node.op_type in TENSOR_VIEWS:
            validate_view(node,onnx.defs.get_schema(node.op_type,main_version,""),shapes,types,where,inferred)
            continue
        if node.op_type in PAD_BATCH:
            validate_pad_batch(node,onnx.defs.get_schema(node.op_type,main_version,""),shapes,types,where,inferred)
            continue
        if node.op_type=="PRelu":
            x,slope=node.input
            require(x in shapes and slope in shapes and types[x]==types[slope],"type_unavailable",where,"Input and slope must have the same leaf type.")
            data_shape, param=shapes[x],shapes[slope]
            rev=onnx.defs.get_schema("PRelu",main_version,"").since_version
            if rev<=6:
                require(param in ((),(1,)) or (len(data_shape)>=2 and param==(data_shape[1],)),
                        "broadcast_unavailable",where,"Historical PRelu expects a singleton or one slope per channel.")
            else:
                require(len(param)<=len(data_shape) and all(b==1 or b==a for a,b in zip(reversed(data_shape),reversed(param))),
                        "broadcast_unavailable",where,"The slope cannot expand the data shape.")
        if node.op_type in AXIS_NORMALIZATIONS:
            rank=len(shapes.get(node.input[0],()))
            revision=onnx.defs.get_schema(node.op_type,main_version,"")
            axis=next((a.i for a in node.attribute if a.name=="axis"),revision.attributes["axis"].default_value.i)
            require(-rank<=axis<rank,"normalization_axis",where,"Axis is outside the input rank.")
        if node.op_type in UNARY_TILES or node.op_type in NATIVE_ELEMENTWISE or node.op_type in AXIS_NORMALIZATIONS:
            src, dst = node.input[0], node.output[0]
            leaf=types.get(src)
            require(leaf in (TensorProto.FLOAT,TensorProto.DOUBLE),"type_unavailable",where,"Expected a native FLOAT or DOUBLE input.")
            require(src in shapes,"shape_unavailable",where,"Missing input shape.")
            if dst not in shapes and dst not in types:
                inferred.graph.value_info.append(onnx.helper.make_tensor_value_info(dst,leaf,shapes[src]))
                shapes[dst],types[dst]=shapes[src],leaf
            require(types.get(dst)==leaf and shapes.get(dst)==shapes[src],"shape_unavailable",where,"Elementwise result must preserve the input type and shape.")
            continue
        if node.op_type in POOL_OPS:
            validate_pool(node,shapes,types,where,main_version)
            continue
        if node.op_type == "Conv":
            validate_conv(node,shapes,types,where)
            continue
        if node.op_type in ("Reshape", "Unsqueeze"):
            require(all(v in shapes and v in types for v in names), "shape_unavailable", where,
                    "Tensor shape connectors require a declared rank and an available FROG carrier.")
            src, dst = node.input[0], node.output[0]
            leaf = types[src]
            schema = onnx.defs.get_schema(node.op_type, main_version, "")
            require(types[dst] == leaf and f"tensor({TensorProto.DataType.Name(leaf).lower()})" in
                    schema.type_constraints[0].allowed_type_strs, "type_unavailable", where,
                    "The shape operation must preserve an admitted data type.")
            if len(node.input) == 2:
                param = node.input[1]
                require(types[param] == TensorProto.INT64 and len(shapes[param]) == 1, "type_unavailable", where,
                        "The dimensions or axes input must be an I64 vector.")
                count = shapes[param][0]
            else:
                axes = node.attribute[0].ints
                count = len(axes)
                rank = len(shapes[dst])
                normalized = [a + rank if a < 0 else a for a in axes]
                require(len(set(normalized)) == count and all(0 <= a < rank for a in normalized),
                        "shape_unavailable", where, "Invalid historical Unsqueeze axes.")
            expected_rank = count if node.op_type == "Reshape" else len(shapes[src]) + count
            require(len(shapes[dst]) == expected_rank and math.prod(shapes[dst]) == math.prod(shapes[src]),
                    "shape_unavailable", where, "Result rank or element count differs from the shape operation.")
            continue
        if main_version == 6:
            require(all(v in shapes and v in types for v in node.input), "shape_unavailable", where,
                    "Historical operands need fixed tensor declarations.")
            left, right = (shapes[v] for v in node.input)
            attrs = {a.name: a.i for a in node.attribute}
            enabled = attrs.get("broadcast", 0)
            require(enabled in (0, 1), "broadcast_unavailable", where, "Expected broadcast=0 or broadcast=1.")
            if not enabled:
                require(left == right and "axis" not in attrs, "broadcast_unavailable", where,
                        "Without explicit broadcasting the operand shapes must match.")
            else:
                trailing = len(left) - len(right)
                axis = attrs.get("axis", trailing)
                require(0 <= axis <= trailing, "broadcast_unavailable", where, "Invalid historical broadcast axis.")
                aligned = (1,) * axis + right + (1,) * (trailing - axis)
                require(all(b == 1 or a == b for a,b in zip(left,aligned)), "broadcast_unavailable", where,
                        "The right operand cannot expand to the left operand shape at this axis.")
            out = node.output[0]
            leaf = types[node.input[0]]
            schema = onnx.defs.get_schema(node.op_type, 6, "")
            allowed = schema.type_constraints[0].allowed_type_strs
            require(f"tensor({TensorProto.DataType.Name(leaf).lower()})" in allowed, "type_unavailable", where,
                    "The operand type is outside this historical operator schema.")
            require(types[node.input[1]] == leaf, "type_unavailable", where, "Mismatched historical operand types.")
            if out not in shapes and out not in types:
                value = onnx.helper.make_tensor_value_info(out, leaf, left)
                inferred.graph.value_info.append(value)
                shapes[out], types[out] = left, leaf
            require(shapes.get(out) == left and types.get(out) == leaf, "shape_unavailable", where,
                    "A historical arithmetic result must match the left input type and shape.")
            require(leaf in NUMERIC_TYPES, "type_unavailable", where, "No native tensor carrier for this leaf.")
            continue
        require(all(v in shapes and v in types for v in names), "shape_unavailable", where,
                "An input or output has no fully inferred tensor declaration.")
        input_shapes = [shapes[v] for v in node.input]
        if node.op_type in NUMERIC_BINARY:
            require(types[names[0]] in NUMERIC_TYPES and all(types[v] == types[names[0]] for v in names),
                    "type_unavailable", where, f"{node.op_type} requires matching supported numeric tensors.")
            rank = max(map(len, input_shapes))
            left, right = [(1,) * (rank - len(s)) + s for s in input_shapes]
            expected = []
            for a, b in zip(left, right):
                require(a == b or a == 1 or b == 1, "broadcast_unavailable", where, f"Incompatible {node.op_type} dimensions.")
                expected.append(b if a == 1 else a)
            require(tuple(expected) == shapes[node.output[0]], "shape_unavailable", where,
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
    types = {v.name: (sequence_descriptor(v).elem_type if sequence_descriptor(v) is not None else v.type.tensor_type.elem_type)
             for group in (model.graph.input, model.graph.output, model.graph.value_info) for v in group}
    types.update({t.name: t.data_type for t in model.graph.initializer})
    return types


def numeric_widget(prototypes, role, leaf, shape, ident, default):
    item = copy.deepcopy(prototypes["numeric_" + role])
    item["valueType"] = leaf
    item["props"].update({"data_type.representation": leaf,
                          "data_type.named_numeric_size": NUMERIC_NAMES[leaf],
                          "representation.kind": NUMERIC_NAMES[leaf].lower()})
    item["props"].pop("data.default", None)
    if leaf=="f8e8m0":
        item["state"]["value"]=item["props"]["value"]=2.0**-127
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
        props["elements"] = [{"indices": list(index), "kind": "number", "value": v.item()}
                             for index, v in np.ndenumerate(np.asarray(default).reshape(shape))]
    return array, f"array<{leaf},rank={rank}>" if rank > 1 else f"array:{leaf}"


def convert(model, digest, language="en"):
    layout_started = time.perf_counter()
    graph = model.graph
    opsets = {entry.domain: entry.version for entry in model.opset_import}
    main_version = opsets.get('')
    opset_summary = ', '.join(f'{key or "ai.onnx"} opset {version}' for key, version in opsets.items())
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
    shapes_by_name = model_shapes(model)
    types_by_name = model_types(model)
    def historical_alignment(op):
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
        if main_version != 6 or op.op_type not in (*NUMERIC_BINARY,"Div","Pow"): return None
        attrs = {a.name: a.i for a in op.attribute}
        if not attrs.get("broadcast"): return None
        left, right = (shapes_by_name[v] for v in op.input)
        trailing = len(left) - len(right)
        axis = attrs.get("axis", trailing)
        aligned = (1,) * axis + right + (1,) * (trailing - axis)
        return aligned if aligned != (1,) * trailing + right else None

    depth = {v.name: 0 for v in graph.input}
    depth.update({v.name: 0 for v in graph.initializer})
    layers = {}
    for op in graph.node:
        level = (3 if historical_alignment(op) else 1) + max((depth[v] for v in op.input if v), default=0)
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
    for level, group in layers.items():
        group.sort(key=lambda op: ((sum(positions[v] for v in op.input if v) / sum(bool(v) for v in op.input) if op.input else first_row), list(graph.node).index(op)))
        previous = 0
        for op in group:
            target = (sum(positions[v] for v in op.input if v) / sum(bool(v) for v in op.input) if op.input else first_row)
            previous = max(first_row, target, previous + 90)
            for value in op.output:
                if value:
                    positions[value] = previous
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

    def derived_wire(origin, out, target, port, location, leaf, shape, reason="historical_axis"):
        ident = stable_id("wire", target + "/" + port)
        edges.append({"id": ident, "from": {"node": origin, "port": out}, "to": {"node": target, "port": port}})
        mapping.append({"frog_id": ident, "source": location, "derived": reason,
                        "type": leaf, "shape": list(shape)})

    def align_right(value, operation, dims, x, y, location):
        reshape = stable_id("align", operation)
        node(reshape, "primitive", location, bounds(x - 118, y + 50, 72, max(54, 22 * (len(dims) + 1))),
             type="frog.studio.array.reshape", reshape_array_dimensions=len(dims), label="Reshape", label_visible=True)
        mapping[-1].update(derived="historical_axis", shape=list(dims), onnx_value=value)
        link(value, reshape, "array", location)
        for i, size in enumerate(dims):
            dimension = stable_id("extent", operation + "/" + str(i))
            node(dimension, "primitive", location, bounds(x - 178, y + 86 + 32 * i, 42, 24),
                 type="frog.studio.numeric.numeric_constant", value_type="i32", text=str(size))
            port = "dimension_size" if i == 0 else "input_" + str(i + 2)
            derived_wire(dimension, "value", reshape, port, location, "INT32", ())
        transformations.append({"source": location, "onnx_value": value, "opset": main_version,
                                "operation": "reshape_for_historical_axis", "frog_node": reshape,
                                "original_shape": list(shapes_by_name[value]), "aligned_shape": list(dims)})
        return reshape

    def widget(value, role, index, default=None):
        source = f"/graph/{'input' if role == 'control' else 'output'}/{index}"
        ident = stable_id(role, value)
        terminal = ident + "-value"
        note = UI[language][2 if role == "control" else 3] + value
        # Logical diagram lanes leave space for the native comments.
        x, y = ((120, first_row + lane_height * index) if role == "control"
                else (output_x, output_rows[value]))
        px, py = (40 if role == "control" else 340), 90 + 100 * index
        tensor_shape = tuple(0 if d is None else d for d in shapes_by_name[value])
        leaf = DRAWABLE_NUMERIC.get(types_by_name[value])
        if types_by_name[value]==TensorProto.STRING:
            leaf="string"
            declaration,terminal_type=text_widget(prototypes,role,tensor_shape,ident,default)
        elif leaf:
            declaration, terminal_type = numeric_widget(prototypes, role, leaf, tensor_shape, ident, default)
        else:
            declaration = copy.deepcopy(prototypes["boolean_array" if tensor_shape else "boolean_" + role])
            terminal_type = "array:bool" if tensor_shape else "bool"
        declaration.update(id=ident, role=role, label=value)
        if any(d is None for d in shapes_by_name[value]):
            declaration["props"]["dimensions.allow_resize"]=True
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
        declaration["props"]["data.default"] = json.dumps(copy.deepcopy(declaration), ensure_ascii=False)
        widgets.append(declaration)
        node(terminal, "widget_value", source, bounds(x, y, 66.3, 29.75), type=terminal_type, widget=ident)
        node(terminal + "-note", "comment", source, bounds(x, y + 35, note_width, 32), hidden=True,
             text=note, comment_auto_size=False, vertical_arrangement="none",
             font={"family": "", "style": "plain", "point_size": 15,
                   "use_default_size": True, "geometry_initialized": False})
        mapping[-2].update(onnx_value=value, type=TensorProto.DataType.Name(types_by_name[value]),
                           shape=list(tensor_shape), widget=ident, suggestion=note)
        if role == "control":
            producers[value] = (terminal, "value")
            mapping[-2]["default_origin"] = "initializer" if value in initial else "editor_placeholder"
        else:
            link(value, terminal, "value", source)

    def emit_literal(ident, path, tensor, y, output, label=None, x=120):
        native = CAST_TYPES[tensor.data_type]
        arr = numpy_helper.to_array(tensor)
        title = output if label is None else label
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
                                 "values": [utf8_text(v) if native=="string" else str(v.item()).lower() for v in arr.flat],
                                 "first_indices": [0] * len(sizes), "visible_counts": [1] * len(sizes),
                                 "one_dimensional_vertical": False,
                                 "cell_size": {"width": 46.2, "height": 46.2, "element_gap": 0}})
        else:
            token = utf8_text(arr.item()) if native=="string" else str(arr.item()).lower()
            kind = f"frog.studio.boolean.{token}_constant" if native == "bool" else "frog.studio.numeric.numeric_constant"
            if native=="string":kind="frog.studio.string.constant"
            node(ident, "primitive", path, bounds(x, y, 34, 24), type=kind, value_type=native,
                 text=token, label=title, label_visible=True)
        if output is not None:
            producers[output] = (ident, "value")
        mapping[-1].update(onnx_value=output, type=TensorProto.DataType.Name(tensor.data_type),
                           shape=list(tensor.dims), value=(utf8_text(arr.item()) if native=="string" and not tensor.dims else arr.tolist()))

    for i, tensor in enumerate(graph.initializer):
        path = f"/graph/initializer/{i}"
        name(tensor.name, path + "/name")
        initial[tensor.name] = numpy_helper.to_array(tensor).tolist()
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
        name(output, f"{path}/output/{main_output_index}", MAX_NAME_LENGTH if output in {v.name for v in graph.output} else 1024)
        ident = stable_id("op", output)
        operation_type, ports = OPERATIONS[operation.op_type]
        label = operation.name if operation.name and len(operation.name) <= 14 else operation.op_type + " " + str(i + 1)
        if operation.op_type == "Constant":
            source = constant_tensor(operation, path)
            emit_literal(ident, path, source, positions[output], output, label, operations_x + 132 * (depth[output] - 1))
            mapping[-1].update(op_type=operation.op_type, onnx_name=operation.name, domain=operation.domain,
                               opset=main_version, attribute=operation.attribute[0].name,
                               inputs=[], outputs=list(operation.output))
            continue
        configuration = {}
        if operation.op_type in {"AffineGrid", "Col2Im"} | EXPLICIT_RANDOM_SHAPE:
            configuration["reshape_array_dimensions"] = len(shapes_by_name[output])
        if operation.op_type in ("ArgMin","ArgMax","ConstantOfShape","GatherND"):
            configuration["reshape_array_dimensions"]=len(shapes_by_name[output])
        if operation.op_type=="Cast":
            configuration["value_type"]=CAST_TYPES[cast_target(operation)]
        if operation.op_type in ("SequenceAt","ConcatFromSequence"):
            configuration["reshape_array_dimensions"]=len(shapes_by_name[output])
        if operation.op_type=="SequenceConstruct":configuration["array_function_terminals"]=len(operation.input)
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
        width, height = (64, 34 + 18 * len(operation.input)) if operation.op_type == "Einsum" else (46, 40)
        node(ident, "primitive", path, bounds(operations_x + 132 * (depth[output] - 1), positions[output], width, height),
             type=operation_type, label=label, label_visible=True, **configuration)
        mapping[-1].update(onnx_name=operation.name, op_type=operation.op_type,
                           domain=operation.domain, opset=opsets[operation.domain],
                           attributes=[{"name": a.name, "value": list(a.ints) if a.type == onnx.AttributeProto.INTS else list(a.floats) if a.type == onnx.AttributeProto.FLOATS else [utf8_text(t) for t in a.strings] if a.type==onnx.AttributeProto.STRINGS else utf8_text(a.s) if a.type == onnx.AttributeProto.STRING else a.f if a.type == onnx.AttributeProto.FLOAT else a.i} for a in operation.attribute],
                           inputs=list(operation.input), outputs=list(operation.output), shape=shapes_by_name[output])
        if operation.op_type in CAST_OPS:
            for idx,a in enumerate(operation.attribute):
                if a.name=="to":continue
                dtype=TensorProto.BOOL if a.name=="saturate" else TensorProto.STRING
                vals=[bool(a.i)] if a.name=="saturate" else [utf8_text(a.s)]
                aux=stable_id("cast-parameter",output+"/"+a.name);location=path+"/attribute/"+a.name
                emit_literal(aux,location,onnx.helper.make_tensor(a.name,dtype,[],vals),
                             positions[output]+(idx+1)*lane_height,None,a.name,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,a.name,location,TensorProto.DataType.Name(dtype),(),"cast_attribute")
        if operation.op_type in TEXT_OPS:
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
                fields.append(("data",elem,False if elem==TensorProto.BOOL else 0,"dtype"))
            for attribute in operation.attribute:
                if attribute.name!="dtype":fields.append((attribute.name,TensorProto.INT64,attribute.i,attribute.name))
            for idx,(port,dtype,scalar,attribute) in enumerate(fields):
                aux=stable_id("sequence-parameter",output+"/"+port)
                location=path+"/attribute/"+attribute if any(a.name==attribute for a in operation.attribute) else path
                literal=onnx.helper.make_tensor(port,dtype,[],[scalar])
                emit_literal(aux,location,literal,positions[output]+(idx+1)*lane_height,None,port,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,port,location,TensorProto.DataType.Name(dtype),(),"sequence_attribute")
        if operation.op_type == "Unsqueeze" and len(operation.input) == 1:
            axes = list(operation.attribute[0].ints)
            aux = stable_id("axes", output)
            location = path + "/attribute/axes"
            tensor = onnx.helper.make_tensor("axes", TensorProto.INT64, [len(axes)], axes)
            emit_literal(aux, location, tensor, positions[output] + lane_height, None, "Axes",
                         operations_x + 132 * (depth[output] - 1) - 128)
            derived_wire(aux, "value", ident, "axes", location, "INT64", (len(axes),), "axes_attribute")
            ports = ("data",)
        if operation.op_type in ("LeakyRelu","Elu","ThresholdedRelu"):
            schema=onnx.defs.get_schema(operation.op_type,main_version,"")
            alpha=next((a.f for a in operation.attribute if a.name=="alpha"),schema.attributes["alpha"].default_value.f)
            dtype=types_by_name[operation.input[0]]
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
                fields.extend((k,TensorProto.DOUBLE,attrs[k]) for k in ("alpha","gamma") if k in attrs)
            if op=="Clip":
                fields.extend((k,types_by_name[operation.input[0]],attrs[k]) for k in ("min","max") if k in attrs)
            for i,(k,dtype,v) in enumerate(fields):
                ds=(len(v),) if isinstance(v,list) else ()
                values=v if ds else [v]
                aux=stable_id("math-parameter",output+"/"+k);location=path+"/attribute/"+k
                literal=onnx.helper.make_tensor(k,dtype,ds,values)
                emit_literal(aux,location,literal,positions[output]+(i+1)*lane_height,None,k,operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,k,location,TensorProto.DataType.Name(dtype),ds,"math_attribute")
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
                tensor=onnx.helper.make_tensor(key,TensorProto.INT64,dims,value if vector else [value])
                aux=stable_id("pool-attr", output+"/"+key)
                location=path+"/attribute/"+field
                emit_literal(aux,location,tensor,positions[output]+(index+1)*lane_height,None,key,
                             operations_x+132*(depth[output]-1)-145)
                derived_wire(aux,"value",ident,key,location,"INT64",dims,"pool_attribute")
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
            ports = ports[:len(operation.input)]
            for index, (field, dtype, value, attribute) in enumerate(selection_options(operation, opsets[operation.domain])):
                vector = isinstance(value, (tuple, list))
                dims = (len(value),) if vector else ()
                literal = onnx.helper.make_tensor(field, dtype, dims, value if vector else [value])
                aux = stable_id("selection-param", output + "/" + field)
                location = path + "/attribute/" + attribute
                y = positions[output] + (index + 1) * lane_height
                if operation.op_type in SELECTION_OPTIONAL_INPUTS | RANDOM_OPS | {"TfIdfVectorizer"} | ML_TENSOR_OPS.keys() and depth[output] == 1:
                    # In this column the generated options share lanes with graph inputs.
                    y = max(y, first_row + (len(graph.input) + len(graph.initializer) + index) * lane_height)
                x = operations_x + 132 * (depth[output] - 1) - 145
                values = value if vector else [value]
                if operation.domain == ML_DOMAIN and dtype == TensorProto.FLOAT and any(not math.isfinite(v) for v in values):
                    # Draft JSON carries exact U32 words; the existing native BitCast recovers the F32 attribute.
                    import struct
                    words = [struct.unpack("<I", struct.pack("<f", v))[0] for v in values]
                    bits = stable_id("selection-param-bits", output + "/" + field)
                    prototype = stable_id("selection-param-type", output + "/" + field)
                    emit_literal(bits, location, onnx.helper.make_tensor(field, TensorProto.UINT32, dims, words),
                                 y, None, field + " bits", x - 150)
                    emit_literal(prototype, location, onnx.helper.make_tensor(field, TensorProto.FLOAT, (), [0.0]),
                                 y + 36, None, "SGL", x - 150)
                    node(aux, "primitive", location, bounds(x, y, 46, 40),
                         type="frog.core.tensor.bit-cast.v1", label=field, label_visible=True)
                    mapping[-1].update(derived="exact_float_attribute", bits=words)
                    derived_wire(bits, "value", aux, "data", location, "UINT32", dims, "attribute_bits")
                    derived_wire(prototype, "value", aux, "prototype", location, "FLOAT", (), "attribute_bits")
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
            for index, attribute in enumerate(operation.attribute):
                field = attribute.name
                value = onnx.helper.get_attribute_value(attribute)
                dtype = {
                    onnx.AttributeProto.INT: TensorProto.BOOL,
                    onnx.AttributeProto.INTS: TensorProto.INT64,
                    onnx.AttributeProto.FLOAT: TensorProto.FLOAT,
                    onnx.AttributeProto.STRING: TensorProto.STRING,
                }[attribute.type]
                vector = attribute.type == onnx.AttributeProto.INTS
                dimensions = (len(value),) if vector else ()
                tensor = onnx.helper.make_tensor(field, dtype, dimensions, value if vector else [value])
                aux = stable_id("resampling-param", output + "/" + field)
                location = path + "/attribute/" + field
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
            for index,a in enumerate(operation.attribute):
                if a.name=="consumed_inputs":continue
                vector=a.name=="axes";ds=(len(a.ints),) if vector else ()
                leaf=TensorProto.INT64 if vector else TensorProto.FLOAT
                literal=onnx.helper.make_tensor(a.name,leaf,ds,list(a.ints) if vector else [a.f])
                aux=stable_id("composed-attribute",output+"/"+a.name);location=path+"/attribute/"+a.name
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
            for index,a in enumerate(operation.attribute):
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
        alignment = historical_alignment(operation)
        for input_index, (value, port) in enumerate(zip(operation.input, ports, strict=True)):
            if (operation.op_type in GEOMETRY_OPS or operation.op_type in SELECTION_OPTIONAL_INPUTS or operation.op_type in SEQUENCES or operation.op_type in ("Slice","Conv","ConvTranspose","Pad","Split","Squeeze","Clip","Gemm","Trilu") or operation.op_type=="LayerNormalization" or operation.op_type in LOSS_OPS or operation.op_type in SPECTRAL_OPS or operation.op_type in RESAMPLING_OPS or operation.op_type == "Attention" or operation.op_type in QUANTIZATION_OPS or operation.op_type in REDUCTIONS) and not value: continue
            location = f"{path}/input/{input_index}"
            if input_index == 1 and alignment is not None:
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
    for role, text_value, x in (("inputs", UI[language][0], 40), ("outputs", UI[language][1], 340)):
        widgets.append({"id": stable_id("group", role), "classId": "frog.widgets.label", "role": "support",
                        "valueType": "support_text", "label": text_value, "bounds": bounds(x, 24, 220, 32),
                        "props": {"text.value": text_value, "label.visible": False}})

    document = {"format": "frog.document.draft", "draft_revision": 2, "language": "FROG",
                "title": title, "metadata": {"name": title, "description": f"ONNX IR {model.ir_version}, {opset_summary}. SHA-256 {digest}."},
                "interface": {"inputs": [], "outputs": []},
                "frontPanel": {"canvas": {"coordinate_space": "panel_pixels", "width": 2 * note_width + 120,
                                          "height": 150 + 112 * max(len(graph.input), len(graph.output))},
                               "widgets": widgets},
                # The native producer omits a neutral viewport origin. Keeping
                # an explicit zero that normalization omits would later make
                # the lossless save guard treat camera movement as a conflict.
                "diagram": {"zoom_percent": 100,
                            "nodes": nodes, "edges": edges}}
    initializer_records = [
        {"name": item.name, "type": TensorProto.DataType.Name(item.data_type), "shape": list(item.dims), "value": initial[item.name],
         "overridable": item.name in inputs, "source": f"/graph/initializer/{i}"}
        for i, item in enumerate(graph.initializer)
    ]
    receipt = {"onnx_sha256": digest, "onnx_library": onnx.__version__, "ir_version": model.ir_version,
               "opset_import": {x.domain: x.version for x in model.opset_import}, "graph": graph.name, "objects": mapping,
               "initializers": initializer_records, "compatibility": describe(model), "transformations": transformations,
               "shape_inference": "ONNX strict; original bytes retained", "language": language,
               "layout": "dependency ranks; native Studio cleanup measures final footprints and routes",
               "timings": {"initial_layout_ms": layout_ms}}
    return document, receipt


def validate(frontend, stage, document_name):
    result = subprocess.run([str(frontend), "validate", "--source", str(stage / document_name),
                             "--source-uri", "import:/onnx/" + quote(document_name), "--document-id", "onnx:studio:draft",
                             "--fir-document-id", "onnx:studio:fir", "--source-format", "frog.document.draft",
                             "--source-version", "2", "--fir-version", "0.1", "--diagnostics-output",
                             str(stage / "frontend-diagnostics.json")],
                            check=False, capture_output=True, timeout=30)
    if result.returncode:
        diagnostics = stage / "frontend-diagnostics.json"
        detail = diagnostics.read_text(encoding="utf-8") if diagnostics.exists() else result.stderr.decode(errors="replace")
        raise ImportRefusal("frontend_refused", "/", detail)


def analyze(data, resource_base=None):
    report = {"format": "frog.import.analysis.v1", "kind": "onnx", "sha256": hashlib.sha256(data).hexdigest(),
              "status": "out_of_profile", "diagnostics": [], "transformations": []}
    try:
        raw = onnx.load_model_from_string(data)
        report["content"] = describe(raw)
        model = load_model(data, resource_base)
        report.update(status="compatible", content=describe(model))
    except ImportRefusal as error:
        report["diagnostics"].append(error.diagnostic)
        report["status"] = "invalid" if error.diagnostic["code"] in ("onnx_import.decode", "onnx_import.checker") else "out_of_profile"
        if "content" in report and report["status"] != "invalid":
            # Independent compatibility facts can be reported together. Do not
            # infer secondary type errors from an invalid/missing intermediate.
            for i, n in enumerate(raw.graph.node):
                if n.domain or n.op_type not in OPERATIONS:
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
    try:
        require(output is None or not output.exists(), "destination_exists", "/", "The destination must be new.")
        start = time.perf_counter()
        with args.onnx_file.open("rb") as stream:
            data = stream.read(MAX_MODEL_BYTES + 1)
        require(len(data) <= MAX_MODEL_BYTES, "model_budget", "/", "Maximum ONNX size is 1 MiB.")
        if args.analyze:
            report = analyze(data, args.onnx_file.parent)
            if args.report: args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(report, ensure_ascii=False))
            return 0
        digest = hashlib.sha256(data).hexdigest()
        require(not args.expected_sha256 or digest == args.expected_sha256,
                "source_changed", "/", "The selected source differs from its analyzed bytes. Analyze the file again.")
        model = load_model(data, args.onnx_file.parent)
        checked = time.perf_counter()
        draft, receipt = convert(model, digest, args.language)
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
            validate(args.frontend.resolve(strict=True), stage, document_name)
            validated = time.perf_counter()
            receipt["timings"].update(analysis_ms=(checked-start)*1000, conversion_ms=(converted-checked)*1000,
                                      frontend_ms=(validated-converted)*1000)
            (stage / "onnx-mapping.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            report = analyze(data, args.onnx_file.parent)
            report.update(frontend_admitted=True, root_document=document_name,
                          objects=len(draft["diagram"]["nodes"]), wires=len(draft["diagram"]["edges"]))
            (stage / "import-analysis.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            require(hashlib.sha256(args.onnx_file.read_bytes()).hexdigest() == digest,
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
    except (OSError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"code": "onnx_import.io_or_timeout", "source": "/", "message": str(error)}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
