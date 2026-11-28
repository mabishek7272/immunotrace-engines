use std::{env, fs, io::Read, path::PathBuf};
fn main() {
    generate_header();

    let root = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join("../../..");
    let registry = root.join("Data/immunotrace_dataset_v1_0/dataset_card_audit.json");
    let spectral = root.join("R&D doc/IMMUNOTRACE Spectral Parameter Library.docx");
    for p in [&registry, &spectral] {
        println!("cargo:rerun-if-changed={}", p.display());
    }
    let data: serde_json::Value =
        serde_json::from_slice(&fs::read(registry).expect("missing source registry")).unwrap();
    let rows = data["biomarker_registry"].as_array().unwrap();
    assert_eq!(rows.len(), 22, "registry must contain exactly 22 analytes");
    let wave: Vec<f64> = data["wavelength_grid_nm"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_f64().unwrap())
        .collect();
    assert_eq!(wave.len(), 25);
    assert!(wave.windows(2).all(|v| v[0] < v[1]));
    let mut out = format!(
        "pub const WAVELENGTHS_NM: [f64;25] = {wave:?};\npub const ANALYTES: [Analyte;22] = [\n"
    );
    let mut spots = [None; 14];
    for (i, r) in rows.iter().enumerate() {
        assert_eq!(r["index"].as_u64().unwrap() as usize, i);
        let number = |k: &str| {
            let n = r[k].as_f64().unwrap();
            assert!(n.is_finite() && n >= 0.0);
            n
        };
        let low = number("healthy_plasma_low");
        let high = number("healthy_plasma_high");
        assert!(low <= high);
        out += &format!("Analyte {{ name: {:?}, unit: {:?}, molar_conversion: {:?}, partition: {:?}, healthy_plasma: [{low:?},{high:?}] }},\n",
            r["name"].as_str().unwrap(),r["unit"].as_str().unwrap(),number("molar_conv_from_unit"),number("isf_plasma_ratio"));
        if let Some(s) = r["sers_spot_idx"].as_u64() {
            if s < 14 {
                let kd = number("kd_molar");
                assert!(kd > 0.0);
                assert!(spots[s as usize].is_none(), "duplicate active spot");
                spots[s as usize] = Some((i, kd, number("reporter_shift_cm1")));
            }
        }
    }
    out += "];\npub const ACTIVE_SPOTS: [Binding;14] = [\n";
    for s in spots {
        let (i, kd, shift) = s.expect("missing active spot");
        out += &format!(
            "Binding {{ analyte: {i}, kd: Molar({kd:?}), shift: Wavenumber({shift:?}) }},\n"
        );
    }
    out += "];\n";
    let mut zip = zip::ZipArchive::new(fs::File::open(spectral).unwrap()).unwrap();
    let mut xml = String::new();
    zip.by_name("word/document.xml")
        .unwrap()
        .read_to_string(&mut xml)
        .unwrap();
    let doc = roxmltree::Document::parse(&xml).unwrap();
    let tables: Vec<Vec<Vec<String>>> = doc
        .descendants()
        .filter(|n| {
            n.has_tag_name((
                "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
                "tbl",
            ))
        })
        .map(|table| {
            table
                .children()
                .filter(|n| n.tag_name().name() == "tr")
                .map(|row| {
                    row.children()
                        .filter(|n| n.tag_name().name() == "tc")
                        .map(|cell| {
                            cell.descendants()
                                .filter(|n| n.tag_name().name() == "t")
                                .filter(|n| {
                                    !n.ancestors()
                                        .find(|a| a.tag_name().name() == "r")
                                        .is_some_and(|r| {
                                            r.descendants().any(|v| {
                                                v.tag_name().name() == "vertAlign"
                                                    && v.attributes()
                                                        .any(|a| a.value() == "superscript")
                                            })
                                        })
                                })
                                .filter_map(|n| n.text())
                                .collect::<String>()
                        })
                        .collect()
                })
                .collect()
        })
        .collect();
    let table = tables
        .iter()
        .find(|t| {
            t.first()
                .is_some_and(|r| r.first().is_some_and(|c| c.contains("Wavelength")))
        })
        .expect("Hb table not found");
    let mut hb = [[0.0; 2]; 25];
    for (i, w) in wave.iter().enumerate() {
        let row = table
            .iter()
            .find(|r| r[0].trim().parse::<f64>().ok() == Some(*w))
            .expect("missing Hb wavelength");
        for j in 0..2 {
            hb[i][j] = row[j + 1]
                .replace(',', "")
                .parse()
                .expect("invalid Hb coefficient");
        }
    }
    out += &format!("pub const HB_EXTINCTION: [[f64;2];25] = {hb:?};\n");
    // Only unambiguous on-grid native-analyte peak values. Unknown cells remain None.
    let mut sparse = [[None::<f64>; 22]; 25];
    for (label, name, wavelength, prefix) in [
        ("4. Uric Acid", "Uric_Acid", 293.0, "293 nm:"),
        ("5. L-Tryptophan", "Tryptophan", 280.0, "280 nm:"),
    ] {
        let row = tables
            .iter()
            .flatten()
            .find(|r| {
                r.first().is_some_and(|c| c.starts_with(label))
                    && r.get(1).is_some_and(|c| c.contains(prefix))
            })
            .expect("missing analyte extinction row");
        let text = row[1]
            .split_once(prefix)
            .expect("changed spectral source layout")
            .1
            .trim_start();
        let token: String = text
            .chars()
            .take_while(|c| c.is_ascii_digit() || *c == ',' || *c == '.')
            .collect();
        let value: f64 = token
            .replace(',', "")
            .parse()
            .expect("invalid source epsilon");
        assert!(value.is_finite() && value > 0.0);
        let a = rows
            .iter()
            .position(|r| r["name"].as_str() == Some(name))
            .unwrap();
        let w = wave.iter().position(|v| *v == wavelength).unwrap();
        sparse[w][a] = Some(value);
    }
    out += &format!("pub const KNOWN_ANALYTE_EPSILON: [[Option<f64>;22];25] = {sparse:?};\n");
    build_trd(&root, rows);
    fs::write(
        PathBuf::from(env::var("OUT_DIR").unwrap()).join("curated.rs"),
        out,
    )
    .unwrap();
}

