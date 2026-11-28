#![no_std]
#![deny(unsafe_code)]
pub mod legacy;
pub mod trd;
pub use legacy::{
    Analyte, Microliters, Molar, Wavenumber, ANALYTES, HB_EXTINCTION, WAVELENGTHS_NM,
};
pub use trd::*;
#[cfg(feature = "ffi")]
#[allow(unsafe_code)]
pub mod ffi;
pub mod preprocess;
