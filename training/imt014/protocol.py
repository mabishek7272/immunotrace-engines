"""IMT-014: no IMT-010 data/artifact reads except read-only integrity audit."""
from pathlib import Path
import json
import numpy as np
from immunotrace import generate_batch,preprocess,list_analytes,reference_ranges
from immunotrace.experiment import pack
ROOT=Path(__file__).resolve().parents[2];ART=ROOT/'training/imt014/artifacts';ART.mkdir(exist_ok=True)
OUT=ROOT/'export/imt014';OUT.mkdir(exist_ok=True)
MASTER_SEED=20261128
SEEDS={k:((28+i)<<48)+MASTER_SEED for i,k in enumerate(('TRAIN','CALIBRATION','VAL_ID','VAL_NOISE','TEST_ID','TEST_NOISE'))}
IDX=np.array([a for a in range(22) if a!=6]);WIDTH=np.diff(reference_ranges(),axis=1).ravel().astype('float32')
DIRECT_INDICES=np.array([5,6,8,9])
RESIDUAL_INDICES=np.array([0,1,2,3,4,7,10,11,12,13,14,15,16,17,18,19,20,21])
DISCRETE=np.array(list(range(37,47))+list(range(68,89))+list(range(117,135)))

def cfg(rev,noise=False):
 c={'rev':rev,'noise_scale':1.0}
 if noise:c.update(noise_scale=[1.5,2.0],gain_drift=[.95,1.05],absorbance_drift=[-.003,.003],sers_baseline_drift=[-.01,.01])
 return c

def batch(n,seed,rev,noise=False):
 raw=generate_batch(n,seed,cfg(rev,noise));p=preprocess(raw,rev);x,s,b=pack(raw,p,rev)
 return dict(sers=x,scalar=s,base=b,truth=raw['ground_truth'],baseline=p['baseline_conc'][:,IDX],valid=p['analyte_valid_mask'][:,IDX],qc=p['qc_mask'])

def frozen(kind,rev,n):
 path=ART/f'{kind}_{rev}.npz'
 if path.exists():
  if kind.startswith('TEST'):raise PermissionError('IMT-014 TEST is sealed: final scoring not authorized')
  return dict(np.load(path))
 chunks=[batch(min(128,n-i),SEEDS[kind]+i*100+ord(rev),rev,kind.endswith('NOISE')) for i in range(0,n,128)]
 data={k:np.concatenate([d[k] for d in chunks]) for k in chunks[0]};np.savez(path,**data);return data

def normalize(s,sc):
 out=np.clip((s-sc['mean'])/sc['std'],-10.,10.).astype('float32');out[:,DISCRETE]=s[:,DISCRETE]
 assert np.isfinite(out).all() and np.isin(out[:,DISCRETE],[0.,1.]).all()
 return out

def prepare():
 # TRAIN-only 4096-row pool balances revisions and the 50/50 noise envelope.
 chunks=[batch(512,SEEDS['TRAIN']+i,rev,bool(i%2)) for i,rev in enumerate(['A','A','B','B']*2)]
 s=np.concatenate([d['scalar'] for d in chunks]);x=np.concatenate([d['sers'] for d in chunks])
 mean=s.mean(0);std=np.maximum(s.std(0),1e-5);mean[DISCRETE]=0;std[DISCRETE]=1
 np.savez(ART/'scaling.npz',mean=mean,std=std,sers_scale=np.maximum(x.std(axis=(0,2)),1e-5))
 for kind,n in [('VAL_ID',2400),('VAL_NOISE',2400),('TEST_ID',12000),('TEST_NOISE',12000)]:
  for rev in ('A','B'):
   target=ART/f'{kind}_{rev}.npz'
   if kind.startswith('TEST') and target.exists():continue
   frozen(kind,rev,n)
   if kind.startswith('TEST'):target.chmod(0o444)
 # Tests are generated/frozen, but never loaded by training, selection or export.
 cal=[batch(128,SEEDS['CALIBRATION']+i*100+ord(rev),rev,bool(i%2)) for rev in ('A','B') for i in range(8)]
 d={k:np.concatenate([r[k] for r in cal]) for k in cal[0]};sc=dict(np.load(ART/'scaling.npz'))
 scalar=normalize(d['scalar'],sc);assert scalar.min()>=-10 and scalar.max()<=10
 np.savez(ART/'calibration.npz',sers=d['sers']/sc['sers_scale'][None,:,None],scalars=scalar,baseline_log=d['base'])
 (ART/'splits.json').write_text(json.dumps({'seeds':SEEDS,'unit':'seed namespace + chunk + subject pair','training_noise_mixture':.5,'test_scoring':'FORBIDDEN at steps 1-5','fixture_calibration':False,'master_seed':MASTER_SEED},indent=2))
 names=[a['name'] for a in list_analytes() if a['index']!=6]
 schema={37:'revision A=0 B=1',**{38+i:'QC '+v for i,v in enumerate(['bubble','hemolysis','volume'])},**{41+i:'warning '+v for i,v in enumerate(['TAC unavailable','spot invalid','QC rejection','Mode B saturation','Hb below LOD','Mode B floor'])},**{68+i:'inverse valid '+name for i,name in enumerate(names)},**{117+i:f'ratio available spot {i}' for i in range(18)}}
 (ART/'scalar_schema.json').write_text(json.dumps({'binary_channels':schema,'binary_indices':DISCRETE.tolist(),'continuous_indices':[i for i in range(135) if i not in DISCRETE],'absent_telemetry':['ADC clip flag','independent detector saturation flag'],'note':'44 is assay Mode B saturation, not ADC clipping; absent flags are not fabricated','calibration_min':float(scalar.min()),'calibration_max':float(scalar.max())},indent=2))
if __name__=='__main__':prepare()
