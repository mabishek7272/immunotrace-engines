# IMT-010 / IMT-011 hybrid training

Rust owns all forward physics and preprocessing. PyTorch trains a 21-target model. TAC is unavailable. The frozen optics-core source and C ABI header are not edited. The new no_std immunotrace-features crate has an independent C contract in export/immunotrace_features.h.

## Reproduce

From the Cargo workspace root:

```sh
uv venv --python 3.12 training/.venv
uv pip install --python training/.venv/bin/python -r training/requirements-lock.txt
cd training
. .venv/bin/activate
maturin develop --release
python -m pytest tests -q
python -m immunotrace.experiment   # frozen baseline and seed manifests
python -m immunotrace.audit        # 1024/rev sensitivity + repeated Rust noise
python -m immunotrace.train        # residual and direct, at most 20k steps each
# Interrupted runs: python -m immunotrace.train --resume
python -m immunotrace.evaluate
python -m immunotrace.export_model
python -m immunotrace.calibrate
cd ..
uv venv --python 3.12 training/.venv-ppq
uv pip install --python training/.venv-ppq/bin/python -r training/requirements-esp-ppq-lock.txt
training/.venv-ppq/bin/python training/quantize_esp.py
cd training
python -m immunotrace.evaluate   # incorporates verified INT8 simulation outputs
cd ..
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
cargo check -p immunotrace-features --target riscv32imc-unknown-none-elf
```

Do not reuse cached artifacts with different configurations: use a fresh run directory/archive. A batch count must be positive and even. Split seeds occupy disjoint 48-bit namespaces; chunk seeds preserve complete pre/post pairs. The finite patient_id field is synthetic and can collide; it is not used as a subject identity or input feature.

## Transport/configuration

rust-numpy owns contiguous float32 arrays; masks are bool and IDs/flags uint32. Generation, preprocessing and numerical Jacobian work release the GIL. Inputs are copied to Rust-owned vectors before GIL release to prevent concurrent Python mutation. Python equations do not implement optical physics. Only configuration, registry metadata and training-only nuisance state use JSON. `_states` is used exclusively for Rust physics losses and audit perturbations, never as model features.

`generate_batch(n, seed, config)` accepts revision A/B plus scalar or [min,max] overrides: `noise_scale`, `temperature_noise_c` (nonnegative acquired-temperature standard deviation), `gain_drift` (positive multiplier), `absorbance_drift` (AU), `sers_baseline_drift` (source units), `detector_noise_sigma_au` (actual absorbance sigma and declared preprocessing sigma), `hemolysis` (percent), `hsa` (M), `lipemia` (index), `bilirubin` (M), `curcuminoids_uM` (uM). Unknown configuration fields fail. Without explicit detector sigma it is .0015*noise_scale. Fluorescence is recomputed through Rust for the changed absorbance; readout noise scales with noise_scale. Other drifts are applied after optical synthesis to represent acquisition changes.

Preprocessing returns exact inverse estimates and diagnostics; production regularization remains enabled. Sample warning flags are repeated across analytes and do not localize a saturated spot. Conditioned spectra are private in optics-core and return None; raw SERS and public source peak-ratio features feed the model.

## Training protocol

All 128 rows contribute supervised Huber loss in log1p(native_ISF/reference-width) space. Eight deterministic rows estimate the physics loss per step, with nuisance state fixed and Rust central finite-difference VJPs over 21 analytes. This explicit computational approximation changes the physics minibatch size, not its 1/.1/.1 loss weights. Absorbance/fluorescence and complete raw SERS responses are compared directly; public sampled ratios are not treated as exact fitted occupancies. No test information affects checkpoint selection, stopping or per-analyte fallback.

MPS is attempted under deterministic algorithms; an unsupported-op smoke check chooses CPU fallback. Seeds and device are recorded. Numerical bitwise reproducibility is scoped to the pinned device/software environment; it is not a cross-platform guarantee. Checkpoints save model, optimizer, RNG, step and validation stopping state. CSV records each loss term. config.toml holds budget, optimizer, physics rows and weights. The optional sweep entrypoint is OFF; no hyperparameter search is performed for this audit.

