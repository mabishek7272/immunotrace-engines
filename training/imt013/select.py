import json
import numpy as np
import torch
from .protocol import ART,OUT,IDX,WIDTH,frozen,normalize
from .model import Unified

def losses(y,p):
 return np.array([np.mean(np.abs(p-y)/np.maximum(np.abs(y),1e-12)),np.mean(np.abs(p-y)),np.mean((p-y)**2)])

def reconstruct(z,d):
 logs=z.astype(np.float32).copy();logs[:,IDX]=d['base']+logs[:,IDX]
 return np.expm1(np.clip(logs,0,15))*WIDTH

def predictions(model,d,sc):
 with torch.no_grad():
  return np.concatenate([model(torch.from_numpy(d['sers'][i:i+128]/sc['sers_scale'][None,:,None]),torch.from_numpy(normalize(d['scalar'][i:i+128],sc))).numpy() for i in range(0,len(d['truth']),128)])

def choose(data,preds):
 """Revision-isolated validation only. No training or TEST reads here."""
 result={}
 for rev in ('A','B'):
  enabled=np.zeros(22,dtype=np.uint8);enabled[6]=1;quality=np.ones(22,dtype=bool)
  for j,a in enumerate(IDX):
   accept=True
   for kind in ('VAL_ID','VAL_NOISE'):
    d=data[kind,rev];v=d['valid'][:,j];y=d['truth'][v,a]
    accept &= bool(np.all(losses(y,preds[kind,rev][v,a])<=losses(y,d['baseline'][v,j])+1e-12))
   enabled[a]=accept
  groups={}
  for kind in ('VAL_ID','VAL_NOISE'):
   d=data[kind,rev];p=preds[kind,rev].copy()
   for j,a in enumerate(IDX):
    if not enabled[a]:p[:,a]=d['baseline'][:,j]
   metrics=[]
   for a in range(22):
    v=np.ones(len(p),bool) if a==6 else d['valid'][:,int(np.where(IDX==a)[0][0])]
    y=d['truth'][v,a];m=losses(y,p[v,a]);passed=bool(m[0]<.05 and m[1]/WIDTH[a]<.05);quality[a]&=passed
    metrics.append({'index':a,'MAPE_pct':float(m[0]*100),'range_MAE_pct':float(m[1]/WIDTH[a]*100),'R2':float(1-m[2]/np.var(y)),'joint_pass':passed,'count':len(y)})
   groups[kind]={'joint_passes_22':sum(m['joint_pass'] for m in metrics),'joint_passes_supported_21':sum(m['joint_pass'] for m in metrics if m['index']!=6),'metrics':metrics}
  result[rev]={'enabled':enabled.tolist(),'mask':sum(int(x)<<i for i,x in enumerate(enabled)),'calibrated_valid_mask':sum(int(x)<<i for i,x in enumerate(quality)),'validation':groups,'tac_note':'direct prior-based trend estimate; no independent sensor sensitivity in TRD v1.0'}
 return result

def main():
 torch.set_num_threads(4);m=Unified();ck=torch.load(ART/'best.pt',map_location='cpu',weights_only=False);m.load_state_dict(ck['model']);m.eval();sc=dict(np.load(ART/'scaling.npz'))
 data={(k,r):frozen(k,r,2400) for k in ('VAL_ID','VAL_NOISE') for r in ('A','B')}
 pred={key:reconstruct(predictions(m,d,sc),d) for key,d in data.items()}
 result=choose(data,pred);(OUT/'fp32_selection.json').write_text(json.dumps({'revisions':result,'tests_scored':False,'guard':'MAPE, MAE, MSE on both validation groups independently per revision'},indent=2))
 torch.save(ck,ART/'selected.pt')
if __name__=='__main__':main()
