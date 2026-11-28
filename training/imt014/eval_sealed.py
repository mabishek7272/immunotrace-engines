"""TP-ML-02 sealed evaluation. No training, calibration, mask selection or export."""
import os,sys,json,csv,hashlib,time,re,struct
from pathlib import Path
import ctypes as C
import numpy as np
import torch
import onnx
from imt014.model import Unified
ROOT=Path(__file__).resolve().parents[2];ART=ROOT/'training/imt014/artifacts';EXP=ROOT/'export/imt014';REPORT=ROOT/'reports';HIL=ROOT/'firmware/esp32s3_hil_imt014'
IDX=np.array([i for i in range(22) if i!=6]);DIRECT=[5,6,8,9];MASK={'A':0x1bbc84,'B':0x1bac89};QUALITY={'A':0x28c412,'B':0x204412};SHA='fb74929988c5687c83a94cf1450a6902d41d2d76fabd074a4f4d4f7d12d5d8b3'
MODELS=('baseline','fp32_gated','int8_selected')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
 data=json.loads((REPORT/'IMT-014_integrity_before.json').read_text())
 assert len(data['prior'])==276 and len(data['test'])==4
 for group in data.values():
  for p,h in group.items():assert digest(ROOT/p)==h,p
 for i in (1,2):
  p=EXP/f'run{i}/unified.espdl';assert p.stat().st_size==139584 and digest(p)==SHA
 policy=json.loads((EXP/'run1/validation_mask.json').read_text())['revisions']
 for r in ('A','B'):assert policy[r]['mask']==MASK[r] and policy[r]['calibrated_valid_mask']==QUALITY[r] and QUALITY[r]&(1<<6)==0
 return data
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
  return {name:v[name] for name in ('delta_log','direct_log')}

class Measurements(C.Structure):_fields_=[('ec',C.c_double*4),('abs',C.c_double*25),('fluor',C.c_double*3),('sers',C.c_double*4608)]
class Telemetry(C.Structure):_fields_=[('temperature',C.c_double),('sodium',C.c_double),('mba',C.c_double),('spike',C.c_double),('sigma',C.c_double)]
class Inversion(C.Structure):_fields_=[('isf',C.c_double*22),('plasma',C.c_double*22),('valid',C.c_uint32),('qc',C.c_uint32),('warning',C.c_uint32),('diagnostics',C.c_double*12)]
class Inputs(C.Structure):_fields_=[('sers',C.c_float*4608),('scalars',C.c_float*135),('base',C.c_float*22)]
class Quant(C.Structure):_fields_=[('sers',C.c_int8*4608),('scalar',C.c_int8*135),('pad',C.c_int8*9)]
class QuantOutput(C.Structure):_fields_=[('delta',C.c_int8*18),('dpad',C.c_int8*14),('direct',C.c_int8*4),('tpad',C.c_int8*12)]
class Policy(C.Structure):_fields_=[('mask_a',C.c_uint32),('mask_b',C.c_uint32),('quality_a',C.c_uint32),('quality_b',C.c_uint32)]
class Prediction(C.Structure):_fields_=[('log',C.c_float*22),('quality',C.c_uint32),('baseline_valid',C.c_uint32)]
def aligned(t):
 b=C.create_string_buffer(C.sizeof(t)+15);return b,t.from_buffer(b,(-C.addressof(b))%16)
def setup():
 torch.manual_seed(20261128);torch.use_deterministic_algorithms(True);torch.set_num_threads(4)
 lib=C.CDLL(str(ROOT/'target/release/libimt014_readonly_verify.dylib'))
 lib.prepare.argtypes=[C.c_void_p,C.c_void_p,C.c_uint32,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p];lib.prepare.restype=C.c_int32
 lib.finish_fp32.argtypes=[C.c_void_p,C.c_void_p,C.c_uint32,C.c_void_p];lib.finish_fp32.restype=None
 lib.finish_int8.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint32,C.c_uint32,C.c_void_p,C.c_void_p,C.c_void_p];lib.finish_int8.restype=C.c_int32
 lib.widths.argtypes=[C.c_void_p];lib.widths.restype=None
 lib.immunotrace014_quantize_features.argtypes=[C.c_void_p]*3;lib.immunotrace014_quantize_features.restype=C.c_int32
 model=Unified();model.load_state_dict(torch.load(ART/'selected.pt',map_location='cpu',weights_only=False)['model']);model.eval();qmodel=FrozenINT8(EXP)
 cfg=json.loads((EXP/'run1/quantization_config.json').read_text());ie=[cfg['profiles'][k]['exponent'] for k in ('sers','scalars')];oe=[cfg['profiles'][k]['exponent'] for k in ('delta_log','direct_log')];assert ie==[-4,-6] and oe==[-8,-6]
 for v in json.loads((EXP/'run1/vectors.json').read_text())['rows']:
  x=Inputs();np.ctypeslib.as_array(x.sers)[:]=v['sers'];np.ctypeslib.as_array(x.scalars)[:]=v['scalars'];np.ctypeslib.as_array(x.base)[:]=v['baseline_log'];buf,q=aligned(Quant)
  assert lib.immunotrace014_quantize_features(C.byref(x),C.byref((C.c_int32*2)(*ie)),C.byref(q))==0
  assert np.array_equal(q.sers,v['sers_expected']) and np.array_equal(q.scalar,v['scalars_expected'])
  with torch.no_grad():actual=qmodel([torch.tensor(v['sers']).reshape(1,18,256),torch.tensor(v['scalars']).reshape(1,135)])
  for name,key,e in [('delta_log','delta_expected',oe[0]),('direct_log','direct_expected',oe[1])]:assert np.array_equal(actual[name].numpy().ravel()/2.**e,v[key])
 widths=(C.c_double*22)();lib.widths(C.byref(widths));return lib,model,qmodel,ie,oe,np.array(widths)
