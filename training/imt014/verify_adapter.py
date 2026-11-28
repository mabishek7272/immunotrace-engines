"""Host C-ABI exporter-vector checks only. Never reads TEST/VAL tensor files."""
from pathlib import Path
import ctypes as C,json
import numpy as np
from .protocol import ROOT,OUT
class Inputs(C.Structure):_fields_=[('sers',C.c_float*4608),('scalars',C.c_float*135),('baseline',C.c_float*22)]
class Quant(C.Structure):_fields_=[('sers',C.c_int8*4608),('scalar',C.c_int8*135),('pad',C.c_int8*9)]
class Output(C.Structure):_fields_=[('delta',C.c_int8*18),('dpad',C.c_int8*14),('direct',C.c_int8*4),('pad',C.c_int8*12)]
class Policy(C.Structure):_fields_=[('a',C.c_uint32),('b',C.c_uint32),('qa',C.c_uint32),('qb',C.c_uint32)]
class Prediction(C.Structure):_fields_=[('log',C.c_float*22),('quality',C.c_uint32),('baseline_valid',C.c_uint32)]
def aligned(kind):
 b=C.create_string_buffer(C.sizeof(kind)+15);return b,kind.from_buffer(b,(-C.addressof(b))%16)
def main():
 lib=C.CDLL(str(ROOT/'target/release/libimt014_readonly_verify.dylib'))
 lib.immunotrace014_quantize_features.argtypes=[C.c_void_p]*3;lib.immunotrace014_quantize_features.restype=C.c_int32
 lib.immunotrace014_reconstruct.argtypes=[C.c_void_p]*3+[C.c_uint32,C.c_uint32,C.c_void_p,C.c_void_p];lib.immunotrace014_reconstruct.restype=C.c_int32
 v=json.loads((OUT/'run1/vectors.json').read_text());e=(C.c_int32*2)(*v['exponents']);oe=(C.c_int32*2)(*v['output_exponents']);s=v['policies'];policy=Policy(s['A']['mask'],s['B']['mask'],s['A']['calibrated_valid_mask'],s['B']['calibrated_valid_mask']);qb,q=aligned(Quant);ob,o=aligned(Output)
 assert C.sizeof(Inputs)==19060 and C.sizeof(Output)==48
 for row in v['rows']:
  x=Inputs();np.ctypeslib.as_array(x.sers)[:]=row['sers'];np.ctypeslib.as_array(x.scalars)[:]=row['scalars'];np.ctypeslib.as_array(x.baseline)[:]=row['baseline_log']
  assert lib.immunotrace014_quantize_features(C.byref(x),C.byref(e),C.byref(q))==0
  assert np.array_equal(q.sers,row['sers_expected']) and np.array_equal(q.scalar,row['scalars_expected'])
  np.ctypeslib.as_array(o.delta)[:]=row['delta_expected'];np.ctypeslib.as_array(o.direct)[:]=row['direct_expected']
  for rev,key in [(0,'A'),(1,'B')]:
   p=Prediction();assert lib.immunotrace014_reconstruct(C.byref(x),C.byref(o),C.byref(oe),((1<<22)-1)&~(1<<6),rev,C.byref(policy),C.byref(p))==0
   assert np.array_equal(np.array(p.log).view(np.uint32),row['revisions'][key]['expected_log_bits'])
 proof={'vectors':len(v['rows']),'input_lsb_difference':0,'output_bit_difference':0,'direct_scatter_indices':[5,6,8,9],'canonical_baseline_log_f32':22,'test_sets_opened':False,'physical_device_execution':False}
 (OUT/'adapter_parity.json').write_text(json.dumps(proof,indent=2));print(proof)
if __name__=='__main__':main()
