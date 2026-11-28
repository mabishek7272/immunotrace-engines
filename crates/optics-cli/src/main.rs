mod legacy_main;
use clap::{Parser, ValueEnum};
use forward_engine::{trd, Result};
use optics_core::{dilution, features, Revision, WAVELENGTHS_NM};
use std::{io::Write, path::PathBuf, time::Instant};
#[derive(Clone, Copy, ValueEnum)]
enum Rev {
    A,
    B,
}
#[derive(Clone, Copy, ValueEnum)]
enum Format {
    Jsonl,
    Csv,
}
#[derive(Parser)]
#[command(about = "IT-SYS-TRD-001 canonical 18-spot paired cohort simulator")]
struct Args {
    #[arg(long, value_enum, ignore_case = true, default_value = "a")]
    rev: Rev,
    #[arg(long, default_value_t = 1000)]
    count: usize,
    #[arg(long, default_value_t = 20261125)]
    seed: u64,
    #[arg(long, default_value_t = 4)]
    threads: usize,
    #[arg(long, default_value_t = 1.0)]
    noise: f64,
    #[arg(long, default_value = "spectra.jsonl")]
    output: PathBuf,
    #[arg(long, value_enum, default_value = "jsonl")]
    format: Format,
    #[arg(
        long,
        value_delimiter = ',',
        allow_hyphen_values = true,
        default_value = "-15,90"
    )]
    timepoints: Vec<i32>,
    #[arg(long, default_value_t = 45.0)]
    absorption_minutes: f64,
    #[arg(long, default_value_t = 180.0)]
    clearance_minutes: f64,
    #[arg(long = "curcuminoids-uM", alias = "curcuminoids_uM")]
    curcuminoids_um: Option<f64>,
    #[arg(long = "riboflavin-uM", alias = "riboflavin_uM")]
    riboflavin_um: Option<f64>,
    #[arg(long, alias = "niacin_nad_boost", default_value_t = 1.0)]
    niacin_nad_boost: f64,
    #[arg(long, alias = "lipemia_index")]
    lipemia_index: Option<f64>,
    #[arg(long, alias = "rx_mask")]
    rx_mask: Option<String>,
}
fn main() -> Result<()> {
    if std::env::args().any(|a| {
        [
            "--fixture",
            "--calibration",
            "--write-fixture-calibration",
            "--manifest",
            "--profile",
        ]
        .contains(&a.as_str())
    }) {
        return legacy_main::main();
    }
    let a = Args::parse();
    let rev = match a.rev {
        Rev::A => Revision::A,
        Rev::B => Revision::B,
    };
    let start = Instant::now();
    let profile = trd::TrajectoryConfig {
        timepoints: a.timepoints.clone(),
        absorption_minutes: a.absorption_minutes,
        clearance_minutes: a.clearance_minutes,
        curcuminoids_um: a.curcuminoids_um,
        riboflavin_um: a.riboflavin_um,
        niacin_nad_boost: a.niacin_nad_boost,
        lipemia_index: a.lipemia_index,
        rx_mask: a.rx_mask.clone(),
    };
    let subjects = trd::generate_trajectory(a.count, a.seed, &profile)?;
    let compute = Instant::now();
    let results = trd::simulate(&subjects, rev, a.seed, a.noise, a.threads)?;
    let seconds = compute.elapsed().as_secs_f64();
    let mut file = std::io::BufWriter::new(
        std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&a.output)?,
    );
    let mut pass = 0;
    let mut mae = 0.0;
    for (i, r) in results.iter().enumerate() {
        pass += usize::from(r.output.qc[3]);
        mae += (r.output.estimated_hemolysis - r.subject.state.hemolysis).abs();
        let sers: Vec<&[f64]> = r.output.sers.iter().map(|r| r.as_slice()).collect();
        let f = features(&r.output);
        let row = serde_json::json!({"schema":"IT-SYS-TRD-001/1","fixture_calibration":false,"calibration_basis":"canonical synthetic reference generator","rev":format!("{rev:?}"),
            "trajectory_assumptions":{"absorption_minutes":a.absorption_minutes,"clearance_minutes":a.clearance_minutes},"seed":a.seed,"index":i,"subject":r.subject,"dilution":dilution(r.subject.state.volume,rev),"zone1_ec_uA":r.output.zone1,
            "absorbance":r.output.absorbance,"fluorescence":r.output.fluorescence,"sers":sers,"sers_features":f.as_slice(),
            "estimated_hemolysis_percent":r.output.estimated_hemolysis,"ife_factor_280":r.output.ife,"qc":r.output.qc});
        match a.format {
            Format::Jsonl => {
                serde_json::to_writer(&mut file, &row)?;
                writeln!(file)?;
            }
            Format::Csv => {}
        }
    }
    if let Format::Csv = a.format {
        let mut csv = csv::Writer::from_writer(&mut file);
        let mut headers: Vec<String> = [
            "index",
            "fixture_calibration",
            "rev",
            "pair_id",
            "phenotype",
            "timepoint",
            "volume_ul",
            "hemolysis_pct",
            "qc_pass",
        ]
        .into_iter()
        .map(String::from)
        .collect();
        headers.extend((0..22).map(|a| format!("isf_{a}")));
        headers.extend((0..4).map(|a| format!("ec_{a}")));
        headers.extend((0..25).map(|a| format!("abs_{a}")));
        headers.extend((0..3).map(|a| format!("fluor_{a}")));
        headers.extend((0..18).flat_map(|s| (0..256).map(move |b| format!("sers_{s}_{b}"))));
        csv.write_record(headers)?;
        for (i, r) in results.iter().enumerate() {
            let mut row = vec![
                i.to_string(),
                "false".into(),
                format!("{rev:?}"),
                r.subject.pair_id.to_string(),
                r.subject.phenotype.into(),
                r.subject.timepoint.into(),
                r.subject.state.volume.to_string(),
                r.subject.state.hemolysis.to_string(),
                r.output.qc[3].to_string(),
            ];
            row.extend(
                r.subject
                    .state
                    .isf
                    .iter()
                    .chain(r.output.zone1.iter())
                    .chain(r.output.absorbance.iter())
                    .chain(r.output.fluorescence.iter())
                    .chain(r.output.sers.iter().flatten())
                    .map(ToString::to_string),
            );
            csv.write_record(row)?;
        }
        csv.flush()?;
    }
    file.flush()?;
    let report = serde_json::json!({"schema":"IT-SYS-TRD-001/1","rev":format!("{rev:?}"),"fixture_calibration":false,"count":a.count,"seed":a.seed,"noise":a.noise,"threads":a.threads,
        "compute_seconds":seconds,"spectra_per_second":a.count as f64/seconds,"total_seconds":start.elapsed().as_secs_f64(),
        "qc_pass_percent":100.0*pass as f64/a.count as f64,"hemolysis_mae_percent":mae/a.count as f64,"wavelengths_nm":WAVELENGTHS_NM});
    eprintln!("{report}");
    Ok(())
}
