import json,csv,time,random
import numpy as np
import torch
from torch.nn import functional as F
from .protocol import ART,SEEDS,WIDTH,IDX,batch,frozen,normalize,cfg
from .model import Unified
from immunotrace import generate_batch,preprocess
from immunotrace.experiment import pack
from immunotrace.physics import RustPhysics

def run(steps=5000):
 torch.manual_seed(20261125);np.random.seed(20261125);random.seed(20261125);torch.use_deterministic_algorithms(True);torch.set_num_threads(4)
 device='mps' if torch.backends.mps.is_available() else 'cpu';model=Unified().to(device)
 sc=dict(np.load(ART/'scaling.npz'));vals=[frozen(k,r,2400) for k in ('VAL_ID','VAL_NOISE') for r in ('A','B')]
 def t(a):return torch.tensor(a,dtype=torch.float32,device=device)
 width=t(WIDTH[IDX]);ss=t(sc['sers_scale'])[None,:,None]
 def score():
  model.eval();total=0.;n=0
  with torch.no_grad():
   for d in vals:
    for i in range(0,len(d['truth']),128):
     sl=slice(i,i+128);z=model(t(d['sers'][sl])/ss,t(normalize(d['scalar'][sl],sc)),t(d['base'][sl]));total+=F.huber_loss(z,torch.log1p(t(d['truth'][sl])/width),reduction='sum').item();n+=z.numel()
  model.train();return total/n
 opt=torch.optim.AdamW(model.parameters(),lr=3e-4,weight_decay=1e-4);best=float('inf');bad=0;begin=time.perf_counter()
 with (ART/'loss.csv').open('w',newline='') as f:
  writer=csv.writer(f);writer.writerow(['step','supervised','optical','sers','joint_validation','seconds'])
  for step in range(steps):
   rev='AB'[step%2];noise=bool((step//2)%2);seed=SEEDS['TRAIN']+100000+step
   raw=generate_batch(128,seed,cfg(rev,noise));p=preprocess(raw,rev);x,s,b=pack(raw,p,rev)
   z=model(t(x)/ss,t(normalize(s,sc)),t(b));sup=F.huber_loss(z,torch.log1p(t(raw['ground_truth'][:,IDX])/width))
   k=8;c=t(raw['ground_truth'][:k]).clone();c[:,IDX]=torch.expm1(z[:k].clamp(0,15))*width
   response=RustPhysics.apply(c,json.dumps(json.loads(raw['_states'])[:k]),rev)
   observed=np.concatenate([raw['zone1_ec'][:k],raw['stage1_abs'][:k],raw['stage1_fluor'][:k],raw['stage2_sers_raw'][:k].reshape(k,-1)],1)
   e=response-t(observed);optical=F.huber_loss(e[:,4:32]/.01,torch.zeros_like(e[:,4:32]));sers=F.huber_loss(e[:,32:]/.02,torch.zeros_like(e[:,32:]));loss=sup+.1*optical+.1*sers
   opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step();v=''
   if (step+1)%500==0:
    v=score()
    if v<best:best=v;bad=0;torch.save({'model':model.state_dict(),'step':step+1,'validation':v,'seed':20261125},ART/'best.pt')
    else:bad+=1
    print(step+1,v,time.perf_counter()-begin,flush=True)
   writer.writerow([step+1,sup.item(),optical.item(),sers.item(),v,time.perf_counter()-begin]);f.flush()
   if bad>=8:break
 (ART/'run.json').write_text(json.dumps({'seed':20261125,'device':device,'steps':step+1,'budget_steps':steps,'seconds':time.perf_counter()-begin,'noise_mixture':.5,'supervised_batch':128,'physics_batch':8,'validation':'joint VAL_ID/VAL_NOISE, both revs','tests_scored':False},indent=2))
if __name__=='__main__':run()
