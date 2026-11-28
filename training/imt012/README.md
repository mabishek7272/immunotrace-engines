# IMT-012: stop before held-out scoring

Run from training/ with the existing pinned IMT-010 Python and ESP-PPQ environments:

```
.venv/bin/python -m imt012.protocol
.venv/bin/python -m imt012.train
.venv/bin/python -m imt012.select
.venv/bin/python -m imt012.export
.venv-ppq/bin/python -m imt012.quantize 1
.venv-ppq/bin/python -m imt012.quantize 2
```

The original artifacts are read-only references, with hashes in reference_baselines.json. No original dataset or trained weights are used for fitting or selection. Architecture/source packing and the canonical Rust physics APIs are reused. New seed namespaces 16..21 are disjoint from IMT-010 namespaces 1..7.

TRAIN balances revisions and mixes 50% ID with 50% shifted-noise envelope. Calibration has 2,048 separately seeded rows from that mixture. VAL_ID/VAL_NOISE have 2,400 rows per revision; TEST_ID/TEST_NOISE have 12,000 per revision, generated and sealed read-only. `frozen()` refuses to reopen TEST files at this gate. There is no final-scoring command in this experiment.

This bounded run uses 5,000 steps, batch 128, physics sub-batch 8, joint validation every 500 steps and patience 8. All loss weights remain 1/.1/.1 and physics derivatives execute in Rust. A single residual network learns 21 baseline skip weights. A frozen per-analyte gate is selected jointly across four validation groups, with baseline fallback enforcing no degradation in validation MAPE, MAE or MSE. Zero gates mean exact external Rust baseline, not an INT8-rounded copy. The guard is a measured aggregate validation property, not an individual-sample or test guarantee.

Discrete features use fixed 0/1 values; continuous scalar features standardize with TRAIN-only statistics and clamp to [-10,10]. No original normalization or quantization calibration artifacts are reused.
