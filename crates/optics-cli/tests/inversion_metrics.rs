#[path = "../examples/support/inversion_metrics.rs"]
mod inversion_metrics;
use inversion_metrics::Metrics;
use optics_core::preprocess::Inversion;
#[test]
fn subset_statistics_and_empty_slots() {
    let mut full = Metrics::default();
    let mut qc = Metrics::default();
    let inv = Inversion {
        valid_mask: 1,
        isf: [2.0; 22],
        ..Inversion::default()
    };
    full.add(&inv, &[1.0; 22]);
    full.add(&inv, &[3.0; 22]);
    qc.add(&inv, &[1.0; 22]);
    let f = full.json(2);
    let q = qc.json(1);
    assert_eq!(f[0]["valid_count"], 2);
    assert_eq!(f[0]["rmse"], 1.0);
    assert_eq!(f[0]["mae"], 1.0);
    assert_eq!(f[0]["r_squared"], 0.0);
    assert_eq!(q[0]["valid_count"], 1);
    assert_eq!(q[0]["rmse"], 1.0);
    assert!(q[0]["r_squared"].is_null());
    assert_eq!(f[6]["unavailable_count"], 2);
    assert!(f[6]["rmse"].is_null());
    assert!(Metrics::default().json(0)[0]["mae"].is_null());
}
