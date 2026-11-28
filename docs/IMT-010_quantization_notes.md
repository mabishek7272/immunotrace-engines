# IMT-010 INT8 calibration findings

The experiment is frozen before neural test scoring. Calibration uses only separately seeded TRAIN-distribution samples. No test metric informs the findings or export corrections below.

## Observed scalar dynamic-range limitation

Scalar feature 79 is the inverse-validity flag for SHBG. It was constant in the 1,024-row train-only normalization pool: mean 1 and standard-deviation floor 1e-5. A later rare invalid estimate therefore standardizes to -100,000. The 2,048-row TRAIN calibration pool contains that case. Its scalar tensor range is -100,000 to approximately 33.62. ESP32-S3 per-tensor activation quantization must cover that range, sacrificing resolution for common scalar features.

This is a software normalization/calibration limitation. It must not be misrepresented as a biological or sensor-information limit. This run retains its frozen normalization and reports the resulting raw INT8 metrics and validation-selected fallback. A future experiment should give categorical/binary features explicit fixed scaling and use sufficiently representative continuous-feature normalization. It requires a new training/validation run and a fresh held-out protocol; the current test sets must not become tuning sets.

## Backend exponent constraint

The pinned ESP-PPQ exporter diagnoses an unsupported ESP32-S3 arithmetic shift if output_exponent < input_exponent + weight_exponent for Conv/Gemm/MatMul/Mul. The export script checks the calibrated graph and coarsens only violating output scales until all constraints pass. Every change is recorded in quantization_config.json. This is a backend compatibility correction, not accuracy tuning. Its potentially substantial degradation is measured explicitly.

## Export determinism

Python hash randomization changes serializer order. The pinned ESP-PPQ implementation also seeds quantization configuration IDs from wall time. The CLI fixes PYTHONHASHSEED, Python/NumPy/PyTorch RNG seeds and the configuration-ID seed to 20261125. Two repeated integration exports then matched byte-for-byte by SHA-256.

## Target input contract

The exporter changes Conv1d input from ONNX NCL [1,18,256] to ESP-DL NWC [1,256,18]. The separate no_std adapter transposes explicitly and applies symmetric power-of-two signed INT8 quantization with ROUND_HALF_UP. All target tensors start at 16-byte boundaries. Generated per-model exponent headers and test vectors accompany the binaries. Runtime inputs must be bound by name. The original optics-core float64 C ABI remains unchanged.

All execution evidence is desktop simulation/cross-compilation. Physical ESP32-S3 inference, runtime allocator scratch, stack high-water memory and latency remain unverified.
