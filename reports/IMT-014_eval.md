---
tests_scored: true
protocol: TP-ML-02
single_pass: true
---
# IMT-014 final sealed evaluation and TP-ML-02 readiness

One authorized read-only TEST pass scored 48000 spectra, plus 9600 validation records under the exact same frozen residual masks for FP32 and INT8. No weights, training scripts, normalization, calibration, masks or export bytes were changed. Host scoring/evidence persistence/integrity checking took 27.515s; this is not device latency.

Both ESP-DL binaries remain 139584 bytes, SHA-256 `fb74929988c5687c83a94cf1450a6902d41d2d76fabd074a4f4d4f7d12d5d8b3`. All 276 protected prior files, four sealed TEST source hashes, frozen core/header and the additional IMT-014 pre-scoring snapshot remain unchanged. The create-exclusive marker is `reports/IMT-014_scoring.started.json`; model predictions and coverage masks are cached in reports/IMT-014_*_evidence.npz. Never delete the marker or rerun scoring.

## Joint pass counts: /21 and /22

A pass requires MAPE<5% AND MAE/healthy-ISF-reference-width<5%. The 21 identifiable analytes use identical common_inverse_valid intersections across all three variants. /22 adds diagnostic TAC on all_model_valid rows; analytical TAC remains unavailable, never a zero-filled estimate. The CSV separately discloses all_model_valid coverage, unavailable counts and both full and qc_mask==7 subsets. TAC trend error does not make it a measured clinical analyte.

| Subset | Set | Rev | Baseline /21; /22 | FP32 /21; /22 | INT8 /21; /22 |
|---|---|---|---:|---:|---:|
|full|TEST_ID|A|7/21; 7/22|10/21; 10/22|10/21; 10/22|
|full|TEST_ID|B|7/21; 7/22|8/21; 8/22|8/21; 8/22|
|full|TEST_NOISE|A|4/21; 4/22|8/21; 8/22|7/21; 7/22|
|full|TEST_NOISE|B|4/21; 4/22|5/21; 5/22|5/21; 5/22|
|qc|TEST_ID|A|6/21; 6/22|10/21; 10/22|10/21; 10/22|
|qc|TEST_ID|B|7/21; 7/22|8/21; 8/22|7/21; 7/22|
|qc|TEST_NOISE|A|4/21; 4/22|8/21; 8/22|7/21; 7/22|
|qc|TEST_NOISE|B|6/21; 6/22|6/21; 6/22|6/21; 6/22|

### All-model-valid coverage disclosure

| Subset | Set | Rev | Baseline /21; /22 | FP32 /21; /22 | INT8 /21; /22 |
|---|---|---|---:|---:|---:|
|full|TEST_ID|A|7/21; 7/22|10/21; 10/22|10/21; 10/22|
|full|TEST_ID|B|7/21; 7/22|8/21; 8/22|8/21; 8/22|
|full|TEST_NOISE|A|4/21; 4/22|8/21; 8/22|7/21; 7/22|
|full|TEST_NOISE|B|4/21; 4/22|5/21; 5/22|5/21; 5/22|
|qc|TEST_ID|A|6/21; 6/22|10/21; 10/22|10/21; 10/22|
|qc|TEST_ID|B|7/21; 7/22|8/21; 8/22|7/21; 7/22|
|qc|TEST_NOISE|A|4/21; 4/22|8/21; 8/22|7/21; 7/22|
|qc|TEST_NOISE|B|6/21; 6/22|6/21; 6/22|6/21; 6/22|

Pass counts describe diagnostic model predictions, not permission to emit every head clinically. Frozen calibrated-mask capacity is seven analytes in A and five in B, further intersected with runtime availability. The CSV calibrated_valid_flag is the frozen revision flag as requested; the firmware applies the runtime intersection and hard TAC exclusion. Native baseline values are f64 core estimates; neural fallback retains exact f32 baseline-log bits before native decoding. Strict beats-baseline booleans can therefore reflect tiny rounding differences and do not establish clinical significance.

## Validation-to-Test Generalization Delta

Validation was re-evaluated with the same frozen masks used for TEST (A 0x1bbc84/B 0x1bac89) and the exact Rust adapter. This avoids comparing the separately selected FP32 policy against the production INT8 policy. No policy was changed. Counts below use full/common coverage plus diagnostic TAC as above. Delta is TEST−VAL. This synthetic holdout comparison can reveal a shift; it cannot establish absence of overfitting or clinical generalization.

