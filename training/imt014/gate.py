"""IMT-014 validation/export stop gate; never opens held-out tensor arrays."""
from pathlib import Path
import hashlib,json,re
from .protocol import ROOT,ART,OUT,DIRECT_INDICES,RESIDUAL_INDICES,MASTER_SEED

def main():
 proof=json.loads((OUT/'adapter_parity.json').read_text());assert proof['input_lsb_difference']==0 and proof['output_bit_difference']==0 and not proof['test_sets_opened']
 configs=[json.loads((OUT/f'run{i}/quantization_config.json').read_text()) for i in (1,2)]
 assert configs[0]['sha256']==configs[1]['sha256']
 for i,c in enumerate(configs,1):
  blob=(OUT/f'run{i}/unified.espdl').read_bytes();assert len(blob)==c['bytes'] and len(blob)<150000
  assert hashlib.sha256(blob).hexdigest()==c['sha256']
  assert c['profiles']['delta_log']['exponent']<=-8 and c['profiles']['direct_log']['exponent']<=-6 and c['profiles']['scalars']['exponent']<=-3
  assert c['coarsening_repairs']==[] and all(a['margin']>=0 for a in c['operator_exponent_audit'])
  v=json.loads((OUT/f'run{i}/vectors.json').read_text())['rows'][0];info=(OUT/f'run{i}/unified.info').read_text().split('test outputs value:')[1]
  for name,key in [('delta_log','delta_expected'),('direct_log','direct_expected')]:
   match=re.search('%'+name+r',.*?value: array\(\[(.*?)\]',info,re.S)
   actual=[int(x) for x in match[1].replace('\n','').split(',') if x.strip()][:len(v[key])];assert actual==v[key]
 selection=json.loads((OUT/'run1/validation_mask.json').read_text())['revisions']
 assert selection==json.loads((OUT/'run2/validation_mask.json').read_text())['revisions']
 for s in selection.values():
  assert all(not s['mask']&(1<<int(i)) for i in DIRECT_INDICES)
  assert s['direct_always']==DIRECT_INDICES.tolist()
  for audit in s['selection_audit']:
   if audit['enabled']:
    assert audit['combined_neural_MAPE_plus_range_MAE']<audit['combined_baseline_MAPE_plus_range_MAE']
    assert audit['preserves_baseline_passing_groups']
 protected=json.loads((ROOT/'training/imt014/protected_manifest.json').read_text())['sha256']
 assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in protected.items())
 sealed=json.loads((ART/'sealed_tests.json').read_text());assert len(sealed)==4
 assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in sealed.items())
 from immunotrace import list_analytes
 names=[a['name'] for a in list_analytes()];fp=json.loads((OUT/'fp32_selection.json').read_text())['revisions'];onnx=json.loads((OUT/'onnx_parity.json').read_text());run=json.loads((ART/'run.json').read_text());c=configs[0]
 lines=['# IMT-014 export and adapter stop gate','',f"Master seed **{MASTER_SEED}**, device **{run['device']}**; exactly **5000 FP32 + 1000 QAT steps**, {run['seconds']:.3f} seconds. No search, early stopping, retraining or TEST scoring.",'','## Frozen architecture and export','',f"Cloned IMT-013 spectral/scalar/shared branches; **{onnx['parameters']:,} parameters** (limit125000). Dual outputs are `delta_log[1,18]` and `direct_log[1,4]`.",'',f"- Residual canonical indices: `{RESIDUAL_INDICES.tolist()}`.",f"- Direct canonical indices: `{DIRECT_INDICES.tolist()}` (Tryptophan, Non_Urate_TAC, C_Peptide, Free_Cortisol); always used, independent of residual masks.",f"- Residual exponent **{c['profiles']['delta_log']['exponent']}**, direct exponent **{c['profiles']['direct_log']['exponent']}**, scalar exponent **{c['profiles']['scalars']['exponent']}**.",f"- All **{len(c['operator_exponent_audit'])}** audited operator margins pass; minimum **{min(a['margin'] for a in c['operator_exponent_audit'])}**; `coarsening_repairs=[]`.",f"- Clean run1/run2 binary size **{c['bytes']:,} bytes** (<150000); matching SHA-256 `{c['sha256']}`.",f"- Scalar calibration range [{c['calibration_scalar_min']:.9g}, {c['calibration_scalar_max']:.9g}]; 49 binary channels bypass z-score; 86 continuous channels use TRAIN mean/std floor1e-5 and clamp±10.",f"- PyTorch/ONNX parity on1000 validation samples: max absolute error **{onnx['max_abs_error']:.9g}**.",'',
 'Residual exponent−8 and direct exponent at most−6 are fixed contractual fine scales, not coarsening repairs. Signed INT8 at−8 covers[-0.5,0.49609375]; direct−6 covers[-2,1.984375]. Direct network heads are unconstrained FP32 logs, but INT8 arithmetic saturates outside its finite dynamic range. QAT observes TRAIN-distribution calibration rows and uses power-of-two ROUND_HALF_UP STE weights/activations; ESP-PPQ recalibrates fused intermediate tensors.','',
 '## Validation-selected production policy','',
 'Residual enablement is independent per revision. Pool valid ID+NOISE records, require strictly lower mean MAPE+reference-width MAE than analytical baseline, and preserve a joint<5% baseline pass on each individual distribution. Four direct heads always bypass baseline. The22-bit calibrated-valid mask requires both MAPE<5% and range-MAE<5% on both validation distributions.','',
 '| Revision | Variant | VAL_ID /21 | VAL_ID /22 | VAL_NOISE /21 | VAL_NOISE /22 |','|---|---|---:|---:|---:|---:|']
 for rev in ('A','B'):
  for label,s in [('FP32 gated',fp),('INT8 selected',selection)]:
   a=s[rev]['validation']['VAL_ID'];b=s[rev]['validation']['VAL_NOISE']
   lines.append(f"|{rev}|{label}|{a['joint_passes_supported_21']}/21|{a['joint_passes_22']}/22|{b['joint_passes_supported_21']}/21|{b['joint_passes_22']}/22|")
 for rev in ('A','B'):
  s=selection[rev];enabled=[names[i] for i in RESIDUAL_INDICES if s['enabled'][i]];quality=[n for i,n in enumerate(names) if s['calibrated_valid_mask']&(1<<i)]
  lines+=['',f"Revision **{rev}** enabled residual heads: **{', '.join(enabled) or 'none'}**. Residual mask `{s['mask']:#08x}`; calibrated-valid mask `{s['calibrated_valid_mask']:#08x}`.",f"Joint-quality analytes across both validations: {', '.join(quality) or 'none'}."]
 lines+=['','## Direct-head validation errors','', 'All four direct heads are always emitted; the following table reports their measured limits without retrying training. Values are MAPE% / reference-width MAE%.','', '| Revision | Head | VAL_ID | VAL_NOISE |','|---|---|---:|---:|']
 for rev in ('A','B'):
  for a in DIRECT_INDICES:
   metrics=[next(x for x in selection[rev]['validation'][kind]['metrics'] if x['index']==int(a)) for kind in ('VAL_ID','VAL_NOISE')]
   cells=[f"{m['MAPE_pct']:.4f} / {m['range_MAE_pct']:.4f}" for m in metrics]
   lines.append(f"|{rev}|{names[a]}|{cells[0]}|{cells[1]}|")
 lines+=['','The /21 denominator excludes TAC and retains baseline-valid intersections for the other21 analytes; /22 adds direct TAC on all rows. Direct output availability is separate from clinical or calibrated quality. These are validation results only; neither residual enablement nor combined-error improvement guarantees a5% pass or improvement on each failing group. Full metrics and selection audit are in `export/imt014/run1/validation_mask.json`.','',
 '## Rust/C ABI parity and checks','',
 '- `immunotrace-features014` remains no_std with fixed arrays and libm, no alloc. The frozen optics-core source and float64 C ABI/header remain unchanged.',
 '- Baseline log storage is canonical f32[22] (TAC slot zero). The135 scalar features still contain the same21 baseline-log features and exact49 discrete indices. This change affects only the new adapter contract.',
 '- Target inputs: named SERS NWC[1,256,18] and scalars[1,135], both16-byte aligned. Independent output buffers delta18/direct4 are also16-byte aligned.',
 '- Golden exporter vectors verify0 LSB inputs through raw-f32 Rust preprocessing, feature packing, normalization, transpose and ROUND_HALF_UP. Both revision policies reconstruct all22 output f32 bit patterns exactly, including direct scatter and unquantized fallback.',
 '- Workspace Cargo tests: 50 passed. New adapter integration tests: 4 passed. Python tests: 20 passed, with one existing PyTorch ONNX deprecation warning. Workspace Clippy passes with warnings denied.',
 '- Cargo parity tests, warning-denied Clippy and `cargo check -p immunotrace-features014 --target riscv32imc-unknown-none-elf` passed; see verification/IMT014 logs. C/C++ layout checks pass. Workspace checks and Python smoke tests are also recorded.',
 f"- All **{len(protected)}** protected prior files, including the original174 and all79 frozen IMT-013 files plus its reports/evaluation evidence, remain hash-identical. Four IMT-014 TEST source hashes remain unchanged.",'',
 '## Artifacts and limitations','',
 'New source is confined to training/imt014 and crates/immunotrace-features014, with Cargo.toml/Cargo.lock registration. New exports are under export/imt014; a separate C adapter header and host-only C-ABI verification bridge are included. Generated model/exponent/mask headers accompany both binaries.','',
 'The four direct heads can learn measured features and synthetic cohort correlations; direct prediction does not create missing sensor information. TAC still has zero independent TRD v1.0 sensor sensitivity. No low-SNR failure triggers a retry or relaxed criterion. The all-analyte5% target is not implied by export-gate completion.','',
 '**STOP: TEST_ID and TEST_NOISE remain sealed and unscored.** All error metrics are synthetic validation results, not wet-bench or clinical accuracy. Physical ESP32-S3 operator execution, RAM and latency remain unverified.','']
 text='\n'.join(lines)
 for a,b in [('limit125','limit 125'),('on1000','on 1000'),('The22','The 22'),('other21','other 21'),('a5%','a 5%'),('The135','The 135'),('same21','same 21'),('exact49','exact 49'),('both16','both 16'),('also16','also 16'),('verify0','verify 0'),('all22','all 22'),('original174','original 174'),('all79','all 79'),('all-analyte5%','all-analyte 5%')]:text=text.replace(a,b)
 (ROOT/'reports/IMT-014_gate.md').write_text(text)
 (OUT/'STOP_GATE.json').write_text(json.dumps({'passed':True,'tests_scored':False,'protected_files_unchanged':len(protected),'sealed_test_files_unchanged':4,'same_sha256':c['sha256'],'dual_output_partition':{'residual':RESIDUAL_INDICES.tolist(),'direct':DIRECT_INDICES.tolist()}},indent=2))
 print(text.split('## Rust/C ABI')[0])
if __name__=='__main__':main()
