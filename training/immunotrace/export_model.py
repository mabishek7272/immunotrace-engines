import json,hashlib
import numpy as np
import torch
import onnx,onnxruntime as ort
from .experiment import ART,ROOT,frozen
from .evaluate import load

def main():
    torch.manual_seed(20261125);torch.set_num_threads(4);dest=ROOT/'export';dest.mkdir(exist_ok=True)
    summary={}
    for mode in ('residual','direct'):
        m,ck=load(mode);da=frozen('validation','A',2400);db=frozen('validation','B',2400);d={k:np.concatenate([da[k][:500],db[k][:500]]) for k in da};sc=dict(np.load(ART/'scaling.npz'))
        x=d['sers'][:1000]/sc['sers_scale'][None,:,None];s=(d['scalar'][:1000]-sc['mean'])/sc['std'];b=d['base_log'][:1000]
        path=dest/f'immunotrace_{mode}.onnx'
        torch.onnx.export(m,(torch.from_numpy(x[:1]),torch.from_numpy(s[:1]),torch.from_numpy(b[:1])),path,input_names=['sers','scalars','baseline_log'],output_names=['concentration_log'],opset_version=18,dynamic_axes=None,dynamo=False)
        onnx.checker.check_model(onnx.load(path));session=ort.InferenceSession(str(path),providers=['CPUExecutionProvider']);error=0.
        with torch.no_grad():
            for i in range(1000):
                expected=m(torch.from_numpy(x[i:i+1]),torch.from_numpy(s[i:i+1]),torch.from_numpy(b[i:i+1])).numpy();feed={'sers':x[i:i+1],'scalars':s[i:i+1],'baseline_log':b[i:i+1]};actual=session.run(None,{k:feed[k] for k in [q.name for q in session.get_inputs()]})[0];error=max(error,float(np.max(np.abs(expected-actual))))
        assert error<1e-4,error
        params=sum(p.numel() for p in m.parameters());ops=sorted(set(n.op_type for n in onnx.load(path).graph.node))
        graph=onnx.shape_inference.infer_shapes(onnx.load(path)).graph
        init={v.name for v in graph.initializer};shapes={v.name:[q.dim_value for q in v.type.tensor_type.shape.dim] for v in list(graph.input)+list(graph.value_info)+list(graph.output)}
        arena=sum(int(np.prod(shape))*4 for name,shape in shapes.items() if name not in init)
        scratch=0
        for node in graph.node:
            if node.op_type=='Conv':
                attrs={v.name:onnx.helper.get_attribute_value(v) for v in node.attribute}
                scratch=max(scratch,int(np.prod(attrs['kernel_shape']))*shapes[node.input[0]][1]*int(np.prod(shapes[node.output[0]][2:]))*4)
        allowed={'Add','AveragePool','Concat','Conv','Flatten','Gemm','GlobalAveragePool','Relu'}
        assert set(ops)<=allowed,ops
        summary[mode]={'parameters' :params,'onnx_bytes':path.stat().st_size,'max_abs_parity_1000':error,'ops':ops,'checkpoint_step':ck['step'],'input_names':[q.name for q in session.get_inputs()],'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'macs_per_sample':18*24*5*128+24*48*5*32+48*64*3*16+135*128+128*64+128*384+384*64+64*21,'activation_ram_estimate_bytes':(4608+3072+1536+1024+135+21)*4,'activation_estimate_includes_runtime_scratch':False,'all_float_activation_arena_upper_estimate_bytes':arena,'naive_float_im2col_scratch_estimate_bytes':scratch,'adapter_buffer_bytes':19056,'quantized_input_buffer_bytes':4784,'adapter_stack_reserve_estimate_bytes':49152,'conservative_model_ram_estimate_bytes':arena+scratch+19056+49152+4784,'estimated_256KiB_gate':arena+scratch+19056+49152+4784<=262144,'ram_estimate_is_device_measurement':False,'esp_dl_operator_allowlist_pass':True}
    (dest/'fp32_export.json').write_text(json.dumps(summary,indent=2))
    header=ROOT/'include/immunotrace_optics.h';(dest/'abi_contract.json').write_text(json.dumps({'abi_header_sha256':hashlib.sha256(header.read_bytes()).hexdigest(),'model_inputs':{'sers':[1,18,256],'scalars':[1,135],'baseline_log':[1,21]},'baseline_units':'log1p(native ISF / healthy ISF range width)','scaling_file':'training/artifacts/scaling.npz','revision_mapping':{'A':0,'B':1},'physical_device_verified':False},indent=2))
    print(summary)
if __name__=='__main__':main()
