"""Static-shape quantization-friendly architecture; physics stays in Rust."""
import torch
from torch import nn

class ImmunoTraceSpectralPINN(nn.Module):
    def __init__(self, scalar_features=135, residual=True):
        super().__init__()
        self.residual=residual
        # Spots are separate channels; convolution preserves local Raman-band shape.
        self.spectral=nn.Sequential(nn.Conv1d(18,24,5,2,2),nn.ReLU(),nn.AvgPool1d(2),nn.Conv1d(24,48,5,2,2),nn.ReLU(),nn.AvgPool1d(2),nn.Conv1d(48,64,3,padding=1),nn.ReLU(),nn.AdaptiveAvgPool1d(1),nn.Flatten())
        # Scalar branch retains EC, optical channels, baseline, and acquired telemetry.
        self.scalar=nn.Sequential(nn.Linear(scalar_features,128),nn.ReLU(),nn.Linear(128,64),nn.ReLU())
        self.head=nn.Sequential(nn.Linear(128,384),nn.ReLU(),nn.Linear(384,64),nn.ReLU(),nn.Linear(64,21))
    def forward(self,sers,scalars,baseline_log):
        y=self.head(torch.cat((self.spectral(sers),self.scalar(scalars)),dim=1))
        return torch.relu(y+baseline_log if self.residual else y)
