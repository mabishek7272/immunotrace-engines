# IMT-007 canonical TRD v1.0 verification report

Verified on 2026-11-25 using rustc 1.100.0 on aarch64-apple-darwin.

The IT-SYS-TRD-001 **synthetic reference-model implementation and parity gates are closed**. The default engine now uses the canonical 18-spot model, fresh parametric subjects and fixture_calibration=false. This replaces the earlier fixture-based verification. Empirical instrument calibration, assay validation and ESP32-S3 firmware verification remain separate, uncompleted gates.

## Implemented canonical model

- Rev A: 18 µL buffer, no MWCO. Rev B: 8 µL buffer, 0.01× HSA/Hb attenuation.
- Four electrochemical channels with source gains, temperature response and hemolysis GSH spillover.
- Exact source Gaussian optical curves and OMLC two-column hemoglobin extinction, thermal water baseline, bubbles and lipemic scattering.
- Three source fluorescence channels, HSA/curcuminoid FRET and source excitation-only inner-filter attenuation.
- Fifteen active SERS analytes with 40-second kinetics, AuNS distance decay, S49 dual-site binding and Mode B Hill response.
- Bare AuNS background, IgG fouling and NaA43 DNAzyme controls at indices 15, 16 and 17.
- Source 13.5/12.0/11.0/12.5 cm⁻¹ Lorentzian linewidths, DTNB sideband, relocated 630 cm⁻¹ references and source throughput envelope.
- All ten source phenotype branches, paired PRE_MEAL/POST_MEAL_90M subjects, clinical confounders and nutraceutical excursions.
- Rust-only Cargo build, tests and simulation. The original Python is retained as a read-only source snapshot; build scripts parse its parameters and translate its restricted scalar cohort assignments without invoking Python.

## Build and verification

| Check | Result |
|---|---|
| cargo test --workspace --locked | 23 passed, 0 failed; no compiler warnings |
| cargo clippy --workspace --all-targets -- -D warnings | Passed |
| cargo fmt --all --check | Passed |
| cargo check -p optics-core --no-default-features --locked | Passed on host |
| Release CLI build | Passed |
| Identical seeds, one versus four threads | Identical canonical outputs |
| Rev A and Rev B canonical JSONL export | Passed, fixture_calibration=false |
| Legacy JSONL/CSV compatibility | Passed |
| ESP32-S3 cross-compilation and on-device validation | Not performed |

The kernel is always no_std, uses fixed arrays and caller-owned output, and forbids unsafe code. An 18×256 f64 array alone occupies 36 KiB; embedded memory/stack placement must be validated on the dock.

## Reference parity

All six sheets in Data/immunotrace_dataset_v1_0/IMMUNOTRACE_RevA_12000_Spectra.xlsx were read using Rust OOXML tooling:

| Sheet | Data rows | Columns |
|---|---:|---:|
| Executive_Audit_Summary | 25 including section headings | 7 |
| Biomarker_Registry_TRDv1 | 22 | 16 |
| Metadata_22_Analytes | 12000 | 45 |
| Zone1_EC_Stage1_Optics | 12000 | 37 |
| Stage2_18Spot_SERS_Peaks | 12000 | 39 |
| Sample_Raw_SERS_256bins | 360 | 262 |

The workbook contains stored numerical results and no formulas. Integration tests verify registry ranges, Kd and reporter/reference shifts, all 12,000 EC residual distributions against the source 0.012 µA noise model, 280-nm absorbance/IFE consistency, overall QC pass rate and hemolysis MAE. Peak/ratio features recomputed from all 360 raw Raman rows agree with the corresponding Stage2 sheet within 0.002, allowing its four-decimal rounding.

Independent frozen reference vectors were generated once from the original Python equations with fixed nuisance variables and measurement noise disabled. Rust tests cover three cases in each revision: four EC outputs, all 25 absorbances, all three fluorescence outputs, all 18×256 Raman bins and hemolysis estimation. Optical tolerances are 3e-6 absolute plus 2e-6 relative; Raman tolerance is 3e-6 absolute; hemolysis tolerance is 1e-6 percentage points. Cargo tests consume the frozen JSON and require no Python.

The workbook omits latent HSA, dietary confounders, lipemia, background/laser gains and full RNG state. Exact individual noisy-spectrum replay is not claimed. ChaCha and NumPy also produce different random populations. Source-vector equation parity and population-statistic checks are used where exact replay is unavailable.

A fresh 6,000-spectrum ChaCha population produced:

| Metric | Excel reference | Fresh Rust population |
|---|---:|---:|
| Overall QC pass rate | 80.8% | 80.8167% |
| OMLC hemolysis MAE | 0.015% | 0.015050% |

The population test allows 2 percentage points in QC and 0.006 percentage points in MAE to account for independent random populations. This is distribution agreement, not per-record equality.

## Regenerated batch and benchmark

Command from immunotrace-optics-engine:

```sh
target/release/optics-cli --rev A --count 1000 --seed 20261125 --threads 4 --output verification/batch.jsonl
```

- 1,000 spectra from 500 fresh parametric patients.
- All ten phenotypes represented.
- 500 PRE_MEAL and 500 POST_MEAL_90M records.
- Every record: fixture_calibration=false, 22 ISF values, 4 EC channels, 25 absorbances, 3 fluorescence channels and 18×256 Raman bins.
- Simulation time: 0.091595333 seconds.
- Simulation throughput: 10,917.59 spectra/second.
- Total CLI time including cohort generation and export: 0.51722875 seconds.
- Batch QC pass rate: 81.1%.
- Batch hemolysis MAE: 0.0149082%.

Compilation is excluded. This is one local timing measurement. Full cohort counts and shape checks are in batch-audit.json; measured timings are in benchmark.json. The previous fixture batch/report are archived under verification/legacy.

## Calibration scope and source limitations

fixture_calibration=false means the canonical synthetic generator's parameters are in use. Its Gaussian extinction curves and throughput polynomial are modeled source calibrations. The polynomial labeled NIST SRM 2241 in the source is reproduced exactly; no measured instrument response or NIST certificate was supplied. No empirical production-calibration claim follows from source parity.

Three source behaviors are retained explicitly:
- Fluorescence uses excitation-only IFE, rather than adding off-grid emission absorption absent from the generator.
- SERS shot noise uses a Gaussian signal-dependent approximation, matching the source.
- Rev B hemolysis unmixing does not compensate for the 0.01× MWCO Hb attenuation. Its raw-blood MAE therefore does not inherit the Rev A 0.015% claim. A 100-record Rev B smoke run passed export and measured MAE 0.174828%; this is documented behavior, not a validated raw-blood estimator.

The canonical generator snapshot is byte-identical to the original found in /Users/reainmaker/Downloads. Provenance hashes are in trd-source-sha256.txt. Existing source data and the workbook remain unchanged. The prior discovery conclusion that the full model was unavailable is superseded by locating this generator outside the workspace.
