"""Read-only host execution of frozen ONNX weights + saved ESP-PPQ configuration.
No observers, calibration, optimization, training or export APIs are called.
"""
import json,re
import numpy as np
import torch
import torch.nn.functional as F
import onnx
from onnx import numpy_helper,helper
class FrozenINT8:
 def __init__(self,root):
  self.j=json.loads((root/'run1/unified.json').read_text());model=onnx.load(root/'unified.onnx')
  self.params={v.name:torch.from_numpy(numpy_helper.to_array(v).copy()) for v in model.graph.initializer};self.nodes=[];skip=set()
  for n in model.graph.node:
   if n.name in skip:continue
   attr={a.name:helper.get_attribute_value(a) for a in n.attribute};outs=list(n.output);relu=False
   if n.op_type in ('Conv','Gemm'):
    followers=[v for v in model.graph.node if v.op_type=='Relu' and v.input[0]==n.output[0]]
    if followers:relu=True;skip.add(followers[0].name);outs+=list(followers[0].output)
   self.nodes.append((n,attr,outs,relu))
 def q(self,x,c):
  if c['state'] not in ('ACTIVATED','PASSIVE'):return x
  val=self.j['values'][str(c['dominator'])];s=val['scale'];o=val['zero_point']
  return (torch.floor(x/s+o+.5).clamp(c['quant_min'],c['quant_max'])-o)*s
 def __call__(self,inputs):
  v={**self.params,**dict(zip(('sers','scalars'),inputs))}
  for n,a,outs,relu in self.nodes:
   if n.op_type=='Constant':v[n.output[0]]=torch.from_numpy(numpy_helper.to_array(a['value']).copy());continue
   args=[v[k] for k in n.input];cfg=list(self.j['configs'][n.name].values());assert len(cfg)==len(args)+1,(n.name,len(cfg),len(args))
   args=[self.q(x,c) for x,c in zip(args,cfg)]
   if n.op_type=='Conv':y=F.conv1d(*args,stride=a['strides'][0],padding=a['pads'][0],dilation=a['dilations'][0],groups=a['group'])
   elif n.op_type=='Gemm':y=a.get('alpha',1)*(args[0]@ (args[1].T if a.get('transB',0) else args[1]))+a.get('beta',1)*args[2]
   elif n.op_type=='AveragePool':y=F.avg_pool1d(args[0],a['kernel_shape'][0],a['strides'][0],a['pads'][0],bool(a.get('ceil_mode',0)),bool(a.get('count_include_pad',1)))
   elif n.op_type=='GlobalAveragePool':y=args[0].mean(-1,keepdim=True)
   elif n.op_type=='Flatten':y=args[0].flatten(a['axis'])
   elif n.op_type=='Concat':y=torch.cat(args,a['axis'])
   elif n.op_type=='Mul':y=args[0]*args[1]
   elif n.op_type=='Add':y=args[0]+args[1]
   elif n.op_type=='Relu':y=F.relu(args[0])
   elif n.op_type=='Tanh':y=torch.tanh(args[0])
   else:raise ValueError(n.op_type)
   if relu:y=F.relu(y)
   y=self.q(y,cfg[-1])
   for name in outs:v[name]=y
  return {name:v[name] for name in ('delta_log','tac_log')}
 def verify(self,root):
  data=json.loads((root/'run1/vectors.json').read_text());outputs=0
  for row in data['rows']:
   inputs=[torch.tensor(np.asarray(row[k],np.float32).reshape(shape)) for k,shape in [('sers',(1,18,256)),('scalars',(1,135))]]
   actual=self(inputs)
   for name,expected in [('delta_log',row['delta_expected']),('tac_log',[row['tac_expected']])]:
    exponent=json.loads((root/'run1/quantization_config.json').read_text())['profiles'][name]['exponent']
    q=actual[name].numpy().ravel()/(2.**exponent)
    assert np.array_equal(q,expected),(name,q,expected)
    outputs+=len(expected)
  text=(root/'run1/unified.info').read_text().split('test outputs value:')[1]
  for name,expected in [('delta_log',data['rows'][0]['delta_expected']),('tac_log',[data['rows'][0]['tac_expected']])]:
   match=re.search('%'+name+r',.*?value: array\(\[(.*?)\]',text,re.S)
   q=[int(x) for x in match[1].replace('\n','').split(',') if x.strip()][:len(expected)]
   assert q==expected
  return {'frozen_exporter_vector_output_lsb_difference':0,'output_codes_checked':outputs,'embedded_binary_exporter_vector_lsb_difference':0,'calibration_rerun':False}
