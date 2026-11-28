import os,sys
if os.environ.get('PYTHONHASHSEED')!='20261128':
 os.environ['PYTHONHASHSEED']='20261128';os.execv(sys.executable,[sys.executable,"-m","imt014.quantize",*sys.argv[1:]])
import json,random,hashlib,shutil
from pathlib import Path
import numpy as np
import torch
from esp_ppq.api import espdl_quantize_onnx,get_target_platform
from esp_ppq.api.espdl_interface import generate_test_value
from esp_ppq.core import TensorQuantizationConfig,RoundingPolicy
from esp_ppq.utils.round import ppq_tensor_round
import esp_ppq.lib as PFL
from esp_ppq.executor import TorchExecutor
from .protocol import ART,OUT,MASTER_SEED,IDX,WIDTH,normalize,frozen,SEEDS,cfg,DIRECT_INDICES,RESIDUAL_INDICES
from .select import choose,reconstruct,canonical_baseline
seed=MASTER_SEED;torch.manual_seed(seed);np.random.seed(seed);random.seed(seed);torch.set_num_threads(4);TensorQuantizationConfig._hash_seed=seed
cal=dict(np.load(ART/'calibration.npz'));assert cal['scalars'].min()>=-10 and cal['scalars'].max()<=10
loader=[{k:torch.from_numpy(cal[k][i:i+1]) for k in ('sers','scalars')} for i in range(2048)]
run=OUT/('run'+sys.argv[1]);run.mkdir(exist_ok=True)
# ESP-PPQ simplifies its ONNX input in-place. Each run starts from a clean copy.
shutil.copyfile(OUT/'unified.onnx',run/'unified.onnx')
graph=espdl_quantize_onnx(onnx_import_file=str(run/'unified.onnx'),espdl_export_file=str(run/'unified.espdl'),calib_dataloader=loader,calib_steps=2048,input_shape=None,inputs=list(loader[0].values()),target='esp32s3',quant_type='w8a8',device='cpu',error_report=False,skip_export=True,collate_fn=lambda x:list(x.values()))
def output_q(var):
 op=var.source_op;return op.config.output_quantization_config[op.outputs.index(var)]
# Contractual residual scale, not an exponent coarsening repair. QAT uses this
# same -8 scale and clips positive +0.5 to the maximum signed code 127/256.
q=output_q(graph.outputs['delta_log']);q.dominated_by.scale=torch.tensor(2.**-8)
q=output_q(graph.outputs['direct_log']);q.dominated_by.scale=torch.tensor(min(float(q.scale),2.**-6))
profiles={}
for name,var in graph.inputs.items():
 op=var.dest_ops[0];q=op.config.input_quantization_config[op.inputs.index(var)];profiles[name]={'exponent':int(round(float(torch.log2(q.scale)))),'offset':float(q.offset),'qmin':q.quant_min,'qmax':q.quant_max}
for name,var in graph.outputs.items():
 q=output_q(var);profiles[name]={'exponent':int(round(float(torch.log2(q.scale)))),'offset':float(q.offset),'qmin':q.quant_min,'qmax':q.quant_max}
assert profiles['scalars']['exponent']<=-3,profiles
assert profiles['delta_log']['exponent']<=-8,profiles
assert profiles['direct_log']['exponent']<=-6,profiles
# Never silently repair/coarsen accumulators: fail the gate if any margin <0.
audit=[]
for op in graph.topological_sort():
 if op.type in ('Conv','Gemm','MatMul','Mul') and hasattr(op,'config'):
  a,b=op.config.input_quantization_config[:2];c=op.config.output_quantization_config[0]
  if a.scale is None or b.scale is None or c.scale is None:continue
  ex=[int(round(float(torch.log2(q.scale)))) for q in (a,b,c)]
  audit.append({'name':op.name,'type':op.type,'input_exponent':ex[0],'weight_exponent':ex[1],'output_exponent':ex[2],'margin':ex[2]-ex[0]-ex[1]})
assert all(a['margin']>=0 for a in audit),audit
values=generate_test_value(graph,'cpu',list(loader[0].values()),None)
PFL.Exporter(platform=get_target_platform('esp32s3',quant_type='w8a8')).export(file_path=str(run/'unified.espdl'),graph=graph,values_for_test=values,export_config=True)
size=(run/'unified.espdl').stat().st_size;assert size<150000,size
executor=TorchExecutor(graph=graph,device='cpu');sc=dict(np.load(ART/'scaling.npz'));data={};pred={}
for kind in ('VAL_ID','VAL_NOISE'):
 for rev in ('A','B'):
  d=frozen(kind,rev,2400);data[kind,rev]=d;rows=[]
  for i in range(0,len(d['truth']),128):
   inputs=[torch.from_numpy(d['sers'][i:i+128]/sc['sers_scale'][None,:,None]),torch.from_numpy(normalize(d['scalar'][i:i+128],sc))]
   with torch.no_grad():outputs=executor.forward(inputs)
   named=dict(zip(graph.outputs,outputs));delta=named['delta_log'].numpy();direct=named['direct_log'].numpy();z=np.zeros((len(delta),22),np.float32);z[:,RESIDUAL_INDICES]=delta;z[:,DIRECT_INDICES]=direct;rows.append(z)
  pred[kind,rev]=reconstruct(np.concatenate(rows),d)
