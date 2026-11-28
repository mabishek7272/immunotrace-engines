import json
from pathlib import Path
import numpy as np
import torch
from immunotrace import preprocess,generate_batch,_native
from immunotrace.physics import RustPhysics

def test_golden_direct_rust():
    rows=json.loads((Path(__file__).parent/'fixtures/golden.json').read_text())
    for r in rows:
        raw={k:np.asarray([r[k]],np.float32) for k in ('zone1_ec','stage1_abs','stage1_fluor','stage2_sers_raw','chamber_temp_c')}
        raw['detector_noise_sigma_au']=np.asarray([.0015],np.float32)
        p=preprocess(raw,r['rev'])
        np.testing.assert_array_equal(p['baseline_conc'][0],np.asarray(r['expected'],np.float32))
        assert p['qc_mask'][0]==r['qc']
        assert sum(int(x)<<a for a,x in enumerate(p['analyte_valid_mask'][0]))==r['valid']

def test_autograd_and_tac():
    raw=generate_batch(2,78,{'rev':'B','noise_scale':0})
    c=torch.tensor(raw['ground_truth'],requires_grad=True)
    y=RustPhysics.apply(c,raw['_states'],'B')
    y.sum().backward()
    assert torch.isfinite(c.grad).all()
    assert (c.grad[:,6]==0).all()
    plus=raw['ground_truth'].copy();minus=plus.copy();plus[:,0]+=.01;minus[:,0]-=.01
    dy=(_native.responses(raw['_states'],plus,'B',True)-_native.responses(raw['_states'],minus,'B',True)).sum(1)/.02
    np.testing.assert_allclose(c.grad[:,0].numpy(),dy,rtol=.02,atol=1e-4)

def test_override_ranges_and_validation():
    import pytest
    x=generate_batch(4,12,{'rev':'B','noise_scale':0,'hemolysis':[.1,.3],'temperature_noise_c':.05,'gain_drift':[.95,1.05]})
    assert x['zone1_ec'].dtype==np.float32
    with pytest.raises(ValueError):generate_batch(4,12,{'rev':'B','hemolysis':[3,1]})
    with pytest.raises(ValueError):generate_batch(4,12,{'unexpected':True})

def test_explicit_detector_sigma_controls_abs_noise():
    a=generate_batch(32,99,{'rev':'B','noise_scale':0,'detector_noise_sigma_au':0})
    b=generate_batch(32,99,{'rev':'B','noise_scale':0,'detector_noise_sigma_au':.003})
    assert np.std(b['stage1_abs']-a['stage1_abs'])>.002
    np.testing.assert_array_equal(a['zone1_ec'],b['zone1_ec'])

def test_c_feature_adapter_parity():
    from immunotrace.experiment import pack,ART
    sc=_native.feature_scaling()
    for rev in ('A','B'):
        raw=generate_batch(8,76,{'rev':rev});p=preprocess(raw,rev);x,s,b=pack(raw,p,rev);native=_native.pack_features(raw,rev)
        np.testing.assert_allclose(native['sers'],x/sc['sers_scale'][None,:,None],rtol=1e-6,atol=1e-6)
        np.testing.assert_allclose(native['scalars'],(s-sc['mean'])/sc['std'],rtol=2e-5,atol=2e-4)
        np.testing.assert_allclose(native['baseline_log'],b,rtol=1e-6,atol=1e-6)
