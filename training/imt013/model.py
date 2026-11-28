"""IMT-012 branch topology; residual addition intentionally stays outside INT8."""
import torch
from torch import nn
from immunotrace.model import ImmunoTraceSpectralPINN

class Unified(nn.Module):
 def __init__(self):
  super().__init__();old=ImmunoTraceSpectralPINN();self.spectral=old.spectral;self.scalar=old.scalar;self.head=old.head
  self.tac=nn.Linear(64,1)
  nn.init.zeros_(self.head[-1].weight);nn.init.zeros_(self.head[-1].bias)
  nn.init.zeros_(self.tac.weight);nn.init.constant_(self.tac.bias,1.)
  self.qat=None
 def outputs(self,x,s):
  if self.qat is not None:x=self.qat.apply('sers',x);s=self.qat.apply('scalars',s)
  fused=torch.cat([self.spectral(x),self.scalar(s)],1)
  for layer in list(self.head.children())[:-1]:fused=layer(fused)
  delta=.5*torch.tanh(self.head[-1](fused));tac=self.tac(fused)
  if self.qat is not None:delta=self.qat.apply('delta_log',delta);tac=self.qat.apply('tac_log',tac)
  return delta,tac
 def forward(self,x,s,b=None):
  delta,tac=self.outputs(x,s)
  return torch.cat([delta[:,:6],tac,delta[:,6:]],1)

class ExportModel(nn.Module):
 """One binary, two scale domains; canonical 22-element reconstruction is external.
 Signed INT8 at 2^-8 cannot encode TAC log >127/256. No rescaling of TAC units.
 """
 def __init__(self,model):super().__init__();self.model=model
 def forward(self,sers,scalars):return self.model.outputs(sers,scalars)
