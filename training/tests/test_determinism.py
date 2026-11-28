import numpy as np
import torch
from immunotrace import generate_batch,preprocess,_native
from immunotrace.experiment import pack
from immunotrace.model import ImmunoTraceSpectralPINN

def test_seeded_optimizer_replay_and_resume(tmp_path):
    torch.use_deterministic_algorithms(True)
    raw=generate_batch(4,9108,{'rev':'B'});p=preprocess(raw,'B');x,s,b=pack(raw,p,'B');sc=_native.feature_scaling()
    args=(torch.from_numpy(x/sc['sers_scale'][None,:,None]),torch.from_numpy((s-sc['mean'])/sc['std']),torch.from_numpy(b))
    def fresh():
        torch.manual_seed(16);m=ImmunoTraceSpectralPINN();o=torch.optim.AdamW(m.parameters(),lr=3e-4);return m,o
    def step(m,o):
        o.zero_grad();m(*args).square().mean().backward();o.step()
    a,oa=fresh();step(a,oa)
    path=tmp_path/'checkpoint.pt';torch.save({'model':a.state_dict(),'opt':oa.state_dict(),'rng':torch.get_rng_state()},path)
    step(a,oa)
    c,oc=fresh();ck=torch.load(path,weights_only=False);c.load_state_dict(ck['model']);oc.load_state_dict(ck['opt']);torch.set_rng_state(ck['rng'].cpu());step(c,oc)
    for k,v in a.state_dict().items():assert torch.equal(v,c.state_dict()[k])
    d,od=fresh();step(d,od);step(d,od)
    for k,v in a.state_dict().items():assert torch.equal(v,d.state_dict()[k])
