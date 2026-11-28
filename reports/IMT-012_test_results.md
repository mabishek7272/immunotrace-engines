---
tests_scored: true
evaluation_date: 2026-11-26
single_pass: true
---
# IMT-012 held-out test results

One authorized read-only scoring pass over 48,000 spectra: TEST_ID and TEST_NOISE, each 12,000 per revision. No model weights, calibration statistics, skip gates, fallback masks, exports, or frozen prior artifacts were changed. The historical stop-gate/export metadata remains untouched; tests_scored is recorded here and in new evaluation evidence only.

## Pre/post integrity

INT8 binary: 139,584 bytes, SHA-256 `4a33e28390616dfbbc80b3c4e39f1a02d1233a2a8e5184dfc8ad321200f3d19d`. All 97 prior IMT-010/011 reference artifact hashes verified before and after scoring. The protected snapshot includes both export runs, weights, normalization constants, masks, frozen test arrays, original optics-core source/header and the IMT-012 Rust adapter. All remain byte-identical.

The single pass took 31.327 seconds on the host. This is not ESP32-S3 timing. A create-exclusive scoring marker prevents an accidental second pass; model predictions are retained for audit without another forward pass.

## Summary joint passes /21

A pass requires MAPE <5% AND MAE/healthy-ISF-reference-width <5%. No QC exclusion is applied. All variants use the same per-analyte baseline-valid sample intersection, with valid/unavailable counts in the detailed table/CSV; 12,000 source records per cohort are retained. This avoids silently scoring baseline missing estimates as zero or unfairly comparing different patient subsets. TAC (index 6) is excluded.

| Variant | TEST_ID A | TEST_ID B | TEST_NOISE A | TEST_NOISE B |
|---|---:|---:|---:|---:|
|baseline|6/21|6/21|4/21|4/21|
|fp32_gated|10/21|7/21|6/21|5/21|
|raw_int8|6/21|6/21|4/21|5/21|
|selected_int8|6/21|7/21|4/21|5/21|

The all-analyte <5% target is not met. The raw INT8 collapse from IMT-010/011 is resolved at the pass-count level, but quantization still reduces FP32 performance. No test result was used to modify validation-selected masks or choose a different model.

## Exact inference path and host scope

Raw EC, absorbance, fluorescence, measured temperature, declared detector sigma and SERS were reconstructed from frozen raw scalar/spectral tensors. A host C-ABI shim invokes the unchanged optics-core Preprocessor and actual immunotrace-features012 functions for every sample. Every recomputed baseline and validity mask matched the frozen data bit-for-bit after float32 rounding.

The Rust adapter supplies all model inputs: 49 discrete channels unscaled; 86 continuous channels standardized with frozen TRAIN statistics and clamped to [-10,10]; explicit NCL->NWC conversion; signed power-of-two ROUND_HALF_UP input quantization. Quantized NWC data are converted back to NCL/dequantized grids solely for host convolution execution. No Python simulator or preprocessor is used.

