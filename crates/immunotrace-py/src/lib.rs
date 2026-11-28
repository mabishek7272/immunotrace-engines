mod arrays;
use optics_core::*;
use pyo3::{exceptions::PyValueError, prelude::*};
use serde_json::json;
fn revision(s: &str) -> PyResult<Revision> {
    match s {
        "A" => Ok(Revision::A),
        "B" => Ok(Revision::B),
        _ => Err(PyValueError::new_err("revision must be A or B")),
    }
}
fn err(e: impl ToString) -> PyErr {
    PyValueError::new_err(e.to_string())
}
#[pyfunction]
fn registry() -> String {
    json!(ANALYTES.iter().enumerate().map(|(index,a)| json!({"index":index,"molar_conversion":a.molar_conversion,"range_plasma":a.healthy_plasma,"name":a.name,"unit":a.unit,"partition":a.partition,"range_isf":a.healthy_plasma.map(|v|v*a.partition)})).collect::<Vec<_>>()).to_string()
}
#[pyfunction]
fn channel_registry() -> String {
    json!({"ec_analyte_indices":[0,1,2,3],"absorbance_wavelength_nm":WAVELENGTHS_NM,"fluorescence_ex_em_nm":[[280,348],[340,460],[365,480]],"sers_wavenumber_cm1":(0..256).map(wavenumber).collect::<Vec<_>>(),"active_spots":SPOTS.iter().map(|s|json!({"analyte":s.analyte,"reporter_cm1":s.shift,"reference_cm1":s.reference})).collect::<Vec<_>>(),"controls":{"bare_background":15,"igg_fouling":16,"sodium":17}}).to_string()
}
#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(registry, m)?)?;
    m.add_function(wrap_pyfunction!(channel_registry, m)?)?;
    arrays::register(m)?;

    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn revision_contract() {
        assert_eq!(revision("A").unwrap(), Revision::A);
        assert_eq!(revision("B").unwrap(), Revision::B);
    }
    #[test]
    fn registry_contract() {
        let rows: serde_json::Value = serde_json::from_str(&registry()).unwrap();
        assert_eq!(rows.as_array().unwrap().len(), 22);
        assert_eq!(rows[6]["name"], "Non_Urate_TAC");
    }
}
