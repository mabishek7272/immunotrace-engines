# IMT-010 preflight audit

Executed 2026-11-25. Canonical TRD v1.0; fixture_calibration=false. Rust owns forward simulation and preprocessing. The existing no_std crate and ABI header remain unchanged.

## Generator priors and identifiability

All 22 initial plasma concentrations are independently sampled from registry ranges. Sex changes free testosterone, urate and MMP-3 ranges; PCOS excludes male draws. Phenotype branches independently override selected baseline intervals and apply same-analyte multiplicative excursions or fresh post-meal draws. Ten phenotype probabilities are inherited from the source-generated Rust constants. The pre/post pair shares phenotype and selected baseline values. This creates population associations and longitudinal dependence, but there is no enforced Insulin/C-peptide secretion ratio, glucose/insulin feedback equation, or kynurenine/tryptophan mass balance. Those physiological constraints would be invented priors under this generator.

Non_Urate_TAC (index 6) does not enter any forward sensor equation. Its sensitivity is exactly zero and its inverse valid_count is zero in both revisions. It is masked from supervision, derivatives and recovery claims. Source 340/460 fluorescence is not a TAC measurement.

Sensor SNR is evaluated with fixed nuisance state per perturbation. Nuisance projection shows why a large direct derivative is not enough: Rev B EC GSH is confounded by RBC spillover while Hb filtration attenuates the optical information needed to subtract it. Trp/HSA overlap and weak SERS target responses limit other inversions. A neural model can exploit synthetic population priors; that does not create missing independent sensor information or demonstrate physiological accuracy.

## Frozen baseline and data isolation

Validation uses 2,400 spectra per revision. Each of ID, shifted-noise and shifted-interference tests uses 12,000 per revision. Raw seeds and distribution definitions are frozen in `training/artifacts/splits.json`; all complete pre/post pairs remain together. Each dataset occupies a disjoint 48-bit seed namespace. TRAIN and calibration have separate namespaces, preventing numeric seed overlap. Synthetic five-digit patient IDs may collide; pair identity is defined by namespace, chunk seed and pair index rather than that display ID.

`training/artifacts/baseline.json` records R², MAPE, reference-width-normalized MAE and valid/unavailable counts for full and inverse-QC==7 subsets. These exact cached held-out arrays are used for neural evaluation. Test metrics are not consumed by the trainer, checkpoint selection or fallback selection. Initial development artifacts predating the seed namespace correction were archived and excluded from the final experiment.

Bridge transport uses contiguous Rust-owned NumPy float32 measurements, bool masks and uint32 flags/IDs. Mutable Python inputs are copied before Rust releases the GIL. Only metadata and training-only nuisance state use JSON. Golden vectors compare exact float32-rounded measurements against independent direct optics-core calls. Inverse sample warning bits are broadcast per analyte without asserting localization. Private conditioned spectra remain unavailable; raw SERS and public source features are used.

## Numerical sensor audit

1,024 independent audit spectra per revision, fixed nuisance state per concentration perturbation. Central finite differences use 1% and 0.5% concentration/reference-width steps; boundaries use nonnegative one-sided spans. Norms mix native sensor units and are diagnostic, not dimensionless condition numbers. SNR is the noise-whitened effect of one healthy ISF reference-width perturbation over active sensor channels. Sixteen repeated canonical Rust noisy forward passes estimate variance at the same nuisance state, including cosmic spikes and absorbance-dependent fluorescence. Nuisance-projected SNR removes the noise-whitened tangent span of HSA, hemolysis, volume, sodium, MBA gain, laser gain and lipemia. It assumes locally unconstrained nuisance uncertainty; it is not a calibrated posterior or a clinical detection limit. These qualifications limit inference of assay identifiability.

