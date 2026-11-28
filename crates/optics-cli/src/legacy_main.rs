use clap::{Parser, ValueEnum};
use forward_engine::*;
use optics_core::legacy::*;
use std::{io::Write, path::PathBuf, time::Instant};
#[derive(Clone, ValueEnum)]
enum Format {
    Jsonl,
    Csv,
}
#[derive(Parser)]
#[command(
    about = "IMT-007 16-spot forward engine; calibration required except explicit fixture verification"
)]
struct Args {
    #[arg(
        long,
        default_value = "../Data/immunotrace_dataset_v1_0/metadata_manifest.csv"
    )]
    manifest: PathBuf,
    #[arg(long)]
    calibration: Option<PathBuf>,
    #[arg(long, conflicts_with = "calibration")]
    fixture: bool,
    #[arg(long)]
    write_fixture_calibration: Option<PathBuf>,
    #[arg(long)]
    profile: Option<PathBuf>,
    #[arg(long, value_delimiter = ',')]
    cohorts: Vec<String>,
    #[arg(long, default_value_t = 1000)]
    count: usize,
    #[arg(long, default_value_t = 20261125)]
    seed: u64,
    #[arg(long, default_value_t = 0)]
    threads: usize,
    #[arg(long, default_value_t = 1.0)]
    noise: f64,
    #[arg(long, default_value_t = 0.001)]
    cosmic_probability: f64,
    #[arg(long, default_value_t = 2.0)]
    read_sigma: f64,
    #[arg(long, default_value_t = 1.0)]
    fluor_sigma: f64,
    #[arg(long, default_value_t = 10000.0)]
    cosmic_amplitude: f64,
    #[arg(long, default_value_t = 65535.0)]
    adc_max: f64,
    #[arg(long, value_enum, default_value = "jsonl")]
    format: Format,
    #[arg(long, default_value = "spectra.jsonl")]
    output: PathBuf,
}
pub fn main() -> Result<()> {
    let a = Args::parse();
    if let Some(path) = a.write_fixture_calibration {
        let file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)?;
        serde_json::to_writer_pretty(file, &fixture_calibration())?;
        return Ok(());
    }
    if a.count == 0 {
        return Err("--count must be positive".into());
    }
    let start = Instant::now();
    let cal = if a.fixture {
        fixture_calibration()
    } else {
        load_calibration(&a.calibration.ok_or("missing calibrated epsilon/linewidth/detector file: use --calibration FILE, or --fixture for artificial verification only")?)?
    };
    let records = if let Some(path) = a.profile {
        let profile: CohortProfile = serde_json::from_reader(std::fs::File::open(path)?)?;
        let mut records = generate_profile(&profile, a.count.div_ceil(4), a.seed)?;
        records.truncate(a.count);
        records
    } else {
        resample(&load_manifest(&a.manifest, &a.cohorts)?, a.count, a.seed)?
    };
    let noise = Noise {
        scale: a.noise,
        cosmic_probability: a.cosmic_probability,
        read_sigma: a.read_sigma,
        fluor_sigma: a.fluor_sigma,
        cosmic_amplitude: a.cosmic_amplitude,
        adc_max: a.adc_max,
    };
    let compute = Instant::now();
    let results = simulate(&records, &cal, noise, a.seed, a.threads)?;
    let compute_seconds = compute.elapsed().as_secs_f64();
    let file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&a.output)?;
    let mut writer = std::io::BufWriter::new(file);
    match a.format {
        Format::Jsonl => {
            for r in &results {
                let sers: Vec<&[f64]> = r.spectrum.sers.iter().map(|v| v.as_slice()).collect();
                serde_json::to_writer(
                    &mut writer,
                    &serde_json::json!({
                        "schema":"IMT-007/1","fixture_calibration":a.fixture,"seed":a.seed,"index":r.index,
                        "source_id":r.input.source_id,"pair_id":r.input.pair_id,"cohort":r.input.cohort,"timepoint":r.input.timepoint,
                        "isf_molar":r.input.sample.concentrations.map(|c|c.0),
                        "volume_ul":r.input.sample.volume.0,"dilution":dilution(r.input.sample.volume),
                        "hemolysis_percent":r.input.sample.hemolysis_percent,
                        "oxygenated_fraction":r.input.sample.oxygenated_fraction,
                        "absorbance":r.spectrum.absorbance,"transmission":r.spectrum.transmission,
                        "fluorescence":r.spectrum.fluorescence,"sers":sers
                    }),
                )?;
                writeln!(writer)?;
            }
        }
        Format::Csv => {
            let mut csv = csv::Writer::from_writer(&mut writer);
            let mut header: Vec<String> = [
                "index",
                "fixture_calibration",
                "source_id",
                "pair_id",
                "cohort",
                "timepoint",
                "volume_ul",
                "hemolysis_percent",
                "oxygenated_fraction",
            ]
            .into_iter()
            .map(String::from)
            .collect();
            header.extend(ANALYTES.iter().map(|a| format!("molar_{}", a.name)));
            header.extend((0..25).map(|i| format!("abs_{i}")));
            header.extend((0..25).map(|i| format!("adc_{i}")));
            header.extend((0..3).map(|i| format!("fluor_{i}")));
            header.extend((0..16).flat_map(|s| (0..256).map(move |b| format!("sers_{s}_{b}"))));
            csv.write_record(header)?;
            for r in &results {
                let mut row = vec![
                    r.index.to_string(),
                    a.fixture.to_string(),
                    r.input.source_id.clone(),
                    r.input.pair_id.clone(),
                    r.input.cohort.clone(),
                    r.input.timepoint.clone(),
                    r.input.sample.volume.0.to_string(),
                    r.input.sample.hemolysis_percent.to_string(),
                    r.input.sample.oxygenated_fraction.to_string(),
                ];
                row.extend(
                    r.input
                        .sample
                        .concentrations
                        .iter()
                        .map(|c| c.0.to_string()),
                );
                row.extend(
                    r.spectrum
                        .absorbance
                        .iter()
                        .chain(r.spectrum.transmission.iter())
                        .chain(r.spectrum.fluorescence.iter())
                        .chain(r.spectrum.sers.iter().flatten())
                        .map(ToString::to_string),
                );
                csv.write_record(row)?;
            }
            csv.flush()?;
        }
    }
    writer.flush()?;
    eprintln!(
        "{}",
        serde_json::json!({"spectra":results.len(),"compute_seconds":compute_seconds,
        "compute_spectra_per_second":results.len() as f64/compute_seconds,
        "total_seconds":start.elapsed().as_secs_f64(),"fixture_calibration":a.fixture})
    );
    Ok(())
}
