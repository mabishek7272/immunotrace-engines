#pragma once
#include "../../include/immunotrace_optics.h"
typedef struct {float sers[4608],scalars[135],baseline_log[21];} Imt012ModelInputs;
typedef struct __attribute__((aligned(16))) {int8_t sers_nwc[4608],scalars[135],scalar_padding[9],baseline_log[21],end_padding[11];} Imt012QuantizedInputs;
typedef struct __attribute__((aligned(16))) {int8_t values[21],padding[11];} Imt012QuantizedOutput;
typedef struct {const char *name; int8_t *data; uint32_t shape[3],rank,bytes;} Imt012TensorBinding;
typedef struct {Imt012TensorBinding inputs[3],output;} Imt012NamedBindings;
#ifdef __cplusplus
extern "C" {
#endif
/* Valid, aligned, non-null, non-overlapping buffers. Bind target tensors by name:
 * sers NWC[1,256,18], scalars[1,135], baseline_log[1,21].
 * Binary indices bypass normalization; continuous values clamp to [-10,10].
 * Scalar/input exponents come from this experiment's quantization_config.json.
 * ROUND_HALF_UP is floor(x+0.5), including negative ties. */
int32_t immunotrace012_pack_features(const ImtMeasurements*,const ImtTelemetry*,const ImtInversion*,uint32_t,Imt012ModelInputs*);
int32_t immunotrace012_quantize_features(const Imt012ModelInputs*,const int32_t[3],Imt012QuantizedInputs*);
uint32_t immunotrace012_decode_quantized_prediction(const int8_t[21],int32_t,double[22]);
void immunotrace012_named_bindings(Imt012QuantizedInputs*,Imt012QuantizedOutput*,Imt012NamedBindings*);
uint32_t immunotrace012_apply_validation_gate(const double[22],uint32_t,const double[22],const uint8_t[21],double[22]);
#ifdef __cplusplus
}
#endif
