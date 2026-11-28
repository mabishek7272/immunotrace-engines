import json,hashlib
import numpy as np
import torch,onnx,onnxruntime as ort
from .protocol import ART,OUT,ROOT,DISCRETE,WIDTH,IDX,normalize,frozen
from .model import Unified

def main():
 torch.set_num_threads(4);m=Unified();m.load_state_dict(torch.load(ART/'selected.pt',map_location='cpu',weights_only=False)['model']);m.eval();sc=dict(np.load(ART/'scaling.npz'));d=frozen('VAL_ID','A',2400)
 x=d['sers'][:1000]/sc['sers_scale'][None,:,None];s=normalize(d['scalar'][:1000],sc);b=d['base'][:1000]
 (OUT/'normalization.json').write_text(json.dumps({'binary_indices':DISCRETE.tolist(),'width':WIDTH[IDX].tolist(),'clamp':[-10,10]}))
 path=OUT/'unified.onnx';torch.onnx.export(m,(torch.from_numpy(x[:1]),torch.from_numpy(s[:1]),torch.from_numpy(b[:1])),path,input_names=['sers','scalars','baseline_log'],output_names=['concentration_log'],opset_version=18,dynamo=False)
 session=ort.InferenceSession(str(path));error=0
 with torch.no_grad():
  for i in range(1000):
   args=[torch.from_numpy(v[i:i+1]) for v in (x,s,b)];expected=m(*args).numpy();actual=session.run(None,dict(zip(('sers','scalars','baseline_log'),[a.numpy() for a in args])))[0];error=max(error,float(np.max(np.abs(expected-actual))))
 assert error<1e-4,error
 (OUT/'onnx_parity.json').write_text(json.dumps({'validation_samples':1000,'max_abs_error':error,'parameters':sum(p.numel() for p in m.parameters()),'test_scoring':False},indent=2))
 source='#![allow(clippy::excessive_precision)]\n'
 for key,name in [('mean','MEAN'),('std','STD'),('sers_scale','SERS_STD')]:source+=f'pub const {name}:[f32;{len(sc[key])}]=['+','.join(repr(float(x))+'f32' for x in sc[key])+'];\n'
 (ROOT/'crates/immunotrace-features012/src/scaling.rs').write_text(source)
if __name__=='__main__':main()
