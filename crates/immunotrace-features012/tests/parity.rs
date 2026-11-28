use immunotrace_features012::*;
#[test]
fn exported_vectors_zero_lsb() {
    let path = concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../export/imt012/run1/vectors.json"
    );
    let text = std::fs::read_to_string(path).expect("run IMT-012 export first");
    let v: serde_json::Value = serde_json::from_str(&text).unwrap();
    let e = core::array::from_fn(|i| v["exponents"][i].as_i64().unwrap() as i32);
    for row in v["rows"].as_array().unwrap() {
        let input = ModelInputs {
            sers: core::array::from_fn(|i| row["sers"][i].as_f64().unwrap() as f32),
            scalars: core::array::from_fn(|i| row["scalars"][i].as_f64().unwrap() as f32),
            baseline_log: core::array::from_fn(|i| row["baseline_log"][i].as_f64().unwrap() as f32),
        };
        let mut dst = QuantizedInputs {
            sers_nwc: [0; 4608],
            scalars: [0; 135],
            scalar_padding: [0; 9],
            baseline_log: [0; 21],
            end_padding: [0; 11],
        };
        assert_eq!(immunotrace012_quantize_features(&input, &e, &mut dst), 0);
        for (actual, key) in [
            (&dst.sers_nwc[..], "sers_expected"),
            (&dst.scalars[..], "scalars_expected"),
            (&dst.baseline_log[..], "baseline_log_expected"),
        ] {
            for (a, b) in actual.iter().zip(row[key].as_array().unwrap()) {
                assert_eq!(*a as i64, b.as_i64().unwrap(), "nonzero LSB difference");
            }
        }
    }
    println!("8 exporter vectors: 0 LSB difference, NCL->NWC and all scalar/baseline inputs");
}
#[test]
fn negative_half_steps() {
    assert_eq!(core::mem::align_of::<QuantizedOutput>(), 16);
    assert_eq!(core::mem::size_of::<QuantizedOutput>(), 32);
    let mut x = ModelInputs {
        sers: [0.; 4608],
        scalars: [0.; 135],
        baseline_log: [0.; 21],
    };
    x.scalars[..3].copy_from_slice(&[-0.5, -1.5, -2.5]);
    let mut q = QuantizedInputs {
        sers_nwc: [0; 4608],
        scalars: [0; 135],
        scalar_padding: [0; 9],
        baseline_log: [0; 21],
        end_padding: [0; 11],
    };
    immunotrace012_quantize_features(&x, &[0, 0, 0], &mut q);
    assert_eq!(&q.scalars[..3], &[0, -1, -2]);
    assert_eq!(core::mem::align_of::<QuantizedInputs>(), 16);
    assert_eq!(core::mem::offset_of!(QuantizedInputs, baseline_log) % 16, 0);
    assert_eq!(core::mem::offset_of!(QuantizedInputs, scalars) % 16, 0);
    println!("negative half steps -0.5/-1.5/-2.5 -> 0/-1/-2; 0 LSB");
}
#[test]
fn target_bindings_are_named_and_aligned() {
    let mut input = QuantizedInputs {
        sers_nwc: [0; 4608],
        scalars: [0; 135],
        scalar_padding: [0; 9],
        baseline_log: [0; 21],
        end_padding: [0; 11],
    };
    let mut output = QuantizedOutput {
        values: [0; 21],
        padding: [0; 11],
    };
    let empty = TensorBinding {
        name: core::ptr::null(),
        data: core::ptr::null_mut(),
        shape: [0; 3],
        rank: 0,
        bytes: 0,
    };
    let mut b = NamedBindings {
        inputs: [empty; 3],
        output: empty,
    };
    immunotrace012_named_bindings(&mut input, &mut output, &mut b);
    for (binding, expected) in b.inputs.iter().chain(core::iter::once(&b.output)).zip([
        "sers",
        "scalars",
        "baseline_log",
        "concentration_log",
    ]) {
        let name = unsafe { std::ffi::CStr::from_ptr(binding.name.cast()) };
        assert_eq!(name.to_str().unwrap(), expected);
        assert_eq!(binding.data as usize % 16, 0);
    }
    println!("target binding names and input/output 16-byte alignment verified");
}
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
        baseline_log: [0.; 21],
    };
    assert_eq!(
        immunotrace012_pack_features(&m, &Telemetry::default(), &o, 1, &mut dst),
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