|Rev|Analyte|Sensitivity norm|Step change|SNR p10/median/p90|Nuisance-projected SNR median|Valid /1024|
|---|---|---:|---:|---|---:|---:|
|A|Glucose|0.47868|3.133e-06|34.3/56.1/90.5|54|1024|
|A|Lactate|0.66103|2.671e-06|56.7/95.2/154|94.2|1024|
|A|Beta_Hydroxybutyrate|0.44449|2.59e-06|6.82/11.4/18.9|11.4|1024|
|A|Extracellular_GSH|0.16526|4.711e-06|19.2/32.5/52.3|32.3|1024|
|A|Uric_Acid|0.0026233|1.092e-05|265/427/661|224|1024|
|A|Tryptophan|0.00068774|0.0004548|3.83/6.14/9.59|2.34|1024|
|A|Non_Urate_TAC|0|0|0/0/0|0|0|
|A|Insulin|0.049021|2.897e-05|26.4/189/401|177|1024|
|A|C_Peptide|0.0027202|0.002621|1.17/1.85/2.79|1.74|1024|
|A|Free_Cortisol|0.000811|0.0005559|5.81/9.26/14.1|8.08|724|
|A|DHEA_S|0.0034148|2.452e-05|192/265/382|223|1024|
|A|Free_Testosterone|0.10745|6.723e-05|0.702/163/522|149|1024|
|A|SHBG|0.0039051|0.0001059|35.1/55.5/82.2|51.8|1024|
|A|IL_6|0.075444|3.278e-05|25.3/173/317|166|1024|
|A|TNF_Alpha|0.18771|2.662e-05|116/301/481|286|1024|
|A|IL_17A|0.21377|3.072e-05|71.9/296/544|280|1024|
|A|hs_CRP|0.020811|0.0007808|3.5/5.62/8.44|5.28|1024|
|A|MMP_3|0.027225|8.362e-05|104/506/1.03e+03|459|1024|
|A|Calprotectin_S100A8_A9|0.00014049|7.881e-05|44.6/69.3/101|64.9|1024|
|A|ALT1_Proxy|0.042516|2.66e-05|202/317/562|286|1024|
|A|Kynurenine|0.083166|8.284e-05|23.8/35.8/52.5|31.1|1023|
|A|Extracellular_NAD|0.52922|6.837e-05|171/331/875|305|1024|
|B|Glucose|0.95972|3.087e-06|74.5/114/180|104|1024|
|B|Lactate|1.3253|2.613e-06|127/191/290|187|1024|
|B|Beta_Hydroxybutyrate|0.89117|1.939e-06|15/23.1/36.2|23.1|1024|
|B|Extracellular_GSH|0.33133|4.747e-06|43.5/65.9/98.3|7.41|1024|
|B|Uric_Acid|0.0052475|3.413e-06|574/868/1.28e+03|407|1024|
|B|Tryptophan|0.0013954|0.0001446|8.38/12.8/19.2|4.43|1024|
|B|Non_Urate_TAC|0|0|0/0/0|0|0|
|B|Insulin|0.061956|3.967e-05|16.6/196/497|181|1024|
|B|C_Peptide|0.0054461|0.001256|2.6/3.69/5.3|3.46|1024|
|B|Free_Cortisol|0.0016115|0.0002689|12.9/18.6/26.5|16.5|829|
|B|DHEA_S|0.0047536|3.613e-05|262/386/641|339|1024|
|B|Free_Testosterone|0.14657|0.0001235|0.324/158/704|147|1024|
|B|SHBG|0.007533|5.249e-05|74.2/109/152|102|1024|
|B|IL_6|0.11119|3.605e-05|11.6/223/496|212|1024|
|B|TNF_Alpha|0.28421|2.49e-05|73.6/378/729|356|1024|
|B|IL_17A|0.31411|3.061e-05|50.9/334/773|313|1024|
|B|hs_CRP|0.041251|0.0003705|7.69/11.2/16.4|10.6|1024|
|B|MMP_3|0.028257|0.0001786|80.2/419/1.06e+03|380|1023|
|B|Calprotectin_S100A8_A9|0.00025735|4.037e-05|91.9/131/184|123|1024|
|B|ALT1_Proxy|0.050289|4.08e-05|166/290/656|267|1024|
|B|Kynurenine|0.13498|4.614e-05|41.7/61.6/86.5|55.1|1024|
|B|Extracellular_NAD|0.50585|0.000135|106/238/877|223|1024|

SNR below unity flags weak local measurement information. High single-analyte SNR does not guarantee recovery when nuisance spectra are confounded. Source priors cannot establish clinical correlations. Frozen baseline rows, validity coverage and split definitions are in training/artifacts/baseline.json and splits.json; no test metrics are used for checkpoint selection.

## Information margin at the requested 5% range scale

Median nuisance-projected SNR below 20 means a local 5%-reference-width change has SNR below one under this linear approximation. This is an assay-update candidate screen, not a formal impossibility proof or clinical limit.

- Rev A Beta_Hydroxybutyrate: projected median SNR 11.38.
- Rev A Tryptophan: projected median SNR 2.345.
- Rev A C_Peptide: projected median SNR 1.736.
- Rev A Free_Cortisol: projected median SNR 8.078.
- Rev A hs_CRP: projected median SNR 5.284.
- Rev B Extracellular_GSH: projected median SNR 7.414.
- Rev B Tryptophan: projected median SNR 4.431.
- Rev B C_Peptide: projected median SNR 3.46.
- Rev B Free_Cortisol: projected median SNR 16.54.
- Rev B hs_CRP: projected median SNR 10.6.

Priorities for TRD v1.1 investigation include stronger C-peptide/cortisol reporter response, independent Trp/HSA separation, and a Rev B pre-filter Hb/RBC-spillover measurement. TAC requires a new independent measurement equation. Proposed hardware changes require wet-bench validation.

## Frozen baseline per-analyte metrics

MAPE excludes exactly zero truths; undefined statistics are NA. Range-normalized MAE uses healthy registry ISF width, including for pathological or sex-specific concentrations. Valid estimates are an availability criterion; they do not assert sensor accuracy. QC is the unchanged inverse qc_mask==7.

