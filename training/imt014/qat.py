"""STE QAT: symmetric per-tensor power-of-two INT8, ROUND_HALF_UP.
Observers are frozen from TRAIN-distribution calibration, never validation/test.
ESP-PPQ recalibrates graph-fused tensors; its final exponents are audited separately.
"""
import math
import torch
from torch import nn
from torch.nn.utils import parametrize

def fake(x,exponent):
 scale=2.**exponent;q=torch.floor(x/scale+.5).clamp(-128,127)*scale
 return x+(q-x).detach()
class WeightQuant(nn.Module):
 def __init__(self,w):
  super().__init__();self.exponent=math.ceil(math.log2(max(float(w.detach().abs().max()),1e-12)/127.))
 def forward(self,w):return fake(w,self.exponent)
class QAT:
 def __init__(self,model):self.model=model;self.maxima={};self.exponents={};self.observe=True;self.handles=[];self.layers=[]
 def apply(self,name,x):
  if self.observe:self.maxima[name]=max(self.maxima.get(name,0.),float(x.detach().abs().max()));return x
  return fake(x,self.exponents[name])
 def install(self):
  for name,m in self.model.named_modules():
   if isinstance(m,(nn.Conv1d,nn.Linear)):
    self.layers.append(m)
    self.handles.append(m.register_forward_hook(lambda m,a,out,n=name:self.apply(n,out)))
  self.model.qat=self
 def freeze(self):
  self.exponents={k:math.ceil(math.log2(max(v,1e-12)/127.)) for k,v in self.maxima.items()}
  self.exponents['delta_log']=-8
  self.exponents['direct_log']=min(self.exponents['direct_log'],-6)
  for m in self.layers:parametrize.register_parametrization(m,'weight',WeightQuant(m.weight))
  self.observe=False
 def remove(self):
  for h in self.handles:h.remove()
  for m in self.layers:parametrize.remove_parametrizations(m,'weight',leave_parametrized=False)
  self.model.qat=None
