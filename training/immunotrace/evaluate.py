import csv,json
import numpy as np
import torch
from .model import ImmunoTraceSpectralPINN
from .experiment import ART,ROOT,IDX,WIDTH,SEEDS,frozen,metrics

def load(mode):
    ck=torch.load(ART/f'{mode}_best.pt',map_location='cpu',weights_only=False)
    m=ImmunoTraceSpectralPINN(residual=mode=='residual');m.load_state_dict(ck['model']);return m.eval(),ck

def predict(m,d):
    sc=dict(np.load(ART/'scaling.npz'));pred=[]
    with torch.no_grad():
        for i in range(0,len(d['truth']),128):
            x=torch.from_numpy(d['sers'][i:i+128]/sc['sers_scale'][None,:,None]);s=torch.from_numpy((d['scalar'][i:i+128]-sc['mean'])/sc['std']);b=torch.from_numpy(d['base_log'][i:i+128]);z=m(x,s,b).numpy();c=np.zeros((len(z),22),np.float32);c[:,IDX]=np.expm1(np.clip(z,0,15))*WIDTH[IDX];pred.append(c)
    return np.concatenate(pred)

def main():
    torch.manual_seed(20261125);torch.set_num_threads(4)
    models={mode:load(mode)[0] for mode in ('residual','direct')};policy={}
    for rev in ('A','B'):
        d=frozen('validation',rev,2400);scores={}
        for mode,m in models.items():scores[mode]=metrics(d['truth'],predict(m,d),d['valid'])
        baseline=metrics(d['truth'],d['baseline'],d['valid']);chosen=[]
        for a in range(22):
            candidate=min(models,key=lambda k:scores[k][a]['mae_range_pct'] if scores[k][a]['mae_range_pct'] is not None else float('inf'))
            ns=scores[candidate][a];bs=baseline[a]
            improves=bs['mape'] is not None and ns['mape']<=bs['mape'] and ns['mae_range_pct']<bs['mae_range_pct']
            chosen.append(candidate if improves else 'baseline')
        policy[rev]=chosen
    policy_int8={}
    for rev in ('A','B'):
        d=frozen('validation',rev,2400);q={}
        for mode in ('residual','direct'):
            path=ART/f'int8_{mode}_validation_{rev}.npy'
            if path.exists():
                z=np.load(path);c=np.zeros_like(d['truth']);c[:,IDX]=np.expm1(np.clip(z,0,15))*WIDTH[IDX];q[mode]=metrics(d['truth'],c,d['valid'])
        if len(q)==2:
            bs=metrics(d['truth'],d['baseline'],d['valid']);chosen=[]
            for a in range(22):
                candidate=min(q,key=lambda k:q[k][a]['mae_range_pct'] if q[k][a]['mae_range_pct'] is not None else float('inf'))
                ns=q[candidate][a];b=bs[a];improves=b['mape'] is not None and ns['mape']<=b['mape'] and ns['mae_range_pct']<b['mae_range_pct']
                chosen.append(candidate if improves else 'baseline')
            policy_int8[rev]=chosen
    (ART/'fallback_policy_int8.json').write_text(json.dumps(policy_int8,indent=2))
    (ART/'fallback_policy.json').write_text(json.dumps(policy,indent=2))
    (ROOT/'export/fallback_policy_fp32.json').write_text(json.dumps(policy,indent=2))
    (ROOT/'export/fallback_policy_int8.json').write_text(json.dumps(policy_int8,indent=2))
    header='#pragma once\n#include <stdint.h>\n/* policy: 0 baseline, 1 residual, 2 direct; TAC always invalid. */\n'
    for name,pol in [('fp32',policy),('int8',policy_int8)]:
        if len(pol)==2:
            encoded=[[{'baseline':0,'residual':1,'direct':2}[v] for v in pol[rev]] for rev in ('A','B')]
            header+='static const uint8_t imt_'+name+'_policy[2][22] = {'+','.join('{'+','.join(map(str,row))+'}' for row in encoded)+'};\n'
    (ROOT/'export/immunotrace_fallback.h').write_text(header)

    rows=[]
    for rev in ('A','B'):
        for kind in ('id','noise','interference'):
            d=frozen(kind,rev,12000);preds={'baseline':d['baseline'],**{mode:predict(m,d) for mode,m in models.items()}}
            for mode in ('residual','direct'):
                quant=ART/f'int8_{mode}_{kind}_{rev}.npy'
                if quant.exists():
                    z=np.load(quant);c=np.zeros((len(z),22),np.float32);c[:,IDX]=np.expm1(np.clip(z,0,15))*WIDTH[IDX];preds['int8_'+mode]=c
            preds['selected']=np.stack([preds[policy[rev][a]][:,a] for a in range(22)],1)
            if 'int8_residual' in preds and 'int8_direct' in preds:
                preds['selected_int8']=np.stack([preds['baseline' if policy_int8[rev][a]=='baseline' else 'int8_'+policy_int8[rev][a]][:,a] for a in range(22)],1)
            for subset in ('full','qc'):
                mask=np.ones(len(d['truth']),bool) if subset=='full' else d['qc']==7
                for mode,pred in preds.items():
                    for r in metrics(d['truth'][mask],pred[mask],d['valid'][mask]):
                        r.update(rev=rev,dataset=kind,subset=subset,model=mode,mape_pass=r['mape'] is not None and r['mape']<5,range_pass=r['mae_range_pct'] is not None and r['mae_range_pct']<5)
                        r['coverage']='common_inverse_valid';r['pytorch_seed']=20261125;r['rust_split_seed_namespace']=SEEDS[kind];rows.append(r)
                for mode,pred in preds.items():
                    if mode=='baseline':continue
                    valid=np.ones_like(d['valid']);valid[:,6]=False
                    if mode.startswith('selected'):
                        for a in range(22):
                            if (policy_int8 if mode=='selected_int8' else policy)[rev][a]=='baseline':valid[:,a]=d['valid'][:,a]
                    for r in metrics(d['truth'][mask],pred[mask],valid[mask]):
                        r.update(rev=rev,dataset=kind,subset=subset,model=mode,mape_pass=r['mape'] is not None and r['mape']<5,range_pass=r['mae_range_pct'] is not None and r['mae_range_pct']<5,coverage='all_model_valid',pytorch_seed=20261125,rust_split_seed_namespace=SEEDS[kind])
                        rows.append(r)
            print('evaluated' ,rev,kind,flush=True)
    dest=ROOT/'reports/IMT-010_eval.csv'
    with dest.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    lines=['# IMT-010 / IMT-011 synthetic evaluation','', 'All metrics are synthetic simulator results and do not establish wet-bench or clinical accuracy.','', 'Checkpoints and per-revision/analyte fallback policy were selected using validation only. Reported comparison rows use the same inverse-valid sample intersection for every model; unavailable baseline estimates are counted, not filled with truth. TAC is unavailable. Full cohort means no QC filtering; inverse-invalid analytes remain excluded with explicit counts.','', ('INT8 metrics below are ESP-PPQ desktop quantization simulation results. Physical ESP32-S3 latency and RAM remain unverified.' if policy_int8 else 'INT8 results are pending ESP-PPQ verification and must not be inferred from FP32 results. Physical ESP32-S3 latency and RAM remain unverified.'),'', '|Rev|Set|Subset|Coverage|Model|Analyte|Valid|R²|MAPE %|Range MAE %|MAPE pass|Range pass|','|---|---|---|---|---|---|---:|---:|---:|---:|---|---|']
    for r in rows:
        fmt=lambda x:'NA' if x is None else f'{x:.5g}'
        lines.append(f"|{r['rev']}|{r['dataset']}|{r['subset']}|{r['coverage']}|{r['model']}|{r['analyte']}|{r['valid_count']}|{fmt(r['r2'])}|{fmt(r['mape'])}|{fmt(r['mae_range_pct'])}|{r['mape_pass']}|{r['range_pass']}|")
    (ROOT/'reports/IMT-010_eval.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