FP32 uses the frozen selected checkpoint with its 12 nonzero validation-selected skip gates; zero gates use the exact external Rust baseline. raw_int8 exposes every output of the frozen 21-head quantized graph without the external five-head mask (the graph's original skip gates remain frozen). selected_int8 invokes Rust quantized decoding and the frozen five-head validation mask, retaining the other sixteen baseline heads unquantized.

INT8 execution reads the frozen ONNX weights and exported ESP-PPQ quantization JSON directly; no observers, recalibration, training or export routines run. Host kernels reproduce the saved quantization states/scales/rounding. Before TEST access, the interpreter matched the binary's embedded exported output vector at 0 LSB and the compiled Rust adapter matched all eight exported input vectors at 0 LSB. Physical S3 arithmetic/runtime execution remains unverified; this is frozen-configuration host simulation, not a board measurement.

## Five enabled INT8 neural heads

The frozen mask enables Tryptophan, C_Peptide, Free_Cortisol, DHEA_S and Kynurenine for both revisions. The following are selected_int8 metrics; those enabled outputs equal raw_int8 outputs. Percentages below are percent units, not fractions.

| Set | Rev | Analyte | Valid n | R² | MAPE % | Range MAE % | Joint pass |
|---|---|---|---:|---:|---:|---:|---|
|TEST_ID|A|Tryptophan|12000|-0.080093|17.404712|30.904556|False|
|TEST_ID|A|C_Peptide|8823|0.761471|41.316349|41.630924|False|
|TEST_ID|A|Free_Cortisol|8054|-0.166877|34.904684|26.718746|False|
|TEST_ID|A|DHEA_S|12000|0.981598|5.544433|2.985808|False|
|TEST_ID|A|Kynurenine|11925|0.950952|11.611984|19.552088|False|
|TEST_ID|B|Tryptophan|12000|0.300731|13.554923|25.379724|False|
|TEST_ID|B|C_Peptide|10239|0.820622|37.820797|35.584172|False|
|TEST_ID|B|Free_Cortisol|9579|0.068739|32.052140|24.104184|False|
|TEST_ID|B|DHEA_S|12000|0.988473|4.250199|2.448525|True|
|TEST_ID|B|Kynurenine|11997|0.980860|6.903800|12.415973|False|
|TEST_NOISE|A|Tryptophan|12000|-3.293892|27.372187|49.684838|False|
|TEST_NOISE|A|C_Peptide|7942|0.691454|45.354478|46.487668|False|
|TEST_NOISE|A|Free_Cortisol|8021|-0.187860|35.759986|26.986255|False|
|TEST_NOISE|A|DHEA_S|11999|0.970545|6.744840|3.771319|False|
|TEST_NOISE|A|Kynurenine|11928|0.940370|13.192888|22.322411|False|
|TEST_NOISE|B|Tryptophan|12000|0.010678|16.466077|30.460552|False|
|TEST_NOISE|B|C_Peptide|9148|0.753410|44.293622|42.472782|False|
|TEST_NOISE|B|Free_Cortisol|9403|0.037161|32.323742|24.425101|False|
|TEST_NOISE|B|DHEA_S|12000|0.985867|4.739293|2.694882|True|
|TEST_NOISE|B|Kynurenine|12000|0.977977|7.667521|13.573510|False|

## Frozen IMT-010/011 comparison

The requested historical “6/21 ID, 6/21 noise” does not match the frozen full-cohort CSV. Its analytical baseline is **6/21 ID and 4/21 shifted-noise for both revisions**. The 6/21 noise count appears only for the old Rev B QC-filtered subset, not the full cohorts. We did not alter historical artifacts to match the quoted count.

| Reference | ID A | ID B | Noise A | Noise B |
|---|---:|---:|---:|---:|
|Frozen IMT-010/011 baseline|6/21|6/21|4/21|4/21|
|IMT-012 baseline|6/21|6/21|4/21|4/21|
|IMT-012 fp32_gated|10/21|7/21|6/21|5/21|
|IMT-012 selected_int8|6/21|7/21|4/21|5/21|

IMT-012 uses fresh seeds and subjects. This is a contextual comparison of counts, not a paired-subject comparison with the older cohorts. No older data were used for IMT-012 fitting, calibration, or selection.

## Complete per-analyte metrics

| Set | Rev | Variant | Analyte | Valid n | Unavailable | R² | MAPE % | Range MAE % | Joint pass |
|---|---|---|---|---:|---:|---:|---:|---:|---|
|TEST_ID|A|baseline|Glucose|12000|0|0.996591|1.26274|4.429|True|
|TEST_ID|A|baseline|Lactate|12000|0|0.998837|1.74438|1.51023|True|
|TEST_ID|A|baseline|Beta_Hydroxybutyrate|12000|0|0.899286|21.8567|7.56568|False|
|TEST_ID|A|baseline|Extracellular_GSH|12000|0|0.984717|3.45216|3.28394|True|
|TEST_ID|A|baseline|Uric_Acid|12000|0|0.997144|1.31063|1.41991|True|
|TEST_ID|A|baseline|Tryptophan|12000|0|-297.979|253.03|464.961|False|
|TEST_ID|A|baseline|Insulin|12000|0|0.967351|4.63129|17.7877|False|
|TEST_ID|A|baseline|C_Peptide|8823|3177|-1.21515|132.542|123.7|False|
|TEST_ID|A|baseline|Free_Cortisol|8054|3946|-42.613|187.235|138.804|False|
|TEST_ID|A|baseline|DHEA_S|12000|0|0.954876|8.74029|4.6679|False|
|TEST_ID|A|baseline|Free_Testosterone|12000|0|0.949535|4.03744|129.639|False|
|TEST_ID|A|baseline|SHBG|11942|58|0.960203|14.9839|4.87734|False|
|TEST_ID|A|baseline|IL_6|12000|0|0.918997|4.70356|38.4476|False|
|TEST_ID|A|baseline|TNF_Alpha|12000|0|0.999298|1.47537|1.53046|True|
|TEST_ID|A|baseline|IL_17A|12000|0|0.990687|3.65201|6.05729|False|
|TEST_ID|A|baseline|hs_CRP|10368|1632|0.989386|78.8572|41.9897|False|
|TEST_ID|A|baseline|MMP_3|12000|0|0.922535|5.50511|5.41012|False|
|TEST_ID|A|baseline|Calprotectin_S100A8_A9|11999|1|0.987786|5.81512|3.91633|False|
|TEST_ID|A|baseline|ALT1_Proxy|12000|0|0.972706|3.76313|5.05479|False|
|TEST_ID|A|baseline|Kynurenine|11925|75|0.829016|23.0173|39.2424|False|
|TEST_ID|A|baseline|Extracellular_NAD|12000|0|0.997253|1.50174|1.05024|True|
|TEST_ID|A|fp32_gated|Glucose|12000|0|0.996591|1.26274|4.429|True|
|TEST_ID|A|fp32_gated|Lactate|12000|0|0.998837|1.74438|1.51023|True|
|TEST_ID|A|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.903779|21.4417|7.39515|False|
|TEST_ID|A|fp32_gated|Extracellular_GSH|12000|0|0.984717|3.45216|3.28394|True|
|TEST_ID|A|fp32_gated|Uric_Acid|12000|0|0.997144|1.31063|1.41991|True|
|TEST_ID|A|fp32_gated|Tryptophan|12000|0|0.207792|15.4524|27.8444|False|
|TEST_ID|A|fp32_gated|Insulin|12000|0|0.979006|3.97379|13.0003|False|
|TEST_ID|A|fp32_gated|C_Peptide|8823|3177|0.776754|37.1696|39.8313|False|
|TEST_ID|A|fp32_gated|Free_Cortisol|8054|3946|-0.0226984|33.5423|25.5782|False|
|TEST_ID|A|fp32_gated|DHEA_S|12000|0|0.990288|3.73884|2.04557|True|
|TEST_ID|A|fp32_gated|Free_Testosterone|12000|0|0.949535|4.03744|129.639|False|
|TEST_ID|A|fp32_gated|SHBG|11942|58|0.962523|14.6198|4.74105|False|
|TEST_ID|A|fp32_gated|IL_6|12000|0|0.937503|4.53979|30.8519|False|
|TEST_ID|A|fp32_gated|TNF_Alpha|12000|0|0.999298|1.47537|1.53046|True|
|TEST_ID|A|fp32_gated|IL_17A|12000|0|0.993166|2.75307|4.65706|True|
|TEST_ID|A|fp32_gated|hs_CRP|10368|1632|0.989386|78.8572|41.9897|False|
|TEST_ID|A|fp32_gated|MMP_3|12000|0|0.94462|4.80892|4.31537|True|
|TEST_ID|A|fp32_gated|Calprotectin_S100A8_A9|11999|1|0.987786|5.81512|3.91633|False|
|TEST_ID|A|fp32_gated|ALT1_Proxy|12000|0|0.978861|2.59851|3.62429|True|
|TEST_ID|A|fp32_gated|Kynurenine|11925|75|0.957864|10.8924|18.2255|False|
|TEST_ID|A|fp32_gated|Extracellular_NAD|12000|0|0.997253|1.50174|1.05024|True|
|TEST_ID|A|raw_int8|Glucose|12000|0|0.994788|1.58995|5.5602|False|
|TEST_ID|A|raw_int8|Lactate|12000|0|0.997928|2.4737|2.10474|True|
|TEST_ID|A|raw_int8|Beta_Hydroxybutyrate|12000|0|0.894981|22.3288|7.83655|False|
|TEST_ID|A|raw_int8|Extracellular_GSH|12000|0|0.981623|3.79625|3.6433|True|
|TEST_ID|A|raw_int8|Uric_Acid|12000|0|0.994274|1.97282|2.10108|True|
|TEST_ID|A|raw_int8|Tryptophan|12000|0|-0.0800926|17.4047|30.9046|False|
|TEST_ID|A|raw_int8|Insulin|12000|0|0.978567|5.2103|14.6964|False|
|TEST_ID|A|raw_int8|C_Peptide|8823|3177|0.761471|41.3163|41.6309|False|
|TEST_ID|A|raw_int8|Free_Cortisol|8054|3946|-0.166877|34.9047|26.7187|False|
|TEST_ID|A|raw_int8|DHEA_S|12000|0|0.981598|5.54443|2.98581|False|
|TEST_ID|A|raw_int8|Free_Testosterone|12000|0|0.950296|4.851|128.584|False|
|TEST_ID|A|raw_int8|SHBG|11942|58|0.9536|16.3941|5.39151|False|
|TEST_ID|A|raw_int8|IL_6|12000|0|0.95383|5.63002|30.7797|False|
|TEST_ID|A|raw_int8|TNF_Alpha|12000|0|0.998995|2.64173|2.18101|True|
|TEST_ID|A|raw_int8|IL_17A|12000|0|0.9922|4.86679|5.80474|False|
|TEST_ID|A|raw_int8|hs_CRP|10368|1632|0.989216|78.8653|42.3601|False|
|TEST_ID|A|raw_int8|MMP_3|12000|0|0.943471|7.16442|5.24563|False|
|TEST_ID|A|raw_int8|Calprotectin_S100A8_A9|11999|1|0.986466|6.11487|4.16485|False|
|TEST_ID|A|raw_int8|ALT1_Proxy|12000|0|0.976674|3.81815|4.60081|True|
|TEST_ID|A|raw_int8|Kynurenine|11925|75|0.950952|11.612|19.5521|False|
|TEST_ID|A|raw_int8|Extracellular_NAD|12000|0|0.994309|2.76927|1.6848|True|
|TEST_ID|A|selected_int8|Glucose|12000|0|0.996591|1.26274|4.429|True|
|TEST_ID|A|selected_int8|Lactate|12000|0|0.998837|1.74438|1.51023|True|
|TEST_ID|A|selected_int8|Beta_Hydroxybutyrate|12000|0|0.899286|21.8567|7.56568|False|
|TEST_ID|A|selected_int8|Extracellular_GSH|12000|0|0.984717|3.45216|3.28394|True|
|TEST_ID|A|selected_int8|Uric_Acid|12000|0|0.997144|1.31063|1.41991|True|
|TEST_ID|A|selected_int8|Tryptophan|12000|0|-0.0800926|17.4047|30.9046|False|
|TEST_ID|A|selected_int8|Insulin|12000|0|0.967351|4.63129|17.7877|False|
|TEST_ID|A|selected_int8|C_Peptide|8823|3177|0.761471|41.3163|41.6309|False|
|TEST_ID|A|selected_int8|Free_Cortisol|8054|3946|-0.166877|34.9047|26.7187|False|
|TEST_ID|A|selected_int8|DHEA_S|12000|0|0.981598|5.54443|2.98581|False|
|TEST_ID|A|selected_int8|Free_Testosterone|12000|0|0.949535|4.03744|129.639|False|
|TEST_ID|A|selected_int8|SHBG|11942|58|0.960203|14.9839|4.87734|False|
|TEST_ID|A|selected_int8|IL_6|12000|0|0.918997|4.70356|38.4476|False|
|TEST_ID|A|selected_int8|TNF_Alpha|12000|0|0.999298|1.47537|1.53046|True|
|TEST_ID|A|selected_int8|IL_17A|12000|0|0.990687|3.65201|6.05729|False|
|TEST_ID|A|selected_int8|hs_CRP|10368|1632|0.989386|78.8572|41.9897|False|
|TEST_ID|A|selected_int8|MMP_3|12000|0|0.922535|5.50511|5.41012|False|
|TEST_ID|A|selected_int8|Calprotectin_S100A8_A9|11999|1|0.987786|5.81512|3.91633|False|
|TEST_ID|A|selected_int8|ALT1_Proxy|12000|0|0.972706|3.76313|5.05479|False|
|TEST_ID|A|selected_int8|Kynurenine|11925|75|0.950952|11.612|19.5521|False|
|TEST_ID|A|selected_int8|Extracellular_NAD|12000|0|0.997253|1.50174|1.05024|True|
|TEST_ID|B|baseline|Glucose|12000|0|0.997142|1.13069|3.96339|True|
|TEST_ID|B|baseline|Lactate|12000|0|0.99918|1.2748|1.16068|True|
|TEST_ID|B|baseline|Beta_Hydroxybutyrate|12000|0|0.974539|11.4786|3.83419|False|
|TEST_ID|B|baseline|Extracellular_GSH|12000|0|0.130073|24.3573|22.3641|False|
|TEST_ID|B|baseline|Uric_Acid|12000|0|0.997715|1.14145|1.25293|True|
|TEST_ID|B|baseline|Tryptophan|12000|0|-3.56596|32.4558|60.0161|False|
|TEST_ID|B|baseline|Insulin|12000|0|0.873124|6.91757|31.3459|False|
|TEST_ID|B|baseline|C_Peptide|10239|1761|0.426101|65.0236|63.0266|False|
|TEST_ID|B|baseline|Free_Cortisol|9579|2421|-9.09183|89.9909|69.4351|False|
|TEST_ID|B|baseline|DHEA_S|12000|0|0.983233|5.05043|2.87398|False|
|TEST_ID|B|baseline|Free_Testosterone|12000|0|0.695399|10.2216|386.945|False|
|TEST_ID|B|baseline|SHBG|11997|3|0.989244|7.72843|2.54691|False|
|TEST_ID|B|baseline|IL_6|12000|0|0.876824|6.15358|56.4259|False|
|TEST_ID|B|baseline|TNF_Alpha|12000|0|0.999017|1.38562|1.6826|True|
|TEST_ID|B|baseline|IL_17A|12000|0|0.975011|4.36366|8.85113|False|
|TEST_ID|B|baseline|hs_CRP|11178|822|0.996638|43.8671|22.5882|False|
|TEST_ID|B|baseline|MMP_3|12000|0|0.784423|8.96675|9.62601|False|
|TEST_ID|B|baseline|Calprotectin_S100A8_A9|12000|0|0.996509|3.11715|2.14913|True|
|TEST_ID|B|baseline|ALT1_Proxy|12000|0|0.8982|5.06608|7.74185|False|
|TEST_ID|B|baseline|Kynurenine|11997|3|0.942891|12.8914|22.3862|False|
|TEST_ID|B|baseline|Extracellular_NAD|12000|0|0.995301|1.81578|1.33567|True|
|TEST_ID|B|fp32_gated|Glucose|12000|0|0.997142|1.13069|3.96339|True|
|TEST_ID|B|fp32_gated|Lactate|12000|0|0.99918|1.2748|1.16068|True|
|TEST_ID|B|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.975177|11.3651|3.79032|False|
|TEST_ID|B|fp32_gated|Extracellular_GSH|12000|0|0.130073|24.3573|22.3641|False|
|TEST_ID|B|fp32_gated|Uric_Acid|12000|0|0.997715|1.14145|1.25293|True|
|TEST_ID|B|fp32_gated|Tryptophan|12000|0|0.318406|13.1628|25.1534|False|
|TEST_ID|B|fp32_gated|Insulin|12000|0|0.902899|5.59052|25.7935|False|
|TEST_ID|B|fp32_gated|C_Peptide|10239|1761|0.830518|34.9072|34.296|False|
|TEST_ID|B|fp32_gated|Free_Cortisol|9579|2421|0.10628|32.1507|23.6779|False|
|TEST_ID|B|fp32_gated|DHEA_S|12000|0|0.995608|2.43118|1.45032|True|
|TEST_ID|B|fp32_gated|Free_Testosterone|12000|0|0.695399|10.2216|386.945|False|
|TEST_ID|B|fp32_gated|SHBG|11997|3|0.98943|7.71316|2.53787|False|
|TEST_ID|B|fp32_gated|IL_6|12000|0|0.900857|5.71394|48.1909|False|
|TEST_ID|B|fp32_gated|TNF_Alpha|12000|0|0.999017|1.38562|1.6826|True|
|TEST_ID|B|fp32_gated|IL_17A|12000|0|0.979172|3.46923|7.43143|False|
|TEST_ID|B|fp32_gated|hs_CRP|11178|822|0.996638|43.8671|22.5882|False|
|TEST_ID|B|fp32_gated|MMP_3|12000|0|0.841777|6.77571|7.73407|False|
|TEST_ID|B|fp32_gated|Calprotectin_S100A8_A9|12000|0|0.996509|3.11715|2.14913|True|
|TEST_ID|B|fp32_gated|ALT1_Proxy|12000|0|0.912285|3.43828|6.01051|False|
|TEST_ID|B|fp32_gated|Kynurenine|11997|3|0.984024|6.44701|11.408|False|
|TEST_ID|B|fp32_gated|Extracellular_NAD|12000|0|0.995301|1.81578|1.33567|True|
|TEST_ID|B|raw_int8|Glucose|12000|0|0.995384|1.48708|5.16113|False|
|TEST_ID|B|raw_int8|Lactate|12000|0|0.998151|2.17428|1.87671|True|
|TEST_ID|B|raw_int8|Beta_Hydroxybutyrate|12000|0|0.96299|12.7322|4.70463|False|
|TEST_ID|B|raw_int8|Extracellular_GSH|12000|0|0.128208|24.401|22.4015|False|
|TEST_ID|B|raw_int8|Uric_Acid|12000|0|0.994479|1.90806|2.04872|True|
|TEST_ID|B|raw_int8|Tryptophan|12000|0|0.300731|13.5549|25.3797|False|
|TEST_ID|B|raw_int8|Insulin|12000|0|0.905625|6.63612|26.6978|False|
|TEST_ID|B|raw_int8|C_Peptide|10239|1761|0.820622|37.8208|35.5842|False|
|TEST_ID|B|raw_int8|Free_Cortisol|9579|2421|0.0687388|32.0521|24.1042|False|
|TEST_ID|B|raw_int8|DHEA_S|12000|0|0.988473|4.2502|2.44852|True|
|TEST_ID|B|raw_int8|Free_Testosterone|12000|0|0.695325|11.0613|387.495|False|
|TEST_ID|B|raw_int8|SHBG|11997|3|0.979434|10.0948|3.62167|False|
|TEST_ID|B|raw_int8|IL_6|12000|0|0.906266|6.61534|48.6875|False|
|TEST_ID|B|raw_int8|TNF_Alpha|12000|0|0.998749|2.62905|2.34566|True|
|TEST_ID|B|raw_int8|IL_17A|12000|0|0.977389|5.3431|8.43729|False|
|TEST_ID|B|raw_int8|hs_CRP|11178|822|0.996501|44.0171|22.9042|False|
|TEST_ID|B|raw_int8|MMP_3|12000|0|0.837082|9.05738|8.65539|False|
|TEST_ID|B|raw_int8|Calprotectin_S100A8_A9|12000|0|0.995164|3.65466|2.57173|True|
|TEST_ID|B|raw_int8|ALT1_Proxy|12000|0|0.909342|4.48595|6.81581|False|
|TEST_ID|B|raw_int8|Kynurenine|11997|3|0.98086|6.9038|12.416|False|
|TEST_ID|B|raw_int8|Extracellular_NAD|12000|0|0.992406|2.97079|1.8956|True|
|TEST_ID|B|selected_int8|Glucose|12000|0|0.997142|1.13069|3.96339|True|
|TEST_ID|B|selected_int8|Lactate|12000|0|0.99918|1.2748|1.16068|True|
|TEST_ID|B|selected_int8|Beta_Hydroxybutyrate|12000|0|0.974539|11.4786|3.83419|False|
|TEST_ID|B|selected_int8|Extracellular_GSH|12000|0|0.130073|24.3573|22.3641|False|
|TEST_ID|B|selected_int8|Uric_Acid|12000|0|0.997715|1.14145|1.25293|True|
|TEST_ID|B|selected_int8|Tryptophan|12000|0|0.300731|13.5549|25.3797|False|
|TEST_ID|B|selected_int8|Insulin|12000|0|0.873124|6.91757|31.3459|False|
|TEST_ID|B|selected_int8|C_Peptide|10239|1761|0.820622|37.8208|35.5842|False|
|TEST_ID|B|selected_int8|Free_Cortisol|9579|2421|0.0687388|32.0521|24.1042|False|
|TEST_ID|B|selected_int8|DHEA_S|12000|0|0.988473|4.2502|2.44852|True|
|TEST_ID|B|selected_int8|Free_Testosterone|12000|0|0.695399|10.2216|386.945|False|
|TEST_ID|B|selected_int8|SHBG|11997|3|0.989244|7.72843|2.54691|False|
|TEST_ID|B|selected_int8|IL_6|12000|0|0.876824|6.15358|56.4259|False|
|TEST_ID|B|selected_int8|TNF_Alpha|12000|0|0.999017|1.38562|1.6826|True|
|TEST_ID|B|selected_int8|IL_17A|12000|0|0.975011|4.36366|8.85113|False|
|TEST_ID|B|selected_int8|hs_CRP|11178|822|0.996638|43.8671|22.5882|False|
|TEST_ID|B|selected_int8|MMP_3|12000|0|0.784423|8.96675|9.62601|False|
|TEST_ID|B|selected_int8|Calprotectin_S100A8_A9|12000|0|0.996509|3.11715|2.14913|True|
|TEST_ID|B|selected_int8|ALT1_Proxy|12000|0|0.8982|5.06608|7.74185|False|
|TEST_ID|B|selected_int8|Kynurenine|11997|3|0.98086|6.9038|12.416|False|
|TEST_ID|B|selected_int8|Extracellular_NAD|12000|0|0.995301|1.81578|1.33567|True|
|TEST_NOISE|A|baseline|Glucose|12000|0|0.980485|3.10448|10.8505|False|
|TEST_NOISE|A|baseline|Lactate|12000|0|0.993594|3.8193|3.41271|True|
|TEST_NOISE|A|baseline|Beta_Hydroxybutyrate|12000|0|0.701599|36.546|13.0885|False|
|TEST_NOISE|A|baseline|Extracellular_GSH|12000|0|0.945496|6.4695|6.22414|False|
|TEST_NOISE|A|baseline|Uric_Acid|12000|0|0.98489|3.08389|3.37475|True|
|TEST_NOISE|A|baseline|Tryptophan|12000|0|-1378.14|513.947|942.268|False|
|TEST_NOISE|A|baseline|Insulin|12000|0|0.963748|5.0094|18.89|False|
|TEST_NOISE|A|baseline|C_Peptide|7942|4058|-5.48383|233.433|215.604|False|
|TEST_NOISE|A|baseline|Free_Cortisol|8021|3979|-43.6392|189.644|140.185|False|
|TEST_NOISE|A|baseline|DHEA_S|11999|1|0.950513|8.81478|4.81212|False|
|TEST_NOISE|A|baseline|Free_Testosterone|12000|0|0.940048|5.27119|152.486|False|
|TEST_NOISE|A|baseline|SHBG|11732|268|0.887834|23.6592|8.14186|False|
|TEST_NOISE|A|baseline|IL_6|12000|0|0.923924|5.09799|39.1079|False|
|TEST_NOISE|A|baseline|TNF_Alpha|12000|0|0.99829|2.26552|2.39681|True|
|TEST_NOISE|A|baseline|IL_17A|12000|0|0.990433|4.00431|6.1828|False|
|TEST_NOISE|A|baseline|hs_CRP|9534|2466|0.972106|144.466|70.9599|False|
|TEST_NOISE|A|baseline|MMP_3|12000|0|0.934093|5.7677|5.42199|False|
|TEST_NOISE|A|baseline|Calprotectin_S100A8_A9|11995|5|0.962673|9.68586|6.61753|False|
|TEST_NOISE|A|baseline|ALT1_Proxy|12000|0|0.97134|4.0844|5.5524|False|
|TEST_NOISE|A|baseline|Kynurenine|11928|72|0.820284|23.7165|40.1297|False|
|TEST_NOISE|A|baseline|Extracellular_NAD|12000|0|0.993605|2.2841|1.61935|True|
|TEST_NOISE|A|fp32_gated|Glucose|12000|0|0.980485|3.10448|10.8505|False|
|TEST_NOISE|A|fp32_gated|Lactate|12000|0|0.993594|3.8193|3.41271|True|
|TEST_NOISE|A|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.717788|35.6616|12.7177|False|
|TEST_NOISE|A|fp32_gated|Extracellular_GSH|12000|0|0.945496|6.4695|6.22414|False|
|TEST_NOISE|A|fp32_gated|Uric_Acid|12000|0|0.98489|3.08389|3.37475|True|
|TEST_NOISE|A|fp32_gated|Tryptophan|12000|0|-0.23226|18.531|33.7187|False|
|TEST_NOISE|A|fp32_gated|Insulin|12000|0|0.974976|4.58746|15.1048|False|
|TEST_NOISE|A|fp32_gated|C_Peptide|7942|4058|0.753174|39.1845|42.5264|False|
|TEST_NOISE|A|fp32_gated|Free_Cortisol|8021|3979|-0.0558028|34.6065|25.9054|False|
|TEST_NOISE|A|fp32_gated|DHEA_S|11999|1|0.983553|4.97031|2.77552|True|
|TEST_NOISE|A|fp32_gated|Free_Testosterone|12000|0|0.940048|5.27119|152.486|False|
|TEST_NOISE|A|fp32_gated|SHBG|11732|268|0.894468|23.1781|7.89301|False|
|TEST_NOISE|A|fp32_gated|IL_6|12000|0|0.938935|4.60866|33.1071|False|
|TEST_NOISE|A|fp32_gated|TNF_Alpha|12000|0|0.99829|2.26552|2.39681|True|
|TEST_NOISE|A|fp32_gated|IL_17A|12000|0|0.992495|3.31421|5.16358|False|
|TEST_NOISE|A|fp32_gated|hs_CRP|9534|2466|0.972106|144.466|70.9599|False|
|TEST_NOISE|A|fp32_gated|MMP_3|12000|0|0.950499|5.8254|4.80542|False|
|TEST_NOISE|A|fp32_gated|Calprotectin_S100A8_A9|11995|5|0.962673|9.68586|6.61753|False|
|TEST_NOISE|A|fp32_gated|ALT1_Proxy|12000|0|0.976447|3.1661|4.44064|True|
|TEST_NOISE|A|fp32_gated|Kynurenine|11928|72|0.946633|12.5989|21.2937|False|
|TEST_NOISE|A|fp32_gated|Extracellular_NAD|12000|0|0.993605|2.2841|1.61935|True|
|TEST_NOISE|A|raw_int8|Glucose|12000|0|0.978675|3.23992|11.3157|False|
|TEST_NOISE|A|raw_int8|Lactate|12000|0|0.992475|4.17769|3.70741|True|
|TEST_NOISE|A|raw_int8|Beta_Hydroxybutyrate|12000|0|0.720111|36.2594|12.7624|False|
|TEST_NOISE|A|raw_int8|Extracellular_GSH|12000|0|0.942528|6.64101|6.40843|False|
|TEST_NOISE|A|raw_int8|Uric_Acid|12000|0|0.981784|3.41928|3.7172|True|
|TEST_NOISE|A|raw_int8|Tryptophan|12000|0|-3.29389|27.3722|49.6848|False|
|TEST_NOISE|A|raw_int8|Insulin|12000|0|0.974516|5.46463|16.3412|False|
|TEST_NOISE|A|raw_int8|C_Peptide|7942|4058|0.691454|45.3545|46.4877|False|
|TEST_NOISE|A|raw_int8|Free_Cortisol|8021|3979|-0.18786|35.76|26.9863|False|
|TEST_NOISE|A|raw_int8|DHEA_S|11999|1|0.970545|6.74484|3.77132|False|
|TEST_NOISE|A|raw_int8|Free_Testosterone|12000|0|0.94241|5.84481|148.557|False|
|TEST_NOISE|A|raw_int8|SHBG|11732|268|0.888008|24.5707|8.23327|False|
|TEST_NOISE|A|raw_int8|IL_6|12000|0|0.955352|5.53621|32.7225|False|
|TEST_NOISE|A|raw_int8|TNF_Alpha|12000|0|0.998003|3.21798|2.90326|True|
|TEST_NOISE|A|raw_int8|IL_17A|12000|0|0.99145|5.16518|6.13498|False|
|TEST_NOISE|A|raw_int8|hs_CRP|9534|2466|0.971987|144.549|71.1555|False|
|TEST_NOISE|A|raw_int8|MMP_3|12000|0|0.949305|7.46727|5.45563|False|
|TEST_NOISE|A|raw_int8|Calprotectin_S100A8_A9|11995|5|0.961173|9.90239|6.78457|False|
|TEST_NOISE|A|raw_int8|ALT1_Proxy|12000|0|0.974612|4.28934|5.33596|False|
|TEST_NOISE|A|raw_int8|Kynurenine|11928|72|0.94037|13.1929|22.3224|False|
|TEST_NOISE|A|raw_int8|Extracellular_NAD|12000|0|0.990646|3.2399|2.09108|True|
|TEST_NOISE|A|selected_int8|Glucose|12000|0|0.980485|3.10448|10.8505|False|
|TEST_NOISE|A|selected_int8|Lactate|12000|0|0.993594|3.8193|3.41271|True|
|TEST_NOISE|A|selected_int8|Beta_Hydroxybutyrate|12000|0|0.701599|36.546|13.0885|False|
|TEST_NOISE|A|selected_int8|Extracellular_GSH|12000|0|0.945496|6.4695|6.22414|False|
|TEST_NOISE|A|selected_int8|Uric_Acid|12000|0|0.98489|3.08389|3.37475|True|
|TEST_NOISE|A|selected_int8|Tryptophan|12000|0|-3.29389|27.3722|49.6848|False|
|TEST_NOISE|A|selected_int8|Insulin|12000|0|0.963748|5.0094|18.89|False|
|TEST_NOISE|A|selected_int8|C_Peptide|7942|4058|0.691454|45.3545|46.4877|False|
|TEST_NOISE|A|selected_int8|Free_Cortisol|8021|3979|-0.18786|35.76|26.9863|False|
|TEST_NOISE|A|selected_int8|DHEA_S|11999|1|0.970545|6.74484|3.77132|False|
|TEST_NOISE|A|selected_int8|Free_Testosterone|12000|0|0.940048|5.27119|152.486|False|
|TEST_NOISE|A|selected_int8|SHBG|11732|268|0.887834|23.6592|8.14186|False|
|TEST_NOISE|A|selected_int8|IL_6|12000|0|0.923924|5.09799|39.1079|False|
|TEST_NOISE|A|selected_int8|TNF_Alpha|12000|0|0.99829|2.26552|2.39681|True|
|TEST_NOISE|A|selected_int8|IL_17A|12000|0|0.990433|4.00431|6.1828|False|
|TEST_NOISE|A|selected_int8|hs_CRP|9534|2466|0.972106|144.466|70.9599|False|
|TEST_NOISE|A|selected_int8|MMP_3|12000|0|0.934093|5.7677|5.42199|False|
|TEST_NOISE|A|selected_int8|Calprotectin_S100A8_A9|11995|5|0.962673|9.68586|6.61753|False|
|TEST_NOISE|A|selected_int8|ALT1_Proxy|12000|0|0.97134|4.0844|5.5524|False|
|TEST_NOISE|A|selected_int8|Kynurenine|11928|72|0.94037|13.1929|22.3224|False|
|TEST_NOISE|A|selected_int8|Extracellular_NAD|12000|0|0.993605|2.2841|1.61935|True|
|TEST_NOISE|B|baseline|Glucose|12000|0|0.982806|2.92602|10.2779|False|
|TEST_NOISE|B|baseline|Lactate|12000|0|0.994786|3.14912|2.88386|True|
|TEST_NOISE|B|baseline|Beta_Hydroxybutyrate|12000|0|0.918646|19.5098|6.80452|False|
|TEST_NOISE|B|baseline|Extracellular_GSH|12000|0|-0.710447|34.5428|32.0931|False|
|TEST_NOISE|B|baseline|Uric_Acid|12000|0|0.98599|2.89829|3.18571|True|
|TEST_NOISE|B|baseline|Tryptophan|12000|0|-11.6374|55.802|102.915|False|
|TEST_NOISE|B|baseline|Insulin|12000|0|0.871206|7.14029|31.5741|False|
|TEST_NOISE|B|baseline|C_Peptide|9148|2852|-0.690002|114.045|109.125|False|
|TEST_NOISE|B|baseline|Free_Cortisol|9403|2597|-9.19024|91.2113|69.2588|False|
|TEST_NOISE|B|baseline|DHEA_S|12000|0|0.981607|5.30277|3.01083|False|
|TEST_NOISE|B|baseline|Free_Testosterone|12000|0|0.695306|10.8752|384.969|False|
|TEST_NOISE|B|baseline|SHBG|11983|17|0.969314|13.1019|4.29827|False|
|TEST_NOISE|B|baseline|IL_6|12000|0|0.865446|6.47792|59.9623|False|
|TEST_NOISE|B|baseline|TNF_Alpha|12000|0|0.997175|2.11503|2.71489|True|
|TEST_NOISE|B|baseline|IL_17A|12000|0|0.972037|4.57532|8.89868|False|
|TEST_NOISE|B|baseline|hs_CRP|10643|1357|0.991466|68.4881|38.0962|False|
|TEST_NOISE|B|baseline|MMP_3|12000|0|0.810501|9.08569|9.52359|False|
|TEST_NOISE|B|baseline|Calprotectin_S100A8_A9|11999|1|0.990152|5.25063|3.53603|False|
|TEST_NOISE|B|baseline|ALT1_Proxy|12000|0|0.87394|5.33032|8.19367|False|
|TEST_NOISE|B|baseline|Kynurenine|12000|0|0.940039|13.2457|22.9935|False|
|TEST_NOISE|B|baseline|Extracellular_NAD|12000|0|0.987169|2.90064|2.16192|True|
|TEST_NOISE|B|fp32_gated|Glucose|12000|0|0.982806|2.92602|10.2779|False|
|TEST_NOISE|B|fp32_gated|Lactate|12000|0|0.994786|3.14912|2.88386|True|
|TEST_NOISE|B|fp32_gated|Beta_Hydroxybutyrate|12000|0|0.922511|19.1045|6.63987|False|
|TEST_NOISE|B|fp32_gated|Extracellular_GSH|12000|0|-0.710447|34.5428|32.0931|False|
|TEST_NOISE|B|fp32_gated|Uric_Acid|12000|0|0.98599|2.89829|3.18571|True|
|TEST_NOISE|B|fp32_gated|Tryptophan|12000|0|0.0505428|15.9235|29.9439|False|
|TEST_NOISE|B|fp32_gated|Insulin|12000|0|0.899545|5.95373|26.5621|False|
|TEST_NOISE|B|fp32_gated|C_Peptide|9148|2852|0.77266|40.5448|40.5529|False|
|TEST_NOISE|B|fp32_gated|Free_Cortisol|9403|2597|0.0728659|32.33|24.0427|False|
|TEST_NOISE|B|fp32_gated|DHEA_S|12000|0|0.993467|3.00168|1.7809|True|
|TEST_NOISE|B|fp32_gated|Free_Testosterone|12000|0|0.695306|10.8752|384.969|False|
|TEST_NOISE|B|fp32_gated|SHBG|11983|17|0.970874|12.8733|4.19537|False|
|TEST_NOISE|B|fp32_gated|IL_6|12000|0|0.888749|6.02155|52.2553|False|
|TEST_NOISE|B|fp32_gated|TNF_Alpha|12000|0|0.997175|2.11503|2.71489|True|
|TEST_NOISE|B|fp32_gated|IL_17A|12000|0|0.976061|3.80019|7.68046|False|
|TEST_NOISE|B|fp32_gated|hs_CRP|10643|1357|0.991466|68.4881|38.0962|False|
|TEST_NOISE|B|fp32_gated|MMP_3|12000|0|0.858977|7.04717|7.80549|False|
|TEST_NOISE|B|fp32_gated|Calprotectin_S100A8_A9|11999|1|0.990152|5.25063|3.53603|False|
|TEST_NOISE|B|fp32_gated|ALT1_Proxy|12000|0|0.887638|3.93172|6.70875|False|
|TEST_NOISE|B|fp32_gated|Kynurenine|12000|0|0.980961|7.21464|12.6643|False|
|TEST_NOISE|B|fp32_gated|Extracellular_NAD|12000|0|0.987169|2.90064|2.16192|True|
|TEST_NOISE|B|raw_int8|Glucose|12000|0|0.98107|3.06149|10.738|False|
|TEST_NOISE|B|raw_int8|Lactate|12000|0|0.993888|3.54855|3.18185|True|
|TEST_NOISE|B|raw_int8|Beta_Hydroxybutyrate|12000|0|0.912699|20.1146|7.14109|False|
|TEST_NOISE|B|raw_int8|Extracellular_GSH|12000|0|-0.714498|34.6051|32.1657|False|
|TEST_NOISE|B|raw_int8|Uric_Acid|12000|0|0.982827|3.2257|3.51221|True|
|TEST_NOISE|B|raw_int8|Tryptophan|12000|0|0.0106776|16.4661|30.4606|False|
|TEST_NOISE|B|raw_int8|Insulin|12000|0|0.902289|6.8637|27.4095|False|
|TEST_NOISE|B|raw_int8|C_Peptide|9148|2852|0.75341|44.2936|42.4728|False|
|TEST_NOISE|B|raw_int8|Free_Cortisol|9403|2597|0.037161|32.3237|24.4251|False|
|TEST_NOISE|B|raw_int8|DHEA_S|12000|0|0.985867|4.73929|2.69488|True|
|TEST_NOISE|B|raw_int8|Free_Testosterone|12000|0|0.695529|11.5633|385.27|False|
|TEST_NOISE|B|raw_int8|SHBG|11983|17|0.961593|15.0559|4.9527|False|
|TEST_NOISE|B|raw_int8|IL_6|12000|0|0.890886|6.88743|53.1531|False|
|TEST_NOISE|B|raw_int8|TNF_Alpha|12000|0|0.996903|3.12006|3.22262|True|
|TEST_NOISE|B|raw_int8|IL_17A|12000|0|0.973477|5.50343|8.64493|False|
|TEST_NOISE|B|raw_int8|hs_CRP|10643|1357|0.991335|68.5862|38.3469|False|
|TEST_NOISE|B|raw_int8|MMP_3|12000|0|0.855362|9.12737|8.63375|False|
|TEST_NOISE|B|raw_int8|Calprotectin_S100A8_A9|11999|1|0.988794|5.59231|3.79929|False|
|TEST_NOISE|B|raw_int8|ALT1_Proxy|12000|0|0.885354|4.91598|7.4711|False|
|TEST_NOISE|B|raw_int8|Kynurenine|12000|0|0.977977|7.66752|13.5735|False|
|TEST_NOISE|B|raw_int8|Extracellular_NAD|12000|0|0.984303|3.78563|2.55738|True|
|TEST_NOISE|B|selected_int8|Glucose|12000|0|0.982806|2.92602|10.2779|False|
|TEST_NOISE|B|selected_int8|Lactate|12000|0|0.994786|3.14912|2.88386|True|
|TEST_NOISE|B|selected_int8|Beta_Hydroxybutyrate|12000|0|0.918646|19.5098|6.80452|False|
|TEST_NOISE|B|selected_int8|Extracellular_GSH|12000|0|-0.710447|34.5428|32.0931|False|
|TEST_NOISE|B|selected_int8|Uric_Acid|12000|0|0.98599|2.89829|3.18571|True|
|TEST_NOISE|B|selected_int8|Tryptophan|12000|0|0.0106776|16.4661|30.4606|False|
|TEST_NOISE|B|selected_int8|Insulin|12000|0|0.871206|7.14029|31.5741|False|
|TEST_NOISE|B|selected_int8|C_Peptide|9148|2852|0.75341|44.2936|42.4728|False|
|TEST_NOISE|B|selected_int8|Free_Cortisol|9403|2597|0.037161|32.3237|24.4251|False|
|TEST_NOISE|B|selected_int8|DHEA_S|12000|0|0.985867|4.73929|2.69488|True|
|TEST_NOISE|B|selected_int8|Free_Testosterone|12000|0|0.695306|10.8752|384.969|False|
|TEST_NOISE|B|selected_int8|SHBG|11983|17|0.969314|13.1019|4.29827|False|
|TEST_NOISE|B|selected_int8|IL_6|12000|0|0.865446|6.47792|59.9623|False|
|TEST_NOISE|B|selected_int8|TNF_Alpha|12000|0|0.997175|2.11503|2.71489|True|
|TEST_NOISE|B|selected_int8|IL_17A|12000|0|0.972037|4.57532|8.89868|False|
|TEST_NOISE|B|selected_int8|hs_CRP|10643|1357|0.991466|68.4881|38.0962|False|
|TEST_NOISE|B|selected_int8|MMP_3|12000|0|0.810501|9.08569|9.52359|False|
|TEST_NOISE|B|selected_int8|Calprotectin_S100A8_A9|11999|1|0.990152|5.25063|3.53603|False|
|TEST_NOISE|B|selected_int8|ALT1_Proxy|12000|0|0.87394|5.33032|8.19367|False|
|TEST_NOISE|B|selected_int8|Kynurenine|12000|0|0.977977|7.66752|13.5735|False|
|TEST_NOISE|B|selected_int8|Extracellular_NAD|12000|0|0.987169|2.90064|2.16192|True|

## Reproducibility evidence

Harness: training/imt012_eval/score.py; host frozen quantization executor: frozen_int8.py; C-ABI bridge: bridge/src/lib.rs. Metric CSV and single-pass predictions are retained under training/imt012_eval/results. Protected pre-scoring hashes and completed-run metadata are included there. The unchanged export's seed is 20261125; no new stochastic inference operations are used.

All results are synthetic simulator results and do not establish wet-bench or clinical accuracy. The connected classic ESP32 is not an ESP32-S3; no firmware was built or flashed for this evaluation.
