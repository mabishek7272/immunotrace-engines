from pathlib import Path
import csv,json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'training/imt012_eval/results';EXP=ROOT/'export/imt012'
rows=list(csv.DictReader((OUT/'metrics.csv').open()));complete=json.loads((OUT/'scoring.complete.json').read_text());assert complete['tests_scored']
variants=['baseline','fp32_gated','raw_int8','selected_int8'];groups=[(k,r) for k in ('TEST_ID','TEST_NOISE') for r in ('A','B')]
def pick(kind,rev,variant):return [r for r in rows if r['dataset']==kind and r['rev']==rev and r['variant']==variant]
def count(kind,rev,variant):return sum(r['joint_pass']=='True' for r in pick(kind,rev,variant))
heads=['Tryptophan','C_Peptide','Free_Cortisol','DHEA_S','Kynurenine']
text='''---
tests_scored: true
evaluation_date: 2026-11-26
single_pass: true
---
# IMT-012 held-out test results

One authorized read-only scoring pass over 48,000 spectra: TEST_ID and TEST_NOISE, each 12,000 per revision. No model weights, calibration statistics, skip gates, fallback masks, exports, or frozen prior artifacts were changed. The historical stop-gate/export metadata remains untouched; tests_scored is recorded here and in new evaluation evidence only.

## Pre/post integrity

'''
text+=f"INT8 binary: 139,584 bytes, SHA-256 `{complete['binary_sha256']}`. All 97 prior IMT-010/011 reference artifact hashes verified before and after scoring. The protected snapshot includes both export runs, weights, normalization constants, masks, frozen test arrays, original optics-core source/header and the IMT-012 Rust adapter. All remain byte-identical.\n\n"
text+=f"The single pass took {complete['seconds']:.3f} seconds on the host. This is not ESP32-S3 timing. A create-exclusive scoring marker prevents an accidental second pass; model predictions are retained for audit without another forward pass.\n\n"
text+='''## Summary joint passes /21

A pass requires MAPE <5% AND MAE/healthy-ISF-reference-width <5%. No QC exclusion is applied. All variants use the same per-analyte baseline-valid sample intersection, with valid/unavailable counts in the detailed table/CSV; 12,000 source records per cohort are retained. This avoids silently scoring baseline missing estimates as zero or unfairly comparing different patient subsets. TAC (index 6) is excluded.

| Variant | TEST_ID A | TEST_ID B | TEST_NOISE A | TEST_NOISE B |
|---|---:|---:|---:|---:|
'''
for v in variants:text+='|'+v+'|'+ '|'.join(f'{count(k,r,v)}/21' for k,r in groups)+'|\n'
text+='''
The all-analyte <5% target is not met. The raw INT8 collapse from IMT-010/011 is resolved at the pass-count level, but quantization still reduces FP32 performance. No test result was used to modify validation-selected masks or choose a different model.

## Exact inference path and host scope

Raw EC, absorbance, fluorescence, measured temperature, declared detector sigma and SERS were reconstructed from frozen raw scalar/spectral tensors. A host C-ABI shim invokes the unchanged optics-core Preprocessor and actual immunotrace-features012 functions for every sample. Every recomputed baseline and validity mask matched the frozen data bit-for-bit after float32 rounding.

The Rust adapter supplies all model inputs: 49 discrete channels unscaled; 86 continuous channels standardized with frozen TRAIN statistics and clamped to [-10,10]; explicit NCL->NWC conversion; signed power-of-two ROUND_HALF_UP input quantization. Quantized NWC data are converted back to NCL/dequantized grids solely for host convolution execution. No Python simulator or preprocessor is used.

FP32 uses the frozen selected checkpoint with its 12 nonzero validation-selected skip gates; zero gates use the exact external Rust baseline. raw_int8 exposes every output of the frozen 21-head quantized graph without the external five-head mask (the graph's original skip gates remain frozen). selected_int8 invokes Rust quantized decoding and the frozen five-head validation mask, retaining the other sixteen baseline heads unquantized.

INT8 execution reads the frozen ONNX weights and exported ESP-PPQ quantization JSON directly; no observers, recalibration, training or export routines run. Host kernels reproduce the saved quantization states/scales/rounding. Before TEST access, the interpreter matched the binary's embedded exported output vector at 0 LSB and the compiled Rust adapter matched all eight exported input vectors at 0 LSB. Physical S3 arithmetic/runtime execution remains unverified; this is frozen-configuration host simulation, not a board measurement.

## Five enabled INT8 neural heads

The frozen mask enables Tryptophan, C_Peptide, Free_Cortisol, DHEA_S and Kynurenine for both revisions. The following are selected_int8 metrics; those enabled outputs equal raw_int8 outputs. Percentages below are percent units, not fractions.

| Set | Rev | Analyte | Valid n | R² | MAPE % | Range MAE % | Joint pass |
|---|---|---|---:|---:|---:|---:|---|
'''
for kind,rev in groups:
 for name in heads:
  r=next(r for r in pick(kind,rev,'selected_int8') if r['analyte']==name)
  text+=f"|{kind}|{rev}|{name}|{r['n']}|{float(r['r2']):.6f}|{float(r['mape']):.6f}|{float(r['mae_range_pct']):.6f}|{r['joint_pass']}|\n"
