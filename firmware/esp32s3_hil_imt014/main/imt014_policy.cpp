#include "imt014_policy.h"
#include <cmath>
#include <cstring>
#include <limits>
static_assert(sizeof(Imt014HilPacket520)==520);
static_assert(alignof(Imt014QuantizedInputs)==16 && alignof(Imt014QuantizedOutput)==16);
static constexpr Imt014RevisionPolicies policies{0x1bbc84u,0x1bac89u,0x28c412u,0x204412u};
static constexpr int32_t output_exponents[2]={-8,-6};
extern "C" int32_t imt014_apply_policy(const Imt014ModelInputs* in,const Imt014QuantizedOutput* raw,uint32_t valid,uint32_t rev,Imt014ClinicalOutput* out) {
    if(!in||!raw||!out||rev>1)return -2;
    Imt014ClinicalOutput result{};
    int32_t code=immunotrace014_reconstruct(in,raw,&output_exponents,valid,rev,&policies,&result.diagnostic);
    if(code)return code;
    result.diagnostic.calibrated_valid_mask &= ~(1u<<6);
    imt014_native_from_log(&result.diagnostic.concentration_log,&result.clinical_isf);
    for(unsigned a=0;a<22;++a) {
        bool calibrated=(result.diagnostic.calibrated_valid_mask&(1u<<a))!=0;
        result.flags[a]=calibrated?0u:FLAG_UNCALIBRATED;
        if(!(result.diagnostic.baseline_valid_mask&(1u<<a)))result.flags[a]|=FLAG_INVERSE_UNAVAILABLE;
        result.clinical_log[a]=calibrated?result.diagnostic.concentration_log[a]:std::numeric_limits<float>::quiet_NaN();
        if(!calibrated)result.clinical_isf[a]=std::numeric_limits<double>::quiet_NaN();
    }
    result.flags[6]|=FLAG_UNMEASURED_TRD_V1|FLAG_UNCALIBRATED;
    result.clinical_log[6]=std::numeric_limits<float>::quiet_NaN();
    result.clinical_isf[6]=std::numeric_limits<double>::quiet_NaN();
    *out=result;return 0;
}
static void put_u32(uint8_t* dst,uint32_t x) { for(unsigned i=0;i<4;++i)dst[i]=uint8_t(x>>(8*i)); }
static void put_u64(uint8_t* dst,uint64_t x) { for(unsigned i=0;i<8;++i)dst[i]=uint8_t(x>>(8*i)); }
extern "C" int32_t imt014_serialize_clinical520(const Imt014ClinicalOutput* out,uint32_t rev,Imt014HilPacket520* packet) {
    if(!out||!packet||rev>1||!std::isnan(out->clinical_log[6])||!std::isnan(out->clinical_isf[6])||!(out->flags[6]&FLAG_UNMEASURED_TRD_V1)||(out->diagnostic.calibrated_valid_mask&(1u<<6)))return -2;
    for(unsigned a=0;a<22;++a) {
        if(!(out->diagnostic.calibrated_valid_mask&(1u<<a)) &&
           (!std::isnan(out->clinical_log[a])||!std::isnan(out->clinical_isf[a])||!(out->flags[a]&FLAG_UNCALIBRATED)))return -2;
    }
    std::memset(packet,0,sizeof(*packet));std::memcpy(packet->bytes,"IM14",4);
    put_u32(packet->bytes+4,1);put_u32(packet->bytes+8,520);put_u32(packet->bytes+12,rev);
    put_u32(packet->bytes+16,out->diagnostic.calibrated_valid_mask&~(1u<<6));put_u32(packet->bytes+20,out->diagnostic.baseline_valid_mask);
    for(unsigned a=0;a<22;++a) {
        uint32_t f;uint64_t d;std::memcpy(&f,&out->clinical_log[a],4);std::memcpy(&d,&out->clinical_isf[a],8);
        put_u32(packet->bytes+24+4*a,f);put_u64(packet->bytes+112+8*a,d);put_u32(packet->bytes+288+4*a,out->flags[a]);
    }
    return 0;
}
