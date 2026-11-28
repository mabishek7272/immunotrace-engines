# IMT-014 bounded hybrid experiment: stop before test scoring

Cloned IMT-013 implementation with exactly four scoped changes: fresh master/split seeds, 18 residual plus 4 direct heads, corresponding fixed-budget training supervision, and pooled validation selection/dual-scale export. No prior datasets, weights, normalization or masks are reused. The original 174 protected files plus all 79 frozen IMT-013 files, its reports and evaluation evidence are hash-protected/read-only in `protected_manifest.json`.

From workspace root, using the existing pinned Python and ESP-PPQ environments:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=20261128 PYTHONPATH=training training/.venv/bin/python -m imt014.protocol
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=20261128 PYTHONPATH=training training/.venv/bin/python -m imt014.train
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=training training/.venv/bin/python -m imt014.select
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=training training/.venv/bin/python -m imt014.export
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=training training/.venv-ppq/bin/python -m imt014.quantize 1
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=training training/.venv-ppq/bin/python -m imt014.quantize 2
cargo test -p immunotrace-features014 -- --nocapture
cargo clippy -p immunotrace-features014 --all-targets -- -D warnings
cargo check -p immunotrace-features014 --target riscv32imc-unknown-none-elf
cargo build --release --manifest-path training/imt014/bridge/Cargo.toml --target-dir target
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=training training/.venv/bin/python -m imt014.verify_adapter
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=training training/.venv/bin/python -m pytest training/tests training/imt014/test_contract.py -q
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=training training/.venv/bin/python -m imt014.gate
```

Master seed 20261128 controls Python/NumPy/PyTorch/ESP-PPQ configuration IDs. Dataset seeds derive from this master with disjoint namespaces 28..33 shifted 48 bits, then subject/chunk offsets. These do not overlap earlier experiments. TRAIN normalization uses 4096 fresh rows; calibration uses 2048 separately seeded TRAIN-distribution rows; VAL_ID and VAL_NOISE each use 2400 records per revision. Four 12000-row TEST arrays are generated, sealed read-only, and refused by `frozen()`; no final-scoring command is provided.

Keep the spectral 18x256 and scalar 135 branch topology from IMT-013. The exact 49 discrete indices 37..46,68..88,117..134 remain binary/unscaled. All 86 continuous channels use TRAIN mean/std floor1e-5 and clamp[-10,10]. No simulator-only phenotype/true-nuisance variables enter NN inputs. The 135 scalars still carry 21 baseline-log context features even though three of those analytes now use direct predictions.

`DIRECT_INDICES=[5,6,8,9]`: Tryptophan, Non_Urate_TAC, C_Peptide, Free_Cortisol. `RESIDUAL_INDICES=[0,1,2,3,4,7,10,11,12,13,14,15,16,17,18,19,20,21]`. The logical model forward scatters outputs into canonical 22. The exported graph emits `delta_log[1,18]=.5*tanh(raw)` and unconstrained FP32 `direct_log[1,4]`. All 22 outputs share the fused measured spectral/EC/redox/baseline-context branches. No NN graph baseline addition is deployed.

Exactly 5000 FP32 steps then 1000 QAT steps, batch 128 with Rust physics sub-batch 8, run on MPS when available. Rev A/B and 50% shifted noise are balanced. Residual supervision averages relative-concentration and reference-width Smooth-L1 errors; direct heads have Smooth-L1 in normalized log space against Rust-generated labels. Rust finite-difference physics terms retain weights 1/.1/.1. No early stop, search or SNR-driven retry occurs. QAT uses power-of-two symmetric INT8 weights/activations and ROUND_HALF_UP STE, with TRAIN-distribution observers; final ESP-PPQ fused scales are calibrated separately.

Residual validation selection pools valid VAL_ID+VAL_NOISE records for each revision, requires a strict decrease in mean MAPE+Range_MAE, and separately prevents breaking any baseline-passing joint 5% group. It does not require each failing group or MSE to improve. Direct heads always run. The calibrated-valid 22-bit quality mask requires both MAPE<5% and range-MAE<5% on both validation distributions. Direct availability/enablement is distinct from that quality flag. /21 metrics exclude TAC and use baseline-valid intersections for other analytes; /22 adds TAC on all records.

Fixed output scale contracts are delta exponent−8 and direct exponent at most−6. The unconstrained FP32 direct outputs are still subject to finite INT8 saturation; this is reported rather than solved through a retry/search. Both clean export runs start from separate ONNX copies because ESP-PPQ simplifies in-place. Any negative Conv/Gemm/MatMul/Mul margin fails; no coarsening repair is applied.

The new Rust adapter stores baseline logs as canonical f32[22], TAC slot zero, while the 135 scalar channels remain unchanged. Both target inputs and both output domains are 16-byte aligned and bound by tensor name. SERS explicitly transposes NCL->NWC; quantization is floor(x/scale+.5), including negative ties. Direct 4 values scatter to canonical indices unconditionally. Enabled residuals add in f32 to external baseline logs; disabled ones copy the original bits. Return values include log concentrations, frozen calibrated-quality mask and original per-sample baseline-valid mask. The original float64 optics-core C ABI/header is untouched; the new adapter has its own C header under export/imt014/include.

The host bridge is for exporter-vector verification only. Cargo tests also verify full raw-f32 preprocessing/packing/input parity, output bit parity, direct scatter, exact fallback, independent revision masks and negative half steps. No physical ESP32-S3 runtime, scratch RAM or latency is verified. TAC has no independent TRD v1.0 sensor signal; direct heads can exploit synthetic priors but do not create missing information. All metrics are synthetic and do not establish clinical or wet-bench accuracy.
