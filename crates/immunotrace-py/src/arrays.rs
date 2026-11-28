use super::{err, revision};
use numpy::{
    ndarray::{ArrayD, IxDyn},
    IntoPyArray, PyReadonlyArrayDyn, PyUntypedArrayMethods,
};
use optics_core::{preprocess::*, *};
use pyo3::{prelude::*, types::PyDict};
use rand::{Rng, SeedableRng};
use rand_chacha::ChaCha8Rng;
use rand_distr::{Distribution, StandardNormal};
use rayon::prelude::*;
use serde_json::Value;
fn put<T: numpy::Element>(
    py: Python<'_>,
    d: &Bound<'_, PyDict>,
    k: &str,
    v: Vec<T>,
    shape: &[usize],
) -> PyResult<()> {
    let a = ArrayD::from_shape_vec(IxDyn(shape), v).map_err(err)?;
    d.set_item(k, a.into_pyarray(py))
}
fn normal(r: &mut ChaCha8Rng) -> f64 {
    StandardNormal.sample(r)
}
fn draw(c: &Value, k: &str, default: f64, r: &mut ChaCha8Rng) -> PyResult<f64> {
    if c[k].is_null() {
        return Ok(default);
    }
    if let Some(x) = c[k].as_f64() {
        return if x.is_finite() {
            Ok(x)
        } else {
            Err(err("nonfinite override"))
        };
    }
    let a = c[k]
        .as_array()
        .ok_or_else(|| err(format!("{k}: expected scalar or [low,high]")))?;
    if a.len() != 2 {
        return Err(err("range requires 2 values"));
    }
    let lo = a[0].as_f64().ok_or_else(|| err("invalid low"))?;
    let hi = a[1].as_f64().ok_or_else(|| err("invalid high"))?;
    if !lo.is_finite() || !hi.is_finite() || lo > hi {
        return Err(err("invalid range"));
    }
    Ok(if lo == hi { lo } else { r.gen_range(lo..hi) })
}
#[pyfunction]
fn generate_batch<'py>(
    py: Python<'py>,
    n: usize,
    seed: u64,
    config: &str,
) -> PyResult<Bound<'py, PyDict>> {
    let c: Value = serde_json::from_str(config).map_err(err)?;
    let rev = revision(c["rev"].as_str().unwrap_or("B"))?;
    let allowed = [
        "rev",
        "noise_scale",
        "temperature_noise_c",
        "gain_drift",
        "absorbance_drift",
        "sers_baseline_drift",
        "detector_noise_sigma_au",
        "hemolysis",
        "hsa",
        "lipemia",
        "bilirubin",
        "curcuminoids_uM",
    ];
    for k in c
        .as_object()
        .ok_or_else(|| err("config must be object"))?
        .keys()
    {
        if !allowed.contains(&k.as_str()) {
            return Err(err(format!("unknown config: {k}")));
        }
    }
    let (data, temps, sigmas) = py.allow_threads(|| -> PyResult<_> {
        let mut subjects = forward_engine::trd::generate(n, seed).map_err(err)?;
        for (i, s) in subjects.iter_mut().enumerate() {
            let mut r = ChaCha8Rng::seed_from_u64(seed ^ 0x4f564552);
            r.set_stream(i as u64);
            for (key, dst) in [
                ("hemolysis", &mut s.state.hemolysis),
                ("hsa", &mut s.state.hsa),
                ("lipemia", &mut s.state.lipemia),
                ("bilirubin", &mut s.state.bilirubin),
                ("curcuminoids_uM", &mut s.state.curcuminoids_um),
            ] {
                *dst = draw(&c, key, *dst, &mut r)?;
            }
        }
        // Per-sample scales preserve index-specific RNG streams in the canonical simulator.
        let mut data = forward_engine::trd::simulate(&subjects, rev, seed, 1.0, 4).map_err(err)?;
        let mut temps = Vec::with_capacity(n);
        let mut sigmas = Vec::with_capacity(n);
        for (i, s) in data.iter_mut().enumerate() {
            let mut r = ChaCha8Rng::seed_from_u64(seed ^ 0x4452494654);
            r.set_stream(i as u64);
            let scale = draw(&c, "noise_scale", 1.0, &mut r)?;
            let sigma = draw(&c, "detector_noise_sigma_au", 0.0015 * scale, &mut r)?;
            let ts = draw(&c, "temperature_noise_c", 0.0, &mut r)?;
            if scale < 0.0 || sigma < 0.0 || ts < 0.0 {
                return Err(err("negative noise"));
            }
            let mut clean = Output::default();
            forward_into(&s.subject.state, rev, &mut clean).map_err(err)?;
            for j in 0..4 {
                s.output.zone1[j] = clean.zone1[j] + scale * (s.output.zone1[j] - clean.zone1[j]);
            }
            let original_abs = s.output.absorbance;
            let abs_scale = if c["detector_noise_sigma_au"].is_null() {
                scale
            } else {
                sigma / 0.0015
            };
            for j in 0..25 {
                s.output.absorbance[j] = clean.absorbance[j]
                    + abs_scale * (s.output.absorbance[j] - clean.absorbance[j]);
            }
            // Canonical fluorescence depends on the noisy measured absorbance.
            let original = s.output.fluorescence;
            let mut unit = Output {
                absorbance: s.output.absorbance,
                ..Output::default()
            };
            finish_optics(&s.subject.state, rev, &mut unit);
            for (j, ex) in [1, 3, 4].iter().enumerate() {
                let old_abs = original_abs[*ex];
                let intrinsic = clean.fluorescence[j] * 10f64.powf(0.5 * clean.absorbance[*ex]);
                let expectation = intrinsic * 10f64.powf(-0.5 * old_abs);
                s.output.fluorescence[j] = if scale == 0.0 {
                    unit.fluorescence[j]
                } else {
                    unit.fluorescence[j] + scale * (original[j] - expectation)
                };
            }
            for sp in 0..18 {
                for b in 0..256 {
                    s.output.sers[sp][b] =
                        clean.sers[sp][b] + scale * (s.output.sers[sp][b] - clean.sers[sp][b]);
                }
            }
            let gain = draw(&c, "gain_drift", 1.0, &mut r)?;
            if gain <= 0.0 {
                return Err(err("gain must be positive"));
            }
            let ad = draw(&c, "absorbance_drift", 0.0, &mut r)?;
            let sd = draw(&c, "sers_baseline_drift", 0.0, &mut r)?;
            for x in &mut s.output.zone1 {
                *x *= gain;
            }
            for x in &mut s.output.absorbance {
                *x = *x * gain + ad;
            }
            for x in &mut s.output.fluorescence {
                *x *= gain;
            }
            for x in s.output.sers.iter_mut().flatten() {
                *x = *x * gain + sd;
            }
            temps.push((s.subject.state.temperature + ts * normal(&mut r)) as f32);
            sigmas.push(sigma as f32);
        }
        Ok((data, temps, sigmas))
    })?;
    let d = PyDict::new(py);
    put(
        py,
        &d,
        "zone1_ec",
        data.iter()
            .flat_map(|s| s.output.zone1.map(|v| v as f32))
            .collect(),
        &[n, 4],
    )?;
    put(
        py,
        &d,
        "stage1_abs",
        data.iter()
            .flat_map(|s| s.output.absorbance.map(|v| v as f32))
            .collect(),
        &[n, 25],
    )?;
    put(
        py,
        &d,
        "stage1_fluor",
        data.iter()
            .flat_map(|s| s.output.fluorescence.map(|v| v as f32))
            .collect(),
        &[n, 3],
    )?;
    put(
        py,
        &d,
        "stage2_sers_raw",
        data.iter()
            .flat_map(|s| s.output.sers.iter().flatten().map(|v| *v as f32))
            .collect(),
        &[n, 18, 256],
    )?;
    put(
        py,
        &d,
        "ground_truth",
        data.iter()
            .flat_map(|s| s.subject.state.isf.map(|v| v as f32))
            .collect(),
        &[n, 22],
    )?;
    put(py, &d, "chamber_temp_c", temps, &[n])?;
    put(py, &d, "detector_noise_sigma_au", sigmas, &[n])?;
    put(
        py,
        &d,
        "valid_mask",
        (0..n * 22).map(|i| i % 22 != 6).collect(),
        &[n, 22],
    )?;
    put(
        py,
        &d,
        "pair_id",
        data.iter().map(|s| s.subject.pair_id as u32).collect(),
        &[n],
    )?;
    put(
        py,
        &d,
        "phenotype_id",
        data.iter()
            .map(|s| {
                PHENOTYPES
                    .iter()
                    .position(|x| x.0 == s.subject.phenotype)
                    .unwrap_or(0) as u32
            })
            .collect(),
        &[n],
    )?;
    put(
        py,
        &d,
        "time_minutes",
        data.iter().map(|s| s.subject.time_minutes as f32).collect(),
        &[n],
    )?;
    // Training-only nuisance state never enters model feature packing.
    d.set_item(
        "_states",
        serde_json::to_string(&data.iter().map(|s| &s.subject.state).collect::<Vec<_>>())
            .map_err(err)?,
    )?;
    d.set_item("metadata", config)?;
    d.set_item("fixture_calibration", false)?;
    Ok(d)
}
fn read(d: &Bound<'_, PyDict>, k: &str, shape: &[usize]) -> PyResult<Vec<f32>> {
    let obj = d.get_item(k)?.ok_or_else(|| err(format!("missing {k}")))?;
    let a = obj.extract::<PyReadonlyArrayDyn<'_, f32>>()?;
    if a.shape() != shape {
        return Err(err(format!("{k}: invalid shape")));
    }
    Ok(a.as_slice().map_err(err)?.to_vec())
}
#[pyfunction]
fn preprocess<'py>(
    py: Python<'py>,
    raw: &Bound<'_, PyDict>,
    rev: &str,
) -> PyResult<Bound<'py, PyDict>> {
    let rev = revision(rev)?;
    let n = raw
        .get_item("chamber_temp_c")?
        .ok_or_else(|| err("missing temperature"))?
        .len()?;
    let ec = read(raw, "zone1_ec", &[n, 4])?;
    let abs = read(raw, "stage1_abs", &[n, 25])?;
    let fluor = read(raw, "stage1_fluor", &[n, 3])?;
    let sers = read(raw, "stage2_sers_raw", &[n, 18, 256])?;
    let temp = read(raw, "chamber_temp_c", &[n])?;
    let sigma = read(raw, "detector_noise_sigma_au", &[n])?;
    let (out, feat) = py.allow_threads(|| {
        let p = Preprocessor::new();
        let mut out = Vec::with_capacity(n);
        let mut feat = Vec::with_capacity(n * 34);
        for i in 0..n {
            let m = Measurements {
                zone1: core::array::from_fn(|j| ec[i * 4 + j] as f64),
                absorbance: core::array::from_fn(|j| abs[i * 25 + j] as f64),
                fluorescence: core::array::from_fn(|j| fluor[i * 3 + j] as f64),
                sers: core::array::from_fn(|s| {
                    core::array::from_fn(|b| sers[i * 4608 + s * 256 + b] as f64)
                }),
            };
            feat.extend(
                features(&Output {
                    sers: m.sers,
                    ..Output::default()
                })
                .map(|x| x as f32),
            );
            out.push(
                p.process(
                    &m,
                    Telemetry {
                        temperature_c: temp[i] as f64,
                        detector_noise_sigma_au: sigma[i] as f64,
                        ..Telemetry::default()
                    },
                    rev,
                )
                .unwrap_or_default(),
            );
        }
        (out, feat)
    });
    let d = PyDict::new(py);
    put(
        py,
        &d,
        "baseline_conc",
        out.iter().flat_map(|o| o.isf.map(|x| x as f32)).collect(),
        &[n, 22],
    )?;
    put(
        py,
        &d,
        "analyte_valid_mask",
        out.iter()
            .flat_map(|o| (0..22).map(move |a| o.valid_mask & (1 << a) != 0))
            .collect(),
        &[n, 22],
    )?;
    put(
        py,
        &d,
        "warning_flags",
        out.iter().flat_map(|o| vec![o.warning_mask; 22]).collect(),
        &[n, 22],
    )?;
    put(
        py,
        &d,
        "qc_mask",
        out.iter().map(|o| o.qc_mask).collect(),
        &[n],
    )?;
    put(
        py,
        &d,
        "est_volume_ul",
        out.iter().map(|o| o.volume_ul as f32).collect(),
        &[n],
    )?;
    put(
        py,
        &d,
        "est_hemolysis_pct",
        out.iter().map(|o| o.hemolysis_percent as f32).collect(),
        &[n],
    )?;
    let ratios = (0..n)
        .flat_map(|i| {
            (0..18).map({
                let f = &feat;
                move |s| {
                    if s < 15 {
                        f[i * 34 + s * 2 + 1]
                    } else if s == 17 {
                        f[i * 34 + 33]
                    } else {
                        0.
                    }
                }
            })
        })
        .collect();
    put(py, &d, "spot_ratios", ratios, &[n, 18])?;
    put(
        py,
        &d,
        "spot_ratio_valid_mask",
        (0..n * 18).map(|i| i % 18 != 15 && i % 18 != 16).collect(),
        &[n, 18],
    )?;
    put(py, &d, "features", feat, &[n, 34])?;
    put(
        py,
        &d,
        "diagnostics",
        out.iter()
            .flat_map(|o| {
                [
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
                ]
                .map(|x| x as f32)
            })
            .collect(),
        &[n, 10],
    )?;
    d.set_item("conditioned_sers", py.None())?;
    Ok(d)
}
#[pyfunction(signature=(states, concentrations, rev, sensor=false))]
fn responses<'py>(
    py: Python<'py>,
    states: &str,
    concentrations: PyReadonlyArrayDyn<'_, f32>,
    rev: &str,
    sensor: bool,
) -> PyResult<Bound<'py, numpy::PyArrayDyn<f32>>> {
    let revision = revision(rev)?;
    let mut states: Vec<State> = serde_json::from_str(states).map_err(err)?;
    if concentrations.shape() != [states.len(), 22] {
        return Err(err("concentration shape"));
    }
    let c = concentrations.as_slice().map_err(err)?.to_vec();
    let n = states.len();
    let values = py.allow_threads(|| -> PyResult<Vec<f32>> {
        let mut v = Vec::with_capacity(n * if sensor { 4640 } else { 43 });
        for (i, s) in states.iter_mut().enumerate() {
            s.isf = core::array::from_fn(|a| c[i * 22 + a] as f64);
            let mut o = Output::default();
            forward_into(s, revision, &mut o).map_err(err)?;
            if sensor {
                v.extend(o.zone1.map(|x| x as f32));
            }
            v.extend(o.absorbance.map(|x| x as f32));
            v.extend(o.fluorescence.map(|x| x as f32));
            if sensor {
                v.extend(o.sers.iter().flatten().map(|x| *x as f32));
                continue;
            }
            let df = dilution(s.volume, revision);
            v.extend(SPOTS.iter().map(|sp| {
                reporter_amplitude(
                    *sp,
                    s.isf[sp.analyte] * ANALYTES[sp.analyte].molar_conversion / df,
                ) as f32
            }));
        }
        Ok(v)
    })?;
    Ok(
        ArrayD::from_shape_vec(IxDyn(&[n, if sensor { 4640 } else { 43 }]), values)
            .map_err(err)?
            .into_pyarray(py),
    )
}
pub fn register(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(generate_batch, m)?)?;
    m.add_function(wrap_pyfunction!(self::preprocess, m)?)?;
    m.add_function(wrap_pyfunction!(responses, m)?)?;
    m.add_function(wrap_pyfunction!(vjp, m)?)?;
    m.add_function(wrap_pyfunction!(noisy_states, m)?)?;
    m.add_function(wrap_pyfunction!(pack_features, m)?)?;
    m.add_function(wrap_pyfunction!(feature_scaling, m)?)?;
    Ok(())
}