fn build_trd(root: &std::path::Path, rows: &[serde_json::Value]) {
    let path=root.join("immunotrace-optics-engine/sources/immunotrace_10_000_multi_wavelength_spectral_dataset_generator_trd_v1_0.py");
    println!("cargo:rerun-if-changed={}", path.display());
    let source = fs::read_to_string(path).unwrap();
    let mut code = String::from("pub const SPOTS: [Spot;15] = [\n");
    for r in &rows[7..] {
        let mode = match r["sers_mode"].as_str().unwrap() {
            "MODE_A_HAIRPIN" => 0,
            "MODE_A_DUAL_SITE" => 1,
            "MODE_B_SANDWICH" => 2,
            _ => panic!("unknown mode"),
        };
        let reporter = match r["reporter"].as_str().unwrap() {
            "4-MBA" => 0,
            "DTNB" => 1,
            "MGITC" => 2,
            _ => panic!("unknown reporter"),
        };
        code+=&format!("Spot {{analyte:{},kd:{:?},kon:{:?},koff:{:?},ec50:{:?},mode:{mode},reporter:{reporter},shift:{:?},reference:{:?}}},\n",
            r["index"].as_u64().unwrap(),r["kd_molar"].as_f64().unwrap(),r["kon_m_s"].as_f64().unwrap(),r["koff_s"].as_f64().unwrap(),r["ec50_molar"].as_f64().unwrap_or(0.0),r["reporter_shift_cm1"].as_f64().unwrap(),r["ref_shift_cm1"].as_f64().unwrap());
    }
    code += "];\npub const GAUSSIANS: [&[[f64;3]];8] = [\n";
    for name in [
        "eps_hsa",
        "eps_uric",
        "eps_trp",
        "eps_bili",
        "eps_carot",
        "eps_ribo",
        "eps_curc",
        "abs_water_37c",
    ] {
        let start = source.split_once(&format!("self.{name} =")).unwrap().1;
        let end = start.find("\n        self.").unwrap_or(start.len());
        let block = &start[..end];
        let mut profiles = Vec::new();
        for p in block.split("self._gauss(wl, ").skip(1) {
            let (params, tail) = p.split_once(')').unwrap();
            let v: Vec<f64> = params
                .split(',')
                .map(|n| n.trim().parse().unwrap())
                .collect();
            let factor: String = tail
                .trim_start()
                .strip_prefix('*')
                .unwrap()
                .trim_start()
                .chars()
                .take_while(|c| c.is_ascii_digit() || matches!(c, '.' | 'e' | '-' | '+'))
                .collect();
            profiles.push([v[0], v[1], factor.parse::<f64>().unwrap()]);
        }
        assert!(!profiles.is_empty(), "missing Gaussian source {name}");
        code += &format!("&{profiles:?},\n");
    }
    code += "];\n";
    // Python dictionary has JSON-compatible string/numeric literals and one trailing comma.
    let block = source
        .split_once("PHENOTYPE_PROBS: Dict[str, float] = {")
        .unwrap()
        .1
        .split_once('}')
        .unwrap()
        .0;
    code += "pub const PHENOTYPES: [(&str,f64);10] = [\n";
    let mut count = 0;
    for line in block.lines().filter(|s| s.contains(':')) {
        let (name, p) = line.trim().split_once(':').unwrap();
        let p: f64 = p.trim().trim_end_matches(',').parse().unwrap();
        code += &format!("({name},{p:?}),\n");
        count += 1;
    }
    assert_eq!(count, 10);
    code += "];\n";
    fs::write(
        PathBuf::from(env::var("OUT_DIR").unwrap()).join("trd_constants.rs"),
        code,
    )
    .unwrap();
}

