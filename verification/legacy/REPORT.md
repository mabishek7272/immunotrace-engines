# IMT-007 verification report

Verified on 2026-11-25, aarch64-apple-darwin, rustc 1.100.0.

- cargo test --workspace --locked: 17 tests passed, 0 failed, no compiler warnings.
- cargo clippy --workspace --all-targets --locked -- -D warnings: passed.
- cargo check -p optics-core --no-default-features --locked: passed on the host target.
- Release CLI compilation: passed.
- Bare-metal cross-compilation: not verified. The thumbv7em-none-eabi standard-library download stalled and was stopped; the subsequent check reported missing core. ESP32-S3/Xtensa tools were not installed.
- Determinism: bit patterns match between 1-thread and 4-thread simulation for the same seed; different seed changes output.
- JSONL and CSV: export integration tests passed; missing calibration fails closed.
- Source provenance: source-sha256.txt records original input hashes. Existing project sources were not edited.

Release command (from workspace directory):

```sh
target/release/optics-cli --fixture --count 1000 --seed 20261125 --threads 4 --cohorts HEALTHY_HOMEOSTATIC,PCOS_INSULIN_RESISTANT,RA_PRODROMAL_FLARE,IBD_XENOBIOTIC_TRIGGER --output verification/batch.jsonl
```

Measured simulation time: 0.174903084 seconds, 5717.452 spectra/second. Total CLI time, including input parsing and export: 0.364661 seconds. Compilation is excluded. This is one local run, not a sustained throughput guarantee.

The JSONL contains 1000 records with all requested array dimensions verified: 387 Healthy, 236 PCOS, 210 RA and 167 IBD; 516 pre-meal and 484 post-meal +90-minute records. These are seeded resamples of the existing synthetic manifest, not new clinical subjects. Each record carries fixture_calibration=true.

The full verification gate for a calibrated production simulator remains open. Missing complete extinction, off-grid fluorescence, linewidth and detector data prevent a calibrated optical batch. Time-resolved +45/+120 and nutraceutical physiology require explicit source profiles; the API supports them but no unsupported disease factors were supplied. The 18-spot revised TRD and ESP32-S3 firmware integration are outside the implemented user-requested 16-spot equilibrium model.
