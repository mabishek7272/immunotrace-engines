#[path = "support/inversion_metrics.rs"]
mod inversion_metrics;
use forward_engine::trd;
use inversion_metrics::Metrics;
use optics_core::{preprocess::*, *};
use std::time::Instant;
fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let p = Preprocessor::new();
    let subjects = trd::generate(12000, 20261125)?;
    let mut revisions = Vec::new();
    for rev in [Revision::A, Revision::B] {
        let mut full = Metrics::default();
        let mut qc_metrics = Metrics::default();
        let (mut saturated, mut floor, mut hb_suppressed) = (0usize, 0usize, 0usize);
        let mut failures = 0;
        let mut qc = 0;
        let mut seconds = 0.0;
        let mut max_seconds = 0.0f64;
        let mut volume_mae = 0.0;
        let mut hemo_mae = 0.0;
        let mut returned = 0;
        // Simulate once so the per-index random streams match full-batch export.
        let simulated = trd::simulate(&subjects, rev, 20261125, 1.0, 4)?;
        for r in simulated {
            let m = Measurements::from(&r.output);
            // Only measured chamber temperature is passed from acquisition.
            // Sodium 0.140 M and MBA 1.0 are explicit nominal assumptions.
            let t = Telemetry {
                temperature_c: r.subject.state.temperature,
                ..Telemetry::default()
            };
            let start = Instant::now();
            let result = p.process(&m, t, rev);
            let elapsed = start.elapsed().as_secs_f64();
            seconds += elapsed;
            max_seconds = max_seconds.max(elapsed);
            let Ok(inv) = result else {
                failures += 1;
                continue;
            };
            returned += 1;
            qc += usize::from(inv.qc_mask == 7);
            volume_mae += (inv.volume_ul - r.subject.state.volume).abs();
            hemo_mae += (inv.hemolysis_percent - r.subject.state.hemolysis).abs();
            saturated += usize::from(inv.warning_mask & WARNING_MODE_B_SATURATED != 0);
            floor += usize::from(inv.warning_mask & WARNING_MODE_B_BELOW_FLOOR != 0);
            hb_suppressed += usize::from(inv.warning_mask & WARNING_HEMOLYSIS_BELOW_LOD != 0);
            full.add(&inv, &r.subject.state.isf);
            if inv.qc_mask == 7 {
                qc_metrics.add(&inv, &r.subject.state.isf);
            }
        }
        let analytes = full.json(12000);
        revisions.push(serde_json::json!({"revision":format!("{rev:?}"),"spectra":12000,"failed_samples":failures,"returned_samples":returned,
            "qc_pass_count":qc,"qc_pass_percent":100.0*qc as f64/12000.0,
            "mode_b_saturated_samples":saturated,"mode_b_floor_samples":floor,"rev_b_hb_below_lod_samples":hb_suppressed,
            "qc_filtered":{"selection":"inverse qc_mask==7: estimated volume>=1.5uL, estimated hemolysis<1%, measured A970>=0.145AU",
                "spectra":qc,"analytes":qc_metrics.json(qc)},"preprocess_seconds":seconds,"mean_ms":seconds/12000.0*1000.0,"max_ms":max_seconds*1000.0,
            "volume_mae_ul":volume_mae/returned as f64,"hemolysis_mae_percent":hemo_mae/returned as f64,"analytes":analytes}));
    }
    let report = serde_json::json!({"schema_version":2,
        "regularization":{"mode_b_min_signal":MODE_B_MIN_SIGNAL,"mode_b_max_signal":MODE_B_MAX_SIGNAL,
            "detector_noise_sigma_au":0.0015,"rev_b_hb_detection_limit_molar":hemoglobin_detection_limit_molar(0.0015),
            "rev_b_sigma_multiplier":2.5,"noiseless_diagnostic":"Telemetry::noiseless disables noise regularization"},
        "seed":20261125,"noise":1.0,"platform":std::env::consts::ARCH,
        "telemetry_assumptions":{"sodium_molar":0.140,"mba_gain":1.0,"temperature":"acquired chamber telemetry"},
        "scope":"synthetic measured-channel inversion; no truth volume, hemolysis or chromophore inputs",
        "tac":"not identifiable; absent from canonical measurements; null metrics",
        "embedded_under_50ms":"unverified_on_ESP32_S3","revisions":revisions});
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../verification/inversion_benchmark.json");
    std::fs::write(path, serde_json::to_vec_pretty(&report)?)?;
    println!("{}",serde_json::to_string_pretty(&report["revisions"].as_array().unwrap().iter().map(|r|serde_json::json!({"rev":r["revision"],"mean_ms":r["mean_ms"],"max_ms":r["max_ms"],"failed":r["failed_samples"]})).collect::<Vec<_>>())?);
    Ok(())
}
