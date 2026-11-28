"""One authorized held-out pass. No training/calibration/export/selection APIs."""
import os
os.environ.setdefault('PYTHONHASHSEED','20261127')
from pathlib import Path
import ctypes as C,json,hashlib,csv,time,sys
import numpy as np
import torch
from imt013.model import Unified
from .frozen_int8 import FrozenINT8
ROOT=Path(__file__).resolve().parents[2];ART=ROOT/'training/imt013/artifacts';EXP=ROOT/'export/imt013';OUT=ROOT/'training/imt013_eval/results'
IDX=np.array([a for a in range(22) if a!=6]);VARIANTS=('baseline','fp32_gated','raw_int8','selected_int8');EXPECTED='b59cc834525a86de94b9f096698ff6b6661a8e94a88dbb7c01fca038515ffe29'
class Measurements(C.Structure):_fields_=[('ec',C.c_double*4),('abs',C.c_double*25),('fluor',C.c_double*3),('sers',C.c_double*4608)]
class Telemetry(C.Structure):_fields_=[('temperature',C.c_double),('sodium',C.c_double),('mba',C.c_double),('spike',C.c_double),('sigma',C.c_double)]
class Inversion(C.Structure):_fields_=[('isf',C.c_double*22),('plasma',C.c_double*22),('valid',C.c_uint32),('qc',C.c_uint32),('warning',C.c_uint32),('diagnostics',C.c_double*12)]
class Inputs(C.Structure):_fields_=[('sers',C.c_float*4608),('scalars',C.c_float*135),('base',C.c_float*21)]
class Quant(C.Structure):_fields_=[('sers',C.c_int8*4608),('scalar',C.c_int8*135),('pad',C.c_int8*9)]
class QuantOutput(C.Structure):_fields_=[('delta',C.c_int8*21),('dpad',C.c_int8*11),('tac',C.c_int8),('tpad',C.c_int8*15)]
class Policy(C.Structure):_fields_=[('mask_a',C.c_uint32),('mask_b',C.c_uint32),('quality_a',C.c_uint32),('quality_b',C.c_uint32)]
class Prediction(C.Structure):_fields_=[('log',C.c_float*22),('quality',C.c_uint32),('baseline_valid',C.c_uint32)]
def aligned(kind):
 b=C.create_string_buffer(C.sizeof(kind)+15);return b,kind.from_buffer(b,(-C.addressof(b))%16)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_refs():
 refs=json.loads((ROOT/'training/imt013/protected_manifest.json').read_text())['sha256'];assert len(refs)==174
 assert all(digest(ROOT/p)==h for p,h in refs.items()),'prior protected artifact changed'
 for run in (1,2):
  p=EXP/f'run{run}/unified.espdl';assert p.stat().st_size==139584 and digest(p)==EXPECTED
 return refs

def snapshot():
 paths=list((ROOT/'training/imt013').rglob('*'))+list(EXP.rglob('*'))+list((ROOT/'crates/immunotrace-features013').rglob('*'))+[ROOT/'reports/IMT-013_gate.md']
 return {str(p.relative_to(ROOT)):digest(p) for p in paths if p.is_file()}