fn sensor_values(o: &Output) -> Vec<f64> {
    o.zone1
        .iter()
        .chain(o.absorbance.iter())
        .chain(o.fluorescence.iter())
        .chain(o.sers.iter().flatten())
        .copied()
        .collect()
}
#[pyfunction]
fn vjp<'py>(
    py: Python<'py>,
    states: &str,
    concentrations: PyReadonlyArrayDyn<'_, f32>,
    upstream: PyReadonlyArrayDyn<'_, f32>,
    rev: &str,
) -> PyResult<Bound<'py, numpy::PyArrayDyn<f32>>> {
    let revision = revision(rev)?;
    let states: Vec<State> = serde_json::from_str(states).map_err(err)?;
    let n = states.len();
    if concentrations.shape() != [n, 22] || upstream.shape() != [n, 4640] {
        return Err(err("VJP shape mismatch"));
    }
    let c = concentrations.as_slice().map_err(err)?.to_vec();
    let g = upstream.as_slice().map_err(err)?.to_vec();
    let result = py.allow_threads(|| -> PyResult<Vec<f32>> {
        let rows: PyResult<Vec<[f32; 22]>> = states
            .par_iter()
            .enumerate()
            .map(|(i, state)| {
                let mut grad = [0f32; 22];
                let mut state = state.clone();
                state.isf = core::array::from_fn(|a| c[i * 22 + a] as f64);
                for a in 0..22 {
                    if a == 6 {
                        continue;
                    }
                    let value = state.isf[a];
                    let width = (ANALYTES[a].healthy_plasma[1] - ANALYTES[a].healthy_plasma[0])
                        * ANALYTES[a].partition;
                    let h = (value.abs() * 0.001).max(width * 0.001);
                    let lo = (value - h).max(0.);
                    let hi = value + h;
                    state.isf[a] = hi;
                    let mut plus = Output::default();
                    forward_into(&state, revision, &mut plus).map_err(err)?;
                    state.isf[a] = lo;
                    let mut minus = Output::default();
                    forward_into(&state, revision, &mut minus).map_err(err)?;
                    grad[a] = (sensor_values(&plus)
                        .iter()
                        .zip(sensor_values(&minus))
                        .zip(&g[i * 4640..(i + 1) * 4640])
                        .map(|((p, m), u)| (p - m) / (hi - lo) * (*u as f64))
                        .sum::<f64>()) as f32;
                    state.isf[a] = value;
                }
                Ok(grad)
            })
            .collect();
        Ok(rows?.into_iter().flatten().collect())
    })?;
    Ok(ArrayD::from_shape_vec(IxDyn(&[n, 22]), result)
        .map_err(err)?
        .into_pyarray(py))
}

