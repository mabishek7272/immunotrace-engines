# IMT-013 bounded experiment and export gate

IMT-012 source is cloned; its data, normalization, checkpoints, masks, exports and reports stay read-only references. `protected_manifest.json` records prior bytes. Do not run IMT-012 preparation/export or change optics-core / its C ABI header.

From `training/`, using the existing pinned environments:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=20261127 .venv/bin/python -m imt013.protocol
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=20261127 .venv/bin/python -m imt013.train
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m imt013.select
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m imt013.export
PYTHONDONTWRITEBYTECODE=1 .venv-ppq/bin/python -m imt013.quantize 1
PYTHONDONTWRITEBYTECODE=1 .venv-ppq/bin/python -m imt013.quantize 2
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests imt013/test_contract.py
```

From workspace root:

```sh
cargo test -p immunotrace-features013 -- --nocapture
cargo clippy -p immunotrace-features013 --all-targets -- -D warnings
cargo check -p immunotrace-features013 --target riscv32imc-unknown-none-elf
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
```

Master seed is 20261127 for Python, NumPy, PyTorch and ESP-PPQ configuration IDs. Rust dataset seeds derive from this master plus disjoint split namespaces 22..27 shifted by 48 bits. TRAIN normalization uses 4096 fresh rows. Calibration uses 2048 separately seeded TRAIN-distribution rows; validation is 2400 rows per revision per distribution. Four 12000-row TEST files are generated, sealed read-only and refused by `frozen()`. No TEST scoring command is provided.

Exactly 5000 FP32 training steps are followed by 1000 QAT steps on MPS when available, batch128 and Rust physics sub-batch8. The 50/50 noise augmentation and 1/.1/.1 supervised/optical/SERS term weights are retained. Supervision combines relative and reference-width Smooth-L1 plus direct TAC supervision. No search, early stopping, re-training or test-based selection occurs. QAT uses STE weight/activation fake quantization, symmetric per-tensor power-of-two scales and floor(x/scale+.5) rounding; activation observers use only the TRAIN-distribution calibration pool. ESP-PPQ separately calibrates fused graph tensors, so numerical QAT format parity is not a claim of identical intermediate scales.

The branches retain 18x256 SERS and 135 scalar inputs, including EC/redox and baseline features. All 49 binary channels (37..46,68..88,117..134) bypass normalization. All 86 continuous channels use TRAIN mean/std floor1e-5 and clamp ±10. No latent phenotype or true nuisance variable enters model features.

The logical network output is canonical22: bounded `.5*tanh(raw)` residuals for21 analytes and direct normalized TAC log at index6. **The one deployed binary has two output tensors/scales**, `delta_log[1,21]` (canonical order omitting6, contractual scale2^-8) and `tac_log[1,1]`. Signed INT8 at2^-8 cannot represent TAC log>127/256; assigning it the residual scale would silently clip TAC. Inputs are `sers[1,256,18]` NWC after export and `scalars[1,135]`. Baseline logs remain external unquantized f32 and are not runtime NN inputs; baseline log features are already present in scalar positions47..67.

Rust `immunotrace013_reconstruct` adds residuals in f32 only for enabled heads, otherwise copies original baseline logs exactly. It always dequantizes the direct TAC head and returns a canonical22 log vector, per-sample baseline-valid bits and revision-specific calibrated-quality bits. The TAC baseline bit stays clear. Validation-quality flags describe measured synthetic validation error, not clinical validity. TAC has zero independent sensor sensitivity in TRDv1.0; direct predictions can use cohort priors and are trend-only unless independently established.

Masks are selected independently per revision on both VAL_ID and VAL_NOISE, requiring MAPE/MAE/MSE no worse than baseline before enabling supported neural heads. The calibrated-quality mask requires both MAPE<5% and reference-width MAE<5% on both validations. INT8 masks are reselected using actual ESP-PPQ quantized validation outputs. No requirements are relaxed for low-SNR analytes.

All tensor buffers are16-byte aligned and named at binding time. Adapter tests consume exporter-produced rounding/transposition vectors and output float32 bit patterns; these are host parity checks, not physical ESP32-S3 execution. The connected board observed previously is classic ESP32, not S3. Physical S3 runtime, scratch RAM and latency remain unverified.

After verifying the Cargo logs and two matching exports, run `.venv/bin/python -m imt013.gate` from training/ to regenerate `reports/IMT-013_gate.md`. This gate checks binary/manifest integrity and does not load or score sealed TEST tensors.
