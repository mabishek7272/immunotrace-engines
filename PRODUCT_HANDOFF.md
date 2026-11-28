# IMMUNOTRACE — Product and Engineering Handoff

**Status date:** 2026-11-26  
**Workspace:** `/Users/reainmaker/Downloads/Project/Immunotrace/immunotrace-optics-engine`  
**Current software baseline:** canonical TRD v1.0 simulation/preprocessing, IMT-012 unified INT8 model, completed IMT-012 held-out evaluation.  
**Release status:** research/engineering prototype. **The all-analyte accuracy gate and physical ESP32-S3 readiness gate remain open.**

## 1. What this project is

IMMUNOTRACE is a proposed dermal interstitial-fluid (ISF) sensing system. This repository implements its computational measurement engine: generate synthetic samples, simulate their electrochemical and optical responses, estimate concentrations from those responses, and investigate a compact neural correction model for embedded deployment.

The intended measurement workflow is:

1. Extract a small ISF volume and dilute it in a revision-specific buffer.
2. Measure four electrochemical channels, 25 UV–Vis–NIR absorbance channels, three fluorescence channels and an 18-spot Raman/SERS array.
3. Check sample quality, estimate dilution and hemolysis, and run a deterministic chemometric inverse.
4. Optionally apply a compact neural correction where validation supports it, retaining the analytical baseline elsewhere.
5. Return concentrations, availability/QC/warning masks and derived diagnostic indices.

The repository is **not a finished diagnostic product**. It does not establish wet-bench accuracy, clinical utility, regulatory approval, manufacturable hardware, an end-user application, a deployed backend or production firmware. The simulated phenotypes are scenarios, not diagnostic classifications established by this software.

### What has been delivered

- A modular Rust simulation and preprocessing workspace.
- A canonical 18-spot TRD v1.0 port with typed calibration ingestion and reference checks.
- A fixed-array, allocation-free `no_std` physics/inverse kernel and C ABI.
- Deterministic synthetic cohorts, revision controls, meal trajectories and interference scenarios.
- Rust-to-NumPy bindings and PyTorch training using Rust physics derivatives.
- FP32/ONNX/ESP-PPQ INT8 experiments, including a single-binary IMT-012 model.
- A separate embedded feature adapter with discrete-aware normalization and verified quantization/layout behavior.
- Frozen datasets, integrity manifests, validation-selected gates and completed held-out reports.
- A read-only USB hardware identification probe. No firmware has been flashed as part of this work.

## 2. Architecture and ownership

**Rust remains the source of truth for simulation and chemometric preprocessing. Python owns model training/evaluation orchestration, not replacement optical equations.**

```text
Curated registry + spectral library + preserved TRD generator
                         |
                 Rust build-time ingestion
                         |
           +-------------+--------------+
           |                            |
  optics-core: forward physics   optics-core: Preprocessor
           |                            |
  forward-engine cohorts/noise          | analytical baseline + QC
           +-------------+--------------+
                         |
                immunotrace-py / NumPy
                         |
           PyTorch training + Rust physics autograd
                         |
             frozen FP32 / ONNX / INT8 model
                         |
     immunotrace-features012 + frozen validation mask
                         |
         intended ESP-DL runtime on ESP32-S3
                 (not yet board-verified)
```

| Component | Responsibility | Runtime scope |
|---|---|---|
| `crates/optics-core` | TRD forward equations, inverse, typed fixed dimensions, optional core C ABI | `no_std`, numerical math without heap allocation |
| `crates/forward-engine` | Synthetic subjects, phenotypes, trajectories, deterministic noise, parallel simulation | Rust `std`, Rayon, ChaCha8 |
| `crates/optics-cli` | CLI generation, JSONL/CSV export, workbook audit and benchmark examples | Host Rust |
| `crates/immunotrace-py` | PyO3/rust-numpy bridge to canonical Rust functions | Host Python extension |
| `crates/immunotrace-features` | IMT-010 feature adapter; historical baseline | Preserve unchanged |
| `crates/immunotrace-features012` | IMT-012 feature packing, normalization, INT8 encoding/decoding, fallback and named bindings | Separate `no_std` adapter/C interface |
| `training/immunotrace/` | IMT-010/011 experiment implementation | Historical training/evaluation code |
| `training/imt012/` | Fresh IMT-012 protocol, single-model training, selection and export | Current frozen experiment |
| `training/imt012_eval/` | One-time held-out harness, Rust host bridge, frozen quantization executor and saved results | Completed evaluation; do not rerun inference |

