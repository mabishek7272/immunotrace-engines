# IMT-012 export and adapter stop gate

Verified 2026-11-26. **STOP: TEST_ID and TEST_NOISE remain frozen and unscored.** Passing this gate establishes software export/adapter properties and validation fallback behavior, not held-out accuracy or clinical performance.

## Result

- One unified residual network: 118,498 trainable parameters; 5,000 MPS training steps in 447.232 seconds. Supervised batch 128; Rust-physics batch 8; loss weights 1/.1/.1. Fifty percent shifted-noise envelope augmentation, balanced hardware revisions. Checkpoint selection jointly uses VAL_ID and VAL_NOISE for both revisions.
- INT8 model: **139,584 bytes**, below 150,000 B. One deployed binary; no direct/residual model routing.
- Calibration: **2,048** separately seeded TRAIN-mixture rows; scalar minimum **-10.0**, maximum **10.0**. Pre-export range assertion passed.
- Scalar exponent: **-6**, power-of-two step **0.015625**; required <= -3 passed. This is the calibrator's selected exponent, not a claim that every continuous tail value avoids INT8 saturation.
- Exponent audit: minimum margin **6** across audited Conv/Gemm/Mul operations; **zero scale-coarsening repairs**. No scalar-Gemm exponent cascade.
- ONNX parity: maximum absolute error **5.96046448e-07** on 1,000 validation samples, below 1e-4.
- Cargo: **42 workspace tests passed**; four IMT-012 tests passed, Clippy with warnings denied passed, and RISC-V no_std check passed.

## Repeated clean export

Python hash, Python RNG, NumPy, PyTorch and ESP-PPQ configuration-ID seeds are 20261125. The same pinned ESP-PPQ commit/environment from the prior pipeline is reused; old weights/calibration/data are not.

| Run | Bytes | SHA-256 |
|---|---:|---|
|1|139584|`4a33e28390616dfbbc80b3c4e39f1a02d1233a2a8e5184dfc8ad321200f3d19d`|
|2|139584|`4a33e28390616dfbbc80b3c4e39f1a02d1233a2a8e5184dfc8ad321200f3d19d`|

Both byte arrays compare equal, beyond checksum equality. See `export/imt012/run1/quantization_config.json` and run2 for the complete operator audit. Each run emits the `.espdl`, generated model byte header, input/output exponent header, exporter test vectors, and a validation-frozen fallback mask.

## Scalar schema

Exactly **49 discrete** channels bypass z-score and retain 0/1. The remaining **86 continuous** channels use TRAIN-only mean and max(std,1e-5), then clamp to [-10,10]. Feature 79 remains 0 for invalid SHBG rather than -100,000. Full index list:

`37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 117, 118, 119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131, 132, 133, 134`

| Index | Meaning |
|---:|---|
|37|revision A=0 B=1|
|38|QC bubble|
|39|QC hemolysis|
|40|QC volume|
|41|warning TAC unavailable|
|42|warning spot invalid|
|43|warning QC rejection|
|44|warning Mode B saturation|
|45|warning Hb below LOD|
|46|warning Mode B floor|
|68|inverse valid Glucose|
|69|inverse valid Lactate|
|70|inverse valid Beta_Hydroxybutyrate|
|71|inverse valid Extracellular_GSH|
|72|inverse valid Uric_Acid|
|73|inverse valid Tryptophan|
|74|inverse valid Insulin|
|75|inverse valid C_Peptide|
|76|inverse valid Free_Cortisol|
|77|inverse valid DHEA_S|
|78|inverse valid Free_Testosterone|
|79|inverse valid SHBG|
|80|inverse valid IL_6|
|81|inverse valid TNF_Alpha|
|82|inverse valid IL_17A|
|83|inverse valid hs_CRP|
|84|inverse valid MMP_3|
|85|inverse valid Calprotectin_S100A8_A9|
|86|inverse valid ALT1_Proxy|
|87|inverse valid Kynurenine|
|88|inverse valid Extracellular_NAD|
|117|ratio available spot 0|
|118|ratio available spot 1|
|119|ratio available spot 2|
|120|ratio available spot 3|
|121|ratio available spot 4|
|122|ratio available spot 5|
|123|ratio available spot 6|
|124|ratio available spot 7|
|125|ratio available spot 8|
|126|ratio available spot 9|
|127|ratio available spot 10|
|128|ratio available spot 11|
|129|ratio available spot 12|
|130|ratio available spot 13|
|131|ratio available spot 14|
|132|ratio available spot 15|
|133|ratio available spot 16|
|134|ratio available spot 17|

