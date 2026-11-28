#[path = "../examples/support/workbook.rs"]
mod workbook;
use optics_core::*;
fn number(row: &[String], i: usize) -> f64 {
    row[i].parse().unwrap()
}
fn col(sheet: &workbook::Sheet, name: &str) -> usize {
    sheet.rows[0].iter().position(|s| s == name).unwrap()
}
#[test]
fn six_sheet_reference_parity() {
    let root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..");
    let sheets = workbook::read(
        &root.join("Data/immunotrace_dataset_v1_0/IMMUNOTRACE_RevA_12000_Spectra.xlsx"),
    )
    .unwrap();
    assert_eq!(sheets.len(), 6);
    assert!(sheets.iter().all(|s| s.formulas == 0));
    let sheet = |name: &str| sheets.iter().find(|s| s.name == name).unwrap();
    let registry = sheet("Biomarker_Registry_TRDv1");
    for (a, row) in ANALYTES.iter().zip(&registry.rows[1..]) {
        assert_eq!(a.name, row[1]);
        assert_eq!(a.healthy_plasma, [number(row, 8), number(row, 9)]);
    }
    for sp in SPOTS {
        let row = &registry.rows[sp.analyte + 1];
        assert_eq!(sp.shift, number(row, 12));
        assert_eq!(sp.reference, number(row, 13));
        assert!((sp.kd - number(row, 14)).abs() < 1e-20);
    }
    let meta = sheet("Metadata_22_Analytes");
    let optics = sheet("Zone1_EC_Stage1_Optics");
    let peaks = sheet("Stage2_18Spot_SERS_Peaks");
    assert_eq!(meta.rows.len(), 12001);
    assert_eq!(optics.rows.len(), 12001);
    assert_eq!(peaks.rows.len(), 12001);
    let mut passes = 0;
    let mut mae = 0.0;
    let mut ec_sq = [0.0; 4];
    let mut ec_sum = [0.0; 4];
    for (m, o) in meta.rows[1..].iter().zip(&optics.rows[1..]) {
        assert_eq!(m[0], o[0]);
        let df = number(m, col(meta, "true_df"));
        let hemo = number(m, col(meta, "true_hemolysis_pct"));
        let estimate = number(m, col(meta, "est_hemolysis_pct"));
        let temp = number(m, col(meta, "chamber_temp_c"));
        mae += (hemo - estimate).abs();
        let pass =
            m[col(meta, "qc_overall_pass")] == "1" || m[col(meta, "qc_overall_pass")] == "True";
        passes += usize::from(pass);
        let a280 = number(o, 10);
        assert!((a280 - number(m, col(meta, "a280_total"))).abs() < 6e-5);
        let ife = number(m, col(meta, "ife_factor_280"));
        assert!((10.0f64.powf(0.5 * a280) - ife).abs() < 0.003 + ife * 0.0001);
        for a in 0..4 {
            let c = number(m, col(meta, &format!("isf_{}", ANALYTES[a].name)))
                * ANALYTES[a].molar_conversion
                / df
                + if a == 3 {
                    hemo / 100.0 * 760e-6 / df
                } else {
                    0.0
                };
            let expected = (c * [4200.0, 5800.0, 3900.0, 1.45e6][a] + [0.08, 0.06, 0.04, 0.05][a])
                * (1.0 + 0.018 * (temp - 37.0));
            let residual = number(o, 5 + a) - expected;
            ec_sum[a] += residual;
            ec_sq[a] += residual * residual;
        }
    }
    let audit = sheet("Executive_Audit_Summary");
    let metric = |name: &str| {
        number(
            audit
                .rows
                .iter()
                .find(|r| r.first().is_some_and(|s| s == name))
                .unwrap(),
            1,
        )
    };
    assert!((100.0 * passes as f64 / 12000.0 - metric("QC Overall Pass Rate (%)")).abs() < 0.011);
    assert!((mae / 12000.0 - metric("2-Col OMLC Hemolysis Unmixing MAE (%)")).abs() < 0.0006);
    for a in 0..4 {
        assert!((ec_sum[a] / 12000.0).abs() < 0.001);
        assert!(((ec_sq[a] / 12000.0).sqrt() - 0.012).abs() < 0.001);
    }
    // Recompute features from the workbook's rounded raw spectra, not regenerated spectra.
    let raw = sheet("Sample_Raw_SERS_256bins");
    assert_eq!(raw.rows.len(), 361);
    for rows in raw.rows[1..].as_chunks::<18>().0 {
        let sample = number(&rows[0], 0) as usize;
        let mut out = Output::default();
        for row in rows {
            let s = number(row, 4) as usize - 1;
            for (b, value) in out.sers[s].iter_mut().enumerate() {
                *value = number(row, 6 + b);
            }
        }
        let f = features(&out);
        let expected = &peaks.rows[sample + 1];
        assert_eq!(number(expected, 0) as usize, sample);
        for (j, value) in f.iter().enumerate() {
            assert!(
                (value - number(expected, 5 + j)).abs() < 0.002,
                "sample {sample} feature {j}: {value} vs {}",
                number(expected, 5 + j)
            );
        }
    }
}
#[test]
fn synthesized_population_matches_reference_qc_statistics() {
    let subjects = forward_engine::trd::generate(6000, 20261125).unwrap();
    let mut pass = 0;
    let mut mae = 0.0;
    for chunk in subjects.chunks(200) {
        for r in forward_engine::trd::simulate(chunk, Revision::A, 99, 1.0, 4).unwrap() {
            pass += usize::from(r.output.qc[3]);
            mae += (r.output.estimated_hemolysis - r.subject.state.hemolysis).abs();
        }
    }
    let rate = 100.0 * pass as f64 / 6000.0;
    let mae = mae / 6000.0;
    eprintln!("Fresh ChaCha cohort QC={rate:.4}% OMLC MAE={mae:.6}%");
    // Independent RNG populations: 2 percentage points exceeds five binomial SE.
    assert!((rate - 80.8).abs() < 2.0, "QC {rate}");
    assert!((mae - 0.015).abs() < 0.006, "MAE {mae}");
}
