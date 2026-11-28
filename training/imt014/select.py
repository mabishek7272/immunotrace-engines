import json
import numpy as np
import torch
from .protocol import ART,OUT,IDX,WIDTH,DIRECT_INDICES,RESIDUAL_INDICES,frozen,normalize
from .model import Unified

def losses(y,p):
 return np.array([np.mean(np.abs(p-y)/np.maximum(np.abs(y),1e-12)),np.mean(np.abs(p-y)),np.mean((p-y)**2)])
def canonical_baseline(b):
 result=np.zeros((len(b),22),np.float32);result[:,IDX]=b;return result

def reconstruct(z,d):
 logs=z.astype(np.float32).copy();base=canonical_baseline(d['base'])
 logs[:,RESIDUAL_INDICES]=base[:,RESIDUAL_INDICES]+logs[:,RESIDUAL_INDICES]
 return np.expm1(np.clip(logs,0,15))*WIDTH

def predictions(model,d,sc):
 with torch.no_grad():
  return np.concatenate([model(torch.from_numpy(d['sers'][i:i+128]/sc['sers_scale'][None,:,None]),torch.from_numpy(normalize(d['scalar'][i:i+128],sc))).numpy() for i in range(0,len(d['truth']),128)])

def choose(data,preds):
 """Pooled ID+NOISE relative/range error; preserve each baseline-passing gate."""
 result={}
 for rev in ('A','B'):
  enabled=np.zeros(22,dtype=np.uint8);enabled[DIRECT_INDICES]=1;quality=np.ones(22,dtype=bool);audit=[]
  for a in RESIDUAL_INDICES:
   j=int(np.where(IDX==a)[0][0]);ys=[];bs=[];ps=[];preserves=True
   for kind in ('VAL_ID','VAL_NOISE'):
    d=data[kind,rev];v=d['valid'][:,j];y=d['truth'][v,a];base=d['baseline'][v,j];pred=preds[kind,rev][v,a]
    before=losses(y,base);after=losses(y,pred)
    old_pass=bool(before[0]<.05 and before[1]/WIDTH[a]<.05)
    new_pass=bool(after[0]<.05 and after[1]/WIDTH[a]<.05)
    preserves &= not old_pass or new_pass
    ys.append(y);bs.append(base);ps.append(pred)
   y=np.concatenate(ys);old=losses(y,np.concatenate(bs));new=losses(y,np.concatenate(ps))
   old_cost=float(old[0]+old[1]/WIDTH[a]);new_cost=float(new[0]+new[1]/WIDTH[a])
   enabled[a]=new_cost<old_cost and preserves
   audit.append({'index':int(a),'combined_baseline_MAPE_plus_range_MAE':old_cost,'combined_neural_MAPE_plus_range_MAE':new_cost,'preserves_baseline_passing_groups':bool(preserves),'enabled':bool(enabled[a])})
  groups={}
  for kind in ('VAL_ID','VAL_NOISE'):
   d=data[kind,rev];p=preds[kind,rev].copy();fallback=np.expm1(np.clip(canonical_baseline(d['base']),0,15))*WIDTH
   for a in RESIDUAL_INDICES:
    if not enabled[a]:p[:,a]=fallback[:,a]
   metrics=[]
   for a in range(22):
    v=np.ones(len(p),bool) if a==6 else d['valid'][:,int(np.where(IDX==a)[0][0])]
    y=d['truth'][v,a];m=losses(y,p[v,a]);passed=bool(m[0]<.05 and m[1]/WIDTH[a]<.05);quality[a]&=passed
    metrics.append({'index':a,'MAPE_pct':float(m[0]*100),'range_MAE_pct':float(m[1]/WIDTH[a]*100),'R2':float(1-m[2]/np.var(y)),'joint_pass':passed,'count':len(y)})
   groups[kind]={'joint_passes_22':sum(m['joint_pass'] for m in metrics),'joint_passes_supported_21':sum(m['joint_pass'] for m in metrics if m['index']!=6),'metrics':metrics}
  result[rev]={'enabled':enabled.tolist(),'mask':sum(int(enabled[a])<<int(a) for a in RESIDUAL_INDICES),'calibrated_valid_mask':sum(int(x)<<i for i,x in enumerate(quality)),'validation':groups,'selection_audit':audit,'direct_always':DIRECT_INDICES.tolist(),'residual_indices':RESIDUAL_INDICES.tolist(),'note':'four direct heads always used; enablement is distinct from calibrated quality'}
 return result

def main():
 torch.set_num_threads(4);m=Unified();ck=torch.load(ART/'best.pt',map_location='cpu',weights_only=False);m.load_state_dict(ck['model']);m.eval();sc=dict(np.load(ART/'scaling.npz'))
 data={(k,r):frozen(k,r,2400) for k in ('VAL_ID','VAL_NOISE') for r in ('A','B')}
 pred={key:reconstruct(predictions(m,d,sc),d) for key,d in data.items()}
 result=choose(data,pred);(OUT/'fp32_selection.json').write_text(json.dumps({'revisions':result,'tests_scored':False,'guard':'strictly improved combined MAPE+RangeMAE; preserve baseline-passing joint gates separately per distribution/revision'},indent=2))
 torch.save(ck,ART/'selected.pt')
if __name__=='__main__':main()
