# SPDX-License-Identifier: Apache-2.0
"""Exercise the installed converter and registered worker, using bounded tensors."""
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np
import onnx
from onnx import TensorProto as T, helper, numpy_helper

root = Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root))
import onnx_tensors as t


def refused(code, f, *args):
    try:
        f(*args)
    except t.Refusal as e:
        assert e.reason==code,(e.reason,e)
        return
    raise AssertionError('missing refusal '+code)


def graph(size, weight=False):
    x = helper.make_tensor_value_info('input',T.FLOAT,[size])
    y = helper.make_tensor_value_info('output',T.FLOAT,[size])
    weights = [numpy_helper.from_array(np.arange(size,dtype=np.float32),'w')] if weight else []
    nodes = [helper.make_node('Add',['input','w'],['output']) if weight else
             helper.make_node('Identity',['input'],['output'])]
    return helper.make_model(helper.make_graph(nodes,'compact',[x],[y],weights),
                             opset_imports=[helper.make_opsetid('',17)],ir_version=10)


def cli(path,*args):
    return subprocess.run([sys.executable,'-I','-B',str(root/'Import-OnnxGraph.py'),str(path),*args],
                          timeout=30,capture_output=True,text=True,encoding='utf-8')


def packet(text):
    b = text.encode('utf-8')
    return struct.pack('<I',len(b))+b


