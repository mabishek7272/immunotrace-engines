# IMT-013 read-only held-out evaluation

This folder adds a host C-ABI bridge and frozen-configuration executor by adapting the IMT-012 evaluation harness. No experiment source, weights, statistics, masks, export or earlier artifact is changed. The bridge uses the real optics-core Preprocessor and immunotrace-features013 packing/quantization/reconstruction code. It is a host evaluation, not physical ESP32-S3 inference.

The single authorized scoring run uses a create-exclusive marker. **Do not rerun scoring.** Saved predictions and metrics support audits without another inference pass. No marker deletion or test-based tuning is permitted.

From training/, report regeneration is safe:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m imt013_eval.report
```

Initial bridge build (workspace root):

```sh
cargo build --release --manifest-path training/imt013_eval/bridge/Cargo.toml --target-dir target
```

The completed scoring command, recorded for provenance only, is `.venv/bin/python -m imt013_eval.score`. It refuses a second pass if `results/scoring.started.json` exists. `--verify-only` checks only frozen exporter vectors and artifact hashes; it opens no TEST arrays.
