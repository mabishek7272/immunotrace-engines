"""Single authorized held-out pass. Never trains, calibrates, exports or selects gates."""
import os
os.environ.setdefault('PYTHONHASHSEED','20261125')
from pathlib import Path
import ctypes as C,json,hashlib,csv,re,time
import numpy as np
import torch
from imt012.model import Unified
from .frozen_int8 import FrozenINT8
ROOT=Path(__file__).resolve().parents[2];ART=ROOT/'training/imt012/artifacts';OUT=ROOT/'training/imt012_eval/results';OUT.mkdir(exist_ok=True)
EXP=ROOT/'export/imt012';IDX=np.array([a for a in range(22) if a!=6]);EXPECTED='4a33e28390616dfbbc80b3c4e39f1a02d1233a2a8e5184dfc8ad321200f3d19d'
class Measurements(C.Structure):_fields_=[('ec',C.c_double*4),('abs',C.c_double*25),('fluor',C.c_double*3),('sers',C.c_double*4608)]
class Telemetry(C.Structure):_fields_=[('temperature',C.c_double),('sodium',C.c_double),('mba',C.c_double),('spike',C.c_double),('sigma',C.c_double)]
class Inversion(C.Structure):_fields_=[('isf',C.c_double*22),('plasma',C.c_double*22),('valid',C.c_uint32),('qc',C.c_uint32),('warning',C.c_uint32),('diagnostics',C.c_double*12)]
class Inputs(C.Structure):_fields_=[('sers',C.c_float*4608),('scalars',C.c_float*135),('base',C.c_float*21)]
class Quant(C.Structure):_fields_=[('sers',C.c_int8*4608),('scalar',C.c_int8*135),('pad',C.c_int8*9),('base',C.c_int8*21),('end',C.c_int8*11)]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_refs():
 refs=json.loads((ROOT/'training/imt012/reference_baselines.json').read_text())['sha256'];assert len(refs)==97
 assert all(digest(ROOT/k)==v for k,v in refs.items())
 assert digest(EXP/'run1/unified.espdl')==EXPECTED and (EXP/'run1/unified.espdl').stat().st_size==139584
 return refs

def metric(y,p,valid,width):
 rows=[]
 for a in range(21):
  m=valid[:,a]&np.isfinite(p[:,a]);t=y[m,a].astype(float);v=p[m,a];e=v-t;den=np.sum((t-t.mean())**2) if len(t) else 0;nonzero=t!=0
  mape=float(np.mean(np.abs(e[nonzero]/t[nonzero]))*100) if nonzero.any() else None;mae=float(np.mean(np.abs(e))/width[a]*100) if len(t) else None
  rows.append({'analyte':NAMES[a],'n':int(m.sum()),'unavailable':int(len(y)-m.sum()),'r2':float(1-np.sum(e*e)/den) if den>0 else None,'mape':mape,'mae_range_pct':mae,'joint_pass':mape is not None and mae is not None and mape<5 and mae<5})
 return rows
