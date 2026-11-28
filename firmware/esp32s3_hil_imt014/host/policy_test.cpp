#include "imt014_policy.h"
#include "golden_vectors.hpp"
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <limits>
static constexpr int32_t ie[2]={-4,-6};
alignas(16) static unsigned char workspace[80000];
static uint32_t bits(float f){uint32_t b;std::memcpy(&b,&f,4);return b;}
int main(){
 static_assert(sizeof(ImtMeasurements)==37120&&sizeof(ImtInversion)==464);
 static_assert(sizeof(Imt014ModelInputs)==19060&&sizeof(Imt014QuantizedInputs)==4752&&sizeof(Imt014QuantizedOutput)==48);
 static_assert(offsetof(Imt014QuantizedOutput,direct_log)%16==0);
 uint32_t layout[8];imt014_ffi_layout(&layout);const uint32_t expected[8]={sizeof(ImtMeasurements),sizeof(ImtTelemetry),sizeof(ImtInversion),sizeof(Imt014ModelInputs),sizeof(Imt014QuantizedInputs),sizeof(Imt014QuantizedOutput),sizeof(Imt014Prediction),alignof(Imt014QuantizedInputs)};assert(std::memcmp(layout,expected,sizeof(expected))==0);
 assert(immunotrace_preprocessor_size()<=sizeof(workspace));assert(immunotrace_preprocessor_init(workspace)==0);
 alignas(16) Imt014ModelInputs x{};alignas(16) Imt014QuantizedInputs q{};alignas(16) Imt014QuantizedOutput output{};
 for(const auto& v:imt014_golden){
  ImtInversion inverse{};assert(immunotrace_preprocess_sample(workspace,&v.m,&v.t,v.revision,&inverse)==0);
  assert(inverse.valid_mask==v.valid&&inverse.qc_mask==v.qc);
  assert(immunotrace014_pack_features(&v.m,&v.t,&inverse,v.revision,&x)==0);
  assert(immunotrace014_quantize_features(&x,&ie,&q)==0);
  assert(std::memcmp(q.sers_nwc,v.sers,4608)==0&&std::memcmp(q.scalars,v.scalars,135)==0);
  std::memcpy(output.delta_log,v.delta,18);std::memcpy(output.direct_log,v.direct,4);
  Imt014ClinicalOutput result{};assert(imt014_apply_policy(&x,&output,inverse.valid_mask,v.revision,&result)==0);
  for(unsigned i=0;i<22;++i)assert(bits(result.diagnostic.concentration_log[i])==v.log_bits[i]);
  assert(std::isnan(result.clinical_log[6])&&std::isnan(result.clinical_isf[6]));assert(result.flags[6]&FLAG_UNMEASURED_TRD_V1);assert(!(result.diagnostic.calibrated_valid_mask&(1u<<6)));
  assert(result.diagnostic.calibrated_valid_mask==(v.revision?0x204412u:0x28c412u));
  Imt014HilPacket520 packet{};assert(imt014_serialize_clinical520(&result,v.revision,&packet)==0);
  assert(std::memcmp(packet.bytes,"IM14",4)==0);float tac;std::memcpy(&tac,packet.bytes+24+4*6,4);assert(std::isnan(tac));
  auto bad=result;bad.clinical_log[6]=123;assert(imt014_serialize_clinical520(&bad,v.revision,&packet)==-2);
  bad=result;bad.clinical_isf[5]=1;assert(imt014_serialize_clinical520(&bad,v.revision,&packet)==-2);
  bad=result;bad.diagnostic.calibrated_valid_mask|=1u<<6;assert(imt014_serialize_clinical520(&bad,v.revision,&packet)==-2);
 }
 x.scalars[0]=-.5f/64;x.scalars[1]=-1.5f/64;x.scalars[2]=-2.5f/64;
 assert(immunotrace014_quantize_features(&x,&ie,&q)==0);assert(q.scalars[0]==0&&q.scalars[1]==-1&&q.scalars[2]==-2);
 Imt014NamedBindings bindings{};immunotrace014_named_bindings(&q,&output,&bindings);
 const char* names[]={"sers","scalars","delta_log","direct_log"};
 for(unsigned i=0;i<4;++i){auto& b=i<2?bindings.inputs[i]:bindings.outputs[i-2];assert(reinterpret_cast<uintptr_t>(b.data)%16==0);assert(std::strcmp(reinterpret_cast<const char*>(b.name),names[i])==0);}
 std::puts("PASS: 10 golden vectors; raw core->Rust inputs 0 LSB; policy 0 output bits; f32 reconstruction, aligned names, half ties, TAC NaN/flags, 520-byte rejection gate");
}
