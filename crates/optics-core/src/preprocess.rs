//! Deterministic inverse of identifiable canonical signals. No alloc or std.
use crate::*;
const P: usize = 11;
pub const MODE_B_MIN_SIGNAL: f64 = 1e-6;
pub const MODE_B_MAX_SIGNAL: f64 = 0.965;
pub const WARNING_MODE_B_SATURATED: u32 = 1 << 3;
pub const WARNING_HEMOLYSIS_BELOW_LOD: u32 = 1 << 4;
pub const WARNING_MODE_B_BELOW_FLOOR: u32 = 1 << 5;
/// Physical six-band Hb-total uncertainty, assuming independent equal-variance ADC absorbance.
pub fn hemoglobin_detection_limit_molar(sigma_au: f64) -> f64 {
    let (mut aa, mut ab, mut bb) = (0.0, 0.0, 0.0);
    for i in [5, 6, 7, 11, 12, 13] {
        let [a, b] = HB_EXTINCTION[i];
        aa += a * a;
        ab += a * b;
        bb += b * b;
    }
    2.5 * sigma_au * libm::sqrt((aa + bb - 2.0 * ab) / (aa * bb - ab * ab))
}
fn mode_b_concentration(ec50: f64, signal: f64, noise_sigma: f64) -> (f64, u32) {
    let (y, warning) = if noise_sigma > 0.0 {
        (
            signal.clamp(MODE_B_MIN_SIGNAL, MODE_B_MAX_SIGNAL),
            if signal > MODE_B_MAX_SIGNAL {
                WARNING_MODE_B_SATURATED
            } else if signal < MODE_B_MIN_SIGNAL {
                WARNING_MODE_B_BELOW_FLOOR
            } else {
                0
            },
        )
    } else {
        (signal, 0)
    };
    (ec50 * libm::pow(y / (1.0 - y), 1.0 / 1.05), warning)
}
#[repr(C)]
#[derive(Clone)]
pub struct Measurements {
    pub zone1: [f64; 4],
    pub absorbance: [f64; 25],
    pub fluorescence: [f64; 3],
    pub sers: [[f64; 256]; 18],
}
impl From<&Output> for Measurements {
    fn from(o: &Output) -> Self {
        Self {
            zone1: o.zone1,
            absorbance: o.absorbance,
            fluorescence: o.fluorescence,
            sers: o.sers,
        }
    }
}
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Telemetry {
    pub temperature_c: f64,
    /// Independently calibrated raw sodium molarity. Nominal assumption: 0.140.
    pub sodium_molar: f64,
    /// Independent per-sample/lot 4-MBA gain; cannot be inferred separately from occupancy.
    pub mba_gain: f64,
    /// Single-bin spike residual threshold relative to the five-point median.
    pub spike_threshold: f64,
    /// Independent per-channel absorbance noise sigma in AU (default 0.0015).
    /// Zero declares noiseless diagnostic input and disables noise regularization.
    pub detector_noise_sigma_au: f64,
}
impl Telemetry {
    /// Diagnostic inverse without noise floor/cap bias; never use for noisy acquisition.
    pub fn noiseless() -> Self {
        Self {
            detector_noise_sigma_au: 0.0,
            ..Self::default()
        }
    }
}
impl Default for Telemetry {
    fn default() -> Self {
        Self {
            temperature_c: 37.0,
            sodium_molar: 0.140,
            mba_gain: 1.0,
            spike_threshold: 0.08,
            detector_noise_sigma_au: 0.0015,
        }
    }
}
#[repr(C)]
#[derive(Clone, Debug)]
pub struct Inversion {
    pub isf: [f64; 22],
    pub plasma: [f64; 22],
    /// Bit a indicates an identifiable finite concentration; TAC bit 6 is always clear.
    pub valid_mask: u32,
    pub qc_mask: u32,
    pub warning_mask: u32,
    pub dilution: f64,
    pub volume_ul: f64,
    pub hemolysis_percent: f64,
    pub homa_ir: f64,
    pub kyn_trp_x100: f64,
    pub curc_dil_molar: f64,
    pub lipemia: f64,
    pub optical_residual_rms: f64,
    pub corrected_fluorescence: [f64; 3],
    pub fouling_amplitude: f64,
}
impl Default for Inversion {
    fn default() -> Self {
        Self {
            isf: [0.0; 22],
            plasma: [0.0; 22],
            valid_mask: 0,
            qc_mask: 0,
            warning_mask: 1,
            dilution: 0.0,
            volume_ul: 0.0,
            hemolysis_percent: 0.0,
            homa_ir: 0.0,
            kyn_trp_x100: 0.0,
            curc_dil_molar: 0.0,
            lipemia: 0.0,
            optical_residual_rms: 0.0,
            corrected_fluorescence: [0.0; 3],
            fouling_amplitude: 0.0,
        }
    }
}
/// Persistent caller-owned calibration cache. 77,416 bytes on the verified host; place in static/arena storage.
pub struct Preprocessor {
    design: [[f64; P]; 25],
    norm: [f64; P],
    gram: [[f64; P]; P],
    rep: [[f64; 256]; 18],
    reference: [[f64; 256]; 18],
    stats: [[f64; 3]; 18],
}
fn median5(s: &[f64; 256], i: usize) -> f64 {
    if !(2..=253).contains(&i) {
        return s[i];
    }
    let mut a = [s[i - 2], s[i - 1], s[i], s[i + 1], s[i + 2]];
    for j in 1..5 {
        let mut k = j;
        while k > 0 && a[k] < a[k - 1] {
            a.swap(k, k - 1);
            k -= 1;
        }
    }
    a[2]
}
fn clean(s: &[f64; 256], i: usize, threshold: f64) -> f64 {
    let m = median5(s, i);
    // Do not median-smooth real Lorentzian peaks; replace isolated positive outliers only.
    if (2..=253).contains(&i)
        && s[i] - m > threshold
        && s[i] > s[i - 1] + threshold
        && s[i] > s[i + 1] + threshold
        // The narrowest source Lorentzian (HWHM 11) has at most ~1.25
        // center/neighbor contrast on this grid. Preserve real high peaks.
        && s[i] > 1.3 * s[i - 1].max(s[i + 1])
    {
        m
    } else {
        s[i]
    }
}
impl Default for Preprocessor {
    fn default() -> Self {
        Self::new()
    }
}
impl Preprocessor {
    pub fn new() -> Self {
        let mut v = Self {
            design: [[0.0; P]; 25],
            norm: [0.0; P],
            gram: [[0.0; P]; P],
            rep: [[0.0; 256]; 18],
            reference: [[0.0; 256]; 18],
            stats: [[0.0; 3]; 18],
        };
        for (i, row) in v.design.iter_mut().enumerate() {
            let w = WAVELENGTHS_NM[i];
            for (g, x) in row[..7].iter_mut().enumerate() {
                *x = extinction(g, w);
            }
            row[7] = HB_EXTINCTION[i][0];
            row[8] = HB_EXTINCTION[i][1];
            row[9] = 0.028 * libm::pow(w / 500.0, -1.2);
            row[10] = extinction(7, w);
        }
        for a in 0..P {
            v.norm[a] = libm::sqrt(v.design.iter().map(|r| r[a] * r[a]).sum());
            for row in &mut v.design {
                row[a] /= v.norm[a];
            }
        }
        for a in 0..P {
            for b in 0..P {
                v.gram[a][b] = v.design.iter().map(|r| r[a] * r[b]).sum();
            }
        }
        for s in 0..18 {
            for b in 0..256 {
                let x = wavenumber(b);
                let (shift, gamma, reference) = if s < 15 {
                    (SPOTS[s].shift, 13.5, SPOTS[s].reference)
                } else if s == 16 {
                    (1003.0, 12.0, 630.0)
                } else {
                    (1002.0, 12.5, 630.0)
                };
                v.rep[s][b] = lorentz(x, shift, gamma)
                    + if s < 15 && SPOTS[s].reporter == 1 {
                        0.28 * lorentz(x, 716.0, 11.0)
                    } else {
                        0.0
                    };
                v.reference[s][b] = lorentz(x, reference, 12.0);
                v.stats[s][0] += v.rep[s][b] * v.rep[s][b];
                v.stats[s][1] += v.rep[s][b] * v.reference[s][b];
                v.stats[s][2] += v.reference[s][b] * v.reference[s][b];
            }
        }
        v
    }
    fn amplitudes(&self, m: &Measurements, s: usize, t: &Telemetry) -> Option<(f64, f64)> {
        let (mut ay, mut by) = (0.0, 0.0);
        for b in 0..256 {
            let net = (clean(&m.sers[s], b, t.spike_threshold)
                - clean(&m.sers[15], b, t.spike_threshold))
                / throughput(wavenumber(b));
            ay += self.rep[s][b] * net;
            by += self.reference[s][b] * net;
        }
        let [aa, ab, bb] = self.stats[s];
        let det = aa * bb - ab * ab;
        let a = (bb * ay - ab * by) / det;
        let b = (aa * by - ab * ay) / det;
        if b <= 1e-8 || !a.is_finite() {
            None
        } else {
            Some((a, b))
        }
    }
    pub fn process(
        &self,
        m: &Measurements,
        t: Telemetry,
        rev: Revision,
    ) -> Result<Inversion, &'static str> {
        if !m
            .zone1
            .iter()
            .chain(m.absorbance.iter())
            .chain(m.fluorescence.iter())
            .chain(m.sers.iter().flatten())
            .all(|v| v.is_finite())
            || !t.temperature_c.is_finite()
            || 1.0 + 0.018 * (t.temperature_c - 37.0) <= 0.0
            || !t.sodium_molar.is_finite()
            || t.sodium_molar <= 0.0
            || !t.mba_gain.is_finite()
            || t.mba_gain <= 0.0
            || !t.detector_noise_sigma_au.is_finite()
            || t.detector_noise_sigma_au < 0.0
            || !t.spike_threshold.is_finite()
            || t.spike_threshold <= 0.0
        {
            return Err("invalid measurements or telemetry");
        }
        let mut out = Inversion::default();
        let (a, b) = self
            .amplitudes(m, 17, &t)
            .ok_or("missing sodium reference")?;
        let rel = a / b * 0.42 / 1.30;
        let theta = (1.0 - rel) / (1.0 - ef(2.0) / ef(0.5));
        if !(0.0..1.0).contains(&theta) || theta == 0.0 {
            return Err("sodium occupancy out of range");
        }
        let na = 0.014 * theta / (1.0 - theta);
        let df = t.sodium_molar / na;
        if !df.is_finite() || df <= 1.0 {
            return Err("invalid dilution");
        }
        out.dilution = df;
        out.volume_ul = rev.buffer() / (df - 1.0);
        let (coeff, residual) = self.nnls(&m.absorbance);
        out.optical_residual_rms = residual;
        out.curc_dil_molar = coeff[6];
        out.lipemia = coeff[9];
        // Remove fitted non-Hb chromophores, scatter, water before six-band OMLC fit.
        let corrected = core::array::from_fn(|i| {
            m.absorbance[i]
                - (0..P)
                    .filter(|a| *a != 7 && *a != 8)
                    .map(|a| self.design[i][a] * self.norm[a] * coeff[a])
                    .sum::<f64>()
        });
        // Threshold filtrate Hb before amplifying it to pre-filter blood contamination.
        let mut hb_molar = estimate_hemolysis(&corrected, 0.0, 1.0) * 2.326e-3 / 100.0;
        if rev == Revision::B
            && hb_molar < hemoglobin_detection_limit_molar(t.detector_noise_sigma_au)
        {
            hb_molar = 0.0;
            out.warning_mask |= WARNING_HEMOLYSIS_BELOW_LOD;
        }
        out.hemolysis_percent = hb_molar * df / 2.326e-3 * 100.0 / rev.mwco();
        if m.absorbance[24] >= 0.145 {
            out.qc_mask |= 1;
        }
        if out.hemolysis_percent < 1.0 {
            out.qc_mask |= 2;
        }
        if out.volume_ul >= 1.5 {
            out.qc_mask |= 4;
        }
        for i in 0..4 {
            let mut c = (m.zone1[i] / (1.0 + 0.018 * (t.temperature_c - 37.0))
                - [0.08, 0.06, 0.04, 0.05][i])
                / [4200.0, 5800.0, 3900.0, 1.45e6][i];
            if i == 3 {
                c -= out.hemolysis_percent / 100.0 * 760e-6 / df;
            }
            out.isf[i] = c.max(0.0) * df / ANALYTES[i].molar_conversion;
            out.valid_mask |= 1 << i;
        }
        out.isf[4] = coeff[1] * df / ANALYTES[4].molar_conversion;
        out.valid_mask |= 1 << 4;
        for (k, i) in [1, 3, 4].into_iter().enumerate() {
            out.corrected_fluorescence[k] =
                m.fluorescence[k] * libm::pow(10.0, 0.5 * m.absorbance[i]);
        }
        let trp = (out.corrected_fluorescence[0] / 4.2
            - coeff[0] * 35700.0 * 0.15 / (1.0 + 1.8e5 * coeff[6]))
            / (5500.0 * 0.13);
        out.isf[5] = trp.max(0.0) * df / ANALYTES[5].molar_conversion;
        out.valid_mask |= 1 << 5;
        for (s, sp) in SPOTS.iter().enumerate() {
            if let Some((a, b)) = self.amplitudes(m, s, &t) {
                let amp = a / b * 0.42 / if sp.reporter == 0 { t.mba_gain } else { 1.0 };
                let c = if sp.mode == 2 {
                    let y = (amp - 0.04) / 1.25;
                    if t.detector_noise_sigma_au == 0.0 && !(0.0..1.0).contains(&y) {
                        out.warning_mask |= 2;
                        continue;
                    }
                    let (c, warning) = mode_b_concentration(sp.ec50, y, t.detector_noise_sigma_au);
                    out.warning_mask |= warning;
                    c
                } else {
                    if amp > reporter_amplitude(*sp, 0.0) || amp < reporter_amplitude(*sp, 1.0) {
                        out.warning_mask |= 2;
                        continue;
                    }
                    let (mut lo, mut hi) = (0.0, 1.0);
                    for _ in 0..80 {
                        let mid = (lo + hi) * 0.5;
                        if reporter_amplitude(*sp, mid) > amp {
                            lo = mid
                        } else {
                            hi = mid
                        }
                    }
                    (lo + hi) * 0.5
                };
                out.isf[sp.analyte] = c * df / ANALYTES[sp.analyte].molar_conversion;
                out.valid_mask |= 1 << sp.analyte;
            } else {
                out.warning_mask |= 2;
            }
        }
        // Control-only source fouling is diagnostic, never blindly subtracted from active spots.
        let mut fouling = 0.0;
        let mut norm = 0.0;
        for (b, &p) in self.rep[16].iter().enumerate() {
            fouling += p
                * (clean(&m.sers[16], b, t.spike_threshold)
                    - clean(&m.sers[15], b, t.spike_threshold))
                / throughput(wavenumber(b));
            norm += p * p;
        }
        out.fouling_amplitude = fouling / norm;
        for i in 0..22 {
            out.plasma[i] = out.isf[i] / ANALYTES[i].partition;
        }
        out.homa_ir = out.plasma[0] * out.plasma[7] / 22.5;
        if out.plasma[5] > 0.0 {
            out.kyn_trp_x100 = out.plasma[20] / out.plasma[5] * 100.0;
        }
        if out.qc_mask != 7 {
            out.warning_mask |= 4;
        }
        if !out
            .isf
            .iter()
            .chain(out.plasma.iter())
            .chain(out.corrected_fluorescence.iter())
            .chain(
                [
                    out.homa_ir,
                    out.kyn_trp_x100,
                    out.hemolysis_percent,
                    out.volume_ul,
                ]
                .iter(),
            )
            .all(|v| v.is_finite())
        {
            return Err("non-finite inverse output");
        }
        Ok(out)
    }
    fn nnls(&self, y: &[f64; 25]) -> ([f64; P], f64) {
        let rhs: [f64; P] =
            core::array::from_fn(|a| self.design.iter().zip(y).map(|(r, y)| r[a] * y).sum());
        let mut x = [0.0; P];
        let mut active = [false; P];
        for _ in 0..P * 4 {
            let grad: [f64; P] = core::array::from_fn(|a| {
                rhs[a] - (0..P).map(|b| self.gram[a][b] * x[b]).sum::<f64>()
            });
            let mut best = None;
            let mut max = 1e-13;
            for a in 0..P {
                if !active[a] && grad[a] > max {
                    best = Some(a);
                    max = grad[a];
                }
            }
            let Some(a) = best else { break };
            active[a] = true;
            for _ in 0..P * 2 {
                let mut mat = self.gram;
                let mut z = rhs;
                for a in 0..P {
                    if !active[a] {
                        for b in 0..P {
                            mat[a][b] = 0.0;
                            mat[b][a] = 0.0;
                        }
                        mat[a][a] = 1.0;
                        z[a] = 0.0;
                    }
                }
                if !solve(&mut mat, &mut z) {
                    active[a] = false;
                    break;
                }
                if (0..P).all(|a| !active[a] || z[a] > 0.0) {
                    x = z;
                    break;
                }
                let mut alpha = 1.0f64;
                for a in 0..P {
                    if active[a] && z[a] <= 0.0 {
                        alpha = alpha.min(x[a] / (x[a] - z[a]));
                    }
                }
                for a in 0..P {
                    x[a] += alpha * (z[a] - x[a]);
                    if active[a] && x[a] <= 1e-14 {
                        x[a] = 0.0;
                        active[a] = false;
                    }
                }
            }
        }
        let residual = libm::sqrt(
            self.design
                .iter()
                .zip(y)
                .map(|(r, y)| {
                    let d = (0..P).map(|a| r[a] * x[a]).sum::<f64>() - y;
                    d * d
                })
                .sum::<f64>()
                / 25.0,
        );
        (core::array::from_fn(|a| x[a] / self.norm[a]), residual)
    }
}
fn solve(a: &mut [[f64; P]; P], b: &mut [f64; P]) -> bool {
    for k in 0..P {
        let mut pivot = k;
        for i in k + 1..P {
            if a[i][k].abs() > a[pivot][k].abs() {
                pivot = i;
            }
        }
        if a[pivot][k].abs() < 1e-14 {
            return false;
        }
        a.swap(k, pivot);
        b.swap(k, pivot);
        let scale = a[k][k];
        for v in &mut a[k][k..] {
            *v /= scale;
        }
        b[k] /= scale;
        for i in 0..P {
            if i != k {
                let f = a[i][k];
                for j in k..P {
                    a[i][j] -= f * a[k][j];
                }
                b[i] -= f * b[k];
            }
        }
    }
    true
}

