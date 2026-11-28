---
tests_scored: true
evaluation_date: 2026-11-26
single_pass: true
---
# IMT-013 held-out test results

One authorized read-only pass scored 48,000 frozen spectra: TEST_ID and TEST_NOISE, each with 12,000 Revision A and 12,000 Revision B records. There was no retraining, recalibration, gate selection or export. Frozen IMT-013 stop-gate/export metadata remains unchanged; tests_scored is recorded only in this new report and new evaluation evidence.

## Integrity and reproducibility

Both frozen binaries remain **139,584 bytes**, SHA-256 `b59cc834525a86de94b9f096698ff6b6661a8e94a88dbb7c01fca038515ffe29`. All 174 protected prior files and all 79 snapshotted IMT-013 files remain byte-identical after scoring, including weights, scaling, per-revision masks, binaries, source and sealed TEST arrays.

Master seed: 20261127; held-out split namespaces and Rust seeds are recorded in the unchanged `training/imt013/artifacts/splits.json`. Inference was deterministic CPU host execution. The single pass took **33.903 seconds**, including per-sample Rust preprocessing, adapter operations, inference, result persistence and final integrity checks. This is not ESP32-S3 latency.

The create-exclusive `training/imt013_eval/results/scoring.started.json` marker was created before opening any held-out tensor arrays. A completed marker and saved predictions prevent needing another forward pass to audit or render results.

## Joint pass counts /21 and /22

A joint pass requires both MAPE<5% and MAE/healthy-ISF-reference-width<5%. No QC filtering is applied. The 21 identifiable heads use the same baseline-valid, finite-prediction sample intersection across all four variants. Per-analyte valid/unavailable counts are retained in the CSV. For all 22 scoring, neural TAC is evaluated on all 12,000 records per cohort; analytical TAC is unavailable (n=0), has no numerical metric and counts as no pass. No missing baseline TAC values are replaced with zeros.

Each IMT-013 cell shows **passes/21; passes/22**. IMT-012 is its frozen selected_int8 /21 reference on different subjects/seeds.

| Variant | TEST_ID A | TEST_ID B | TEST_NOISE A | TEST_NOISE B |
|---|---:|---:|---:|---:|
|baseline|7/21; 7/22|7/21; 7/22|4/21; 4/22|4/21; 4/22|
|fp32_gated|9/21; 9/22|7/21; 7/22|5/21; 5/22|5/21; 5/22|
|raw_int8|8/21; 8/22|7/21; 7/22|6/21; 6/22|5/21; 5/22|
|selected_int8|8/21; 8/22|7/21; 7/22|4/21; 4/22|5/21; 5/22|
|IMT-012 selected_int8 reference|6/21|7/21|4/21|5/21|

The all-analyte 5% target is not met. These test results do not change any validation-selected mask, quality flag, checkpoint or calibration.

## Enabled neural heads: selected_int8 metrics

Cells show **R² / MAPE% / range-normalized MAE%**. **NEW** marks a selected_int8 joint pass where the analytical baseline fails on the same IMT-013 cohort. An unmarked pass was already a baseline pass. TAC is a direct trend head with no analytical comparator. Full precision, sample counts and all variants appear in the CSV.

| Rev | Enabled head | TEST_ID: R² / MAPE% / Range MAE% | TEST_NOISE: R² / MAPE% / Range MAE% | Joint pass ID / noise |
|---|---|---|---|---|
|A|Tryptophan|-76.8764 / 119.6270 / 217.2759|-422.3565 / 269.4730 / 491.8241|FAIL / FAIL|
|A|Non_Urate_TAC|0.0862 / 18.0038 / 26.6614|0.0910 / 18.1609 / 26.8169|FAIL / FAIL|
|A|Insulin|0.9921 / 3.6284 / 9.2900|0.9894 / 4.3250 / 11.2156|FAIL / FAIL|
|A|C_Peptide|0.5007 / 55.0972 / 56.0792|-0.6574 / 104.4208 / 97.9044|FAIL / FAIL|
|A|Free_Cortisol|-6.5989 / 71.1840 / 53.7925|-7.1998 / 74.0029 / 55.4161|FAIL / FAIL|
|A|DHEA_S|0.9884 / 4.2328 / 2.3534 **NEW**|0.9831 / 5.0233 / 2.8423|PASS / FAIL|
|A|Free_Testosterone|0.9806 / 3.4784 / 87.8715|0.9639 / 5.3421 / 128.1250|FAIL / FAIL|
|A|IL_6|0.9718 / 4.1092 / 20.1885|0.9583 / 4.7357 / 24.5133|FAIL / FAIL|
|A|hs_CRP|0.9891 / 53.5832 / 41.0880|0.9792 / 70.4624 / 58.0670|FAIL / FAIL|
|A|MMP_3|0.9603 / 5.2192 / 4.1396|0.9535 / 5.6279 / 4.5850|FAIL / FAIL|
|A|Kynurenine|0.9626 / 9.6623 / 17.0457|0.9489 / 11.6188 / 20.3923|FAIL / FAIL|
|B|Extracellular_GSH|0.4589 / 19.7905 / 18.4541|-0.0790 / 26.0605 / 24.3307|FAIL / FAIL|
|B|Tryptophan|0.0411 / 15.5197 / 28.2456|-1.5504 / 22.7190 / 41.7480|FAIL / FAIL|
|B|Non_Urate_TAC|0.0875 / 17.9795 / 26.7682|0.0881 / 17.8172 / 26.5742|FAIL / FAIL|
|B|Insulin|0.9593 / 5.4097 / 17.0456|0.9491 / 5.8895 / 19.5898|FAIL / FAIL|
|B|C_Peptide|0.8027 / 34.3949 / 37.0438|0.6221 / 49.1900 / 50.3981|FAIL / FAIL|
|B|Free_Cortisol|-0.6491 / 36.7409 / 29.8379|-0.7269 / 37.8282 / 30.4278|FAIL / FAIL|
|B|DHEA_S|0.9933 / 3.1958 / 1.8600|0.9908 / 3.6862 / 2.1402 **NEW**|PASS / PASS|
|B|Free_Testosterone|0.8956 / 7.3613 / 230.2354|0.8937 / 8.6837 / 228.2313|FAIL / FAIL|
|B|IL_6|0.9497 / 5.4927 / 34.1865|0.9448 / 5.6613 / 36.4291|FAIL / FAIL|
|B|MMP_3|0.8729 / 7.3369 / 7.1782|0.8809 / 7.7685 / 7.4493|FAIL / FAIL|
|B|ALT1_Proxy|0.9471 / 4.4759 / 5.6893|0.9359 / 5.0517 / 6.8101|FAIL / FAIL|
|B|Kynurenine|0.9888 / 5.6117 / 9.9052|0.9836 / 6.7484 / 12.0115|FAIL / FAIL|