|Rev|Set|Subset|Analyte|Valid|Unavailable|R²|MAPE %|Range MAE %|
|---|---|---|---|---:|---:|---:|---:|---:|
|A|validation|full|Glucose|2400|0|0.996595|1.28383|4.44943|
|A|validation|full|Lactate|2400|0|0.998825|1.75037|1.51431|
|A|validation|full|Beta_Hydroxybutyrate|2400|0|0.899045|22.3952|7.55398|
|A|validation|full|Extracellular_GSH|2400|0|0.984369|3.42019|3.25427|
|A|validation|full|Uric_Acid|2400|0|0.997165|1.28138|1.37767|
|A|validation|full|Tryptophan|2400|0|-317.77|251.928|462.193|
|A|validation|full|Non_Urate_TAC|0|2400|NA|NA|NA|
|A|validation|full|Insulin|2400|0|0.963907|4.7205|18.0425|
|A|validation|full|C_Peptide|1751|649|-1.31127|125.988|124.064|
|A|validation|full|Free_Cortisol|1592|808|-39.7451|185.912|137.381|
|A|validation|full|DHEA_S|2400|0|0.955413|8.41566|4.65515|
|A|validation|full|Free_Testosterone|2400|0|0.955178|3.95421|128.142|
|A|validation|full|SHBG|2388|12|0.957668|14.7722|4.94215|
|A|validation|full|IL_6|2400|0|0.873363|4.71966|40.1018|
|A|validation|full|TNF_Alpha|2400|0|0.99916|1.52511|1.8352|
|A|validation|full|IL_17A|2400|0|0.988297|3.73236|6.3308|
|A|validation|full|hs_CRP|2050|350|0.98663|81.5323|42.8102|
|A|validation|full|MMP_3|2400|0|0.945259|5.58589|5.45122|
|A|validation|full|Calprotectin_S100A8_A9|2400|0|0.987069|6.12609|4.00742|
|A|validation|full|ALT1_Proxy|2400|0|0.974326|3.81305|5.00398|
|A|validation|full|Kynurenine|2384|16|0.827814|22.781|39.1539|
|A|validation|full|Extracellular_NAD|2400|0|0.997218|1.52885|1.06638|
|A|validation|qc|Glucose|1892|0|0.99677|1.238|4.29343|
|A|validation|qc|Lactate|1892|0|0.998989|1.62543|1.41842|
|A|validation|qc|Beta_Hydroxybutyrate|1892|0|0.922686|20.1175|6.72373|
|A|validation|qc|Extracellular_GSH|1892|0|0.98753|3.06351|2.93427|
|A|validation|qc|Uric_Acid|1892|0|0.997397|1.22521|1.32106|
|A|validation|qc|Tryptophan|1892|0|-299.197|257.39|470.844|
|A|validation|qc|Non_Urate_TAC|0|1892|NA|NA|NA|
|A|validation|qc|Insulin|1892|0|0.958334|4.9701|19.671|
|A|validation|qc|C_Peptide|1409|483|-0.676764|112.089|110.073|
|A|validation|qc|Free_Cortisol|1279|613|-29.1407|163.078|121.71|
|A|validation|qc|DHEA_S|1892|0|0.962869|7.65796|4.29486|
|A|validation|qc|Free_Testosterone|1892|0|0.948325|4.23211|140.665|
|A|validation|qc|SHBG|1887|5|0.968302|13.414|4.41321|
|A|validation|qc|IL_6|1892|0|0.851683|4.91324|44.9293|
|A|validation|qc|TNF_Alpha|1892|0|0.999153|1.48319|1.78151|
|A|validation|qc|IL_17A|1892|0|0.986823|3.78512|6.64292|
|A|validation|qc|hs_CRP|1645|247|0.990289|73.5923|38.5409|
|A|validation|qc|MMP_3|1892|0|0.936469|5.9018|5.79188|
|A|validation|qc|Calprotectin_S100A8_A9|1892|0|0.990194|5.37671|3.54938|
|A|validation|qc|ALT1_Proxy|1892|0|0.971502|3.92635|5.29587|
|A|validation|qc|Kynurenine|1882|10|0.863245|20.8541|35.6354|
|A|validation|qc|Extracellular_NAD|1892|0|0.997111|1.53175|1.08231|
|A|id|full|Glucose|12000|0|0.996625|1.26357|4.40939|
|A|id|full|Lactate|12000|0|0.998779|1.73292|1.48049|
|A|id|full|Beta_Hydroxybutyrate|12000|0|0.904638|21.1703|7.36964|
|A|id|full|Extracellular_GSH|12000|0|0.984819|3.41931|3.26186|
|A|id|full|Uric_Acid|12000|0|0.997207|1.3052|1.41217|
|A|id|full|Tryptophan|12000|0|-317.32|254.791|465.71|
|A|id|full|Non_Urate_TAC|0|12000|NA|NA|NA|
|A|id|full|Insulin|12000|0|0.963254|4.70418|17.9405|
|A|id|full|C_Peptide|8846|3154|-1.17002|127.234|122.54|
|A|id|full|Free_Cortisol|8017|3983|-41.5226|185.671|137.06|
|A|id|full|DHEA_S|11998|2|0.956233|8.45564|4.61342|
|A|id|full|Free_Testosterone|12000|0|0.946972|3.95415|126.517|
|A|id|full|SHBG|11954|46|0.961065|14.6198|4.84228|
|A|id|full|IL_6|12000|0|0.886826|4.76494|40.0404|
|A|id|full|TNF_Alpha|12000|0|0.999336|1.47351|1.54349|
|A|id|full|IL_17A|12000|0|0.989586|3.72364|6.41634|
|A|id|full|hs_CRP|10319|1681|0.989021|77.2134|41.7376|
|A|id|full|MMP_3|12000|0|0.907214|5.60768|5.6373|
|A|id|full|Calprotectin_S100A8_A9|12000|0|0.988296|5.70329|3.85601|
|A|id|full|ALT1_Proxy|12000|0|0.97114|3.81882|5.20387|
|A|id|full|Kynurenine|11940|60|0.831216|22.7316|38.7798|
|A|id|full|Extracellular_NAD|12000|0|0.997331|1.50289|1.05723|
|A|id|qc|Glucose|9713|0|0.996844|1.21225|4.23616|
|A|id|qc|Lactate|9713|0|0.998973|1.6175|1.38419|
|A|id|qc|Beta_Hydroxybutyrate|9713|0|0.926669|19.1493|6.58878|
|A|id|qc|Extracellular_GSH|9713|0|0.988068|3.09139|2.9499|
|A|id|qc|Uric_Acid|9713|0|0.997395|1.25439|1.35796|
|A|id|qc|Tryptophan|9713|0|-314.603|255.82|467.198|
|A|id|qc|Non_Urate_TAC|0|9713|NA|NA|NA|
|A|id|qc|Insulin|9713|0|0.962637|4.81412|18.6066|
|A|id|qc|C_Peptide|7300|2413|-0.654761|113.273|110.021|
|A|id|qc|Free_Cortisol|6637|3076|-30.3102|165.071|121.898|
|A|id|qc|DHEA_S|9713|0|0.965213|7.72224|4.21746|
|A|id|qc|Free_Testosterone|9713|0|0.939252|4.25737|140.701|
|A|id|qc|SHBG|9692|21|0.969777|13.144|4.34988|
|A|id|qc|IL_6|9713|0|0.879924|4.82435|41.8945|
|A|id|qc|TNF_Alpha|9713|0|0.99935|1.43391|1.51905|
|A|id|qc|IL_17A|9713|0|0.988481|3.71844|6.66709|
|A|id|qc|hs_CRP|8466|1247|0.991027|69.1285|37.9952|
|A|id|qc|MMP_3|9713|0|0.900883|5.82527|5.94607|
|A|id|qc|Calprotectin_S100A8_A9|9713|0|0.991042|5.11284|3.45992|
|A|id|qc|ALT1_Proxy|9713|0|0.96729|3.88342|5.3706|
|A|id|qc|Kynurenine|9693|20|0.864323|20.6837|35.437|
|A|id|qc|Extracellular_NAD|9713|0|0.997299|1.50026|1.05858|
|A|noise|full|Glucose|12000|0|0.980384|3.13261|10.9787|
|A|noise|full|Lactate|12000|0|0.993644|3.80627|3.39759|
|A|noise|full|Beta_Hydroxybutyrate|12000|0|0.691608|36.3945|13.1645|
|A|noise|full|Extracellular_GSH|12000|0|0.94271|6.56322|6.36719|
|A|noise|full|Uric_Acid|12000|0|0.984894|3.09575|3.3927|
|A|noise|full|Tryptophan|12000|0|-1355.62|509.065|936.249|
|A|noise|full|Non_Urate_TAC|0|12000|NA|NA|NA|
|A|noise|full|Insulin|12000|0|0.961513|4.99576|18.6783|
|A|noise|full|C_Peptide|7908|4092|-5.87331|239.655|219.088|
|A|noise|full|Free_Cortisol|8034|3966|-43.8703|191.654|141.683|
|A|noise|full|DHEA_S|12000|0|0.95241|8.97155|4.82727|
|A|noise|full|Free_Testosterone|12000|0|0.935731|5.42681|159.778|
|A|noise|full|SHBG|11730|270|0.885928|23.8755|8.27886|
|A|noise|full|IL_6|12000|0|0.905599|5.21002|41.2076|
|A|noise|full|TNF_Alpha|12000|0|0.998332|2.26456|2.43435|
|A|noise|full|IL_17A|12000|0|0.990318|4.05848|6.35208|
|A|noise|full|hs_CRP|9462|2538|0.970027|139.742|70.7996|
|A|noise|full|MMP_3|12000|0|0.932699|5.80067|5.58144|
|A|noise|full|Calprotectin_S100A8_A9|11997|3|0.964564|10.0043|6.67303|
|A|noise|full|ALT1_Proxy|12000|0|0.966613|4.11504|5.54013|
|A|noise|full|Kynurenine|11909|91|0.817813|23.4457|39.9419|
|A|noise|full|Extracellular_NAD|12000|0|0.993393|2.32865|1.64808|
|A|noise|qc|Glucose|9647|0|0.981539|3.07244|10.7921|
|A|noise|qc|Lactate|9647|0|0.994116|3.63872|3.29077|
|A|noise|qc|Beta_Hydroxybutyrate|9647|0|0.758638|33.3085|11.9045|
|A|noise|qc|Extracellular_GSH|9647|0|0.954132|5.95593|5.81418|
|A|noise|qc|Uric_Acid|9647|0|0.985478|3.0368|3.33576|
|A|noise|qc|Tryptophan|9647|0|-1406.71|524.885|964.969|
|A|noise|qc|Non_Urate_TAC|0|9647|NA|NA|NA|
|A|noise|qc|Insulin|9647|0|0.957652|5.10215|19.6406|
|A|noise|qc|C_Peptide|6474|3173|-4.09324|213.504|194.43|
|A|noise|qc|Free_Cortisol|6590|3057|-31.3891|169.594|124.967|
|A|noise|qc|DHEA_S|9647|0|0.962187|8.16676|4.38407|
|A|noise|qc|Free_Testosterone|9647|0|0.927218|5.70145|172.918|
|A|noise|qc|SHBG|9488|159|0.913069|21.857|7.42668|
|A|noise|qc|IL_6|9647|0|0.892173|5.27235|43.9334|
|A|noise|qc|TNF_Alpha|9647|0|0.99833|2.18542|2.39938|
|A|noise|qc|IL_17A|9647|0|0.989756|4.01536|6.45144|
|A|noise|qc|hs_CRP|7752|1895|0.977372|120.176|63.6198|
|A|noise|qc|MMP_3|9647|0|0.923766|6.02558|5.90248|
|A|noise|qc|Calprotectin_S100A8_A9|9647|0|0.972543|8.97745|5.95581|
|A|noise|qc|ALT1_Proxy|9647|0|0.96175|4.16552|5.68796|
|A|noise|qc|Kynurenine|9610|37|0.857641|21.353|36.1757|
|A|noise|qc|Extracellular_NAD|9647|0|0.993334|2.32128|1.65129|
|A|interference|full|Glucose|12000|0|0.9966|1.26074|4.38334|
|A|interference|full|Lactate|12000|0|0.998773|1.71827|1.5056|
|A|interference|full|Beta_Hydroxybutyrate|12000|0|0.902115|21.5378|7.47577|
|A|interference|full|Extracellular_GSH|12000|0|0.982505|3.65821|3.48713|
|A|interference|full|Uric_Acid|12000|0|0.997113|1.31094|1.42391|
|A|interference|full|Tryptophan|12000|0|-5992.02|633.669|1152.71|
|A|interference|full|Non_Urate_TAC|0|12000|NA|NA|NA|
|A|interference|full|Insulin|12000|0|0.966351|4.58114|17.1231|
|A|interference|full|C_Peptide|8798|3202|-1.32755|130.118|124.048|
|A|interference|full|Free_Cortisol|8062|3938|-40.5402|180.774|136.321|
|A|interference|full|DHEA_S|11999|1|0.956985|8.46738|4.59636|
|A|interference|full|Free_Testosterone|12000|0|0.945017|4.15251|134.81|
|A|interference|full|SHBG|11958|42|0.960959|14.342|4.81706|
|A|interference|full|IL_6|12000|0|0.910496|4.76011|40.5295|
|A|interference|full|TNF_Alpha|12000|0|0.999302|1.48042|1.56134|
|A|interference|full|IL_17A|12000|0|0.991384|3.65407|5.87927|
|A|interference|full|hs_CRP|10353|1647|0.989909|83.9084|41.6042|
|A|interference|full|MMP_3|12000|0|0.931252|5.44723|5.17378|
|A|interference|full|Calprotectin_S100A8_A9|12000|0|0.988221|5.79947|3.85664|
|A|interference|full|ALT1_Proxy|12000|0|0.970415|3.73137|4.82684|
|A|interference|full|Kynurenine|11923|77|0.834452|22.7511|38.8052|
|A|interference|full|Extracellular_NAD|12000|0|0.997334|1.49169|1.04913|
|A|interference|qc|Glucose|2346|0|0.996667|1.21424|4.18791|
|A|interference|qc|Lactate|2346|0|0.998871|1.62121|1.40992|
|A|interference|qc|Beta_Hydroxybutyrate|2346|0|0.92731|19.4548|6.63017|
|A|interference|qc|Extracellular_GSH|2346|0|0.986188|3.3798|3.20675|
|A|interference|qc|Uric_Acid|2346|0|0.997385|1.25241|1.36455|
|A|interference|qc|Tryptophan|2346|0|-1598.93|476.233|870.384|
|A|interference|qc|Non_Urate_TAC|0|2346|NA|NA|NA|
|A|interference|qc|Insulin|2346|0|0.968048|4.73282|17.6303|
|A|interference|qc|C_Peptide|1773|573|-0.981343|119.733|114.055|
|A|interference|qc|Free_Cortisol|1603|743|-32.8335|165.167|126.059|
|A|interference|qc|DHEA_S|2346|0|0.964721|7.80746|4.23146|
|A|interference|qc|Free_Testosterone|2346|0|0.937663|4.53629|154.033|
|A|interference|qc|SHBG|2343|3|0.970361|12.581|4.30361|
|A|interference|qc|IL_6|2346|0|0.908503|4.96403|43.8391|
|A|interference|qc|TNF_Alpha|2346|0|0.999279|1.43199|1.53178|
|A|interference|qc|IL_17A|2346|0|0.99193|3.71114|6.28118|
|A|interference|qc|hs_CRP|2060|286|0.991117|74.2103|37.8358|
|A|interference|qc|MMP_3|2346|0|0.90076|5.79316|5.5219|
|A|interference|qc|Calprotectin_S100A8_A9|2346|0|0.990615|5.16648|3.44784|
|A|interference|qc|ALT1_Proxy|2346|0|0.98249|3.76697|4.46755|
|A|interference|qc|Kynurenine|2340|6|0.868465|21.3418|36.1041|
|A|interference|qc|Extracellular_NAD|2346|0|0.997332|1.46958|1.04882|
|B|validation|full|Glucose|2400|0|0.997203|1.13981|4.02136|
|B|validation|full|Lactate|2400|0|0.99915|1.274|1.18329|
|B|validation|full|Beta_Hydroxybutyrate|2400|0|0.97306|11.4328|3.81301|
|B|validation|full|Extracellular_GSH|2400|0|0.0784075|24.5957|22.9104|
|B|validation|full|Uric_Acid|2400|0|0.997623|1.16804|1.27251|
|B|validation|full|Tryptophan|2400|0|-3.40273|32.2216|59.2939|
|B|validation|full|Non_Urate_TAC|0|2400|NA|NA|NA|
|B|validation|full|Insulin|2400|0|0.845659|7.25798|34.2848|
|B|validation|full|C_Peptide|2023|377|0.469848|63.5089|61.7493|
|B|validation|full|Free_Cortisol|1885|515|-8.87758|91.3539|70.1562|
|B|validation|full|DHEA_S|2400|0|0.982955|5.20108|2.9341|
|B|validation|full|Free_Testosterone|2400|0|0.682691|9.77781|378.726|
|B|validation|full|SHBG|2400|0|0.989789|7.49732|2.52281|
|B|validation|full|IL_6|2400|0|0.871474|6.04752|52.9392|
|B|validation|full|TNF_Alpha|2400|0|0.999059|1.42135|1.6786|
|B|validation|full|IL_17A|2400|0|0.973301|4.44946|9.17306|
|B|validation|full|hs_CRP|2220|180|0.996486|44.0718|22.7538|
|B|validation|full|MMP_3|2400|0|0.845301|8.83619|9.09872|
|B|validation|full|Calprotectin_S100A8_A9|2400|0|0.996766|2.95782|2.07858|
|B|validation|full|ALT1_Proxy|2400|0|0.897367|5.20341|8.19239|
|B|validation|full|Kynurenine|2400|0|0.941793|13.0008|22.9519|
|B|validation|full|Extracellular_NAD|2400|0|0.995516|1.78913|1.32717|
|B|validation|qc|Glucose|1967|0|0.997167|1.12642|3.96293|
|B|validation|qc|Lactate|1967|0|0.99919|1.23148|1.15933|
|B|validation|qc|Beta_Hydroxybutyrate|1967|0|0.979244|10.436|3.46456|
|B|validation|qc|Extracellular_GSH|1967|0|0.324549|22.3096|20.7277|
|B|validation|qc|Uric_Acid|1967|0|0.997671|1.15625|1.2629|
|B|validation|qc|Tryptophan|1967|0|-3.53342|32.1485|58.9043|
|B|validation|qc|Non_Urate_TAC|0|1967|NA|NA|NA|
|B|validation|qc|Insulin|1967|0|0.829318|7.49802|35.738|
|B|validation|qc|C_Peptide|1688|279|0.549572|59.2484|57.3795|
|B|validation|qc|Free_Cortisol|1586|381|-7.00053|83.8598|64.3105|
|B|validation|qc|DHEA_S|1967|0|0.984934|4.88008|2.75875|
|B|validation|qc|Free_Testosterone|1967|0|0.652609|10.436|406.421|
|B|validation|qc|SHBG|1967|0|0.991509|6.78927|2.33661|
|B|validation|qc|IL_6|1967|0|0.850667|6.26803|57.0231|
|B|validation|qc|TNF_Alpha|1967|0|0.999063|1.42203|1.66482|
|B|validation|qc|IL_17A|1967|0|0.970817|4.55791|9.72586|
|B|validation|qc|hs_CRP|1837|130|0.997128|41.3793|21.0153|
|B|validation|qc|MMP_3|1967|0|0.821536|9.17809|9.40931|
|B|validation|qc|Calprotectin_S100A8_A9|1967|0|0.997286|2.70085|1.92551|
|B|validation|qc|ALT1_Proxy|1967|0|0.887167|5.37012|8.67083|
|B|validation|qc|Kynurenine|1967|0|0.950691|11.9879|21.1953|
|B|validation|qc|Extracellular_NAD|1967|0|0.995365|1.82279|1.3472|
|B|id|full|Glucose|12000|0|0.997163|1.13173|3.95017|
|B|id|full|Lactate|12000|0|0.999266|1.2854|1.18541|
|B|id|full|Beta_Hydroxybutyrate|12000|0|0.974702|11.3264|3.83902|
|B|id|full|Extracellular_GSH|12000|0|0.13292|24.1028|22.2461|
|B|id|full|Uric_Acid|12000|0|0.997757|1.14763|1.25253|
|B|id|full|Tryptophan|12000|0|-3.42566|32.3517|59.7609|
|B|id|full|Non_Urate_TAC|0|12000|NA|NA|NA|
|B|id|full|Insulin|12000|0|0.868739|6.82332|30.6942|
|B|id|full|C_Peptide|10186|1814|0.404971|66.0599|63.8523|
|B|id|full|Free_Cortisol|9488|2512|-9.08369|92.8215|69.9367|
|B|id|full|DHEA_S|12000|0|0.983783|5.05535|2.87224|
|B|id|full|Free_Testosterone|12000|0|0.696738|10.1224|381.215|
|B|id|full|SHBG|11999|1|0.989385|7.58111|2.53399|
|B|id|full|IL_6|12000|0|0.869204|6.17659|57.6084|
|B|id|full|TNF_Alpha|12000|0|0.999124|1.38847|1.61293|
|B|id|full|IL_17A|12000|0|0.973217|4.28606|8.50706|
|B|id|full|hs_CRP|11174|826|0.997087|42.2328|22.5573|
|B|id|full|MMP_3|12000|0|0.825512|8.86576|9.39273|
|B|id|full|Calprotectin_S100A8_A9|12000|0|0.99648|3.08907|2.12458|
|B|id|full|ALT1_Proxy|12000|0|0.919105|4.99054|7.25159|
|B|id|full|Kynurenine|11999|1|0.945361|13.0942|22.4512|
|B|id|full|Extracellular_NAD|12000|0|0.995578|1.80423|1.31652|
|B|id|qc|Glucose|9698|0|0.997253|1.11572|3.89113|
|B|id|qc|Lactate|9698|0|0.999286|1.2415|1.15402|
|B|id|qc|Beta_Hydroxybutyrate|9698|0|0.980372|10.3508|3.46996|
|B|id|qc|Extracellular_GSH|9698|0|0.327416|21.707|20.1688|
|B|id|qc|Uric_Acid|9698|0|0.997832|1.13018|1.23131|
|B|id|qc|Tryptophan|9698|0|-3.46159|32.2062|59.3945|
|B|id|qc|Non_Urate_TAC|0|9698|NA|NA|NA|
|B|id|qc|Insulin|9698|0|0.85592|7.14657|32.5321|
|B|id|qc|C_Peptide|8408|1290|0.525138|60.4456|58.5735|
|B|id|qc|Free_Cortisol|7815|1883|-7.20754|85.1516|64.2434|
|B|id|qc|DHEA_S|9698|0|0.985645|4.758|2.71556|
|B|id|qc|Free_Testosterone|9698|0|0.657077|11.0153|417.773|
|B|id|qc|SHBG|9698|0|0.991609|6.89473|2.30689|
|B|id|qc|IL_6|9698|0|0.871344|6.39201|59.5503|
|B|id|qc|TNF_Alpha|9698|0|0.99911|1.38422|1.61779|
|B|id|qc|IL_17A|9698|0|0.97024|4.41802|9.00295|
|B|id|qc|hs_CRP|9115|583|0.997573|39.0369|20.6384|
|B|id|qc|MMP_3|9698|0|0.807647|9.37424|9.99067|
|B|id|qc|Calprotectin_S100A8_A9|9698|0|0.997158|2.82918|1.95488|
|B|id|qc|ALT1_Proxy|9698|0|0.925153|5.15521|7.33819|
|B|id|qc|Kynurenine|9698|0|0.953196|12.0816|20.9526|
|B|id|qc|Extracellular_NAD|9698|0|0.995303|1.85367|1.35741|
|B|noise|full|Glucose|12000|0|0.982446|2.93423|10.241|
|B|noise|full|Lactate|12000|0|0.995178|3.13373|2.86551|
|B|noise|full|Beta_Hydroxybutyrate|12000|0|0.920517|19.071|6.81264|
|B|noise|full|Extracellular_GSH|12000|0|-0.845096|35.1228|32.5849|
|B|noise|full|Uric_Acid|12000|0|0.986021|2.91133|3.17104|
|B|noise|full|Tryptophan|12000|0|-11.1528|55.0374|101.906|
|B|noise|full|Non_Urate_TAC|0|12000|NA|NA|NA|
|B|noise|full|Insulin|12000|0|0.86158|7.11374|31.7943|
|B|noise|full|C_Peptide|9101|2899|-0.705965|113.418|109.002|
|B|noise|full|Free_Cortisol|9527|2473|-9.09655|92.7599|70.3875|
|B|noise|full|DHEA_S|12000|0|0.981898|5.27252|3.00632|
|B|noise|full|Free_Testosterone|12000|0|0.699284|11.159|394.914|
|B|noise|full|SHBG|11969|31|0.968545|13.0523|4.38388|
|B|noise|full|IL_6|12000|0|0.889499|6.26473|56.066|
|B|noise|full|TNF_Alpha|12000|0|0.997602|2.08581|2.56601|
|B|noise|full|IL_17A|12000|0|0.970978|4.55356|8.96447|
|B|noise|full|hs_CRP|10528|1472|0.9909|71.7678|37.9955|
|B|noise|full|MMP_3|12000|0|0.790264|9.04449|9.48971|
|B|noise|full|Calprotectin_S100A8_A9|12000|0|0.990514|5.10484|3.50505|
|B|noise|full|ALT1_Proxy|12000|0|0.904647|5.17415|7.4737|
|B|noise|full|Kynurenine|12000|0|0.941502|13.2434|22.9876|
|B|noise|full|Extracellular_NAD|12000|0|0.987272|2.93317|2.18858|
|B|noise|qc|Glucose|9746|0|0.982654|2.91939|10.1777|
|B|noise|qc|Lactate|9746|0|0.995266|3.08675|2.83292|
|B|noise|qc|Beta_Hydroxybutyrate|9746|0|0.935155|17.5211|6.24843|
|B|noise|qc|Extracellular_GSH|9746|0|-0.486887|32.5862|30.1757|
|B|noise|qc|Uric_Acid|9746|0|0.986197|2.89654|3.15472|
|B|noise|qc|Tryptophan|9746|0|-10.9463|54.1994|100.356|
|B|noise|qc|Non_Urate_TAC|0|9746|NA|NA|NA|
|B|noise|qc|Insulin|9746|0|0.845411|7.47522|33.9731|
|B|noise|qc|C_Peptide|7519|2227|-0.295924|102.486|98.8625|
|B|noise|qc|Free_Cortisol|7878|1868|-6.97849|84.4342|64.2283|
|B|noise|qc|DHEA_S|9746|0|0.983847|4.98138|2.85731|
|B|noise|qc|Free_Testosterone|9746|0|0.659342|12.0014|427.995|
|B|noise|qc|SHBG|9736|10|0.9746|11.8841|3.98642|
|B|noise|qc|IL_6|9746|0|0.887439|6.45918|57.8362|
|B|noise|qc|TNF_Alpha|9746|0|0.997561|2.06854|2.59425|
|B|noise|qc|IL_17A|9746|0|0.967378|4.66223|9.38|
|B|noise|qc|hs_CRP|8644|1102|0.992413|64.4056|34.9887|
|B|noise|qc|MMP_3|9746|0|0.760535|9.56887|10.2185|
|B|noise|qc|Calprotectin_S100A8_A9|9746|0|0.992297|4.64142|3.19524|
|B|noise|qc|ALT1_Proxy|9746|0|0.891854|5.3554|7.76033|
|B|noise|qc|Kynurenine|9746|0|0.950556|12.2073|21.3449|
|B|noise|qc|Extracellular_NAD|9746|0|0.986349|3.01286|2.25998|
|B|interference|full|Glucose|12000|0|0.997282|1.12501|3.95437|
|B|interference|full|Lactate|12000|0|0.999209|1.28999|1.15971|
|B|interference|full|Beta_Hydroxybutyrate|12000|0|0.974612|11.1684|3.81523|
|B|interference|full|Extracellular_GSH|12000|0|-5.48023|73.8181|70.5178|
|B|interference|full|Uric_Acid|12000|0|0.997752|1.13931|1.23971|
|B|interference|full|Tryptophan|12000|0|-3.75027|34.5471|63.7218|
|B|interference|full|Non_Urate_TAC|0|12000|NA|NA|NA|
|B|interference|full|Insulin|12000|0|0.870826|6.79785|30.3999|
|B|interference|full|C_Peptide|10186|1814|0.401756|66.3898|64.2119|
|B|interference|full|Free_Cortisol|9558|2442|-8.72514|92.1901|69.1474|
|B|interference|full|DHEA_S|12000|0|0.983342|4.98874|2.86425|
|B|interference|full|Free_Testosterone|12000|0|0.696657|10.218|386.797|
|B|interference|full|SHBG|11998|2|0.989538|7.517|2.52579|
|B|interference|full|IL_6|12000|0|0.858652|6.11979|57.5459|
|B|interference|full|TNF_Alpha|12000|0|0.999088|1.38332|1.68269|
|B|interference|full|IL_17A|12000|0|0.96981|4.35468|9.10203|
|B|interference|full|hs_CRP|11128|872|0.996715|42.708|22.6373|
|B|interference|full|MMP_3|12000|0|0.821099|8.66676|9.12745|
|B|interference|full|Calprotectin_S100A8_A9|12000|0|0.99672|3.05331|2.12112|
|B|interference|full|ALT1_Proxy|12000|0|0.898618|5.01455|7.64761|
|B|interference|full|Kynurenine|11998|2|0.944955|12.837|22.4433|
|B|interference|full|Extracellular_NAD|12000|0|0.995447|1.80748|1.32538|
|B|interference|qc|Glucose|2474|0|0.997537|1.07096|3.82477|
|B|interference|qc|Lactate|2474|0|0.99921|1.19138|1.09404|
|B|interference|qc|Beta_Hydroxybutyrate|2474|0|0.979766|11.2902|3.5358|
|B|interference|qc|Extracellular_GSH|2474|0|-3.53051|61.2557|58.5456|
|B|interference|qc|Uric_Acid|2474|0|0.997929|1.09334|1.20106|
|B|interference|qc|Tryptophan|2474|0|-4.06624|34.4532|63.3563|
|B|interference|qc|Non_Urate_TAC|0|2474|NA|NA|NA|
|B|interference|qc|Insulin|2474|0|0.841184|7.48602|36.7095|
|B|interference|qc|C_Peptide|2156|318|0.539661|58.4427|59.5202|
|B|interference|qc|Free_Cortisol|2038|436|-6.99235|84.1055|63.6477|
|B|interference|qc|DHEA_S|2474|0|0.985798|4.67488|2.67194|
|B|interference|qc|Free_Testosterone|2474|0|0.649604|11.5054|438.706|
|B|interference|qc|SHBG|2474|0|0.992344|6.87187|2.25344|
|B|interference|qc|IL_6|2474|0|0.888116|6.04664|54.9682|
|B|interference|qc|TNF_Alpha|2474|0|0.99907|1.32869|1.67709|
|B|interference|qc|IL_17A|2474|0|0.966593|4.44444|9.78538|
|B|interference|qc|hs_CRP|2318|156|0.997025|35.9201|20.9495|
|B|interference|qc|MMP_3|2474|0|0.823757|9.01839|9.49352|
|B|interference|qc|Calprotectin_S100A8_A9|2474|0|0.997403|2.76008|1.92819|
|B|interference|qc|ALT1_Proxy|2474|0|0.91957|5.08403|7.60455|
|B|interference|qc|Kynurenine|2474|0|0.953268|11.5925|20.482|
|B|interference|qc|Extracellular_NAD|2474|0|0.995267|1.83197|1.34888|
