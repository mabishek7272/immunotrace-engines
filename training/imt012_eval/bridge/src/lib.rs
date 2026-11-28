use immunotrace_features012::*;
use optics_core::{preprocess::*, Revision};
use std::sync::OnceLock;
static P: OnceLock<Preprocessor> = OnceLock::new();
#[no_mangle]
pub extern "C" fn prepare(
    m: &Measurements,
    t: &Telemetry,
    rev: u32,
    e: &[i32; 3],
    o: &mut Inversion,
    f: &mut ModelInputs,
    q: &mut QuantizedInputs,
) -> i32 {
    let revision = match rev {
        0 => Revision::A,
        1 => Revision::B,
        _ => return -2,
    };
    *o = P
        .get_or_init(Preprocessor::new)
        .process(m, *t, revision)
        .unwrap_or_default();
    let code = immunotrace012_pack_features(m, t, o, rev, f);
    if code != 0 {
        return code;
    }
    immunotrace012_quantize_features(f, e, q)
}
#[no_mangle]
pub extern "C" fn finish(
    o: &Inversion,
    fp: &[f32; 21],
    qi: &[i8; 21],
    exponent: i32,
    fg: &[u8; 21],
    ig: &[u8; 21],
    fout: &mut [f64; 22],
    raw: &mut [f64; 22],
    selected: &mut [f64; 22],
) -> u32 {
    let mut f = [0.; 22];
    immunotrace012_decode_prediction(fp, &mut f);
    immunotrace012_apply_validation_gate(&o.isf, o.valid_mask, &f, fg, fout);
    immunotrace012_decode_quantized_prediction(qi, exponent, raw);
    immunotrace012_apply_validation_gate(&o.isf, o.valid_mask, raw, ig, selected)
}
#[no_mangle]
pub extern "C" fn widths(out: &mut [f64; 22]) {
    for (a, s) in optics_core::ANALYTES.iter().enumerate() {
        out[a] = (s.healthy_plasma[1] - s.healthy_plasma[0]) * s.partition;
    }
}
