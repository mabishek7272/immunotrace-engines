# IMT-007 chemometric inversion audit

Verified 2026-11-25 on aarch64-apple-darwin with rustc 1.100.0.

The deterministic no_std preprocessor, corrected Rev B scaling, four-timepoint scenario API, interference controls, C ABI and bare-metal compilation are implemented. **The requested exact inverse for all 22 analytes and ESP32-S3 runtime gate remain open:** TAC has no forward measurement, and no dock timing measurement is available.

## Verification status

| Gate | Result |
|---|---|
| Workspace tests with optics-core/ffi | 30 passed, zero failures |
| Clippy all targets with warnings denied | Passed |
| Format check | Passed |
| Zero heap allocations in cache construction and preprocessing | Passed allocator-count test |
| Calibrated noiseless round trips, Rev A/B | 21 identifiable analytes, <1e-3 relative error |
| TAC inverse | Impossible under current equations; valid bit 6 cleared |
| Canonical source vectors | Retained; Rev B hemolysis expectation intentionally scaled 100× |
| Workbook parity and population checks | Passed for existing Rev A references |
| RISC-V bare-metal no_std + FFI cargo check and build | Passed riscv32imc-unknown-none-elf |
| C header, ABI sizes, host static-library link and function call | Passed |
| ESP32-S3 Xtensa/esp-idf-hal integration and <50 ms on-device timing | Unverified |

The earlier TRD report is archived at legacy/TRD-report-before-inversion.md. Its missing Rev B correction is superseded here. Existing fixture/source audit artifacts remain available.

## Mathematical scope

Non_Urate_TAC (index 6) is never used by the canonical forward measurement equations. A test changes TAC 100-fold and confirms identical EC, absorption, fluorescence and Raman outputs. Therefore no deterministic function of these measurements can recover TAC uniquely. Channel 340/460 is NADH/AGE, so interpreting it as TAC would change the physical model. TAC is represented by a cleared validity bit and null benchmark metrics, not a fabricated concentration.

Noiseless tests cover both revisions, fixed physical cases and 100 fresh subjects per revision, using independently supplied temperature, sodium concentration and MBA gain. The nominal raw Na assumption 0.140 M cannot recover exact dilution when the source varies raw Na. Similarly, MBA amplitude jitter cannot be separated uniquely from concentration by its reporter/reference ratio alone. Noisy audit uses nominal values and does not access latent truth for these calibrations.

Five-point median despiking replaces only isolated positive outliers; applying a full median smoother to every bin would distort source Lorentzian peaks. Raman templates fit reporter plus internal reference jointly, including the DTNB sideband, rather than assuming sampled peak ratios have zero cross-talk. Spot 16 background is subtracted. Spot 17 is a fouling diagnostic because the source does not add IgG fouling to active spots; blanket subtraction would introduce error.

Eleven-component NNLS separates optical chromophores, Hb, scattering and water. Non-Hb fitted terms are subtracted before six-band OMLC unmixing. Rev B pre-filter Hb is scaled by 1/0.01 before EC GSH correction. The amplification also increases noise sensitivity. Primary IFE correction is returned for all three fluorescence mixtures; HSA/FRET is subtracted to recover tryptophan.

All concentrations are in native registry units. Plasma equivalents divide by registry partition ratios. Composite HOMA-IR and Kyn/Trp indices are calculated from those equivalents. Validity flags indicate finite identifiability, not assay reliability; QC flags and unavailable masks must be consumed.

## Noisy 24,000-spectrum benchmark

Command: cargo run --release -p optics-cli --example inversion_benchmark

Each revision processes 12,000 fresh source-distribution spectra at seed 20261125 with noise scale 1, including source cosmic events. Only acquired chamber temperature and nominal calibration are passed to the inverse. Metrics include all returned estimates per analyte; saturated/unavailable estimates are excluded and their counts are explicit. Metrics are not silently filtered by QC.

### Rev A

- Returned samples: 12000; failed calls: 0; QC passes: 9632.
- Mean preprocessing time: 0.103538 ms; observed maximum: 0.339000 ms.
- Volume MAE: 0.031477 µL.
- Pre-filter hemolysis MAE: 0.004804 percentage points.

### Rev B

- Returned samples: 12000; failed calls: 0; QC passes: 9682.
- Mean preprocessing time: 0.105518 ms; observed maximum: 0.869833 ms.
- Volume MAE: 0.035061 µL.
- Pre-filter hemolysis MAE: 0.059976 percentage points.

