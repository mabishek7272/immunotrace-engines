import os,sys
if os.environ.get('PYTHONHASHSEED')!='20261125':
 os.environ['PYTHONHASHSEED']='20261125';os.execv(sys.executable,[sys.executable,*sys.argv])
import json,random,hashlib
from pathlib import Path
import numpy as np
import torch
from esp_ppq.api import espdl_quantize_onnx,get_target_platform
from esp_ppq.api.espdl_interface import generate_test_value
from esp_ppq.core import TensorQuantizationConfig,RoundingPolicy
from esp_ppq.utils.round import ppq_tensor_round
import esp_ppq.lib as PFL
from esp_ppq.executor import TorchExecutor
ROOT=Path(__file__).resolve().parents[2];ART=ROOT/'training/imt012/artifacts';OUT=ROOT/'export/imt012'
seed=20261125;torch.manual_seed(seed);np.random.seed(seed);random.seed(seed);torch.set_num_threads(4);TensorQuantizationConfig._hash_seed=seed
cal=dict(np.load(ART/'calibration.npz'));assert cal['scalars'].min()>=-10 and cal['scalars'].max()<=10
loader=[{k:torch.from_numpy(cal[k][i:i+1]) for k in ('sers','scalars','baseline_log')} for i in range(2048)]
run=OUT/('run'+sys.argv[1]);run.mkdir(exist_ok=True)
graph=espdl_quantize_onnx(onnx_import_file=str(OUT/'unified.onnx'),espdl_export_file=str(run/'unified.espdl'),calib_dataloader=loader,calib_steps=2048,input_shape=None,inputs=list(loader[0].values()),target='esp32s3',quant_type='w8a8',device='cpu',error_report=False,skip_export=True,collate_fn=lambda x:list(x.values()))
profiles={}
for name,var in graph.inputs.items():
 op=var.dest_ops[0];q=op.config.input_quantization_config[op.inputs.index(var)];profiles[name]={'exponent':int(round(float(torch.log2(q.scale)))),'offset':float(q.offset),'qmin':q.quant_min,'qmax':q.quant_max}
assert profiles['scalars']['exponent']<=-3,profiles
ov=next(iter(graph.outputs.values()));op=ov.source_op;oq=op.config.output_quantization_config[op.outputs.index(ov)]
profiles['concentration_log']={'exponent':int(round(float(torch.log2(oq.scale)))),'offset':float(oq.offset)}
# Audit without silently coarsening: an unmet constraint fails the export gate.
audit=[]
for op in graph.topological_sort():
 if op.type in ('Conv','Gemm','MatMul','Mul') and hasattr(op,'config'):
  a,b=op.config.input_quantization_config[:2];c=op.config.output_quantization_config[0]
  if a.scale is None or b.scale is None or c.scale is None:continue
  ex=[int(round(float(torch.log2(q.scale)))) for q in (a,b,c)]
  audit.append({'name':op.name,'type':op.type,'input_exponent':ex[0],'weight_exponent':ex[1],'output_exponent':ex[2],'margin':ex[2]-ex[0]-ex[1]})
assert all(a['margin']>=0 for a in audit),audit
PFL.Exporter(platform=get_target_platform('esp32s3',quant_type='w8a8')).export(file_path=str(run/'unified.espdl'),graph=graph,values_for_test=generate_test_value(graph,'cpu',list(loader[0].values()),None),export_config=True)
size=(run/'unified.espdl').stat().st_size;assert size<150000,size
# Independent exporter-library rounding/transposition vectors, all 3 target inputs.
vectors=[]
for i in range(8):
 row={}
 for name in ('sers','scalars','baseline_log'):
  exponent=profiles[name]['exponent'];f=cal[name][i].copy();q=ppq_tensor_round(torch.from_numpy(f)/(2.**exponent),policy=RoundingPolicy.ROUND_HALF_UP).clamp(-128,127).numpy().astype('int8')
  if name=='sers':q=q.transpose(1,0)
  row[name]=f.reshape(-1).tolist();row[name+'_expected']=q.reshape(-1).astype(int).tolist()
 vectors.append(row)
(run/'vectors.json').write_text(json.dumps({'exponents':[profiles[k]['exponent'] for k in ('sers','scalars','baseline_log')],'rows':vectors}))
# No TEST data are opened. Quantized fallback is jointly checked on four validations.
executor=TorchExecutor(graph=graph,device='cpu');normal=json.loads((OUT/'normalization.json').read_text());sc=dict(np.load(ART/'scaling.npz'));width=np.asarray(normal['width'],np.float32)
mask=np.load(ART/'validation_gate.npy')>0
for kind in ('VAL_ID','VAL_NOISE'):
 for rev in ('A','B'):
  d=dict(np.load(ART/f'{kind}_{rev}.npz'));scalar=np.clip((d['scalar']-sc['mean'])/sc['std'],-10,10);scalar[:,normal['binary_indices']]=d['scalar'][:,normal['binary_indices']];pred=[]
  for i in range(0,len(scalar),128):
   inputs=[torch.from_numpy(d['sers'][i:i+128]/sc['sers_scale'][None,:,None]),torch.from_numpy(scalar[i:i+128]),torch.from_numpy(d['base'][i:i+128])]
   with torch.no_grad():z=executor.forward(inputs)[0].numpy()
   pred.append(np.expm1(np.clip(z,0,15))*width)
  pred=np.concatenate(pred)
  for j in range(21):
   valid=d['valid'][:,j];y=d['truth'][valid,j];b=d['baseline'][valid,j];p=pred[valid,j]
   def loss(p):return np.array([np.mean(np.abs(p-y)/np.maximum(np.abs(y),1e-12)),np.mean(np.abs(p-y)),np.mean((p-y)**2)])
   if np.any(loss(p)>loss(b)+1e-12):mask[j]=False
(run/'validation_mask.json').write_text(json.dumps({'int8_gate':mask.astype(int).tolist(),'guard':'MAPE, MAE, MSE across VAL_ID/VAL_NOISE and both revisions; masked outputs use exact Rust baseline','test_scoring':False},indent=2))
config={'seed':seed,'python_hash_seed':seed,'configuration_id_seed':seed,'profiles':profiles,'operator_exponent_audit':audit,'coarsening_repairs':[],'bytes':size,'sha256':hashlib.sha256((run/'unified.espdl').read_bytes()).hexdigest(),'calibration_scalar_min':float(cal['scalars'].min()),'calibration_scalar_max':float(cal['scalars'].max()),'tests_scored':False}
(run/'quantization_config.json').write_text(json.dumps(config,indent=2));print(config,flush=True)
# INT8 fallback selection is validation-only; never open TEST files.

(run/'exponents.h').write_text('#pragma once\n#include <stdint.h>\nstatic const int32_t imt012_input_exponents[3] = {'+','.join(str(profiles[k]['exponent']) for k in ('sers','scalars','baseline_log'))+'};\n')

with (run/'exponents.h').open('a') as f:f.write('static const int32_t imt012_output_exponent = '+str(profiles['concentration_log']['exponent'])+';\n')
(run/'gate.h').write_text('#pragma once\n#include <stdint.h>\nstatic const uint8_t imt012_validation_gate[21] = {'+','.join(map(str,mask.astype(int)))+'};\n')
binary=(run/'unified.espdl').read_bytes()
(run/'unified_model.h').write_text('#pragma once\n#include <stdint.h>\n#if defined(__cplusplus)\nalignas(16)\n#else\n_Alignas(16)\n#endif\nstatic const uint8_t imt012_model[] = {'+','.join(map(str,binary))+'};\n')
