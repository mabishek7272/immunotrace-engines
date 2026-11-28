#![no_std]
use optics_core::{preprocess::*, *};
pub mod scaling;
#[repr(C)]
pub struct ModelInputs {
    pub sers: [f32; 4608],
    pub scalars: [f32; 135],
    pub baseline_log: [f32; 21],
}
/// Inputs must be valid and non-overlapping. revision: 0 A, 1 B.
/// This adapter is independent of the frozen optics-core C ABI.
#[no_mangle]
pub extern "C" fn immunotrace012_pack_features(
    m: &Measurements,
    t: &Telemetry,
    o: &Inversion,
    revision: u32,
    dst: &mut ModelInputs,
) -> i32 {
    if revision > 1 {
        return -2;
    }
    let f = features(&Output {
        sers: m.sers,
        ..Output::default()
    });
    let mut v = [0f32; 135];
    let mut pos = 0;
    let mut push = |x: f64| {
        v[pos] = x as f32;
        pos += 1;
    };
    for x in m
        .zone1
        .iter()
        .chain(m.absorbance.iter())
        .chain(m.fluorescence.iter())
    {
        push(*x);
    }
    for x in [
        t.temperature_c,
        t.sodium_molar,
        t.mba_gain,
        t.spike_threshold,
        t.detector_noise_sigma_au,
    ] {
        push(x);
    }
    push(revision as f64);
    for i in 0..3 {
        push(((o.qc_mask >> i) & 1) as f64);
    }
    for i in 0..6 {
        push(((o.warning_mask >> i) & 1) as f64);
    }
    let mut j = 0;
    for (a, an) in ANALYTES.iter().enumerate() {
        if a == 6 {
            continue;
        }
        let width = (an.healthy_plasma[1] - an.healthy_plasma[0]) * an.partition;
        dst.baseline_log[j] = libm::log1p(o.isf[a].max(0.) / width) as f32;
        push(dst.baseline_log[j] as f64);
        j += 1;
    }
    for a in 0..22 {
        if a != 6 {
            push(((o.valid_mask >> a) & 1) as f64);
        }
    }
    for x in [
        o.dilution,
        o.curc_dil_molar,
        o.lipemia,
        o.optical_residual_rms,
        o.corrected_fluorescence[0],
        o.corrected_fluorescence[1],
        o.corrected_fluorescence[2],
        o.fouling_amplitude,
        o.homa_ir,
        o.kyn_trp_x100,
    ] {
        push(x);
    }
    for s in 0..18 {
        push(if s < 15 {
            f[2 * s + 1]
        } else if s == 17 {
            f[33]
        } else {
            0.
        });
    }
    for s in 0..18 {
        push(if s == 15 || s == 16 { 0. } else { 1. });
    }
    for (i, x) in v.iter().enumerate() {
        dst.scalars[i] =
            if (37..47).contains(&i) || (68..89).contains(&i) || (117..135).contains(&i) {
                *x
            } else {
                ((*x - scaling::MEAN[i]) / scaling::STD[i]).clamp(-10., 10.)
            };
    }
    for s in 0..18 {
        for b in 0..256 {
            dst.sers[s * 256 + b] = m.sers[s][b] as f32 / scaling::SERS_STD[s];
        }
    }
    0
}

/// Decode the network's normalized log-space concentrations in registry order.
/// Returns identifiable bits; TAC is explicitly zero and invalid.
#[no_mangle]
pub extern "C" fn immunotrace012_decode_prediction(log: &[f32; 21], isf: &mut [f64; 22]) -> u32 {
    let mut j = 0;
    let mut valid = 0;
    for (a, an) in ANALYTES.iter().enumerate() {
        if a == 6 {
            isf[a] = 0.;
            continue;
        }
        if log[j].is_finite() {
            let width = (an.healthy_plasma[1] - an.healthy_plasma[0]) * an.partition;
            isf[a] = libm::expm1(log[j].clamp(0., 15.) as f64) * width;
            valid |= 1 << a;
        } else {
            isf[a] = 0.;
        }
        j += 1;
    }
    valid
}

