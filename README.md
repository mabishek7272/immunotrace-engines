# IMMUNOTRACE TRD v1.0 forward engine

The default CLI implements the canonical IT-SYS-TRD-001 reference generator: 22 analytes, four electrochemical channels, 25 absorbance channels, three fluorescence channels and an 18×256 SERS array. It synthesizes fresh paired subjects across all ten source phenotypes with ChaCha8 and Rayon. Canonical records carry fixture_calibration=false.

This closes the **canonical synthetic-model implementation and parity gate**. The source provides modeled spectral envelopes and assay parameters, not instrument measurements. Neither the flag nor numerical parity establishes wet-lab calibration, clinical validation or production hardware readiness.

## Run

From this directory:

```sh
cargo test --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo check -p optics-core --no-default-features --locked
cargo run --release -p optics-cli -- --rev A --count 1000 --seed 20261125 --threads 4 --output new-batch.jsonl
cargo run --release -p optics-cli -- --rev B --count 1000 --format csv --output new-batch.csv
```

The default count is a positive even number with PRE_MEAL and POST_MEAL_90M records. With --timepoints, count must be divisible by the number of requested timepoints. Outputs never overwrite existing files. --noise 0 disables measurement noise and cosmic events while retaining sampled biological and instrument nuisance variables. --rev accepts A/B in either case. Rev A has 18 µL buffer and no MWCO; Rev B has 8 µL buffer and 0.01× HSA/Hb attenuation.

## Sources and ingestion

The original generator was located outside the workspace at:

/Users/reainmaker/Downloads/immunotrace_10_000_multi_wavelength_spectral_dataset_generator_trd_v1_0.py

Its unchanged snapshot is under sources/ with the same filename. The original was not modified. The engine has no Python runtime or Python build dependency.

- optics-core/build.rs reads Gaussian peak/width/amplitude parameters and PHENOTYPE_PROBS from the snapshot.
- forward-engine/build.rs translates the audited scalar phenotype-assignment subset into Rust. Unsupported branch/assignment syntax fails the build. It preserves the source branch ordering, baseline resets, drug masking, nutraceutical excursions and units.
- The existing Data/immunotrace_dataset_v1_0/dataset_card_audit.json remains the typed source for all 22 analytes and the 15 active spots, including kon/koff, Kd, EC50, reporter and reference shift.
- The original Spectral Parameter Library.docx supplies the exact 25×2 OMLC Hb coefficients. Reference-generator vector tests independently verify their use.
- The original workbook remains read only. Rust OOXML tooling reads all six sheets for audit and parity. See verification/workbook-inspection.json for dimensions and column schemas.

Numerical behavior is pinned to the preserved source and Cargo.lock. Rust uses f64 calculations; the reference uses many float32 intermediates. Tests allow explicitly bounded float32 differences.

## Model

The no_std optics-core kernel uses fixed arrays, forbids unsafe code and requires caller-owned output storage. It implements:

- Rev-specific dilution and Zone 1 enzyme/redox slopes, temperature gain and RBC GSH spillover.
- Source Gaussian HSA, urate, tryptophan, bilirubin, carotenoid, riboflavin and curcuminoid extinction curves; source OMLC Hb unmixing; water Gaussian envelope with 0.191 primary amplitude at 970 nm, temperature, water fraction and bubbles; lipemic scattering.
- Source fluorescence at 280/348, 340/460 and 365/480 nm, including HSA/curcuminoid FRET. The reference uses excitation-only inner-filter attenuation; emission absorption is not added because that would change parity.
- Fifteen active SERS spots: 40-second hairpin kinetics, S49 two-site binding, AuNS tip decay and Mode B Hill response.
- Bare AuNS background at idx 15; IgG fouling at idx 16; sodium DNAzyme at idx 17.
- DTNB sideband at 716 cm⁻¹ and relocated 630 cm⁻¹ references; source reporter/reference linewidths and throughput polynomial.
- Source QC and compact 34-feature peak/ratio extraction.

