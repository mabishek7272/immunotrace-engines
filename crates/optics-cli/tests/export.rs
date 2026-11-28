use std::{path::PathBuf, process::Command};
fn run(format: &str) -> PathBuf {
    let path = std::env::temp_dir().join(format!("imt007-{}-{format}", std::process::id()));
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../Data/immunotrace_dataset_v1_0/metadata_manifest.csv");
    let result = Command::new(env!("CARGO_BIN_EXE_optics-cli"))
        .args([
            "--fixture",
            "--count",
            "2",
            "--threads",
            "2",
            "--format",
            format,
            "--output",
        ])
        .arg(&path)
        .arg("--manifest")
        .arg(manifest)
        .output()
        .unwrap();
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    path
}
#[test]
fn jsonl_export_shapes_units_and_fixture_label() {
    let path = run("jsonl");
    let text = std::fs::read_to_string(&path).unwrap();
    assert_eq!(text.lines().count(), 2);
    for line in text.lines() {
        let v: serde_json::Value = serde_json::from_str(line).unwrap();
        assert_eq!(v["fixture_calibration"], true);
        assert_eq!(v["isf_molar"].as_array().unwrap().len(), 22);
        assert_eq!(v["absorbance"].as_array().unwrap().len(), 25);
        assert_eq!(v["transmission"].as_array().unwrap().len(), 25);
        assert_eq!(v["fluorescence"].as_array().unwrap().len(), 3);
        let spots = v["sers"].as_array().unwrap();
        assert_eq!(spots.len(), 16);
        for s in spots {
            assert_eq!(s.as_array().unwrap().len(), 256);
        }
    }
    std::fs::remove_file(path).unwrap();
}
#[test]
fn csv_export_full_width() {
    let path = run("csv");
    let mut reader = csv::Reader::from_path(&path).unwrap();
    assert_eq!(
        reader.headers().unwrap().len(),
        9 + 22 + 25 + 25 + 3 + 16 * 256
    );
    assert_eq!(
        reader
            .records()
            .collect::<Result<Vec<_>, _>>()
            .unwrap()
            .len(),
        2
    );
    std::fs::remove_file(path).unwrap();
}
#[test]
fn invalid_pair_count_fails_without_creating_output() {
    let result = Command::new(env!("CARGO_BIN_EXE_optics-cli"))
        .args(["--count", "3"])
        .output()
        .unwrap();
    assert!(!result.status.success());
    assert!(String::from_utf8_lossy(&result.stderr).contains("positive even"));
}

#[test]
fn canonical_revision_exports_are_not_fixtures() {
    for rev in ["A", "B"] {
        let path = std::env::temp_dir().join(format!(
            "imt007-canonical-{}-{rev}.jsonl",
            std::process::id()
        ));
        let result = Command::new(env!("CARGO_BIN_EXE_optics-cli"))
            .args(["--rev", rev, "--count", "2", "--noise", "0", "--output"])
            .arg(&path)
            .output()
            .unwrap();
        assert!(
            result.status.success(),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        let text = std::fs::read_to_string(&path).unwrap();
        for line in text.lines() {
            let v: serde_json::Value = serde_json::from_str(line).unwrap();
            assert_eq!(v["fixture_calibration"], false);
            assert_eq!(v["rev"], rev);
            assert_eq!(v["sers"].as_array().unwrap().len(), 18);
            assert_eq!(v["zone1_ec_uA"].as_array().unwrap().len(), 4);
        }
        std::fs::remove_file(path).unwrap();
    }
}