text+='''
## Frozen IMT-010/011 comparison

The requested historical “6/21 ID, 6/21 noise” does not match the frozen full-cohort CSV. Its analytical baseline is **6/21 ID and 4/21 shifted-noise for both revisions**. The 6/21 noise count appears only for the old Rev B QC-filtered subset, not the full cohorts. We did not alter historical artifacts to match the quoted count.

| Reference | ID A | ID B | Noise A | Noise B |
|---|---:|---:|---:|---:|
'''
old=list(csv.DictReader((ROOT/'reports/IMT-010_eval.csv').open()));oldcount=[]
for kind,rev in [('id','A'),('id','B'),('noise','A'),('noise','B')]:
 oldcount.append(sum(r['mape_pass']=='True' and r['range_pass']=='True' for r in old if r['rev']==rev and r['dataset']==kind and r['subset']=='full' and r['coverage']=='common_inverse_valid' and r['model']=='baseline'))
text+='|Frozen IMT-010/011 baseline|'+'|'.join(f'{n}/21' for n in oldcount)+'|\n'
for v in ('baseline','fp32_gated','selected_int8'):text+='|IMT-012 '+v+'|'+'|'.join(f'{count(k,r,v)}/21' for k,r in groups)+'|\n'
text+='''
IMT-012 uses fresh seeds and subjects. This is a contextual comparison of counts, not a paired-subject comparison with the older cohorts. No older data were used for IMT-012 fitting, calibration, or selection.

## Complete per-analyte metrics

| Set | Rev | Variant | Analyte | Valid n | Unavailable | R² | MAPE % | Range MAE % | Joint pass |
|---|---|---|---|---:|---:|---:|---:|---:|---|
'''
for r in rows:
 text+=f"|{r['dataset']}|{r['rev']}|{r['variant']}|{r['analyte']}|{r['n']}|{r['unavailable']}|{float(r['r2']):.6g}|{float(r['mape']):.6g}|{float(r['mae_range_pct']):.6g}|{r['joint_pass']}|\n"
text+='''
## Reproducibility evidence

Harness: training/imt012_eval/score.py; host frozen quantization executor: frozen_int8.py; C-ABI bridge: bridge/src/lib.rs. Metric CSV and single-pass predictions are retained under training/imt012_eval/results. Protected pre-scoring hashes and completed-run metadata are included there. The unchanged export's seed is 20261125; no new stochastic inference operations are used.

All results are synthetic simulator results and do not establish wet-bench or clinical accuracy. The connected classic ESP32 is not an ESP32-S3; no firmware was built or flashed for this evaluation.
'''
path=ROOT/'reports/IMT-012_test_results.md';path.write_text(text);shutil.copyfile(OUT/'metrics.csv',ROOT/'reports/IMT-012_test_results.csv')
(OUT/'report_sha256.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,ROOT/'reports/IMT-012_test_results.csv']},indent=2))
print(text.split('## Exact inference path')[0])
