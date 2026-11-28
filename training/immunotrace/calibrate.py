import numpy as np
from . import generate_batch,preprocess
from .experiment import ART,SEEDS,config,pack

def main():
    sc=dict(np.load(ART/'scaling.npz'));xs=[];ss=[];bs=[]
    for rev in ('A','B'):
        for offset in range(0,1024,128):
            raw=generate_batch(128,SEEDS['calibration']+offset*100+ord(rev),config(rev,'id'));p=preprocess(raw,rev);x,s,b=pack(raw,p,rev);xs.append(x/sc['sers_scale'][None,:,None]);ss.append((s-sc['mean'])/sc['std']);bs.append(b)
    np.savez(ART/'calibration_inputs.npz',sers=np.concatenate(xs),scalars=np.concatenate(ss),baseline_log=np.concatenate(bs))
if __name__=='__main__':main()