Independent detector saturation and ADC-clipping flags **do not exist in the canonical 135-channel schema**. Channel 44 is Mode B assay saturation; it must not be relabeled as ADC clipping. No nonexistent hardware telemetry was fabricated. QC and available assay warning bits are explicitly audited above.

## Scalar Gemm exponent audit

Margin = output_exponent - input_exponent - weight_exponent. Every audited operator passes without repair.

| Operator | Input exponent | Weight exponent | Output exponent | Margin |
|---|---:|---:|---:|---:|
|/scalar/scalar.0/Gemm|-6|-8|-5|9|
|/scalar/scalar.2/Gemm|-5|-9|-6|8|
|/head/head.0/Gemm|-6|-9|-6|9|
|/head/head.2/Gemm|-6|-9|-5|10|
|/head/head.4/Gemm|-5|-8|-6|7|

## Validation guard and inference policy

FP32 skip gates are selected from {0,.25,.5,.75,1} jointly across four groups (VAL_ID/VAL_NOISE × A/B), requiring no worse MAPE, MAE and MSE than the analytical baseline on matched available estimates. This guard is rechecked on the folded single model. Quantized predictions are checked separately on the same validations. A failed quantized head is masked to the exact external Rust baseline, rather than an INT8-rounded baseline. The frozen mask is common to both revisions.

FP32 nonzero skip gates: 12/21. INT8-enabled neural heads: 5/21; the others retain the exact baseline. This is an aggregate validation non-degradation property, not a pointwise or held-out guarantee. TAC remains unidentifiable and invalid.

## Rust adapter parity

The new `immunotrace-features012` crate is no_std and uses the unchanged optics-core physics/preprocessor ABI. It provides discrete-aware normalization, NCL [1,18,256] -> target NWC [1,256,18], signed power-of-two quantization, named binding descriptors, aligned input/output buffers, and exact baseline fallback.

Cargo output (`verification/IMT-012-parity.log`):

```
8 exporter vectors: 0 LSB difference, NCL->NWC and all scalar/baseline inputs
negative half steps -0.5/-1.5/-2.5 -> 0/-1/-2; 0 LSB
all 49 discrete channels bypass z-score; SHBG 79=0; continuous values bounded [-10,10]
target binding names and input/output 16-byte alignment verified
4 passed; 0 failed
```

Eight independent exporter-library rounding vectors cover 38,112 input values. Tensor names are `sers`, `scalars`, `baseline_log`, `concentration_log`; callers bind by name, not serialized position. Inputs and output have 16-byte alignment; output buffer pads 21 values to 32 bytes. ROUND_HALF_UP uses floor(x+0.5), including negative ties.

## Files and hygiene

New Python modules: `training/imt012/protocol.py`, `model.py`, `train.py`, `select.py`, `export.py`, `quantize.py`, plus README and manifests. New Rust crate: `crates/immunotrace-features012/` with generated TRAIN-only scaling constants and four parity/layout tests. Workspace manifest/lockfile register that crate. New export directory: `export/imt012/`.

All 97 recorded IMT-010/011 artifact files retain their SHA-256 and read-only permissions. New TEST files retain their frozen hashes/read-only permissions. Original optics-core sources and `include/immunotrace_optics.h` were not edited.

No TEST scoring command was run. Physical ESP32-S3 runtime binding, latency and allocator/stack high-water behavior remain unverified; host binding descriptors, C contract and bare-metal compilation are software checks only. Synthetic validation does not establish wet-bench or clinical accuracy.
