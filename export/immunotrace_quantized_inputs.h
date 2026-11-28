#ifndef IMMUNOTRACE_QUANTIZED_INPUTS_H
#define IMMUNOTRACE_QUANTIZED_INPUTS_H
#include "immunotrace_features.h"
/* ESP32-S3 GCC/Clang: every tensor starts at a 16-byte boundary. */
typedef struct __attribute__((aligned(16))) {
 int8_t sers_nwc[4608], scalars[135], scalar_padding[9];
 int8_t baseline_log[21], end_padding[11];
} ImtQuantizedInputs;
#ifdef __cplusplus
extern "C" {
#endif
/* exponent order: sers, scalars, baseline_log, from model quantization_profile.
 * Input float layout stays NCL; target INT8 SERS is NWC [1,256,18].
 * Target model tensors must be bound by name, not positional graph order.
 * All pointers valid, aligned, non-null and non-overlapping.
 * Returns 0, -2 invalid exponent, -3 nonfinite input. */
int32_t immunotrace_quantize_features(const ImtModelInputs*,const int32_t exponents[3],ImtQuantizedInputs*);
uint32_t immunotrace_decode_quantized_prediction(const int8_t output[21],int32_t exponent,double isf[22]);
#ifdef __cplusplus
}
#endif
#endif
