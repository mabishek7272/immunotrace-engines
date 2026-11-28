#![no_std]
// Link the unchanged core and adapter C exports into a standalone firmware archive.
use immunotrace_features014 as adapter;
use optics_core::ANALYTES;
#[panic_handler]
fn panic(_: &core::panic::PanicInfo<'_>) -> ! {
    unsafe extern "C" { fn abort() -> !; }
    unsafe { abort() }
}
#[no_mangle]
pub extern "C" fn imt014_native_from_log(log: &[f32;22], native: &mut [f64;22]) {
    for (a,an) in ANALYTES.iter().enumerate() {
        native[a]=libm::expm1(log[a].clamp(0.,15.) as f64)*(an.healthy_plasma[1]-an.healthy_plasma[0])*an.partition;
    }
}
#[no_mangle]
pub extern "C" fn imt014_runtime_abi_version() -> u32 {
    // Referencing both dependencies ensures the archive includes their export objects.
    let _ = adapter::DIRECT_INDICES;
    let _ = optics_core::ffi::immunotrace_preprocessor_size();
    2
}

#[no_mangle]
pub extern "C" fn imt014_ffi_layout(out: &mut [u32;8]) {
    use core::mem::{size_of,align_of};
    use optics_core::preprocess::{Measurements,Telemetry,Inversion};
    *out=[size_of::<Measurements>() as u32,size_of::<Telemetry>() as u32,size_of::<Inversion>() as u32,size_of::<adapter::ModelInputs>() as u32,size_of::<adapter::QuantizedInputs>() as u32,size_of::<adapter::QuantizedOutput>() as u32,size_of::<adapter::Prediction>() as u32,align_of::<adapter::QuantizedInputs>() as u32];
}
