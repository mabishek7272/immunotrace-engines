import numpy as np
from .experiment import ROOT,ART
s=dict(np.load(ART/'scaling.npz'))
p=ROOT/'crates/immunotrace-features/src/scaling.rs'
p.write_text('#![allow(clippy::excessive_precision)] // Preserve exact generated float32 constants.\n// Generated from train-only scaling.npz.\n'+''.join('pub const '+name+': [f32;'+str(len(s[key]))+'] = ['+','.join(repr(float(x))+'f32' for x in s[key])+'];\n' for key,name in [('mean','MEAN'),('std','STD'),('sers_scale','SERS_STD')]))
