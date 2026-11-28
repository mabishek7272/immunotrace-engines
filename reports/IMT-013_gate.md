# IMT-013 export and adapter stop gate

Master seed: **20261127**. Device: **mps**. Fixed budget: **5000 FP32 + 1000 QAT** steps, 815.973 seconds. No test scoring or hyperparameter search.

## Binary and numerical contract

- Parameters: 118,542; ONNX/PyTorch max absolute error: 6.75674528e-07 on 1000 validation rows.
- One binary, 139,584 bytes (<150000); clean run1/run2 SHA-256: `b59cc834525a86de94b9f096698ff6b6661a8e94a88dbb7c01fca038515ffe29`.
- Residual output exponent: -8; scalar exponent: -6; TAC exponent: -7.
- Calibration scalar range: [-9.57930565, 10].
- All 10 audited Conv/Gemm/MatMul/Mul margins nonnegative; minimum 6; coarsening_repairs=[].
- Residual scale is fixed at 2^-8 by the QAT/export contract, not coarsened to repair operators. Signed code127 corresponds to +0.49609375; -128 to -0.5.

The logical output is canonical 22. One exported model has two separately quantized tensors: `delta_log[21]` and `tac_log[1]`. This is necessary because direct TAC log values cannot share the residual scale without clipping. Baseline addition is external float32; no quantized baseline input is deployed. The graph inputs are SERS and 135 scalars, which already include 21 baseline log features.

## Validation-only selection

| Revision | Variant | VAL_ID joint passes (22) | VAL_NOISE joint passes (22) | VAL_ID supported 21 | VAL_NOISE supported 21 |
|---|---|---:|---:|---:|---:|
| A | FP32 | 8 | 5 | 8 | 5 |
| A | INT8 + external baseline | 7 | 4 | 7 | 4 |
| B | FP32 | 7 | 5 | 7 | 5 |
| B | INT8 + external baseline | 7 | 5 | 7 | 5 |

Revision A: supported INT8 heads enabled: **Tryptophan, Insulin, C_Peptide, Free_Cortisol, DHEA_S, Free_Testosterone, IL_6, hs_CRP, MMP_3, Kynurenine**. TAC direct trend head is always returned. `mask_rev_a=0x132fe0`; `calibrated_valid=0x204012`.
Validated joint-quality analytes: Lactate, Uric_Acid, TNF_Alpha, Extracellular_NAD.

Revision B: supported INT8 heads enabled: **Extracellular_GSH, Tryptophan, Insulin, C_Peptide, Free_Cortisol, DHEA_S, Free_Testosterone, IL_6, MMP_3, ALT1_Proxy, Kynurenine**. TAC direct trend head is always returned. `mask_rev_b=0x1a2fe8`; `calibrated_valid=0x204412`.
Validated joint-quality analytes: Lactate, Uric_Acid, DHEA_S, TNF_Alpha, Extracellular_NAD.

A joint pass requires both MAPE<5% and MAE/reference-width<5%. A supported neural head is enabled only when MAPE, MAE and MSE do not exceed the analytical baseline on either validation set for its own revision. This is an aggregate validation guarantee, not an individual-sample or held-out guarantee. Detailed per-analyte metrics and masks are in `export/imt013/run1/validation_mask.json`.

## Rust and preservation evidence

- Workspace Cargo tests: **46 passed**. New adapter integration tests: **4 passed**. Python tests: **19 passed**, with one existing PyTorch ONNX deprecation warning. Workspace Clippy passes with warnings denied.
- `cargo test -p immunotrace-features013 -- --nocapture`: exporter input vectors at 0 LSB; f32 output reconstruction at 0 bit difference for both revision policies; negative half-steps -0.5/-1.5/-2.5 map to 0/-1/-2.
- Both runs’ embedded model exporter output vectors match adapter vectors with 0 LSB difference.
- Named target tensors and all four target buffer addresses have 16-byte alignment. SERS packing explicitly transposes NCL to NWC. Disabled heads copy external f32 baseline logs exactly.
- `cargo clippy -p immunotrace-features013 --all-targets -- -D warnings` and RISC-V bare-metal check: see verification logs. The adapter is no_std, uses libm, fixed arrays and no alloc.
- C and C++ header layout checks pass. The existing float64 optics-core ABI/header remains byte-identical.
- All 174 protected prior source/artifact files (including the 97 IMT-010/011 reference files) remain hash-identical. All four newly sealed TEST files remain hash-identical.

## Changed files and artifacts

- New experiment source: `training/imt013/{protocol,model,train,qat,select,export,quantize,gate}.py`, contract tests and README. Fresh artifacts and logs remain under that folder.
- New no_std adapter: `crates/immunotrace-features013/{Cargo.toml,src/lib.rs,src/scaling.rs,tests/parity.rs}`. Root Cargo.toml and Cargo.lock register the new crate.
- New deployment artifacts: `export/imt013/unified.onnx`, normalization and FP32 selection files, `run1/` and `run2/` ESP-DL binaries/configurations/model headers/exponents/masks/vectors, and the separate C adapter header under `include/`.
- Gate evidence: this report, `export/imt013/STOP_GATE.json`, and `verification/IMT013-*.log`. No prior model, normalization, mask, test artifact or optics-core file was altered.

## Scientific and hardware limits

TAC has zero independent sensor sensitivity in TRD v1.0. Its head is supervised with simulator ground truth and can learn synthetic cohort priors; it does not establish sensor identifiability or clinical validity. Other low-SNR targets receive no retries or relaxed gates. Unset calibrated-quality bits indicate trend-only/unvalidated-quality outputs, even where baseline inverse-validity is set.

QAT uses symmetric power-of-two STE weights/activations and ROUND_HALF_UP; ESP-PPQ recalibrates fused graph scales. Exporter/adapter vector agreement is host verification. Physical ESP32-S3 inference, operator execution, memory allocation and latency are unverified. The previously probed attached board was classic ESP32, not S3.

**STOP: TEST_ID and TEST_NOISE remain sealed and unscored. All reported errors are synthetic validation results, not wet-bench or clinical accuracy.**
