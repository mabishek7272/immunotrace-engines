use crate::Result;
use optics_core::*;
use rand::{Rng, SeedableRng};
use rand_chacha::ChaCha8Rng;
use rand_distr::{Distribution, Exp, StandardNormal};
use rayon::prelude::*;
use serde::Serialize;
fn uniform(rng: &mut ChaCha8Rng, lo: f64, hi: f64) -> f64 {
    rng.gen_range(lo..hi)
}
fn normal(rng: &mut ChaCha8Rng, mean: f64, sigma: f64) -> f64 {
    let z: f64 = StandardNormal.sample(rng);
    mean + sigma * z
}
include!(concat!(env!("OUT_DIR"), "/cohort_body.rs"));
#[derive(Clone, Debug, Serialize)]
pub struct Subject {
    pub pair_id: usize,
    pub patient_id: u32,
    pub timepoint: &'static str,
    pub time_minutes: i32,

    pub phenotype: &'static str,
    pub sex: &'static str,
    pub meal: &'static str,
    pub burden: f64,
    pub rx: &'static str,
    pub plasma: [f64; 22],
    pub state: State,
}
#[derive(Debug)]
pub struct Simulated {
    pub subject: Subject,
    pub output: Output,
}
pub fn sample_state(rng: &mut ChaCha8Rng) -> State {
    let volume = normal(rng, 0.80, 0.38).exp().clamp(0.5, 5.0);
    let hemolysis = if rng.gen_bool(0.06) {
        uniform(rng, 0.4, 2.2)
    } else {
        Exp::new(1.0 / 0.12).unwrap().sample(rng)
    };
    let spo2 = normal(rng, 0.76, 0.08).clamp(0.45, 0.98);
    let temperature = normal(rng, 37.0, 0.06);
    let bubble_factor = if rng.gen_bool(0.015) {
        uniform(rng, 0.35, 0.65)
    } else {
        1.0
    };
    State {
        volume,
        hemolysis: hemolysis.clamp(0.0, 3.0),
        spo2,
        temperature,
        bubble_factor,
        hsa: normal(rng, 251.5e-6, 14e-6),
        bilirubin: uniform(rng, 4e-6, 14e-6),
        carotene: uniform(rng, 0.3e-6, 1.8e-6),
        riboflavin: uniform(rng, 0.08e-6, 0.35e-6),
        background_gain: normal(rng, 1.0, 0.06),
        mba_gain: normal(rng, 1.0, 0.025),
        laser_gain: normal(rng, 1.0, 0.03),
        fouling: uniform(rng, 0.02, 0.09),
        sodium: normal(rng, 0.140, 0.0015),
        ..State::default()
    }
}
pub fn generate(count: usize, seed: u64) -> Result<Vec<Subject>> {
    if count == 0 || !count.is_multiple_of(2) {
        return Err("TRD --count must be a positive even number (paired spectra)".into());
    }
    let mut result = Vec::with_capacity(count);
    for pair_id in 0..count / 2 {
        let mut rng = ChaCha8Rng::seed_from_u64(seed);
        rng.set_stream(pair_id as u64);
        let draw = rng.gen::<f64>();
        let mut sum = 0.0;
        let mut ph = PHENOTYPES[9].0;
        for (name, p) in PHENOTYPES {
            sum += p;
            if draw < sum {
                ph = name;
                break;
            }
        }
        let male = rng.gen_bool(0.38) && !ph.starts_with("PCOS");
        let patient_id = rng.gen_range(10000..99999);
        let mut pre = core::array::from_fn(|a| {
            uniform(
                &mut rng,
                ANALYTES[a].healthy_plasma[0],
                ANALYTES[a].healthy_plasma[1],
            )
        });
        pre[11] = if male {
            uniform(&mut rng, 50.0, 210.0)
        } else {
            uniform(&mut rng, 0.5, 3.8)
        };
        pre[4] = if male {
            uniform(&mut rng, 210.0, 420.0)
        } else {
            uniform(&mut rng, 155.0, 355.0)
        };
        pre[17] = if male {
            uniform(&mut rng, 37.0, 120.0)
        } else {
            uniform(&mut rng, 17.5, 58.0)
        };
        let (post, meal, burden, rx, curc, lip) = apply_phenotype(&mut pre, ph, male, &mut rng);
        let pre_lip = uniform(&mut rng, 0.05, 0.25);
        for (t, plasma) in [pre, post].into_iter().enumerate() {
            let mut state_rng = ChaCha8Rng::seed_from_u64(seed ^ 0x53414d504c45);
            state_rng.set_stream((pair_id * 2 + t) as u64);
            let mut state = sample_state(&mut state_rng);
            state.isf = core::array::from_fn(|a| plasma[a] * ANALYTES[a].partition);
            state.curcuminoids_um = if t == 0 { 0.0 } else { curc };
            state.lipemia = if t == 0 { pre_lip } else { lip };
            result.push(Subject {
                pair_id,
                patient_id,
                timepoint: if t == 0 { "PRE_MEAL" } else { "POST_MEAL_90M" },
                time_minutes: if t == 0 { -15 } else { 90 },

                phenotype: ph,
                sex: if male { "M" } else { "F" },
                meal: if t == 0 { "FASTING_BASELINE" } else { meal },
                burden: if t == 0 {
                    0.0
                } else {
                    (burden * 100.0).round() / 100.0
                },
                rx,
                plasma,
                state,
            });
        }
    }
    Ok(result)
}
pub fn simulate(
    subjects: &[Subject],
    rev: Revision,
    seed: u64,
    noise: f64,
    threads: usize,
) -> Result<Vec<Simulated>> {
    if !noise.is_finite() || noise < 0.0 {
        return Err("invalid noise scale".into());
    }
    let pool = rayon::ThreadPoolBuilder::new()
        .num_threads(threads)
        .build()?;
    pool.install(|| {
        subjects
            .par_iter()
            .enumerate()
            .map(|(i, subject)| {
                let mut output = Output::default();
                forward_into(&subject.state, rev, &mut output)?;
                let mut rng = ChaCha8Rng::seed_from_u64(seed ^ 0x4e4f495345);
                rng.set_stream(i as u64);
                if noise > 0.0 {
                    for v in &mut output.zone1 {
                        *v += normal(&mut rng, 0.0, 0.012) * noise;
                    }
                    for v in &mut output.absorbance {
                        *v += normal(&mut rng, 0.0, 0.0015) * noise;
                    }
                    finish_optics(&subject.state, rev, &mut output);
                    for v in &mut output.fluorescence {
                        *v += normal(&mut rng, 0.0, 0.0018) * noise;
                    }
                    for spot in &mut output.sers {
                        for v in &mut *spot {
                            *v += normal(&mut rng, 0.0, 0.0035 * v.max(0.01).sqrt()) * noise;
                        }
                        if rng.gen_bool(0.005) {
                            spot[rng.gen_range(5..250)] += uniform(&mut rng, 0.35, 1.40) * noise;
                        }
                    }
                }
                Ok(Simulated {
                    subject: subject.clone(),
                    output,
                })
            })
            .collect()
    })
}

