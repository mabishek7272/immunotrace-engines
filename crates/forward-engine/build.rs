// Transpile only the audited scalar phenotype assignment subset; unsupported syntax fails build.
use std::{env, fs, path::PathBuf};
fn expression(s: &str) -> String {
    let mut s = s.trim().to_string();
    if s.starts_with("float(") && s.ends_with(')') {
        s = s[6..s.len() - 1].into();
    }
    if s.starts_with("str(") && s.ends_with(')') {
        s = s[4..s.len() - 1].into();
    }
    if let Some((yes, rest)) = s.split_once(" if ") {
        let (condition, no) = rest.split_once(" else ").expect("conditional syntax");
        return format!(
            "if {} {{ {} }} else {{ {} }}",
            expression(condition),
            expression(yes),
            expression(no)
        );
    }
    s = s
        .replace("rng.uniform(", "uniform(rng,")
        .replace("pre.copy()", "*pre")
        .replace("is_male[p_i]", "male");
    if s.starts_with("rng.choice(") {
        return "[\"EXERCISE_MYOKINE\",\"ACUTE_TRAUMA_FEVER\",\"TOCILIZUMAB_RX\",\"PREDNISOLONE_RX\"][rng.gen_range(0..4)]".into();
    }
    assert!(
        !s.contains("rng.") && !s.contains(".copy") && !s.contains("np."),
        "unsupported expression {s}"
    );
    s
}
fn main() {
    let p = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join(
        "../../sources/immunotrace_10_000_multi_wavelength_spectral_dataset_generator_trd_v1_0.py",
    );
    println!("cargo:rerun-if-changed={}", p.display());
    let source = fs::read_to_string(p).unwrap();
    let block = source
        .split_once("        pre = pre_base[p_i].copy()")
        .unwrap()
        .1
        .split_once("        idx_pre =")
        .unwrap()
        .0;
    let mut code=String::from("fn apply_phenotype(pre:&mut [f64;22],ph:&str,male:bool,rng:&mut ChaCha8Rng)->([f64;22], &'static str, f64, &'static str, f64, f64) {\nlet mut post; let mut meal_name; let mut burden; let mut rx_flag; let mut post_curc; let mut post_lip;\n");
    let mut levels = Vec::new();
    for raw in block.lines() {
        let line = raw.split('#').next().unwrap().trim();
        if line.is_empty() {
            continue;
        }
        let indent = raw.len() - raw.trim_start().len();
        while levels.last().is_some_and(|i| *i >= indent) {
            code += "}\n";
            levels.pop();
        }
        if line.ends_with(':') {
            let cond = if let Some(s) = line.strip_prefix("elif ") {
                format!("else if {}", expression(s.trim_end_matches(':')))
            } else if let Some(s) = line.strip_prefix("if ") {
                format!("if {}", expression(s.trim_end_matches(':')))
            } else {
                panic!("unsupported branch {line}")
            };
            code += &format!("{cond} {{\n");
            levels.push(indent);
        } else {
            let (left, right) = line.split_once(" = ").expect("assignment");
            assert!(
                left.starts_with("pre[")
                    || left.starts_with("post[")
                    || [
                        "post",
                        "meal_name",
                        "burden",
                        "rx_flag",
                        "post_curc",
                        "post_lip",
                        "sub_type"
                    ]
                    .contains(&left),
                "unknown assignment {left}"
            );
            code += &format!(
                "{}{left} = {};\n",
                if left == "sub_type" { "let " } else { "" },
                expression(right)
            );
        }
    }
    for _ in levels {
        code += "}\n";
    }
    code += "(post,meal_name,burden,rx_flag,post_curc,post_lip)\n}";
    fs::write(
        PathBuf::from(env::var("OUT_DIR").unwrap()).join("cohort_body.rs"),
        code,
    )
    .unwrap();
}
