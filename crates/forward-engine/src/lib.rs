//! Deterministic stream-per-record simulation, calibration loading and cohort sources.
#![forbid(unsafe_code)]
use optics_core::legacy::*;
use rand::{Rng, SeedableRng};
use rand_chacha::ChaCha8Rng;
use rand_distr::{Distribution, Poisson, StandardNormal};
use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use std::{error::Error, path::Path};
pub type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Noise {
    /// Multiplier on centered Poisson shot noise and Gaussian read noise.
    pub scale: f64,
    pub read_sigma: f64,
    pub fluor_sigma: f64,
    /// Probability per spot per spectrum of one single-bin event.
    pub cosmic_probability: f64,
    pub cosmic_amplitude: f64,
    pub adc_max: f64,
}
impl Default for Noise {
    fn default() -> Self {
        Self {
            scale: 1.0,
            read_sigma: 2.0,
            fluor_sigma: 1.0,
            cosmic_probability: 0.001,
            cosmic_amplitude: 10000.0,
            adc_max: 65535.0,
        }
    }
}
impl Noise {
    pub fn validate(self) -> Result<()> {
        if ![
            self.scale,
            self.read_sigma,
            self.fluor_sigma,
            self.cosmic_amplitude,
            self.adc_max,
        ]
        .into_iter()
        .all(|v| v.is_finite() && v >= 0.0)
            || !(0.0..=1.0).contains(&self.cosmic_probability)
            || self.adc_max == 0.0
        {
            return Err("invalid noise configuration".into());
        }
        Ok(())
    }
}
#[derive(Clone, Debug)]
pub struct Record {
    pub source_id: String,
    pub pair_id: String,
    pub cohort: String,
    pub timepoint: String,
    pub sample: Sample,
}
#[derive(Debug)]
pub struct Simulated {
    pub index: usize,
    pub input: Record,
    pub spectrum: Spectrum,
}

