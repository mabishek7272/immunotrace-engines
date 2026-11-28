use immunotrace_features013::*;
use optics_core::{preprocess::*, Revision, ANALYTES};
use std::sync::OnceLock;
static P: OnceLock<Preprocessor> = OnceLock::new();
#[no_mangle]
pub extern "C" fn prepare(
    m: &Measurements,
    t: &Telemetry,
    rev: u32,
    e: &[i32; 2],
    o: &mut Inversion,
    f: &mut ModelInputs,
    q: &mut QuantizedInputs,
) -> i32 {
    let revision = match rev {
        0 => Revision::A,
        1 => Revision::B,
        _ => return -2,
    };
    *o = P
        .get_or_init(Preprocessor::new)
        .process(m, *t, revision)
        .unwrap_or_default();
    let code = immunotrace013_pack_features(m, t, o, rev, f);
    if code != 0 {
        return code;
    }
    immunotrace013_quantize_features(f, e, q)
}
fn concentrations(log: &[f32;22],out:&mut [f64;22]) {
    for (a,an) in ANALYTES.iter().enumerate() {
        let width=(an.healthy_plasma[1]-an.healthy_plasma[0])*an.partition;
        out[a]=libm::expm1(log[a].clamp(0.,15.) as f64)*width;
    }
}
/// Decode FP32 residuals through the same unquantized baseline-log contract.
#[no_mangle]
pub extern "C" fn finish_fp32(
    input:&ModelInputs,output:&[f32;22],mask:u32,out:&mut [f64;22],
) {
    let mut logs=[0f32;22];let mut j=0;
    for a in 0..22 {
        if a==6 {logs[a]=output[a];continue;}
        logs[a]=if mask&(1<<a)!=0 {input.baseline_log[j]+output[a]} else {input.baseline_log[j]};j+=1;
    }
    concentrations(&logs,out);
}
#[no_mangle]
pub extern "C" fn finish_int8(
    input:&ModelInputs,output:&QuantizedOutput,exponents:&[i32;2],baseline_valid:u32,
    revision:u32,policy:&RevisionPolicies,prediction:&mut Prediction,out:&mut [f64;22],
)->i32 {
    let result=immunotrace013_reconstruct(input,output,exponents,baseline_valid,revision,policy,prediction);
    if result==0 {concentrations(&prediction.concentration_log,out);}
    result
}
#[no_mangle]
pub extern "C" fn widths(out: &mut [f64;22]) {
    for (a,s) in ANALYTES.iter().enumerate() {out[a]=(s.healthy_plasma[1]-s.healthy_plasma[0])*s.partition;}
}
