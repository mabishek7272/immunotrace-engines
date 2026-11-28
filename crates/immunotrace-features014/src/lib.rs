#![no_std]
use optics_core::{preprocess::*, *};
pub mod scaling;
pub const DIRECT_INDICES: [usize; 4] = [5, 6, 8, 9];
pub const RESIDUAL_INDICES: [usize; 18] = [
    0, 1, 2, 3, 4, 7, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21,
];
#[repr(C)]
pub struct ModelInputs {
    pub sers: [f32; 4608],
    pub scalars: [f32; 135],
    pub baseline_log: [f32; 22],
}
/// Inputs must be valid and non-overlapping. revision: 0 A, 1 B.
/// This adapter is independent of the frozen optics-core C ABI.
#[no_mangle]
pub extern "C" fn immunotrace014_pack_features(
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
    dst.baseline_log[6] = 0.;
    for (a, an) in ANALYTES.iter().enumerate() {
        if a == 6 {
            continue;
        }
        let width = (an.healthy_plasma[1] - an.healthy_plasma[0]) * an.partition;
        dst.baseline_log[a] = libm::log1p(o.isf[a].max(0.) / width) as f32;
        push(dst.baseline_log[a] as f64);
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

/// ESP-DL target has two inputs. Baseline logs remain unquantized on the host.
#[repr(C, align(16))]
pub struct QuantizedInputs {
    pub sers_nwc: [i8; 4608],
    pub scalars: [i8; 135],
    pub padding: [i8; 9],
}
fn quantize(x: f32, exponent: i32) -> i8 {
    libm::floorf(x / libm::powf(2., exponent as f32) + 0.5).clamp(-128., 127.) as i8
}
/// Symmetric power-of-two encoding with ROUND_HALF_UP and NCL->NWC transpose.
#[no_mangle]
pub extern "C" fn immunotrace014_quantize_features(
    input: &ModelInputs,
    exponents: &[i32; 2],
    dst: &mut QuantizedInputs,
) -> i32 {
    if exponents.iter().any(|e| !(-120..=120).contains(e)) {
        return -2;
    }
    if input
        .sers
        .iter()
        .chain(input.scalars.iter())
        .any(|x| !x.is_finite())
    {
        return -3;
    }
    for b in 0..256 {
        for s in 0..18 {
            dst.sers_nwc[b * 18 + s] = quantize(input.sers[s * 256 + b], exponents[0]);
        }
    }
    for (i, x) in input.scalars.iter().enumerate() {
        dst.scalars[i] = quantize(*x, exponents[1]);
    }
    dst.padding.fill(0);
    0
}
/// Two independently aligned scale domains in the same model binary.
#[repr(C, align(16))]
pub struct QuantizedOutput {
    pub delta_log: [i8; 18],
    pub delta_padding: [i8; 14],
    pub direct_log: [i8; 4],
    pub direct_padding: [i8; 12],
}
#[repr(C)]
pub struct RevisionPolicies {
    pub mask_rev_a: u32,
    pub mask_rev_b: u32,
    pub calibrated_rev_a: u32,
    pub calibrated_rev_b: u32,
}
#[repr(C)]
pub struct Prediction {
    pub concentration_log: [f32; 22],
    pub calibrated_valid_mask: u32,
    pub baseline_valid_mask: u32,
}
/// Reconstruct canonical 22 outputs. No baseline addition occurs inside INT8.
/// A disabled head copies the original f32 baseline log bit-for-bit.
/// Quality bits are frozen validation properties; baseline bits are per sample.
/// Four direct heads always override baseline; calibrated quality is separate.
/// TAC has no independent TRD v1.0 sensor signal.
#[no_mangle]
pub extern "C" fn immunotrace014_reconstruct(
    input: &ModelInputs,
    output: &QuantizedOutput,
    exponents: &[i32; 2],
    baseline_valid: u32,
    revision: u32,
    policy: &RevisionPolicies,
    dst: &mut Prediction,
) -> i32 {
    if revision > 1 || exponents.iter().any(|e| !(-120..=120).contains(e)) {
        return -2;
    }
    let (mask, quality) = if revision == 0 {
        (policy.mask_rev_a, policy.calibrated_rev_a)
    } else {
        (policy.mask_rev_b, policy.calibrated_rev_b)
    };
    let delta_scale = libm::powf(2., exponents[0] as f32);
    let direct_scale = libm::powf(2., exponents[1] as f32);
    dst.concentration_log.copy_from_slice(&input.baseline_log);
    let mut available = 0u32;
    for (k, &a) in RESIDUAL_INDICES.iter().enumerate() {
        let baseline = input.baseline_log[a];
        if mask & (1 << a) != 0 {
            let delta = output.delta_log[k] as f32 * delta_scale;
            dst.concentration_log[a] = baseline + delta;
        }
        if dst.concentration_log[a].is_finite() && (mask | baseline_valid) & (1 << a) != 0 {
            available |= 1 << a;
        }
    }
    for (k, &a) in DIRECT_INDICES.iter().enumerate() {
        dst.concentration_log[a] = output.direct_log[k] as f32 * direct_scale;
        available |= 1 << a;
    }
    dst.baseline_valid_mask = baseline_valid & ((1 << 22) - 1) & !(1 << 6);
    dst.calibrated_valid_mask = quality & available & ((1 << 22) - 1);
    0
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
    pub inputs: [TensorBinding; 2],
    pub outputs: [TensorBinding; 2],
}
/// Buffers must remain alive for runtime execution. Every tensor is 16B aligned.
#[no_mangle]
pub extern "C" fn immunotrace014_named_bindings(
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
    ];
    dst.outputs = [
        TensorBinding {
            name: c"delta_log".as_ptr().cast(),
            data: output.delta_log.as_mut_ptr(),
            shape: [1, 18, 1],
            rank: 2,
            bytes: 18,
        },
        TensorBinding {
            name: c"direct_log".as_ptr().cast(),
            data: output.direct_log.as_mut_ptr(),
            shape: [1, 4, 1],
            rank: 2,
            bytes: 4,
        },
    ];
}
