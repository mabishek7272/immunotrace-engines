# Authorized one-time IMT-012 held-out evaluation

The single scoring pass has completed. Do not rerun forward inference. The create-exclusive marker in results/scoring.started.json blocks accidental repeats.

The frozen model/calibration/masks and all prior reference artifacts remain unchanged. results/ contains the pre/post integrity evidence, four cached prediction batches and metric CSV. reports/IMT-012_test_results.md is the evaluation status/report; frozen export stop-gate metadata is historical and remains unchanged.

To regenerate presentation from the saved metrics without further inference:

```
cd training
.venv-ppq/bin/python -m imt012_eval.report
```

score.py uses the compiled Rust bridge for preprocessing, normalization, quantization, decoding and exact baseline fallback. frozen_int8.py executes saved ONNX weights with saved ESP-PPQ scales/states; it does not recalibrate. The frozen embedded export vector and eight adapter input vectors were verified before TEST access. This is host simulation, not physical ESP32-S3 execution.
