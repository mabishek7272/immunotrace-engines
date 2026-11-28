# IMT-007 chemometric inversion audit

Verified 2026-11-25 on aarch64-apple-darwin with rustc 1.100.0.

The deterministic no_std preprocessor, corrected Rev B scaling, four-timepoint scenario API, interference controls, C ABI and bare-metal compilation are implemented. **The requested exact inverse for all 22 analytes and ESP32-S3 runtime gate remain open:** TAC has no forward measurement, and no dock timing measurement is available.

## Verification status

| Gate | Result |
|---|---|
| Workspace tests with optics-core/ffi | 35 passed, zero failures |
| Clippy all targets with warnings denied | Passed |
| Format check | Passed |
| Zero heap allocations in cache construction and preprocessing | Passed allocator-count test |
| Calibrated noiseless round trips, Rev A/B | 21 identifiable analytes, <1e-3 relative error with explicitly noiseless telemetry |
| TAC inverse | Impossible under current equations; valid bit 6 cleared |
| Canonical source vectors | Retained; Rev B hemolysis expectation intentionally scaled 100× |
| Workbook parity and population checks | Passed for existing Rev A references |
| RISC-V bare-metal no_std + FFI cargo check and build | Passed riscv32imc-unknown-none-elf |
| C header, ABI sizes, host static-library link and function call | Passed |
| ESP32-S3 Xtensa/esp-idf-hal integration and <50 ms on-device timing | Unverified |

The earlier TRD report is archived at legacy/TRD-report-before-inversion.md. Its missing Rev B correction is superseded here. Existing fixture/source audit artifacts remain available.

## Mathematical scope

Non_Urate_TAC (index 6) is never used by the canonical forward measurement equations. A test changes TAC 100-fold and confirms identical EC, absorption, fluorescence and Raman outputs. Therefore no deterministic function of these measurements can recover TAC uniquely. Channel 340/460 is NADH/AGE, so interpreting it as TAC would change the physical model. TAC is represented by a cleared validity bit and null benchmark metrics, not a fabricated concentration.

Noiseless tests cover both revisions, fixed physical cases and 100 fresh subjects per revision, using independently supplied temperature, sodium concentration and MBA gain plus Telemetry::noiseless(). The zero-noise declaration disables noise regularization. Hard censoring intentionally biases true values beyond the production cap or below the detection threshold; exact round-trip accuracy is not asserted there. The nominal raw Na assumption 0.140 M cannot recover exact dilution when the source varies raw Na. Similarly, MBA amplitude jitter cannot be separated uniquely from concentration by its reporter/reference ratio alone. Noisy audit uses nominal values and does not access latent truth for these calibrations.

Five-point median despiking replaces only isolated positive outliers; applying a full median smoother to every bin would distort source Lorentzian peaks. Raman templates fit reporter plus internal reference jointly, including the DTNB sideband, rather than assuming sampled peak ratios have zero cross-talk. Spot 16 background is subtracted. Spot 17 is a fouling diagnostic because the source does not add IgG fouling to active spots; blanket subtraction would introduce error.

Eleven-component NNLS separates optical chromophores, Hb, scattering and water. Non-Hb fitted terms are subtracted before six-band OMLC unmixing. Rev B filtrate Hb is compared to the 2.5σ detection limit before scaling by 1/0.01 and applying EC GSH correction. Suppressed Hb is returned as zero with a below-LOD warning; zero is a detection decision, not proof of absent blood. Primary IFE correction is returned for all three fluorescence mixtures; HSA/FRET is subtracted to recover tryptophan.

All concentrations are in native registry units. Plasma equivalents divide by registry partition ratios. Composite HOMA-IR and Kyn/Trp indices are calculated from those equivalents. Validity flags indicate finite identifiability, not assay reliability; QC flags and unavailable masks must be consumed.

## Numerical stability refinements

Production telemetry now includes detector_noise_sigma_au, default 0.0015 AU. Telemetry::noiseless() sets it to zero and disables the noise-dependent deadband and Mode B cap for mathematical diagnostic round trips. Negative/non-finite sigma is rejected.

