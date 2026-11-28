import torch
from torch import nn
from immunotrace.model import ImmunoTraceSpectralPINN
class Unified(nn.Module):
 def __init__(self):
  super().__init__();old=ImmunoTraceSpectralPINN();self.spectral=old.spectral;self.scalar=old.scalar;self.head=old.head
  self.skip=nn.Parameter(torch.ones(21));self.register_buffer('selection',torch.ones(21))
  # Zero correction starts at the analytical solution; one deployed network only.
  nn.init.zeros_(self.head[-1].weight);nn.init.zeros_(self.head[-1].bias)
 def forward(self,x,s,b):
  correction=self.head(torch.cat([self.spectral(x),self.scalar(s)],1))
  gate=self.selection
  return torch.relu((1-gate+gate*self.skip.clamp(0,1))*b+gate*correction)