The host evaluation bridge is a `std` dynamic library, not firmware. It calls the actual `optics-core` and `immunotrace-features012` functions through a C interface.

## 3. Source data and calibration provenance

Builds depend on source files outside the Cargo workspace as well as files inside it. Preserve the parent project layout when moving the repository.

| Source | Location relative to this workspace | Purpose |
|---|---|---|
| Registry / dataset card | `../Data/immunotrace_dataset_v1_0/dataset_card_audit.json` | Analyte identities, units, partitions, healthy ranges and SERS parameters |
| Reference workbook | `../Data/immunotrace_dataset_v1_0/IMMUNOTRACE_RevA_12000_Spectra.xlsx` | Six-sheet audit/reference dataset |
| Metadata manifest | `../Data/immunotrace_dataset_v1_0/metadata_manifest.csv` | Existing cohort metadata |
| Spectral parameter library | `../R&D doc/IMMUNOTRACE Spectral Parameter Library.docx` | OMLC Hb coefficients and source parameter evidence |
| Panel reference document | `../R&D doc/IMMUNOTRACE 22-Analyte Panel Reference Ranges.docx` | Original panel/range documentation |
| System TRD | `../R&D doc/IMMUNOTRACE System Architecture TRD.docx` | Product/architecture reference |
| Preserved reference generator | `sources/immunotrace_10_000_multi_wavelength_spectral_dataset_generator_trd_v1_0.py` | Frozen generator equations/phenotype definitions |

The original generator was found at `/Users/reainmaker/Downloads/immunotrace_10_000_multi_wavelength_spectral_dataset_generator_trd_v1_0.py`; the workspace snapshot preserves it. Its recorded SHA-256 is `788e9064105ccccf1bd13ce68f6d9f3d2ff64bcffc2779501b527ce3081d5d73`.

Rust build scripts ingest source parameters and generate typed constants/phenotype code. Normal Rust builds and simulation have no Python runtime dependency. Neural training requires Python separately. Do not replace curated extinction, binding or reference-range values with guessed numbers.

The reference workbook sheets are Executive_Audit_Summary, Biomarker_Registry_TRDv1, Metadata_22_Analytes, Zone1_EC_Stage1_Optics, Stage2_18Spot_SERS_Peaks and Sample_Raw_SERS_256bins. Workbook/source-vector parity is software evidence, not a measured instrument calibration certificate.

## 4. Measurement contract

| Signal | Shape / meaning |
|---|---|
| Analyte truth / inverse outputs | 22 native-registry-unit ISF concentrations |
| Zone 1 electrochemistry | 4 currents, µA |
| Stage 1 absorbance | 25 channels, 260–970 nm, AU |
| Stage 1 fluorescence | 3 relative-intensity channels: 280/348, 340/460 and 365/480 nm |
| Stage 2 SERS | 18 spots × 256 bins, 400–1800 cm⁻¹ |
| Active SERS targets | Spots 0–14 |
| Background control | Spot 15, bare AuNS |
| Fouling control | Spot 16, non-specific IgG |
| Volume anchor | Spot 17, sodium NaA43 DNAzyme |

### Twenty-two analytes

| Index | Registry name | Current recoverability scope |
|---:|---|---|
| 0 | Glucose | EC target |
| 1 | Lactate | EC target |
| 2 | Beta_Hydroxybutyrate | EC target |
| 3 | Extracellular_GSH | EC target; Hb spillover confound |
| 4 | Uric_Acid | Optical target |
| 5 | Tryptophan | Optical/fluorescence target; HSA/confounder separation limits |
| 6 | Non_Urate_TAC | **Unidentifiable under current forward equations; always masked** |
| 7 | Insulin | SERS target |
| 8 | C_Peptide | SERS target; weak information margin |
| 9 | Free_Cortisol | SERS target; weak information margin |
| 10 | DHEA_S | SERS target |
| 11 | Free_Testosterone | SERS target |
| 12 | SHBG | SERS target |
| 13 | IL_6 | SERS target |
| 14 | TNF_Alpha | SERS target |
| 15 | IL_17A | SERS target |
| 16 | hs_CRP | SERS target, dual-site model |
| 17 | MMP_3 | SERS target |
| 18 | Calprotectin_S100A8_A9 | SERS target |
| 19 | ALT1_Proxy | SERS proxy; do not relabel as a clinical activity assay |
| 20 | Kynurenine | SERS target; also contributes to source fluorescence |
| 21 | Extracellular_NAD | SERS target; source fluorescence coupling |

