#!/bin/sh
set -eu
cd "$(dirname "$0")"
.venv/bin/python -m immunotrace.run_metadata
.venv/bin/python -m immunotrace.tensorboard_logs
.venv/bin/python -m immunotrace.calibrate
.venv/bin/python -m immunotrace.evaluate
.venv/bin/python -m immunotrace.export_model
.venv-ppq/bin/python quantize_esp.py > ../verification/IMT-010-quantization.log 2>&1
if grep -q 'cause an exception' ../verification/IMT-010-quantization.log; then echo 'ESP-DL export constraint failure'; exit 1; fi
.venv/bin/python -m immunotrace.evaluate
.venv/bin/python -m immunotrace.summarize
cd ..
cargo test --workspace > verification/IMT-010-cargo-test.log 2>&1
cargo clippy --workspace --all-targets -- -D warnings > verification/IMT-010-clippy.log 2>&1
cd training
.venv/bin/python -m pytest tests -q > ../verification/IMT-010-python-tests.log 2>&1
