use immunotrace_features014::*;
#[test]
fn binary_bypass_and_continuous_clamp() {
    use optics_core::preprocess::{Inversion, Measurements, Telemetry};
    let mut m = Measurements {
        zone1: [0.; 4],
        absorbance: [0.; 25],
        fluorescence: [0.; 3],
        sers: [[0.; 256]; 18],
    };
    m.zone1[0] = 1e20;
    m.zone1[1] = -1e20;
    let o = Inversion {
        valid_mask: ((1 << 22) - 1) & !(1 << 6) & !(1 << 12),
        qc_mask: 7,
        warning_mask: 1 | 8,
        ..Inversion::default()
    };
    let mut dst = ModelInputs {
        sers: [0.; 4608],
        scalars: [0.; 135],
        baseline_log: [0.; 22],
    };
    assert_eq!(
        immunotrace014_pack_features(&m, &Telemetry::default(), &o, 1, &mut dst),
        0
    );
    assert_eq!(dst.scalars[79], 0.);
    assert_eq!(dst.scalars[78], 1.);
    assert_eq!(dst.scalars[37], 1.);
    assert_eq!(dst.scalars[44], 1.);
    assert_eq!(dst.scalars[0], 10.);
    assert_eq!(dst.scalars[1], -10.);
    for (i, value) in dst.scalars.iter().enumerate() {
        if (37..47).contains(&i) || (68..89).contains(&i) || (117..135).contains(&i) {
            assert!(*value == 0. || *value == 1.);
        } else {
            assert!((-10. ..=10.).contains(value));
        }
    }
    println!(
        "all 49 discrete channels bypass z-score; SHBG 79=0; continuous values bounded [-10,10]"
    );
}
fn input() -> ModelInputs {
    ModelInputs {
        sers: [0.; 4608],
        scalars: [0.; 135],
        baseline_log: [0.; 22],
    }
}
fn quantized() -> QuantizedInputs {
    QuantizedInputs {
        sers_nwc: [0; 4608],
        scalars: [0; 135],
        padding: [0; 9],
    }
}
fn output() -> QuantizedOutput {
    QuantizedOutput {
        delta_log: [0; 18],
        delta_padding: [0; 14],
        direct_log: [0; 4],
        direct_padding: [0; 12],
    }
}
#[test]
fn exported_vectors_zero_lsb_and_float32_baseline_addition() {
    let path = concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../export/imt014/run1/vectors.json"
    );
    let text = std::fs::read_to_string(path).expect("run IMT-014 export first");
    let v: serde_json::Value = serde_json::from_str(&text).unwrap();
    let exponents = core::array::from_fn(|i| v["exponents"][i].as_i64().unwrap() as i32);
    let oe = core::array::from_fn(|i| v["output_exponents"][i].as_i64().unwrap() as i32);
    let policy = RevisionPolicies {
        mask_rev_a: v["policies"]["A"]["mask"].as_u64().unwrap() as u32,
        mask_rev_b: v["policies"]["B"]["mask"].as_u64().unwrap() as u32,
        calibrated_rev_a: v["policies"]["A"]["calibrated_valid_mask"]
            .as_u64()
            .unwrap() as u32,
        calibrated_rev_b: v["policies"]["B"]["calibrated_valid_mask"]
            .as_u64()
            .unwrap() as u32,
    };
    let preprocessor = optics_core::preprocess::Preprocessor::new();
    for row in v["rows"].as_array().unwrap() {
        let mut x = input();
        x.sers = core::array::from_fn(|i| row["sers"][i].as_f64().unwrap() as f32);
        x.scalars = core::array::from_fn(|i| row["scalars"][i].as_f64().unwrap() as f32);
        x.baseline_log = core::array::from_fn(|i| row["baseline_log"][i].as_f64().unwrap() as f32);
        let mut q = quantized();
        assert_eq!(immunotrace014_quantize_features(&x, &exponents, &mut q), 0);
        for (actual, key) in [
            (&q.sers_nwc[..], "sers_expected"),
            (&q.scalars[..], "scalars_expected"),
        ] {
            for (a, b) in actual.iter().zip(row[key].as_array().unwrap()) {
                assert_eq!(*a as i64, b.as_i64().unwrap(), "nonzero input LSB");
            }
        }
        // Full raw-f32 -> exact core -> adapter -> target INT8 parity.
        let r = &row["raw"];
        let m = optics_core::preprocess::Measurements {
            zone1: core::array::from_fn(|i| r["zone1_ec"][i].as_f64().unwrap() as f32 as f64),
            absorbance: core::array::from_fn(|i| {
                r["stage1_abs"][i].as_f64().unwrap() as f32 as f64
            }),
            fluorescence: core::array::from_fn(|i| {
                r["stage1_fluor"][i].as_f64().unwrap() as f32 as f64
            }),
            sers: core::array::from_fn(|s| {
                core::array::from_fn(|b| r["stage2_sers_raw"][s][b].as_f64().unwrap() as f32 as f64)
            }),
        };
        let telemetry = optics_core::preprocess::Telemetry {
            temperature_c: r["chamber_temp_c"].as_f64().unwrap() as f32 as f64,
            detector_noise_sigma_au: r["detector_noise_sigma_au"].as_f64().unwrap() as f32 as f64,
            ..optics_core::preprocess::Telemetry::default()
        };
        let raw_revision = if row["raw_revision"].as_str().unwrap() == "A" {
            0
        } else {
            1
        };
        let hardware = if raw_revision == 0 {
            optics_core::Revision::A
        } else {
            optics_core::Revision::B
        };
        let inverse = preprocessor.process(&m, telemetry, hardware).unwrap();
        let mut packed = input();
        assert_eq!(
            immunotrace014_pack_features(&m, &telemetry, &inverse, raw_revision, &mut packed),
            0
        );
        let mut packed_q = quantized();
        assert_eq!(
            immunotrace014_quantize_features(&packed, &exponents, &mut packed_q),
            0
        );
        assert_eq!(
            packed_q.sers_nwc, q.sers_nwc,
            "raw-to-target spectral LSB mismatch"
        );
        assert_eq!(
            packed_q.scalars, q.scalars,
            "raw-to-target scalar LSB mismatch"
        );
        let mut o = output();
        o.delta_log = core::array::from_fn(|i| row["delta_expected"][i].as_i64().unwrap() as i8);
        o.direct_log = core::array::from_fn(|i| row["direct_expected"][i].as_i64().unwrap() as i8);
        for (rev, key) in [(0, "A"), (1, "B")] {
            let mut prediction = Prediction {
                concentration_log: [0.; 22],
                calibrated_valid_mask: 0,
                baseline_valid_mask: 0,
            };
            let valid = ((1 << 22) - 1) & !(1 << 6);
            assert_eq!(
                immunotrace014_reconstruct(&x, &o, &oe, valid, rev, &policy, &mut prediction),
                0
            );
            for (i, value) in prediction.concentration_log.iter().enumerate() {
                assert_eq!(
                    value.to_bits() as u64,
                    row["revisions"][key]["expected_log_bits"][i]
                        .as_u64()
                        .unwrap(),
                    "nonzero output bit difference at {i}"
                );
            }
            assert_eq!(prediction.baseline_valid_mask, valid);
            assert_eq!(
                prediction.calibrated_valid_mask,
                if rev == 0 {
                    policy.calibrated_rev_a
                } else {
                    policy.calibrated_rev_b
                }
            );
        }
    }
    println!("8 exporter vectors: 0 LSB inputs; both revisions 0-bit output difference; float32 baseline addition and exact fallback verified");
}
#[test]
fn negative_half_steps_and_named_aligned_bindings() {
    let mut x = input();
    x.scalars[..3].copy_from_slice(&[-0.5, -1.5, -2.5]);
    let mut q = quantized();
    assert_eq!(immunotrace014_quantize_features(&x, &[0, 0], &mut q), 0);
    assert_eq!(&q.scalars[..3], &[0, -1, -2]);
    let mut o = output();
    let empty = TensorBinding {
        name: core::ptr::null(),
        data: core::ptr::null_mut(),
        shape: [0; 3],
        rank: 0,
        bytes: 0,
    };
    let mut b = NamedBindings {
        inputs: [empty; 2],
        outputs: [empty; 2],
    };
    immunotrace014_named_bindings(&mut q, &mut o, &mut b);
    for (binding, name) in
        b.inputs
            .iter()
            .chain(b.outputs.iter())
            .zip(["sers", "scalars", "delta_log", "direct_log"])
    {
        assert_eq!(binding.data as usize % 16, 0);
        let actual = unsafe { std::ffi::CStr::from_ptr(binding.name.cast()) };
        assert_eq!(actual.to_str().unwrap(), name);
    }
    assert_eq!(b.inputs[0].shape, [1, 256, 18]);
    assert_eq!(core::mem::size_of::<QuantizedOutput>(), 48);
    println!(
        "negative half-steps -> 0/-1/-2: 0 LSB; all tensor names and 16-byte alignment verified"
    );
}
#[test]
fn revision_masks_exact_fallback_and_reject_invalid_contract() {
    let mut x = input();
    x.baseline_log.fill(0.12345679);
    let mut o = output();
    o.delta_log.fill(64);
    o.direct_log = [10, 20, 30, 40];
    let p = RevisionPolicies {
        mask_rev_a: 1,
        mask_rev_b: 2,
        calibrated_rev_a: 1,
        calibrated_rev_b: 2,
    };
    let mut r = Prediction {
        concentration_log: [0.; 22],
        calibrated_valid_mask: 0,
        baseline_valid_mask: 0,
    };
    assert_eq!(
        immunotrace014_reconstruct(&x, &o, &[-8, -6], 0, 0, &p, &mut r),
        0
    );
    assert_eq!(
        r.concentration_log[0].to_bits(),
        (0.12345679f32 + 0.25f32).to_bits()
    );
    assert_eq!(
        r.concentration_log[1].to_bits(),
        x.baseline_log[1].to_bits()
    );
    assert_eq!(r.calibrated_valid_mask, 1);
    for (a, code) in DIRECT_INDICES.iter().zip([10, 20, 30, 40]) {
        assert_eq!(r.concentration_log[*a], code as f32 / 64.);
    }
    assert_eq!(
        immunotrace014_reconstruct(&x, &o, &[-8, -6], 0, 1, &p, &mut r),
        0
    );
    assert_eq!(r.calibrated_valid_mask, 2);
    assert_eq!(
        immunotrace014_reconstruct(&x, &o, &[-8, -6], 0, 2, &p, &mut r),
        -2
    );
    let mut q = quantized();
    assert_eq!(immunotrace014_quantize_features(&x, &[121, 0], &mut q), -2);
    x.scalars[0] = f32::NAN;
    assert_eq!(immunotrace014_quantize_features(&x, &[0, 0], &mut q), -3);
}