- All canonical Mode B inversions clamp normalized signal to [1e-6, 0.965]. Signals strictly above 0.965 return a bounded estimate with warning bit 3, retaining the analyte validity bit. Below-floor values use warning bit 5. Existing invalid/unavailable warning bit 1 is retained for missing references and failed kinetic inversions.
- The 0.965 cap is the requested uniform policy. It is not derived from each analyte's path_plasma_max: the corresponding native concentration depends on EC50, dilution and partitioning. It is a censored upper-limit estimate and can understate genuinely high concentrations.
- Rev B uses a pre-scaling Hb-total threshold computed from the six-band two-column OMLC least-squares covariance: 2.5 × sigma_A × sqrt((aa+bb-2ab)/(aa*bb-ab²)). This has mol/L units. At sigma_A=0.0015 AU the threshold is 5.48475177616e-09 M of optical filtrate Hb. The first-order calculation assumes independent channel noise and does not include covariance from nuisance-chromophore estimation.
- The five-point median despiker now requires center/neighbor contrast >1.3 as well as the existing absolute residual checks. The narrowest source Lorentzian has at most approximately 1.25 contrast on this grid. This preserves real near-saturation peaks that an absolute spike threshold alone could clip.

Tests cover cap/floor boundaries, bounded flagged estimates for all Mode B spots in Rev A/B, noiseless near-saturation recovery, Hb uncertainty propagation, above/below-LOD scaling and GSH subtraction, zero allocation, subset metric counts and undefined R².

## Noisy 24,000-spectrum benchmark

Command: cargo run --release -p optics-cli --example inversion_benchmark

Each revision processes the same 12,000 source-distribution spectra at seed 20261125 and noise scale 1. The benchmark uses measured chamber temperature with nominal sodium/MBA calibration, without true dilution or Hb inputs.

The unfiltered table retains the entire 12,000-record cohort. Per-analyte metrics use finite identifiable estimates, with unavailable counts in JSON. Bounded saturation/floor estimates are included, never dropped.

The second table compares that cohort with inverse hardware-QC passing samples only: estimated volume >=1.50 µL, estimated pre-filter hemolysis <1.00%, and measured A970 >=0.145 AU. This is inverse qc_mask==7, not the simulator's truth-derived QC. No additional concentration/saturation or phenotype filter is applied. R² is recomputed using the truth variance of each corresponding valid subset. Empty/constant/one-record cases return null rather than invented R².

### Rev A population

- Returned 12000 samples; failed calls 0.
- Inverse QC passes: 9632 / 12000 (80.2667%).
- Samples with bounded Mode B saturation: 968; bounded floor: 0.
- Samples with Rev B Hb below detection limit: 0.
- Mean preprocessing: 0.116221 ms; observed maximum: 0.551833 ms.
- Volume MAE: 0.031477 µL; pre-filter Hb MAE: 0.004804 percentage points.

### Rev B population

- Returned 12000 samples; failed calls 0.
- Inverse QC passes: 9682 / 12000 (80.6833%).
- Samples with bounded Mode B saturation: 2743; bounded floor: 0.
- Samples with Rev B Hb below detection limit: 7103.
- Mean preprocessing: 0.117634 ms; observed maximum: 0.162333 ms.
- Volume MAE: 0.035061 µL; pre-filter Hb MAE: 0.072003 percentage points.

Cache construction, simulation and measurement copies are excluded from per-call timing. These host timings do not establish the ESP32-S3 runtime target.

### Full 12,000-record cohorts

