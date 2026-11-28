#pragma once
#include "../../../export/imt014/include/immunotrace_features014.h"
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
enum { FLAG_UNMEASURED_TRD_V1=1u, FLAG_UNCALIBRATED=2u, FLAG_INVERSE_UNAVAILABLE=4u };
typedef struct {
    Imt014Prediction diagnostic;
    float clinical_log[22];
    double clinical_isf[22];
    uint32_t flags[22];
} Imt014ClinicalOutput;
/* HIL-only wire envelope, version1; not a claim of compatibility with an
   unspecified production BLE schema. TAC is NaN+UNMEASURED before serialization. */
typedef struct { uint8_t bytes[520]; } Imt014HilPacket520;
void imt014_native_from_log(const float (*)[22], double (*)[22]);
uint32_t imt014_runtime_abi_version(void);
void imt014_ffi_layout(uint32_t (*)[8]);
int32_t imt014_apply_policy(const Imt014ModelInputs*,const Imt014QuantizedOutput*,uint32_t,uint32_t,Imt014ClinicalOutput*);
int32_t imt014_serialize_clinical520(const Imt014ClinicalOutput*,uint32_t,Imt014HilPacket520*);
#ifdef __cplusplus
}
#endif
