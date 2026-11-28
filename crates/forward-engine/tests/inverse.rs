use optics_core::preprocess::*;
use optics_core::*;
#[test]
fn identifiable_round_trip_both_revisions() {
    let p = Preprocessor::new();
    for rev in [Revision::A, Revision::B] {
        for i in 0..5 {
            let mut s = State {
                volume: 1.5 + i as f64 * 0.5,
                hemolysis: 0.15 + i as f64 * 0.1,
                curcuminoids_um: 0.2 + i as f64 * 0.2,
                lipemia: 0.1,
                ..State::default()
            };
            s.isf = core::array::from_fn(|a| {
                (ANALYTES[a].healthy_plasma[0] + ANALYTES[a].healthy_plasma[1])
                    * 0.5
                    * ANALYTES[a].partition
            });
            let mut o = Output::default();
            forward_into(&s, rev, &mut o).unwrap();
            let inv = p
                .process(
                    &Measurements::from(&o),
                    Telemetry {
                        temperature_c: s.temperature,
                        sodium_molar: s.sodium,
                        mba_gain: s.mba_gain,
                        ..Telemetry::noiseless()
                    },
                    rev,
                )
                .unwrap();
            assert!((inv.volume_ul - s.volume).abs() < 1e-8);
            assert!((inv.hemolysis_percent - s.hemolysis).abs() < 1e-7);
            assert_eq!(inv.valid_mask, (1 << 22) - 1 - (1 << 6));
            for a in 0..22 {
                if a == 6 {
                    continue;
                }
                let rel = (inv.isf[a] - s.isf[a]).abs() / s.isf[a];
                assert!(
                    rel < 1e-3,
                    "{rev:?} analyte {a} {rel}: {} vs {}",
                    inv.isf[a],
                    s.isf[a]
                );
            }
        }
    }
}
#[test]
fn tac_is_unidentifiable() {
    let mut s = State::default();
    let mut a = Output::default();
    let mut b = Output::default();
    s.isf[6] = 100.0;
    forward_into(&s, Revision::A, &mut a).unwrap();
    s.isf[6] = 10000.0;
    forward_into(&s, Revision::A, &mut b).unwrap();
    assert_eq!(a, b);
}

#[test]
fn trajectory_anchors_and_profiles() {
    use forward_engine::trd::*;
    let cfg = TrajectoryConfig {
        timepoints: vec![-15, 45, 90, 120],
        curcuminoids_um: Some(2.0),
        riboflavin_um: Some(0.5),
        niacin_nad_boost: 2.0,
        lipemia_index: Some(0.8),
        rx_mask: Some("TOCILIZUMAB_RX".into()),
        ..TrajectoryConfig::default()
    };
    let rows = generate_trajectory(8, 20261125, &cfg).unwrap();
    for r in rows.as_chunks::<4>().0 {
        assert_eq!(r[0].state.curcuminoids_um, 0.0);
        assert_eq!(r[2].state.curcuminoids_um, 2.0);
        assert_eq!(r[2].state.riboflavin, 0.5e-6);
        assert_eq!(r[2].state.lipemia, 0.8);
        assert_eq!(r[0].rx, "TOCILIZUMAB_RX");
        assert!(r[0].plasma[16] < 0.5);
        assert!(r[0].plasma[13] >= 65.0);
        for s in r {
            assert_eq!(s.patient_id, r[0].patient_id);
        }
    }
    assert_eq!(meal_response(90.0, 45.0, 180.0), 1.0);
    assert_eq!(meal_response(-15.0, 45.0, 180.0), 0.0);
}
#[test]
fn despike_and_invalid_inputs() {
    let p = Preprocessor::new();
    let s = State {
        isf: core::array::from_fn(|a| ANALYTES[a].healthy_plasma[0] * ANALYTES[a].partition),
        ..State::default()
    };
    let mut o = Output::default();
    forward_into(&s, Revision::B, &mut o).unwrap();
    let mut m = Measurements::from(&o);
    let t = Telemetry::default();
    let a = p.process(&m, t, Revision::B).unwrap();
    m.sers[0][20] += 1.4;
    let b = p.process(&m, t, Revision::B).unwrap();
    assert!((a.isf[7] - b.isf[7]).abs() / a.isf[7] < 1e-3);
    assert!(p
        .process(
            &m,
            Telemetry {
                sodium_molar: 0.0,
                ..t
            },
            Revision::A
        )
        .is_err());
    m.zone1[0] = f64::NAN;
    assert!(p.process(&m, t, Revision::A).is_err());
}