pub fn load_calibration(path: &Path) -> Result<Calibration> {
    let cal: Calibration = serde_json::from_reader(std::fs::File::open(path)?)?;
    cal.validate().map_err(|e| format!("calibration: {e:?}"))?;
    for (i, row) in KNOWN_ANALYTE_EPSILON.iter().enumerate() {
        for (a, value) in row.iter().enumerate() {
            if let Some(value) = value {
                if cal.epsilon[i][a] != *value {
                    return Err(format!(
                        "calibration conflicts with curated epsilon at channel {i}, analyte {a}"
                    )
                    .into());
                }
            }
        }
    }
    Ok(cal)
}
/// Deliberately artificial verification fixture, never a calibrated spectral library.
pub fn fixture_calibration() -> Calibration {
    Calibration {
        epsilon: core::array::from_fn(|i| {
            core::array::from_fn(|a| if a == i % 22 { 100.0 } else { 0.0 })
        }),
        fluor_epsilon: [[[100.0; 22]; 2]; 3],
        fluor_hb: [[[0.0; 2]; 2]; 3],
        fluor_background_absorbance: [[0.0; 2]; 3],
        fluor_gain: [1e8; 3],
        fluor_species_fraction: [1.0; 3],
        water_absorbance: [0.0; 25],
        water_isf_fraction: 1.0,
        scatter_absorbance: [0.0; 25],
        lamp: [50000.0; 25],
        dark: [100.0; 25],
        halfwidth: [8.0; 16],
        amplitude: [10000.0; 16],
        reference_amplitude: 1000.0,
        reference_halfwidth: 5.0,
        blank_amplitude: 100.0,
        blank_shift: Wavenumber(1200.0),
        sodium_gain_per_ul: 1000.0,
        background: [[10.0, 0.001, 0.0]; 16],
        ccd_dark: 100.0,
    }
}
/// Existing source concentrations are already ISF: convert units only, never partition twice.
pub fn load_manifest(path: &Path, cohorts: &[String]) -> Result<Vec<Record>> {
    let mut reader = csv::Reader::from_path(path)?;
    let headers = reader.headers()?.clone();
    let col = |name: &str| {
        headers
            .iter()
            .position(|h| h == name)
            .ok_or_else(|| format!("missing manifest column {name}"))
    };
    let id = col("sample_id")?;
    let pair = col("pair_id")?;
    let cohort = col("phenotype")?;
    let time = col("timepoint")?;
    let vol = col("true_isf_vol_ul")?;
    let hemo = col("true_hemolysis_pct")?;
    let oxygen = col("blood_spo2")?;
    let indices: Vec<usize> = ANALYTES
        .iter()
        .map(|a| col(&format!("isf_{}", a.name)))
        .collect::<std::result::Result<_, _>>()?;
    let mut result = Vec::new();
    for row in reader.records() {
        let r = row?;
        if !cohorts.is_empty() && !cohorts.iter().any(|c| c == &r[cohort]) {
            continue;
        }
        let mut concentrations = [Molar(0.0); 22];
        for a in 0..22 {
            concentrations[a] = Molar(r[indices[a]].parse::<f64>()? * ANALYTES[a].molar_conversion);
        }
        let sample = Sample {
            concentrations,
            volume: Microliters(r[vol].parse()?),
            hemolysis_percent: r[hemo].parse()?,
            oxygenated_fraction: r[oxygen].parse()?,
        };
        sample
            .validate()
            .map_err(|e| format!("source {}: {e:?}", &r[id]))?;
        result.push(Record {
            source_id: r[id].into(),
            pair_id: r[pair].into(),
            cohort: r[cohort].into(),
            timepoint: r[time].into(),
            sample,
        });
    }
    if result.is_empty() {
        return Err("no matching source cohort records".into());
    }
    Ok(result)
}
/// Explicit user-supplied paired kinetic model. No undocumented disease multipliers.
#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CohortProfile {
    pub name: String,
    pub provenance: String,
    pub baseline_isf_molar: [[f64; 2]; 22],
    /// Baseline/fasting, +45, +90, +120 minute concentration multipliers.
    pub timepoint_factors: [[f64; 22]; 4],
}
pub fn generate_profile(p: &CohortProfile, pairs: usize, seed: u64) -> Result<Vec<Record>> {
    if p.name.is_empty()
        || p.provenance.is_empty()
        || p.baseline_isf_molar
            .iter()
            .any(|r| !r.iter().all(|v| v.is_finite() && *v >= 0.0) || r[0] > r[1])
        || p.timepoint_factors
            .iter()
            .flatten()
            .any(|v| !v.is_finite() || *v < 0.0)
    {
        return Err("invalid cohort profile".into());
    }
    let mut rows = Vec::new();
    for id in 0..pairs {
        let mut rng = ChaCha8Rng::seed_from_u64(seed);
        rng.set_stream(id as u64);
        let baseline: [f64; 22] = core::array::from_fn(|a| {
            rng.gen_range(p.baseline_isf_molar[a][0]..=p.baseline_isf_molar[a][1])
        });
        let volume = Microliters(rng.gen_range(0.5..=5.0));
        for (t, label) in ["PRE_MEAL", "POST_45", "POST_90", "POST_120"]
            .into_iter()
            .enumerate()
        {
            let sample = Sample {
                concentrations: core::array::from_fn(|a| {
                    Molar(baseline[a] * p.timepoint_factors[t][a])
                }),
                volume,
                hemolysis_percent: 0.0,
                oxygenated_fraction: 1.0,
            };
            sample.validate().map_err(|e| format!("{e:?}"))?;
            rows.push(Record {
                source_id: format!("{id}-{t}"),
                pair_id: id.to_string(),
                cohort: p.name.clone(),
                timepoint: label.into(),
                sample,
            });
        }
    }
    Ok(rows)
}
fn detector(mean: f64, dark: f64, sigma: f64, n: Noise, rng: &mut ChaCha8Rng) -> f64 {
    if n.scale == 0.0 {
        return mean;
    }
    let photons = (mean - dark).max(0.0);
    let shot = if photons > 0.0 {
        Poisson::new(photons)
            .expect("positive photon expectation")
            .sample(rng)
            - photons
    } else {
        0.0
    };
    let z: f64 = StandardNormal.sample(rng);
    (mean + n.scale * (shot + sigma * z)).clamp(0.0, n.adc_max)
}
pub fn simulate(
    records: &[Record],
    cal: &Calibration,
    noise: Noise,
    seed: u64,
    threads: usize,
) -> Result<Vec<Simulated>> {
    noise.validate()?;
    cal.validate().map_err(|e| format!("{e:?}"))?;
    let pool = rayon::ThreadPoolBuilder::new()
        .num_threads(threads)
        .build()?;
    pool.install(|| {
        records
            .par_iter()
            .enumerate()
            .map(|(i, input)| {
                let mut rng = ChaCha8Rng::seed_from_u64(seed);
                rng.set_stream(i as u64);
                let mut spectrum = Spectrum::default();
                forward_into(&input.sample, cal, &mut spectrum).map_err(|e| format!("{e:?}"))?;
                for j in 0..25 {
                    spectrum.transmission[j] = detector(
                        spectrum.transmission[j],
                        cal.dark[j],
                        noise.read_sigma,
                        noise,
                        &mut rng,
                    );
                }
                for x in &mut spectrum.fluorescence {
                    if noise.scale > 0.0 {
                        let z: f64 = StandardNormal.sample(&mut rng);
                        *x = (*x + noise.scale * noise.fluor_sigma * z).clamp(0.0, noise.adc_max);
                    }
                }
                for spot in &mut spectrum.sers {
                    for x in &mut *spot {
                        *x = detector(*x, cal.ccd_dark, noise.read_sigma, noise, &mut rng);
                    }
                    if noise.scale > 0.0 && rng.gen_bool(noise.cosmic_probability) {
                        let bin = rng.gen_range(0..256);
                        spot[bin] = (spot[bin] + noise.cosmic_amplitude).min(noise.adc_max);
                    }
                }
                Ok(Simulated {
                    index: i,
                    input: input.clone(),
                    spectrum,
                })
            })
            .collect()
    })
}
/// Reproducible bootstrap. The original pair IDs remain available in output.
pub fn resample(records: &[Record], count: usize, seed: u64) -> Result<Vec<Record>> {
    if records.is_empty() {
        return Err("cannot resample empty cohort".into());
    }
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    Ok((0..count)
        .map(|_| records[rng.gen_range(0..records.len())].clone())
        .collect())
}

#[cfg(test)]
mod noise_tests {
    use super::*;
    #[test]
    fn poisson_gaussian_moments() {
        let n = Noise {
            scale: 1.0,
            read_sigma: 2.0,
            ..Noise::default()
        };
        let mut rng = ChaCha8Rng::seed_from_u64(100);
        let mut sum = 0.0;
        let mut sq = 0.0;
        for _ in 0..50000 {
            let v = detector(1100.0, 100.0, 2.0, n, &mut rng) - 1100.0;
            sum += v;
            sq += v * v;
        }
        let mean = sum / 50000.0;
        let variance = sq / 50000.0 - mean * mean;
        assert!(mean.abs() < 0.6);
        assert!((variance - 1004.0).abs() < 30.0);
    }
}

pub mod trd;