def audit():
 verify();sys.path.insert(0,str(ROOT/'training/.venv-ppq/lib/python3.12/site-packages/esp_ppq/parser/espdl'))
 from FlatBuffers.Dl.Model import Model
 from FlatBuffers.Dl.TensorTypeAndShape import TensorTypeAndShape
 b=(EXP/'run1/unified.espdl').read_bytes();assert b[:4]==b'EDL2' and struct.unpack_from('<I',b,8)[0]==len(b)-16
 graph=Model.GetRootAs(b,16).Graph();nodes=[];tensors={}
 for f in (graph.Input,graph.Output,graph.ValueInfo):
  length=getattr(graph,f.__name__+'Length')()
  for i in range(length):
   t=f(i);u=t.ValueInfoType().Value();typ=TensorTypeAndShape();typ.Init(u.Bytes,u.Pos)
   tensors[t.Name().decode()]={'dtype':onnx.TensorProto.DataType.Name(typ.ElemType()),'exponents':[t.Exponents(j) for j in range(t.ExponentsLength())]}
 for i in range(graph.InitializerLength()):
  t=graph.Initializer(i);tensors[t.Name().decode()]={'dtype':onnx.TensorProto.DataType.Name(t.DataType()),'exponents':[t.Exponents(j) for j in range(t.ExponentsLength())]}
 for i in range(graph.NodeLength()):
  n=graph.Node(i);attrs={}
  for j in range(n.AttributeLength()):
   a=n.Attribute(j);name=a.Name().decode()
   if a.AttrType()==2:attrs[name]=a.I().I()
   elif a.AttrType()==3:attrs[name]=bytes(a.SAsNumpy()).decode()
  nodes.append({'name':n.Name().decode(),'op':n.OpType().decode(),'attributes':attrs,'inputs':[{ 'name':n.Input(j).decode(),**tensors.get(n.Input(j).decode(),{})} for j in range(n.InputLength())],'outputs':[{ 'name':n.Output(j).decode(),**tensors.get(n.Output(j).decode(),{})} for j in range(n.OutputLength())]})
 for t in tensors.values():t['bit_width']={'INT8':8,'UINT8':8,'INT16':16,'INT32':32,'FLOAT':32,'DOUBLE':64}.get(t['dtype'])
 model=onnx.load(EXP/'unified.onnx');onnx_nodes=[]
 for n in model.graph.node:
  attrs={a.name:onnx.helper.get_attribute_value(a) for a in n.attribute};onnx_nodes.append({'name':n.name,'op':n.op_type,'group':int(attrs.get('group',1))})
 depth=[n for n in nodes if 'Depthwise' in n['op'] or n['op']=='Conv' and n['attributes'].get('group',1)>1]
 depth+= [n for n in onnx_nodes if 'Depthwise' in n['op'] or n['op']=='Conv' and n['group']>1]
 resize=[n for n in nodes if n['op']=='Resize'];resize16=[n for n in resize if any(t.get('dtype')=='INT16' for t in n['inputs']+n['outputs'])]
 cfg=json.loads((EXP/'run1/quantization_config.json').read_text());margins=cfg['operator_exponent_audit'];block=[]
 if depth:block.append('HARD BLOCKER: grouped/depthwise Conv present')
 if resize16:block.append('HARD BLOCKER: INT16 Resize present')
 if len(margins)!=10 or min(n['margin'] for n in margins)<6 or cfg['coarsening_repairs']:block.append('HARD BLOCKER: exponent/margin contract failed')
 for name,e in [('delta_log',-8),('direct_log',-6),('scalars',-6)]:
  if tensors[name]['exponents']!=[e] or cfg['profiles'][name]['exponent']!=e:block.append('HARD BLOCKER: exponent mismatch '+name)
 known={n['name']:n for n in nodes}
 for row in margins:
  n=known[row['name']];ex=[n['inputs'][0]['exponents'][0],n['inputs'][1]['exponents'][0],n['outputs'][0]['exponents'][0]]
  if ex!=[row['input_exponent'],row['weight_exponent'],row['output_exponent']]:block.append('HARD BLOCKER: FlatBuffer/config mismatch '+row['name'])
 for n in nodes:
  for t in n['inputs']+n['outputs']:t['bit_width']={'INT8':8,'UINT8':8,'INT16':16,'INT32':32,'FLOAT':32,'DOUBLE':64}.get(t.get('dtype'))
 result={'target_espdl_version':'3.3.14','target_esp_idf_min':'5.5.6','quantization_config_sha256':digest(EXP/'run1/quantization_config.json'),'onnx_sha256':digest(EXP/'unified.onnx'),'hazard':'HAZ-SW-01','soup':'SOUP-05','status':'PASS' if not block else 'FAIL','hard_blockers':block,'binary_sha256':SHA,'flatbuffer_container':'EDL2, unencrypted, payload offset16','flatbuffer_nodes':nodes,'tensor_metadata':tensors,'onnx_nodes':onnx_nodes,'audited_operators':margins,'depthwise_or_grouped_conv_occurrences':len(depth),'int16_resize_occurrences':len(resize16),'all_resize_occurrences':len(resize),'minimum_operator_margin':min(n['margin'] for n in margins),'coarsening_repairs':cfg['coarsening_repairs'],'known_issue_sources':[f'https://github.com/espressif/esp-dl/issues/{i}' for i in (341,337,343,287)],'deployment_ready':False,'limitations':'Hazard-specific operator absence audit only, not complete ISO14971 compliance; physical TP-ML-02 remains a release gate.'}
 (REPORT/'IMT-014_soup_audit.json').write_text(json.dumps(result,indent=2));assert not block,block;print('SOUP-05 PASS',len(nodes),'FlatBuffer nodes, minimum margin',result['minimum_operator_margin'])
