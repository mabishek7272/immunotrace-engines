import pytest
import torch
from immunotrace.model import ImmunoTraceSpectralPINN

@pytest.mark.skipif(not torch.backends.mps.is_available(),reason='Apple MPS unavailable')
def test_mps_seeded_update_replay():
    torch.use_deterministic_algorithms(True)
    def run():
        torch.manual_seed(20261125)
        model=ImmunoTraceSpectralPINN().to('mps');opt=torch.optim.AdamW(model.parameters(),lr=3e-4)
        x=torch.ones(4,18,256,device='mps');s=torch.ones(4,135,device='mps');b=torch.ones(4,21,device='mps')
        for _ in range(2):
            opt.zero_grad();model(x,s,b).square().mean().backward();opt.step()
        return {k:v.detach().cpu() for k,v in model.state_dict().items()}
    a=run();b=run()
    assert all(torch.equal(a[k],b[k]) for k in a)
