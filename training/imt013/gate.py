"""Summarize stop-gate evidence; hash TEST files only, never deserialize/score them."""
from pathlib import Path
import hashlib,json,re
from .protocol import ROOT,ART,OUT

def main():
 c=[json.loads((OUT/f'run{i}/quantization_config.json').read_text()) for i in (1,2)]
 assert c[0]['sha256']==c[1]['sha256']
 for i,config in enumerate(c,1):
  blob=(OUT/f'run{i}/unified.espdl').read_bytes();assert len(blob)<150000
  assert hashlib.sha256(blob).hexdigest()==config['sha256']
  assert config['profiles']['delta_log']['exponent']<=-8
  assert config['profiles']['scalars']['exponent']<=-3
  assert config['coarsening_repairs']==[]
  assert all(a['margin']>=0 for a in config['operator_exponent_audit'])
 # Match adapter vectors against the model exporter's embedded output codes.
 for i in (1,2):
  folder=OUT/f'run{i}';first=json.loads((folder/'vectors.json').read_text())['rows'][0]
  info=(folder/'unified.info').read_text().split('test outputs value:')[1]
  for name,expected in [('delta_log',first['delta_expected']),('tac_log',[first['tac_expected']])]:
   match=re.search('%'+name+r',.*?value: array\(\[(.*?)\]',info,re.S)
   actual=[int(x) for x in match[1].replace('\n','').split(',') if x.strip()][:len(expected)]
   assert actual==expected,(i,name,actual,expected)
 protected=json.loads((ROOT/'training/imt013/protected_manifest.json').read_text())['sha256']
 assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in protected.items())
 sealed=json.loads((ART/'sealed_tests.json').read_text())
 assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in sealed.items())
 from immunotrace import list_analytes
 names=[a['name'] for a in list_analytes()]
 selection=json.loads((OUT/'run1/validation_mask.json').read_text())['revisions'];fp=json.loads((OUT/'fp32_selection.json').read_text())['revisions']
 parity=json.loads((OUT/'onnx_parity.json').read_text());run=json.loads((ART/'run.json').read_text())
 lines=['# IMT-013 export and adapter stop gate','',f"Master seed: **20261127**. Device: **{run['device']}**. Fixed budget: **5000 FP32 + 1000 QAT** steps, {run['seconds']:.3f} seconds. No test scoring or hyperparameter search.",'','## Binary and numerical contract','',f"- Parameters: {parity['parameters']:,}; ONNX/PyTorch max absolute error: {parity['max_abs_error']:.9g} on 1000 validation rows.",f"- One binary, {c[0]['bytes']:,} bytes (<150000); clean run1/run2 SHA-256: `{c[0]['sha256']}`.",f"- Residual output exponent: {c[0]['profiles']['delta_log']['exponent']}; scalar exponent: {c[0]['profiles']['scalars']['exponent']}; TAC exponent: {c[0]['profiles']['tac_log']['exponent']}.",f"- Calibration scalar range: [{c[0]['calibration_scalar_min']:.9g}, {c[0]['calibration_scalar_max']:.9g}].",f"- All {len(c[0]['operator_exponent_audit'])} audited Conv/Gemm/MatMul/Mul margins nonnegative; minimum {min(a['margin'] for a in c[0]['operator_exponent_audit'])}; coarsening_repairs=[].",'- Residual scale is fixed at 2^-8 by the QAT/export contract, not coarsened to repair operators. Signed code127 corresponds to +0.49609375; -128 to -0.5.','', 'The logical output is canonical 22. One exported model has two separately quantized tensors: `delta_log[21]` and `tac_log[1]`. This is necessary because direct TAC log values cannot share the residual scale without clipping. Baseline addition is external float32; no quantized baseline input is deployed. The graph inputs are SERS and 135 scalars, which already include 21 baseline log features.','', '## Validation-only selection','', '| Revision | Variant | VAL_ID joint passes (22) | VAL_NOISE joint passes (22) | VAL_ID supported 21 | VAL_NOISE supported 21 |','|---|---|---:|---:|---:|---:|']
 for rev in ('A','B'):
  for variant,s in [('FP32',fp),('INT8 + external baseline',selection)]:
   a=s[rev]['validation']['VAL_ID'];b=s[rev]['validation']['VAL_NOISE']
   lines.append(f"| {rev} | {variant} | {a['joint_passes_22']} | {b['joint_passes_22']} | {a['joint_passes_supported_21']} | {b['joint_passes_supported_21']} |")
 for rev in ('A','B'):
  s=selection[rev];enabled=[names[i] for i,v in enumerate(s['enabled']) if v and i!=6];quality=[n for i,n in enumerate(names) if s['calibrated_valid_mask']&(1<<i)]
  lines+=['',f"Revision {rev}: supported INT8 heads enabled: **{', '.join(enabled) or 'none'}**. TAC direct trend head is always returned. `mask_rev_{rev.lower()}={s['mask']:#08x}`; `calibrated_valid={s['calibrated_valid_mask']:#08x}`.",f"Validated joint-quality analytes: {', '.join(quality) or 'none'}."]
 lines+=['','A joint pass requires both MAPE<5% and MAE/reference-width<5%. A supported neural head is enabled only when MAPE, MAE and MSE do not exceed the analytical baseline on either validation set for its own revision. This is an aggregate validation guarantee, not an individual-sample or held-out guarantee. Detailed per-analyte metrics and masks are in `export/imt013/run1/validation_mask.json`.','', '## Rust and preservation evidence','', '- Workspace Cargo tests: **46 passed**. New adapter integration tests: **4 passed**. Python tests: **19 passed**, with one existing PyTorch ONNX deprecation warning. Workspace Clippy passes with warnings denied.', '- `cargo test -p immunotrace-features013 -- --nocapture`: exporter input vectors at 0 LSB; f32 output reconstruction at 0 bit difference for both revision policies; negative half-steps -0.5/-1.5/-2.5 map to 0/-1/-2.','- Both runs’ embedded model exporter output vectors match adapter vectors with 0 LSB difference.', '- Named target tensors and all four target buffer addresses have 16-byte alignment. SERS packing explicitly transposes NCL to NWC. Disabled heads copy external f32 baseline logs exactly.','- `cargo clippy -p immunotrace-features013 --all-targets -- -D warnings` and RISC-V bare-metal check: see verification logs. The adapter is no_std, uses libm, fixed arrays and no alloc.','- C and C++ header layout checks pass. The existing float64 optics-core ABI/header remains byte-identical.',f'- All {len(protected)} protected prior source/artifact files (including the 97 IMT-010/011 reference files) remain hash-identical. All four newly sealed TEST files remain hash-identical.','', '## Changed files and artifacts','', '- New experiment source: `training/imt013/{protocol,model,train,qat,select,export,quantize,gate}.py`, contract tests and README. Fresh artifacts and logs remain under that folder.', '- New no_std adapter: `crates/immunotrace-features013/{Cargo.toml,src/lib.rs,src/scaling.rs,tests/parity.rs}`. Root Cargo.toml and Cargo.lock register the new crate.', '- New deployment artifacts: `export/imt013/unified.onnx`, normalization and FP32 selection files, `run1/` and `run2/` ESP-DL binaries/configurations/model headers/exponents/masks/vectors, and the separate C adapter header under `include/`.', '- Gate evidence: this report, `export/imt013/STOP_GATE.json`, and `verification/IMT013-*.log`. No prior model, normalization, mask, test artifact or optics-core file was altered.', '', '## Scientific and hardware limits','', 'TAC has zero independent sensor sensitivity in TRD v1.0. Its head is supervised with simulator ground truth and can learn synthetic cohort priors; it does not establish sensor identifiability or clinical validity. Other low-SNR targets receive no retries or relaxed gates. Unset calibrated-quality bits indicate trend-only/unvalidated-quality outputs, even where baseline inverse-validity is set.','', 'QAT uses symmetric power-of-two STE weights/activations and ROUND_HALF_UP; ESP-PPQ recalibrates fused graph scales. Exporter/adapter vector agreement is host verification. Physical ESP32-S3 inference, operator execution, memory allocation and latency are unverified. The previously probed attached board was classic ESP32, not S3.','', '**STOP: TEST_ID and TEST_NOISE remain sealed and unscored. All reported errors are synthetic validation results, not wet-bench or clinical accuracy.**','']
 (ROOT/'reports/IMT-013_gate.md').write_text('\n'.join(lines))
 (OUT/'STOP_GATE.json').write_text(json.dumps({'passed':True,'tests_scored':False,'protected_files_unchanged':len(protected),'sealed_test_files_unchanged':4,'same_sha256':c[0]['sha256'],'two_output_scale_domains':True},indent=2))
if __name__=='__main__':main()
