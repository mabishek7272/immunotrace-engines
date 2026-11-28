# IMMUNOTRACE Optical Transmission and Raman Forward Engine

IMT-007 implements the requested 22-analyte, 25-channel transmission, 3-channel fluorescence, and 16×256 Raman equilibrium model in Rust. The physics kernel is always no_std, uses fixed arrays and caller-owned output, forbids unsafe code, and has no allocator dependency. Host build-time DOCX/JSON parsing uses Rust only.

The numerical engine is implemented and tested. **A fully calibrated cohort simulator is not complete:** the project does not contain a complete 25×22 extinction matrix, three off-grid fluorescence absorption calibrations, per-spot linewidths, or detector calibration. The CLI requires those data or an explicit artificial fixture flag. Fixture outputs are not physiological optical predictions.

## Discovered sources and exact paths

Paths below are relative to the parent Immunotrace directory. Existing files are read only.

| Source | Extracted schema and use |
|---|---|
| Data/immunotrace_dataset_v1_0/dataset_card_audit.json | 22 indexed biomarkers; names, native units, molar conversion, plasma healthy low/high, ISF partition, pathological maxima, spot index, Kd, kon/koff, EC50, reporter and reference shifts. Also 25 wavelengths and the existing 18×256 tensor specification. Build-time source of typed analyte/spot constants. |
| Data/immunotrace_dataset_v1_0/metadata_manifest.csv | sample/pair/patient IDs, phenotype, timepoint, sex, meal, QC, volume, hemolysis, oxygenation, and 22 native-unit ISF concentrations. Runtime cohort source; conversion to molarity does not apply partition a second time. |
| Data/immunotrace_dataset_v1_0/IMMUNOTRACE_RevA_12000_Spectra.xlsx | Workbook sheets: Executive_Audit_Summary, Biomarker_Registry_TRDv1, Metadata_22_Analytes, Zone1_EC_Stage1_Optics, Stage2_18Spot_SERS_Peaks, Sample_Raw_SERS_256bins. Not used as a second numeric source. |
| R&D doc/IMMUNOTRACE Spectral Parameter Library.docx | Direct OOXML extraction of the 25×2 oxy/deoxy Hb extinction table and native urate/tryptophan peaks. Other entries include ranges, estimates, or explicitly absent measurements, retained as unresolved rather than inferred. |
| R&D doc/IMMUNOTRACE 22-Analyte Panel Reference Ranges.docx | Stratified clinical/plasma/ISF ranges, disease context and modality feasibility. Not a complete unambiguous numeric cohort distribution. |
| R&D doc/IMMUNOTRACE System Architecture TRD.docx | Updated 18-spot Rev A architecture, kinetic and sandwich regimes, alternative reference peak and volume/hemolysis QC. Conflicts described below. |
| R&D doc/IMMUNOTRACE Dual-Track Regulatory Dossier.docx | Supporting project documentation, not a calibration source. |
| R&D doc/IMMUNOTRACE Risk and Traceability Matrix.docx | Supporting risk/traceability document. |
| R&D doc/IMMUNOTRACE OCR Trigger Database Design.docx | Food-trigger database design, not optical calibration. |
| R&D doc/gemini chat 1 Immunotrace app.docx | Earlier research transcript with binder alternatives; does not override the numeric registry. |
| Data/RPPG_Vitals_Report_anonymized.csv | Vitals and acquisition metadata; not used as ISF analyte or spectral calibration. |

The dataset directory moved from the workspace root into Data during discovery. No original Python simulator or Rust crate was present on disk despite stale IDE tabs.

The wavelength grid is 260, 280, 293, 340, 365, 410, 415, 435, 460, 485, 510, 535, 560, 585, 610, 645, 680, 705, 730, 760, 810, 860, 900, 940, 970 nm. The sourced oxy/deoxy coefficients at 415 nm are 523080 and 353222 M⁻¹ cm⁻¹; urate at 293 nm is 12600 and tryptophan at 280 nm is 5500. Missing matrix cells are represented by None in KNOWN_ANALYTE_EPSILON, not by asserted physical zeroes.

Registry analyte order is Glucose, Lactate, Beta_Hydroxybutyrate, Extracellular_GSH, Uric_Acid, Tryptophan, Non_Urate_TAC, Insulin, C_Peptide, Free_Cortisol, DHEA_S, Free_Testosterone, SHBG, IL_6, TNF_Alpha, IL_17A, hs_CRP, MMP_3, Calprotectin_S100A8_A9, ALT1_Proxy, Kynurenine, Extracellular_NAD. Numeric reference ranges are generated directly into ANALYTES; human-reference prose and sex stratification are not collapsed into invented disease distributions.

## Source precedence and model scope

