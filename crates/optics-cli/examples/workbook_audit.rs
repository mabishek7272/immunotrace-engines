#[path = "support/workbook.rs"]
mod workbook;
use std::path::PathBuf;
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..");
    let sheets = workbook::read(
        &root.join("Data/immunotrace_dataset_v1_0/IMMUNOTRACE_RevA_12000_Spectra.xlsx"),
    )?;
    let mut summaries = Vec::new();
    for sheet in &sheets {
        let hits: Vec<_> = sheet
            .rows
            .iter()
            .enumerate()
            .flat_map(|(r, row)| {
                row.iter().enumerate().filter_map(move |(c, v)| {
                    let s = v.to_lowercase();
                    if [
                        "eps_",
                        "def ",
                        "phenotype_probs",
                        "hwhm",
                        "throughput",
                        "nist",
                        "gaussian",
                        "13.5",
                        "12.5",
                    ]
                    .iter()
                    .any(|k| s.contains(k))
                    {
                        Some(serde_json::json!({"row":r+1,"column":c+1,"value":v}))
                    } else {
                        None
                    }
                })
            })
            .collect();
        summaries.push(serde_json::json!({"sheet":sheet.name,"rows":sheet.rows.len(),"columns":sheet.rows.iter().map(Vec::len).max(),"formulas":sheet.formulas,
            "headers":sheet.rows.first(),"first_data_row":sheet.rows.get(1),"parameter_or_code_hits":hits.iter().take(30).collect::<Vec<_>>(),"hit_count":hits.len()}));
        if sheet.rows.len() < 100 {
            println!(
                "{}: {}",
                sheet.name,
                serde_json::to_string_pretty(&sheet.rows)?
            );
        } else {
            println!(
                "{}: {} rows; header {:?}; first {:?}",
                sheet.name,
                sheet.rows.len(),
                sheet.rows.first(),
                sheet.rows.get(1)
            );
        }
    }
    std::fs::write(
        root.join("immunotrace-optics-engine/verification/workbook-inspection.json"),
        serde_json::to_vec_pretty(&summaries)?,
    )?;
    Ok(())
}
