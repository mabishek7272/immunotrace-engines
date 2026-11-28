import json,csv,time,random
import numpy as np
import torch
from torch.nn import functional as F
from .protocol import ART,SEEDS,WIDTH,IDX,MASTER_SEED,DIRECT_INDICES,RESIDUAL_INDICES,frozen,normalize,cfg
from .model import Unified
from .qat import QAT
from immunotrace import generate_batch,preprocess
from immunotrace.experiment import pack
from immunotrace.physics import RustPhysics

def run():
 torch.manual_seed(MASTER_SEED);np.random.seed(MASTER_SEED);random.seed(MASTER_SEED);torch.use_deterministic_algorithms(True);torch.set_num_threads(4)
 device='mps' if torch.backends.mps.is_available() else 'cpu';model=Unified().to(device)
 sc=dict(np.load(ART/'scaling.npz'));vals=[frozen(k,r,2400) for k in ('VAL_ID','VAL_NOISE') for r in ('A','B')]
 def t(a):return torch.as_tensor(a,dtype=torch.float32,device=device)
 width=t(WIDTH);ss=t(sc['sers_scale'])[None,:,None]
 def reconstruct(z,b):
  # Float32 addition in training and adapter; TAC has no baseline.
  full=torch.cat([b[:,:6],torch.zeros_like(b[:,:1]),b[:,6:]],1)
  full[:,DIRECT_INDICES]=0
  return torch.expm1((z+full).clamp(0,15))*width
 def supervised(pred,y,z):
  rel=(pred[:,RESIDUAL_INDICES]-y[:,RESIDUAL_INDICES])/y[:,RESIDUAL_INDICES].abs().clamp_min(1e-12)
  ranged=(pred[:,RESIDUAL_INDICES]-y[:,RESIDUAL_INDICES])/width[RESIDUAL_INDICES]
  direct=F.smooth_l1_loss(z[:,DIRECT_INDICES],torch.log1p(y[:,DIRECT_INDICES]/width[DIRECT_INDICES]))
  return .5*F.smooth_l1_loss(rel,torch.zeros_like(rel))+.5*F.smooth_l1_loss(ranged,torch.zeros_like(ranged))+direct
 def score():
  model.eval();total=0.;n=0
  with torch.no_grad():
   for d in vals:
    for i in range(0,len(d['truth']),128):
     sl=slice(i,i+128);b=t(d['base'][sl]);z=model(t(d['sers'][sl])/ss,t(normalize(d['scalar'][sl],sc)));pred=reconstruct(z,b)
     total+=supervised(pred,t(d['truth'][sl]),z).item()*len(b);n+=len(b)
  model.train();return total/n
 begin=time.perf_counter();history=[];qat=None
 with (ART/'loss.csv').open('w',newline='') as f:
  writer=csv.writer(f);writer.writerow(['step','phase','supervised','optical','sers','joint_validation','seconds'])
  for phase,steps,lr in [('fp32',5000,3e-4),('qat',1000,3e-5)]:
   if phase=='qat':
    # Fixed budget: continue exactly from step 5000, not a retry/search.
    qat=QAT(model);qat.install();cal=dict(np.load(ART/'calibration.npz'));model.eval()
    with torch.no_grad():
     for i in range(0,2048,128):model(t(cal['sers'][i:i+128]),t(cal['scalars'][i:i+128]))
    qat.freeze();model.train()
    (ART/'qat_config.json').write_text(json.dumps({'seed':MASTER_SEED,'rounding':'ROUND_HALF_UP','bits':8,'symmetric':True,'power_of_two':True,'activation_exponents':qat.exponents,'observer_rows':2048,'observer_split':'CALIBRATION from TRAIN distribution','weights':'fixed TRAIN-time per-tensor exponents; STE weights and activations','export':'ESP-PPQ recalibrates fused graph tensors'},indent=2))
   opt=torch.optim.AdamW(model.parameters(),lr=lr,weight_decay=1e-4)
   for local in range(steps):
    step=local+(0 if phase=='fp32' else 5000);rev='AB'[step%2];noise=bool((step//2)%2);seed=SEEDS['TRAIN']+100000+step
    raw=generate_batch(128,seed,cfg(rev,noise));p=preprocess(raw,rev);x,s,b=pack(raw,p,rev)
    z=model(t(x)/ss,t(normalize(s,sc)));pred=reconstruct(z,t(b));sup=supervised(pred,t(raw['ground_truth']),z)
    k=8;response=RustPhysics.apply(pred[:k],json.dumps(json.loads(raw['_states'])[:k]),rev)
    observed=np.concatenate([raw['zone1_ec'][:k],raw['stage1_abs'][:k],raw['stage1_fluor'][:k],raw['stage2_sers_raw'][:k].reshape(k,-1)],1)
    e=response-t(observed);optical=F.huber_loss(e[:,4:32]/.01,torch.zeros_like(e[:,4:32]));sers=F.huber_loss(e[:,32:]/.02,torch.zeros_like(e[:,32:]));loss=sup+.1*optical+.1*sers
    opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step();v=''
    if (step+1)%500==0:
     v=score();history.append({'step':step+1,'phase':phase,'validation':v});print(step+1,phase,v,time.perf_counter()-begin,flush=True)
    writer.writerow([step+1,phase,sup.item(),optical.item(),sers.item(),v,time.perf_counter()-begin]);f.flush()
   if phase=='fp32':torch.save({'model':model.state_dict(),'step':5000,'seed':MASTER_SEED},ART/'fp32.pt')
  qat.remove();torch.save({'model':model.state_dict(),'step':6000,'seed':MASTER_SEED},ART/'best.pt')
 (ART/'run.json').write_text(json.dumps({'seed':MASTER_SEED,'device':device,'fp32_steps':5000,'qat_steps':1000,'seconds':time.perf_counter()-begin,'noise_mixture':.5,'supervised_batch':128,'physics_batch':8,'loss_weights':[1,.1,.1],'checkpoint':'fixed final QAT step 6000; no early stop or retries','validation':history,'tests_scored':False},indent=2))
if __name__=='__main__':run()