Use registry units and partition ratios. The 21 model outputs follow registry order with index 6 omitted. Do not interpret placeholder zero for an unavailable analyte as a measured zero.

### Revisions

| Revision | Buffer | MWCO model |
|---|---:|---|
| A | 18.0 µL | No 10 kDa filtration attenuation |
| B | 8.0 µL | 0.01× optical HSA/Hb transmission |

Both revisions are implemented in the Rust generator, preprocessing, bindings, training, validation and held-out evaluation. Rev B restores pre-filter optical Hb estimates by 100× after applying its detection decision.

## 5. Physics, preprocessing and synthetic cohorts

The forward engine includes dilution, Beer–Lambert chromophores, Hb/scattering/water contributions, source fluorescence/FRET/inner-filter behavior, electrochemical temperature gain and RBC GSH contamination. SERS includes 40-second binding kinetics, dual-site hs-CRP, Hill response, tip-curvature decay, references/sideband, background, controls, throughput and detector noise.

Important fidelity boundaries:

- The canonical source uses **excitation-only** fluorescence inner-filter attenuation. Adding emission attenuation would change the frozen model.
- The NIST-named detector envelope is a modeled polynomial, not proof of measured NIST traceability.
- Source SERS signal-dependent noise uses a Gaussian approximation.
- `fixture_calibration=false` identifies the canonical synthetic path; it does not mean wet-lab calibration has been completed.
- The legacy 16-spot path remains available for historical compatibility. It is not the default or the current ML data source.

The inverse performs optical NNLS, six-band Hb fitting, sodium dilution estimation, EC compensation, fluorescence correction and Raman template/kinetic inversion. Availability bits indicate finite identifiable estimates; QC is a separate sample-quality decision.

| QC bit | Pass condition |
|---:|---|
| 0 | A970 ≥ 0.145 AU |
| 1 | Estimated pre-filter hemolysis <1.00% |
| 2 | Estimated ISF volume ≥1.50 µL |

`qc_mask == 7` means all three pass. Warning bits 0–5 denote TAC unavailable, unavailable inversion, QC rejection, Mode B saturation, Hb below LOD and Mode B floor respectively. These are not independent hardware ADC-clipping flags.

Production inversion clamps Mode B normalized signal to [1e-6,0.965]. Rev B thresholds filtrate Hb at 2.5σ before 100× restoration. These decisions prevent unstable estimates but introduce censoring/bias. Explicit noiseless telemetry disables the regularization for diagnostic round-trip tests. Exact noiseless recovery also assumes independently known/calibrated sodium and MBA gain; simulator latent truth must never be injected into normal inference to conceal uncertainty.

The source generator contains ten phenotypes: healthy homeostatic, two PCOS scenarios, two RA scenarios, IBD trigger, SLE CRP-paradox flare, acute gout, MASLD and exogenous/Rx confounders. Initial analytes are independently drawn, then sex/phenotype branches and same-analyte meal excursions create associations. There is no enforced Insulin–C-peptide secretion equation, glucose–insulin feedback equation or kynurenine–tryptophan mass balance.

Default states are paired PRE_MEAL and POST_MEAL_90M. Additional -15/+45/+90/+120 minute trajectories use explicitly assumed bi-exponential interpolation around the source anchors, not clinically fitted kinetics. Nutraceutical/interference controls are stress-test parameters, not dosing or treatment models.

## 6. Work completed so far

| Milestone | Delivered | Qualification |
|---|---|---|
| IMT-007 initial engine | Rust workspace, physics/cohorts/CLI and verification | Legacy 16-spot work preserved separately |
| Canonical TRD upgrade | 18 spots, exact source curves/kinetics, both revisions, workbook/source parity | Synthetic calibration basis |
| Chemometric inverse | `no_std` fixed-array inverse, masks, C ABI and RISC-V build evidence | TAC inverse impossible; ESP32-S3 timing unmeasured |
| Numerical stability refinements | Mode B bounds, Rev B Hb deadband, safer despiking, full/QC-filtered metrics | Hb deadband worsened GSH accuracy in the audited source population |
| IMT-010/011 | NumPy bridge, Rust physics autograd, residual/direct training, ONNX and ESP-PPQ exports | Raw INT8 collapsed to 0/21 ID joint passes |
| IMT-012 | Fresh splits, discrete-aware normalization, noise augmentation, one learned-skip model, joint validation selection | Export/adapter gate passed; accuracy still incomplete |
| IMT-012 final test | One authorized read-only pass, four variants, 48,000 spectra | Completed; do not reuse these tests for tuning |
| USB identification | CP2102-connected ESP32 chip/flash IDs and toolchain audit | Connected board is classic ESP32, not S3; no firmware flashed |