Cache construction, forward simulation and measurement copies are excluded from per-call timing. The cache is reused and the inverse runs sequentially. These are host measurements, not embedded latency evidence.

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
| A | DHEA_S | 11999 | 9.37617 | 7.15444 | 0.955686 |
| A | Free_Testosterone | 12000 | 11.531 | 3.16029 | 0.958805 |
| A | SHBG | 11963 | 2.25419 | 1.70432 | 0.960924 |
| A | IL_6 | 11999 | 52.6581 | 1.86871 | -4.73755 |
| A | TNF_Alpha | 12000 | 0.0718162 | 0.0354843 | 0.999286 |
| A | IL_17A | 12000 | 0.216186 | 0.0919092 | 0.99086 |
| A | hs_CRP | 10356 | 0.430285 | 0.317576 | 0.989352 |
| A | MMP_3 | 12000 | 10.3938 | 2.40751 | 0.816625 |
| A | Calprotectin_S100A8_A9 | 12000 | 63.0201 | 47.0651 | 0.987739 |
| A | ALT1_Proxy | 12000 | 1.54345 | 0.562499 | 0.977725 |
| A | Kynurenine | 11929 | 0.609456 | 0.465041 | 0.827026 |
| A | Extracellular_NAD | 12000 | 0.0266117 | 0.0184486 | 0.997115 |
| B | Glucose | 12000 | 0.0738797 | 0.0568728 | 0.99723 |
| B | Lactate | 12000 | 0.0286762 | 0.020075 | 0.99918 |
| B | Beta_Hydroxybutyrate | 12000 | 0.0157662 | 0.0120564 | 0.974092 |
| B | Extracellular_GSH | 12000 | 0.681437 | 0.45321 | 0.312228 |
| B | Uric_Acid | 12000 | 4.02708 | 3.06114 | 0.997763 |
| B | Tryptophan | 12000 | 11.042 | 8.14358 | -3.52572 |
| B | Non_Urate_TAC | 0 | unavailable | unavailable | unavailable |
| B | Insulin | 11999 | 8.36422 | 2.30379 | 0.818511 |
| B | C_Peptide | 10198 | 1.46456 | 1.0928 | 0.407958 |
| B | Free_Cortisol | 9530 | 31.2809 | 22.7909 | -9.20078 |
| B | DHEA_S | 12000 | 5.69978 | 4.40714 | 0.983625 |
| B | Free_Testosterone | 11998 | 41.8722 | 7.22408 | 0.45636 |
| B | SHBG | 11998 | 1.15126 | 0.881202 | 0.989819 |
| B | IL_6 | 11993 | 90.0532 | 4.53158 | -15.9214 |
| B | TNF_Alpha | 12000 | 0.0853807 | 0.0376641 | 0.998991 |
| B | IL_17A | 12000 | 0.379172 | 0.133008 | 0.971883 |
| B | hs_CRP | 11180 | 0.231454 | 0.171564 | 0.996715 |
| B | MMP_3 | 11994 | 424.648 | 8.23319 | -307.988 |
| B | Calprotectin_S100A8_A9 | 12000 | 33.9869 | 25.8206 | 0.996434 |
| B | ALT1_Proxy | 12000 | 2.75971 | 0.863847 | 0.928788 |
| B | Kynurenine | 11999 | 0.347827 | 0.267113 | 0.943568 |
| B | Extracellular_NAD | 12000 | 0.0360075 | 0.0231038 | 0.994719 |

Negative R² values are retained. In particular, fluorescence subtraction and weak kinetic hairpin signals can be ill-conditioned relative to source noise. Rev B improves optical access but amplifies Hb noise in the raw-blood/GSH correction. These results do not meet a universal quantitative accuracy gate. Regularization or a new assay response requires separately defined calibration/acceptance criteria rather than changing metrics to conceal failure.

## Trajectories and explicit profiles

--timepoints -15,45,90,120 supports a shared-patient bi-exponential response normalized at the source +90 minute anchor. The 45/180 minute default absorption/clearance constants are explicit scenario assumptions and configurable; they are not claimed as clinically fitted values. Curcuminoid/riboflavin +90 targets, NAD boost, fixed lipemia and source exogenous masks are available through CLI and TrajectoryConfig. Tests check anchor preservation, patient linkage, pharmacological ranges and profile loads. A Rev B 8-record CLI stress run exercised every flag (trajectory-smoke.txt); its poor QC is preserved rather than treated as acceptance.

## Embedded interface

include/immunotrace_optics.h is generated by the Rust build script. The C entry point is enabled by optics-core feature ffi and accepts caller-owned context, measurement, telemetry and output pointers. Null/alignment/revision errors return explicit codes. Live initialized storage, non-overlap and pointer lifetimes remain caller requirements.

Host ABI sizes: context 77,416 bytes, input 37,120 bytes, output 464 bytes, telemetry 32 bytes. Context and output layout are checked by a real C executable linked to a Rust static library. Context construction may require substantial one-time task stack; provision and measure stack/static placement before firmware deployment. The cache and processing perform zero heap allocations.

cargo check and cargo build succeed for riscv32imc-unknown-none-elf with no default features and ffi. This proves bare-metal compilation and code generation, not ESP32-S3 Xtensa execution, C cross-linking for that device, interrupt safety, stack budget or the <50 ms target. See bare-metal.txt, bare-metal-build.txt and ffi-smoke.txt.

The preserved canonical Python source and curated project data remain unchanged. The inverse and documented Rev B correction are Rust extensions to that source model.
