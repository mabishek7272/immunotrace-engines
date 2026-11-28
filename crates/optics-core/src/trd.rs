//! Frozen reference-generator equations; model calibration, not wet-lab validation.
use crate::{ANALYTES, HB_EXTINCTION, WAVELENGTHS_NM};
pub const N_ANALYTES: usize = 22;
pub const N_STAGE1_CH: usize = 25;
pub const N_FLUOR_CH: usize = 3;
pub const N_SERS_SPOTS: usize = 18;
pub const N_SERS_BINS: usize = 256;
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Revision {
    A,
    B,
}
impl Revision {
    pub fn buffer(self) -> f64 {
        match self {
            Self::A => 18.0,
            Self::B => 8.0,
        }
    }
    pub fn mwco(self) -> f64 {
        match self {
            Self::A => 1.0,
            Self::B => 0.01,
        }
    }
}
#[derive(Clone, Copy, Debug)]
pub struct Spot {
    pub analyte: usize,
    pub kd: f64,
    pub kon: f64,
    pub koff: f64,
    pub ec50: f64,
    pub mode: u8,
    pub reporter: u8,
    pub shift: f64,
    pub reference: f64,
}
include!(concat!(env!("OUT_DIR"), "/trd_constants.rs"));
#[derive(Clone, Debug)]
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct State {
    /// Native-unit ISF concentrations in the registry order.
    pub isf: [f64; 22],
    pub volume: f64,
    pub hemolysis: f64,
    pub spo2: f64,
    pub temperature: f64,
    pub hsa: f64,
    pub bilirubin: f64,
    pub carotene: f64,
    pub riboflavin: f64,
    pub curcuminoids_um: f64,
    pub lipemia: f64,
    pub bubble_factor: f64,
    pub background_gain: f64,
    pub mba_gain: f64,
    pub laser_gain: f64,
    pub fouling: f64,
    pub sodium: f64,
}
impl Default for State {
    fn default() -> Self {
        Self {
            isf: [0.0; 22],
            volume: 2.0,
            hemolysis: 0.0,
            spo2: 0.76,
            temperature: 37.0,
            hsa: 251.5e-6,
            bilirubin: 9e-6,
            carotene: 1.05e-6,
            riboflavin: 0.215e-6,
            curcuminoids_um: 0.0,
            lipemia: 0.0,
            bubble_factor: 1.0,
            background_gain: 1.0,
            mba_gain: 1.0,
            laser_gain: 1.0,
            fouling: 0.055,
            sodium: 0.140,
        }
    }
}
#[derive(Clone, Debug, PartialEq)]
pub struct Output {
    pub zone1: [f64; 4],
    pub absorbance: [f64; 25],
    pub fluorescence: [f64; 3],
    pub sers: [[f64; 256]; 18],
    pub estimated_hemolysis: f64,
    pub ife: f64,
    pub qc: [bool; 4],
}
impl Default for Output {
    fn default() -> Self {
        Self {
            zone1: [0.0; 4],
            absorbance: [0.0; 25],
            fluorescence: [0.0; 3],
            sers: [[0.0; 256]; 18],
            estimated_hemolysis: 0.0,
            ife: 0.0,
            qc: [false; 4],
        }
    }
}
pub fn dilution(volume: f64, rev: Revision) -> f64 {
    (volume + rev.buffer()) / volume
}
pub fn gaussian(x: f64, mu: f64, sigma: f64) -> f64 {
    libm::exp(-0.5 * ((x - mu) / sigma) * ((x - mu) / sigma))
}
pub fn lorentz(x: f64, mu: f64, gamma: f64) -> f64 {
    gamma * gamma / ((x - mu) * (x - mu) + gamma * gamma)
}
pub fn wavenumber(i: usize) -> f64 {
    (400.0 + 1400.0 * i as f64 / 255.0) as f32 as f64
}
pub fn throughput(x: f64) -> f64 {
    let t = (x - 400.0) / 1400.0;
    1.08 - 0.34 * t - 0.12 * t * t
}
pub fn ef(d: f64) -> f64 {
    libm::pow(4.5 / (4.5 + d), 12.0)
}
pub fn kinetic(c: f64, kd: f64, kon: f64, koff: f64, t: f64) -> f64 {
    c / (c + kd) * (-libm::expm1(-(kon * c + koff) * t))
}
pub fn reporter_amplitude(s: Spot, c: f64) -> f64 {
    if s.mode == 2 {
        return 0.04 + 1.25 / (1.0 + libm::pow(s.ec50 / c.max(1e-18), 1.05));
    }
    let theta = if s.mode == 1 {
        (0.55 * c / (c + 5e-9) + 0.45 * c / (c + 8e-8))
            * (-libm::expm1(-(s.kon * c + s.koff) * 40.0))
    } else {
        kinetic(c, s.kd, s.kon, s.koff, 40.0)
    };
    (if s.mode == 1 { 1.20 } else { 1.15 }) * ((1.0 - theta) * ef(0.5) + theta * ef(2.0)) / ef(0.5)
}
pub fn extinction(group: usize, w: f64) -> f64 {
    GAUSSIANS[group]
        .iter()
        .map(|p| gaussian(w, p[0], p[1]) * p[2])
        .sum()
}
/// Same background-subtracted six-band OMLC least squares estimator as reference source.
pub fn estimate_hemolysis(abs: &[f64; 25], lipemia: f64, df: f64) -> f64 {
    let (mut aa, mut ab, mut bb, mut ay, mut by) = (0.0, 0.0, 0.0, 0.0, 0.0);
    for i in [5, 6, 7, 11, 12, 13] {
        let [a, b] = HB_EXTINCTION[i];
        let y = abs[i] - lipemia * 0.028 * libm::pow(WAVELENGTHS_NM[i] / 500.0, -1.2);
        aa += a * a;
        ab += a * b;
        bb += b * b;
        ay += a * y;
        by += b * y;
    }
    let det = aa * bb - ab * ab;
    let oxy = (bb * ay - ab * by) / det;
    let deoxy = (aa * by - ab * ay) / det;
    (oxy + deoxy).max(0.0) * df / 2.326e-3 * 100.0
}
/// Apply source fluorescence and QC to supplied (possibly noise-augmented) absorbance.
pub fn finish_optics(s: &State, rev: Revision, out: &mut Output) {
    let df = dilution(s.volume, rev);
    let c = s.isf.map(|x| x / df);
    let hsa = s.hsa / df * rev.mwco();
    let curc = s.curcuminoids_um * 1e-6 / df;
    let intrinsic = [
        (c[5] * ANALYTES[5].molar_conversion * 5500.0 * 0.13
            + hsa * 35700.0 * 0.15 / (1.0 + 1.8e5 * curc))
            * 4.2,
        (c[21] * ANALYTES[21].molar_conversion * 0.25 * 6220.0 * 0.019 + s.lipemia * 0.015) * 12.0,
        (s.riboflavin * 0.85 / df * 10600.0 * 0.24
            + c[20] * ANALYTES[20].molar_conversion * 4850.0 * 0.0009)
            * 8.5,
    ];
    for (k, i) in [1, 3, 4].into_iter().enumerate() {
        out.fluorescence[k] = intrinsic[k] * libm::pow(10.0, -0.5 * out.absorbance[i]);
    }
    out.ife = libm::pow(10.0, 0.5 * out.absorbance[1]);
    out.estimated_hemolysis = estimate_hemolysis(&out.absorbance, s.lipemia, df) / rev.mwco();
    out.qc = [
        s.volume >= 1.5,
        out.estimated_hemolysis < 1.0,
        out.absorbance[24] >= 0.145,
        false,
    ];
    out.qc[3] = out.qc[..3].iter().all(|x| *x);
}
pub fn forward_into(s: &State, rev: Revision, out: &mut Output) -> Result<(), &'static str> {
    if !(0.5..=5.0).contains(&s.volume)
        || !(0.0..=3.0).contains(&s.hemolysis)
        || !(0.0..=1.0).contains(&s.spo2)
        || !s.temperature.is_finite()
        || !s
            .isf
            .iter()
            .chain(
                [
                    s.hsa,
                    s.bilirubin,
                    s.carotene,
                    s.riboflavin,
                    s.curcuminoids_um,
                    s.lipemia,
                    s.bubble_factor,
                    s.background_gain,
                    s.mba_gain,
                    s.laser_gain,
                    s.fouling,
                    s.sodium,
                ]
                .iter(),
            )
            .all(|v| v.is_finite() && *v >= 0.0)
    {
        return Err("invalid TRD state");
    }
    let df = dilution(s.volume, rev);
    let c: [f64; 22] = core::array::from_fn(|a| s.isf[a] * ANALYTES[a].molar_conversion / df);
    for (a, value) in out.zone1.iter_mut().enumerate() {
        let conc = c[a]
            + if a == 3 {
                s.hemolysis / 100.0 * 760e-6 / df
            } else {
                0.0
            };
        *value = (conc * [4200.0, 5800.0, 3900.0, 1.45e6][a] + [0.08, 0.06, 0.04, 0.05][a])
            * (1.0 + 0.018 * (s.temperature - 37.0));
    }
    let amounts = [
        s.hsa / df * rev.mwco(),
        c[4],
        c[5],
        s.bilirubin * 0.38 / df,
        s.carotene * 0.50 / df,
        s.riboflavin * 0.85 / df,
        s.curcuminoids_um * 1e-6 / df,
    ];
    for (i, value) in out.absorbance.iter_mut().enumerate() {
        let w = WAVELENGTHS_NM[i];
        let clean: f64 = amounts
            .iter()
            .enumerate()
            .map(|(g, c)| c * extinction(g, w))
            .sum();
        let hb = s.hemolysis / 100.0 * 2.326e-3 / df
            * rev.mwco()
            * (s.spo2 * HB_EXTINCTION[i][0] + (1.0 - s.spo2) * HB_EXTINCTION[i][1]);
        let water = (rev.buffer() + 0.92 * s.volume) / (rev.buffer() + s.volume)
            * (1.0 + 0.0045 * (s.temperature - 37.0))
            * s.bubble_factor
            * extinction(7, w);
        *value = clean + hb + water + s.lipemia * 0.028 * libm::pow(w / 500.0, -1.2);
    }
    for (spot, spectrum) in out.sers.iter_mut().enumerate() {
        for (b, value) in spectrum.iter_mut().enumerate() {
            let x = wavenumber(b);
            let response = throughput(x);
            let bg = s.background_gain
                * 0.22
                * libm::exp(-libm::pow((x - 520.0) / 680.0, 2.0))
                * response;
            let signal = if spot < 15 {
                let sp = SPOTS[spot];
                let rep = reporter_amplitude(sp, c[sp.analyte])
                    * if sp.reporter == 0 { s.mba_gain } else { 1.0 };
                rep * lorentz(x, sp.shift, 13.5)
                    + 0.42 * lorentz(x, sp.reference, 12.0)
                    + if sp.reporter == 1 {
                        0.28 * rep * lorentz(x, 716.0, 11.0)
                    } else {
                        0.0
                    }
            } else if spot == 15 {
                0.0
            } else if spot == 16 {
                s.fouling * if rev == Revision::A { 1.8 } else { 1.0 } * lorentz(x, 1003.0, 12.0)
            } else {
                let na = s.sodium / df;
                let theta = na / (na + 0.014);
                let rel = ((1.0 - theta) * ef(0.5) + theta * ef(2.0)) / ef(0.5);
                1.30 * rel * lorentz(x, 1002.0, 12.5) + 0.42 * lorentz(x, 630.0, 12.0)
            };
            *value = bg + s.laser_gain * signal * response;
        }
    }
    finish_optics(s, rev, out);
    if out
        .zone1
        .iter()
        .chain(out.absorbance.iter())
        .chain(out.fluorescence.iter())
        .chain(out.sers.iter().flatten())
        .any(|v| !v.is_finite())
    {
        return Err("non-finite TRD output");
    }
    Ok(())
}
pub fn local_peak(s: &[f64; 256], target: f64) -> f64 {
    let i = (0..256)
        .min_by(|a, b| {
            (wavenumber(*a) - target)
                .abs()
                .partial_cmp(&(wavenumber(*b) - target).abs())
                .unwrap()
        })
        .unwrap();
    s[i.saturating_sub(2)..(i + 3).min(256)]
        .iter()
        .copied()
        .fold(f64::NEG_INFINITY, f64::max)
}
pub fn features(out: &Output) -> [f64; 34] {
    let mut f = [0.0; 34];
    for (i, sp) in SPOTS.iter().enumerate() {
        let net = core::array::from_fn(|b| (out.sers[i][b] - out.sers[15][b]).max(0.0));
        f[2 * i] = local_peak(&net, sp.shift);
        f[2 * i + 1] = f[2 * i] / local_peak(&net, sp.reference).max(0.05);
    }
    f[30] = out.sers[15][35..85].iter().sum::<f64>() / 50.0;
    let igg = core::array::from_fn(|b| (out.sers[16][b] - out.sers[15][b]).max(0.0));
    f[31] = local_peak(&igg, 1003.0);
    let na = core::array::from_fn(|b| (out.sers[17][b] - out.sers[15][b]).max(0.0));
    f[32] = local_peak(&na, 1002.0);
    f[33] = f[32] / local_peak(&na, 630.0).max(0.05);
    f
}