## 7. ML implementation and experimental rules

PyO3/rust-numpy transfers contiguous float32 measurements/concentrations, boolean masks and uint32 flags/IDs. Rust releases the GIL for batch generation, preprocessing and physics derivatives. Input copies protect against Python mutation while detached. Metadata/training-only nuisance state may use JSON; bulk measurement arrays do not.

Physics autograd calls Rust for forward sensor responses and finite-difference vector–Jacobian products. Training nuisance state is held fixed for the physics loss and never enters inference feature packing. The supervised minibatch is 128; the physical-consistency sub-batch is eight. Log-space Huber supervision excludes TAC. Loss weights are 1/.1/.1 for supervised/optical/SERS terms.

IMT-010 trained residual and direct ablations for 20,000 steps each. IMT-012 trained one model for 5,000 steps on MPS in 447.232 seconds, with 50% ID and 50% shifted-noise augmentation balanced across revisions. It has 118,498 parameters. The host was recorded as Apple M5 Max with 36 GiB RAM; host timings are not MCU timings.

### Normalization fix

IMT-010 standardized every scalar, allowing a constant binary SHBG-validity feature to become -100,000. This dominated per-tensor quantization. IMT-012 treats the 135 scalars by semantic type:

| Indices | Handling |
|---|---|
| 37 | Revision: A=0, B=1 |
| 38–40 | Three QC bits, fixed 0/1 |
| 41–46 | Six warning bits, fixed 0/1 |
| 68–88 | Twenty-one inverse-validity flags, fixed 0/1; SHBG is 79 |
| 117–134 | Eighteen ratio-availability flags, fixed 0/1 |
| All others | TRAIN mean/max(std,1e-5), then clamp to [-10,10] |

There are 49 discrete and 86 continuous channels. Independent detector saturation and ADC-clip telemetry are absent. Channel 44 is assay Mode B saturation, not ADC clipping. The canonical preprocessor does not expose conditioned spectra; the network uses raw SERS and public features.

## 8. Current artifact to hand over

Use [IMT-012 run1](export/imt012/run1/), not the older dual-model exports.

| Property | Verified value |
|---|---|
| Binary | `export/imt012/run1/unified.espdl` |
| Bytes | **139,584**, below 150,000 |
| SHA-256 | `4a33e28390616dfbbc80b3c4e39f1a02d1233a2a8e5184dfc8ad321200f3d19d` |
| Independent repeated export | Run2 is byte-identical |
| Scalar calibration range | [-10.0,10.0], 2,048 TRAIN-mixture rows |
| Scalar input exponent | -6; step 0.015625 |
| Exponent coarsening repairs | Zero; audited minimum margin 6 |
| FP32/ONNX parity | Maximum error 5.96046448e-7 on 1,000 validation samples |
| Target | ESP32-S3, ESP-DL w8a8 |

The calibrator may clip continuous tails despite the ±10 input bound. The exponent result is not a promise of saturation-free representation for every feature value.

Run1 includes the model byte header, input/output exponent header, five-head gate header, quantization configuration, exporter vectors and detailed graph information. FP32 artifact: [unified.onnx](export/imt012/unified.onnx). New C contract: [immunotrace012.h](export/imt012/immunotrace012.h).

The graph retains twelve validation-selected nonzero FP32 skip gates. After INT8 validation, five neural heads are enabled: **Tryptophan, C_Peptide, Free_Cortisol, DHEA_S and Kynurenine**. The other sixteen use the exact unquantized external analytical baseline. There is one neural binary, not direct/residual model routing.

### Embedded tensor contract