The user-requested 16-spot layout takes precedence for this engine: registry active spots 0–13 map to insulin through kynurenine; spot 14 is the blank and spot 15 is a linear volume anchor. Registry spot 14 (NAD) and the later 18-spot TRD are not silently reinterpreted. All 22 input analytes remain available to transmission; NADH fluorescence requires an explicit species fraction because total NAD is not NADH.

The requested equilibrium Langmuir law and fixed 718 cm⁻¹ reference are implemented. The later TRD instead calls for kinetic/sandwich modes, 18 spots, and relocation of the reference on DTNB spots. The spectral document identifies the 718 region as C–S/ring vibration rather than direct Au–S stretch. This engine is not an implementation of that revised production TRD or its electrochemical subsystem.

The 25-channel grid does not sample exactly 541/577 nm. The sourced Hb table evaluates the Q-band flanks at the actual channels. No invented channels or Gaussian Hb peaks are substituted. Off-grid fluorescence absorption is explicitly supplied at 280/355, 340/450, and 365/480 nm, in that order.

## Run

From this directory:

```sh
cargo test --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo check -p optics-core --no-default-features --locked
cargo run --release -p optics-cli -- --fixture --count 1000 --seed 20261125 --threads 4 --cohorts HEALTHY_HOMEOSTATIC,PCOS_INSULIN_RESISTANT,RA_PRODROMAL_FLARE,IBD_XENOBIOTIC_TRIGGER --output verification/batch.jsonl
```

Create the output directory beforehand. Existing output files are never overwritten. Omit --fixture and supply --calibration FILE for externally completed calibration. Use --format csv for a wide CSV containing every spectral value. --noise 0 disables all detector noise, clipping and cosmic events; finite-noise runs produce continuous ADC-equivalent counts clipped to --adc-max (not rounded integers). Dark baseline is deterministic, with photoelectron Poisson noise and independent electronic Gaussian noise.

--threads controls a dedicated Rayon pool (0 selects the library default). RNG stream ID is the output index, so scheduling and thread count do not change results. Determinism is verified on the same platform and locked dependency graph; transcendental calculations are not claimed bitwise identical across different CPU architectures.

## Calibration and cohort interfaces

Calibration is a required-field serde struct in optics-core. --write-fixture-calibration PATH exports an **artificial** shape example. It cannot be loaded as a valid sourced calibration unchanged: production loading checks its known epsilon cells against the generated source values. All other matrix entries and detector settings require actual calibration. Unknown fields are not a substitute for required fields. The fixture is opt-in in both CLI and library.

Units: epsilon M⁻¹ cm⁻¹, concentrations mol/L, volume µL, hemolysis percent whole blood, Raman shifts and Lorentzian halfwidths cm⁻¹. Transmission path is fixed at 1 cm and buffer at 18 µL. Hb is on the tetramer basis (150 g/L whole blood / 64500 g/mol). Water absorbance is multiplied by (18 + V × water_isf_fraction)/(18 + V). Scatter/background terms must include any independently calibrated matrix contributions such as albumin. Fluorescence gain includes quantum yield and instrument brightness. Its background absorption contains non-panel matrix effects.

SERS background uses raw wavenumber: b0 + b1*x + b2*x². All sampled background values must be nonnegative. Cosmic probability is per spot per spectrum; an event adds one single-bin spike. At zero noise, it is disabled. Reference peak amplitudes, blank signal and sodium gain are calibration inputs, not literature claims.

The manifest path supports source cohort resampling with replacement and retains original source/pair IDs. It does not create new disease physiology or preserve complete pairs when subsampling individual records. Existing metadata determines the available timepoints; they are not relabeled +45/+90/+120.

For paired delta kinetics or nutraceutical experiments, --profile FILE accepts CohortProfile JSON with name, provenance, baseline_isf_molar (22 low/high pairs), and timepoint_factors (4×22 for baseline, +45, +90, +120). A seeded uniform baseline is shared by each four-record subject. --count truncates the last quartet if needed. This supports explicit supplied experimental models; no missing PCOS/RA/IBD/nutraceutical factors are invented. There are no validated built-in profiles for those time-resolved mechanisms.

## Embedded and validation limits

Spectrum is about 33 KiB. Call forward_into with persistent caller-owned storage and provision stack/static memory appropriately; calibration and temporary values also consume memory. The kernel compiles without std or alloc, but this alone does not establish ESP32-S3 timing or stack safety. The ESP Xtensa toolchain and esp-idf-hal integration are not present and remain unverified.

Tests cover linear absorbance, all binder midpoints and saturation bounds, excitation/emission inner-filter monotonicity, Hb/dilution/volume scaling, blank independence, detector limits, zero-noise identity, invalid inputs, JSON dimensions, source equality, paired kinetics, and thread-independent deterministic noise. Artificial fixtures validate equations, not clinical accuracy or assay feasibility.
