# IMT-014 TP-ML-02 ESP32-S3 HIL harness

This is a repository-contained ESP-IDF project for **ESP32-S3-WROOM-1-N16R8**, not classic ESP32. It uses the frozen 139584-byte IMT-014 model and the original Rust optics-core/features014 code. The project is configured for **ESP-IDF>=5.5.6** and pinned **ESP-DL 3.3.14**. CMake refuses another IDF target, a mismatched binary or a failed/missing SOUP-05 audit. Firmware checks S3 silicon, 16 MB physical Flash and 8 MB PSRAM at runtime. A module SKU still requires inspecting the board marking.

## Verification state

The host Rust static archive builds. Host C/C++ integration tests run all ten golden records through the real Rust preprocessor, normalization/packing, quantization and clinical policy with 0 LSB input difference and 0 output-bit difference. CMake host configuration/build and CTest pass. The ESP-IDF component CMake has a **configuration-only syntax smoke check** using mocked registration; this does not compile or link SDK APIs.

The local host has no idf.py or Xtensa esp Rust toolchain. **An actual IDF build, physical inference, target RAM and timing are unverified.** No firmware was flashed. The previously probed classic ESP32 board must not be used for this S3 benchmark. This is a HIL scaffold, not approved clinical firmware.

## Prerequisites and physical commands

Install/source ESP-IDF>=5.5.6 and its ESP32-S3 toolchain. Install the Espressif Rust `esp` toolchain/rust-src with espup, then source its export-esp.sh. The component manager resolves the pinned ESP-DL dependency. Cargo's build script still requires the project's canonical TRD source files at their existing repository-relative paths; they are never recreated or substituted here.

Set `ESP32S3_PORT` to the actual S3 board's USB port. With IDF and esp Rust already activated, run these exact three lines **from the repository root**:

```sh
idf.py -C firmware/esp32s3_hil_imt014 set-target esp32s3
idf.py -C firmware/esp32s3_hil_imt014 build
idf.py -C firmware/esp32s3_hil_imt014 -p "$ESP32S3_PORT" flash monitor
```

CMake builds the no_std static archive using:

```sh
cargo +esp build -Zbuild-std=core --release --target xtensa-esp32s3-none-elf --manifest-path firmware/esp32s3_hil_imt014/rust/Cargo.toml --target-dir firmware/esp32s3_hil_imt014/build/rust-target
```

Alternatively configure `IMT014_RUST_STATICLIB` with a prebuilt archive for that exact Xtensa target. Do not link a host or RISC-V archive into S3 firmware. The Rust panic handler calls the platform abort function; runtime Rust physics/adapter code has no alloc dependency. The IDF/ESP-DL framework itself uses managed heap arenas.

## Target execution contract

The frozen source C ABI at include/immunotrace_optics.h stays float64. Before using structs, the target compares C sizeof/alignment with layout metadata returned by the compiled Rust archive; architecture-dependent layout mismatches abort before preprocessing. A separate features014 C header provides f32 model inputs, canonical 22 baseline logs and output masks. Every target tensor has 16-byte alignment. Inputs are bound by **name**, not index: sers NWC[1,256,18], scalars[1,135]. Outputs are named delta_log[1,18] and direct_log[1,4], each with independently padded/aligned storage. Exponents are sers−4, scalars−6, residual−8, direct−6.

The ten fixed records are captured during the authorized one-shot scoring pass: five per revision, three ID and two NOISE records per revision. The choice is fixed by row index, not performance. The harness never reopens or rescans TEST data to select easier vectors. Cached raw measurements, expected input bytes, output codes and canonical f32 output bit patterns are recorded in golden_vectors.json; include/golden_vectors.hpp is generated from it. Each vector also runs a separate negative-half-step quantizer probe (-0.5/-1.5/-2.5 -> 0/-1/-2). The probe never alters the raw optical record.

For each vector, the device executes real Rust preprocessing, feature packing, discrete-aware normalization, NCL->NWC transpose and ROUND_HALF_UP quantization, then ESP-DL inference and `imt014_apply_policy`. Inputs must have 0 LSB difference. Output code differences, maximum absolute normalized-log error and maximum f32 ULP delta are logged against the frozen desktop simulation. The harness requires 0 output-code/ULP difference for a passing parity result and records any failure rather than retuning the model.