#[test]
fn fresh_noiseless_population_with_supplied_calibration() {
    let p = Preprocessor::new();
    for rev in [Revision::A, Revision::B] {
        for subject in forward_engine::trd::generate(100, 7).unwrap() {
            let s = &subject.state;
            let mut o = Output::default();
            forward_into(s, rev, &mut o).unwrap();
            let t = Telemetry {
                temperature_c: s.temperature,
                sodium_molar: s.sodium,
                mba_gain: s.mba_gain,
                ..Telemetry::noiseless()
            };
            let inv = p.process(&Measurements::from(&o), t, rev).unwrap();
            assert_eq!(inv.valid_mask, ((1 << 22) - 1) & !(1 << 6));
            for a in 0..22 {
                if a == 6 {
                    continue;
                }
                let relative = (inv.isf[a] - s.isf[a]).abs() / s.isf[a];
                assert!(
                    relative < 1e-3,
                    "{rev:?} {} relative={relative}",
                    ANALYTES[a].name
                );
            }
        }
    }
}

#[test]
fn production_hill_caps_return_flagged_estimates() {
    let p = Preprocessor::new();
    for rev in [Revision::A, Revision::B] {
        let mut s = State::default();
        let df = dilution(s.volume, rev);
        for sp in SPOTS {
            if sp.mode == 2 {
                s.isf[sp.analyte] = sp.ec50 * (0.99f64 / 0.01).powf(1.0 / 1.05) * df
                    / ANALYTES[sp.analyte].molar_conversion;
            }
        }
        let mut o = Output::default();
        forward_into(&s, rev, &mut o).unwrap();
        let m = Measurements::from(&o);
        let inv = p.process(&m, Telemetry::default(), rev).unwrap();
        let exact = p.process(&m, Telemetry::noiseless(), rev).unwrap();
        assert_ne!(inv.warning_mask & WARNING_MODE_B_SATURATED, 0);
        for sp in SPOTS {
            if sp.mode == 2 {
                let expected = sp.ec50 * (0.965f64 / 0.035).powf(1.0 / 1.05) * df
                    / ANALYTES[sp.analyte].molar_conversion;
                assert_ne!(inv.valid_mask & (1 << sp.analyte), 0);
                assert!((inv.isf[sp.analyte] - expected).abs() / expected < 1e-10);
                assert!(
                    (exact.isf[sp.analyte] - s.isf[sp.analyte]).abs() / s.isf[sp.analyte] < 1e-3
                );
            }
        }
    }
}
#[test]
fn rev_b_hb_deadband_precedes_scaling_and_gsh_subtraction() {
    let p = Preprocessor::new();
    let rev = Revision::B;
    let mut s = State {
        isf: [1.0; 22],
        ..State::default()
    };
    let df = dilution(s.volume, rev);
    let threshold = hemoglobin_detection_limit_molar(0.0015);
    for scale in [0.5, 1.5] {
        s.hemolysis = threshold * scale * df / 2.326e-3 * 100.0 / rev.mwco();
        let mut o = Output::default();
        forward_into(&s, rev, &mut o).unwrap();
        let m = Measurements::from(&o);
        let inv = p.process(&m, Telemetry::default(), rev).unwrap();
        let noiseless = p.process(&m, Telemetry::noiseless(), rev).unwrap();
        assert!((noiseless.hemolysis_percent - s.hemolysis).abs() < 1e-8);
        if scale < 1.0 {
            assert_eq!(inv.hemolysis_percent, 0.0);
            assert_ne!(inv.warning_mask & WARNING_HEMOLYSIS_BELOW_LOD, 0);
            // Genuine sub-LOD spillover remains: document this bias, do not hide it.
            let expected = s.isf[3] + s.hemolysis / 100.0 * 760e-6 / ANALYTES[3].molar_conversion;
            assert!((inv.isf[3] - expected).abs() < 1e-7);
        } else {
            assert_eq!(inv.warning_mask & WARNING_HEMOLYSIS_BELOW_LOD, 0);
            assert!((inv.hemolysis_percent - s.hemolysis).abs() < 1e-8);
            assert!((inv.isf[3] - s.isf[3]).abs() < 1e-7);
        }
    }
}
