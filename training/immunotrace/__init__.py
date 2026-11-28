"""Contiguous Rust-owned NumPy transport; input copies precede GIL release."""
import json
import numpy as np
from . import _native

def list_analytes(): return json.loads(_native.registry())
def reference_ranges(): return np.asarray([a['range_isf'] for a in list_analytes()])
def list_channels(): return json.loads(_native.channel_registry())
def generate_batch(n,seed,config):
    out=_native.generate_batch(n,seed,json.dumps(config))
    out['metadata']={'rev':config.get('rev','B'),'seed':seed,'fixture_calibration':False,'config':config,'phenotype_ids':out['phenotype_id'],'time_minutes':out['time_minutes'],'pair_ids':out['pair_id']}
    return out

def preprocess(raw_batch,rev='B',detector_noise_sigma_au=None):
    raw=dict(raw_batch)
    if detector_noise_sigma_au is not None:
        raw['detector_noise_sigma_au']=np.full(len(raw['zone1_ec']),detector_noise_sigma_au,np.float32)
    return _native.preprocess(raw,rev)