| Rev | Distribution | Model | VAL passes /21 | TEST passes /21 | Delta | VAL passes /22 | TEST passes /22 |
|---|---|---|---:|---:|---:|---:|---:|
|A|ID|baseline|7|7|+0|7|7|
|A|ID|fp32_gated|10|10|+0|10|10|
|A|ID|int8_selected|10|10|+0|10|10|
|A|NOISE|baseline|4|4|+0|4|4|
|A|NOISE|fp32_gated|8|8|+0|8|8|
|A|NOISE|int8_selected|7|7|+0|7|7|
|B|ID|baseline|6|7|+1|6|7|
|B|ID|fp32_gated|8|8|+0|8|8|
|B|ID|int8_selected|8|8|+0|8|8|
|B|NOISE|baseline|4|4|+0|4|4|
|B|NOISE|fp32_gated|6|5|-1|6|5|
|B|NOISE|int8_selected|5|5|+0|5|5|

Per-analyte test-minus-validation error deltas below use common_inverse_valid for the 21 heads and all_model_valid for TAC. Values are ΔMAPE percentage points / Δrange-MAE percentage points. Negative means lower test error; these results must not be used to retune masks.

| Rev | Distribution | Model | Analyte | ΔMAPE pp | Δrange-MAE pp |
|---|---|---|---|---:|---:|
|A|ID|fp32_gated|Glucose|-0.0367|-0.0869|
|A|ID|fp32_gated|Lactate|-0.0600|-0.0377|
|A|ID|fp32_gated|Beta_Hydroxybutyrate|0.5606|0.0983|
|A|ID|fp32_gated|Extracellular_GSH|0.0686|0.0083|
|A|ID|fp32_gated|Uric_Acid|-0.0279|-0.0298|
|A|ID|fp32_gated|Tryptophan|-0.0583|-0.0500|
|A|ID|fp32_gated|Insulin|-0.0389|0.1301|
|A|ID|fp32_gated|C_Peptide|0.0119|0.8032|
|A|ID|fp32_gated|Free_Cortisol|0.8830|0.6289|
|A|ID|fp32_gated|DHEA_S|-0.0137|0.0343|
|A|ID|fp32_gated|Free_Testosterone|0.1389|5.1746|
|A|ID|fp32_gated|SHBG|0.1225|0.1428|
|A|ID|fp32_gated|IL_6|0.0241|1.9219|
|A|ID|fp32_gated|TNF_Alpha|-0.0366|-0.0942|
|A|ID|fp32_gated|IL_17A|-0.0494|-0.2226|
|A|ID|fp32_gated|hs_CRP|1.1254|1.5615|
|A|ID|fp32_gated|MMP_3|-0.2394|-0.6182|
|A|ID|fp32_gated|Calprotectin_S100A8_A9|0.0767|0.0462|
|A|ID|fp32_gated|ALT1_Proxy|0.0528|0.2387|
|A|ID|fp32_gated|Kynurenine|0.1100|-0.1726|
|A|ID|fp32_gated|Extracellular_NAD|-0.0161|-0.0133|
|A|ID|fp32_gated|Non_Urate_TAC|-0.4070|-0.7224|
|A|ID|int8_selected|Glucose|-0.0367|-0.0869|
|A|ID|int8_selected|Lactate|-0.0600|-0.0377|
|A|ID|int8_selected|Beta_Hydroxybutyrate|0.5252|0.0836|
|A|ID|int8_selected|Extracellular_GSH|0.0686|0.0083|
|A|ID|int8_selected|Uric_Acid|-0.0279|-0.0298|
|A|ID|int8_selected|Tryptophan|-0.0475|-0.0183|
|A|ID|int8_selected|Insulin|-0.0177|0.3433|
|A|ID|int8_selected|C_Peptide|0.1441|0.7983|
|A|ID|int8_selected|Free_Cortisol|0.8718|0.5940|
|A|ID|int8_selected|DHEA_S|-0.0449|0.0071|
|A|ID|int8_selected|Free_Testosterone|0.1524|5.0518|
|A|ID|int8_selected|SHBG|0.0796|0.1332|
|A|ID|int8_selected|IL_6|0.0088|2.3449|
|A|ID|int8_selected|TNF_Alpha|-0.0366|-0.0942|
|A|ID|int8_selected|IL_17A|-0.0448|-0.2431|
|A|ID|int8_selected|hs_CRP|0.8407|1.5507|
|A|ID|int8_selected|MMP_3|-0.2626|-0.6674|
|A|ID|int8_selected|Calprotectin_S100A8_A9|0.0767|0.0462|
|A|ID|int8_selected|ALT1_Proxy|-0.0259|0.1445|
|A|ID|int8_selected|Kynurenine|0.0710|-0.3210|
|A|ID|int8_selected|Extracellular_NAD|-0.0161|-0.0133|
|A|ID|int8_selected|Non_Urate_TAC|-0.4255|-0.7656|
|A|NOISE|fp32_gated|Glucose|0.0375|0.1863|
|A|NOISE|fp32_gated|Lactate|-0.0075|0.0285|
|A|NOISE|fp32_gated|Beta_Hydroxybutyrate|0.8545|0.0477|
|A|NOISE|fp32_gated|Extracellular_GSH|-0.1312|-0.0490|
|A|NOISE|fp32_gated|Uric_Acid|0.0714|0.0339|
|A|NOISE|fp32_gated|Tryptophan|-0.2452|-0.3470|
|A|NOISE|fp32_gated|Insulin|-0.0926|-0.1590|
|A|NOISE|fp32_gated|C_Peptide|-0.9634|0.5024|
|A|NOISE|fp32_gated|Free_Cortisol|1.8222|0.2799|
|A|NOISE|fp32_gated|DHEA_S|-0.1800|0.0573|
|A|NOISE|fp32_gated|Free_Testosterone|0.0525|3.1117|
|A|NOISE|fp32_gated|SHBG|0.6521|0.1280|
|A|NOISE|fp32_gated|IL_6|0.0996|3.5441|
|A|NOISE|fp32_gated|TNF_Alpha|0.0151|0.1486|
|A|NOISE|fp32_gated|IL_17A|0.0327|-0.0805|
|A|NOISE|fp32_gated|hs_CRP|2.9021|0.0579|
|A|NOISE|fp32_gated|MMP_3|0.1523|0.0228|
|A|NOISE|fp32_gated|Calprotectin_S100A8_A9|-0.4912|-0.2208|
|A|NOISE|fp32_gated|ALT1_Proxy|0.0546|0.0223|
|A|NOISE|fp32_gated|Kynurenine|0.2956|0.2649|
|A|NOISE|fp32_gated|Extracellular_NAD|-0.0304|-0.0241|
|A|NOISE|fp32_gated|Non_Urate_TAC|-0.0245|0.0038|
|A|NOISE|int8_selected|Glucose|0.0375|0.1863|
|A|NOISE|int8_selected|Lactate|-0.0075|0.0285|
|A|NOISE|int8_selected|Beta_Hydroxybutyrate|0.8781|0.0448|
|A|NOISE|int8_selected|Extracellular_GSH|-0.1312|-0.0490|
|A|NOISE|int8_selected|Uric_Acid|0.0714|0.0339|
|A|NOISE|int8_selected|Tryptophan|-0.2153|-0.2916|
|A|NOISE|int8_selected|Insulin|-0.1266|-0.2049|
|A|NOISE|int8_selected|C_Peptide|-1.4721|0.1144|
|A|NOISE|int8_selected|Free_Cortisol|1.9928|0.3590|
|A|NOISE|int8_selected|DHEA_S|-0.2674|0.0267|
|A|NOISE|int8_selected|Free_Testosterone|0.0418|3.3753|
|A|NOISE|int8_selected|SHBG|0.6088|0.1158|
|A|NOISE|int8_selected|IL_6|0.0884|3.6720|
|A|NOISE|int8_selected|TNF_Alpha|0.0151|0.1486|
|A|NOISE|int8_selected|IL_17A|0.0695|-0.0703|
|A|NOISE|int8_selected|hs_CRP|2.8797|0.0148|
|A|NOISE|int8_selected|MMP_3|0.1034|-0.0441|
|A|NOISE|int8_selected|Calprotectin_S100A8_A9|-0.4912|-0.2208|
|A|NOISE|int8_selected|ALT1_Proxy|0.1206|0.1780|
|A|NOISE|int8_selected|Kynurenine|0.4267|0.3510|
|A|NOISE|int8_selected|Extracellular_NAD|-0.0304|-0.0241|
|A|NOISE|int8_selected|Non_Urate_TAC|0.0046|0.0292|
|B|ID|fp32_gated|Glucose|-0.0090|-0.0150|
|B|ID|fp32_gated|Lactate|-0.0129|-0.0261|
|B|ID|fp32_gated|Beta_Hydroxybutyrate|-0.3399|-0.0768|
|B|ID|fp32_gated|Extracellular_GSH|0.1071|-0.0466|
|B|ID|fp32_gated|Uric_Acid|-0.0244|-0.0178|
|B|ID|fp32_gated|Tryptophan|-0.1569|-0.3470|
|B|ID|fp32_gated|Insulin|-0.0348|0.2987|
|B|ID|fp32_gated|C_Peptide|1.1145|0.2747|
|B|ID|fp32_gated|Free_Cortisol|2.3550|0.8398|
|B|ID|fp32_gated|DHEA_S|0.0713|0.0529|
|B|ID|fp32_gated|Free_Testosterone|-0.2502|-9.0088|
|B|ID|fp32_gated|SHBG|-0.3275|-0.1309|
|B|ID|fp32_gated|IL_6|-0.0242|0.5352|
|B|ID|fp32_gated|TNF_Alpha|-0.0068|0.1353|
|B|ID|fp32_gated|IL_17A|-0.0596|0.0104|
|B|ID|fp32_gated|hs_CRP|-0.5349|-0.6348|
|B|ID|fp32_gated|MMP_3|0.3065|0.6527|
|B|ID|fp32_gated|Calprotectin_S100A8_A9|-0.0102|-0.0544|
|B|ID|fp32_gated|ALT1_Proxy|0.0612|0.3683|
|B|ID|fp32_gated|Kynurenine|-0.2194|0.0044|
|B|ID|fp32_gated|Extracellular_NAD|-0.0047|-0.0249|
|B|ID|fp32_gated|Non_Urate_TAC|-0.0165|0.0191|
|B|ID|int8_selected|Glucose|-0.0131|-0.0384|
|B|ID|int8_selected|Lactate|-0.0129|-0.0261|
|B|ID|int8_selected|Beta_Hydroxybutyrate|-0.3399|-0.0768|
|B|ID|int8_selected|Extracellular_GSH|0.1791|0.0557|
|B|ID|int8_selected|Uric_Acid|-0.0244|-0.0178|
|B|ID|int8_selected|Tryptophan|-0.1717|-0.3430|
|B|ID|int8_selected|Insulin|-0.0032|0.8288|
|B|ID|int8_selected|C_Peptide|1.2487|0.3631|
|B|ID|int8_selected|Free_Cortisol|2.4723|0.8900|
|B|ID|int8_selected|DHEA_S|0.0288|0.0375|
|B|ID|int8_selected|Free_Testosterone|-0.2102|-9.0102|
|B|ID|int8_selected|SHBG|-0.3275|-0.1309|
|B|ID|int8_selected|IL_6|-0.2505|-5.3629|
|B|ID|int8_selected|TNF_Alpha|-0.0068|0.1353|
|B|ID|int8_selected|IL_17A|-0.0375|-0.0228|
|B|ID|int8_selected|hs_CRP|-0.5804|-0.6108|
|B|ID|int8_selected|MMP_3|0.2526|0.6300|
|B|ID|int8_selected|Calprotectin_S100A8_A9|-0.0102|-0.0544|
|B|ID|int8_selected|ALT1_Proxy|0.0619|0.5243|
|B|ID|int8_selected|Kynurenine|-0.2065|-0.0051|
|B|ID|int8_selected|Extracellular_NAD|-0.0047|-0.0249|
|B|ID|int8_selected|Non_Urate_TAC|-0.1248|-0.1423|
|B|NOISE|fp32_gated|Glucose|-0.0373|-0.0999|
|B|NOISE|fp32_gated|Lactate|-0.0756|0.0428|
|B|NOISE|fp32_gated|Beta_Hydroxybutyrate|0.5813|0.1177|
|B|NOISE|fp32_gated|Extracellular_GSH|-0.1633|-0.1393|
|B|NOISE|fp32_gated|Uric_Acid|-0.0399|-0.0106|
|B|NOISE|fp32_gated|Tryptophan|0.1251|0.0716|
|B|NOISE|fp32_gated|Insulin|0.0263|0.2587|
|B|NOISE|fp32_gated|C_Peptide|-0.3010|-0.4805|
|B|NOISE|fp32_gated|Free_Cortisol|-0.8401|-0.5057|
|B|NOISE|fp32_gated|DHEA_S|-0.0240|0.0109|
|B|NOISE|fp32_gated|Free_Testosterone|-0.0945|4.3766|
|B|NOISE|fp32_gated|SHBG|0.1066|0.0060|
|B|NOISE|fp32_gated|IL_6|-0.3873|-7.8348|
|B|NOISE|fp32_gated|TNF_Alpha|0.0360|-0.0591|
|B|NOISE|fp32_gated|IL_17A|-0.1936|0.2461|
|B|NOISE|fp32_gated|hs_CRP|0.4368|1.1133|
|B|NOISE|fp32_gated|MMP_3|0.1410|0.1179|
|B|NOISE|fp32_gated|Calprotectin_S100A8_A9|0.1324|0.1104|
|B|NOISE|fp32_gated|ALT1_Proxy|-0.0164|0.3188|
|B|NOISE|fp32_gated|Kynurenine|-0.1045|0.0870|
|B|NOISE|fp32_gated|Extracellular_NAD|-0.1367|-0.1838|
|B|NOISE|fp32_gated|Non_Urate_TAC|0.1348|0.3623|
|B|NOISE|int8_selected|Glucose|-0.0430|-0.0987|
|B|NOISE|int8_selected|Lactate|-0.0756|0.0428|
|B|NOISE|int8_selected|Beta_Hydroxybutyrate|0.5813|0.1177|
|B|NOISE|int8_selected|Extracellular_GSH|-0.1009|-0.0999|
|B|NOISE|int8_selected|Uric_Acid|-0.0399|-0.0106|
|B|NOISE|int8_selected|Tryptophan|0.1869|0.1469|
|B|NOISE|int8_selected|Insulin|0.0251|-0.3733|
|B|NOISE|int8_selected|C_Peptide|-0.1049|-0.3894|
|B|NOISE|int8_selected|Free_Cortisol|-0.9464|-0.5724|
|B|NOISE|int8_selected|DHEA_S|-0.0724|0.0153|
|B|NOISE|int8_selected|Free_Testosterone|-0.0522|4.8278|
|B|NOISE|int8_selected|SHBG|0.1066|0.0060|
|B|NOISE|int8_selected|IL_6|-0.2011|-4.9639|
|B|NOISE|int8_selected|TNF_Alpha|0.0360|-0.0591|
|B|NOISE|int8_selected|IL_17A|-0.2143|0.2226|
|B|NOISE|int8_selected|hs_CRP|0.5797|1.0497|
|B|NOISE|int8_selected|MMP_3|0.1441|0.1397|
|B|NOISE|int8_selected|Calprotectin_S100A8_A9|0.1324|0.1104|
|B|NOISE|int8_selected|ALT1_Proxy|-0.0285|0.2424|
|B|NOISE|int8_selected|Kynurenine|-0.0573|0.1964|
|B|NOISE|int8_selected|Extracellular_NAD|-0.1367|-0.1838|
|B|NOISE|int8_selected|Non_Urate_TAC|0.0727|0.2848|

