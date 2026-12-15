# SPDX-License-Identifier: Apache-2.0
"""Bounded ONNX tensor resources and CPU execution for the registered Studio session.

A graph carries only the program, resource digests and relative input names.
Model bytes are data. They are never imported as code or used as module names.
"""
import hashlib
import json
import math
import os
from pathlib import Path, PureWindowsPath
import secrets
import shutil
import sys
import tempfile

import numpy as np
import onnx
from onnx import TensorProto as T, helper, numpy_helper

TENSOR_LIMIT = 10 * 1024**3
PROTO_LIMIT = 2**31 - 1
UINT64_MAX = 2**64 - 1
PREVIEW = 4096
WIDTHS = {
    'BOOL': 8, 'FLOAT': 32, 'DOUBLE': 64, 'COMPLEX64': 64, 'COMPLEX128': 128,
    'FLOAT16': 16, 'BFLOAT16': 16, 'FLOAT4E2M1': 4,
    'FLOAT8E4M3FN': 8, 'FLOAT8E4M3FNUZ': 8, 'FLOAT8E5M2': 8,
    'FLOAT8E5M2FNUZ': 8, 'FLOAT8E8M0': 8,
    **{f'{prefix}{bits}': bits for prefix in ('INT', 'UINT') for bits in (2, 4, 8, 16, 32, 64)}
}


class Refusal(ValueError):
    def __init__(self, reason, where, message):
        super().__init__(f'{where}: {message}')
        self.reason, self.where = reason, where


def logical_bytes(name, shape, dtype):
    """None means a deferred dimension. Validate even dimensions after a zero."""
    if len(shape) > 16 or any(d is not None and (d < 0 or d > 2**63 - 1) for d in shape):
        raise Refusal('shape_invalid', name, f'invalid dimensions {shape}, rank limit 16')
    leaf = T.DataType.Name(dtype)
    bits = WIDTHS.get(leaf)
    if not bits:
        raise Refusal('type_unavailable', name, f'{leaf} has no supported fixed-width encoding')
    if None in shape:
        return None
    count = 0 if 0 in shape else 1
    for d in shape:
        if d and count > UINT64_MAX // int(d):
            raise Refusal('shape_overflow', name, f'{shape} overflows uint64 element count')
        count *= int(d)
    if bits >= 8 and count > UINT64_MAX // (bits // 8):
        raise Refusal('shape_overflow', name, f'{shape} {leaf} overflows uint64 byte count')
    size = (count * bits + 7) // 8
    if size > TENSOR_LIMIT:
        raise Refusal('tensor_budget', name, f'{leaf} {shape} requires {size} bytes, limit {TENSOR_LIMIT} bytes')
    return size


