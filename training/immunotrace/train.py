from pathlib import Path
import json,csv,time,argparse,random,tomllib
import numpy as np
import torch
from torch.nn import functional as F
from . import generate_batch,preprocess,_native
from .model import ImmunoTraceSpectralPINN
from .experiment import ART,SEEDS,IDX,WIDTH,pack,frozen,config
from .physics import RustPhysics

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--steps',type=int);ap.add_argument('--resume',action='store_true');ap.add_argument('--mode',choices=['both','residual','direct'],default='both');ap.add_argument('--config',type=Path,default=Path(__file__).resolve().parents[1]/'config.toml');args=ap.parse_args();cfg=tomllib.loads(args.config.read_text());args.steps=args.steps or cfg['training']['steps']
    torch.manual_seed(cfg['training']['seed']);np.random.seed(cfg['training']['seed']);random.seed(cfg['training']['seed'])
    torch.use_deterministic_algorithms(True);torch.set_num_threads(4)
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    try:
        a=ImmunoTraceSpectralPINN().to(device);a(torch.zeros(2,18,256,device=device),torch.zeros(2,135,device=device),torch.ones(2,21,device=device)).sum().backward()
    except RuntimeError:device='cpu'
    # Train-derived scales only; validation is never used to fit normalization.
    scale_path=ART/'scaling.npz'
    if not scale_path.exists():
        samples=[];spectra=[]
        for rev in ('A','B'):
            raw=generate_batch(512,SEEDS['train']+ord(rev),config(rev,'id'));p=preprocess(raw,rev);x,s,b=pack(raw,p,rev);samples.append(s);spectra.append(x)
        s=np.concatenate(samples);x=np.concatenate(spectra)
        np.savez(scale_path,mean=s.mean(0),std=np.maximum(s.std(0),1e-5),sers_scale=np.maximum(x.std(axis=(0,2)),1e-5))
    sc=dict(np.load(scale_path));
    def tensor(x):return torch.tensor(x,dtype=torch.float32,device=device)
    mean=tensor(sc['mean']);std=tensor(sc['std']);ss=tensor(sc['sers_scale'])[None,:,None];width=tensor(WIDTH[IDX])
    validation=[frozen('validation',r,2400) for r in ('A','B')]
    def score(model):
        model.eval();total=0.;count=0
        with torch.no_grad():
            for d in validation:
                for i in range(0,len(d['truth']),128):
                    sl=slice(i,i+128);y=model(tensor(d['sers'][sl])/ss,(tensor(d['scalar'][sl])-mean)/std,tensor(d['base_log'][sl]));t=torch.log1p(tensor(d['truth'][sl][:,IDX])/width);total+=F.huber_loss(y,t,reduction='sum').item();count+=t.numel()
        model.train();return total/count
    for mode in (('residual','direct') if args.mode=='both' else (args.mode,)):
        torch.manual_seed(cfg['training']['seed'])
        model=ImmunoTraceSpectralPINN(residual=mode=='residual').to(device);opt=torch.optim.AdamW(model.parameters(),lr=cfg['training']['learning_rate'],weight_decay=cfg['training']['weight_decay'])
        best=float('inf');bad=0;start=0;checkpoint=ART/f'{mode}_resume.pt'
        if args.resume and checkpoint.exists():
            ck=torch.load(checkpoint,map_location=device,weights_only=False);model.load_state_dict(ck['model']);opt.load_state_dict(ck['optimizer']);start=ck['step'];best=ck['best'];bad=ck['bad'];torch.set_rng_state(ck['rng'].cpu())
        if start>=args.steps:
            print(mode,'already completed requested budget',start,flush=True)
            continue
        begin=time.perf_counter();log=open(ART/f'{mode}_loss.csv','a' if start else 'w',newline='');writer=csv.writer(log)
        if not start:writer.writerow(['step','supervised','optical','sers','validation','elapsed_seconds'])
        for step in range(start,args.steps):
            rev='A' if step%2==0 else 'B';seed=SEEDS['train']+100000+step
            raw=generate_batch(cfg['training']['batch_size'],seed,config(rev,'id'));p=preprocess(raw,rev);x,s,b=pack(raw,p,rev)
            z=model(tensor(x)/ss,(tensor(s)-mean)/std,tensor(b));truth=tensor(raw['ground_truth'][:,IDX]);sup=F.huber_loss(z,torch.log1p(truth/width))
            # Eight deterministic rows estimate the physics minibatch expectation; supervised batch remains 128.
            # This avoids 21 full-spectrum Rust derivative passes for every supervised row.
            k=cfg['training']['physics_rows'];pred=tensor(raw['ground_truth'][:k]).clone();pred[:,IDX]=torch.expm1(z[:k].clamp(0,15))*width
            states=json.loads(raw['_states'])[:k];state_json=json.dumps(states)
            response=RustPhysics.apply(pred,state_json,rev)
            observed=np.concatenate([raw['zone1_ec'][:k],raw['stage1_abs'][:k],raw['stage1_fluor'][:k],raw['stage2_sers_raw'][:k].reshape(k,-1)],axis=1)
            residual=response-tensor(observed)
            optical=F.huber_loss(residual[:,4:32]/.01,torch.zeros_like(residual[:,4:32]))
            sers=F.huber_loss(residual[:,32:]/.02,torch.zeros_like(residual[:,32:]))
            loss=cfg['loss']['supervised']*sup+cfg['loss']['optical']*optical+cfg['loss']['sers']*sers
            opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
            val=''
            if (step+1)%cfg['training']['validation_interval']==0 or step+1==args.steps:
                val=score(model)
                if val<best:
                    best=val;bad=0;torch.save({'model':model.state_dict(),'mode':mode,'step':step+1,'validation_loss':best,'seed':20261125,'device':device},ART/f'{mode}_best.pt')
                else:bad+=1
                torch.save({'model':model.state_dict(),'optimizer':opt.state_dict(),'step':step+1,'best':best,'bad':bad,'rng':torch.get_rng_state()},checkpoint)
                print(mode,step+1,val,'seconds',time.perf_counter()-begin,flush=True)
            writer.writerow([step+1,sup.item(),optical.item(),sers.item(),val,time.perf_counter()-begin]);log.flush()
            if bad>=cfg['training']['patience']:break
        log.close()
        (ART/f'{mode}_run.json').write_text(json.dumps({'device':device,'seed':20261125,'rust_stream_seed_base':SEEDS['train'],'steps':step+1,'seconds':time.perf_counter()-begin,'physics_rows_per_batch':8,'batch_size':128,'loss_weights':[1,.1,.1],'best_validation_loss':best,'resumed_step':start,'deterministic_algorithms':True,'config':cfg},indent=2))
if __name__=='__main__':main()