- Host/ONNX SERS: NCL `[1,18,256]`; target SERS: NWC `[1,256,18]`.
- Rust explicitly transposes and quantizes using `floor(x+0.5)` ROUND_HALF_UP, including negative ties.
- Bind by names `sers`, `scalars`, `baseline_log`, `concentration_log`, not serialized argument position.
- Quantized input/output buffers and tensor starts have 16-byte alignment. Output holds 21 values padded to 32 bytes.
- The original float64 C ABI in `include/immunotrace_optics.h` remains unchanged by ML work. New float32/INT8 structures are separate types.
- Callers must provide valid, aligned, live, non-null, non-overlapping buffers and honor validity/QC. Do not reinterpret float64 measurement bytes as neural input bytes.
- Decoder log ceiling 15 is a numerical safeguard, not a curated physiological upper limit.

## 9. Latest held-out results — authoritative product status

The one authorized IMT-012 pass scored 48,000 spectra in 31.327 seconds. Each test distribution has 12,000 spectra per revision. No weights, calibration, fallback policies or frozen export metadata were changed. All 97 prior reference artifacts and 42 protected IMT-012/source files were unchanged.

A joint pass requires **MAPE <5% AND MAE/healthy-ISF-reference-width <5%**. The denominator stays the declared healthy reference width even for pathological or sex-specific concentrations. No QC exclusion is applied to this table; all variants use matched baseline-valid samples per analyte, with availability counts disclosed. TAC is excluded.

| Variant | TEST_ID A | TEST_ID B | TEST_NOISE A | TEST_NOISE B |
|---|---:|---:|---:|---:|
| Analytical baseline | 6/21 | 6/21 | 4/21 | 4/21 |
| FP32 gated | **10/21** | **7/21** | **6/21** | **5/21** |
| Raw INT8 | 6/21 | 6/21 | 4/21 | 5/21 |
| Selected production INT8 path | 6/21 | **7/21** | 4/21 | **5/21** |

The raw INT8 collapse was resolved, but quantization still loses FP32 benefit and the **all-analyte accuracy gate is not met**. Of the five enabled neural heads, DHEA_S meets both gates in Rev B ID and noise tests; the other enabled head/test combinations fail at least one gate. High R² alone must not be advertised as a joint error pass.

The old full-cohort IMT-010/011 baseline is 6/21 ID and **4/21 noise** for both revisions. An earlier quoted 6/21 noise value applies only to its Rev B QC-filtered subset. New and old experiments use different subjects/seeds; this comparison is contextual, not paired.

Authoritative results: [held-out report](reports/IMT-012_test_results.md), [336-row CSV](reports/IMT-012_test_results.csv). These are synthetic results and do not establish wet-bench or clinical accuracy.

### Historical status files are intentionally unchanged

`export/imt012/STOP_GATE.json`, the run quantization JSON and `reports/IMT-012_gate.md` describe the **pre-test** stop gate and still record unscored status. This is historical evidence, not the latest evaluation status. [IMT-012_test_results.md](reports/IMT-012_test_results.md) and [scoring.complete.json](training/imt012_eval/results/scoring.complete.json) record the subsequently authorized completed evaluation. Do not rewrite frozen metadata to make the history look uniform.

## 10. Verification and unresolved limits

Recorded evidence, not a claim that every check was rerun for this documentation update:

| Gate | Evidence / result |
|---|---|
| Workspace tests | 42 passed in IMT-012 gate logs |
| Clippy, all workspace targets, warnings denied | Passed |
| New adapter tests | Four passed: binary bypass/clamp, 0-LSB exported vectors, negative ties, named/aligned bindings |
| Quantizer/transposer parity | 38,112 values across eight exporter input vectors: 0 LSB difference |
| Noiseless inverse | 21 analytes <1e-3 relative error under calibrated diagnostic assumptions |
| Allocation-free core | Existing allocator-count tests passed |
| RISC-V bare-metal | Core check/build history; IMT-012 adapter check passed |
| C layout/core ABI | Host size/layout checks and historical core C-call verification |
| Held-out harness | Actual Rust pack/quantize/decode/fallback; 48,000 baseline/validity reconstructions matched after float32 rounding |
| Frozen INT8 host execution | Saved ONNX weights + saved quantization configuration; no recalibration; embedded output vector matched at 0 LSB |
| Physical ESP32-S3 firmware/runtime | **Not verified** |
| On-device latency, peak RAM and stack | **Not measured** |
| All-analyte 5% target | **Failed** |
| Wet-bench / clinical validation | **Not established** |

