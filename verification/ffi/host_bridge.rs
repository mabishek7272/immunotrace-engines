extern crate optics_core;
use optics_core::{*,preprocess::*};
#[no_mangle]
pub unsafe extern "C" fn imt_test_measurements(m:*mut Measurements){
    let mut s=State::default();
    s.isf=core::array::from_fn(|a|ANALYTES[a].healthy_plasma[0]*ANALYTES[a].partition);
    let mut o=Output::default();forward_into(&s,Revision::A,&mut o).unwrap();
    unsafe{m.write(Measurements::from(&o));}
}
#[no_mangle]
pub extern "C" fn imt_test_input_size()->usize{core::mem::size_of::<Measurements>()}
#[no_mangle]
pub extern "C" fn imt_test_output_size()->usize{core::mem::size_of::<Inversion>()}
#[no_mangle]
pub extern "C" fn imt_test_telemetry_size()->usize{core::mem::size_of::<Telemetry>()}
#[no_mangle]
pub extern "C" fn imt_keep_ffi()->usize{optics_core::ffi::immunotrace_preprocessor_size()}