## Interpretation and deployment

MAPE and range-normalized MAE must both be below 5% for a joint pass. CSV includes common inverse-valid comparisons plus neural model coverage; missing baseline estimates are counted. TAC is excluded. R² undefined for constant/empty subsets is unavailable.

The static opset-18 ONNX models contain standard Conv, pooling, ReLU, Linear, Concat, Add and Flatten operations. Full model parity is checked on 1,000 validation rows. ESP-PPQ targets ESP32-S3 w8a8 using 2,048 TRAIN-only rows. Desktop ESP-PPQ execution is quantization simulation, not hardware verification. Raw binary size, runtime working-memory estimates and actual device measurement are different gates. Combined deployment of both ablations for a mixed fallback policy may exceed the single-model flash target and must be reported.

All metrics are synthetic results and do not establish wet-bench or clinical accuracy. No physical ESP32-S3 inference latency, allocator high-water mark, or runtime RAM ceiling is established without the dock.

CSV histories can be converted to TensorBoard events after or during a run with `python -m immunotrace.tensorboard_logs`. The optional Optuna script requires explicit `--enable`, an optional Optuna installation, and creates isolated run directories; its objective uses only validation loss. No sweep was run for the reported experiment.

Direct ONNX export omits the unused separate baseline_log argument; baseline estimates remain among its 135 scalar features. The residual graph has three inputs and the direct graph two. Always read `fp32_export.json` input names. The C adapter produces the superset without reinterpreting any float64 ABI structure.

ESP32-S3 exponent validation coarsens an output quantization scale only if it is finer than input_scale × weight_scale for Conv/Gemm/MatMul/Mul. This backend constraint correction uses calibration state only, is recorded per operator, and is checked before export. It may degrade accuracy; final INT8 evaluation reports that degradation.

`preprocess()` also exposes `(N,18)` spot_ratios and an availability mask. The two control spots have no ratio and remain masked. These are public source sampled-peak ratios, not the private template-fit amplitudes used inside the deterministic preprocessor.

Optional sweeps can install `optuna==4.5.0`; do not enable them against this report's frozen test sets. Training TOML weights are configurable; unrelated experimental changes require a fresh run directory.

Exporter reproducibility requires `PYTHONHASHSEED=20261125` and a fixed ESP-PPQ TensorQuantizationConfig ID seed (its pinned implementation otherwise seeds IDs from wall time). The quantization CLI restarts itself with that hash seed and applies the config ID seed. Repeated integration exports were verified byte-for-byte by SHA-256. This is scoped to the pinned local toolchain, not arbitrary future ESP-DL releases.

The conservative model RAM estimate reserves 48 KiB for adapter stack temporaries (the public features helper uses a full source Output), in addition to activation tensors, naive im2col scratch and the 19,056-byte model-input buffer. Original preprocessing cache/measurement storage and the rest of firmware are accounted separately. Default small ESP-IDF task stacks are insufficient for this integration without explicit stack/arena planning; no on-device stack claim is made.

The log-space decoder ceiling of 15 is a numerical overflow safeguard, not a curated physiological or assay upper limit. Both host evaluation and the C adapter use the same decoding contract. Production policies must consume validity/QC and the exported per-revision fallback metadata.

The added CI smoke job runs on Linux CPU; the MPS-specific replay test is skipped there and was exercised separately on the local Apple host. Curated registry/DOCX sources must be present alongside the workspace, as required by the existing build scripts.

ESP-DL uses NWC SERS input `[1,256,18]`, while ONNX/PyTorch and the float feature adapter use NCL `[1,18,256]`. `immunotrace_quantize_features` explicitly transposes and applies signed INT8 symmetric power-of-two ROUND_HALF_UP encoding. `immunotrace_quantized_inputs.h` defines aligned/padded target buffers; per-model input/output exponents are generated in `immunotrace_quantization_profile.h`. Bind model inputs by name, because exporter graph order can differ from ONNX argument order. `immunotrace_decode_quantized_prediction` dequantizes output log values before the common native-unit decoder. No direct byte reinterpretation is used.