fn generate_header() {
    let header = r#"/* Generated by optics-core/build.rs. ABI version 2. */
#ifndef IMMUNOTRACE_OPTICS_H
#define IMMUNOTRACE_OPTICS_H
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {
 double zone1[4], absorbance[25], fluorescence[3], sers[18][256];
} ImtMeasurements;
typedef struct {
 double temperature_c, sodium_molar, mba_gain, spike_threshold;
 double detector_noise_sigma_au;
} ImtTelemetry;
typedef struct {
 double isf[22], plasma[22];
 uint32_t valid_mask, qc_mask, warning_mask;
 double dilution, volume_ul, hemolysis_percent, homa_ir, kyn_trp_x100;
 double curc_dil_molar, lipemia, optical_residual_rms;
 double corrected_fluorescence[3];
 double fouling_amplitude;
} ImtInversion;
/* Allocate once: size() bytes aligned to alignment(), in static/arena memory.
 * init requires a task stack large enough for construction; avoid ISR context.
 * No heap allocation is performed by these functions.
 * revision: 0 Rev A, 1 Rev B.
 * Measurements: EC uA, absorbance AU, fluorescence/SERS source relative units.
 * Output isf/plasma: native registry units. validity bit 6 (TAC) always clear.
 * qc bits: 0 bubble pass, 1 hemolysis pass, 2 volume pass.
 * warning bits: 0 TAC unidentifiable, 1 invalid/unavailable spot, 2 QC rejection,
 * 3 bounded Mode B saturation, 4 Rev B Hb below LOD, 5 bounded Mode B floor.
 * telemetry: measured temperature, calibrated sodium M, calibrated MBA gain,
 * positive spike threshold in SERS units (default 0.08),
 * independent detector_noise_sigma_au (default 0.0015 AU). Zero is a noiseless
 * diagnostic declaration: it disables Hb deadband and Hill regularization.
 * Pointers must be valid, aligned, initialized and non-overlapping.
 * Return: 0 success (inspect validity/QC); -1 null/alignment;
 * -2 invalid revision; -3 invalid measurement/telemetry or sodium inversion.
 * Output unchanged for -1/-2; zeroed with warning bit 0 for -3.
 */
size_t immunotrace_preprocessor_size(void);
size_t immunotrace_preprocessor_alignment(void);
int32_t immunotrace_preprocessor_init(void *workspace);
int32_t immunotrace_preprocess_sample(const void *workspace,
 const ImtMeasurements *input, const ImtTelemetry *telemetry,
 uint32_t revision, ImtInversion *output);
#ifdef __cplusplus
}
#endif
#endif
"#;
    fs::write(
        PathBuf::from(env::var("OUT_DIR").unwrap()).join("immunotrace_optics.h"),
        header,
    )
    .unwrap();
    // Publish the same generated header for C consumers without a Cargo OUT_DIR.
    let path = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap())
        .join("../../include/immunotrace_optics.h");
    if fs::read_to_string(&path).ok().as_deref() != Some(header) {
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(path, header).unwrap();
    }
}
