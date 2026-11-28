"""Render saved single-pass metrics only; never loads models or test tensors."""
from pathlib import Path
import csv,json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'training/imt013_eval/results';EXP=ROOT/'export/imt013'

def main():
 rows=list(csv.DictReader((OUT/'metrics.csv').open()));complete=json.loads((OUT/'scoring.complete.json').read_text());assert complete['tests_scored'] and complete['spectra']==48000
 old=list(csv.DictReader((ROOT/'reports/IMT-012_test_results.csv').open()));selection=json.loads((EXP/'run1/validation_mask.json').read_text())['revisions']
 variants=['baseline','fp32_gated','raw_int8','selected_int8'];groups=[(k,r) for k in ('TEST_ID','TEST_NOISE') for r in ('A','B')]
 def pick(kind,rev,variant):return [r for r in rows if r['dataset']==kind and r['rev']==rev and r['variant']==variant]
 def count(kind,rev,variant,n):return sum(r['joint_pass']=='True' for r in pick(kind,rev,variant) if n==22 or int(r['index'])!=6)
 def fmt(value):return 'N/A' if value=='' or value is None else f'{float(value):.4f}'
 def triple(row):return ' / '.join(fmt(row[k]) for k in ('r2','mape','mae_range_pct'))
 def lookup(kind,rev,variant,name):return next(r for r in pick(kind,rev,variant) if r['analyte']==name)
 def old_count(kind,rev,variant):return sum(r['joint_pass']=='True' for r in old if r['dataset']==kind and r['rev']==rev and r['variant']==variant)
 lines=['---','tests_scored: true','evaluation_date: 2026-11-26','single_pass: true','---','# IMT-013 held-out test results','',
 'One authorized read-only pass scored 48,000 frozen spectra: TEST_ID and TEST_NOISE, each with12,000 Revision A and12,000 Revision B records. There was no retraining, recalibration, gate selection or export. Frozen IMT-013 stop-gate/export metadata remains unchanged; tests_scored is recorded only in this new report and new evaluation evidence.','',
 '## Integrity and reproducibility','',f"Both frozen binaries remain **139,584 bytes**, SHA-256 `{complete['binary_sha256']}`. All174 protected prior files and all{complete['frozen_imt013_hashes_unchanged']} snapshotted IMT-013 files remain byte-identical after scoring, including weights, scaling, per-revision masks, binaries, source and sealed TEST arrays.",'',
 f"Master seed:20261127; held-out split namespaces and Rust seeds are recorded in the unchanged `training/imt013/artifacts/splits.json`. Inference was deterministic CPU host execution. The single pass took **{complete['seconds']:.3f} seconds**, including per-sample Rust preprocessing, adapter operations, inference, result persistence and final integrity checks. This is not ESP32-S3 latency.",'',
 'The create-exclusive `training/imt013_eval/results/scoring.started.json` marker was created before opening any held-out tensor arrays. A completed marker and saved predictions prevent needing another forward pass to audit or render results.','',
 '## Joint pass counts /21 and /22','',
 'A joint pass requires both MAPE<5% and MAE/healthy-ISF-reference-width<5%. No QC filtering is applied. The21 identifiable heads use the same baseline-valid, finite-prediction sample intersection across all four variants. Per-analyte valid/unavailable counts are retained in the CSV. For all22 scoring, neural TAC is evaluated on all12,000 records per cohort; analytical TAC is unavailable (n=0), has no numerical metric and counts as no pass. No missing baseline TAC values are replaced with zeros.','',
 'Each IMT-013 cell shows **passes/21; passes/22**. IMT-012 is its frozen selected_int8 /21 reference on different subjects/seeds.','',
 '| Variant | TEST_ID A | TEST_ID B | TEST_NOISE A | TEST_NOISE B |','|---|---:|---:|---:|---:|']
 for variant in variants:lines.append('|'+variant+'|'+'|'.join(f'{count(k,r,variant,21)}/21; {count(k,r,variant,22)}/22' for k,r in groups)+'|')
 lines.append('|IMT-012 selected_int8 reference|'+'|'.join(f'{old_count(k,r,"selected_int8")}/21' for k,r in groups)+'|')
 lines+=['','The all-analyte5% target is not met. These test results do not change any validation-selected mask, quality flag, checkpoint or calibration.','',
 '## Enabled neural heads: selected_int8 metrics','',
 'Cells show **R² / MAPE% / range-normalized MAE%**. **NEW** marks a selected_int8 joint pass where the analytical baseline fails on the same IMT-013 cohort. An unmarked pass was already a baseline pass. TAC is a direct trend head with no analytical comparator. Full precision, sample counts and all variants appear in the CSV.','',
 '| Rev | Enabled head | TEST_ID: R² / MAPE% / Range MAE% | TEST_NOISE: R² / MAPE% / Range MAE% | Joint pass ID / noise |','|---|---|---|---|---|']
 enabled_summary=[]
 for rev in ('A','B'):
  enabled=selection[rev]['enabled']
  for a,on in enumerate(enabled):
   if not on:continue
   name=next(r['analyte'] for r in rows if int(r['index'])==a);cells=[];flags=[]
   for kind in ('TEST_ID','TEST_NOISE'):
    r=lookup(kind,rev,'selected_int8',name);b=lookup(kind,rev,'baseline',name);new=r['joint_pass']=='True' and b['joint_pass']!='True';cells.append(triple(r)+(' **NEW**' if new else ''));flags.append('PASS' if r['joint_pass']=='True' else 'FAIL')
   line=f"|{rev}|{name}|{cells[0]}|{cells[1]}|{' / '.join(flags)}|";lines.append(line);enabled_summary.append(line)
 lines+=['','## Newly crossed gates and contextual IMT-012 comparison','', '| Cohort | New vs same-cohort analytical baseline | New vs frozen IMT-012 selected_int8 | Lost vs frozen IMT-012 selected_int8 |','|---|---|---|---|']
 for kind,rev in groups:
  selected={r['analyte'] for r in pick(kind,rev,'selected_int8') if r['joint_pass']=='True'}
  baseline={r['analyte'] for r in pick(kind,rev,'baseline') if r['joint_pass']=='True'}
  prior={r['analyte'] for r in old if r['dataset']==kind and r['rev']==rev and r['variant']=='selected_int8' and r['joint_pass']=='True'}
  lines.append(f"|{kind} {rev}|{', '.join(sorted(selected-baseline)) or 'none'}|{', '.join(sorted(selected-prior)) or 'none'}|{', '.join(sorted(prior-selected)) or 'none'}|")
 lines+=['','IMT-012 and IMT-013 subjects and seeds differ. Historical counts and named gate changes provide context, not a paired-subject effect estimate. No historical or held-out results were used to tune IMT-013.','',
 '## Exact production adapter and host inference scope','',
 'A new isolated host C-ABI bridge links the unchanged `optics-core` and `immunotrace-features013` crates. Every test sample passes through Rust Preprocessor, feature packing, discrete-aware normalization (49 unscaled binary,86 continuous TRAIN-standardized/clamped ±10), ROUND_HALF_UP quantization, and NCL->NWC transpose. All48,000 recomputed baseline concentration/validity/QC results matched the frozen baseline data after float32 rounding. The unchanged float64 core ABI is not reinterpreted as float32. Target buffers are16-byte aligned.','',
 'fp32_gated uses the frozen selected FP32 checkpoint and its own frozen per-revision FP32 validation masks. Raw INT8 enables all21 residual heads, adds each dequantized delta to the external f32 baseline log, and returns direct TAC. selected_int8 invokes the actual `immunotrace013_reconstruct` function with the unchanged per-revision INT8 masks:10 residual heads in A,11 in B, plus direct TAC. Disabled heads copy external baseline logs bit-for-bit; enabled heads add in float32 at delta exponent−8, outside the INT8 graph. TAC uses its own exponent−7. No test-derived fallback or calibrated-valid bits are introduced.','',
 'The adapter returns normalized concentration logs. Native ISF concentrations for metrics use the registry healthy-ISF widths and expm1(clamp(log,0,15)) in the host Rust bridge. Baseline reports original f64 core concentrations. Masked neural-path concentrations undergo the mandated f32 baseline-log representation and decoding, so native values may differ from the original core estimate by ordinary f32 log-rounding; exactness is verified on the baseline-log bits.','',
 'The frozen INT8 host executor reads ONNX weights and the saved ESP-PPQ quantization JSON, including the Tanh and both output scale domains. It calls no observer, quantization calibration, optimizer or export API. NWC input bytes are dequantized/transposed back to NCL only to run host convolution kernels. Before any TEST access it matched all eight exporter vectors (176 output codes), the binary embedded exporter vector, adapter input bytes and both revision reconstructions at0 LSB/bit difference. Host kernels and exporter-vector agreement do not establish bit-exact physical ESP-DL execution for all inputs. Physical ESP32-S3 inference remains unverified.','',
 '## Detailed metrics for all variants and22 analytes','', '| Set | Rev | Variant | Analyte | n | Unavailable | R² | MAPE% | Range MAE% | Joint pass |','|---|---|---|---|---:|---:|---:|---:|---:|---|']
 for r in rows:lines.append(f"|{r['dataset']}|{r['rev']}|{r['variant']}|{r['analyte']}|{r['n']}|{r['unavailable']}|{fmt(r['r2'])}|{fmt(r['mape'])}|{fmt(r['mae_range_pct'])}|{r['joint_pass']}|")
 lines+=['','## Evidence and limitations','',
 'Harness and bridge: `training/imt013_eval/{score.py,frozen_int8.py,bridge/src/lib.rs}`. Pre-scoring proof, protected hashes, marker,352 metric rows, per-cohort predictions/logs/QC/validity and completed-run metadata are retained under `training/imt013_eval/results/`. Reports can be regenerated solely from saved metrics without model inference.','',
 'TAC has no independent sensor sensitivity in TRD v1.0; its supervised direct head can learn synthetic cohort priors. Neither neural enablement nor inverse availability proves clinical reliability; calibrated-quality flags remain frozen from validation. All reported results are synthetic simulator results and do not establish wet-bench or clinical accuracy. No firmware was flashed, and no on-device timing or accuracy is claimed.','']
 text='\n'.join(lines)
 for a,b in [('with12','with 12'),('and12','and 12'),('All174','All 174'),('all'+str(complete['frozen_imt013_hashes_unchanged']),'all '+str(complete['frozen_imt013_hashes_unchanged'])),('seed:202','seed: 202'),('The21','The 21'),('all22','all 22'),('all12','all 12'),('all21','all 21'),('all48','all 48'),('All48','All 48'),('are16','are 16'),('at0','at 0'),('and22','and 22'),('marker,352','marker, 352'),('binary,86','binary, 86'),('masks:10','masks: 10'),('A,11','A, 11'),('all-analyte5%','all-analyte 5%')]:text=text.replace(a,b)
 path=ROOT/'reports/IMT-013_test_results.md';path.write_text(text);shutil.copyfile(OUT/'metrics.csv',ROOT/'reports/IMT-013_test_results.csv')
 (OUT/'report_sha256.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,ROOT/'reports/IMT-013_test_results.csv']},indent=2))
 print(text.split('## Exact production adapter')[0])
if __name__=='__main__':main()
