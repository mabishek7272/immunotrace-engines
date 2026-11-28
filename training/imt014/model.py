"""IMT-012 branch topology; residual addition intentionally stays outside INT8."""
import torch
from torch import nn
from immunotrace.model import ImmunoTraceSpectralPINN

class Unified(nn.Module):
 def __init__(self):
  super().__init__();old=ImmunoTraceSpectralPINN();self.spectral=old.spectral;self.scalar=old.scalar;self.head=old.head
  self.head[-1]=nn.Linear(64,18);self.direct=nn.Linear(64,4)
  nn.init.zeros_(self.head[-1].weight);nn.init.zeros_(self.head[-1].bias)
  nn.init.zeros_(self.direct.weight);nn.init.constant_(self.direct.bias,1.)
  self.qat=None
 def outputs(self,x,s):
  if self.qat is not None:x=self.qat.apply('sers',x);s=self.qat.apply('scalars',s)
  fused=torch.cat([self.spectral(x),self.scalar(s)],1)
  for layer in list(self.head.children())[:-1]:fused=layer(fused)
  delta=.5*torch.tanh(self.head[-1](fused));direct=self.direct(fused)
  if self.qat is not None:delta=self.qat.apply('delta_log',delta);direct=self.qat.apply('direct_log',direct)
  return delta,direct
 def forward(self,x,s,b=None):
  delta,direct=self.outputs(x,s)
  # Static canonical scatter with no baseline addition in the model graph.
  columns=[];ri=0;di=0
  for a in range(22):
   if a in (5,6,8,9):columns.append(direct[:,di:di+1]);di+=1
   else:columns.append(delta[:,ri:ri+1]);ri+=1
  return torch.cat(columns,1)

class ExportModel(nn.Module):
 """One binary, two scale domains; canonical 22-element reconstruction is external.
 Residual18 and direct4 have independent INT8 power-of-two scales.
 """
 def __init__(self,model):super().__init__();self.model=model
 def forward(self,sers,scalars):return self.model.outputs(sers,scalars)