The source calls the throughput polynomial a NIST SRM 2241 envelope. This port reproduces that polynomial, not a separately supplied NIST certificate or measured detector response. Similarly, source SERS shot noise is a Gaussian approximation with signal-dependent standard deviation; it is intentionally preserved.

Rev B optical hemolysis is now divided by the 0.01 MWCO transmission before reporting pre-filter contamination. This is an intentional correction beyond the preserved reference generator. The preprocessor also subtracts fitted non-Hb optical components before six-band unmixing; the forward engine retains its source background handling.

## API

optics_core::State stores native-unit ISF concentrations and all physical nuisance variables. optics_core::forward_into(&state, revision, &mut output) is the deterministic kernel. State and Output cover 22 analytes, 4 EC values, 25 absorbances, 3 fluorescence values and 18×256 Raman values.

forward_engine::trd::generate(count, seed) creates fresh paired subjects. forward_engine::trd::simulate runs the canonical noise model with deterministic per-record RNG streams and a dedicated thread pool. Reproducibility is verified between one and four threads on the same platform. ChaCha draws intentionally differ from NumPy; matching seeds do not imply identical patients or noisy spectra across languages.

The legacy 16-spot implementation remains in optics_core::legacy and can be selected explicitly through the old --fixture/--calibration CLI flags. The default path is canonical. Old verification artifacts are archived under verification/legacy.

## Verification scope

- Six noiseless source-generated reference cases cover both revisions, EC, all optical channels, all 18×256 Raman bins and hemolysis estimation. Python was used once to produce independent frozen reference vectors; Cargo builds, tests and simulation use only Rust.
- All six workbook sheets are read. Tests reconcile registry fields, 12,000-row EC residual statistics, 280-nm absorbance/IFE and aggregate QC/hemolysis metrics. All 360 stored raw Raman rows are converted to peak/ratio features and checked against the workbook.
- Workbook outputs are rounded and omit latent HSA, dietary confounders, laser/background gains, lipemia and RNG state. Exact per-record full-spectrum replay is therefore not claimed. Source-vector parity and distribution-level cohort checks cover those equations separately.
- A 6,000-spectrum fresh population checks QC near 80.8% and hemolysis MAE near 0.015%; tolerances reflect independent RNG populations.
- Legacy physics tests, canonical kinetic/revision tests, thread reproducibility and export tests remain in the workspace.

The no_std host and riscv32imc-unknown-none-elf check/build pass with the FFI feature. Host C linking, ABI sizes and a successful preprocessing call are verified. ESP32-S3 (Xtensa) compilation, esp-idf-hal integration, measured stack use, on-device latency, wet-lab assay validation and clinical evaluation remain outside this software verification.


## Chemometric inverse

optics_core::preprocess::{Preprocessor, Measurements, Telemetry, Inversion} is the allocation-free inverse API. Initialize the persistent Preprocessor cache once, acquire Measurements from the detector, provide measured temperature and independently calibrated sodium/MBA gain in Telemetry, and call process. Concentrations use the native registry units. The cache occupies 77,416 bytes on the verified host; Measurements occupies 37,120 bytes. Provision static storage and sufficient one-time initialization task stack. Process scratch arrays are fixed size.

The inverse fits eleven nonnegative spectral components across 25 wavelengths (seven chromophores, two Hb species, scattering and water), then corrects fluorescence, EC temperature and GSH contamination. It solves sodium volume, joint Raman reporter/reference amplitudes with throughput compensation and DTNB overlap, then analytical Hill or bounded kinetic inversion. A five-point median replaces isolated positive outliers with a >1.3 center/neighbor guard to preserve narrow real peaks, rather than smoothing every bin. The source places IgG fouling only on its control; that spot is reported as a diagnostic rather than subtracted from active spots.

