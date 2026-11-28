"""Frozen experimental protocol. Test data are never consumed by training."""
from pathlib import Path
import json, hashlib, os
import numpy as np
import torch
from . import generate_batch, preprocess, reference_ranges, list_analytes, _native
ROOT=Path(__file__).resolve().parents[2]
ART=Path(os.environ.get('IMT_RUN_DIR',str(ROOT/'training/artifacts'))); ART.mkdir(parents=True,exist_ok=True)
IDX=np.array([a for a in range(22) if a!=6]); WIDTH=np.diff(reference_ranges(),axis=1).ravel().astype('float32')
SEEDS={name: (i+1)<<48 for i,name in enumerate(('validation','id','noise','interference','calibration','audit','train'))}

def config(rev,kind):
    c={'rev':rev,'noise_scale':1.0}
    if kind=='noise':c.update(noise_scale=[1.5,2.0],gain_drift=[.95,1.05],absorbance_drift=[-.003,.003],sers_baseline_drift=[-.01,.01])
    if kind=='interference':c.update(hemolysis=[.4,3.0],hsa=[300e-6,450e-6],lipemia=[.8,2.],bilirubin=[20e-6,50e-6],curcuminoids_uM=[3.,8.])
    return c

def pack(raw,p,rev):
    n=len(raw['ground_truth']); b=p['baseline_conc'][:,IDX]; valid=p['analyte_valid_mask'][:,IDX]
    log=np.log1p(np.maximum(b,0)/WIDTH[IDX])
    ratios=np.zeros((n,18),np.float32);ratios[:,:15]=p['features'][:,1:30:2];ratios[:,17]=p['features'][:,33]
    mask=np.ones_like(ratios);mask[:,15:17]=0
    qc=np.stack([(p['qc_mask']&(1<<i))!=0 for i in range(3)],1)
    warning=np.stack([(p['warning_flags'][:,0]&(1<<i))!=0 for i in range(6)],1)
    telemetry=np.stack([raw['chamber_temp_c'],np.full(n,.140),np.ones(n),np.full(n,.08),raw['detector_noise_sigma_au']],1)
    scalars=np.concatenate([raw['zone1_ec'],raw['stage1_abs'],raw['stage1_fluor'],telemetry,np.full((n,1),rev=='B'),qc,warning,log,valid,p['diagnostics'],ratios,mask],1).astype('float32')
    assert scalars.shape==(n,135),scalars.shape
    return raw['stage2_sers_raw'],np.nan_to_num(scalars),log

def metrics(y,p,valid):
    rows=[]
    for a in range(22):
        m=valid[:,a]&np.isfinite(p[:,a]);t=y[m,a].astype(float);v=p[m,a].astype(float);err=v-t
        denom=np.sum((t-t.mean())**2) if len(t) else 0
        nonzero=t!=0
        rows.append(dict(analyte=list_analytes()[a]['name'],valid_count=int(m.sum()),unavailable_count=int(len(y)-m.sum()),zero_truth_mape_excluded_count=int((~nonzero).sum()),r2=float(1-np.sum(err**2)/denom) if denom>0 else None,mape=float(np.mean(np.abs(err[nonzero]/t[nonzero]))*100) if nonzero.any() else None,mae_range_pct=float(np.mean(np.abs(err))/WIDTH[a]*100) if len(t) else None))
    return rows

def frozen(kind,rev,n):
    dest=ART/f'{kind}_{rev}.npz'
    if dest.exists():return dict(np.load(dest))
    arrays={}; collected={}
    # Chunking keeps memory bounded. Each chunk has its own disjoint pair-seed namespace.
    for offset in range(0,n,128):
        size=min(128,n-offset); seed=SEEDS[kind]+offset*100+ord(rev)
        raw=generate_batch(size,seed,config(rev,kind));p=preprocess(raw,rev)
        x,s,b=pack(raw,p,rev)
        chunk={'sers':x,'scalar':s,'base_log':b,'truth':raw['ground_truth'],'baseline':p['baseline_conc'],'valid':p['analyte_valid_mask'],'qc':p['qc_mask']}
        for k,v in chunk.items():collected.setdefault(k,[]).append(v)
    arrays={k:np.concatenate(v) for k,v in collected.items()}
    np.savez(dest,**arrays)
    return arrays

def audit_baselines():
    manifest={'seeds':SEEDS,'split_unit':'subject_pair','fixture_calibration':False,'counts':{'validation':2400,'id':12000,'noise':12000,'interference':12000},'definitions':{r:{k:config(r,k) for k in ('validation','id','noise','interference')} for r in ('A','B')}}
    (ART/'splits.json').write_text(json.dumps(manifest,indent=2))
    rows=[]
    for rev in ('A','B'):
        for kind in ('validation','id','noise','interference'):
            d=frozen(kind,rev,2400 if kind=='validation' else 12000)
            for subset in ('full','qc'):
                mask=np.ones(len(d['truth']),bool) if subset=='full' else d['qc']==7
                for m in metrics(d['truth'][mask],d['baseline'][mask],d['valid'][mask]):rows.append(dict(rev=rev,dataset=kind,subset=subset,**m))
            print('frozen',rev,kind,flush=True)
    (ART/'baseline.json').write_text(json.dumps(rows,indent=2))

if __name__=='__main__':audit_baselines()
