use forward_engine::trd;
use optics_core::*;
#[test]
fn source_reference_vectors_rev_a_and_b() {
    let vectors: serde_json::Value =
        serde_json::from_str(include_str!("../../../verification/reference-vectors.json")).unwrap();
    for revcase in vectors.as_array().unwrap() {
        let rev = if revcase["rev"] == "A" {
            Revision::A
        } else {
            Revision::B
        };
        for i in 0..3 {
            let state = State {
                isf: serde_json::from_value(revcase["isf"][i].clone()).unwrap(),
                curcuminoids_um: revcase["curc"][i].as_f64().unwrap(),
                lipemia: revcase["lipemia"][i].as_f64().unwrap(),
                volume: (0.8f64.exp() as f32) as f64,
                hemolysis: 0.12,
                ..State::default()
            };
            let mut out = Output::default();
            forward_into(&state, rev, &mut out).unwrap();
            let reference = &revcase["outputs"];
            for (key, actual) in [
                ("zone1_ec_uA", out.zone1.as_slice()),
                ("stage1_abs_25ch", out.absorbance.as_slice()),
                ("stage1_fluor_3ch", out.fluorescence.as_slice()),
            ] {
                for (j, v) in actual.iter().enumerate() {
                    let expected = reference[key][i][j].as_f64().unwrap();
                    assert!(
                        (v - expected).abs() < 3e-6 + expected.abs() * 2e-6,
                        "{rev:?} {key} {i}/{j}: {v} vs {expected}"
                    );
                }
            }
            for s in 0..18 {
                for b in 0..256 {
                    let expected = reference["stage2_sers_18x256"][i][s][b].as_f64().unwrap();
                    assert!(
                        (out.sers[s][b] - expected).abs() < 3e-6,
                        "SERS {rev:?} {i}/{s}/{b}"
                    );
                }
            }
            assert!(
                (out.estimated_hemolysis
                    - reference["est_hemolysis_pct"][i].as_f64().unwrap() / rev.mwco())
                .abs()
                    < 1e-6
            );
        }
    }
}
#[test]
fn fresh_pairs_and_thread_reproducibility() {
    let subjects = trd::generate(100, 20261125).unwrap();
    for pair in subjects.as_chunks::<2>().0 {
        assert_eq!(pair[0].patient_id, pair[1].patient_id);
        assert_eq!(pair[0].pair_id, pair[1].pair_id);
        assert_eq!(pair[0].timepoint, "PRE_MEAL");
        assert_eq!(pair[1].timepoint, "POST_MEAL_90M");
        if pair[0].phenotype.starts_with("PCOS") {
            assert_eq!(pair[0].sex, "F");
        }
    }
    let a = trd::simulate(&subjects, Revision::A, 12, 1.0, 1).unwrap();
    let b = trd::simulate(&subjects, Revision::A, 12, 1.0, 4).unwrap();
    for (a, b) in a.iter().zip(b) {
        assert_eq!(a.output, b.output);
    }
    assert!(trd::generate(3, 1).is_err());
}
#[test]
fn kinetic_and_revision_invariants() {
    assert_eq!(kinetic(1e-9, 1e-9, 1e5, 1e-4, 0.0), 0.0);
    assert!(kinetic(1e-9, 1e-9, 1e5, 1e-4, 40.0) < 0.5);
    assert!(ef(2.0) < ef(0.5));
    assert_eq!(SPOTS.len(), 15);
    for s in SPOTS {
        if s.reporter == 1 {
            assert_eq!(s.reference, 630.0);
        } else {
            assert_eq!(s.reference, 718.0);
        }
    }
    assert_eq!(dilution(2.0, Revision::A), 10.0);
    assert_eq!(dilution(2.0, Revision::B), 5.0);
    let mut s = State::default();
    let mut a = Output::default();
    let mut b = Output::default();
    forward_into(&s, Revision::A, &mut a).unwrap();
    forward_into(&s, Revision::B, &mut b).unwrap();
    assert!(b.absorbance[1] < a.absorbance[1]);
    s.curcuminoids_um = 2.0;
    forward_into(&s, Revision::A, &mut b).unwrap();
    assert!(b.fluorescence[0] < a.fluorescence[0]);
}
