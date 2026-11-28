import json
import numpy as np
import torch,onnx,onnxruntime as ort
from .protocol import ART,OUT,ROOT,DISCRETE,WIDTH,MASTER_SEED,normalize,frozen
from .model import Unified,ExportModel

def main():
 torch.manual_seed(MASTER_SEED);torch.set_num_threads(4);m=Unified();m.load_state_dict(torch.load(ART/'selected.pt',map_location='cpu',weights_only=False)['model']);m.eval();wrapper=ExportModel(m).eval()
 parameters=sum(p.numel() for p in m.parameters());assert parameters<=125000,parameters
 sc=dict(np.load(ART/'scaling.npz'));d=frozen('VAL_ID','A',2400);x=d['sers'][:1000]/sc['sers_scale'][None,:,None];s=normalize(d['scalar'][:1000],sc)
 (OUT/'normalization.json').write_text(json.dumps({'binary_indices':DISCRETE.tolist(),'width':WIDTH.tolist(),'clamp':[-10,10],'seed':MASTER_SEED,'output_contract':{'delta_log':'18 residuals in RESIDUAL_INDICES order; bounded by .5*tanh; external float32 baseline addition','direct_log':'four direct normalized log concentrations in DIRECT_INDICES order [5,6,8,9]; independent INT8 scale'},'direct_indices':[5,6,8,9],'residual_indices':[0,1,2,3,4,7,10,11,12,13,14,15,16,17,18,19,20,21],'inputs':['sers','scalars'],'baseline_log':'unquantized external canonical float32[22], TAC slot zero'}))
 path=OUT/'unified.onnx';torch.onnx.export(wrapper,(torch.from_numpy(x[:1]),torch.from_numpy(s[:1])),path,input_names=['sers','scalars'],output_names=['delta_log','direct_log'],opset_version=18,dynamo=False)
 session=ort.InferenceSession(str(path));error=0
 with torch.no_grad():
  for i in range(1000):
   args=[torch.from_numpy(v[i:i+1]) for v in (x,s)];expected=wrapper(*args);actual=session.run(None,dict(zip(('sers','scalars'),[a.numpy() for a in args])))
   error=max(error,max(float(np.max(np.abs(a.numpy()-b))) for a,b in zip(expected,actual)))
 assert error<1e-4,error
 (OUT/'onnx_parity.json').write_text(json.dumps({'validation_samples':1000,'max_abs_error':error,'parameters':parameters,'test_scoring':False,'outputs':'two INT8 scale domains reconstruct canonical float32[22]'},indent=2))
 source='#![allow(clippy::excessive_precision)]\n'
 for key,name in [('mean','MEAN'),('std','STD'),('sers_scale','SERS_STD')]:source+=f'pub const {name}:[f32;{len(sc[key])}]=['+','.join(repr(float(x))+'f32' for x in sc[key])+'];\n'
 (ROOT/'crates/immunotrace-features014/src/scaling.rs').write_text(source)
if __name__=='__main__':main()
