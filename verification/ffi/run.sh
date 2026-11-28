#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
cargo build -p optics-core --features ffi --message-format=json > /tmp/imt-ffi-artifacts.jsonl
imt_rlib=$(jq -r 'select(.reason=="compiler-artifact" and .target.name=="optics_core")|.filenames[]|select(endswith(".rlib"))' /tmp/imt-ffi-artifacts.jsonl | tail -n 1)
# Cargo in this environment isolates dependency outputs under build/*/out.
imt_dependencies=$(find target/debug -name 'liblibm-*.rlib' -print | head -n 1)
imt_deps_dir=$(dirname "$imt_dependencies")
rustc --edition=2021 --crate-type staticlib verification/ffi/host_bridge.rs --extern "optics_core=$imt_rlib" -L "dependency=$imt_deps_dir" -L dependency=target/debug -o /tmp/libimt_ffi_smoke.a
cc -std=c11 -D_POSIX_C_SOURCE=200112L -Wall -Wextra -Werror -I include verification/ffi/smoke.c /tmp/libimt_ffi_smoke.a -lpthread -ldl -lm -o /tmp/imt_ffi_smoke
/tmp/imt_ffi_smoke