#[cfg(test)]
mod stability_tests {
    use super::*;
    #[test]
    fn hill_floor_cap_and_monotonicity() {
        let ec = 4e-11;
        let (upper, flag) = mode_b_concentration(ec, 1.01, 0.0015);
        assert_eq!(flag, WARNING_MODE_B_SATURATED);
        assert_eq!(upper, mode_b_concentration(ec, 0.965, 0.0015).0);
        assert_eq!(mode_b_concentration(ec, 0.965, 0.0015).1, 0);
        assert_eq!(
            mode_b_concentration(ec, -0.1, 0.0015).1,
            WARNING_MODE_B_BELOW_FLOOR
        );
        assert_eq!(
            mode_b_concentration(ec, 0.0, 0.0015).0,
            mode_b_concentration(ec, 1e-6, 0.0015).0
        );
        for y in [0.1, 0.5, 0.9] {
            assert!(mode_b_concentration(ec, y, 0.0015).0 < upper);
        }
        let y = 0.999;
        let c = mode_b_concentration(ec, y, 0.0).0;
        let reconstructed = 1.0 / (1.0 + libm::pow(ec / c, 1.05));
        assert!((reconstructed - y).abs() < 1e-12);
    }
    #[test]
    fn hb_detection_uncertainty_matches_linear_estimator() {
        let sigma = 0.0015;
        let mut squared = 0.0;
        for i in [5, 6, 7, 11, 12, 13] {
            let mut abs = [0.0; 25];
            abs[i] = 1.0;
            // Recover signed linear response without the estimator's nonnegative clipping.
            let positive = estimate_hemolysis(&abs, 0.0, 1.0) * 2.326e-3 / 100.0;
            abs[i] = -1.0;
            let negative = estimate_hemolysis(&abs, 0.0, 1.0) * 2.326e-3 / 100.0;
            let weight = positive - negative;
            squared += weight * weight;
        }
        assert!(
            (hemoglobin_detection_limit_molar(sigma) - 2.5 * sigma * libm::sqrt(squared)).abs()
                < 1e-20
        );
        assert_eq!(hemoglobin_detection_limit_molar(0.0), 0.0);
    }
}
