import json
import numpy as np
from . import generate_batch,preprocess,_native,list_analytes
from .experiment import ART,ROOT,WIDTH,SEEDS

def main():
    results=[]
    for rev in ('A','B'):
        sums=np.zeros(22);changes=np.zeros(22);snrs=[[] for _ in range(22)];valid=np.zeros(22,int);conditional=[[] for _ in range(22)]
        for offset in range(0,1024,32):
            raw=generate_batch(32,SEEDS['audit']+offset+ord(rev),{'rev':rev,'noise_scale':0})
            states=raw['_states'];c=raw['ground_truth'];clean=_native.responses(states,c,rev,True)
            # Repeated noise comes exclusively from the canonical Rust simulator.
            repeats=np.stack([_native.noisy_states(states,SEEDS['audit']+offset*100+rep,rev) for rep in range(16)])
            noise=np.maximum(repeats.std(0,ddof=1),1e-12)
            valid+=preprocess(raw,rev)['analyte_valid_mask'].sum(0)
            nuisance=[]
            original=json.loads(states)
            for key,step in [('hsa',1e-6),('hemolysis',.001),('volume',.001),('sodium',.0001),('mba_gain',.001),('laser_gain',.001),('lipemia',.001)]:
                plus=json.loads(states);minus=json.loads(states)
                for j in range(32):
                    hi=original[j][key]+step;lo=max(0,original[j][key]-step)
                    if key=='volume':hi=min(5.,hi);lo=max(.5,lo)
                    if key=='hemolysis':hi=min(3.,hi)
                    plus[j][key]=hi;minus[j][key]=lo
                span=np.asarray([plus[j][key]-minus[j][key] for j in range(32)])
                nuisance.append((_native.responses(json.dumps(plus),c,rev,True)-_native.responses(json.dumps(minus),c,rev,True))/span[:,None]/noise)
            basis=[np.linalg.qr(np.stack([nu[j] for nu in nuisance],axis=1))[0] for j in range(32)]
            for a in range(22):
                ds=[]
                for multiplier in (1e-2,5e-3):
                    h=np.maximum(c[:,a]*multiplier,WIDTH[a]*multiplier)
                    plus=c.copy();minus=c.copy();plus[:,a]+=h;minus[:,a]=np.maximum(0,minus[:,a]-h)
                    ds.append((_native.responses(states,plus,rev,True)-_native.responses(states,minus,rev,True))/(plus[:,a]-minus[:,a])[:,None])
                d=ds[1];norm=np.linalg.norm(d,axis=1);sums[a]+=norm.sum()
                changes[a]+=np.sum(np.linalg.norm(ds[0]-d,axis=1)/np.maximum(norm,1e-20))
                active=np.abs(d)>np.maximum(np.max(np.abs(d),axis=1,keepdims=True)*1e-6,1e-12)
                # Attributable effect of one healthy-reference-width perturbation in physical sensor channels.
                z=np.sqrt(np.sum(np.where(active,(d*WIDTH[a]/noise)**2,0),axis=1))
                snrs[a].extend(z.tolist())
                for j in range(32):
                    white=d[j]*WIDTH[a]/noise[j];q=basis[j]
                    conditional[a].append(float(np.linalg.norm(white-q@(q.T@white))))
            print('audit',rev,offset+32,flush=True)
        for a,name in enumerate(list_analytes()):
            results.append(dict(rev=rev,analyte=name['name'],sensitivity_l2_mean=float(sums[a]/1024),step_relative_change_mean=float(changes[a]/1024),snr_p10=float(np.quantile(snrs[a],.1)),snr_median=float(np.median(snrs[a])),snr_p90=float(np.quantile(snrs[a],.9)),nuisance_projected_snr_median=float(np.median(conditional[a])),valid_count=int(valid[a])))
    (ART/'sensitivity.json').write_text(json.dumps(results,indent=2))
    p=ROOT/'docs/IMT-010_preflight.md';source=p.read_text().split('## Numerical sensor audit')[0]
    source+='\n## Numerical sensor audit\n\n1,024 independent audit spectra per revision, fixed nuisance state per concentration perturbation. Central finite differences use 1% and 0.5% concentration/reference-width steps; boundaries use nonnegative one-sided spans. Norms mix native sensor units and are diagnostic, not dimensionless condition numbers. SNR is the noise-whitened effect of one healthy ISF reference-width perturbation over active sensor channels. Sixteen repeated canonical Rust noisy forward passes estimate variance at the same nuisance state, including cosmic spikes and absorbance-dependent fluorescence. Nuisance-projected SNR removes the noise-whitened tangent span of HSA, hemolysis, volume, sodium, MBA gain, laser gain and lipemia. It assumes locally unconstrained nuisance uncertainty; it is not a calibrated posterior or a clinical detection limit. These qualifications limit inference of assay identifiability.\n\n|Rev|Analyte|Sensitivity norm|Step change|SNR p10/median/p90|Nuisance-projected SNR median|Valid /1024|\n|---|---|---:|---:|---|---:|---:|\n'
    for r in results:source+=f"|{r['rev']}|{r['analyte']}|{r['sensitivity_l2_mean']:.5g}|{r['step_relative_change_mean']:.4g}|{r['snr_p10']:.3g}/{r['snr_median']:.3g}/{r['snr_p90']:.3g}|{r['nuisance_projected_snr_median']:.3g}|{r['valid_count']}|\n"
    source+='\nSNR below unity flags weak local measurement information. High single-analyte SNR does not guarantee recovery when nuisance spectra are confounded. Source priors cannot establish clinical correlations. Frozen baseline rows, validity coverage and split definitions are in training/artifacts/baseline.json and splits.json; no test metrics are used for checkpoint selection.\n'
    p.write_text(source)
if __name__=='__main__':main()
