import numpy as np
import torch
import onnxruntime as ort
from immunotrace.model import ImmunoTraceSpectralPINN

def test_static_onnx(tmp_path):
    torch.manual_seed(17);m=ImmunoTraceSpectralPINN().eval()
    args=(torch.ones(1,18,256),torch.ones(1,135),torch.ones(1,21))
    path=tmp_path/'smoke.onnx'
    torch.onnx.export(m,args,path,input_names=['sers','scalars','baseline_log'],opset_version=18,dynamo=False)
    out=ort.InferenceSession(str(path)).run(None,dict(zip(('sers','scalars','baseline_log'),[a.numpy() for a in args])))[0]
    with torch.no_grad():expected=m(*args).numpy()
    assert np.max(np.abs(out-expected))<1e-4