/// Explicit extensions beyond the TRD's -15/+90 minute anchors.
/// Rates are scenario assumptions, not clinically fitted kinetic constants.
#[derive(Clone, Debug)]
pub struct TrajectoryConfig {
    pub timepoints: Vec<i32>,
    pub absorption_minutes: f64,
    pub clearance_minutes: f64,
    pub curcuminoids_um: Option<f64>,
    pub riboflavin_um: Option<f64>,
    pub niacin_nad_boost: f64,
    pub lipemia_index: Option<f64>,
    pub rx_mask: Option<String>,
}
impl Default for TrajectoryConfig {
    fn default() -> Self {
        Self {
            timepoints: vec![-15, 90],
            absorption_minutes: 45.0,
            clearance_minutes: 180.0,
            curcuminoids_um: None,
            riboflavin_um: None,
            niacin_nad_boost: 1.0,
            lipemia_index: None,
            rx_mask: None,
        }
    }
}
pub fn meal_response(t: f64, absorption: f64, clearance: f64) -> f64 {
    if t <= 0.0 {
        return 0.0;
    }
    let f = |x: f64| (-x / clearance).exp() - (-x / absorption).exp();
    f(t) / f(90.0)
}
pub fn generate_trajectory(
    count: usize,
    seed: u64,
    cfg: &TrajectoryConfig,
) -> Result<Vec<Subject>> {
    if cfg.timepoints.is_empty()
        || count == 0
        || !count.is_multiple_of(cfg.timepoints.len())
        || cfg
            .timepoints
            .iter()
            .any(|t| ![-15, 45, 90, 120].contains(t))
        || cfg
            .timepoints
            .iter()
            .enumerate()
            .any(|(i, t)| cfg.timepoints[..i].contains(t))
        || !cfg.absorption_minutes.is_finite()
        || !cfg.clearance_minutes.is_finite()
        || cfg.absorption_minutes <= 0.0
        || cfg.clearance_minutes <= cfg.absorption_minutes
        || ![
            cfg.curcuminoids_um,
            cfg.riboflavin_um,
            cfg.lipemia_index,
            Some(cfg.niacin_nad_boost),
        ]
        .iter()
        .flatten()
        .all(|v| v.is_finite() && *v >= 0.0)
        || cfg.rx_mask.as_deref().is_some_and(|s| {
            ![
                "NONE",
                "EXERCISE_MYOKINE",
                "ACUTE_TRAUMA_FEVER",
                "TOCILIZUMAB_RX",
                "PREDNISOLONE_RX",
            ]
            .contains(&s)
        })
    {
        return Err("invalid trajectory/profile configuration: count must be a positive even multiple of timepoints".into());
    }
    let pairs = generate(count / cfg.timepoints.len() * 2, seed)?;
    let mut rows = Vec::with_capacity(count);
    for pair in pairs.as_chunks::<2>().0 {
        let mut pre = pair[0].clone();
        let mut post = pair[1].clone();
        if let Some(rx) = cfg.rx_mask.as_deref() {
            let mut rng = ChaCha8Rng::seed_from_u64(seed ^ 0x52585f4d41534b);
            rng.set_stream(pre.pair_id as u64);
            let flag = match rx {
                "EXERCISE_MYOKINE" => "EXERCISE_MYOKINE",
                "ACUTE_TRAUMA_FEVER" => "ACUTE_TRAUMA_FEVER",
                "TOCILIZUMAB_RX" => "TOCILIZUMAB_RX",
                "PREDNISOLONE_RX" => "PREDNISOLONE_RX",
                _ => "NONE",
            };
            pre.rx = flag;
            post.rx = flag;
            match rx {
                "EXERCISE_MYOKINE" => {
                    post.plasma[1] = uniform(&mut rng, 4.2, 10.5);
                    post.plasma[13] = pre.plasma[13] * uniform(&mut rng, 2.5, 4.8);
                    post.plasma[9] = pre.plasma[9] * uniform(&mut rng, 1.2, 1.55);
                }
                "ACUTE_TRAUMA_FEVER" => {
                    pre.plasma[13] = uniform(&mut rng, 18.0, 65.0);
                    pre.plasma[16] = uniform(&mut rng, 15.0, 60.0);
                    post.plasma[13] = pre.plasma[13] * uniform(&mut rng, 1.1, 1.35);
                    post.plasma[16] = pre.plasma[16] * uniform(&mut rng, 1.1, 1.3);
                }
                "TOCILIZUMAB_RX" => {
                    pre.plasma[16] = uniform(&mut rng, 0.1, 0.45);
                    pre.plasma[13] = uniform(&mut rng, 65.0, 185.0);
                    post.plasma[16] = pre.plasma[16] * uniform(&mut rng, 0.95, 1.05);
                    post.plasma[13] = pre.plasma[13] * uniform(&mut rng, 1.02, 1.18);
                }
                "PREDNISOLONE_RX" => {
                    pre.plasma[13] = uniform(&mut rng, 0.6, 2.2);
                    pre.plasma[14] = uniform(&mut rng, 0.8, 2.5);
                    pre.plasma[17] = uniform(&mut rng, 75.0, 220.0);
                    post.plasma[0] = pre.plasma[0] * uniform(&mut rng, 1.45, 1.9);
                    post.plasma[7] = pre.plasma[7] * uniform(&mut rng, 3.5, 6.2);
                }
                _ => {}
            }
        }
        for &minute in &cfg.timepoints {
            let f = meal_response(minute as f64, cfg.absorption_minutes, cfg.clearance_minutes);
            let mut row = if minute < 0 {
                pre.clone()
            } else {
                post.clone()
            };
            row.time_minutes = minute;
            row.timepoint = match minute {
                -15 => "PRE_MEAL",
                45 => "POST_MEAL_45M",
                90 => "POST_MEAL_90M",
                _ => "POST_MEAL_120M",
            };
            row.plasma = core::array::from_fn(|a| {
                (pre.plasma[a] + (post.plasma[a] - pre.plasma[a]) * f).max(0.0)
            });
            row.plasma[21] *= 1.0 + (cfg.niacin_nad_boost - 1.0) * f;
            row.plasma[21] = row.plasma[21].max(0.0);
            row.state.isf = core::array::from_fn(|a| row.plasma[a] * ANALYTES[a].partition);
            row.state.curcuminoids_um =
                cfg.curcuminoids_um.unwrap_or(post.state.curcuminoids_um) * f;
            if let Some(r) = cfg.riboflavin_um {
                row.state.riboflavin = pre.state.riboflavin + (r * 1e-6 - pre.state.riboflavin) * f;
                row.state.riboflavin = row.state.riboflavin.max(0.0);
            }
            row.state.lipemia = cfg
                .lipemia_index
                .unwrap_or(pre.state.lipemia + (post.state.lipemia - pre.state.lipemia) * f)
                .max(0.0);
            rows.push(row);
        }
    }
    Ok(rows)
}