| Rev | Analyte | Valid estimates / 12000 | RMSE (native units) | MAE (native units) | R² |
|---|---|---:|---:|---:|---:|
| A | Glucose | 12000 | 0.0823822 | 0.0635241 | 0.996555 |
| A | Lactate | 12000 | 0.0355356 | 0.025795 | 0.998741 |
| A | Beta_Hydroxybutyrate | 12000 | 0.0309466 | 0.0234621 | 0.900183 |
| A | Extracellular_GSH | 12000 | 0.102914 | 0.0784899 | 0.984313 |
| A | Uric_Acid | 12000 | 4.55824 | 3.48786 | 0.997134 |
| A | Tryptophan | 12000 | 90.5658 | 62.7688 | -303.455 |
| A | Non_Urate_TAC | 0 | unavailable | unavailable | unavailable |
| A | Insulin | 12000 | 3.56867 | 1.293 | 0.966992 |
| A | C_Peptide | 8780 | 2.94396 | 2.10774 | -1.18775 |
| A | Free_Cortisol | 8055 | 65.6778 | 45.7891 | -42.9439 |
| A | DHEA_S | 11999 | 9.34127 | 7.13583 | 0.956015 |
| A | Free_Testosterone | 12000 | 12.3861 | 4.1184 | 0.952468 |
| A | SHBG | 11963 | 2.25419 | 1.70432 | 0.960924 |
| A | IL_6 | 12000 | 6.4783 | 1.3737 | 0.913426 |
| A | TNF_Alpha | 12000 | 0.0718162 | 0.0354843 | 0.999286 |
| A | IL_17A | 12000 | 0.216186 | 0.0919092 | 0.99086 |
| A | hs_CRP | 10356 | 0.427412 | 0.317104 | 0.989494 |
| A | MMP_3 | 12000 | 7.02045 | 2.3337 | 0.91634 |
| A | Calprotectin_S100A8_A9 | 12000 | 63.0201 | 47.0651 | 0.987739 |
| A | ALT1_Proxy | 12000 | 1.58622 | 0.560623 | 0.976474 |
| A | Kynurenine | 11929 | 0.609456 | 0.465041 | 0.827026 |
| A | Extracellular_NAD | 12000 | 0.0260063 | 0.0184008 | 0.997245 |
| B | Glucose | 12000 | 0.0738797 | 0.0568728 | 0.99723 |
| B | Lactate | 12000 | 0.0286762 | 0.020075 | 0.99918 |
| B | Beta_Hydroxybutyrate | 12000 | 0.0157662 | 0.0120564 | 0.974092 |
| B | Extracellular_GSH | 12000 | 0.771431 | 0.54429 | 0.118573 |
| B | Uric_Acid | 12000 | 4.02708 | 3.06114 | 0.997763 |
| B | Tryptophan | 12000 | 11.042 | 8.14358 | -3.52572 |
| B | Non_Urate_TAC | 0 | unavailable | unavailable | unavailable |
| B | Insulin | 12000 | 6.85146 | 2.23893 | 0.878334 |
| B | C_Peptide | 10198 | 1.46456 | 1.0928 | 0.407958 |
| B | Free_Cortisol | 9530 | 31.2809 | 22.7909 | -9.20078 |
| B | DHEA_S | 12000 | 5.69661 | 4.40489 | 0.983644 |
| B | Free_Testosterone | 12000 | 31.3654 | 13.0829 | 0.695198 |
| B | SHBG | 11998 | 1.15126 | 0.881202 | 0.989819 |
| B | IL_6 | 12000 | 7.97004 | 2.00969 | 0.868965 |
| B | TNF_Alpha | 12000 | 0.0853807 | 0.0376641 | 0.998991 |
| B | IL_17A | 12000 | 0.374617 | 0.132287 | 0.972554 |
| B | hs_CRP | 11180 | 0.230171 | 0.171341 | 0.996751 |
| B | MMP_3 | 12000 | 10.0229 | 3.81938 | 0.829481 |
| B | Calprotectin_S100A8_A9 | 12000 | 33.9869 | 25.8206 | 0.996434 |
| B | ALT1_Proxy | 12000 | 3.12642 | 0.863605 | 0.908605 |
| B | Kynurenine | 11999 | 0.347827 | 0.267113 | 0.943568 |
| B | Extracellular_NAD | 12000 | 0.033998 | 0.0229983 | 0.995292 |

### Unfiltered versus QC-passing production subset

Metrics remain in each analyte's native units. QC-valid count is per analyte; TAC remains unavailable.

