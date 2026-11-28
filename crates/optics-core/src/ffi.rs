//! C ABI v2. Caller provides non-overlapping, aligned, live storage as documented in header.
use crate::{preprocess::*, Revision};
#[no_mangle]
pub extern "C" fn immunotrace_preprocessor_size() -> usize {
    core::mem::size_of::<Preprocessor>()
}
#[no_mangle]
pub extern "C" fn immunotrace_preprocessor_alignment() -> usize {
    core::mem::align_of::<Preprocessor>()
}
/// # Safety
/// workspace must point to at least size() writable bytes with alignment().
#[no_mangle]
pub unsafe extern "C" fn immunotrace_preprocessor_init(workspace: *mut Preprocessor) -> i32 {
    if workspace.is_null()
        || !(workspace as usize).is_multiple_of(core::mem::align_of::<Preprocessor>())
    {
        return -1;
    }
    // SAFETY: caller guarantees live writable storage; null/alignment checked above.
    unsafe {
        workspace.write(Preprocessor::new());
    }
    0
}
/// # Safety
/// All pointers must be aligned and valid; workspace initialized by init. Output must
/// not overlap any input. Input pointers must stay immutable for the entire call.
#[no_mangle]
pub unsafe extern "C" fn immunotrace_preprocess_sample(
    workspace: *const Preprocessor,
    input: *const Measurements,
    telemetry: *const Telemetry,
    revision: u32,
    output: *mut Inversion,
) -> i32 {
    if workspace.is_null() || input.is_null() || telemetry.is_null() || output.is_null() {
        return -1;
    }
    if !(workspace as usize).is_multiple_of(core::mem::align_of::<Preprocessor>())
        || !(input as usize).is_multiple_of(core::mem::align_of::<Measurements>())
        || !(telemetry as usize).is_multiple_of(core::mem::align_of::<Telemetry>())
        || !(output as usize).is_multiple_of(core::mem::align_of::<Inversion>())
    {
        return -1;
    }
    let rev = match revision {
        0 => Revision::A,
        1 => Revision::B,
        _ => return -2,
    };
    // SAFETY: pointer lifetime, initialization and aliasing are required by caller.
    let result = unsafe { (&*workspace).process(&*input, *telemetry, rev) };
    match result {
        Ok(v) => {
            unsafe {
                output.write(v);
            }
            0
        }
        Err(_) => {
            unsafe {
                output.write(Inversion::default());
            }
            -3
        }
    }
}