#[pyfunction]
fn noisy_states<'py>(
    py: Python<'py>,
    states: &str,
    seed: u64,
    rev: &str,
) -> PyResult<Bound<'py, numpy::PyArrayDyn<f32>>> {
    let revision = revision(rev)?;
    let states: Vec<State> = serde_json::from_str(states).map_err(err)?;
    let n = states.len();
    let values = py.allow_threads(|| -> PyResult<Vec<f32>> {
        let mut subjects = forward_engine::trd::generate(n, seed).map_err(err)?;
        for (s, state) in subjects.iter_mut().zip(states) {
            s.state = state;
        }
        let data = forward_engine::trd::simulate(&subjects, revision, seed, 1., 4).map_err(err)?;
        Ok(data
            .iter()
            .flat_map(|s| sensor_values(&s.output).into_iter().map(|x| x as f32))
            .collect())
    })?;
    Ok(ArrayD::from_shape_vec(IxDyn(&[n, 4640]), values)
        .map_err(err)?
        .into_pyarray(py))
}

#[pyfunction]
fn pack_features<'py>(
    py: Python<'py>,
    raw: &Bound<'_, PyDict>,
    rev: &str,
) -> PyResult<Bound<'py, PyDict>> {
    let revision = revision(rev)?;
    let n = raw
        .get_item("chamber_temp_c")?
        .ok_or_else(|| err("missing temp"))?
        .len()?;
    let ec = read(raw, "zone1_ec", &[n, 4])?;
    let abs = read(raw, "stage1_abs", &[n, 25])?;
    let fluor = read(raw, "stage1_fluor", &[n, 3])?;
    let sers = read(raw, "stage2_sers_raw", &[n, 18, 256])?;
    let temp = read(raw, "chamber_temp_c", &[n])?;
    let sigma = read(raw, "detector_noise_sigma_au", &[n])?;
    let result = py.allow_threads(|| {
        let p = Preprocessor::new();
        let mut values = Vec::new();
        for i in 0..n {
            let m = Measurements {
                zone1: core::array::from_fn(|j| ec[i * 4 + j] as f64),
                absorbance: core::array::from_fn(|j| abs[i * 25 + j] as f64),
                fluorescence: core::array::from_fn(|j| fluor[i * 3 + j] as f64),
                sers: core::array::from_fn(|s| {
                    core::array::from_fn(|b| sers[i * 4608 + s * 256 + b] as f64)
                }),
            };
            let t = Telemetry {
                temperature_c: temp[i] as f64,
                detector_noise_sigma_au: sigma[i] as f64,
                ..Telemetry::default()
            };
            let o = p.process(&m, t, revision).unwrap_or_default();
            let mut dst = immunotrace_features::ModelInputs {
                sers: [0.; 4608],
                scalars: [0.; 135],
                baseline_log: [0.; 21],
            };
            immunotrace_features::immunotrace_pack_features(
                &m,
                &t,
                &o,
                if revision == Revision::A { 0 } else { 1 },
                &mut dst,
            );
            values.push(dst);
        }
        values
    });
    let d = PyDict::new(py);
    put(
        py,
        &d,
        "sers",
        result.iter().flat_map(|x| x.sers).collect(),
        &[n, 18, 256],
    )?;
    put(
        py,
        &d,
        "scalars",
        result.iter().flat_map(|x| x.scalars).collect(),
        &[n, 135],
    )?;
    put(
        py,
        &d,
        "baseline_log",
        result.iter().flat_map(|x| x.baseline_log).collect(),
        &[n, 21],
    )?;
    Ok(d)
}

#[pyfunction]
fn feature_scaling<'py>(py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    put(
        py,
        &d,
        "mean",
        immunotrace_features::scaling::MEAN.to_vec(),
        &[135],
    )?;
    put(
        py,
        &d,
        "std",
        immunotrace_features::scaling::STD.to_vec(),
        &[135],
    )?;
    put(
        py,
        &d,
        "sers_scale",
        immunotrace_features::scaling::SERS_STD.to_vec(),
        &[18],
    )?;
    Ok(d)
}