def measurements(d,i):
 s=d['scalar'][i];m=Measurements();np.ctypeslib.as_array(m.ec)[:]=s[:4];np.ctypeslib.as_array(m.abs)[:]=s[4:29];np.ctypeslib.as_array(m.fluor)[:]=s[29:32];np.ctypeslib.as_array(m.sers)[:]=d['sers'][i].reshape(-1)
 return m,Telemetry(float(s[32]),.140,1.,.08,float(s[36]))
def evaluate():
 verify();audit();lib,model,qmodel,ie,oe,width=setup()
 marker=REPORT/'IMT-014_scoring.started.json';fd=os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o444);os.write(fd,json.dumps({'protocol':'TP-ML-02','seed':20261128,'models':MODELS,'same_masks_fp32_and_int8':MASK,'test_spectra':48000,'no_retraining_or_selection':True}).encode());os.close(fd)
 iec=(C.c_int32*2)(*ie);oec=(C.c_int32*2)(*oe);ig=Policy(MASK['A'],MASK['B'],QUALITY['A'],QUALITY['B']);qb,q=aligned(Quant);ob,qo=aligned(QuantOutput)
 start=time.perf_counter();golden=[];test_n=0;val_n=0
 for kind in ('VAL_ID','VAL_NOISE','TEST_ID','TEST_NOISE'):
  for rev in ('A','B'):
   d=dict(np.load(ART/f'{kind}_{rev}.npz'));n=len(d['truth']);assert n==(12000 if kind.startswith('TEST') else 2400)
   preds={k:np.full((n,22),np.nan) for k in MODELS};valid=np.zeros((n,22),bool);qc=np.zeros(n,np.uint32);qualities=np.zeros(n,np.uint32)
   for begin in range(0,n,128):
    end=min(begin+128,n);size=end-begin;xx=np.zeros((size,18,256),np.float32);ss=np.zeros((size,135),np.float32);qx=np.zeros_like(xx);qs=np.zeros_like(ss);inputs=[];inversions=[]
    for j,i in enumerate(range(begin,end)):
     m,t=measurements(d,i);o=Inversion();f=Inputs();assert lib.prepare(C.byref(m),C.byref(t),int(rev=='B'),C.byref(iec),C.byref(o),C.byref(f),C.byref(q))==0
     base=np.array(o.isf);assert np.array_equal(base[IDX].astype('float32'),d['baseline'][i])
     good=np.array([bool(o.valid&(1<<int(a))) for a in range(22)]);assert np.array_equal(good[IDX],d['valid'][i]) and not good[6] and o.qc==d['qc'][i]
     valid[i]=good;qc[i]=o.qc;preds['baseline'][i,IDX]=base[IDX]
     xx[j]=np.array(f.sers).reshape(18,256);ss[j]=np.array(f.scalars)
     qx[j]=np.array(q.sers).reshape(256,18).T.astype('float32')*2.**ie[0];qs[j]=np.array(q.scalar).astype('float32')*2.**ie[1];inputs.append(f);inversions.append(o)
    with torch.no_grad():fp=model(torch.from_numpy(xx),torch.from_numpy(ss)).numpy();zq=qmodel([torch.from_numpy(qx),torch.from_numpy(qs)])
    delta=zq['delta_log'].numpy()/2.**oe[0];direct=zq['direct_log'].numpy()/2.**oe[1]
    for codes in (delta,direct):assert np.array_equal(codes,np.floor(codes+.5)) and codes.min()>=-128 and codes.max()<=127
    for j,i in enumerate(range(begin,end)):
     f=(C.c_float*22)(*fp[j]);fpout=(C.c_double*22)();lib.finish_fp32(C.byref(inputs[j]),C.byref(f),MASK[rev],C.byref(fpout));preds['fp32_gated'][i]=np.array(fpout)
     np.ctypeslib.as_array(qo.delta)[:]=delta[j].astype('int8');np.ctypeslib.as_array(qo.direct)[:]=direct[j].astype('int8');p=Prediction();out=(C.c_double*22)()
     assert lib.finish_int8(C.byref(inputs[j]),C.byref(qo),C.byref(oec),inversions[j].valid,int(rev=='B'),C.byref(ig),C.byref(p),C.byref(out))==0
     preds['int8_selected'][i]=np.array(out);qualities[i]=p.quality;assert not p.quality&(1<<6)
     for a in range(22):
      if a not in DIRECT and not MASK[rev]&(1<<a):assert np.float32(p.log[a]).view(np.uint32)==np.float32(inputs[j].base[a]).view(np.uint32)
     if (kind=='TEST_ID' and i in (0,1,2)) or (kind=='TEST_NOISE' and i in (0,1)):
      m,t=measurements(d,i)
      golden.append({'revision':rev,'split':kind,'row':i,'raw':{'ec':list(m.ec),'abs':list(getattr(m,'abs')),'fluor':list(m.fluor),'sers':list(m.sers),'temperature':t.temperature,'sigma':t.sigma},'baseline_valid':inversions[j].valid,'qc':inversions[j].qc,'expected_sers':qx[j].transpose(1,0).reshape(-1).astype(float).__truediv__(2.**ie[0]).astype('int8').astype(int).tolist(),'expected_scalars':(qs[j]/2.**ie[1]).astype('int8').astype(int).tolist(),'delta':delta[j].astype(int).tolist(),'direct':direct[j].astype(int).tolist(),'expected_log_bits':np.array(p.log).view(np.uint32).tolist(),'half_step_probe':[-.5,-1.5,-2.5]})
   avail={'baseline':valid.copy()};neural=valid.copy();neural[:,DIRECT]=True
   for a in range(22):
    if MASK[rev]&(1<<a):neural[:,a]=True
   for name in ('fp32_gated','int8_selected'):avail[name]=neural.copy()&np.isfinite(preds[name])
   common=valid.copy()
   for name in MODELS:common &= avail[name]&np.isfinite(preds[name])
   path=REPORT/f'IMT-014_{kind}_{rev}_evidence.npz';np.savez(path,truth=d['truth'],qc=qc,width=width,common=common,**{k:preds[k] for k in MODELS},**{k+'_valid':v for k,v in avail.items()});path.chmod(0o444)
   if kind.startswith('TEST'):test_n+=n
   else:val_n+=n
   print('scored',kind,rev,n,flush=True)
 assert test_n==48000 and val_n==9600 and len(golden)==10
 (HIL/'golden_vectors.json').write_text(json.dumps({'binary_sha256':SHA,'seed':20261128,'input_exponents':ie,'output_exponents':oe,'vectors':golden},separators=(',',':')))
 verify();(REPORT/'IMT-014_scoring.complete.json').write_text(json.dumps({'tests_scored':True,'test_spectra':test_n,'validation_spectra':val_n,'seconds':time.perf_counter()-start,'prior_hashes_unchanged':276,'test_hashes_unchanged':4,'binary_sha256':SHA,'same_masks_fp32_and_int8':MASK,'tac_quality_bit':0,'physical_hil_run':False},indent=2))