valid_mask bit a indicates a finite identifiable estimate, not clinical validity. QC bits are bubble/hemolysis/volume. warning_mask bits indicate TAC unidentifiability (0), unavailable inversion (1), QC rejection (2), bounded Mode B saturation (3), Rev B Hb below LOD (4), and bounded Mode B floor (5). Bounded estimates remain valid and are included in metrics. Consumers must honor masks; numeric zero in an unavailable slot is a placeholder. All three primary-IFE-corrected fluorescence mixtures are returned for diagnostics.

**An exact 22-analyte inverse does not exist for the supplied model.** Non_Urate_TAC (index 6) contributes to none of its measurements. The 340/460 channel is NADH/AGE, not TAC. Its valid bit is always clear and benchmark metrics are null. Twenty-one analytes pass calibrated noiseless round trips below 1e-3 relative error with Telemetry::noiseless(). Production Telemetry::default() declares 0.0015 AU noise: all Mode B signals are clamped to [1e-6,0.965] and sub-2.5σ Rev B filtrate Hb is zeroed before 100× scaling. These intentional censoring operations bias true signals outside the supported domain; noiseless telemetry disables them. Nominal sodium and MBA gain assumptions introduce irreducible per-sample error when those latent values vary; do not read simulator truth to hide that uncertainty. Noisy weak-signal channels have poor R² in the published benchmark.

## Time and interference scenarios

Example:

```sh
cargo run --release -p optics-cli -- --count 1000 --rev B --timepoints -15,45,90,120 --absorption-minutes 45 --clearance-minutes 180 --curcuminoids-uM 2 --riboflavin-uM 0.5 --niacin-nad-boost 2 --lipemia-index 0.8 --rx-mask TOCILIZUMAB_RX --output interference.jsonl
```

The response is [exp(-t/clearance)-exp(-t/absorption)] normalized to one at +90 minutes, zero for t<=0. Concentrations interpolate/extrapolate between each patient's original -15/+90 anchors and are clipped at zero. The default 45/180 minute constants are explicit simulation assumptions, not fitted clinical kinetics. They can be supplied through CLI or TrajectoryConfig. Time labels and assumptions are exported. Same-patient optical nuisance variables are taken from the source baseline/post anchors; they are not new biological measurements.

Curcuminoids and riboflavin flags specify +90 minute raw micromolar targets (riboflavin retains source 0.85 partition). Niacin NAD boost is a multiplicative +90 factor, not a dose-response model. Lipemia is a fixed index override across timepoints. rx-mask supports the four source exogenous branches and NONE (no additional override). Existing phenotype effects are retained. The pharmacological overrides reuse source ranges for controlled stress scenarios, not treatment recommendations.

## C integration and audit commands

Enable --features ffi for the C ABI. The generated include/immunotrace_optics.h ABI v2 adds detector_noise_sigma_au to telemetry (40 bytes on host); C callers must rebuild and initialize it. The header documents layout, units, masks, ownership, workspace requirements and error codes. Pointer safety is isolated in ffi.rs; the numerical modules deny unsafe code.

```sh
cargo test --workspace --features optics-core/ffi --locked
cargo check -p optics-core --no-default-features --features ffi --target riscv32imc-unknown-none-elf --locked
cargo build -p optics-core --no-default-features --features ffi --target riscv32imc-unknown-none-elf --locked
verification/ffi/run.sh
cargo run --release -p optics-cli --example inversion_benchmark
```

The benchmark evaluates 12,000 noisy spectra per revision with nominal sodium 0.140 M and MBA gain 1.0. It reports unfiltered and inverse-hardware-QC-filtered RMSE, MAE, R² and unavailable counts in verification/inversion_benchmark.json. Saturation estimates are included. The full and side-by-side subset tables are retained in REPORT.md. The requested Rev B deadband worsens full-cohort GSH R² in this source population because true low-level contamination remains below the detection floor; the report documents that bias. Timing is measured on the host; the ESP32-S3 <50 ms target remains unmeasured.