Model loading/arena planning and workspace initialization occur once outside timed samples. The default main task stack is 128 KiB to accommodate the existing core's initialization path; the core workspace is in PSRAM and the NN internal arena preference is 64 KiB. These are configurations, not measurements. Actual resource use must be reviewed on-device. Cold first inference and later samples are all reported without discarding a slow vector.

## Clinical output and 520-byte packet gate

Revision masks are frozen at A 0x1bbc84/B 0x1bac89 and calibrated-valid masks A 0x28c412/B 0x204412. The policy calls the unchanged Rust reconstruction function. Full diagnostic log outputs remain available only to HIL verification. Clinical log/native fields are NaN for every uncalibrated analyte. **TAC index 6 always has NaN, FLAG_UNMEASURED_TRD_V1 and a cleared calibrated bit.** The serializer rejects exposed TAC or any other finite uncalibrated clinical value.

`Imt014HilPacket520` is an explicitly versioned **HIL-only** 520-byte envelope, not an invented assertion about the production BLE GATT protocol. Little-endian layout: magic bytes 0..3 (`IM14`), version u32 at 4, length at 8, revision at 12, calibrated mask at 16, baseline-valid mask at 20, clinical f32 logs at 24 (22 values), native f64 concentrations at 112 (22 values), u32 flags at 288 (22 values), remaining bytes zero. Firmware does not initialize BLE or transmit diagnostic trend values over GATT. Production transport integration must retain this clinical gate and supply its reviewed wire schema.

## UART evidence and failure gates

Capture JSON lines from UART. Each line includes vector/revision identity, input/output parity, max absolute/ULP deltas, `preproc_us`, `pinn_infer_us`, `total_edge_us`, `internal_sram_high_water_bytes`, `psram_high_water_bytes`, `task_stack_high_water_bytes` and pass/fail. Limits are strictly<64000us,<42000us and<110000us respectively. Input mismatch aborts before inference; output or timing failure is logged and causes the final summary to fail.

The requested heap “high_water” fields report `heap_caps_get_minimum_free_size`, **minimum free heap bytes**, not peak allocation. JSON explicitly identifies that semantics. Stack high-water reports IDF's minimum free stack bytes, without multiplying by a word size. No numeric device result is supplied before a physical run.

## Host tests and evidence regeneration

From the repo root:

```sh
cmake -S firmware/esp32s3_hil_imt014 -B firmware/esp32s3_hil_imt014/host/build -DIMT014_HOST_TEST=ON
cmake --build firmware/esp32s3_hil_imt014/host/build -j4
ctest --test-dir firmware/esp32s3_hil_imt014/host/build --output-on-failure
cmake -S firmware/esp32s3_hil_imt014/host/cmake_syntax -B firmware/esp32s3_hil_imt014/host/syntax-build
```

The last command is only a CMake syntax/configuration check with mocked IDF registration, not a target build. CMake 3.31.6 was used locally via isolated `uv tool run --from cmake==3.31.6`. Logs are under logs/.

`training/imt014/eval_sealed.py` contains the isolated evaluator/audit/report CLI. **Do not rerun `score` or delete its exclusive marker.** Safe commands `verify`, `audit`, `report` and `golden` use integrity checks, frozen exporter vectors or cached evidence. No weights, normalization, training scripts or masks are changed. `golden` uses only cached records; `report` uses only saved predictions. The original stop-gate/export tests_scored fields remain untouched; the new evaluation report records tests_scored=true.

## Sources and scope

Pinned API references are stored under reference/ and originate from [ESP-DL v3.3.14](https://github.com/espressif/esp-dl/tree/v3.3.14) and [ESP-IDF v5.5.6](https://github.com/espressif/esp-idf/tree/v5.5.6). RAM/stack semantics follow [Espressif's RAM guide](https://docs.espressif.com/projects/esp-idf/en/v5.5.5/esp32/api-guides/performance/ram-usage.html). SOUP checks reference issues [341](https://github.com/espressif/esp-dl/issues/341), [337](https://github.com/espressif/esp-dl/issues/337), [343](https://github.com/espressif/esp-dl/issues/343), [287](https://github.com/espressif/esp-dl/issues/287).

Synthetic simulator metrics are not wet-bench or clinical accuracy. Operator absence is a hazard-specific audit, not complete ISO14971 compliance. Physical TP-ML-02 results remain a deployment release gate.