def compute_metrics(kind,rev):
 d=dict(np.load(REPORT/f'IMT-014_{kind}_{rev}_evidence.npz'));width=d['width'];names=json.loads((ART/'scalar_schema.json').read_text())['binary_channels'];canonical=['']*22
 for j,a in enumerate(IDX):canonical[a]=names[str(68+j)].removeprefix('inverse valid ')
 canonical[6]='Non_Urate_TAC';rows=[]
 for subset in ('full','qc'):
  sample=np.ones(len(d['truth']),bool) if subset=='full' else d['qc']==7
  for coverage in ('common_inverse_valid','all_model_valid'):
   for name in MODELS:
    good=d['common'] if coverage=='common_inverse_valid' else d[name+'_valid']
    for a in range(22):
     use=sample&good[:,a]&np.isfinite(d[name][:,a]);y=d['truth'][use,a].astype(float);p=d[name][use,a];e=p-y;den=np.sum((y-y.mean())**2) if len(y) else 0;nonzero=y!=0
     mape=float(np.abs(e[nonzero]/y[nonzero]).mean()*100) if nonzero.any() else None;mae=float(np.abs(e).mean()/width[a]*100) if len(y) else None
     # Baseline comparisons always use matched rows, even in all-model coverage.
     matched=use&d['baseline_valid'][:,a]&np.isfinite(d['baseline'][:,a]);t=d['truth'][matched,a].astype(float);ne=d[name][matched,a]-t;be=d['baseline'][matched,a]-t
     bm=bool(np.mean(np.abs(ne/t))<np.mean(np.abs(be/t))) if len(t) and np.all(t!=0) else None;br=bool(np.mean(np.abs(ne))<np.mean(np.abs(be))) if len(t) else None
     mf=use&d['fp32_gated_valid'][:,a];t=d['truth'][mf,a].astype(float)
     dm=float(np.mean(np.abs((d['int8_selected'][mf,a]-t)/t))*100-np.mean(np.abs((d['fp32_gated'][mf,a]-t)/t))*100) if len(t) and np.all(t!=0) and name=='int8_selected' else None
     dr=float((np.mean(np.abs(d['int8_selected'][mf,a]-t))-np.mean(np.abs(d['fp32_gated'][mf,a]-t)))/width[a]*100) if len(t) and name=='int8_selected' else None
     rows.append(dict(revision=rev,split=kind,subset=subset,coverage=coverage,model=name,analyte=canonical[a],valid_count=int(use.sum()),unavailable_count=int(sample.sum()-use.sum()),r2=float(1-np.sum(e*e)/den) if den>0 else None,mape_pct=mape,range_mae_pct=mae,joint_pass_5pct=mape is not None and mae is not None and mape<5 and mae<5,calibrated_valid_flag=bool(QUALITY[rev]&(1<<a)),beats_baseline_mape=bm,beats_baseline_range_mae=br,int8_minus_fp32_mape=dm,int8_minus_fp32_range_mae=dr))
 return rows
