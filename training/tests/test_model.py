import torch
from immunotrace.model import ImmunoTraceSpectralPINN

def test_shape_and_gradient():
    torch.manual_seed(20261125)
    m=ImmunoTraceSpectralPINN()
    y=m(torch.zeros(2,18,256),torch.zeros(2,135),torch.ones(2,21))
    assert y.shape==(2,21)
    assert sum(p.numel() for p in m.parameters())<125000
    y.sum().backward()
    assert all(p.grad is not None for p in m.parameters())
