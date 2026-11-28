use immunotrace_features::*;
#[test]
fn independent_model_layout() {
    assert_eq!(core::mem::size_of::<ModelInputs>(), (4608 + 135 + 21) * 4);
    assert_eq!(core::mem::align_of::<ModelInputs>(), 4);
}
#[test]
fn target_layout_and_rounding() {
    assert_eq!(core::mem::align_of::<QuantizedInputs>(), 16);
    assert_eq!(core::mem::size_of::<QuantizedInputs>(), 4784);
    let mut x = ModelInputs {
        sers: [0.; 4608],
        scalars: [0.; 135],
        baseline_log: [0.; 21],
    };
    x.sers[256 + 2] = 1.5;
    x.scalars[0] = -1.5;
    x.baseline_log[0] = 200.;
    let mut q = QuantizedInputs {
        sers_nwc: [0; 4608],
        scalars: [0; 135],
        scalar_padding: [0; 9],
        baseline_log: [0; 21],
        end_padding: [0; 11],
    };
    assert_eq!(immunotrace_quantize_features(&x, &[0, 0, 0], &mut q), 0);
    assert_eq!(q.sers_nwc[2 * 18 + 1], 2);
    assert_eq!(q.scalars[0], -1);
    assert_eq!(q.baseline_log[0], 127);
}