NAMES=[json.loads((ART/'scalar_schema.json').read_text())['binary_channels'][str(68+i)].removeprefix('inverse valid ') for i in range(21)]
def main():
 torch.set_num_threads(4);torch.manual_seed(20261125);torch.use_deterministic_algorithms(True)
 refs=verify_refs();protected=list(EXP.rglob('*'))+[ART/'selected.pt',ART/'best.pt',ART/'scaling.npz',ART/'validation_gate.npy',ART/'sealed_tests.json']+list(ART.glob('TEST*.npz'))+[ROOT/'include/immunotrace_optics.h']+list((ROOT/'crates/immunotrace-features012/src').glob('*.rs'))+list((ROOT/'crates/optics-core/src').glob('*.rs'))
 protected={str(p.relative_to(ROOT)):digest(p) for p in protected if p.is_file()};(OUT/'protected_before.json').write_text(json.dumps(protected,indent=2))
 lib=C.CDLL(str(ROOT/'target/release/libimt012_readonly_eval.dylib'));lib.prepare.argtypes=[C.c_void_p,C.c_void_p,C.c_uint32,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p];lib.prepare.restype=C.c_int32
 lib.finish.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_int32,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p];lib.finish.restype=C.c_uint32
 width22=(C.c_double*22)();lib.widths(C.byref(width22));width=np.array(width22)[IDX]
 assert C.sizeof(Measurements)==37120 and C.sizeof(Inversion)==464 and C.sizeof(Quant)==4784
 config=json.loads((EXP/'run1/quantization_config.json').read_text());exponents=[config['profiles'][k]['exponent'] for k in ('sers','scalars','baseline_log')];e=(C.c_int32*3)(*exponents);oe=config['profiles']['concentration_log']['exponent']
 fg=(C.c_uint8*21)(*[int(x['gate']>0) for x in json.loads((EXP/'selection.json').read_text())]);ig=(C.c_uint8*21)(*json.loads((EXP/'run1/validation_mask.json').read_text())['int8_gate']);assert sum(fg)==12 and sum(ig)==5
 model=Unified();model.load_state_dict(torch.load(ART/'selected.pt',map_location='cpu',weights_only=False)['model']);model.eval()
 quant=FrozenINT8(EXP);proof=quant.verify(EXP)
 # Validate the exact compiled adapter against the frozen exporter vectors before TEST access.
 lib.immunotrace012_quantize_features.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p]
 qbuffer=C.create_string_buffer(C.sizeof(Quant)+15);q=Quant.from_buffer(qbuffer,(-C.addressof(qbuffer))%16)
 for v in json.loads((EXP/'run1/vectors.json').read_text())['rows']:
  f=Inputs();np.ctypeslib.as_array(f.sers)[:]=v['sers'];np.ctypeslib.as_array(f.scalars)[:]=v['scalars'];np.ctypeslib.as_array(f.base)[:]=v['baseline_log'];assert lib.immunotrace012_quantize_features(C.byref(f),C.byref(e),C.byref(q))==0
  for actual,key in [(q.sers,'sers_expected'),(q.scalar,'scalars_expected'),(q.base,'baseline_log_expected')]:assert np.array_equal(np.array(actual),v[key])
 proof['adapter_input_lsb_difference']=0
 (OUT/'prescoring_proof.json').write_text(json.dumps(proof,indent=2))
 # O_EXCL prevents an accidental second scoring pass. TEST permissions stay read-only.
 fd=os.open(OUT/'scoring.started.json',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o444);os.write(fd,json.dumps({'authorized':True,'seed':20261125,'variants':['baseline','fp32_gated','raw_int8','selected_int8']}).encode());os.close(fd)
 all_rows=[];start=time.perf_counter();baseline_matches=0
 for kind in ('TEST_ID','TEST_NOISE'):
  for rev in ('A','B'):
   path=ART/f'{kind}_{rev}.npz';assert digest(path)==json.loads((ART/'sealed_tests.json').read_text())['sha256'][path.name]
   d=dict(np.load(path));n=len(d['truth']);preds={k:np.zeros((n,21),float) for k in ('baseline','fp32_gated','raw_int8','selected_int8')};valid=np.zeros((n,21),bool)
   for begin in range(0,n,128):
    end=min(begin+128,n);size=end-begin;xx=np.zeros((size,18,256),np.float32);ss=np.zeros((size,135),np.float32);bb=np.zeros((size,21),np.float32);qx=np.zeros_like(xx);qs=np.zeros_like(ss);qb=np.zeros_like(bb);inversions=[]
    for j,i in enumerate(range(begin,end)):
     s=d['scalar'][i];m=Measurements();np.ctypeslib.as_array(m.ec)[:]=s[:4];np.ctypeslib.as_array(m.abs)[:]=s[4:29];np.ctypeslib.as_array(m.fluor)[:]=s[29:32];np.ctypeslib.as_array(m.sers)[:]=d['sers'][i].reshape(-1)
     t=Telemetry(float(s[32]),.140,1.,.08,float(s[36]));o=Inversion();f=Inputs();assert lib.prepare(C.byref(m),C.byref(t),int(rev=='B'),C.byref(e),C.byref(o),C.byref(f),C.byref(q))==0
     base=np.array(o.isf)[IDX];assert np.array_equal(base.astype('float32'),d['baseline'][i]),('baseline parity',kind,rev,i)
     good=np.array([bool(o.valid&(1<<a)) for a in IDX]);assert np.array_equal(good,d['valid'][i]);valid[i]=good;preds['baseline'][i]=base;baseline_matches+=1
     xx[j]=np.array(f.sers).reshape(18,256);ss[j]=np.array(f.scalars);bb[j]=np.array(f.base)
     qx[j]=np.array(q.sers).reshape(256,18).T.astype('float32')*(2.**exponents[0]);qs[j]=np.array(q.scalar).astype('float32')*(2.**exponents[1]);qb[j]=np.array(q.base).astype('float32')*(2.**exponents[2]);inversions.append(o)
    with torch.no_grad():
     fp=model(torch.from_numpy(xx),torch.from_numpy(ss),torch.from_numpy(bb)).numpy();zq=quant([torch.from_numpy(a) for a in (qx,qs,qb)]).numpy()
    integers=zq/(2.**oe);assert np.array_equal(integers,np.rint(integers)) and np.max(integers)<=127 and np.min(integers)>=-128
    for j,i in enumerate(range(begin,end)):
     fout=(C.c_double*22)();raw=(C.c_double*22)();selected=(C.c_double*22)();f=(C.c_float*21)(*fp[j]);qi=(C.c_int8*21)(*integers[j].astype('int8'))
     lib.finish(C.byref(inversions[j]),C.byref(f),C.byref(qi),oe,C.byref(fg),C.byref(ig),C.byref(fout),C.byref(raw),C.byref(selected))
     for name,value in [('fp32_gated',fout),('raw_int8',raw),('selected_int8',selected)]:preds[name][i]=np.array(value)[IDX]
   for variant,p in preds.items():
    for r in metric(d['truth'],p,valid,width):all_rows.append(dict(dataset=kind,rev=rev,variant=variant,coverage='matched_baseline_valid',**r))
   np.savez(OUT/f'{kind}_{rev}_predictions.npz',**preds,valid=valid)
   print('scored',kind,rev,n,flush=True)
 verify_refs();assert all(digest(ROOT/p)==h for p,h in protected.items()),'protected artifact changed'
 with (OUT/'metrics.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=all_rows[0].keys());w.writeheader();w.writerows(all_rows)
 (OUT/'scoring.complete.json').write_text(json.dumps({'tests_scored':True,'spectra':baseline_matches,'seconds':time.perf_counter()-start,'unchanged_legacy_files':len(refs),'protected_hashes_unchanged':True,'binary_sha256':EXPECTED,'scope':'host frozen quantization execution; no physical ESP32-S3 inference'},indent=2))
if __name__=='__main__':main()