Key limitations:

- TAC has no measurement equation. A neural prior cannot repair structural absence of a sensor signal.
- C-peptide/cortisol signal margin, Trp/HSA separation and Rev B Hb/GSH deconfounding remain assay/information concerns.
- Nominal sodium/MBA assumptions introduce uncertainty; hidden simulator values are forbidden inference inputs.
- The requested Rev B Hb deadband suppresses real low-level contamination as well as noise. The older audit measured GSH R² deterioration from about .312 to .119 after that change.
- Validation no-degradation gates are aggregate properties of the four validation groups, not pointwise or universal test guarantees.
- Host INT8 execution is frozen-configuration simulation, not proof of ESP-DL hardware arithmetic equivalence.
- No IMT-012 on-device RAM ceiling is established. Historical IMT-010 estimates must not be reused as a measured IMT-012 memory result.

Core host sizes include a 77,416-byte preprocessing cache, 37,120-byte Measurements, 40-byte Telemetry and 464-byte Inversion. The model adapter uses a 19,056-byte float input buffer and 4,784-byte quantized input buffer. Large construction/feature temporaries require explicit static/arena/task-stack planning. Model bytes alone do not establish total firmware memory fit. Firmware must measure runtime scratch, stack high-water use and whole-application RAM; avoid construction in an ISR or an undersized default task stack.

## 11. Hardware last observed

The read-only probe on 2026-11-26 identified:

| Item | Observation |
|---|---|
| Port | `/dev/cu.usbserial-0001` |
| USB interface | Silicon Labs CP2102, VID:PID `10c4:ea60` |
| Chip | **ESP32-D0WD-V3, revision v3.1** — classic ESP32, not S3 |
| Features reported | Wi-Fi, Bluetooth, dual core, 240 MHz capability, eFuse VRef calibration |
| Crystal | 40 MHz |
| Flash | 4 MB; manufacturer `0x68`, device `0x4016`; strap-selected 3.3 V |
| PSRAM | Undetermined; not established by these ROM queries |
| Local firmware tools | `idf.py`/IDF_PATH, espup, Xtensa toolchain and ESP-DL runtime not found in the checked locations |
| Installed Rust targets | macOS ARM64 and `riscv32imc-unknown-none-elf` |

This describes the **last probe**, not a new live probe performed while writing this handoff. `esptool` ran from an isolated pinned 4.8.1 tool cache with `--no-stub`. Only chip/flash queries and resets were performed.

Do not flash the S3-specific artifact onto this classic board. An S3 benchmark needs an actual ESP32-S3 and matching IDF/Xtensa/ESP-DL setup. A deliberate classic-ESP32 port would require its own firmware target and ESP-PPQ `target="c"` export/runtime validation; classic ESP32 does not have the S3 PIE acceleration path. See [Espressif’s target quantization guidance](https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_quantize_model.html). RISC-V cross-compilation is not Xtensa/S3 verification.

## 12. Safe takeover commands

Run from the workspace root. These inspect or test software; they do not rerun held-out inference or flash a device.

```sh
cargo test --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test -p immunotrace-features012 -- --nocapture
cargo check -p optics-core --no-default-features --features ffi \
  --target riscv32imc-unknown-none-elf --locked
cargo check -p immunotrace-features012 \
  --target riscv32imc-unknown-none-elf --locked
shasum -a 256 export/imt012/run1/unified.espdl
```

Generate a **new**, separate synthetic batch using a previously unused filename:

```sh
cargo run --release -p optics-cli -- --rev B --count 1000 \
  --seed 20261125 --threads 4 --output handoff-new-batch.jsonl
```

CLI output uses create-new semantics and will not overwrite an existing file. Counts must be even for default paired states, or divisible by the requested timepoint count. Canonical generation does not require Python. ML environments use Python 3.12, the pinned dependency lists under `training/`, PyO3/maturin and a separate ESP-PPQ environment.

**Do not execute the historical training/export recipes in place against frozen artifacts.** Some scripts reuse cached filenames, and the exporter can simplify/save ONNX in place. Use a separate future experiment directory, output root and seed ledger. Existing `training/imt012/README.md` is the pre-scoring recipe, not an instruction to overwrite this completed run.

To regenerate presentation from already saved held-out metrics, without another model forward pass:

```sh
cd training
.venv-ppq/bin/python -m imt012_eval.report
```