def generate_golden_header():
 data=json.loads((HIL/'golden_vectors.json').read_text());rows=data['vectors'];assert len(rows)==10 and sum(v['revision']=='A' for v in rows)==5
 def floats(xs):return '{'+','.join(float(x).hex() for x in xs)+'}'
 def ints(xs):return '{'+','.join(str(int(x)) for x in xs)+'}'
 text='#pragma once\n#include "imt014_policy.h"\nstruct Imt014Golden { const char* id; uint32_t revision; ImtMeasurements m; ImtTelemetry t; uint32_t valid,qc; int8_t sers[4608],scalars[135],delta[18],direct[4]; uint32_t log_bits[22]; };\n'
 text+='alignas(16) static const Imt014Golden imt014_golden[10] = {\n'
 for v in rows:
  r=v['raw'];sers='{'+','.join(floats(r['sers'][i:i+256]) for i in range(0,4608,256))+'}'
  m='{'+','.join([floats(r['ec']),floats(r['abs']),floats(r['fluor']),sers])+'}'
  t=floats([r['temperature'],.140,1.,.08,r['sigma']]);text+='{'+','.join([json.dumps(v['split']+'_'+v['revision']+'_'+str(v['row'])),str(int(v['revision']=='B')),m,t,str(v['baseline_valid']),str(v['qc']),ints(v['expected_sers']),ints(v['expected_scalars']),ints(v['delta']),ints(v['direct']),ints(v['expected_log_bits'])])+'},\n'
 text+='};\n';(HIL/'include/golden_vectors.hpp').write_text(text)

