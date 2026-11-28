//! IMT-007 requested 16-spot equilibrium model. See README for TRD differences.
pub const N_ANALYTES: usize = 22;
pub const N_STAGE1_CH: usize = 25;
pub const N_FLUOR_CH: usize = 3;
pub const N_SERS_SPOTS: usize = 16;
pub const N_SERS_BINS: usize = 256;
#[derive(Clone, Copy, Debug, PartialEq)]
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct Molar(pub f64);
#[derive(Clone, Copy, Debug, PartialEq)]
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct Microliters(pub f64);
#[derive(Clone, Copy, Debug, PartialEq)]
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct Centimeters(pub f64);
#[derive(Clone, Copy, Debug, PartialEq)]
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct Wavenumber(pub f64);
#[derive(Clone, Copy, Debug)]
pub struct Analyte {
    pub name: &'static str,
    pub unit: &'static str,
    pub molar_conversion: f64,
    pub partition: f64,
    pub healthy_plasma: [f64; 2],
}
#[derive(Clone, Copy, Debug)]
pub struct Binding {
    pub analyte: usize,
    pub kd: Molar,
    pub shift: Wavenumber,
}
include!(concat!(env!("OUT_DIR"), "/curated.rs"));
#[derive(Clone, Copy, Debug)]
pub struct Sample {
    pub concentrations: [Molar; N_ANALYTES],
    pub volume: Microliters,
    /// Percent whole blood, not a fraction.
    pub hemolysis_percent: f64,
    pub oxygenated_fraction: f64,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct Calibration {
    pub epsilon: [[f64; N_ANALYTES]; N_STAGE1_CH],
    /// Explicit excitation/emission vectors avoid unsupported off-grid interpolation.
    pub fluor_epsilon: [[[f64; N_ANALYTES]; 2]; N_FLUOR_CH],
    pub fluor_hb: [[[f64; 2]; 2]; N_FLUOR_CH],
    pub fluor_background_absorbance: [[f64; 2]; N_FLUOR_CH],
    pub fluor_gain: [f64; N_FLUOR_CH],
    /// Registry total NAD must not silently become NADH.
    pub fluor_species_fraction: [f64; N_FLUOR_CH],
    pub water_absorbance: [f64; N_STAGE1_CH],
    pub water_isf_fraction: f64,
    pub scatter_absorbance: [f64; N_STAGE1_CH],
    pub lamp: [f64; N_STAGE1_CH],
    pub dark: [f64; N_STAGE1_CH],
    pub halfwidth: [f64; N_SERS_SPOTS],
    pub amplitude: [f64; N_SERS_SPOTS],
    pub reference_amplitude: f64,
    pub reference_halfwidth: f64,
    pub blank_amplitude: f64,
    pub blank_shift: Wavenumber,
    pub sodium_gain_per_ul: f64,
    pub background: [[f64; 3]; N_SERS_SPOTS],
    pub ccd_dark: f64,
}
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Error {
    InvalidSample,
    InvalidCalibration,
    NonFiniteOutput,
}
fn nonnegative(x: f64) -> bool {
    x.is_finite() && x >= 0.0
}
impl Sample {
    pub fn validate(&self) -> Result<(), Error> {
        if !(0.5..=5.0).contains(&self.volume.0)
            || !(0.0..=2.5).contains(&self.hemolysis_percent)
            || !(0.0..=1.0).contains(&self.oxygenated_fraction)
            || !self.concentrations.iter().all(|c| nonnegative(c.0))
        {
            return Err(Error::InvalidSample);
        }
        Ok(())
    }
}
impl Calibration {
    pub fn validate(&self) -> Result<(), Error> {
        let values = self
            .epsilon
            .iter()
            .flatten()
            .chain(self.fluor_epsilon.iter().flatten().flatten())
            .chain(self.fluor_hb.iter().flatten().flatten())
            .chain(self.fluor_background_absorbance.iter().flatten())
            .chain(self.fluor_gain.iter())
            .chain(self.fluor_species_fraction.iter())
            .chain(self.water_absorbance.iter())
            .chain(self.scatter_absorbance.iter())
            .chain(self.lamp.iter())
            .chain(self.dark.iter())
            .chain(self.amplitude.iter());
        if !values.copied().all(nonnegative)
            || self.lamp.iter().zip(self.dark).any(|(l, d)| *l < d)
            || self.halfwidth.iter().any(|g| !g.is_finite() || *g <= 0.0)
            || !self.background.iter().flatten().all(|v| v.is_finite())
            || ![
                self.reference_amplitude,
                self.blank_amplitude,
                self.sodium_gain_per_ul,
                self.ccd_dark,
            ]
            .into_iter()
            .all(nonnegative)
            || !self.reference_halfwidth.is_finite()
            || self.reference_halfwidth <= 0.0
            || !(400.0..=1800.0).contains(&self.blank_shift.0)
            || !(0.0..=1.0).contains(&self.water_isf_fraction)
            || self.fluor_species_fraction.iter().any(|v| *v > 1.0)
        {
            return Err(Error::InvalidCalibration);
        }
        for p in &self.background {
            for b in 0..256 {
                let x = wavenumber(b);
                if p[0] + p[1] * x + p[2] * x * x < 0.0 {
                    return Err(Error::InvalidCalibration);
                }
            }
        }
        Ok(())
    }
}
pub fn dilution(volume: Microliters) -> f64 {
    (volume.0 + 18.0) / volume.0
}
pub fn beer_lambert(epsilon: &[f64; 22], concentration: &[Molar; 22], path: Centimeters) -> f64 {
    epsilon
        .iter()
        .zip(concentration)
        .map(|(e, c)| e * c.0 * path.0)
        .sum()
}
pub fn occupancy(c: Molar, kd: Molar) -> f64 {
    if c.0 == 0.0 {
        0.0
    } else {
        1.0 / (1.0 + kd.0 / c.0)
    }
}
pub fn inner_filter(brightness: f64, excitation: f64, emission: f64) -> f64 {
    brightness * libm::pow(10.0, -0.5 * (excitation + emission))
}
pub fn lorentzian(x: f64, center: f64, gamma: f64) -> f64 {
    1.0 / (1.0 + ((x - center) / gamma) * ((x - center) / gamma))
}
pub fn wavenumber(bin: usize) -> f64 {
    400.0 + 1400.0 * bin as f64 / 255.0
}
pub fn hemoglobin_absorbance(e: [f64; 2], sample: &Sample) -> f64 {
    let c = 150.0 / 64500.0 * sample.hemolysis_percent / 100.0 / dilution(sample.volume);
    c * (e[0] * sample.oxygenated_fraction + e[1] * (1.0 - sample.oxygenated_fraction))
}
#[derive(Clone, Debug, PartialEq)]
pub struct Spectrum {
    pub absorbance: [f64; 25],
    pub transmission: [f64; 25],
    pub fluorescence: [f64; 3],
    pub sers: [[f64; 256]; 16],
}
impl Default for Spectrum {
    fn default() -> Self {
        Self {
            absorbance: [0.0; 25],
            transmission: [0.0; 25],
            fluorescence: [0.0; 3],
            sers: [[0.0; 256]; 16],
        }
    }
}
/// Caller-owned output; no heap allocation in physics.
pub fn forward_into(sample: &Sample, cal: &Calibration, out: &mut Spectrum) -> Result<(), Error> {
    sample.validate()?;
    cal.validate()?;
    let df = dilution(sample.volume);
    let c = sample.concentrations.map(|x| Molar(x.0 / df));
    for i in 0..25 {
        let water_fraction =
            (18.0 + sample.volume.0 * cal.water_isf_fraction) / (18.0 + sample.volume.0);
        let a = beer_lambert(&cal.epsilon[i], &c, Centimeters(1.0))
            + hemoglobin_absorbance(HB_EXTINCTION[i], sample)
            + cal.water_absorbance[i] * water_fraction
            + cal.scatter_absorbance[i];
        out.absorbance[i] = a;
        out.transmission[i] = cal.dark[i] + (cal.lamp[i] - cal.dark[i]) * libm::pow(10.0, -a);
    }
    for (k, a) in [5, 21, 20].into_iter().enumerate() {
        let abs = core::array::from_fn::<_, 2, _>(|j| {
            beer_lambert(&cal.fluor_epsilon[k][j], &c, Centimeters(1.0))
                + hemoglobin_absorbance(cal.fluor_hb[k][j], sample)
                + cal.fluor_background_absorbance[k][j]
        });
        out.fluorescence[k] = inner_filter(
            cal.fluor_gain[k] * c[a].0 * cal.fluor_species_fraction[k],
            abs[0],
            abs[1],
        );
    }
    for s in 0..16 {
        let (center, amplitude) = if s < 14 {
            let t = ACTIVE_SPOTS[s];
            (t.shift.0, cal.amplitude[s] * occupancy(c[t.analyte], t.kd))
        } else if s == 14 {
            (cal.blank_shift.0, cal.blank_amplitude)
        } else {
            (1002.0, cal.sodium_gain_per_ul * sample.volume.0)
        };
        for (b, value) in out.sers[s].iter_mut().enumerate() {
            let x = wavenumber(b);
            let p = cal.background[s];
            *value = cal.ccd_dark
                + p[0]
                + p[1] * x
                + p[2] * x * x
                + cal.reference_amplitude * lorentzian(x, 718.0, cal.reference_halfwidth)
                + amplitude * lorentzian(x, center, cal.halfwidth[s]);
        }
    }
    if out
        .absorbance
        .iter()
        .chain(out.transmission.iter())
        .chain(out.fluorescence.iter())
        .chain(out.sers.iter().flatten())
        .any(|x| !x.is_finite())
    {
        return Err(Error::NonFiniteOutput);
    }
    Ok(())
}
