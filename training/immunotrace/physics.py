"""Autograd through Rust finite differences; no optical equations in Python."""
import numpy as np
import torch
from . import _native
from .experiment import WIDTH,IDX

class RustPhysics(torch.autograd.Function):
    @staticmethod
    def forward(ctx,c,states,rev):
        a=np.ascontiguousarray(c.detach().cpu().numpy(),dtype=np.float32)
        y=_native.responses(states,a,rev,True)
        ctx.save_for_backward(c.detach());ctx.states=states;ctx.rev=rev
        return torch.from_numpy(y).to(c.device)
    @staticmethod
    def backward(ctx,g):
        (c,)=ctx.saved_tensors;a=np.ascontiguousarray(c.cpu().numpy(),dtype=np.float32)
        grad=_native.vjp(ctx.states,a,np.ascontiguousarray(g.detach().cpu().numpy()),ctx.rev)
        return torch.from_numpy(grad).to(g.device),None,None
