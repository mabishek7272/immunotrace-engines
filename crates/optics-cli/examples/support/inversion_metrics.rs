use optics_core::{preprocess::Inversion, ANALYTES};
#[derive(Default)]
pub struct Metrics {
    n: [usize; 22],
    abs: [f64; 22],
    sq: [f64; 22],
    mean: [f64; 22],
    m2: [f64; 22],
}
impl Metrics {
    pub fn add(&mut self, inv: &Inversion, truth: &[f64; 22]) {
        for (a, &y) in truth.iter().enumerate() {
            if inv.valid_mask & (1 << a) == 0 {
                continue;
            }
            let d = inv.isf[a] - y;
            self.n[a] += 1;
            self.abs[a] += d.abs();
            self.sq[a] += d * d;
            let delta = y - self.mean[a];
            self.mean[a] += delta / self.n[a] as f64;
            self.m2[a] += delta * (y - self.mean[a]);
        }
    }
    pub fn json(&self, total: usize) -> Vec<serde_json::Value> {
        (0..22).map(|a|{
            let n=self.n[a];let count=n as f64;
            serde_json::json!({"index":a,"name":ANALYTES[a].name,"unit":ANALYTES[a].unit,
                "valid_count":n,"unavailable_count":total-n,"status":if a==6{"unidentifiable_no_forward_signal"}else{"estimated_on_valid_subset"},
                "mae":if n>0{Some(self.abs[a]/count)}else{None},
                "rmse":if n>0{Some((self.sq[a]/count).sqrt())}else{None},
                "r_squared":if n>1&&self.m2[a]>0.0{Some(1.0-self.sq[a]/self.m2[a])}else{None}})
        }).collect()
    }
}
