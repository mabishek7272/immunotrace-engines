#![cfg(feature = "ffi")]
use optics_core::{ffi::*, preprocess::*, *};
#[test]
fn ffi_matches_safe_api_and_checks_null() {
    let mut p = core::mem::MaybeUninit::<Preprocessor>::uninit();
    let s = State::default();
    let mut o = Output::default();
    forward_into(&s, Revision::A, &mut o).unwrap();
    let input = Measurements::from(&o);
    let t = Telemetry::default();
    let mut out = Inversion::default();
    unsafe {
        assert_eq!(immunotrace_preprocessor_init(p.as_mut_ptr()), 0);
        assert_eq!(
            immunotrace_preprocessor_size(),
            core::mem::size_of::<Preprocessor>()
        );
        assert_eq!(
            immunotrace_preprocess_sample(p.as_ptr(), &input, &t, 0, &mut out),
            0
        );
        let expected = p.assume_init_ref().process(&input, t, Revision::A).unwrap();
        assert_eq!(out.isf, expected.isf);
        assert_eq!(
            immunotrace_preprocess_sample(core::ptr::null(), &input, &t, 0, &mut out),
            -1
        );
        assert_eq!(
            immunotrace_preprocess_sample(p.as_ptr(), &input, &t, 7, &mut out),
            -2
        );
    }
}