selection=choose(data,pred)
(run/'validation_mask.json').write_text(json.dumps({'revisions':selection,'guard':'pooled per-revision MAPE+RangeMAE improves; preserve each baseline-passing distribution; direct heads always used','tests_scored':False},indent=2))
# Independent exporter-library vectors: inputs, output quantization, and float32
# host reconstruction. Rust tests consume these without any Python arithmetic.
def quant(f,name):
 return ppq_tensor_round(torch.as_tensor(f)/(2.**profiles[name]['exponent']),policy=RoundingPolicy.ROUND_HALF_UP).clamp(-128,127).numpy().astype('int8')
from immunotrace import generate_batch
raw_vectors={r:generate_batch(128,SEEDS['CALIBRATION']+ord(r),cfg(r,False)) for r in ('A','B')}
vectors=[]
for i in (0,1,2,3,1024,1025,1026,1027):
 revision='A' if i<1024 else 'B';raw_i=i%1024
 row={'raw_revision':revision,'raw':{k:raw_vectors[revision][k][raw_i].tolist() for k in ('zone1_ec','stage1_abs','stage1_fluor','stage2_sers_raw','chamber_temp_c','detector_noise_sigma_au')}}
 for name in ('sers','scalars'):
  f=cal[name][i].copy();q=quant(f,name)
  if name=='sers':q=q.transpose(1,0)
  row[name]=f.reshape(-1).tolist();row[name+'_expected']=q.reshape(-1).astype(int).tolist()
 with torch.no_grad():actual=executor.forward(list(loader[i].values()))
 named=dict(zip(graph.outputs,actual));delta=quant(named['delta_log'].numpy(),'delta_log').ravel();direct=quant(named['direct_log'].numpy(),'direct_log').ravel()
 row.update(baseline_log=canonical_baseline(cal['baseline_log'][i:i+1])[0].tolist(),delta_expected=delta.astype(int).tolist(),direct_expected=direct.astype(int).tolist())
 row['revisions']={}
 for rev in ('A','B'):
  policy=selection[rev];log=canonical_baseline(cal['baseline_log'][i:i+1])[0]
  log[DIRECT_INDICES]=direct.astype(np.float32)*np.float32(2.**profiles['direct_log']['exponent'])
  for j,a in enumerate(RESIDUAL_INDICES):
   if policy['enabled'][a]:log[a]=np.float32(log[a]+np.float32(delta[j])*np.float32(2.**profiles['delta_log']['exponent']))
  row['revisions'][rev]={'expected_log_bits':log.view(np.uint32).tolist()}
 vectors.append(row)
(run/'vectors.json').write_text(json.dumps({'exponents':[profiles[k]['exponent'] for k in ('sers','scalars')],'output_exponents':[profiles[k]['exponent'] for k in ('delta_log','direct_log')],'policies':selection,'rows':vectors}))
config={'seed':seed,'python_hash_seed':seed,'configuration_id_seed':seed,'profiles':profiles,'operator_exponent_audit':audit,'coarsening_repairs':[],'residual_scale_contract':'-8, fixed in QAT before calibration; no accumulator repairs','bytes':size,'sha256':hashlib.sha256((run/'unified.espdl').read_bytes()).hexdigest(),'calibration_scalar_min':float(cal['scalars'].min()),'calibration_scalar_max':float(cal['scalars'].max()),'tests_scored':False}
(run/'quantization_config.json').write_text(json.dumps(config,indent=2));print(config,flush=True)
(run/'exponents.h').write_text('#pragma once\n#include <stdint.h>\nstatic const int32_t imt014_input_exponents[2] = {'+','.join(str(profiles[k]['exponent']) for k in ('sers','scalars'))+'};\nstatic const int32_t imt014_output_exponents[2] = {'+','.join(str(profiles[k]['exponent']) for k in ('delta_log','direct_log'))+'};\n')
(run/'gate.h').write_text('#pragma once\n#include <stdint.h>\n'+''.join('static const uint32_t imt014_'+name+'_rev_'+r.lower()+' = '+str(selection[r][key])+'u;\n' for r in ('A','B') for name,key in [('mask','mask'),('calibrated_valid','calibrated_valid_mask')]))
binary=(run/'unified.espdl').read_bytes();(run/'unified_model.h').write_text('#pragma once\n#include <stdint.h>\n#if defined(__cplusplus)\nalignas(16)\n#else\n_Alignas(16)\n#endif\nstatic const uint8_t imt014_model[] = {'+','.join(map(str,binary))+'};\n')