| Rev | Analyte | QC-valid n | Full RMSE | QC RMSE | Full MAE | QC MAE | Full R² | QC R² |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | Glucose | 9632 | 0.0823822 | 0.0794136 | 0.0635241 | 0.0614109 | 0.996555 | 0.996805 |
| A | Lactate | 9632 | 0.0355356 | 0.0335152 | 0.025795 | 0.0243693 | 0.998741 | 0.998904 |
| A | Beta_Hydroxybutyrate | 9632 | 0.0309466 | 0.0266447 | 0.0234621 | 0.0207217 | 0.900183 | 0.925941 |
| A | Extracellular_GSH | 9632 | 0.102914 | 0.0907961 | 0.0784899 | 0.0709984 | 0.984313 | 0.987779 |
| A | Uric_Acid | 9632 | 4.55824 | 4.38244 | 3.48786 | 3.35329 | 0.997134 | 0.997355 |
| A | Tryptophan | 9632 | 90.5658 | 91.5623 | 62.7688 | 63.896 | -303.455 | -312.342 |
| A | Non_Urate_TAC | 0 | unavailable | unavailable | unavailable | unavailable | unavailable | unavailable |
| A | Insulin | 9632 | 3.56867 | 3.7821 | 1.293 | 1.35651 | 0.966992 | 0.963251 |
| A | C_Peptide | 7209 | 2.94396 | 2.52019 | 2.10774 | 1.87553 | -1.18775 | -0.602024 |
| A | Free_Cortisol | 6569 | 65.6778 | 56.2197 | 45.7891 | 40.2708 | -42.9439 | -31.2773 |
| A | DHEA_S | 9632 | 9.34127 | 8.2951 | 7.13583 | 6.46491 | 0.956015 | 0.965485 |
| A | Free_Testosterone | 9632 | 12.3861 | 13.3184 | 4.1184 | 4.56972 | 0.952468 | 0.945507 |
| A | SHBG | 9616 | 2.25419 | 1.96236 | 1.70432 | 1.52384 | 0.960924 | 0.970427 |
| A | IL_6 | 9632 | 6.4783 | 6.96877 | 1.3737 | 1.48519 | 0.913426 | 0.902473 |
| A | TNF_Alpha | 9632 | 0.0718162 | 0.0717297 | 0.0354843 | 0.0350504 | 0.999286 | 0.999284 |
| A | IL_17A | 9632 | 0.216186 | 0.224155 | 0.0919092 | 0.0941141 | 0.99086 | 0.990073 |
| A | hs_CRP | 8434 | 0.427412 | 0.378636 | 0.317104 | 0.288691 | 0.989494 | 0.991747 |
| A | MMP_3 | 9632 | 7.02045 | 7.53509 | 2.3337 | 2.47041 | 0.91634 | 0.903703 |
| A | Calprotectin_S100A8_A9 | 9632 | 63.0201 | 54.6829 | 47.0651 | 41.8972 | 0.987739 | 0.990632 |
| A | ALT1_Proxy | 9632 | 1.58622 | 1.67053 | 0.560623 | 0.580336 | 0.976474 | 0.973645 |
| A | Kynurenine | 9608 | 0.609456 | 0.544112 | 0.465041 | 0.422127 | 0.827026 | 0.862134 |
| A | Extracellular_NAD | 9632 | 0.0260063 | 0.026189 | 0.0184008 | 0.0185012 | 0.997245 | 0.997209 |
| B | Glucose | 9682 | 0.0738797 | 0.0731492 | 0.0568728 | 0.0564083 | 0.99723 | 0.997284 |
| B | Lactate | 9682 | 0.0286762 | 0.0281741 | 0.020075 | 0.0197042 | 0.99918 | 0.999223 |
| B | Beta_Hydroxybutyrate | 9682 | 0.0157662 | 0.0138475 | 0.0120564 | 0.010816 | 0.974092 | 0.980008 |
| B | Extracellular_GSH | 9682 | 0.771431 | 0.674544 | 0.54429 | 0.492765 | 0.118573 | 0.326044 |
| B | Uric_Acid | 9682 | 4.02708 | 3.98841 | 3.06114 | 3.02577 | 0.997763 | 0.997803 |
| B | Tryptophan | 9682 | 11.042 | 11.1039 | 8.14358 | 8.08477 | -3.52572 | -3.60731 |
| B | Non_Urate_TAC | 0 | unavailable | unavailable | unavailable | unavailable | unavailable | unavailable |
| B | Insulin | 9682 | 6.85146 | 7.22682 | 2.23893 | 2.36627 | 0.878334 | 0.865697 |
| B | C_Peptide | 8388 | 1.46456 | 1.2971 | 1.0928 | 0.998125 | 0.407958 | 0.534895 |
| B | Free_Cortisol | 7842 | 31.2809 | 27.5889 | 22.7909 | 20.6702 | -9.20078 | -6.959 |
| B | DHEA_S | 9682 | 5.69661 | 5.2985 | 4.40489 | 4.12872 | 0.983644 | 0.985908 |
| B | Free_Testosterone | 9682 | 31.3654 | 33.5575 | 13.0829 | 14.5334 | 0.695198 | 0.654017 |
| B | SHBG | 9681 | 1.15126 | 1.02261 | 0.881202 | 0.799181 | 0.989819 | 0.991966 |
| B | IL_6 | 9682 | 7.97004 | 8.09248 | 2.00969 | 2.10887 | 0.868965 | 0.868617 |
| B | TNF_Alpha | 9682 | 0.0853807 | 0.0872876 | 0.0376641 | 0.0381042 | 0.998991 | 0.998942 |
| B | IL_17A | 9682 | 0.374617 | 0.395025 | 0.132287 | 0.13812 | 0.972554 | 0.969236 |
| B | hs_CRP | 9089 | 0.230171 | 0.205883 | 0.171341 | 0.157757 | 0.996751 | 0.997405 |
| B | MMP_3 | 9682 | 10.0229 | 10.2801 | 3.81938 | 4.01155 | 0.829481 | 0.820933 |
| B | Calprotectin_S100A8_A9 | 9682 | 33.9869 | 30.7044 | 25.8206 | 23.6716 | 0.996434 | 0.997054 |
| B | ALT1_Proxy | 9682 | 3.12642 | 3.32206 | 0.863605 | 0.906383 | 0.908605 | 0.895326 |
| B | Kynurenine | 9682 | 0.347827 | 0.316551 | 0.267113 | 0.245946 | 0.943568 | 0.95333 |
| B | Extracellular_NAD | 9682 | 0.033998 | 0.0351533 | 0.0229983 | 0.0237623 | 0.995292 | 0.994971 |