def setup():
 torch.set_num_threads(4);torch.manual_seed(20261127);torch.use_deterministic_algorithms(True)
 verify_refs();lib=C.CDLL(str(ROOT/'target/release/libimt013_readonly_eval.dylib'))
 for name,nargs in [('prepare',7),('finish_fp32',4),('finish_int8',8),('widths',1),('immunotrace013_quantize_features',3),('immunotrace013_reconstruct',7)]:
  fn=getattr(lib,name);fn.argtypes=[C.c_void_p]*nargs;fn.restype=C.c_int32
 lib.prepare.argtypes[2]=C.c_uint32;lib.finish_fp32.argtypes[2]=C.c_uint32;lib.finish_fp32.restype=None;lib.widths.restype=None
 lib.finish_int8.argtypes[3]=C.c_uint32;lib.finish_int8.argtypes[4]=C.c_uint32
 lib.immunotrace013_reconstruct.argtypes[3]=C.c_uint32;lib.immunotrace013_reconstruct.argtypes[4]=C.c_uint32
 for name in ('prepare','finish_fp32','finish_int8','immunotrace013_reconstruct'):
  fn=getattr(lib,name);fn.argtypes=list(fn.argtypes)
 assert C.sizeof(Measurements)==37120 and C.sizeof(Inversion)==464 and C.sizeof(Quant)==4752 and C.sizeof(QuantOutput)==48 and C.sizeof(Prediction)==96
 cfg=json.loads((EXP/'run1/quantization_config.json').read_text());ie=[cfg['profiles'][k]['exponent'] for k in ('sers','scalars')];oe=[cfg['profiles'][k]['exponent'] for k in ('delta_log','tac_log')];assert oe[0]==-8
 model=Unified();model.load_state_dict(torch.load(ART/'selected.pt',map_location='cpu',weights_only=False)['model']);model.eval()
 quant=FrozenINT8(EXP);proof=quant.verify(EXP)
 iec=(C.c_int32*2)(*ie);oec=(C.c_int32*2)(*oe);qb,q=aligned(Quant)
 vectors=json.loads((EXP/'run1/vectors.json').read_text());policies=vectors['policies'];ig=Policy(policies['A']['mask'],policies['B']['mask'],policies['A']['calibrated_valid_mask'],policies['B']['calibrated_valid_mask']);fg=json.loads((EXP/'fp32_selection.json').read_text())['revisions']
 for v in vectors['rows']:
  f=Inputs();np.ctypeslib.as_array(f.sers)[:]=v['sers'];np.ctypeslib.as_array(f.scalars)[:]=v['scalars'];np.ctypeslib.as_array(f.base)[:]=v['baseline_log']
  assert lib.immunotrace013_quantize_features(C.byref(f),C.byref(iec),C.byref(q))==0
  assert np.array_equal(q.sers,v['sers_expected']) and np.array_equal(q.scalar,v['scalars_expected'])
  ob,o=aligned(QuantOutput);np.ctypeslib.as_array(o.delta)[:]=v['delta_expected'];o.tac=v['tac_expected']
  for rev,key in [(0,'A'),(1,'B')]:
   p=Prediction();assert lib.immunotrace013_reconstruct(C.byref(f),C.byref(o),C.byref(oec),((1<<22)-1)&~(1<<6),rev,C.byref(ig),C.byref(p))==0
   assert np.array_equal(np.array(p.log).view(np.uint32),v['revisions'][key]['expected_log_bits'])
   native=(C.c_double*22)();bridge_p=Prediction()
   assert lib.finish_int8(C.byref(f),C.byref(o),C.byref(oec),((1<<22)-1)&~(1<<6),rev,C.byref(ig),C.byref(bridge_p),C.byref(native))==0
   assert np.array_equal(np.array(bridge_p.log).view(np.uint32),v['revisions'][key]['expected_log_bits'])
   fp=(C.c_float*22)();fp[6]=.5;decoded=(C.c_double*22)();lib.finish_fp32(C.byref(f),C.byref(fp),0,C.byref(decoded));assert np.isfinite(np.array(decoded)).all()
 proof.update(adapter_input_lsb_difference=0,adapter_output_bit_difference=0,compiled_adapter='immunotrace-features013',revision_masks_frozen=True)
 widths=(C.c_double*22)();lib.widths(C.byref(widths))
 return lib,model,quant,ie,oe,ig,fg,np.array(widths),proof

