import numpy as np
from immunotrace.experiment import SEEDS,metrics,WIDTH

def test_seed_namespace_isolation():
    namespaces=[v>>48 for v in SEEDS.values()]
    assert len(set(namespaces))==len(namespaces)
    assert 12000*100+100000+20000 < (1<<48)

def test_metrics_availability_and_zero_truth():
    truth=np.zeros((2,22),np.float32);pred=np.zeros_like(truth);valid=np.zeros_like(truth,dtype=bool)
    truth[:,0]=[1,3];pred[:,0]=[2,4];valid[:,0]=True
    r=metrics(truth,pred,valid)
    assert r[0]['r2']==0
    assert abs(r[0]['mape']-200/3)<1e-6
    assert abs(r[0]['mae_range_pct']-100/WIDTH[0])<1e-4
    assert r[6]['valid_count']==0 and r[6]['r2'] is None
    truth[:,0]=0
    r=metrics(truth,pred,valid)[0]
    assert r['mape'] is None and r['zero_truth_mape_excluded_count']==2