def worker(folder,identity,model):
    p = subprocess.Popen([sys.executable,'-I','-S','-B',root.parent/'browser/python_session_worker.py',
                          root/'onnx-session.json'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def receive():
        n,code = struct.unpack('<II',p.stdout.read(8))
        data = p.stdout.read(n-4)
        assert not code,code
        return data
    def invoke(fn,*args):
        data = b''.join(map(packet,('onnx_tensors.py',fn,','.join(['string']*len(args))+'->string',*args)))
        p.stdin.write(struct.pack('<I',len(data))+data)
        p.stdin.flush()
        text = receive()[4:].decode('utf-8')
        assert 'failed' not in text,text
        return text
    try:
        assert struct.unpack('<II',receive())==(3,13)
        invoke('open_graph',str(folder/'test.frog'),identity)
        invoke('bind_input','0','')
        for block in t.program_blocks(model.graph):
            invoke('run_block',block)
        print(invoke('output_tensor','0'))
        assert invoke('finish_graph','1')=='ONNX complete'
        p.stdin.write(bytes(4))
        p.stdin.flush()
        assert receive()==b''
        assert p.wait(6)==0
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def run():
    for dtype,bits in [(T.FLOAT,32),(T.DOUBLE,64),(T.BOOL,8),(T.INT4,4),(T.UINT2,2)]:
        n=t.TENSOR_LIMIT*8//bits
        assert t.logical_bytes('limit',(n,),dtype)==t.TENSOR_LIMIT
        refused('tensor_budget',t.logical_bytes,'over',(n+1,),dtype)
    assert t.logical_bytes('odd',(3,),T.INT4)==2
    assert t.logical_bytes('scalar',(),T.FLOAT)==4
    refused('shape_overflow',t.logical_bytes,'overflow',(2**62,8),T.FLOAT)
    refused('shape_invalid',t.logical_bytes,'invalid',(-1,0),T.FLOAT)
    assert t.logical_bytes('image',(1,3,480,640),T.FLOAT)==3686400
    assert t.logical_bytes('weights',(128,64,3,3),T.FLOAT)==294912
    with tempfile.TemporaryDirectory() as temp:
        base=Path(temp).resolve()
        source=base/'test.onnx'
        boundary=t.TENSOR_LIMIT//4
        for field in ('input','output','value_info'):
            g=graph(1).graph
            getattr(g,field).append(helper.make_tensor_value_info('limit',T.FLOAT,[boundary]))
            assert t.inspect_sizes(g,base)
            getattr(g,field)[-1].type.tensor_type.shape.dim[0].dim_value+=1
            refused('tensor_budget',t.inspect_sizes,g,base)
        g=graph(1).graph
        g.initializer.append(T(name='weight',data_type=T.FLOAT,dims=[boundary+1]))
        refused('tensor_budget',t.inspect_sizes,g,base)
        constant=helper.make_node('ConstantOfShape',['shape'],['result'])
        dynamic=t.Session(graph(1),base,2*t.TENSOR_LIMIT)
        refused('tensor_budget',t.compute,constant,[np.array([boundary+1])],
                lambda shape,dtype:dynamic.check('dynamic',shape,dtype))
        for n in (4096,4097,73728,921600,t.TENSOR_LIMIT//4,t.TENSOR_LIMIT//4+1):
            source.write_bytes(graph(n).SerializeToString())
            r=cli(source,'--analyze')
            assert r.returncode==0,r.stderr
            result=json.loads(r.stdout)
            if n>t.TENSOR_LIMIT//4:
                assert result['diagnostics'][0]['code']=='onnx_import.tensor_budget',result
            else:
                assert result['status']=='compatible',result
        model=graph(73728,True)
        # Embedded numeric weights must select real connected primitives.
        # The external-data control below still exercises the explicit Python mode.
        source.write_bytes(model.SerializeToString())
        native=base/'native'
        r=cli(source,'--frontend',root/'frog-frontend.exe','--output',native)
        assert not r.returncode,(r.stdout,r.stderr)
        receipt=json.loads((native/'onnx-mapping.json').read_bytes())
        assert receipt['profile']=='onnx.native.resources.v1'
        files=list(native.glob('*.frogdata'))
        assert len(files)==1 and files[0].stem==hashlib.sha256(files[0].read_bytes()).hexdigest()
        assert files[0].read_bytes()==np.arange(73728,dtype='<f4').tobytes()
        frog=(native/'test.frog').read_text(encoding='utf-8')
        assert 'run_block' not in frog and 'numeric-resource-le-v1' in frog
        diagram=json.loads(frog)['diagram']
        add=next(i['frog_id'] for i in receipt['objects'] if i.get('op_type')=='Add')
        assert len([e for e in diagram['edges'] if e['to']['node']==add])==2
        assert any(e['from']['node']==add for e in diagram['edges'])
        shape = helper.make_tensor_value_info("shape", T.INT64, [1])
        y = helper.make_tensor_value_info("Y", T.INT64, [None])
        one = numpy_helper.from_array(np.array([1], dtype=np.int64))
        fill = helper.make_node("ConstantOfShape", ["shape"], ["Y"], value=one)
        shape_model = helper.make_model(helper.make_graph([fill], "fill", [shape], [y]),
                                        opset_imports=[helper.make_opsetid("", 17)], ir_version=10)
        shape_file = base/"fill.onnx"
        onnx.save_model(shape_model, shape_file)
        result = cli(shape_file, "--frontend", root/"frog-frontend.exe", "--output", base/"fill")
        assert not result.returncode, (result.stdout, result.stderr)
        entries = json.loads((base/"fill/onnx-mapping.json").read_bytes())["objects"]
        item = next(o for o in entries if o.get("op_type")=="ConstantOfShape")
        assert item["attributes"] == [dict(name="value", type="INT64", shape=[1], value=1)]
        assert any(o["source"]==item["source"]+"/attribute/value" and o.get("value")==1 for o in entries)
        s=t.Session(model,base,800000)
        refused('memory',s.put,'input',np.zeros(73728,np.float32))
        onnx.save_model(model,source,save_as_external_data=True,all_tensors_to_one_file=True,
                        location='weights.bin',size_threshold=0)
        out=base/'converted'
        r=cli(source,'--frontend',root/'frog-frontend.exe','--output',out)
        assert not r.returncode,(r.stdout,r.stderr)
        moved=out.rename(base/'moved')
        mapping=json.loads((moved/'onnx-mapping.json').read_text(encoding='utf-8'))
        assert (moved/'test.frog').stat().st_size<100000
        worker(moved,mapping['resource_sha256'],model)
        result=next(moved.glob('onnx-run-*/0.npy'))
        actual=np.load(result,allow_pickle=False)
        assert actual.dtype==np.float32 and np.array_equal(actual,np.arange(73728,dtype=np.float32))
        with (moved/'weight-0.bin').open('r+b') as out:
            out.write(b'xxxx')
        assert 'SHA-256 mismatch' in t.open_graph(str(moved/'test.frog'),mapping['resource_sha256'])
        t._failure=''
        (moved/'weight-0.bin').write_bytes(b'truncated')
        assert 'failed' in t.open_graph(str(moved/'test.frog'),mapping['resource_sha256'])
        (base/'weights.bin').write_bytes(b'truncated')
        r=cli(source,'--analyze')
        assert json.loads(r.stdout)['diagnostics'][0]['code']=='onnx_import.tensor_length'
        refused('external_resource_path',t.relative,base,'../weights.bin')
        bad=graph(4097,True)
        bad.graph.initializer[0].raw_data=b'1234'
        refused('tensor_length',t.inspect_sizes,bad.graph,base)
    print('ONNX_COMPACT_PASS metadata, overflow, live budget, relocated binary weights, worker output, truncation')


if __name__=='__main__':
    run()