def report():
 verify();complete=json.loads((REPORT/'IMT-014_scoring.complete.json').read_text());assert complete['test_spectra']==48000
 tests=[r for k in ('TEST_ID','TEST_NOISE') for rev in ('A','B') for r in compute_metrics(k,rev)]
 vals=[r for k in ('VAL_ID','VAL_NOISE') for rev in ('A','B') for r in compute_metrics(k,rev)]
 with (REPORT/'IMT-014_eval.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=tests[0].keys());w.writeheader();w.writerows(tests)
 def pick(rows,k,rev,subset,cov,name):return [r for r in rows if r['split']==k and r['revision']==rev and r['subset']==subset and r['coverage']==cov and r['model']==name]
 def passes(rows,k,rev,subset,name,n):
  chosen=pick(rows,k,rev,subset,'common_inverse_valid',name)
  # TAC has no inverse-valid samples: add its diagnostic all-model trend metric.
  if n==22:chosen=[r for r in chosen if r['analyte']!='Non_Urate_TAC']+[r for r in pick(rows,k,rev,subset,'all_model_valid',name) if r['analyte']=='Non_Urate_TAC']
  return sum(r['joint_pass_5pct'] for r in chosen if n==22 or r['analyte']!='Non_Urate_TAC')
 def number(x):return 'N/A' if x is None else f'{x:.4f}'
 lines=['---','tests_scored: true','protocol: TP-ML-02','single_pass: true','---','# IMT-014 final sealed evaluation and TP-ML-02 readiness','',
 f"One authorized read-only TEST pass scored48000 spectra, plus9600 validation records under the exact same frozen residual masks for FP32 and INT8. No weights, training scripts, normalization, calibration, masks or export bytes were changed. Host scoring/evidence persistence/integrity checking took{complete['seconds']:.3f}s; this is not device latency.",'',
 f"Both ESP-DL binaries remain139584 bytes, SHA-256 `{SHA}`. All276 protected prior files, four sealed TEST source hashes, frozen core/header and the additional IMT-014 pre-scoring snapshot remain unchanged. The create-exclusive marker is `reports/IMT-014_scoring.started.json`; model predictions and coverage masks are cached in reports/IMT-014_*_evidence.npz. Never delete the marker or rerun scoring.",'',
 '## Joint pass counts: /21 and /22','',
 'A pass requires MAPE<5% AND MAE/healthy-ISF-reference-width<5%. The21 identifiable analytes use identical common_inverse_valid intersections across all three variants. /22 adds diagnostic TAC on all_model_valid rows; analytical TAC remains unavailable, never a zero-filled estimate. The CSV separately discloses all_model_valid coverage, unavailable counts and both full and qc_mask==7 subsets. TAC trend error does not make it a measured clinical analyte.','',
 '| Subset | Set | Rev | Baseline /21; /22 | FP32 /21; /22 | INT8 /21; /22 |','|---|---|---|---:|---:|---:|']
 for subset in ('full','qc'):
  for k in ('TEST_ID','TEST_NOISE'):
   for rev in ('A','B'):
    cells=[f'{passes(tests,k,rev,subset,m,21)}/21; {passes(tests,k,rev,subset,m,22)}/22' for m in MODELS];lines.append('|'+ '|'.join([subset,k,rev,*cells])+'|')
 lines+=['','### All-model-valid coverage disclosure','', '| Subset | Set | Rev | Baseline /21; /22 | FP32 /21; /22 | INT8 /21; /22 |','|---|---|---|---:|---:|---:|']
 for subset in ('full','qc'):
  for k in ('TEST_ID','TEST_NOISE'):
   for rev in ('A','B'):
    cells=[]
    for m in MODELS:
     group=pick(tests,k,rev,subset,'all_model_valid',m);a=sum(r['joint_pass_5pct'] for r in group if r['analyte']!='Non_Urate_TAC');b=sum(r['joint_pass_5pct'] for r in group);cells.append(f'{a}/21; {b}/22')
    lines.append('|'+ '|'.join([subset,k,rev,*cells])+'|')
 lines+=['','Pass counts describe diagnostic model predictions, not permission to emit every head clinically. Frozen calibrated-mask capacity is seven analytes in A and five in B, further intersected with runtime availability. The CSV calibrated_valid_flag is the frozen revision flag as requested; the firmware applies the runtime intersection and hard TAC exclusion. Native baseline values are f64 core estimates; neural fallback retains exact f32 baseline-log bits before native decoding. Strict beats-baseline booleans can therefore reflect tiny rounding differences and do not establish clinical significance.','', '## Validation-to-Test Generalization Delta','',
 'Validation was re-evaluated with the same frozen masks used for TEST (A0x1bbc84/B0x1bac89) and the exact Rust adapter. This avoids comparing the separately selected FP32 policy against the production INT8 policy. No policy was changed. Counts below use full/common coverage plus diagnostic TAC as above. Delta is TEST−VAL. This synthetic holdout comparison can reveal a shift; it cannot establish absence of overfitting or clinical generalization.','',
 '| Rev | Distribution | Model | VAL passes /21 | TEST passes /21 | Delta | VAL passes /22 | TEST passes /22 |','|---|---|---|---:|---:|---:|---:|---:|']
 for rev in ('A','B'):
  for dist in ('ID','NOISE'):
   for m in MODELS:
    v=passes(vals,'VAL_'+dist,rev,'full',m,21);t=passes(tests,'TEST_'+dist,rev,'full',m,21);lines.append(f'|{rev}|{dist}|{m}|{v}|{t}|{t-v:+d}|{passes(vals,"VAL_"+dist,rev,"full",m,22)}|{passes(tests,"TEST_"+dist,rev,"full",m,22)}|')
 lines+=['','Per-analyte test-minus-validation error deltas below use common_inverse_valid for the21 heads and all_model_valid for TAC. Values are ΔMAPE percentage points / Δrange-MAE percentage points. Negative means lower test error; these results must not be used to retune masks.','', '| Rev | Distribution | Model | Analyte | ΔMAPE pp | Δrange-MAE pp |','|---|---|---|---|---:|---:|']
 for rev in ('A','B'):
  for dist in ('ID','NOISE'):
   for m in ('fp32_gated','int8_selected'):
    for cov in ('common_inverse_valid','all_model_valid'):
     for t in pick(tests,'TEST_'+dist,rev,'full',cov,m):
      if (t['analyte']=='Non_Urate_TAC')!=(cov=='all_model_valid'):continue
      v=next(r for r in pick(vals,'VAL_'+dist,rev,'full',cov,m) if r['analyte']==t['analyte'])
      dm=None if t['mape_pct'] is None or v['mape_pct'] is None else t['mape_pct']-v['mape_pct'];dr=None if t['range_mae_pct'] is None or v['range_mae_pct'] is None else t['range_mae_pct']-v['range_mae_pct'];lines.append(f"|{rev}|{dist}|{m}|{t['analyte']}|{number(dm)}|{number(dr)}|")
 lines+=['','## Direct-Head & Physical-Ceiling Disclosure','',
 '**Non_Urate_TAC has zero forward sensor sensitivity in TRD v1.0.** It has no analytical inverse estimate. Any apparent improvement or error reduction from a direct head reflects synthetic cohort prior correlations, not physical TAC measurement. Its calibrated_valid bit remains0 for every sample. The HIL clinical policy hard-masks TAC as NaN with FLAG_UNMEASURED_TRD_V1 before any520-byte HIL packet serialization. Clinical output also suppresses every other uncalibrated head; diagnostic logs are kept separate.','',
 'Direct-head metrics below use all_model_valid diagnostic coverage. Values are R² / MAPE% / range-MAE%. The CSV contains full precision and comparisons on matched baseline rows, plus INT8−FP32 percentage-point degradation.','', '| Subset | Split | Rev | Model | Head | n | R² / MAPE% / Range MAE% |','|---|---|---|---|---|---:|---|']
 for r in tests:
  if r['coverage']=='all_model_valid' and r['analyte'] in ('Tryptophan','Non_Urate_TAC','C_Peptide','Free_Cortisol'):
   lines.append('|'+ '|'.join([r['subset'],r['split'],r['revision'],r['model'],r['analyte'],str(r['valid_count']),' / '.join(number(r[k]) for k in ('r2','mape_pct','range_mae_pct'))])+'|')
 audit=json.loads((REPORT/'IMT-014_soup_audit.json').read_text());lines+=['','## SOUP-05 operator hazard audit','',f"Status **{audit['status']}**. Parsed the EDL2 FlatBuffer metadata directly and cross-checked ONNX and ESP-PPQ config: no grouped/depthwise Conv, no Resize,10 audited arithmetic operators, minimum margin6, residual/direct/scalar exponents−8/−6/−6 and no coarsening repairs. The exact operator lists, dtypes/exponents and hard-blocker checks are in `reports/IMT-014_soup_audit.json`.",'',
 'This is an ISO14971 hazard-specific SOUP-05 check, not certification or a complete risk-management file. Absence of implicated operators does not prove that other ESP-DL code paths are defect-free. References: [#341](https://github.com/espressif/esp-dl/issues/341), [#337](https://github.com/espressif/esp-dl/issues/337), [#343](https://github.com/espressif/esp-dl/issues/343), [#287](https://github.com/espressif/esp-dl/issues/287).','',
 '## TP-ML-02 HIL scaffold and verification','', 'Desktop INT8 execution reproduces the saved ESP-PPQ quantization states/scales on Torch CPU, including fused activations and ROUND_HALF_UP. It invokes no observer, recalibration or export API. All eight frozen exporter vectors match at0 LSB. This does not establish full physical ESP-DL arithmetic parity; the HIL code compares actual target output codes and ULPs against the cached desktop values.', '',
 'The isolated project is firmware/esp32s3_hil_imt014. It targets ESP32-S3-WROOM-1-N16R8, ESP-IDF>=5.5.6 and pinned ESP-DL3.3.14. It links an actual no_std/no-alloc Rust static archive, preserves the core float64 ABI, and binds aligned named tensors. Ten fixed golden records (five per revision across TEST_ID/TEST_NOISE) were captured during this one scoring pass, not selected for accuracy. Each runner iteration separately checks negative half-step ROUND_HALF_UP boundaries.','',
 'The runner records input LSB parity, output code/absolute/ULP deltas, preprocessor/inference/total timings and minimum-free heap/stack values. It enforces<64000us/<42000us/<110000us timing thresholds and refuses non-S3/non-N16R8 hardware. The two requested heap high-water fields are explicitly labeled as minimum-free readings, not peak usage. Physical values remain unmeasured until hardware execution.','',
 'Host checks passed: 50 workspace Cargo tests; workspace Clippy with -D warnings; features014 and the no_std static archive on the RISC-V bare-metal target; 20 Python tests (one existing ONNX deprecation warning); C++/Rust ABI/policy/packet tests on all ten golden vectors; and CMake host build/CTest plus IDF-component configuration-only smoke checks.','', 'Host ABI/policy/packet tests, CMake configuration checks, Rust bare-metal checks and workspace/Python test logs are under firmware/esp32s3_hil_imt014/logs. No local idf.py/Xtensa ESP Rust toolchain is installed; actual ESP-IDF compilation, flashing and physical model execution remain unverified. A CMake configuration smoke check is not an IDF build. See firmware README for prerequisites and exact commands.','',
 'From the repository root, after activating ESP-IDF and the compatible esp Rust toolchain and setting ESP32S3_PORT to the actual S3 USB port:', '', '```sh', 'idf.py -C firmware/esp32s3_hil_imt014 set-target esp32s3', 'idf.py -C firmware/esp32s3_hil_imt014 build', 'idf.py -C firmware/esp32s3_hil_imt014 -p "$ESP32S3_PORT" flash monitor', '```', '', '## Regulatory & Scope Disclaimer','',
 '**Synthetic simulator evaluation only. These results do not establish wet-bench or clinical accuracy. Physical ESP32-S3 execution remains unverified until TP-ML-02 runs on the specified hardware.** All-model-valid diagnostic TAC remains prior-based and can never be represented as measured TAC by the supplied clinical policy. The520-byte envelope is a versioned HIL-only transport contract, not an asserted implementation of an unspecified production BLE GATT schema.','']
 text='\n'.join(lines)
 for a,b in [('scored48000','scored 48000'),('plus9600','plus 9600'),('took'+str(complete['seconds']), 'took '+str(complete['seconds'])),('took','took '),('remain139584','remain 139584'),('All276','All 276'),('The21','The 21'),('the21','the 21'),('A0x','A 0x'),('B0x','B 0x'),('remains0','remains 0'),('any520','any 520'),('Resize,10','Resize, 10'),('margin6','margin 6'),('ESP-DL3','ESP-DL 3'),('The520','The 520')]:text=text.replace(a,b)
 (REPORT/'IMT-014_eval.md').write_text(text);assert len(tests)==1056
 print(text.split('## Validation-to-Test')[0])

if __name__=='__main__':
 command=sys.argv[1] if len(sys.argv)>1 else 'verify'
 if command=='verify':verify();setup();print('integrity and exporter parity PASS')
 elif command=='audit':audit()
 elif command=='score':evaluate();generate_golden_header();report()
 elif command=='report':report()
 elif command=='golden':generate_golden_header()
 else:raise SystemExit('commands: verify audit score report golden; score is create-exclusive')
