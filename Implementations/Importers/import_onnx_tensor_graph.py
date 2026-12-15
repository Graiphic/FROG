# SPDX-License-Identifier: Apache-2.0
"""Emit a typed, editable Studio graph for registered large-tensor CPU sessions."""
from copy import deepcopy
import json
from pathlib import Path
import time


def draft(profile, tensor, digest, language):
    start = time.perf_counter()
    model, identity = profile.model,profile.identity
    graph = model.graph
    prototypes = json.loads(Path(__file__).with_name('Import-WidgetPrototypes.json').read_text(encoding='utf-8'))
    nodes,edges,widgets,objects = [],[],[],[]
    title = graph.name or 'ONNX'
    description = (f'ONNX CPU · {len(graph.node)} operations · SHA-256 {digest}. '
                   'Keep original.onnx and weight-*.bin beside this document. '
                   'Inputs are relative NPY files (fixed inputs default to zero) or RGB images for NCHW float. '
                   'Outputs are saved together as NPY. Each editable block lists the operation index, '
                   'name and operand indices in onnx-mapping.json.')
    document = dict(format='frog.document.draft',draft_revision=7,language='FROG',title=title,
                    metadata=dict(name=title,description=description),
                    frontPanel=dict(grid=dict(pitch=8),widgets=widgets),
                    diagram=dict(nodes=nodes,edges=edges,zoom_percent=100,wire_fragments=[]))

    def primitive(ident,kind,x,y,w,h,**props):
        nodes.append(dict(id=ident,kind='primitive',type='frog.studio.'+kind,palette_catalog_id=kind,
                          label_visible=False,layout=dict(x=x,y=y,width=w,height=h),**props))
        return ident

    def wire(src,port,dest,target):
        edges.append({'id':'e'+str(len(edges)),'from':dict(node=src,port=port),'to':dict(node=dest,port=target)})

    def literal(node,port,text,x,y,path=False):
        kind = 'path' if path else 'string'
        key = node+'-'+port
        primitive(key,kind+'.constant',x,y,236,30,text=text,value_type=kind)
        wire(key,'value',node,port)

    def terminal(ident,role,text,x,y,row,err=False):
        widget = deepcopy(prototypes[('error_' if err else 'string_')+role])
        w = 260 if role=='control' else 490
        widget.update(id=ident,label=text,bounds=dict(x=24 if role=='control' else 318,
                      y=98+row*132,width=w,height=170 if err else 94))
        if not err:
            widget['props']['text.value']=''
            widget['props'].pop('data.default',None)
        widgets.append(widget)
        key = ident+'-terminal'
        typ = 'cluster<"status":bool,"code":i32,"source":string>' if err else 'string'
        nodes.append(dict(id=key,kind='widget_value',widget=ident,type=typ,
                          label_visible=not err,layout=dict(x=x,y=y,width=68,height=30)))
        return key

    def typ(name):
        return dict(canonical=name,children=[],choice_kind='none',choices=[],field_names=[])

    def python_node(key,operation,x,args=(),heading=''):
        catalog = 'connectivity.python.'+operation
        call = operation=='node'
        config = dict(profile='frog.studio.connectivity@1',family='python',catalog_id=catalog,
                      kind='python' if call else 'polymorphic',instance_id='',metadata_state='unconfigured',
                      strict_reference=False,has_return_value=call,return_type=typ('string' if call else 'unknown'),
                      target_type=typ('unknown'),next_identity=len(args)+1,callbacks=[],document_ports=[],properties=[],
                      parameters=[dict(description='Argument passed at this position to the configured Python function.',
                                   direction='input',id=f'parameter_{i+1}',label=label,member_parameter_id='',
                                   metadata_available=False,value_type=typ('string')) for i,label in enumerate(args)],
                      unresolved_reason='Select a type or provide the metadata needed by this node.')
        for field in ('assembly_identity','document_identity','document_path','function_name','member_id',
                      'member_label','metadata_source','module_path','qualified_type_id','reference_class_id'):
            config[field]=''
        primitive(key,catalog,x,160,266 if call else 48,207+24*(len(args)-1) if call else 48,
                  studio_connectivity=config,label=heading or operation)
        nodes[-1]['label_visible']=call

    prev = 'session'
    python_node(prev,'open_session',290)
    literal(prev,'python_version','onnx.tensor.v1',20,178)
    current = primitive('owner','path.current_frog_path',360,40,52,50)
    strings = primitive('file','string.conversion.path_to_string',452,40,52,50)
    wire(current,'result',strings,'value')
    x = 440

    def call(key,fn,heading,params):
        nonlocal x,prev
        x += 690
        python_node(key,'node',x,[label for label,_ in params],heading)
        wire(prev,'session_out',key,'session_in')
        wire(prev,'error_out',key,'error_in')
        prev=key
        literal(key,'module_path','onnx_tensors.py',x-300,214,True)
        literal(key,'function_name',fn,x-300,260)
        literal(key,'return_type','',x-300,310)
        for i,(_,value) in enumerate(params):
            port = f'parameter_{i+1}'
            if isinstance(value,tuple):
                wire(*value,key,port)
            else:
                literal(key,port,value,x-300,370+54*i)
        return key

    call('resource','open_graph','ONNX · verify resources',[('FROG',(strings,'result')),('SHA-256',identity)])
    for i,v in enumerate(graph.input):
        source=terminal(f'input-{i}','control',v.name+' · input file',x+460,476,i)
        call(f'bind-{i}','bind_input',v.name,[('input',str(i)),('file',(source,'value'))])
    for j,block in enumerate(tensor.program_blocks(graph)):
        records = [json.loads(line) for line in block.splitlines()]
        key = call('block-'+str(j),'run_block',f'ONNX {records[0][0]}…{records[-1][0]}',[('instructions',block)])
        for i,op,*_ in records:
            objects.append(dict(source=f'/graph/node/{i}',node=key,operator=op,name=graph.node[i].name))
    for i,v in enumerate(graph.output):
        key=call(f'output-{i}','output_tensor',v.name,[('output',str(i))])
        sink=terminal(f'result-{i}','indicator',v.name,x+334,84,i)
        wire(key,'return_value',sink,'value')
    call('finish','finish_graph','ONNX · check publication',[('outputs',str(len(graph.output)))])
    python_node('close','close_session',x+494)
    wire(prev,'session_out','close','session_in')
    wire(prev,'error_out','close','error_in')
    err=terminal('error_out','indicator','Error',x+620,204,len(graph.output),True)
    wire('close','error_out',err,'value')
    keys = list(dict.fromkeys([v.name for v in graph.input]+[v.name for v in graph.initializer]+
                              [o for n in graph.node for o in n.output if o]))
    widgets.append(dict(id='help',classId='frog.widgets.label',role='support',valueType='support_text',
                        label='ONNX',bounds=dict(x=24,y=18,width=770,height=26),
                        props={'text.value':'ONNX CPU    ·    Relative .npy input    /    Output files and previews',
                               'label.visible':False}))
    return document,dict(onnx_sha256=digest,resource_sha256=identity,profile='onnx.tensor.v1',
                         tensor_names=keys,objects=objects,language=language,
                         initializers=[dict(name=t.name,shape=list(t.dims),type=t.data_type,
                                            resource=f'weight-{i}.bin' if t.external_data else 'original.onnx')
                                       for i,t in enumerate(graph.initializer)],
                         transformations=[],timings=dict(initial_layout_ms=(time.perf_counter()-start)*1000))