### Comparison with the preceding audit

Prior metrics are preserved in legacy/inversion-benchmark-before-stability.json and legacy/inversion-report-before-stability.md.

| Rev | Analyte | Prior full RMSE | Current full RMSE | Prior full R² | Current full R² | Current QC R² |
|---|---|---:|---:|---:|---:|---:|
| A | Insulin | 3.56867 | 3.56867 | 0.966992 | 0.966992 | 0.963251 |
| A | Free_Testosterone | 11.531 | 12.3861 | 0.958805 | 0.952468 | 0.945507 |
| A | IL_6 | 52.6581 | 6.4783 | -4.73755 | 0.913426 | 0.902473 |
| A | MMP_3 | 10.3938 | 7.02045 | 0.816625 | 0.91634 | 0.903703 |
| A | Extracellular_GSH | 0.102914 | 0.102914 | 0.984313 | 0.984313 | 0.987779 |
| B | Insulin | 8.36422 | 6.85146 | 0.818511 | 0.878334 | 0.865697 |
| B | Free_Testosterone | 41.8722 | 31.3654 | 0.45636 | 0.695198 | 0.654017 |
| B | IL_6 | 90.0532 | 7.97004 | -15.9214 | 0.868965 | 0.868617 |
| B | MMP_3 | 424.648 | 10.0229 | -307.988 | 0.829481 | 0.820933 |
| B | Extracellular_GSH | 0.681437 | 0.771431 | 0.312228 | 0.118573 | 0.326044 |

The cap suppresses the previous MMP-3/IL-6 blowups, but the Rev B Hb deadband does not improve GSH overall in this cohort. The source's nominally clean samples still draw true blood contamination from an exponential distribution with 0.12% mean. Setting genuine sub-LOD Hb to zero leaves some true RBC GSH spillover uncorrected. The GSH threshold regression explicitly checks that residual bias. This outcome is retained, not presented as an accuracy improvement.

QC filtering is not guaranteed to improve each metric: the surviving concentration/phenotype distribution also changes, and some saturated signals are physically valid samples. Weak channels and remaining negative R² values still require assay/calibration work. TAC identifiability and on-device latency gates remain unchanged.

## Trajectories and explicit profiles

--timepoints -15,45,90,120 supports a shared-patient bi-exponential response normalized at the source +90 minute anchor. The 45/180 minute default absorption/clearance constants are explicit scenario assumptions and configurable; they are not claimed as clinically fitted values. Curcuminoid/riboflavin +90 targets, NAD boost, fixed lipemia and source exogenous masks are available through CLI and TrajectoryConfig. Tests check anchor preservation, patient linkage, pharmacological ranges and profile loads. A Rev B 8-record CLI stress run exercised every flag (trajectory-smoke.txt); its poor QC is preserved rather than treated as acceptance.

## Embedded interface

include/immunotrace_optics.h ABI version 2 is generated by the Rust build script. Adding detector_noise_sigma_au expands Telemetry from 32 to 40 host bytes; C callers must rebuild with this header and initialize the new field to 0.0015 for production. Zero disables regularization for declared noiseless diagnostics. The C entry point is enabled by optics-core feature ffi and accepts caller-owned context, measurement, telemetry and output pointers. Null/alignment/revision errors return explicit codes. Live initialized storage, non-overlap and pointer lifetimes remain caller requirements.

Host ABI sizes: context 77,416 bytes, input 37,120 bytes, output 464 bytes, telemetry 40 bytes. Context and output layout are checked by a real C executable linked to a Rust static library. Context construction may require substantial one-time task stack; provision and measure stack/static placement before firmware deployment. The cache and processing perform zero heap allocations.

cargo check and cargo build succeed for riscv32imc-unknown-none-elf with no default features and ffi. This proves bare-metal compilation and code generation, not ESP32-S3 Xtensa execution, C cross-linking for that device, interrupt safety, stack budget or the <50 ms target. See bare-metal.txt, bare-metal-build.txt and ffi-smoke.txt.

The preserved canonical Python source and curated project data remain unchanged. The inverse and documented Rev B correction are Rust extensions to that source model.