def metric(y,p,valid,width,names):
 rows=[]
 for a in range(22):
  m=valid[:,a]&np.isfinite(p[:,a]);t=y[m,a].astype(float);v=p[m,a];e=v-t;den=np.sum((t-t.mean())**2) if len(t) else 0;nonzero=t!=0
  mape=float(np.mean(np.abs(e[nonzero]/t[nonzero]))*100) if nonzero.any() else None;mae=float(np.mean(np.abs(e))/width[a]*100) if len(t) else None
  rows.append({'index':a,'analyte':names[a],'coverage':('unavailable_no_baseline_TAC' if not m.any() else 'all_rows_direct_TAC') if a==6 else 'matched_baseline_valid','n':int(m.sum()),'unavailable':int(len(y)-m.sum()),'r2':float(1-np.sum(e*e)/den) if den>0 else None,'mape':mape,'mae_range_pct':mae,'joint_pass':mape is not None and mae is not None and mape<5 and mae<5})
 return rows

def main():
 OUT.mkdir(exist_ok=True)
 lib,model,quant,ie,oe,ig,fg,width,proof=setup()
 if '--verify-only' in sys.argv:print(json.dumps(proof,indent=2));return
 if (OUT/'scoring.started.json').exists():raise FileExistsError('Single scoring pass already started; use saved results, never rerun inference')
 protected=snapshot();(OUT/'protected_before.json').write_text(json.dumps(protected,indent=2));(OUT/'prescoring_proof.json').write_text(json.dumps(proof,indent=2))
 sealed=json.loads((ART/'sealed_tests.json').read_text());assert all(digest(ROOT/p)==h for p,h in sealed.items())
 fd=os.open(OUT/'scoring.started.json',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o444)
 os.write(fd,json.dumps({'authorized':True,'seed':20261127,'binary_sha256':EXPECTED,'variants':VARIANTS,'spectra':48000,'test_scoring_once':True}).encode());os.close(fd)
 names=['']*22;schema=json.loads((ART/'scalar_schema.json').read_text())['binary_channels']
 for j,a in enumerate(IDX):names[a]=schema[str(68+j)].removeprefix('inverse valid ')
 names[6]='Non_Urate_TAC';iec=(C.c_int32*2)(*ie);oec=(C.c_int32*2)(*oe);allpolicy=Policy((1<<22)-1,(1<<22)-1,0,0)
 qb,q=aligned(Quant);ob,qo=aligned(QuantOutput);all_rows=[];start=time.perf_counter();baseline_matches=0
 for kind in ('TEST_ID','TEST_NOISE'):
  for rev in ('A','B'):
   path=ART/f'{kind}_{rev}.npz';assert digest(path)==sealed[str(path.relative_to(ROOT))]
   d=dict(np.load(path));n=len(d['truth']);assert n==12000 and d['truth'].shape==(n,22)
   preds={k:np.full((n,22),np.nan) for k in VARIANTS};valid=np.zeros((n,22),bool);qc=np.zeros(n,np.uint32);qualities=np.zeros(n,np.uint32);logs=np.zeros((n,22),np.float32)
   for begin in range(0,n,128):
    end=min(begin+128,n);size=end-begin;xx=np.zeros((size,18,256),np.float32);ss=np.zeros((size,135),np.float32);qx=np.zeros_like(xx);qs=np.zeros_like(ss);inputs=[];inversions=[]
    for j,i in enumerate(range(begin,end)):
     s=d['scalar'][i];m=Measurements();np.ctypeslib.as_array(m.ec)[:]=s[:4];np.ctypeslib.as_array(m.abs)[:]=s[4:29];np.ctypeslib.as_array(m.fluor)[:]=s[29:32];np.ctypeslib.as_array(m.sers)[:]=d['sers'][i].reshape(-1)
     t=Telemetry(float(s[32]),.140,1.,.08,float(s[36]));o=Inversion();f=Inputs();assert lib.prepare(C.byref(m),C.byref(t),int(rev=='B'),C.byref(iec),C.byref(o),C.byref(f),C.byref(q))==0
     base=np.array(o.isf);assert np.array_equal(base[IDX].astype('float32'),d['baseline'][i]),('baseline parity',kind,rev,i)
     good=np.array([bool(o.valid&(1<<a)) for a in range(22)]);assert np.array_equal(good[IDX],d['valid'][i]);assert not good[6];assert o.qc==d['qc'][i]
     valid[i]=good;qc[i]=o.qc;preds['baseline'][i,IDX]=base[IDX];baseline_matches+=1
     xx[j]=np.array(f.sers).reshape(18,256);ss[j]=np.array(f.scalars)
     qx[j]=np.array(q.sers).reshape(256,18).T.astype('float32')*(2.**ie[0]);qs[j]=np.array(q.scalar).astype('float32')*(2.**ie[1]);inputs.append(f);inversions.append(o)
    with torch.no_grad():
     fp=model(torch.from_numpy(xx),torch.from_numpy(ss)).numpy();zq=quant([torch.from_numpy(a) for a in (qx,qs)])
    delta=zq['delta_log'].numpy()/(2.**oe[0]);tac=zq['tac_log'].numpy()/(2.**oe[1])
    for codes in (delta,tac):assert np.array_equal(codes,np.floor(codes+.5)) and codes.max()<=127 and codes.min()>=-128
    for j,i in enumerate(range(begin,end)):
     fout=(C.c_double*22)();f=(C.c_float*22)(*fp[j]);lib.finish_fp32(C.byref(inputs[j]),C.byref(f),fg[rev]['mask'],C.byref(fout));preds['fp32_gated'][i]=np.array(fout)
     np.ctypeslib.as_array(qo.delta)[:]=delta[j].astype('int8');qo.tac=int(tac[j,0])
     for variant,policy in [('raw_int8',allpolicy),('selected_int8',ig)]:
      p=Prediction();out=(C.c_double*22)();assert lib.finish_int8(C.byref(inputs[j]),C.byref(qo),C.byref(oec),inversions[j].valid,int(rev=='B'),C.byref(policy),C.byref(p),C.byref(out))==0
      preds[variant][i]=np.array(out)
      if variant=='selected_int8':
       logs[i]=np.array(p.log);qualities[i]=p.quality;assert p.baseline_valid==inversions[j].valid
       for k,a in enumerate(IDX):
        if not ((ig.mask_b if rev=='B' else ig.mask_a)&(1<<int(a))):assert np.float32(p.log[a]).view(np.uint32)==np.float32(inputs[j].base[k]).view(np.uint32)
   assert np.isfinite(np.stack([preds[k] for k in VARIANTS if k!='baseline'])).all()
   common=valid.copy()
   for p in preds.values():common[:,IDX]&=np.isfinite(p[:,IDX])
   for variant,p in preds.items():
    use=common.copy();use[:,6]=variant!='baseline'
    for row in metric(d['truth'],p,use,width,names):all_rows.append(dict(dataset=kind,rev=rev,variant=variant,**row))
   np.savez(OUT/f'{kind}_{rev}_predictions.npz',**preds,baseline_valid=valid,common_valid=common,qc=qc,calibrated_valid=qualities,selected_log=logs,truth=d['truth'])
   print('scored',kind,rev,n,flush=True)
 verify_refs();assert all(digest(ROOT/p)==h for p,h in protected.items()),'frozen IMT-013 artifact changed'
 assert all(digest(ROOT/p)==h for p,h in sealed.items()),'held-out source changed'
 with (OUT/'metrics.csv').open('x',newline='') as f:w=csv.DictWriter(f,fieldnames=all_rows[0].keys());w.writeheader();w.writerows(all_rows)
 (OUT/'scoring.complete.json').write_text(json.dumps({'tests_scored':True,'spectra':baseline_matches,'seconds':time.perf_counter()-start,'seed':20261127,'unchanged_prior_files':174,'frozen_imt013_hashes_unchanged':len(protected),'binary_sha256':EXPECTED,'test_source_hashes_unchanged':True,'scope':'host frozen-configuration execution and exact Rust C-ABI adapter; not physical ESP32-S3'},indent=2))
if __name__=='__main__':main()