## Direct-Head & Physical-Ceiling Disclosure

**Non_Urate_TAC has zero forward sensor sensitivity in TRD v1.0.** It has no analytical inverse estimate. Any apparent improvement or error reduction from a direct head reflects synthetic cohort prior correlations, not physical TAC measurement. Its calibrated_valid bit remains 0 for every sample. The HIL clinical policy hard-masks TAC as NaN with FLAG_UNMEASURED_TRD_V1 before any 520-byte HIL packet serialization. Clinical output also suppresses every other uncalibrated head; diagnostic logs are kept separate.

Direct-head metrics below use all_model_valid diagnostic coverage. Values are R² / MAPE% / range-MAE%. The CSV contains full precision and comparisons on matched baseline rows, plus INT8−FP32 percentage-point degradation.

| Subset | Split | Rev | Model | Head | n | R² / MAPE% / Range MAE% |
|---|---|---|---|---|---:|---|
|full|TEST_ID|A|baseline|Tryptophan|12000|-300.9019 / 253.6055 / 464.7834|
|full|TEST_ID|A|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|full|TEST_ID|A|baseline|C_Peptide|8834|-1.2260 / 128.4984 / 124.2468|
|full|TEST_ID|A|baseline|Free_Cortisol|8001|-38.5596 / 183.8300 / 135.6695|
|full|TEST_ID|A|fp32_gated|Tryptophan|12000|0.4169 / 13.3422 / 24.7240|
|full|TEST_ID|A|fp32_gated|Non_Urate_TAC|12000|0.1079 / 17.8211 / 26.5457|
|full|TEST_ID|A|fp32_gated|C_Peptide|12000|0.8227 / 33.9754 / 33.7403|
|full|TEST_ID|A|fp32_gated|Free_Cortisol|12000|0.0660 / 35.5900 / 25.0789|
|full|TEST_ID|A|int8_selected|Tryptophan|12000|0.4120 / 13.3368 / 24.8082|
|full|TEST_ID|A|int8_selected|Non_Urate_TAC|12000|0.0995 / 17.8724 / 26.6019|
|full|TEST_ID|A|int8_selected|C_Peptide|12000|0.8227 / 34.5126 / 33.7682|
|full|TEST_ID|A|int8_selected|Free_Cortisol|12000|0.0683 / 35.9866 / 25.0553|
|qc|TEST_ID|A|baseline|Tryptophan|9664|-307.2078 / 257.7450 / 471.8299|
|qc|TEST_ID|A|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|qc|TEST_ID|A|baseline|C_Peptide|7284|-0.6874 / 114.3037 / 111.1125|
|qc|TEST_ID|A|baseline|Free_Cortisol|6558|-28.7150 / 164.1267 / 121.5677|
|qc|TEST_ID|A|fp32_gated|Tryptophan|9664|0.4196 / 13.3297 / 24.6612|
|qc|TEST_ID|A|fp32_gated|Non_Urate_TAC|9664|0.1088 / 17.9050 / 26.6780|
|qc|TEST_ID|A|fp32_gated|C_Peptide|9664|0.8257 / 33.6390 / 33.4034|
|qc|TEST_ID|A|fp32_gated|Free_Cortisol|9664|0.0738 / 35.4802 / 25.0515|
|qc|TEST_ID|A|int8_selected|Tryptophan|9664|0.4152 / 13.3165 / 24.7296|
|qc|TEST_ID|A|int8_selected|Non_Urate_TAC|9664|0.1011 / 17.9496 / 26.7196|
|qc|TEST_ID|A|int8_selected|C_Peptide|9664|0.8259 / 34.1188 / 33.4058|
|qc|TEST_ID|A|int8_selected|Free_Cortisol|9664|0.0761 / 35.9020 / 25.0382|
|full|TEST_ID|B|baseline|Tryptophan|12000|-3.1958 / 32.7188 / 59.7938|
|full|TEST_ID|B|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|full|TEST_ID|B|baseline|C_Peptide|10180|0.3839 / 67.1654 / 64.7171|
|full|TEST_ID|B|baseline|Free_Cortisol|9597|-8.6847 / 89.7453 / 68.2687|
|full|TEST_ID|B|fp32_gated|Tryptophan|12000|0.4326 / 13.4150 / 24.5322|
|full|TEST_ID|B|fp32_gated|Non_Urate_TAC|12000|0.1108 / 17.9199 / 26.4741|
|full|TEST_ID|B|fp32_gated|C_Peptide|12000|0.8471 / 33.0252 / 31.7422|
|full|TEST_ID|B|fp32_gated|Free_Cortisol|12000|0.1416 / 33.0209 / 23.5312|
|full|TEST_ID|B|int8_selected|Tryptophan|12000|0.4282 / 13.4974 / 24.6523|
|full|TEST_ID|B|int8_selected|Non_Urate_TAC|12000|0.1014 / 17.9948 / 26.5215|
|full|TEST_ID|B|int8_selected|C_Peptide|12000|0.8483 / 33.7206 / 31.7008|
|full|TEST_ID|B|int8_selected|Free_Cortisol|12000|0.1385 / 33.2446 / 23.5680|
|qc|TEST_ID|B|baseline|Tryptophan|9644|-3.2030 / 32.3458 / 59.1734|
|qc|TEST_ID|B|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|qc|TEST_ID|B|baseline|C_Peptide|8347|0.4995 / 61.6580 / 59.0328|
|qc|TEST_ID|B|baseline|Free_Cortisol|7903|-6.6404 / 81.1020 / 62.2411|
|qc|TEST_ID|B|fp32_gated|Tryptophan|9644|0.4308 / 13.4065 / 24.5219|
|qc|TEST_ID|B|fp32_gated|Non_Urate_TAC|9644|0.1106 / 17.9657 / 26.5539|
|qc|TEST_ID|B|fp32_gated|C_Peptide|9644|0.8508 / 33.0154 / 31.4574|
|qc|TEST_ID|B|fp32_gated|Free_Cortisol|9644|0.1581 / 32.6298 / 23.2992|
|qc|TEST_ID|B|int8_selected|Tryptophan|9644|0.4258 / 13.5040 / 24.6593|
|qc|TEST_ID|B|int8_selected|Non_Urate_TAC|9644|0.1013 / 18.0323 / 26.5813|
|qc|TEST_ID|B|int8_selected|C_Peptide|9644|0.8522 / 33.7524 / 31.4358|
|qc|TEST_ID|B|int8_selected|Free_Cortisol|9644|0.1535 / 32.8219 / 23.3482|
|full|TEST_NOISE|A|baseline|Tryptophan|12000|-1353.1191 / 515.6587 / 942.1853|
|full|TEST_NOISE|A|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|full|TEST_NOISE|A|baseline|C_Peptide|7843|-5.7492 / 233.5650 / 219.2366|
|full|TEST_NOISE|A|baseline|Free_Cortisol|7985|-44.1992 / 193.3524 / 142.4082|
|full|TEST_NOISE|A|fp32_gated|Tryptophan|12000|0.3871 / 13.7137 / 25.3774|
|full|TEST_NOISE|A|fp32_gated|Non_Urate_TAC|12000|0.0990 / 17.8980 / 26.9643|
|full|TEST_NOISE|A|fp32_gated|C_Peptide|12000|0.7975 / 34.9010 / 35.5028|
|full|TEST_NOISE|A|fp32_gated|Free_Cortisol|12000|0.0525 / 35.5428 / 25.1100|
|full|TEST_NOISE|A|int8_selected|Tryptophan|12000|0.3817 / 13.6994 / 25.4722|
|full|TEST_NOISE|A|int8_selected|Non_Urate_TAC|12000|0.0896 / 17.9769 / 27.0447|
|full|TEST_NOISE|A|int8_selected|C_Peptide|12000|0.7966 / 35.3285 / 35.5077|
|full|TEST_NOISE|A|int8_selected|Free_Cortisol|12000|0.0538 / 36.0494 / 25.1049|
|qc|TEST_NOISE|A|baseline|Tryptophan|9581|-1371.6087 / 524.7470 / 960.3831|
|qc|TEST_NOISE|A|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|qc|TEST_NOISE|A|baseline|C_Peptide|6351|-3.8265 / 204.2633 / 193.0017|
|qc|TEST_NOISE|A|baseline|Free_Cortisol|6497|-31.2374 / 169.9298 / 124.9972|
|qc|TEST_NOISE|A|fp32_gated|Tryptophan|9581|0.3924 / 13.6185 / 25.2314|
|qc|TEST_NOISE|A|fp32_gated|Non_Urate_TAC|9581|0.0976 / 17.9296 / 27.0255|
|qc|TEST_NOISE|A|fp32_gated|C_Peptide|9581|0.8040 / 34.5757 / 35.1717|
|qc|TEST_NOISE|A|fp32_gated|Free_Cortisol|9581|0.0574 / 35.4732 / 25.1037|
|qc|TEST_NOISE|A|int8_selected|Tryptophan|9581|0.3861 / 13.6119 / 25.3420|
|qc|TEST_NOISE|A|int8_selected|Non_Urate_TAC|9581|0.0876 / 18.0206 / 27.1157|
|qc|TEST_NOISE|A|int8_selected|C_Peptide|9581|0.8026 / 35.0781 / 35.2518|
|qc|TEST_NOISE|A|int8_selected|Free_Cortisol|9581|0.0590 / 35.9740 / 25.0924|
|full|TEST_NOISE|B|baseline|Tryptophan|12000|-11.4277 / 55.6027 / 102.4791|
|full|TEST_NOISE|B|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|full|TEST_NOISE|B|baseline|C_Peptide|8935|-0.6597 / 115.5469 / 109.8052|
|full|TEST_NOISE|B|baseline|Free_Cortisol|9483|-9.6689 / 93.4083 / 71.4331|
|full|TEST_NOISE|B|fp32_gated|Tryptophan|12000|0.4199 / 13.2831 / 24.6139|
|full|TEST_NOISE|B|fp32_gated|Non_Urate_TAC|12000|0.1102 / 17.9621 / 26.7551|
|full|TEST_NOISE|B|fp32_gated|C_Peptide|12000|0.8221 / 34.3644 / 33.5503|
|full|TEST_NOISE|B|fp32_gated|Free_Cortisol|12000|0.1228 / 33.2384 / 23.7464|
|full|TEST_NOISE|B|int8_selected|Tryptophan|12000|0.4161 / 13.3599 / 24.7175|
|full|TEST_NOISE|B|int8_selected|Non_Urate_TAC|12000|0.0988 / 18.0405 / 26.8021|
|full|TEST_NOISE|B|int8_selected|C_Peptide|12000|0.8224 / 35.2668 / 33.6833|
|full|TEST_NOISE|B|int8_selected|Free_Cortisol|12000|0.1195 / 33.4721 / 23.7860|
|qc|TEST_NOISE|B|baseline|Tryptophan|9719|-11.5891 / 55.2162 / 101.9291|
|qc|TEST_NOISE|B|baseline|Non_Urate_TAC|0|N/A / N/A / N/A|
|qc|TEST_NOISE|B|baseline|C_Peptide|7357|-0.2963 / 103.9989 / 99.3993|
|qc|TEST_NOISE|B|baseline|Free_Cortisol|7860|-7.3210 / 85.0714 / 65.2815|
|qc|TEST_NOISE|B|fp32_gated|Tryptophan|9719|0.4223 / 13.2794 / 24.6350|
|qc|TEST_NOISE|B|fp32_gated|Non_Urate_TAC|9719|0.1152 / 17.9570 / 26.8501|
|qc|TEST_NOISE|B|fp32_gated|C_Peptide|9719|0.8252 / 34.3190 / 33.5211|
|qc|TEST_NOISE|B|fp32_gated|Free_Cortisol|9719|0.1328 / 32.9573 / 23.5598|
|qc|TEST_NOISE|B|int8_selected|Tryptophan|9719|0.4156 / 13.4001 / 24.7970|
|qc|TEST_NOISE|B|int8_selected|Non_Urate_TAC|9719|0.1040 / 18.0390 / 26.8992|
|qc|TEST_NOISE|B|int8_selected|C_Peptide|9719|0.8257 / 35.1935 / 33.6512|
|qc|TEST_NOISE|B|int8_selected|Free_Cortisol|9719|0.1278 / 33.1506 / 23.6167|

