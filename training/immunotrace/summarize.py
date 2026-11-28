"""Append candid gate summaries after frozen evaluation; never modifies policy."""
import csv,json,hashlib
from pathlib import Path
from .experiment import ART,ROOT
rows=list(csv.DictReader((ROOT/'reports/IMT-010_eval.csv').open()))
lookup={(r['rev'],r['dataset'],r['subset'],r['coverage'],r['analyte']):r for r in rows if r['model']=='baseline'}
for r in rows:
    b=lookup.get((r['rev'],r['dataset'],r['subset'],'common_inverse_valid',r['analyte']))
    for key,metric in [('beats_baseline_mape','mape'),('beats_baseline_range','mae_range_pct'),('beats_baseline_r2','r2')]:
        r[key]=bool(b and b[metric] and r[metric] and (float(r[metric])>float(b[metric]) if metric=='r2' else float(r[metric])<float(b[metric]))) if r['coverage']=='common_inverse_valid' and r['model']!='baseline' else ''
fp={(r['rev'],r['dataset'],r['subset'],r['coverage'],r['model'],r['analyte']):r for r in rows}
for r in rows:
    counterpart={'int8_residual':'residual','int8_direct':'direct','selected_int8':'selected'}.get(r['model'])
    ref=fp.get((r['rev'],r['dataset'],r['subset'],r['coverage'],counterpart,r['analyte'])) if counterpart else None
    for metric in ('mape','mae_range_pct','r2'):
        r['delta_'+metric+'_vs_fp32']=float(r[metric])-float(ref[metric]) if ref and r[metric] and ref[metric] else ''
with (ROOT/'reports/IMT-010_eval.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
p=ROOT/'reports/IMT-010_eval.md';text=p.read_text();start=text.index('|Rev|Set|Subset|')
metric_marker='## Per-analyte metrics\n'
metric_text=text.split(metric_marker,1)[1].lstrip() if metric_marker in text else text[start:]
intro=text.split('## Joint error gates',1)[0].split('## Accuracy gate',1)[0]
summary=['## Accuracy gate: failed','','The all-analyte <5% accuracy target is not met. Both raw INT8 ablations pass 0/21 joint gates in the in-distribution full cohorts of both revisions. Selected INT8 outputs retain baseline performance through validation-only fallback. TRAIN-only binary-feature normalization is a software limitation requiring a fresh experiment; it is distinct from sensor information limits.','','## Joint error gates','', 'A joint pass requires both MAPE <5% and MAE/reference-width <5%. Counts below exclude unidentifiable TAC. Common-inverse-valid comparisons retain identical rows for every model; all-model-valid rows disclose neural coverage beyond baseline availability.','', '|Rev|Set|Subset|Coverage|Model|Joint passes /21|','|---|---|---|---|---|---:|']
keys=sorted(set((r['rev'],r['dataset'],r['subset'],r['coverage'],r['model']) for r in rows))
for key in keys:
    group=[r for r in rows if tuple(r[k] for k in ('rev','dataset','subset','coverage','model'))==key and r['analyte']!='Non_Urate_TAC']
    count=sum(r['mape_pass']=='True' and r['range_pass']=='True' for r in group)
    summary.append('|'+ '|'.join(key)+f'|{count}|')
summary+=['','## Raw neural regressions','', 'The CSV contains explicit beats-baseline flags for both error metrics and R². A false flag identifies no improvement on that metric; test results never alter the validation-selected fallback policy. Selected outputs may regress under shift despite improving validation.','']
for rev in ('A','B'):
    for kind in ('id','noise','interference'):
        for mode in ('residual','direct','selected','int8_residual','int8_direct','selected_int8'):
            group=[r for r in rows if r['rev']==rev and r['dataset']==kind and r['subset']=='full' and r['coverage']=='common_inverse_valid' and r['model']==mode and r['analyte']!='Non_Urate_TAC']
            if group:
                names=[r['analyte'] for r in group if not(r['beats_baseline_mape'] and r['beats_baseline_range'] and r['beats_baseline_r2'])]
                summary.append(f"- Rev {rev}, {kind}, {mode}: no improvement on all three metrics for {', '.join(names) or 'none'}.")
summary+=['','## Training and export','','TRAIN-only calibration exposed a rare validity feature standardized to -100,000. This is a software quantization limitation; see docs/IMT-010_quantization_notes.md. INT8 failures must not be attributed solely to assay information limits.','']
for mode in ('residual','direct'):
    path=ART/f'{mode}_run.json'
    if path.exists():summary.append(f'- {mode}: '+json.dumps(json.loads(path.read_text()),sort_keys=True))
path=ROOT/'export/fp32_export.json'
if path.exists():
    info=json.loads(path.read_text())
    for mode,data in info.items():summary.append(f'- {mode} FP32 export: '+json.dumps(data,sort_keys=True))
    total=0
    for mode in info:
        binary=ROOT/f'export/immunotrace_{mode}.espdl'
        if binary.exists():
            size=binary.stat().st_size;total+=size
            summary.append(f'- {mode} ESP-DL artifact: {size} bytes; <150,000-byte single-model gate: {size<150000}.')
    for precision in ('fp32','int8'):
        pp=ART/('fallback_policy.json' if precision=='fp32' else 'fallback_policy_int8.json')
        if pp.exists():
            pol=json.loads(pp.read_text());needed=set(v for values in pol.values() for v in values)-{'baseline'}
            size=sum((ROOT/f'export/immunotrace_{mode}.espdl').stat().st_size for mode in needed if (ROOT/f'export/immunotrace_{mode}.espdl').exists())
            summary.append(f'- {precision} validation policy requires models {sorted(needed)}; INT8 artifact total for those models {size} bytes; combined <150,000-byte gate: {size<150000}.')
summary+=['','INT8-minus-FP32 deltas for MAPE, range MAE and R² are explicit CSV columns. Selected-model deltas also include validation-selected fallback policy changes, so raw ablation deltas are the direct quantization comparison.','','The conservative offline RAM estimate includes all static float activation tensors, a naive float im2col scratch buffer a separate feature-adapter buffer and a 48 KiB adapter-stack reserve. The ESP-DL allocator may differ; physical ESP32-S3 high-water RAM and latency remain unverified. No measured hardware SRAM gate is claimed from desktop execution.','', 'TAC requires a new measurement equation. C-peptide/cortisol reporter margin, Trp/HSA separation and Rev B hemolysis/spillover sensing remain assay-update priorities; see the preflight nuisance-projected SNR table.','', '## Per-analyte metrics','']
p.write_text(intro+'\n'.join(summary)+'\n'+metric_text)
# Hash final evidence and protected ABI together.
paths=[ROOT/'include/immunotrace_optics.h',ROOT/'reports/IMT-010_eval.csv',ROOT/'reports/IMT-010_eval.md',ROOT/'docs/IMT-010_preflight.md']+list((ROOT/'export').glob('*.onnx'))+list((ROOT/'export').glob('*.espdl'))
(ROOT/'verification/IMT-010-evidence-sha256.json').write_text(json.dumps({str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},indent=2))