## Newly crossed gates and contextual IMT-012 comparison

| Cohort | New vs same-cohort analytical baseline | New vs frozen IMT-012 selected_int8 | Lost vs frozen IMT-012 selected_int8 |
|---|---|---|---|
|TEST_ID A|DHEA_S|ALT1_Proxy, DHEA_S|none|
|TEST_ID B|none|none|none|
|TEST_NOISE A|none|none|none|
|TEST_NOISE B|DHEA_S|none|none|

IMT-012 and IMT-013 subjects and seeds differ. Historical counts and named gate changes provide context, not a paired-subject effect estimate. No historical or held-out results were used to tune IMT-013.

## Exact production adapter and host inference scope

A new isolated host C-ABI bridge links the unchanged `optics-core` and `immunotrace-features013` crates. Every test sample passes through Rust Preprocessor, feature packing, discrete-aware normalization (49 unscaled binary, 86 continuous TRAIN-standardized/clamped ±10), ROUND_HALF_UP quantization, and NCL->NWC transpose. All 48,000 recomputed baseline concentration/validity/QC results matched the frozen baseline data after float32 rounding. The unchanged float64 core ABI is not reinterpreted as float32. Target buffers are 16-byte aligned.

fp32_gated uses the frozen selected FP32 checkpoint and its own frozen per-revision FP32 validation masks. Raw INT8 enables all 21 residual heads, adds each dequantized delta to the external f32 baseline log, and returns direct TAC. selected_int8 invokes the actual `immunotrace013_reconstruct` function with the unchanged per-revision INT8 masks: 10 residual heads in A, 11 in B, plus direct TAC. Disabled heads copy external baseline logs bit-for-bit; enabled heads add in float32 at delta exponent−8, outside the INT8 graph. TAC uses its own exponent−7. No test-derived fallback or calibrated-valid bits are introduced.

The adapter returns normalized concentration logs. Native ISF concentrations for metrics use the registry healthy-ISF widths and expm1(clamp(log,0,15)) in the host Rust bridge. Baseline reports original f64 core concentrations. Masked neural-path concentrations undergo the mandated f32 baseline-log representation and decoding, so native values may differ from the original core estimate by ordinary f32 log-rounding; exactness is verified on the baseline-log bits.

The frozen INT8 host executor reads ONNX weights and the saved ESP-PPQ quantization JSON, including the Tanh and both output scale domains. It calls no observer, quantization calibration, optimizer or export API. NWC input bytes are dequantized/transposed back to NCL only to run host convolution kernels. Before any TEST access it matched all eight exporter vectors (176 output codes), the binary embedded exporter vector, adapter input bytes and both revision reconstructions at 0 LSB/bit difference. Host kernels and exporter-vector agreement do not establish bit-exact physical ESP-DL execution for all inputs. Physical ESP32-S3 inference remains unverified.

## Detailed metrics for all variants and 22 analytes

