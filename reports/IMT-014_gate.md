# IMT-014 export and adapter stop gate

Master seed **20261128**, device **mps**; exactly **5000 FP32 + 1000 QAT steps**, 600.844 seconds. No search, early stopping, retraining or TEST scoring.

## Frozen architecture and export

Cloned IMT-013 spectral/scalar/shared branches; **118,542 parameters** (limit 125000). Dual outputs are `delta_log[1,18]` and `direct_log[1,4]`.

- Residual canonical indices: `[0, 1, 2, 3, 4, 7, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]`.
- Direct canonical indices: `[5, 6, 8, 9]` (Tryptophan, Non_Urate_TAC, C_Peptide, Free_Cortisol); always used, independent of residual masks.
- Residual exponent **-8**, direct exponent **-6**, scalar exponent **-6**.
- All **10** audited operator margins pass; minimum **6**; `coarsening_repairs=[]`.
- Clean run1/run2 binary size **139,584 bytes** (<150000); matching SHA-256 `fb74929988c5687c83a94cf1450a6902d41d2d76fabd074a4f4d4f7d12d5d8b3`.
- Scalar calibration range [-10, 10]; 49 binary channels bypass z-score; 86 continuous channels use TRAIN mean/std floor1e-5 and clamp±10.
- PyTorch/ONNX parity on 1000 validation samples: max absolute error **3.57627869e-07**.

Residual exponent−8 and direct exponent at most−6 are fixed contractual fine scales, not coarsening repairs. Signed INT8 at−8 covers[-0.5,0.49609375]; direct−6 covers[-2,1.984375]. Direct network heads are unconstrained FP32 logs, but INT8 arithmetic saturates outside its finite dynamic range. QAT observes TRAIN-distribution calibration rows and uses power-of-two ROUND_HALF_UP STE weights/activations; ESP-PPQ recalibrates fused intermediate tensors.

## Validation-selected production policy

Residual enablement is independent per revision. Pool valid ID+NOISE records, require strictly lower mean MAPE+reference-width MAE than analytical baseline, and preserve a joint<5% baseline pass on each individual distribution. Four direct heads always bypass baseline. The 22-bit calibrated-valid mask requires both MAPE<5% and range-MAE<5% on both validation distributions.

| Revision | Variant | VAL_ID /21 | VAL_ID /22 | VAL_NOISE /21 | VAL_NOISE /22 |
|---|---|---:|---:|---:|---:|
|A|FP32 gated|10/21|10/22|8/21|8/22|
|A|INT8 selected|10/21|10/22|7/21|7/22|
|B|FP32 gated|8/21|8/22|6/21|6/22|
|B|INT8 selected|8/21|8/22|5/21|5/22|

Revision **A** enabled residual heads: **Beta_Hydroxybutyrate, Insulin, DHEA_S, Free_Testosterone, SHBG, IL_6, IL_17A, hs_CRP, MMP_3, ALT1_Proxy, Kynurenine**. Residual mask `0x1bbc84`; calibrated-valid mask `0x28c412`.
Joint-quality analytes across both validations: Lactate, Uric_Acid, DHEA_S, TNF_Alpha, IL_17A, ALT1_Proxy, Extracellular_NAD.

Revision **B** enabled residual heads: **Glucose, Extracellular_GSH, Insulin, DHEA_S, Free_Testosterone, IL_6, IL_17A, hs_CRP, MMP_3, ALT1_Proxy, Kynurenine**. Residual mask `0x1bac89`; calibrated-valid mask `0x204412`.
Joint-quality analytes across both validations: Lactate, Uric_Acid, DHEA_S, TNF_Alpha, Extracellular_NAD.

## Direct-head validation errors

All four direct heads are always emitted; the following table reports their measured limits without retrying training. Values are MAPE% / reference-width MAE%.

| Revision | Head | VAL_ID | VAL_NOISE |
|---|---|---:|---:|
|A|Tryptophan|13.3843 / 24.8266|13.9146 / 25.7637|
|A|Non_Urate_TAC|18.2979 / 27.3676|17.9722 / 27.0155|
|A|C_Peptide|32.8459 / 35.1632|36.1115 / 38.3140|
|A|Free_Cortisol|35.0381 / 24.8099|33.4999 / 24.8971|
|B|Tryptophan|13.6691 / 24.9954|13.1730 / 24.5706|
|B|Non_Urate_TAC|18.1196 / 26.6638|17.9678 / 26.5173|
|B|C_Peptide|30.6542 / 32.3764|34.5441 / 36.5740|
|B|Free_Cortisol|30.4726 / 23.0912|33.8028 / 24.6261|

The /21 denominator excludes TAC and retains baseline-valid intersections for the other 21 analytes; /22 adds direct TAC on all rows. Direct output availability is separate from clinical or calibrated quality. These are validation results only; neither residual enablement nor combined-error improvement guarantees a 5% pass or improvement on each failing group. Full metrics and selection audit are in `export/imt014/run1/validation_mask.json`.

## Rust/C ABI parity and checks

- `immunotrace-features014` remains no_std with fixed arrays and libm, no alloc. The frozen optics-core source and float64 C ABI/header remain unchanged.
- Baseline log storage is canonical f32[22] (TAC slot zero). The 135 scalar features still contain the same 21 baseline-log features and exact 49 discrete indices. This change affects only the new adapter contract.
- Target inputs: named SERS NWC[1,256,18] and scalars[1,135], both 16-byte aligned. Independent output buffers delta18/direct4 are also 16-byte aligned.
- Golden exporter vectors verify 0 LSB inputs through raw-f32 Rust preprocessing, feature packing, normalization, transpose and ROUND_HALF_UP. Both revision policies reconstruct all 22 output f32 bit patterns exactly, including direct scatter and unquantized fallback.
- Workspace Cargo tests: 50 passed. New adapter integration tests: 4 passed. Python tests: 20 passed, with one existing PyTorch ONNX deprecation warning. Workspace Clippy passes with warnings denied.
- Cargo parity tests, warning-denied Clippy and `cargo check -p immunotrace-features014 --target riscv32imc-unknown-none-elf` passed; see verification/IMT014 logs. C/C++ layout checks pass. Workspace checks and Python smoke tests are also recorded.
- All **276** protected prior files, including the original 174 and all 79 frozen IMT-013 files plus its reports/evaluation evidence, remain hash-identical. Four IMT-014 TEST source hashes remain unchanged.

## Artifacts and limitations

New source is confined to training/imt014 and crates/immunotrace-features014, with Cargo.toml/Cargo.lock registration. New exports are under export/imt014; a separate C adapter header and host-only C-ABI verification bridge are included. Generated model/exponent/mask headers accompany both binaries.

The four direct heads can learn measured features and synthetic cohort correlations; direct prediction does not create missing sensor information. TAC still has zero independent TRD v1.0 sensor sensitivity. No low-SNR failure triggers a retry or relaxed criterion. The all-analyte 5% target is not implied by export-gate completion.

**STOP: TEST_ID and TEST_NOISE remain sealed and unscored.** All error metrics are synthetic validation results, not wet-bench or clinical accuracy. Physical ESP32-S3 operator execution, RAM and latency remain unverified.