The scoring marker `training/imt012_eval/results/scoring.started.json` blocks accidental repeat inference. Do not remove it. Do not call the old IMT-010 evaluator as a shortcut for IMT-012.

## 13. Artifact and evidence index

| Need | Start here |
|---|---|
| Current product/engineering overview | This handoff |
| Original numerical inverse audit | [verification/REPORT.md](verification/REPORT.md) |
| IMT-010 identifiability/prior audit | [docs/IMT-010_preflight.md](docs/IMT-010_preflight.md) |
| Original INT8 failure explanation | [docs/IMT-010_quantization_notes.md](docs/IMT-010_quantization_notes.md) |
| IMT-012 pre-test gate | [reports/IMT-012_gate.md](reports/IMT-012_gate.md) |
| Current held-out report / CSV | [report](reports/IMT-012_test_results.md), [CSV](reports/IMT-012_test_results.csv) |
| Current binary / quantization audit | [binary](export/imt012/run1/unified.espdl), [config](export/imt012/run1/quantization_config.json) |
| Frozen FP32 selection | [selection.json](export/imt012/selection.json) |
| Frozen INT8 mask | [validation_mask.json](export/imt012/run1/validation_mask.json) |
| Discrete feature index audit | [scalar_schema.json](training/imt012/artifacts/scalar_schema.json) |
| Split ledger / sealed tests | [splits](training/imt012/artifacts/splits.json), [sealed tests](training/imt012/artifacts/sealed_tests.json) |
| Prior read-only artifact manifest | [reference_baselines.json](training/imt012/reference_baselines.json) |
| Held-out pre/post proof | [protected hashes](training/imt012_eval/results/protected_before.json), [final integrity](training/imt012_eval/results/integrity.final.json) |
| Adapter test output | [IMT-012-parity.log](verification/IMT-012-parity.log) |
| Workspace tests / lint / cross-check | [tests](verification/IMT-012-workspace-tests.log), [Clippy](verification/IMT-012-clippy.log), [bare metal](verification/IMT-012-baremetal.log) |
| Core ABI preservation evidence | [IMT-012-core-abi-unchanged.log](verification/IMT-012-core-abi-unchanged.log) |

CI commands are defined in `.github/workflows/imt-training.yml`. A workflow definition is not evidence that hosted CI ran successfully. Curated parent-directory inputs must accompany any checkout. The local workspace was not a Git repository during this work; no commit, PR or deployment is claimed. Preserve large datasets, checkpoints, dependency locks and binary hashes when archiving; do not assume every local artifact is tracked.

## 14. Next work and acceptance gates

| Priority | Next owner/work | Evidence required before closing |
|---|---|---|
| P0 — experiment hygiene | Retire evaluated IMT-012 tests from future tuning; preserve references read-only | New experiment ID, fresh non-overlapping TRAIN/CAL/VAL/TEST seeds and immutable manifests |
| P0 — accuracy | Investigate remaining per-analyte failures and FP32-to-INT8 degradation | Predeclared metrics, fresh validation selection, then a separately authorized held-out pass |
| P0 — hardware | Obtain/identify a suitable S3 board, verify memory and install matching firmware tools | ROM identity, flash/PSRAM evidence, pinned IDF/Xtensa/ESP-DL versions |
| P1 — firmware | Integrate core ABI, feature adapter, named tensor bindings and one frozen binary | Host golden-vector replay, actual S3 input/output parity, full mask handling |
| P1 — resource/timing | Measure full pipeline including initialization and runtime scratch | On-device latency distribution, peak RAM, task-stack high-water, flash/link-map sizes |
| P1 — assays/model scope | Assess weak targets, Trp/HSA separation, Rev B spillover sensing and a real TAC channel | Wet-bench/calibration evidence and versioned TRD changes; no invented coefficients |
| P2 — clinical/product | Define intended use, clinical error criteria, validation design and operational data handling | Approved prospective validation and product requirements, not synthetic pass counts |

Existing seed namespaces 1–7 belong to IMT-010 and 16–21 to IMT-012; legacy low seeds also exist. Reserve new namespaces explicitly rather than recycling evaluated populations. Do not adjust reference widths, error thresholds, sample masks or gates after seeing the held-out results to manufacture a pass.

This documentation handoff performs no additional firmware action or experiment. The delivered system is a reproducible research engine with measured software behavior and explicitly open accuracy, hardware and validation gates.