#[repr(C, align(16))]
pub struct QuantizedInputs {
    pub sers_nwc: [i8; 4608],
    pub scalars: [i8; 135],
    pub scalar_padding: [i8; 9],
    pub baseline_log: [i8; 21],
    pub end_padding: [i8; 11],
}
fn quantize(x: f32, exponent: i32) -> i8 {
    libm::floorf(x / libm::powf(2., exponent as f32) + 0.5).clamp(-128., 127.) as i8
}
/// ESP32-S3 symmetric power-of-two w8a8 encoding, ROUND_HALF_UP.
/// exponents order: sers, scalars, baseline_log. Output requires 16-byte alignment.
#[no_mangle]
pub extern "C" fn immunotrace012_quantize_features(
    input: &ModelInputs,
    exponents: &[i32; 3],
    dst: &mut QuantizedInputs,
) -> i32 {
    if exponents.iter().any(|e| !(-120..=120).contains(e)) {
        return -2;
    }
    if input
        .sers
        .iter()
        .chain(input.scalars.iter())
        .chain(input.baseline_log.iter())
        .any(|x| !x.is_finite())
    {
        return -3;
    }
    // ESP-DL Conv exporter changes ONNX NCL to target NWC. Never reinterpret bytes.
    for b in 0..256 {
        for s in 0..18 {
            dst.sers_nwc[b * 18 + s] = quantize(input.sers[s * 256 + b], exponents[0]);
        }
    }
    for (i, x) in input.scalars.iter().enumerate() {
        dst.scalars[i] = quantize(*x, exponents[1]);
    }
    for (i, x) in input.baseline_log.iter().enumerate() {
        dst.baseline_log[i] = quantize(*x, exponents[2]);
    }
    dst.scalar_padding.fill(0);
    dst.end_padding.fill(0);
    0
}
#[no_mangle]
pub extern "C" fn immunotrace012_decode_quantized_prediction(
    input: &[i8; 21],
    exponent: i32,
    isf: &mut [f64; 22],
) -> u32 {
    if !(-120..=120).contains(&exponent) {
        isf.fill(0.);
        return 0;
    }
    let scale = libm::powf(2., exponent as f32);
    let log = input.map(|q| q as f32 * scale);
    immunotrace012_decode_prediction(&log, isf)
}

#[repr(C, align(16))]
pub struct QuantizedOutput {
    pub values: [i8; 21],
    pub padding: [i8; 11],
}
/// Apply the validation-frozen mask; never replace an unavailable baseline with truth.
#[no_mangle]
pub extern "C" fn immunotrace012_apply_validation_gate(
    baseline: &[f64; 22],
    baseline_valid: u32,
    neural: &[f64; 22],
    gate: &[u8; 21],
    out: &mut [f64; 22],
) -> u32 {
    let mut j = 0;
    let mut valid = 0;
    for a in 0..22 {
        if a == 6 {
            out[a] = 0.;
            continue;
        }
        if gate[j] != 0 && neural[a].is_finite() {
            out[a] = neural[a];
            valid |= 1 << a;
        } else {
            out[a] = baseline[a];
            valid |= baseline_valid & (1 << a);
        }
        j += 1;
    }
    valid
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct TensorBinding {
    pub name: *const u8,
    pub data: *mut i8,
    pub shape: [u32; 3],
    pub rank: u32,
    pub bytes: u32,
}
#[repr(C)]
pub struct NamedBindings {
    pub inputs: [TensorBinding; 3],
    pub output: TensorBinding,
}
/// Buffer addresses are explicitly paired with target names, never graph positions.
/// Both aligned buffers must remain alive for the duration of runtime execution.
#[no_mangle]
pub extern "C" fn immunotrace012_named_bindings(
    input: &mut QuantizedInputs,
    output: &mut QuantizedOutput,
    dst: &mut NamedBindings,
) {
    dst.inputs = [
        TensorBinding {
            name: c"sers".as_ptr().cast(),
            data: input.sers_nwc.as_mut_ptr(),
            shape: [1, 256, 18],
            rank: 3,
            bytes: 4608,
        },
        TensorBinding {
            name: c"scalars".as_ptr().cast(),
            data: input.scalars.as_mut_ptr(),
            shape: [1, 135, 1],
            rank: 2,
            bytes: 135,
        },
        TensorBinding {
            name: c"baseline_log".as_ptr().cast(),
            data: input.baseline_log.as_mut_ptr(),
            shape: [1, 21, 1],
            rank: 2,
            bytes: 21,
        },
    ];
    dst.output = TensorBinding {
        name: c"concentration_log".as_ptr().cast(),
        data: output.values.as_mut_ptr(),
        shape: [1, 21, 1],
        rank: 2,
        bytes: 21,
    };
}
