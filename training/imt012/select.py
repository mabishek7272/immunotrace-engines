import json
import numpy as np
import torch
from .protocol import ART,OUT,IDX,WIDTH,frozen,normalize
from .model import Unified

def predict(model,d,sc):
 result=[]
 with torch.no_grad():
  for i in range(0,len(d['truth']),128):
   z=model(torch.from_numpy(d['sers'][i:i+128]/sc['sers_scale'][None,:,None]),torch.from_numpy(normalize(d['scalar'][i:i+128],sc)),torch.from_numpy(d['base'][i:i+128])).numpy()
   result.append(np.expm1(np.clip(z,0,15))*WIDTH[IDX])
 return np.concatenate(result)

def losses(y,p):
 return np.array([np.mean(np.abs(p-y)/np.maximum(np.abs(y),1e-12)),np.mean(np.abs(p-y)),np.mean((p-y)**2)])

def main():
 torch.set_num_threads(4);model=Unified();ck=torch.load(ART/'best.pt',map_location='cpu',weights_only=False);model.load_state_dict(ck['model']);model.eval();sc=dict(np.load(ART/'scaling.npz'))
 data=[frozen(k,r,2400) for k in ('VAL_ID','VAL_NOISE') for r in ('A','B')];pred=[predict(model,d,sc) for d in data];gate=np.zeros(21,np.float32);audit=[]
 for a in range(21):
  candidates=[]
  for g in (0.,.25,.5,.75,1.):
   improves=True;cost=0.
   for d,p in zip(data,pred):
    valid=d['valid'][:,a];y=d['truth'][valid,a];base=d['baseline'][valid,a];mixed=base if g==0 else np.expm1((1-g)*d['base'][valid,a]+g*np.log1p(p[valid,a]/WIDTH[IDX[a]]))*WIDTH[IDX[a]]
    old=losses(y,base);new=losses(y,mixed)
    improves &= bool(np.all(new<=old+1e-12));cost+=float(new[0]+new[1]/WIDTH[IDX[a]])
   if improves:candidates.append((cost,g))
  gate[a]=min(candidates)[1] if candidates else 0
  audit.append({'analyte_index':int(IDX[a]),'gate':float(gate[a]),'guard':'MAPE, MAE and MSE no worse than baseline on each revision and both validations'})
 # One frozen per-analyte selection vector inside one residual model.
 model.selection.copy_(torch.from_numpy(gate));torch.save({'model':model.state_dict(),'step':ck['step']},ART/'selected.pt')
 np.save(ART/'validation_gate.npy',gate);(OUT/'selection.json').write_text(json.dumps(audit,indent=2))
 # Validation check after exact graph folding; zero gates use exact external baseline.
 checks=[]
 for d in data:
  p=predict(model,d,sc)
  for a,g in enumerate(gate):
   if g==0:p[:,a]=d['baseline'][:,a]
   valid=d['valid'][:,a];assert np.all(losses(d['truth'][valid,a],p[valid,a])<=losses(d['truth'][valid,a],d['baseline'][valid,a])+1e-5)
  checks.append(True)
 (OUT/'validation_guard.json').write_text(json.dumps({'all_four_validation_guards_pass':all(checks),'test_sets_opened':False,'zero_gate_policy':'exact Rust baseline outside quantized graph'},indent=2))
if __name__=='__main__':main()