| Set | Rev | Variant | Analyte | n | Unavailable | R² | MAPE% | Range MAE% | Joint pass |
|---|---|---|---|---:|---:|---:|---:|---:|---|
|TEST_ID|A|baseline|Glucose|12000|0|0.9964|1.2920|4.5003|True|
|TEST_ID|A|baseline|Lactate|12000|0|0.9987|1.7407|1.5155|True|
|TEST_ID|A|baseline|Beta_Hydroxybutyrate|12000|0|0.8994|21.7617|7.5589|False|
|TEST_ID|A|baseline|Extracellular_GSH|12000|0|0.9853|3.3726|3.2044|True|
|TEST_ID|A|baseline|Uric_Acid|12000|0|0.9971|1.3208|1.4278|True|
|TEST_ID|A|baseline|Tryptophan|12000|0|-301.0760|256.3599|468.3424|False|
|TEST_ID|A|baseline|Non_Urate_TAC|0|12000|N/A|N/A|N/A|False|
|TEST_ID|A|baseline|Insulin|12000|0|0.9657|4.6550|17.8254|False|
|TEST_ID|A|baseline|C_Peptide|8784|3216|-1.2506|129.4332|122.7525|False|
|TEST_ID|A|baseline|Free_Cortisol|8116|3884|-41.0439|184.5164|138.1719|False|
|TEST_ID|A|baseline|DHEA_S|12000|0|0.9569|8.4899|4.5686|False|
|TEST_ID|A|baseline|Free_Testosterone|12000|0|0.9480|3.9551|124.4671|False|
|TEST_ID|A|baseline|SHBG|11946|54|0.9607|14.5336|4.8596|False|
|TEST_ID|A|baseline|IL_6|12000|0|0.9223|4.6448|37.2942|False|
|TEST_ID|A|baseline|TNF_Alpha|12000|0|0.9993|1.5123|1.6141|True|
|TEST_ID|A|baseline|IL_17A|12000|0|0.9912|3.6472|5.7709|False|
|TEST_ID|A|baseline|hs_CRP|10409|1591|0.9881|78.9227|41.8812|False|
|TEST_ID|A|baseline|MMP_3|12000|0|0.9358|5.4505|5.3214|False|
|TEST_ID|A|baseline|Calprotectin_S100A8_A9|12000|0|0.9880|5.7483|3.8722|False|
|TEST_ID|A|baseline|ALT1_Proxy|12000|0|0.9771|3.7312|4.8375|True|
|TEST_ID|A|baseline|Kynurenine|11943|57|0.8342|22.5627|38.4369|False|
|TEST_ID|A|baseline|Extracellular_NAD|12000|0|0.9972|1.5364|1.0873|True|
|TEST_ID|A|fp32_gated|Glucose|12000|0|0.9964|1.2920|4.5003|True|
|TEST_ID|A|fp32_gated|Lactate|12000|0|0.9987|1.7407|1.5155|True|
|TEST_ID|A|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.8994|21.7617|7.5589|False|
|TEST_ID|A|fp32_gated|Extracellular_GSH|12000|0|0.9853|3.3726|3.2044|True|
|TEST_ID|A|fp32_gated|Uric_Acid|12000|0|0.9971|1.3208|1.4278|True|
|TEST_ID|A|fp32_gated|Tryptophan|12000|0|-76.9013|119.5998|217.2801|False|
|TEST_ID|A|fp32_gated|Non_Urate_TAC|12000|0|0.1600|18.0107|26.1225|False|
|TEST_ID|A|fp32_gated|Insulin|12000|0|0.9955|3.6375|8.4713|False|
|TEST_ID|A|fp32_gated|C_Peptide|8784|3216|0.5063|53.8336|55.6165|False|
|TEST_ID|A|fp32_gated|Free_Cortisol|8116|3884|-6.6053|71.2729|53.7549|False|
|TEST_ID|A|fp32_gated|DHEA_S|12000|0|0.9915|3.5666|1.9619|True|
|TEST_ID|A|fp32_gated|Free_Testosterone|12000|0|0.9480|3.9551|124.4671|False|
|TEST_ID|A|fp32_gated|SHBG|11946|54|0.9607|14.5336|4.8596|False|
|TEST_ID|A|fp32_gated|IL_6|12000|0|0.9907|4.2513|15.3997|False|
|TEST_ID|A|fp32_gated|TNF_Alpha|12000|0|0.9993|1.5123|1.6141|True|
|TEST_ID|A|fp32_gated|IL_17A|12000|0|0.9912|3.6472|5.7709|False|
|TEST_ID|A|fp32_gated|hs_CRP|10409|1591|0.9890|53.5128|41.3048|False|
|TEST_ID|A|fp32_gated|MMP_3|12000|0|0.9624|4.6606|3.8358|True|
|TEST_ID|A|fp32_gated|Calprotectin_S100A8_A9|12000|0|0.9880|5.7483|3.8722|False|
|TEST_ID|A|fp32_gated|ALT1_Proxy|12000|0|0.9771|3.7312|4.8375|True|
|TEST_ID|A|fp32_gated|Kynurenine|11943|57|0.9662|9.2837|16.3645|False|
|TEST_ID|A|fp32_gated|Extracellular_NAD|12000|0|0.9972|1.5364|1.0873|True|
|TEST_ID|A|raw_int8|Glucose|12000|0|0.9958|1.3614|4.7447|True|
|TEST_ID|A|raw_int8|Lactate|12000|0|0.9980|2.0506|1.7791|True|
|TEST_ID|A|raw_int8|Beta_Hydroxybutyrate|12000|0|0.8912|21.8652|7.9254|False|
|TEST_ID|A|raw_int8|Extracellular_GSH|12000|0|0.9496|6.2293|6.2281|False|
|TEST_ID|A|raw_int8|Uric_Acid|12000|0|0.9875|2.4726|2.6388|True|
|TEST_ID|A|raw_int8|Tryptophan|12000|0|-76.8764|119.6270|217.2759|False|
|TEST_ID|A|raw_int8|Non_Urate_TAC|12000|0|0.0862|18.0038|26.6614|False|
|TEST_ID|A|raw_int8|Insulin|12000|0|0.9921|3.6284|9.2900|False|
|TEST_ID|A|raw_int8|C_Peptide|8784|3216|0.5007|55.0972|56.0792|False|
|TEST_ID|A|raw_int8|Free_Cortisol|8116|3884|-6.5989|71.1840|53.7925|False|
|TEST_ID|A|raw_int8|DHEA_S|12000|0|0.9884|4.2328|2.3534|True|
|TEST_ID|A|raw_int8|Free_Testosterone|12000|0|0.9806|3.4784|87.8715|False|
|TEST_ID|A|raw_int8|SHBG|11946|54|0.9584|14.8163|5.0487|False|
|TEST_ID|A|raw_int8|IL_6|12000|0|0.9718|4.1092|20.1885|False|
|TEST_ID|A|raw_int8|TNF_Alpha|12000|0|0.9990|1.8362|1.8388|True|
|TEST_ID|A|raw_int8|IL_17A|12000|0|0.9955|3.7862|4.2223|True|
|TEST_ID|A|raw_int8|hs_CRP|10409|1591|0.9891|53.5832|41.0880|False|
|TEST_ID|A|raw_int8|MMP_3|12000|0|0.9603|5.2192|4.1396|False|
|TEST_ID|A|raw_int8|Calprotectin_S100A8_A9|12000|0|0.9869|5.9596|4.0521|False|
|TEST_ID|A|raw_int8|ALT1_Proxy|12000|0|0.9896|3.8914|3.9301|True|
|TEST_ID|A|raw_int8|Kynurenine|11943|57|0.9626|9.6623|17.0457|False|
|TEST_ID|A|raw_int8|Extracellular_NAD|12000|0|0.9972|1.5364|1.0873|True|
|TEST_ID|A|selected_int8|Glucose|12000|0|0.9964|1.2920|4.5003|True|
|TEST_ID|A|selected_int8|Lactate|12000|0|0.9987|1.7407|1.5155|True|
|TEST_ID|A|selected_int8|Beta_Hydroxybutyrate|12000|0|0.8994|21.7617|7.5589|False|
|TEST_ID|A|selected_int8|Extracellular_GSH|12000|0|0.9853|3.3726|3.2044|True|
|TEST_ID|A|selected_int8|Uric_Acid|12000|0|0.9971|1.3208|1.4278|True|
|TEST_ID|A|selected_int8|Tryptophan|12000|0|-76.8764|119.6270|217.2759|False|
|TEST_ID|A|selected_int8|Non_Urate_TAC|12000|0|0.0862|18.0038|26.6614|False|
|TEST_ID|A|selected_int8|Insulin|12000|0|0.9921|3.6284|9.2900|False|
|TEST_ID|A|selected_int8|C_Peptide|8784|3216|0.5007|55.0972|56.0792|False|
|TEST_ID|A|selected_int8|Free_Cortisol|8116|3884|-6.5989|71.1840|53.7925|False|
|TEST_ID|A|selected_int8|DHEA_S|12000|0|0.9884|4.2328|2.3534|True|
|TEST_ID|A|selected_int8|Free_Testosterone|12000|0|0.9806|3.4784|87.8715|False|
|TEST_ID|A|selected_int8|SHBG|11946|54|0.9607|14.5336|4.8596|False|
|TEST_ID|A|selected_int8|IL_6|12000|0|0.9718|4.1092|20.1885|False|
|TEST_ID|A|selected_int8|TNF_Alpha|12000|0|0.9993|1.5123|1.6141|True|
|TEST_ID|A|selected_int8|IL_17A|12000|0|0.9912|3.6472|5.7709|False|
|TEST_ID|A|selected_int8|hs_CRP|10409|1591|0.9891|53.5832|41.0880|False|
|TEST_ID|A|selected_int8|MMP_3|12000|0|0.9603|5.2192|4.1396|False|
|TEST_ID|A|selected_int8|Calprotectin_S100A8_A9|12000|0|0.9880|5.7483|3.8722|False|
|TEST_ID|A|selected_int8|ALT1_Proxy|12000|0|0.9771|3.7312|4.8375|True|
|TEST_ID|A|selected_int8|Kynurenine|11943|57|0.9626|9.6623|17.0457|False|
|TEST_ID|A|selected_int8|Extracellular_NAD|12000|0|0.9972|1.5364|1.0873|True|
|TEST_ID|B|baseline|Glucose|12000|0|0.9973|1.1209|3.9222|True|
|TEST_ID|B|baseline|Lactate|12000|0|0.9992|1.2826|1.1655|True|
|TEST_ID|B|baseline|Beta_Hydroxybutyrate|12000|0|0.9744|11.1358|3.8197|False|
|TEST_ID|B|baseline|Extracellular_GSH|12000|0|0.1761|24.2987|22.4062|False|
|TEST_ID|B|baseline|Uric_Acid|12000|0|0.9979|1.1348|1.2410|True|
|TEST_ID|B|baseline|Tryptophan|12000|0|-3.5621|32.7045|60.5345|False|
|TEST_ID|B|baseline|Non_Urate_TAC|0|12000|N/A|N/A|N/A|False|
|TEST_ID|B|baseline|Insulin|12000|0|0.8736|6.7963|30.5834|False|
|TEST_ID|B|baseline|C_Peptide|10209|1791|0.4121|66.8476|64.3990|False|
|TEST_ID|B|baseline|Free_Cortisol|9546|2454|-8.7587|90.6020|68.9302|False|
|TEST_ID|B|baseline|DHEA_S|12000|0|0.9836|4.9499|2.8444|True|
|TEST_ID|B|baseline|Free_Testosterone|12000|0|0.6902|10.5387|405.6312|False|
|TEST_ID|B|baseline|SHBG|11999|1|0.9892|7.6412|2.5263|False|
|TEST_ID|B|baseline|IL_6|12000|0|0.8715|6.1834|57.5297|False|
|TEST_ID|B|baseline|TNF_Alpha|12000|0|0.9990|1.3946|1.6656|True|
|TEST_ID|B|baseline|IL_17A|12000|0|0.9768|4.2983|8.6291|False|
|TEST_ID|B|baseline|hs_CRP|11148|852|0.9969|42.0754|22.3196|False|
|TEST_ID|B|baseline|MMP_3|12000|0|0.7880|8.8550|9.4545|False|
|TEST_ID|B|baseline|Calprotectin_S100A8_A9|12000|0|0.9966|3.0160|2.1177|True|
|TEST_ID|B|baseline|ALT1_Proxy|12000|0|0.9127|4.9553|7.2968|False|
|TEST_ID|B|baseline|Kynurenine|11998|2|0.9458|12.7085|22.1823|False|
|TEST_ID|B|baseline|Extracellular_NAD|12000|0|0.9954|1.7909|1.3189|True|
|TEST_ID|B|fp32_gated|Glucose|12000|0|0.9973|1.1209|3.9222|True|
|TEST_ID|B|fp32_gated|Lactate|12000|0|0.9992|1.2826|1.1655|True|
|TEST_ID|B|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.9744|11.1358|3.8197|False|
|TEST_ID|B|fp32_gated|Extracellular_GSH|12000|0|0.4655|19.8068|18.4753|False|
|TEST_ID|B|fp32_gated|Uric_Acid|12000|0|0.9979|1.1348|1.2410|True|
|TEST_ID|B|fp32_gated|Tryptophan|12000|0|0.0452|15.2664|28.1689|False|
|TEST_ID|B|fp32_gated|Non_Urate_TAC|12000|0|0.1688|17.8840|26.1908|False|
|TEST_ID|B|fp32_gated|Insulin|12000|0|0.9815|5.2713|14.3446|False|
|TEST_ID|B|fp32_gated|C_Peptide|10209|1791|0.8043|33.2510|36.9440|False|
|TEST_ID|B|fp32_gated|Free_Cortisol|9546|2454|-0.6088|36.7354|29.4443|False|
|TEST_ID|B|fp32_gated|DHEA_S|12000|0|0.9961|2.3140|1.3722|True|
|TEST_ID|B|fp32_gated|Free_Testosterone|12000|0|0.8955|7.6808|230.5835|False|
|TEST_ID|B|fp32_gated|SHBG|11999|1|0.9892|7.6412|2.5263|False|
|TEST_ID|B|fp32_gated|IL_6|12000|0|0.9672|5.4597|29.6708|False|
|TEST_ID|B|fp32_gated|TNF_Alpha|12000|0|0.9990|1.3946|1.6656|True|
|TEST_ID|B|fp32_gated|IL_17A|12000|0|0.9768|4.2983|8.6291|False|
|TEST_ID|B|fp32_gated|hs_CRP|11148|852|0.9969|42.0754|22.3196|False|
|TEST_ID|B|fp32_gated|MMP_3|12000|0|0.8826|6.8243|6.8480|False|
|TEST_ID|B|fp32_gated|Calprotectin_S100A8_A9|12000|0|0.9966|3.0160|2.1177|True|
|TEST_ID|B|fp32_gated|ALT1_Proxy|12000|0|0.9655|4.3127|5.2164|False|
|TEST_ID|B|fp32_gated|Kynurenine|11998|2|0.9895|5.4986|9.6299|False|
|TEST_ID|B|fp32_gated|Extracellular_NAD|12000|0|0.9954|1.7909|1.3189|True|
|TEST_ID|B|raw_int8|Glucose|12000|0|0.9973|1.1209|3.9222|True|
|TEST_ID|B|raw_int8|Lactate|12000|0|0.9992|1.3114|1.1873|True|
|TEST_ID|B|raw_int8|Beta_Hydroxybutyrate|12000|0|0.9735|11.2754|3.8878|False|
|TEST_ID|B|raw_int8|Extracellular_GSH|12000|0|0.4589|19.7905|18.4541|False|
|TEST_ID|B|raw_int8|Uric_Acid|12000|0|0.9971|1.2150|1.3454|True|
|TEST_ID|B|raw_int8|Tryptophan|12000|0|0.0411|15.5197|28.2456|False|
|TEST_ID|B|raw_int8|Non_Urate_TAC|12000|0|0.0875|17.9795|26.7682|False|
|TEST_ID|B|raw_int8|Insulin|12000|0|0.9593|5.4097|17.0456|False|
|TEST_ID|B|raw_int8|C_Peptide|10209|1791|0.8027|34.3949|37.0438|False|
|TEST_ID|B|raw_int8|Free_Cortisol|9546|2454|-0.6491|36.7409|29.8379|False|
|TEST_ID|B|raw_int8|DHEA_S|12000|0|0.9933|3.1958|1.8600|True|
|TEST_ID|B|raw_int8|Free_Testosterone|12000|0|0.8956|7.3613|230.2354|False|
|TEST_ID|B|raw_int8|SHBG|11999|1|0.9872|8.0391|2.7464|False|
|TEST_ID|B|raw_int8|IL_6|12000|0|0.9497|5.4927|34.1865|False|
|TEST_ID|B|raw_int8|TNF_Alpha|12000|0|0.9990|1.4136|1.6886|True|
|TEST_ID|B|raw_int8|IL_17A|12000|0|0.9875|4.5708|6.2488|False|
|TEST_ID|B|raw_int8|hs_CRP|11148|852|0.9967|35.7065|23.3271|False|
|TEST_ID|B|raw_int8|MMP_3|12000|0|0.8729|7.3369|7.1782|False|
|TEST_ID|B|raw_int8|Calprotectin_S100A8_A9|12000|0|0.9963|3.0693|2.1625|True|
|TEST_ID|B|raw_int8|ALT1_Proxy|12000|0|0.9471|4.4759|5.6893|False|
|TEST_ID|B|raw_int8|Kynurenine|11998|2|0.9888|5.6117|9.9052|False|
|TEST_ID|B|raw_int8|Extracellular_NAD|12000|0|0.9954|1.7909|1.3189|True|
|TEST_ID|B|selected_int8|Glucose|12000|0|0.9973|1.1209|3.9222|True|
|TEST_ID|B|selected_int8|Lactate|12000|0|0.9992|1.2826|1.1655|True|
|TEST_ID|B|selected_int8|Beta_Hydroxybutyrate|12000|0|0.9744|11.1358|3.8197|False|
|TEST_ID|B|selected_int8|Extracellular_GSH|12000|0|0.4589|19.7905|18.4541|False|
|TEST_ID|B|selected_int8|Uric_Acid|12000|0|0.9979|1.1348|1.2410|True|
|TEST_ID|B|selected_int8|Tryptophan|12000|0|0.0411|15.5197|28.2456|False|
|TEST_ID|B|selected_int8|Non_Urate_TAC|12000|0|0.0875|17.9795|26.7682|False|
|TEST_ID|B|selected_int8|Insulin|12000|0|0.9593|5.4097|17.0456|False|
|TEST_ID|B|selected_int8|C_Peptide|10209|1791|0.8027|34.3949|37.0438|False|
|TEST_ID|B|selected_int8|Free_Cortisol|9546|2454|-0.6491|36.7409|29.8379|False|
|TEST_ID|B|selected_int8|DHEA_S|12000|0|0.9933|3.1958|1.8600|True|
|TEST_ID|B|selected_int8|Free_Testosterone|12000|0|0.8956|7.3613|230.2354|False|
|TEST_ID|B|selected_int8|SHBG|11999|1|0.9892|7.6412|2.5263|False|
|TEST_ID|B|selected_int8|IL_6|12000|0|0.9497|5.4927|34.1865|False|
|TEST_ID|B|selected_int8|TNF_Alpha|12000|0|0.9990|1.3946|1.6656|True|
|TEST_ID|B|selected_int8|IL_17A|12000|0|0.9768|4.2983|8.6291|False|
|TEST_ID|B|selected_int8|hs_CRP|11148|852|0.9969|42.0754|22.3196|False|
|TEST_ID|B|selected_int8|MMP_3|12000|0|0.8729|7.3369|7.1782|False|
|TEST_ID|B|selected_int8|Calprotectin_S100A8_A9|12000|0|0.9966|3.0160|2.1177|True|
|TEST_ID|B|selected_int8|ALT1_Proxy|12000|0|0.9471|4.4759|5.6893|False|
|TEST_ID|B|selected_int8|Kynurenine|11998|2|0.9888|5.6117|9.9052|False|
|TEST_ID|B|selected_int8|Extracellular_NAD|12000|0|0.9954|1.7909|1.3189|True|
|TEST_NOISE|A|baseline|Glucose|12000|0|0.9801|3.1386|10.9279|False|
|TEST_NOISE|A|baseline|Lactate|12000|0|0.9939|3.8304|3.3889|True|
|TEST_NOISE|A|baseline|Beta_Hydroxybutyrate|12000|0|0.6934|37.1408|13.0699|False|
|TEST_NOISE|A|baseline|Extracellular_GSH|12000|0|0.9454|6.4584|6.2133|False|
|TEST_NOISE|A|baseline|Uric_Acid|12000|0|0.9846|3.1072|3.3788|True|
|TEST_NOISE|A|baseline|Tryptophan|12000|0|-1351.2617|502.8507|919.5502|False|
|TEST_NOISE|A|baseline|Non_Urate_TAC|0|12000|N/A|N/A|N/A|False|
|TEST_NOISE|A|baseline|Insulin|12000|0|0.9639|4.9936|18.8079|False|
|TEST_NOISE|A|baseline|C_Peptide|7877|4123|-6.2852|238.2636|221.8463|False|
|TEST_NOISE|A|baseline|Free_Cortisol|8064|3936|-43.6734|190.4850|140.8822|False|
|TEST_NOISE|A|baseline|DHEA_S|11998|2|0.9527|8.6800|4.7442|False|
|TEST_NOISE|A|baseline|Free_Testosterone|12000|0|0.9374|5.3942|156.5100|False|
|TEST_NOISE|A|baseline|SHBG|11735|265|0.8866|23.4030|8.2101|False|
|TEST_NOISE|A|baseline|IL_6|12000|0|0.8978|5.1171|39.5732|False|
|TEST_NOISE|A|baseline|TNF_Alpha|12000|0|0.9982|2.2837|2.4586|True|
|TEST_NOISE|A|baseline|IL_17A|12000|0|0.9902|3.9982|6.1097|False|
|TEST_NOISE|A|baseline|hs_CRP|9539|2461|0.9691|135.6526|70.4678|False|
|TEST_NOISE|A|baseline|MMP_3|12000|0|0.9248|5.8313|5.6610|False|
|TEST_NOISE|A|baseline|Calprotectin_S100A8_A9|11990|10|0.9626|9.9803|6.6801|False|
|TEST_NOISE|A|baseline|ALT1_Proxy|12000|0|0.9712|4.0706|5.3770|False|
|TEST_NOISE|A|baseline|Kynurenine|11925|75|0.8233|23.3409|39.6283|False|
|TEST_NOISE|A|baseline|Extracellular_NAD|12000|0|0.9934|2.3151|1.6392|True|
|TEST_NOISE|A|fp32_gated|Glucose|12000|0|0.9801|3.1386|10.9279|False|
|TEST_NOISE|A|fp32_gated|Lactate|12000|0|0.9939|3.8304|3.3889|True|
|TEST_NOISE|A|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.6934|37.1408|13.0699|False|
|TEST_NOISE|A|fp32_gated|Extracellular_GSH|12000|0|0.9454|6.4584|6.2133|False|
|TEST_NOISE|A|fp32_gated|Uric_Acid|12000|0|0.9846|3.1072|3.3788|True|
|TEST_NOISE|A|fp32_gated|Tryptophan|12000|0|-422.3775|269.4786|491.8390|False|
|TEST_NOISE|A|fp32_gated|Non_Urate_TAC|12000|0|0.1705|18.1537|26.1832|False|
|TEST_NOISE|A|fp32_gated|Insulin|12000|0|0.9935|4.5463|10.4103|False|
|TEST_NOISE|A|fp32_gated|C_Peptide|7877|4123|-0.6368|103.5147|97.3417|False|
|TEST_NOISE|A|fp32_gated|Free_Cortisol|8064|3936|-7.1859|74.1062|55.2778|False|
|TEST_NOISE|A|fp32_gated|DHEA_S|11998|2|0.9864|4.4564|2.5273|True|
|TEST_NOISE|A|fp32_gated|Free_Testosterone|12000|0|0.9374|5.3942|156.5100|False|
|TEST_NOISE|A|fp32_gated|SHBG|11735|265|0.8866|23.4030|8.2101|False|
|TEST_NOISE|A|fp32_gated|IL_6|12000|0|0.9857|4.5570|18.8530|False|
|TEST_NOISE|A|fp32_gated|TNF_Alpha|12000|0|0.9982|2.2837|2.4586|True|
|TEST_NOISE|A|fp32_gated|IL_17A|12000|0|0.9902|3.9982|6.1097|False|
|TEST_NOISE|A|fp32_gated|hs_CRP|9539|2461|0.9795|70.1259|57.9017|False|
|TEST_NOISE|A|fp32_gated|MMP_3|12000|0|0.9568|5.1604|4.2982|False|
|TEST_NOISE|A|fp32_gated|Calprotectin_S100A8_A9|11990|10|0.9626|9.9803|6.6801|False|
|TEST_NOISE|A|fp32_gated|ALT1_Proxy|12000|0|0.9712|4.0706|5.3770|False|
|TEST_NOISE|A|fp32_gated|Kynurenine|11925|75|0.9521|11.2954|19.8431|False|
|TEST_NOISE|A|fp32_gated|Extracellular_NAD|12000|0|0.9934|2.3151|1.6392|True|
|TEST_NOISE|A|raw_int8|Glucose|12000|0|0.9812|3.0047|10.4636|False|
|TEST_NOISE|A|raw_int8|Lactate|12000|0|0.9936|4.0295|3.4921|True|
|TEST_NOISE|A|raw_int8|Beta_Hydroxybutyrate|12000|0|0.7059|35.3541|12.9824|False|
|TEST_NOISE|A|raw_int8|Extracellular_GSH|12000|0|0.9215|7.8286|7.6668|False|
|TEST_NOISE|A|raw_int8|Uric_Acid|12000|0|0.9745|4.0616|4.2821|True|
|TEST_NOISE|A|raw_int8|Tryptophan|12000|0|-422.3565|269.4730|491.8241|False|
|TEST_NOISE|A|raw_int8|Non_Urate_TAC|12000|0|0.0910|18.1609|26.8169|False|
|TEST_NOISE|A|raw_int8|Insulin|12000|0|0.9894|4.3250|11.2156|False|
|TEST_NOISE|A|raw_int8|C_Peptide|7877|4123|-0.6574|104.4208|97.9044|False|
|TEST_NOISE|A|raw_int8|Free_Cortisol|8064|3936|-7.1998|74.0029|55.4161|False|
|TEST_NOISE|A|raw_int8|DHEA_S|11998|2|0.9831|5.0233|2.8423|False|
|TEST_NOISE|A|raw_int8|Free_Testosterone|12000|0|0.9639|5.3421|128.1250|False|
|TEST_NOISE|A|raw_int8|SHBG|11735|265|0.8898|22.8858|8.1597|False|
|TEST_NOISE|A|raw_int8|IL_6|12000|0|0.9583|4.7357|24.5133|False|
|TEST_NOISE|A|raw_int8|TNF_Alpha|12000|0|0.9979|3.0724|2.9151|True|
|TEST_NOISE|A|raw_int8|IL_17A|12000|0|0.9941|4.2763|4.9867|True|
|TEST_NOISE|A|raw_int8|hs_CRP|9539|2461|0.9792|70.4624|58.0670|False|
|TEST_NOISE|A|raw_int8|MMP_3|12000|0|0.9535|5.6279|4.5850|False|
|TEST_NOISE|A|raw_int8|Calprotectin_S100A8_A9|11990|10|0.9613|10.0765|6.8096|False|
|TEST_NOISE|A|raw_int8|ALT1_Proxy|12000|0|0.9838|4.3247|4.6821|True|
|TEST_NOISE|A|raw_int8|Kynurenine|11925|75|0.9489|11.6188|20.3923|False|
|TEST_NOISE|A|raw_int8|Extracellular_NAD|12000|0|0.9934|2.3151|1.6392|True|
|TEST_NOISE|A|selected_int8|Glucose|12000|0|0.9801|3.1386|10.9279|False|
|TEST_NOISE|A|selected_int8|Lactate|12000|0|0.9939|3.8304|3.3889|True|
|TEST_NOISE|A|selected_int8|Beta_Hydroxybutyrate|12000|0|0.6934|37.1408|13.0699|False|
|TEST_NOISE|A|selected_int8|Extracellular_GSH|12000|0|0.9454|6.4584|6.2133|False|
|TEST_NOISE|A|selected_int8|Uric_Acid|12000|0|0.9846|3.1072|3.3788|True|
|TEST_NOISE|A|selected_int8|Tryptophan|12000|0|-422.3565|269.4730|491.8241|False|
|TEST_NOISE|A|selected_int8|Non_Urate_TAC|12000|0|0.0910|18.1609|26.8169|False|
|TEST_NOISE|A|selected_int8|Insulin|12000|0|0.9894|4.3250|11.2156|False|
|TEST_NOISE|A|selected_int8|C_Peptide|7877|4123|-0.6574|104.4208|97.9044|False|
|TEST_NOISE|A|selected_int8|Free_Cortisol|8064|3936|-7.1998|74.0029|55.4161|False|
|TEST_NOISE|A|selected_int8|DHEA_S|11998|2|0.9831|5.0233|2.8423|False|
|TEST_NOISE|A|selected_int8|Free_Testosterone|12000|0|0.9639|5.3421|128.1250|False|
|TEST_NOISE|A|selected_int8|SHBG|11735|265|0.8866|23.4030|8.2101|False|
|TEST_NOISE|A|selected_int8|IL_6|12000|0|0.9583|4.7357|24.5133|False|
|TEST_NOISE|A|selected_int8|TNF_Alpha|12000|0|0.9982|2.2837|2.4586|True|
|TEST_NOISE|A|selected_int8|IL_17A|12000|0|0.9902|3.9982|6.1097|False|
|TEST_NOISE|A|selected_int8|hs_CRP|9539|2461|0.9792|70.4624|58.0670|False|
|TEST_NOISE|A|selected_int8|MMP_3|12000|0|0.9535|5.6279|4.5850|False|
|TEST_NOISE|A|selected_int8|Calprotectin_S100A8_A9|11990|10|0.9626|9.9803|6.6801|False|
|TEST_NOISE|A|selected_int8|ALT1_Proxy|12000|0|0.9712|4.0706|5.3770|False|
|TEST_NOISE|A|selected_int8|Kynurenine|11925|75|0.9489|11.6188|20.3923|False|
|TEST_NOISE|A|selected_int8|Extracellular_NAD|12000|0|0.9934|2.3151|1.6392|True|
|TEST_NOISE|B|baseline|Glucose|12000|0|0.9832|2.9246|10.2680|False|
|TEST_NOISE|B|baseline|Lactate|12000|0|0.9952|3.1475|2.9197|True|
|TEST_NOISE|B|baseline|Beta_Hydroxybutyrate|12000|0|0.9174|20.2416|6.8938|False|
|TEST_NOISE|B|baseline|Extracellular_GSH|12000|0|-0.7359|34.1960|31.8658|False|
|TEST_NOISE|B|baseline|Uric_Acid|12000|0|0.9870|2.9075|3.2031|True|
|TEST_NOISE|B|baseline|Tryptophan|12000|0|-12.1363|55.8320|103.4845|False|
|TEST_NOISE|B|baseline|Non_Urate_TAC|0|12000|N/A|N/A|N/A|False|
|TEST_NOISE|B|baseline|Insulin|12000|0|0.8632|7.1306|31.7671|False|
|TEST_NOISE|B|baseline|C_Peptide|9045|2955|-0.6971|114.8773|109.6868|False|
|TEST_NOISE|B|baseline|Free_Cortisol|9475|2525|-9.2545|94.7120|70.8041|False|
|TEST_NOISE|B|baseline|DHEA_S|12000|0|0.9820|5.2434|2.9762|False|
|TEST_NOISE|B|baseline|Free_Testosterone|12000|0|0.6998|10.9593|388.5271|False|
|TEST_NOISE|B|baseline|SHBG|11979|21|0.9689|12.9859|4.2925|False|
|TEST_NOISE|B|baseline|IL_6|12000|0|0.8683|6.3108|56.2188|False|
|TEST_NOISE|B|baseline|TNF_Alpha|12000|0|0.9973|2.0828|2.5929|True|
|TEST_NOISE|B|baseline|IL_17A|12000|0|0.9726|4.5620|8.9079|False|
|TEST_NOISE|B|baseline|hs_CRP|10473|1527|0.9916|69.6032|37.8419|False|
|TEST_NOISE|B|baseline|MMP_3|12000|0|0.8081|9.0463|9.4888|False|
|TEST_NOISE|B|baseline|Calprotectin_S100A8_A9|12000|0|0.9897|5.1549|3.5106|False|
|TEST_NOISE|B|baseline|ALT1_Proxy|12000|0|0.8978|5.3401|8.4130|False|
|TEST_NOISE|B|baseline|Kynurenine|11996|4|0.9414|13.2565|22.9797|False|
|TEST_NOISE|B|baseline|Extracellular_NAD|12000|0|0.9871|2.9326|2.2010|True|
|TEST_NOISE|B|fp32_gated|Glucose|12000|0|0.9832|2.9246|10.2680|False|
|TEST_NOISE|B|fp32_gated|Lactate|12000|0|0.9952|3.1475|2.9197|True|
|TEST_NOISE|B|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.9174|20.2416|6.8938|False|
|TEST_NOISE|B|fp32_gated|Extracellular_GSH|12000|0|-0.0550|25.9951|24.2572|False|
|TEST_NOISE|B|fp32_gated|Uric_Acid|12000|0|0.9870|2.9075|3.2031|True|
|TEST_NOISE|B|fp32_gated|Tryptophan|12000|0|-1.5567|22.5902|41.8202|False|
|TEST_NOISE|B|fp32_gated|Non_Urate_TAC|12000|0|0.1701|17.7408|25.9783|False|
|TEST_NOISE|B|fp32_gated|Insulin|12000|0|0.9764|5.7866|16.5585|False|
|TEST_NOISE|B|fp32_gated|C_Peptide|9045|2955|0.6267|47.8880|50.0665|False|
|TEST_NOISE|B|fp32_gated|Free_Cortisol|9475|2525|-0.6857|37.8017|30.0005|False|
|TEST_NOISE|B|fp32_gated|DHEA_S|12000|0|0.9939|2.9011|1.7153|True|
|TEST_NOISE|B|fp32_gated|Free_Testosterone|12000|0|0.8938|8.8510|228.1004|False|
|TEST_NOISE|B|fp32_gated|SHBG|11979|21|0.9689|12.9859|4.2925|False|
|TEST_NOISE|B|fp32_gated|IL_6|12000|0|0.9626|5.7278|31.8502|False|
|TEST_NOISE|B|fp32_gated|TNF_Alpha|12000|0|0.9973|2.0828|2.5929|True|
|TEST_NOISE|B|fp32_gated|IL_17A|12000|0|0.9726|4.5620|8.9079|False|
|TEST_NOISE|B|fp32_gated|hs_CRP|10473|1527|0.9916|69.6032|37.8419|False|
|TEST_NOISE|B|fp32_gated|MMP_3|12000|0|0.8894|7.3157|7.1504|False|
|TEST_NOISE|B|fp32_gated|Calprotectin_S100A8_A9|12000|0|0.9897|5.1549|3.5106|False|
|TEST_NOISE|B|fp32_gated|ALT1_Proxy|12000|0|0.9554|4.9407|6.3152|False|
|TEST_NOISE|B|fp32_gated|Kynurenine|11996|4|0.9845|6.6337|11.7249|False|
|TEST_NOISE|B|fp32_gated|Extracellular_NAD|12000|0|0.9871|2.9326|2.2010|True|
|TEST_NOISE|B|raw_int8|Glucose|12000|0|0.9832|2.9278|10.2777|False|
|TEST_NOISE|B|raw_int8|Lactate|12000|0|0.9949|3.2690|3.0109|True|
|TEST_NOISE|B|raw_int8|Beta_Hydroxybutyrate|12000|0|0.9172|20.0356|6.9236|False|
|TEST_NOISE|B|raw_int8|Extracellular_GSH|12000|0|-0.0790|26.0605|24.3307|False|
|TEST_NOISE|B|raw_int8|Uric_Acid|12000|0|0.9858|2.9888|3.3046|True|
|TEST_NOISE|B|raw_int8|Tryptophan|12000|0|-1.5504|22.7190|41.7480|False|
|TEST_NOISE|B|raw_int8|Non_Urate_TAC|12000|0|0.0881|17.8172|26.5742|False|
|TEST_NOISE|B|raw_int8|Insulin|12000|0|0.9491|5.8895|19.5898|False|
|TEST_NOISE|B|raw_int8|C_Peptide|9045|2955|0.6221|49.1900|50.3981|False|
|TEST_NOISE|B|raw_int8|Free_Cortisol|9475|2525|-0.7269|37.8282|30.4278|False|
|TEST_NOISE|B|raw_int8|DHEA_S|12000|0|0.9908|3.6862|2.1402|True|
|TEST_NOISE|B|raw_int8|Free_Testosterone|12000|0|0.8937|8.6837|228.2313|False|
|TEST_NOISE|B|raw_int8|SHBG|11979|21|0.9663|13.3093|4.5210|False|
|TEST_NOISE|B|raw_int8|IL_6|12000|0|0.9448|5.6613|36.4291|False|
|TEST_NOISE|B|raw_int8|TNF_Alpha|12000|0|0.9973|2.2460|2.6872|True|
|TEST_NOISE|B|raw_int8|IL_17A|12000|0|0.9842|5.0680|6.9027|False|
|TEST_NOISE|B|raw_int8|hs_CRP|10473|1527|0.9920|49.6795|37.3954|False|
|TEST_NOISE|B|raw_int8|MMP_3|12000|0|0.8809|7.7685|7.4493|False|
|TEST_NOISE|B|raw_int8|Calprotectin_S100A8_A9|12000|0|0.9884|5.3476|3.7037|False|
|TEST_NOISE|B|raw_int8|ALT1_Proxy|12000|0|0.9359|5.0517|6.8101|False|
|TEST_NOISE|B|raw_int8|Kynurenine|11996|4|0.9836|6.7484|12.0115|False|
|TEST_NOISE|B|raw_int8|Extracellular_NAD|12000|0|0.9871|2.9326|2.2010|True|
|TEST_NOISE|B|selected_int8|Glucose|12000|0|0.9832|2.9246|10.2680|False|
|TEST_NOISE|B|selected_int8|Lactate|12000|0|0.9952|3.1475|2.9197|True|
|TEST_NOISE|B|selected_int8|Beta_Hydroxybutyrate|12000|0|0.9174|20.2416|6.8938|False|
|TEST_NOISE|B|selected_int8|Extracellular_GSH|12000|0|-0.0790|26.0605|24.3307|False|
|TEST_NOISE|B|selected_int8|Uric_Acid|12000|0|0.9870|2.9075|3.2031|True|
|TEST_NOISE|B|selected_int8|Tryptophan|12000|0|-1.5504|22.7190|41.7480|False|
|TEST_NOISE|B|selected_int8|Non_Urate_TAC|12000|0|0.0881|17.8172|26.5742|False|
|TEST_NOISE|B|selected_int8|Insulin|12000|0|0.9491|5.8895|19.5898|False|
|TEST_NOISE|B|selected_int8|C_Peptide|9045|2955|0.6221|49.1900|50.3981|False|
|TEST_NOISE|B|selected_int8|Free_Cortisol|9475|2525|-0.7269|37.8282|30.4278|False|
|TEST_NOISE|B|selected_int8|DHEA_S|12000|0|0.9908|3.6862|2.1402|True|
|TEST_NOISE|B|selected_int8|Free_Testosterone|12000|0|0.8937|8.6837|228.2313|False|
|TEST_NOISE|B|selected_int8|SHBG|11979|21|0.9689|12.9859|4.2925|False|
|TEST_NOISE|B|selected_int8|IL_6|12000|0|0.9448|5.6613|36.4291|False|
|TEST_NOISE|B|selected_int8|TNF_Alpha|12000|0|0.9973|2.0828|2.5929|True|
|TEST_NOISE|B|selected_int8|IL_17A|12000|0|0.9726|4.5620|8.9079|False|
|TEST_NOISE|B|selected_int8|hs_CRP|10473|1527|0.9916|69.6032|37.8419|False|
|TEST_NOISE|B|selected_int8|MMP_3|12000|0|0.8809|7.7685|7.4493|False|
|TEST_NOISE|B|selected_int8|Calprotectin_S100A8_A9|12000|0|0.9897|5.1549|3.5106|False|
|TEST_NOISE|B|selected_int8|ALT1_Proxy|12000|0|0.9359|5.0517|6.8101|False|
|TEST_NOISE|B|selected_int8|Kynurenine|11996|4|0.9836|6.7484|12.0115|False|
|TEST_NOISE|B|selected_int8|Extracellular_NAD|12000|0|0.9871|2.9326|2.2010|True|

## Evidence and limitations

Harness and bridge: `training/imt013_eval/{score.py,frozen_int8.py,bridge/src/lib.rs}`. Pre-scoring proof, protected hashes, marker, 352 metric rows, per-cohort predictions/logs/QC/validity and completed-run metadata are retained under `training/imt013_eval/results/`. Reports can be regenerated solely from saved metrics without model inference.

TAC has no independent sensor sensitivity in TRD v1.0; its supervised direct head can learn synthetic cohort priors. Neither neural enablement nor inverse availability proves clinical reliability; calibrated-quality flags remain frozen from validation. All reported results are synthetic simulator results and do not establish wet-bench or clinical accuracy. No firmware was flashed, and no on-device timing or accuracy is claimed.
