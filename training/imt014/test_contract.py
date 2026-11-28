import numpy as np
import pytest
import torch
from .protocol import ART,SEEDS,MASTER_SEED,DIRECT_INDICES,RESIDUAL_INDICES,WIDTH,IDX,DISCRETE,normalize,frozen
from .model import Unified,ExportModel
from .qat import fake

def test_seed_and_scalar_contract():
 assert MASTER_SEED==20261128 and len(set(SEEDS.values()))==6
 assert min(SEEDS.values())>=(28<<48)
 assert DISCRETE.tolist()==list(range(37,47))+list(range(68,89))+list(range(117,135))
 sc=dict(np.load(ART/'scaling.npz'));s=np.zeros((2,135),np.float32);s[:,DISCRETE]=1;s[1,79]=0;s[:,0]=1e30
 n=normalize(s,sc);assert n[0,79]==1 and n[1,79]==0 and np.all(n[:,0]==10)
 cal=dict(np.load(ART/'calibration.npz'));assert cal['scalars'].min()>=-10 and cal['scalars'].max()<=10

def test_test_sets_sealed():
 with pytest.raises(PermissionError):frozen('TEST_ID','A',12000)
 with pytest.raises(PermissionError):frozen('TEST_NOISE','B',12000)

def test_output_layout_bounds_and_parameter_budget():
 torch.manual_seed(MASTER_SEED);m=Unified().eval();assert sum(p.numel() for p in m.parameters())<=125000
 x=torch.zeros(1,18,256);s=torch.zeros(1,135)
 with torch.no_grad():
  m.head[-1].bias.copy_(torch.linspace(-100,100,18));y=m(x,s);delta,direct=ExportModel(m)(x,s)
 assert y.shape==(1,22) and delta.shape==(1,18) and direct.shape==(1,4)
 assert torch.all(delta>=-.5) and torch.all(delta<=.5)
 assert torch.equal(y[:,DIRECT_INDICES],direct)
 assert torch.equal(y[:,RESIDUAL_INDICES],delta)

def test_fake_quant_half_up_and_ste():
 x=torch.tensor([-.5,-1.5,-2.5],requires_grad=True);y=fake(x,0)
 assert y.tolist()==[0.,-1.,-2.];y.sum().backward();assert x.grad.tolist()==[1.,1.,1.]

def test_qat_weight_activation_ste_and_removal():
 from .qat import QAT
 torch.manual_seed(MASTER_SEED);m=Unified();before=sum(p.numel() for p in m.parameters());q=QAT(m);q.install()
 x=torch.ones(2,18,256);s=torch.ones(2,135)
 with torch.no_grad():m(x,s)
 q.freeze();assert q.exponents['delta_log']==-8
 assert 'spectral.0' in q.exponents and 'scalar.0' in q.exponents and 'direct' in q.exponents
 y=m(x,s);y.sum().backward()
 assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in m.parameters())
 q.remove();assert m.qat is None and sum(p.numel() for p in m.parameters())==before

def test_combined_selection_and_baseline_pass_safeguard():
 from .select import choose
 truth=np.linspace(.8,1.2,4,dtype=np.float32)[:,None]*WIDTH[None,:];data={};pred={}
 for kind in ('VAL_ID','VAL_NOISE'):
  for rev in ('A','B'):
   base=truth[:,IDX]*1.2;base[:,0]=truth[:,0]*(1.03 if kind=='VAL_ID' else 1.2)
   d={'truth':truth,'baseline':base,'valid':np.ones((4,21),bool),'base':np.log1p(base/WIDTH[IDX])};data[kind,rev]=d
   p=truth.copy();p[:,IDX]=base
   p[:,0]=truth[:,0]*(1.08 if kind=='VAL_ID' else 1.01)
   p[:,1]=truth[:,1]*(1.25 if kind=='VAL_ID' else 1.05);pred[kind,rev]=p
 result=choose(data,pred)
 for r in result.values():
  assert not r['enabled'][0] # improved combined error cannot break ID baseline pass
  assert r['enabled'][1] # combined improvement allowed despite one failing group worsening
  assert all(r['enabled'][i] for i in DIRECT_INDICES)
  assert all(not r['mask']&(1<<int(i)) for i in DIRECT_INDICES)
  assert r['selection_audit'][0]['combined_neural_MAPE_plus_range_MAE']<r['selection_audit'][0]['combined_baseline_MAPE_plus_range_MAE']
