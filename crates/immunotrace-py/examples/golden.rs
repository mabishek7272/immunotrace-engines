use optics_core::{preprocess::*, *};
use serde_json::json;
fn main() {
    let mut rows = Vec::new();
    for rev in [Revision::A, Revision::B] {
        let subjects = forward_engine::trd::generate(2, 20261125).unwrap();
        let data = forward_engine::trd::simulate(&subjects, rev, 20261125, 1.0, 4).unwrap();
        let p = Preprocessor::new();
        for sample in data {
            let round = |x: f64| x as f32 as f64;
            let m = Measurements {
                zone1: sample.output.zone1.map(round),
                absorbance: sample.output.absorbance.map(round),
                fluorescence: sample.output.fluorescence.map(round),
                sers: sample.output.sers.map(|s| s.map(round)),
            };
            let o = p
                .process(
                    &m,
                    Telemetry {
                        temperature_c: round(sample.subject.state.temperature),
                        detector_noise_sigma_au: round(0.0015),
                        ..Telemetry::default()
                    },
                    rev,
                )
                .unwrap();
            rows.push(json!({"rev":if rev==Revision::A{"A"}else{"B"},"zone1_ec":m.zone1,"stage1_abs":m.absorbance,"stage1_fluor":m.fluorescence,"stage2_sers_raw":m.sers.iter().map(|s|s.to_vec()).collect::<Vec<_>>(),"chamber_temp_c":sample.subject.state.temperature as f32,"expected":o.isf.map(|x|x as f32),"valid":o.valid_mask,"qc":o.qc_mask}));
        }
    }
    println!("{}", json!(rows));
}
