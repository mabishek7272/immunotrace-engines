use forward_engine::*;
use optics_core::legacy::*;
fn sample() -> Sample {
    Sample {
        concentrations: [Molar(1e-6); 22],
        volume: Microliters(2.0),
        hemolysis_percent: 0.0,
        oxygenated_fraction: 1.0,
    }
}
fn run(s: &Sample, c: &Calibration) -> Spectrum {
    let mut out = Spectrum::default();
    forward_into(s, c, &mut out).unwrap();
    out
}
fn record() -> Record {
    Record {
        source_id: "test".into(),
        pair_id: "test".into(),
        cohort: "ARTIFICIAL".into(),
        timepoint: "PRE_MEAL".into(),
        sample: sample(),
    }
}
#[test]
fn beer_lambert_linearity_all_channels() {
    let c = fixture_calibration();
    let a = sample();
    let mut b = a;
    b.concentrations = b.concentrations.map(|c| Molar(c.0 * 2.0));
    let x = run(&a, &c);
    let y = run(&b, &c);
    for i in 0..25 {
        assert_eq!(x.absorbance[i] * 2.0, y.absorbance[i]);
    }
}
#[test]
fn langmuir_bounds_and_midpoints() {
    for spot in ACTIVE_SPOTS {
        assert_eq!(occupancy(spot.kd, spot.kd), 0.5);
        for scale in [0.0, 1e-9, 0.001, 0.1, 1.0, 10.0, 1e3, 1e6] {
            let theta = occupancy(Molar(scale * spot.kd.0), spot.kd);
            assert!((0.0..1.0).contains(&theta));
        }
    }
}
#[test]
fn lakowicz_primary_and_secondary_strictly_monotone() {
    for i in 0..100 {
        let a = i as f64 / 10.0;
        assert!(inner_filter(1.0, a + 0.1, 0.2) < inner_filter(1.0, a, 0.2));
        assert!(inner_filter(1.0, 0.2, a + 0.1) < inner_filter(1.0, 0.2, a));
    }
    let mut c = fixture_calibration();
    let x = run(&sample(), &c);
    c.fluor_background_absorbance = [[1.0; 2]; 3];
    let y = run(&sample(), &c);
    for k in 0..3 {
        assert!(y.fluorescence[k] < x.fluorescence[k]);
    }
}
#[test]
fn hemolysis_and_volume_scaling() {
    let mut s = sample();
    s.hemolysis_percent = 0.5;
    let h = hemoglobin_absorbance(HB_EXTINCTION[6], &s);
    s.hemolysis_percent = 1.0;
    assert_eq!(hemoglobin_absorbance(HB_EXTINCTION[6], &s), 2.0 * h);
    assert_eq!(dilution(Microliters(0.5)), 37.0);
    assert_eq!(dilution(Microliters(2.0)), 10.0);
    assert_eq!(dilution(Microliters(5.0)), 4.6);
    let c = fixture_calibration();
    let high = run(&s, &c);
    s.volume = Microliters(0.5);
    let low = run(&s, &c);
    assert!(dilution(s.volume) > 10.0);
    for b in 0..256 {
        assert!(low.sers[15][b] < high.sers[15][b]);
    }
}
#[test]
fn blank_and_reference_independent_of_target() {
    let c = fixture_calibration();
    let mut s = sample();
    let x = run(&s, &c);
    s.concentrations = [Molar(1.0); 22];
    let y = run(&s, &c);
    assert_eq!(x.sers[14], y.sers[14]);
    assert_eq!(x.sers[15], y.sers[15]);
    assert_eq!(lorentzian(718.0, 718.0, 5.0), 1.0);
    assert_eq!(lorentzian(723.0, 718.0, 5.0), 0.5);
}
#[test]
fn seed_and_thread_count_bitwise_reproducible() {
    let rows = vec![record(); 24];
    let c = fixture_calibration();
    let a = simulate(&rows, &c, Noise::default(), 123, 1).unwrap();
    let b = simulate(&rows, &c, Noise::default(), 123, 4).unwrap();
    for (x, y) in a.iter().zip(&b) {
        for (i, j) in x
            .spectrum
            .transmission
            .iter()
            .chain(x.spectrum.fluorescence.iter())
            .chain(x.spectrum.sers.iter().flatten())
            .zip(
                y.spectrum
                    .transmission
                    .iter()
                    .chain(y.spectrum.fluorescence.iter())
                    .chain(y.spectrum.sers.iter().flatten()),
            )
        {
            assert_eq!(i.to_bits(), j.to_bits());
        }
    }
    let d = simulate(&rows, &c, Noise::default(), 124, 2).unwrap();
    assert_ne!(a[0].spectrum, d[0].spectrum);
}
#[test]
fn zero_noise_is_exact_kernel() {
    let n = Noise {
        scale: 0.0,
        cosmic_probability: 1.0,
        ..Noise::default()
    };
    let r = record();
    let c = fixture_calibration();
    assert_eq!(
        simulate(std::slice::from_ref(&r), &c, n, 4, 1).unwrap()[0].spectrum,
        run(&r.sample, &c)
    );
}
#[test]
fn transmission_limits() {
    let mut s = sample();
    s.concentrations = [Molar(0.0); 22];
    let c = fixture_calibration();
    assert_eq!(run(&s, &c).transmission, c.lamp);
    s.concentrations = [Molar(1e6); 22];
    assert_eq!(run(&s, &c).transmission, c.dark);
}
#[test]
fn rejects_invalid_inputs() {
    let mut s = sample();
    s.volume = Microliters(f64::NAN);
    assert!(s.validate().is_err());
    s = sample();
    s.concentrations[0] = Molar(-1.0);
    assert!(s.validate().is_err());
    let mut c = fixture_calibration();
    c.halfwidth[0] = 0.0;
    assert!(c.validate().is_err());
    c = fixture_calibration();
    c.lamp[0] = 1.0;
    assert!(c.validate().is_err());
    c = fixture_calibration();
    c.fluor_species_fraction[1] = 1.1;
    assert!(c.validate().is_err());
    assert!(Noise {
        scale: f64::NAN,
        ..Noise::default()
    }
    .validate()
    .is_err());
}
#[test]
fn typed_json_dimensions_fail_closed() {
    let mut json = serde_json::to_value(fixture_calibration()).unwrap();
    json["epsilon"] = serde_json::json!([[0.0]]);
    assert!(serde_json::from_value::<Calibration>(json).is_err());
}
#[test]
fn registry_matches_original_json_without_number_copies() {
    let source: serde_json::Value = serde_json::from_str(include_str!(
        "../../../../Data/immunotrace_dataset_v1_0/dataset_card_audit.json"
    ))
    .unwrap();
    for (i, a) in ANALYTES.iter().enumerate() {
        let r = &source["biomarker_registry"][i];
        assert_eq!(a.name, r["name"].as_str().unwrap());
        assert_eq!(
            a.healthy_plasma[0],
            r["healthy_plasma_low"].as_f64().unwrap()
        );
        assert_eq!(
            a.healthy_plasma[1],
            r["healthy_plasma_high"].as_f64().unwrap()
        );
    }
    for s in ACTIVE_SPOTS {
        let r = &source["biomarker_registry"][s.analyte];
        assert_eq!(s.kd.0, r["kd_molar"].as_f64().unwrap());
        assert_eq!(s.shift.0, r["reporter_shift_cm1"].as_f64().unwrap());
    }
}
#[test]
fn kinetics_preserve_subject_baseline_and_requested_timepoints() {
    let profile = CohortProfile {
        name: "explicit-fixture".into(),
        provenance: "unit test, not physiology".into(),
        baseline_isf_molar: [[1e-6, 2e-6]; 22],
        timepoint_factors: [[1.0; 22], [2.0; 22], [3.0; 22], [4.0; 22]],
    };
    let r = generate_profile(&profile, 2, 8).unwrap();
    assert_eq!(r.len(), 8);
    for i in 1..4 {
        assert_eq!(
            r[i].sample.concentrations[0].0,
            r[0].sample.concentrations[0].0 * (i + 1) as f64
        );
        assert_eq!(r[i].pair_id, r[0].pair_id);
    }
}
#[test]
fn water_fraction_is_buffer_dominated() {
    let mut c = fixture_calibration();
    c.water_absorbance[24] = 0.19;
    c.water_isf_fraction = 0.92;
    let mut s = sample();
    s.concentrations = [Molar(0.0); 22];
    s.volume = Microliters(0.5);
    let low = run(&s, &c).absorbance[24];
    s.volume = Microliters(5.0);
    let high = run(&s, &c).absorbance[24];
    assert!(low > high);
    assert!((low - high) < 0.004);
}