## SOUP-05 operator hazard audit

Status **PASS**. Parsed the EDL2 FlatBuffer metadata directly and cross-checked ONNX and ESP-PPQ config: no grouped/depthwise Conv, no Resize, 10 audited arithmetic operators, minimum margin 6, residual/direct/scalar exponents−8/−6/−6 and no coarsening repairs. The exact operator lists, dtypes/exponents and hard-blocker checks are in `reports/IMT-014_soup_audit.json`.

This is an ISO14971 hazard-specific SOUP-05 check, not certification or a complete risk-management file. Absence of implicated operators does not prove that other ESP-DL code paths are defect-free. References: [#341](https://github.com/espressif/esp-dl/issues/341), [#337](https://github.com/espressif/esp-dl/issues/337), [#343](https://github.com/espressif/esp-dl/issues/343), [#287](https://github.com/espressif/esp-dl/issues/287).

## TP-ML-02 HIL scaffold and verification

Desktop INT8 execution reproduces the saved ESP-PPQ quantization states/scales on Torch CPU, including fused activations and ROUND_HALF_UP. It invokes no observer, recalibration or export API. All eight frozen exporter vectors match at0 LSB. This does not establish full physical ESP-DL arithmetic parity; the HIL code compares actual target output codes and ULPs against the cached desktop values.

The isolated project is firmware/esp32s3_hil_imt014. It targets ESP32-S3-WROOM-1-N16R8, ESP-IDF>=5.5.6 and pinned ESP-DL 3.3.14. It links an actual no_std/no-alloc Rust static archive, preserves the core float64 ABI, and binds aligned named tensors. Ten fixed golden records (five per revision across TEST_ID/TEST_NOISE) were captured during this one scoring pass, not selected for accuracy. Each runner iteration separately checks negative half-step ROUND_HALF_UP boundaries.

The runner records input LSB parity, output code/absolute/ULP deltas, preprocessor/inference/total timings and minimum-free heap/stack values. It enforces<64000us/<42000us/<110000us timing thresholds and refuses non-S3/non-N16R8 hardware. The two requested heap high-water fields are explicitly labeled as minimum-free readings, not peak usage. Physical values remain unmeasured until hardware execution.

Host checks passed: 50 workspace Cargo tests; workspace Clippy with -D warnings; features014 and the no_std static archive on the RISC-V bare-metal target; 20 Python tests (one existing ONNX deprecation warning); C++/Rust ABI/policy/packet tests on all ten golden vectors; and CMake host build/CTest plus IDF-component configuration-only smoke checks.

Host ABI/policy/packet tests, CMake configuration checks, Rust bare-metal checks and workspace/Python test logs are under firmware/esp32s3_hil_imt014/logs. No local idf.py/Xtensa ESP Rust toolchain is installed; actual ESP-IDF compilation, flashing and physical model execution remain unverified. A CMake configuration smoke check is not an IDF build. See firmware README for prerequisites and exact commands.

From the repository root, after activating ESP-IDF and the compatible esp Rust toolchain and setting ESP32S3_PORT to the actual S3 USB port:

```sh
idf.py -C firmware/esp32s3_hil_imt014 set-target esp32s3
idf.py -C firmware/esp32s3_hil_imt014 build
idf.py -C firmware/esp32s3_hil_imt014 -p "$ESP32S3_PORT" flash monitor
```

## Regulatory & Scope Disclaimer

**Synthetic simulator evaluation only. These results do not establish wet-bench or clinical accuracy. Physical ESP32-S3 execution remains unverified until TP-ML-02 runs on the specified hardware.** All-model-valid diagnostic TAC remains prior-based and can never be represented as measured TAC by the supplied clinical policy. The 520-byte envelope is a versioned HIL-only transport contract, not an asserted implementation of an unspecified production BLE GATT schema.