def memory_limit():
    # Allow for Studio, other applications and native library workspaces.
    cap = 16 * 1024**3
    if os.name == 'nt':
        import ctypes
        status = (ctypes.c_uint64 * 8)()
        status[0] = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            cap = min(cap, status[2] * 3 // 4, status[4] * 3 // 4)
    return cap


def reserve(name, required, limit):
    if required > limit:
        raise Refusal('memory', name, f'live storage and workspace require {required} bytes, memory budget {limit} bytes')


def dims(value):
    tensor = value.type.tensor_type
    if not tensor.HasField('shape'):
        return None
    return tuple(int(d.dim_value) if d.HasField('dim_value') else None for d in tensor.shape.dim)


def relative(root, value):
    win = PureWindowsPath(value)
    if not value or win.anchor or ':' in value or any(
            x in ('', '.', '..') or x.rstrip(' .') != x for x in value.replace('\\', '/').split('/')):
        raise Refusal('external_resource_path', value, 'expected a bounded relative resource name')
    path = root.joinpath(*win.parts)
    if not path.resolve().is_relative_to(root.resolve()) or any(
            p.is_symlink() or getattr(p, 'is_junction', lambda: False)()
            for p in (path, *path.parents) if p != root and root in p.parents):
        raise Refusal('external_resource_path', value, 'link or path outside resource directory')
    if not path.is_file():
        raise Refusal('external_resource_missing', value, 'missing tensor resource')
    return path


def external_range(t, base):
    meta = {p.key: p.value for p in t.external_data}
    if not base or len(meta) != len(t.external_data) or not meta.keys() <= {'location','offset','length','checksum'}:
        raise Refusal('external_resource_path', t.name, 'ambiguous external data or missing base directory')
    path = relative(Path(base), meta.get('location',''))
    size = logical_bytes(t.name, t.dims, t.data_type)
    offset = int(meta.get('offset',0))
    length = int(meta.get('length',path.stat().st_size-offset))
    if (t.data_location != T.EXTERNAL or length != size or offset < 0 or
            offset > path.stat().st_size - size or t.HasField('raw_data') or any(
                field.name.endswith('_data') and field.name!='external_data'
                for field,_ in t.ListFields())):
        raise Refusal('tensor_length', t.name, f'expected {size} bytes at {offset}, found range of {length} in {path.stat().st_size}')
    return path, offset, size


def transfer(t, base, out=None):
    """Stream only the declared range, never a path supplied to the ONNX loader."""
    path, offset, remaining = external_range(t, base)
    h = hashlib.sha256()
    with path.open('rb') as src:
        src.seek(offset)
        while remaining:
            piece = src.read(min(remaining, 1024**2))
            if not piece:
                raise Refusal('tensor_length', t.name, 'truncated external data')
            h.update(piece)
            if out is not None:
                out.write(piece)
            remaining -= len(piece)
    return h.hexdigest()


def tensor_items(graph):
    yield from graph.initializer
    for node in graph.node:
        for a in node.attribute:
            if a.HasField('t'):
                yield a.t
            yield from a.tensors


def inspect_sizes(graph, base, *, inferred=False):
    large = False
    for v in (*graph.input, *graph.output, *graph.value_info):
        if not v.type.HasField('tensor_type') or v.type.tensor_type.elem_type in (T.STRING, T.UNDEFINED):
            continue
        shape = dims(v)
        if shape is not None:
            size = logical_bytes(v.name, shape, v.type.tensor_type.elem_type)
            large |= size is not None and math.prod(shape) > PREVIEW
    if not inferred:
        for t in tensor_items(graph):
            if t.data_type == T.STRING:
                continue
            size = logical_bytes(t.name or 'Constant', t.dims, t.data_type)
            if t.HasField('raw_data') and len(t.raw_data) != size:
                raise Refusal('tensor_length', t.name, f'expected {size} bytes, found {len(t.raw_data)}')
            if t.external_data or t.data_location == T.EXTERNAL:
                external_range(t, base)
                large = True
            large |= math.prod(t.dims) > PREVIEW
        for n in graph.node:
            for a in n.attribute:
                for sub in ([a.g] if a.HasField('g') else a.graphs):
                    large |= inspect_sizes(sub, base)
    return large


def graph_identity(model, digest, base, stage=None):
    """Bind the unmodified protobuf and every external range in declaration order."""
    h = hashlib.sha256(bytes.fromhex(digest))
    for i, t in enumerate(tensor_items(model.graph)):
        if t.data_location != T.EXTERNAL:
            continue
        if stage is None:
            sha = transfer(t, base)
        else:
            with (stage / f'weight-{i}.bin').open('xb') as f:
                sha = transfer(t, base, f)
        h.update(bytes.fromhex(sha))
    return h.hexdigest()


def verify_graph(model, base):
    graph = model.graph
    version = next((o.version for o in model.opset_import if not o.domain), 0)
    if (model.functions or model.training_info or model.configuration or graph.sparse_initializer or
            not 13 <= version <= 18 or not 1 <= len(graph.node) <= 2048 or not graph.output or
            len(graph.input) + len(graph.output) > 128 or
            len(graph.initializer) + len(graph.value_info) > 4096):
        raise Refusal('profile_unavailable', '/graph', 'compact CPU profile requires a flat numeric graph, opset 13..18, up to 2048 operations and 128 ports')
    for v in (*graph.input, *graph.output):
        if not v.type.HasField('tensor_type') or dims(v) is None:
            raise Refusal('shape_invalid', v.name, 'expected a tensor of known rank')
        logical_bytes(v.name,dims(v),v.type.tensor_type.elem_type)
    for t in tensor_items(graph):
        logical_bytes(t.name or 'Constant',t.dims,t.data_type)
        if t.data_location==T.EXTERNAL and WIDTHS[T.DataType.Name(t.data_type)]<8:
            raise Refusal('type_unavailable',t.name,'packed external CPU weights are unavailable')
    for i, n in enumerate(graph.node):
        if n.domain or n.op_type not in OPS or any(a.type in (a.GRAPH,a.GRAPHS,a.TENSORS) for a in n.attribute):
            raise Refusal('operation_unavailable', f'/graph/node/{i}', f'compact CPU operator unavailable: {n.domain or "ai.onnx"}::{n.op_type}')
    # Give the checker the real types and shapes of externally supplied
    # tensors. Do not follow filesystem references from a serialized graph.
    checked = model
    if any(t.data_location==T.EXTERNAL for t in tensor_items(graph)):
        if any(a.t.data_location==T.EXTERNAL for node in graph.node for a in node.attribute):
            raise Refusal('external_resource_path','/graph','external operator attributes are unsupported')
        checked = onnx.ModelProto()
        checked.CopyFrom(model)
        g = checked.graph
        inputs = {v.name:v for v in g.input}
        seen = set()
        for i in reversed(range(len(g.initializer))):
            t = g.initializer[i]
            if not t.name or t.name in seen:
                raise Refusal('initializer_value',t.name,'missing or duplicate tensor name')
            seen.add(t.name)
            if t.data_location!=T.EXTERNAL:
                continue
            if t.name not in inputs:
                g.input.append(helper.make_tensor_value_info(t.name,t.data_type,t.dims))
            elif (dims(inputs[t.name])!=tuple(t.dims) or
                  inputs[t.name].type.tensor_type.elem_type!=t.data_type):
                raise Refusal('shape_invalid',t.name,'inconsistent external initializer')
            del g.initializer[i]
    onnx.checker.check_model(checked)
    inferred = onnx.shape_inference.infer_shapes(checked, strict_mode=True, data_prop=False)
    inspect_sizes(inferred.graph, base, inferred=True)


def operations(graph):
    # Stable value indices keep the editable instructions small and independent of labels.
    keys = list(dict.fromkeys([v.name for v in graph.input] + [v.name for v in graph.initializer] +
                              [o for n in graph.node for o in n.output if o]))
    ids = {key:i for i,key in enumerate(keys)}
    for i,n in enumerate(graph.node):
        yield [i,n.op_type,*[ids[x] if x else None for x in n.input]]


def program_blocks(graph):
    block = []
    for record in operations(graph):
        line = json.dumps(record, separators=(',',':'))
        if len(line) > 3000:
            raise Refusal('graph_budget', record[0], 'operation bindings exceed the editable block size')
        if block and (len(block) >= 48 or sum(map(len,block))+len(line)+len(block)>3000):
            yield '\n'.join(block)
            block = []
        block.append(line)
    if block:
        yield '\n'.join(block)

_BINARY = dict(Add=np.add, Sub=np.subtract, Mul=np.multiply, Div=np.divide, Pow=np.power,
               Equal=np.equal, Greater=np.greater, GreaterOrEqual=np.greater_equal,
               Less=np.less, LessOrEqual=np.less_equal, And=np.logical_and, Or=np.logical_or,
               Xor=np.logical_xor, Max=np.maximum, Min=np.minimum)
_UNARY = dict(Identity=np.asarray, Neg=np.negative, Abs=np.abs, Sqrt=np.sqrt, Exp=np.exp,
              Log=np.log, Sin=np.sin, Cos=np.cos, Tanh=np.tanh, Not=np.logical_not, Relu=lambda x:np.maximum(x,0))
OPS = set(_BINARY) | set(_UNARY) | set("""
Constant Conv ConvTranspose MaxPool Sigmoid Split Concat Reshape Transpose MatMul Softmax Resize
Slice ReduceMax ReduceSum ReduceMean Expand Where Unsqueeze ScatterND Shape Squeeze Gather NonZero
GatherND ArgMax Cast NonMaxSuppression Range ConstantOfShape Flatten
""".split())


def conv2d(x,w,b,a,check,transpose=False):
    if x.ndim != 4 or w.ndim != 4 or a.get('auto_pad',b'NOTSET') != b'NOTSET':
        raise ValueError('only explicitly padded 2D kernels are supported')
    n,c,h,l = x.shape
    kh,kw = w.shape[-2:]
    sy,sx = a.get('strides',(1,1))
    dy,dx = a.get('dilations',(1,1))
    top,left,bottom,right = a.get('pads',(0,0,0,0))
    groups = a.get('group',1)
    if min(sy,sx,dy,dx,groups,kh,kw)<=0 or min(top,left,bottom,right)<0 or c%groups:
        raise ValueError('invalid convolution geometry')
    if transpose:
        if (kh,kw)!=(sy,sx) or groups!=1 or (dy,dx)!=(1,1) or any((top,left,bottom,right)) or any(
                a.get('output_padding',())) or 'output_shape' in a:
            raise ValueError('ConvTranspose requires disjoint unpadded kernels')
        check((n,w.shape[1],h*sy,l*sx),x.dtype,3)
        y = (x.transpose(0,2,3,1) @ w.reshape(c,-1)).reshape(n,h,l,w.shape[1],kh,kw)
        y = y.transpose(0,3,1,4,2,5).reshape(n,w.shape[1],h*sy,l*sx)
    else:
        o = w.shape[0]
        if w.shape[1]*groups!=c or o%groups:
            raise ValueError('invalid group channels')
        ey,ex = dy*(kh-1)+1,dx*(kw-1)+1
        oh,ow = (h+top+bottom-ey)//sy+1,(l+left+right-ex)//sx+1
        check((n,o,oh,ow),x.dtype,2)
        check((n,c,h+top+bottom,l+left+right),x.dtype,2)
        y = np.empty((n,o,oh,ow),x.dtype)
        if any((top,left,bottom,right)):
            x = np.pad(x,((0,0),(0,0),(top,bottom),(left,right)))
        view = np.lib.stride_tricks.sliding_window_view(x,(ey,ex),axis=(2,3))[:,:,::sy,::sx,::dy,::dx]
        # Bound the im2col scratch independently of the size of the feature map.
        k = c//groups*kh*kw
        rows = max(1,4194304//max(1,k*ow*x.itemsize))
        check((min(rows,oh),ow,k),x.dtype,2)
        for bi in range(n):
            for gi in range(groups):
                ins = slice(gi*c//groups,(gi+1)*c//groups)
                outs = slice(gi*o//groups,(gi+1)*o//groups)
                weights = w[outs].reshape(o//groups,k)
                for i in range(0,oh,rows):
                    v = view[bi,ins,i:i+rows].transpose(1,2,0,3,4)
                    flat = np.ascontiguousarray(v).reshape(-1,k)
                    y[bi,outs,i:i+rows] = (flat @ weights.T).T.reshape(o//groups,-1,ow)
    if b is not None:
        y += b.reshape(1,-1,1,1)
    return y


def resize(x,args,a,check):
    scales = args[2]
    if scales is None or not scales.size:
        out = tuple(int(d) for d in args[3])
        scales = [o/n if n else 1 for o,n in zip(out,x.shape,strict=True)]
    else:
        out = tuple(math.floor(n*float(s)) for n,s in zip(x.shape,scales,strict=True))
    check(out,x.dtype,6)
    if any(v==0 for v in out):
        return np.empty(out,x.dtype)
    for axis,(length,s) in enumerate(zip(out,scales)):
        if s==1:
            continue
        shape = list(x.shape)
        shape[axis] = length
        check(shape,x.dtype,6)
        check((length,),np.int64,5)
        indices = np.arange(length,dtype=np.float64)
        mode = a.get('coordinate_transformation_mode',b'half_pixel')
        if a.get('mode',b'nearest')==b'nearest' and mode==b'asymmetric' and a.get('nearest_mode')==b'floor':
            x = np.take(x,np.floor(indices/s).astype(np.int64),axis)
        elif a.get('mode')==b'linear' and mode==b'half_pixel':
            pos = np.clip((indices+.5)/s-.5,0,x.shape[axis]-1)
            lo = pos.astype(np.int64)
            hi = np.minimum(lo+1,x.shape[axis]-1)
            shape = [1]*x.ndim
            shape[axis] = length
            mix = (pos-lo).astype(x.dtype).reshape(shape)
            x = np.take(x,lo,axis)*(1-mix) + np.take(x,hi,axis)*mix
        else:
            raise ValueError('unsupported interpolation mode or coordinates')
    return x


def compute(n, args, check):
    op = n.op_type
    a = {attr.name:helper.get_attribute_value(attr) for attr in n.attribute}
    if op=='Constant':
        if 'value' in a:
            check(tuple(a['value'].dims),helper.tensor_dtype_to_np_dtype(a['value'].data_type))
            return numpy_helper.to_array(a['value'])
        for key,dtype in [('value_int',np.int64),('value_ints',np.int64),('value_float',np.float32),('value_floats',np.float32)]:
            if key in a:
                return np.asarray(a[key],dtype)
        raise ValueError('unsupported Constant type')
    x = args[0]
    b,c = (args[1:]+[None,None])[:2]
    axis = a.get('axis',0)
    if op in _BINARY:
        shape = np.broadcast_shapes(*(z.shape for z in args))
        check(shape,x.dtype,2)
        value = x
        for z in args[1:]:
            value = _BINARY[op](value,z)
        if op=='Div' and x.dtype.kind in 'iu':
            if not np.all(z) or np.any(np.abs(x.astype(np.float64))>2**53):
                raise ValueError('integer division not representable exactly')
            value = value.astype(x.dtype)
        return value
    if op in _UNARY:
        check(x.shape,x.dtype)
        return _UNARY[op](x)
    if op in ('Conv','ConvTranspose'):
        return conv2d(x,b,c,a,check,op=='ConvTranspose')
    if op=='MaxPool':
        sy,sx = a.get('strides',(1,1))
        ky,kx = a['kernel_shape']
        top,left,bottom,right = a.get('pads',(0,0,0,0))
        if a.get('ceil_mode') or a.get('auto_pad',b'NOTSET')!=b'NOTSET' or tuple(a.get('dilations',(1,1)))!=(1,1):
            raise ValueError('unsupported pooling geometry')
        check((*x.shape[:2],x.shape[2]+top+bottom,x.shape[3]+left+right),x.dtype,2)
        padded = np.pad(x,((0,0),(0,0),(top,bottom),(left,right)),constant_values=-np.inf)
        v = np.lib.stride_tricks.sliding_window_view(padded,(ky,kx),axis=(2,3))[:,:,::sy,::sx]
        check(v.shape[:4],x.dtype)
        return v.max(axis=(-2,-1))
    if op=='Sigmoid':
        check(x.shape,x.dtype,3)
        with np.errstate(over='ignore'):
            return np.reciprocal(1+np.exp(-x))
    if op=='Softmax':
        check(x.shape,x.dtype,3)
        ax = a.get('axis',-1)
        z = np.exp(x-np.max(x,axis=ax,keepdims=True))
        return z/np.sum(z,axis=ax,keepdims=True)
    if op=='MatMul':
        xs,ys = ((1,*x.shape) if x.ndim==1 else x.shape), ((*b.shape,1) if b.ndim==1 else b.shape)
        check((*np.broadcast_shapes(xs[:-2],ys[:-2]),xs[-2],ys[-1]),x.dtype,2)
        return x @ b
    if op=='Resize':
        return resize(x,args,a,check)
    if op=='Split':
        if b is None:
            return tuple(np.array_split(x,len(n.output),axis))
        if int(b.sum())!=x.shape[axis] or np.any(b<0):
            raise ValueError('split sizes')
        return tuple(np.split(x,np.cumsum(b)[:-1],axis=axis))
    if op=='Concat':
        shape = list(x.shape)
        shape[axis] = sum(v.shape[axis] for v in args)
        check(shape,x.dtype)
        return np.concatenate(args,axis)
    if op=='Reshape':
        if b.ndim!=1 or b.size>16:
            raise ValueError('invalid reshape rank')
        shape = tuple(int(d) if d or a.get('allowzero') else x.shape[i] for i,d in enumerate(b))
        if len(shape)>16 or any(d < -1 for d in shape):
            raise ValueError('invalid reshape')
        check(x.shape,x.dtype)
        return x.reshape(shape)
    if op=='Flatten':
        ax = a.get('axis',1)
        return x.reshape(math.prod(x.shape[:ax]),math.prod(x.shape[ax:]))
    if op=='Transpose':
        return np.transpose(x,a.get('perm'))
    if op=='Slice':
        axes = args[3] if len(args)>3 and args[3] is not None else range(len(b))
        steps = args[4] if len(args)>4 and args[4] is not None else [1]*len(b)
        slices = [slice(None)]*x.ndim
        for i,start,stop,step in zip(axes,b,c,steps,strict=True):
            slices[i] = slice(int(start),int(stop),int(step))
        return x[tuple(slices)]
    if op.startswith('Reduce'):
        axes = b if b is not None else a.get('axes')
        if axes is not None and not len(axes) and a.get('noop_with_empty_axes'):
            return x
        ax = tuple(axes) if axes is not None and len(axes) else None
        check(x.shape,x.dtype)
        return {'ReduceMax':np.max,'ReduceMean':np.mean,'ReduceSum':np.sum}[op](x,axis=ax,keepdims=bool(a.get('keepdims',1))).astype(x.dtype)
    if op=='Expand':
        if b.ndim!=1 or b.size>16:
            raise ValueError('invalid expand rank')
        shape = np.broadcast_shapes(x.shape,tuple(b))
        check(shape,x.dtype)
        return np.broadcast_to(x,shape)
    if op=='Where':
        check(np.broadcast_shapes(x.shape,b.shape,c.shape),b.dtype)
        return np.where(x,b,c)
    if op=='Unsqueeze':
        return np.expand_dims(x,tuple(b))
    if op=='Squeeze':
        return np.squeeze(x,axis=tuple(b) if b is not None else None)
    if op=='ScatterND':
        if a.get('reduction',b'none')!=b'none':
            raise ValueError('unsupported scatter reduction')
        check(x.shape,x.dtype)
        out = x.copy()
        out[tuple(np.moveaxis(b,-1,0))] = c
        return out
    if op=='Shape':
        return np.asarray(x.shape[slice(a.get('start'),a.get('end'))],dtype=np.int64)
    if op=='Gather':
        ax = axis%x.ndim
        check((*x.shape[:ax],*b.shape,*x.shape[ax+1:]),x.dtype)
        return np.take(x,b,axis=ax)
    if op=='NonZero':
        count = np.count_nonzero(x)
        check((x.ndim,count),np.int64,2)
        return np.stack(np.nonzero(x)) if x.ndim else np.empty((0,count),np.int64)
    if op=='GatherND':
        if a.get('batch_dims',0) or not 1<=b.shape[-1]<=x.ndim:
            raise ValueError('unsupported GatherND dimensions')
        check((*b.shape[:-1],*x.shape[b.shape[-1]:]),x.dtype)
        return x[tuple(np.moveaxis(b,-1,0))]
    if op=='ArgMax':
        if a.get('select_last_index'):
            raise ValueError('last-index ArgMax is unavailable')
        check(x.shape[:axis%x.ndim]+x.shape[axis%x.ndim+1:],np.int64)
        return np.argmax(x,axis=axis,keepdims=bool(a.get('keepdims',1))).astype(np.int64)
    if op=='Cast':
        dtype = helper.tensor_dtype_to_np_dtype(a['to'])
        check(x.shape,dtype)
        return x.astype(dtype)
    if op=='NonMaxSuppression':
        from onnx.reference.ops.op_non_max_suppression import NonMaxSuppression
        check((b.shape[0],b.shape[1],b.shape[2],3),np.int64,6)
        return NonMaxSuppression._run(NonMaxSuppression.__new__(NonMaxSuppression),*args,
                                     center_point_box=a.get('center_point_box',0))[0]
    if op=='Range':
        start,limit,step = (v.item() for v in args)
        count = max(0,math.ceil((limit-start)/step))
        check((count,),x.dtype)
        return np.arange(start,limit,step,dtype=x.dtype)
    if op=='ConstantOfShape':
        if x.ndim!=1 or x.size>16:
            raise ValueError('invalid ConstantOfShape rank')
        value = numpy_helper.to_array(a['value']).reshape(()) if 'value' in a else np.float32(0)
        check(tuple(x),value.dtype)
        return np.full(tuple(x),value,dtype=value.dtype)
    raise ValueError('unknown operator '+op)

def dtype_id(dtype):
    return helper.np_dtype_to_tensor_dtype(np.dtype(dtype))


class Session:
    def __init__(self, model, base, budget):
        self.base = base
        self.graph = g = model.graph
        self.limit = budget
        self.weights = model.ByteSize()
        self.values = {}
        self.peak = 0
        self.last = {}
        self.pos = 0
        self.declarations = {t.name:t for t in [*g.input,*g.output,*g.value_info]}
        self.keys = list(dict.fromkeys([v.name for v in g.input] + [v.name for v in g.initializer] +
                                       [o for n in g.node for o in n.output if o]))
        self.inputs = {v.name:v for v in g.input}
        for i,n in enumerate(g.node):
            for name in n.input:
                self.last[name] = i
        for o in g.output:
            self.last[o.name] = len(g.node)
        for t in g.initializer:
            dtype = np.dtype(helper.tensor_dtype_to_np_dtype(t.data_type))
            shape = tuple(t.dims)
            self.check(t.name,shape,dtype)
            if t.data_location==T.EXTERNAL:
                # External ranges can exceed the protobuf limit. Do not copy
                # them back into TensorProto.raw_data, even temporarily.
                path, offset, length = external_range(t,base)
                if WIDTHS[T.DataType.Name(t.data_type)] < 8:
                    raise Refusal('type_unavailable',t.name,'packed external CPU weights are unavailable')
                data = (np.memmap(path,dtype=dtype.newbyteorder('<'),mode='r',offset=offset,shape=shape)
                        if length else np.empty(shape,dtype=dtype))
            else:
                data = numpy_helper.to_array(t)
            data.flags.writeable = False
            self.values[t.name] = data

    def check(self, name, shape, dtype, copies=1):
        logical_bytes(name,tuple(shape),dtype_id(dtype))
        storage = math.prod(map(int,shape))*np.dtype(dtype).itemsize
        # A view can outlive its source. Account for the backing allocation once.
        roots = {}
        for v in self.values.values():
            while isinstance(v.base,np.ndarray):
                v = v.base
            roots[id(v)] = v.nbytes
        used = self.weights + sum(roots.values()) + copies*storage
        reserve(name,used,self.limit)
        self.peak = max(used,getattr(self,'peak',0))

    def put(self, name, value):
        v = np.asarray(value)
        self.check(name,v.shape,v.dtype)
        if name in self.declarations:
            expected = self.declarations[name]
            shape = dims(expected)
            if (shape is not None and (len(shape)!=v.ndim or any(
                    d is not None and d!=actual for d,actual in zip(shape,v.shape)))) or (
                    expected.type.tensor_type.elem_type != dtype_id(v.dtype)):
                raise Refusal('shape_invalid',name,f'unexpected {v.shape} {v.dtype}, expected {shape} {expected.type.tensor_type.elem_type}')
        self.values[name] = v

    def run(self, block):
        for line in block.splitlines():
            i,op,*refs = json.loads(line)
            if i!=self.pos or type(i)!=int or i>=len(self.graph.node):
                raise ValueError(f'expected instruction {self.pos}')
            n = self.graph.node[i]
            name = f'{op} #{i} {n.name}'
            if n.op_type != op or len(refs)!=len(n.input):
                raise ValueError(f'{name}: operator signature differs from model')
            try:
                for j,port in zip(refs,n.input):
                    if j is None and not port:
                        continue
                    if type(j)!=int or not 0<=j<len(self.keys):
                        raise ValueError(f'invalid input reference for {port}')
                inputs = [self.keys[j] if j is not None else '' for j in refs]
                args = [self.values[k] if k else None for k in inputs]
                result = compute(n,args,lambda shape,dtype,copies=1:self.check(name,shape,dtype,copies))
                outputs = result if isinstance(result,tuple) else (result,)
                for label,value in zip(n.output,outputs,strict=True):
                    if label:
                        self.put(label,value)
                for k in (*n.input,*n.output):
                    if k and self.last.get(k,i)<=i:
                        self.values.pop(k,None)
                self.pos += 1
                del args,result,outputs,value
            except Refusal:
                raise
            except (ValueError,TypeError,KeyError,IndexError,OverflowError,ArithmeticError) as err:
                raise Refusal('operator',name,str(err)) from err

# The Python node protocol has a fixed signature. Each session owns a private
# interpreter and exactly one graph. Only short instructions and receipts cross
# the pipe, never the numerical payload.
_active = None
_failure = ''
_receipts = []


def _step(fn):
    def call(*args):
        global _failure
        if _failure:
            return _failure
        try:
            return fn(*args)
        except Exception as exc:
            _failure = ('ONNX '+fn.__name__+' failed: '+str(exc))[:1024]
            return _failure
    return call


@_step
def open_graph(document, identity):
    global _active
    if _active is not None:
        raise ValueError('session already bound')
    p = Path(document)
    if not p.is_absolute() or p.suffix.lower()!='.frog' or str(p).startswith('\\\\'):
        raise ValueError('expected a saved local FROG')
    # Current FROG Path in a deployed application is EXE/name.frog.
    deployed = p.parent.suffix.lower()=='.exe' and p.parent.is_file()
    if deployed:
        home = p.parent.resolve(strict=True).parent
        if (home/'runtime/importers/python/python.exe').resolve()!=Path(sys.executable).resolve():
            raise ValueError('invalid executable context')
        root = home/'runtime/onnx'
        with relative(root,'parts.txt').open('rb') as index:
            count = int(index.read(8))
            if index.read(1):
                raise ValueError('invalid ONNX part count')
        if not 1<=count<=8:
            raise ValueError('invalid ONNX package')
        parts = [relative(root,f'model-{i}.part') for i in range(count)]
    else:
        if not p.is_file():
            raise ValueError('missing FROG document')
        root = p.resolve(strict=True).parent
        parts = [relative(root,'original.onnx')]
    limit = memory_limit()
    sizes = [path.stat().st_size for path in parts]
    size = sum(sizes)
    if size>PROTO_LIMIT:
        raise Refusal('protobuf_limit','original.onnx',f'{size} bytes exceed protobuf limit {PROTO_LIMIT}')
    reserve('original.onnx',4*size,limit)
    data = bytearray(size)
    offset = 0
    for path,length in zip(parts,sizes):
        with path.open('rb') as src:
            if src.readinto(memoryview(data)[offset:offset+length])!=length or src.read(1):
                raise ValueError('resource size changed')
        offset += length
    h = hashlib.sha256(hashlib.sha256(data).digest())
    model = onnx.ModelProto.FromString(memoryview(data))
    del data
    for i,t in enumerate(tensor_items(model.graph)):
        if t.data_location==T.EXTERNAL or t.external_data:
            del t.external_data[:]
            t.external_data.add(key='location',value=f'weight-{i}.bin')
            h.update(bytes.fromhex(transfer(t,root)))
    if h.hexdigest()!=identity:
        raise ValueError('model or external weight SHA-256 mismatch')
    inspect_sizes(model.graph,root)
    verify_graph(model,root)
    _active = Session(model,root,limit)
    # Keep mutable input and output files outside the immutable package.
    _active.results = home.parent if deployed else root
    return 'ONNX ready'


@_step
def bind_input(index, filename):
    s = _active
    v = s.graph.input[int(index)]
    dtype = helper.tensor_dtype_to_np_dtype(v.type.tensor_type.elem_type)
    shape = dims(v)
    if not filename:
        if v.name in s.values:
            return 'initializer'
        if None in shape:
            raise ValueError(v.name+' needs an input file for its dynamic shape')
        s.check(v.name,shape,dtype)
        value = np.zeros(shape,dtype=dtype)
    else:
        try:
            path = relative(s.base,filename)
        except Refusal as error:
            if error.reason!='external_resource_missing' or s.base==s.results:
                raise
            path = relative(s.results,filename)
        if path.suffix.lower()=='.npy':
            with path.open('rb') as f:
                version = np.lib.format.read_magic(f)
                read_header = {(1,0):np.lib.format.read_array_header_1_0,
                               (2,0):np.lib.format.read_array_header_2_0}[version]
                actual,fortran,leaf = read_header(f)
                if leaf!=dtype or leaf.hasobject or fortran:
                    raise ValueError(f'{v.name} needs a C-order {dtype} NPY file')
                s.check(v.name,actual,leaf)
                if len(shape)!=len(actual) or any(d is not None and d!=a for d,a in zip(shape,actual)):
                    raise Refusal('shape_invalid',v.name,f'NPY shape {actual}, expected {shape}')
                size = math.prod(actual)*leaf.itemsize
                if os.fstat(f.fileno()).st_size-f.tell()!=size:
                    raise ValueError(f'{v.name}: expected {size} NPY payload bytes')
                value = np.fromfile(f,dtype=leaf,count=math.prod(actual)).reshape(actual)
        elif path.suffix.lower() in ('.png','.jpg','.jpeg') and shape[:2]==(1,3) and len(shape)==4 and dtype==np.float32:
            from PIL import Image
            with Image.open(path,formats=['JPEG','PNG']) as im:
                h,w = shape[2] or im.height,shape[3] or im.width
                s.check(v.name,(im.height,im.width,4),np.uint8,3)
                s.check(v.name,(1,3,h,w),np.float32,3)
                value = np.asarray(im.convert('RGB').resize((w,h)),np.float32).transpose(2,0,1)[None]/255
        else:
            raise ValueError('expected .npy or a compatible RGB PNG/JPEG')
    s.put(v.name,value)
    return v.name+' ready'


@_step
def run_block(instructions):
    _active.run(instructions)
    return str(_active.pos)


@_step
def output_tensor(index):
    s = _active
    if s.pos!=len(s.graph.node):
        raise ValueError('incomplete graph')
    if not _receipts:
        final = s.results/('onnx-run-'+secrets.token_hex(6))
        stage = Path(tempfile.mkdtemp(dir=s.results,prefix='.onnx-output-'))
        try:
            details = []
            for i,out in enumerate(s.graph.output):
                v = s.values[out.name]
                s.check(out.name,v.shape,v.dtype)
                dest = stage/f'{i}.npy'
                np.save(dest,v,allow_pickle=False)
                with dest.open('rb') as f:
                    digest = hashlib.file_digest(f,'sha256').hexdigest()
                details.append(dict(name=out.name,dtype=str(v.dtype),shape=v.shape,
                                    file=dest.name,bytes=v.nbytes,sha256=digest))
                sample = str(v.flat[:min(PREVIEW,12)]) if v.size else '[]'
                _receipts.append(f'{v.dtype} {list(v.shape)}  {final.name}/{dest.name}\n{sample}')
            (stage/'outputs.json').write_text(json.dumps(dict(outputs=details,operations=s.pos,
                peak_accounted_bytes=s.peak),indent=2),encoding='utf-8')
            os.rename(stage,final)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
    return _receipts[int(index)]


def finish_graph(output_count):
    """Report the same diagnostic on the error wire after filling the previews."""
    if _failure:
        raise ValueError(_failure)
    if not _receipts or len(_receipts)!=int(output_count):
        raise ValueError('incomplete ONNX publication')
    return 'ONNX complete'

