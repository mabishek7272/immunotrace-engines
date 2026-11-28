#pragma once
/* Separate f32 NN adapter contract. Never reinterpret optics-core f64 structs. */
#include <stdint.h>
#include "../../../include/immunotrace_optics.h"
#if defined(__cplusplus)
#define IMT014_ALIGN16 alignas(16)
extern "C" {
#else
#define IMT014_ALIGN16 _Alignas(16)
#endif
typedef struct { float sers[4608]; float scalars[135]; float baseline_log[22]; } Imt014ModelInputs;
/* C alignment is enforced by aligned first members and struct stride. */
typedef struct { IMT014_ALIGN16 int8_t sers_nwc[4608]; int8_t scalars[135]; int8_t padding[9]; } Imt014QuantizedInputs;
typedef struct { IMT014_ALIGN16 int8_t delta_log[18]; int8_t delta_padding[14]; int8_t direct_log[4]; int8_t direct_padding[12]; } Imt014QuantizedOutput;
typedef struct { uint32_t mask_rev_a, mask_rev_b, calibrated_rev_a, calibrated_rev_b; } Imt014RevisionPolicies;
typedef struct { float concentration_log[22]; uint32_t calibrated_valid_mask, baseline_valid_mask; } Imt014Prediction;
typedef struct { const uint8_t *name; int8_t *data; uint32_t shape[3], rank, bytes; } Imt014TensorBinding;
typedef struct { Imt014TensorBinding inputs[2], outputs[2]; } Imt014NamedBindings;
/* Scale order: inputs sers/scalars; outputs delta_log/direct_log. Revision 0=A,1=B.
   delta order is [0,1,2,3,4,7,10,11,12,13,14,15,16,17,18,19,20,21].
   direct order is [5,6,8,9]. Baseline log is canonical22 with TAC slot zero.
   log units: log1p(native_ISF / healthy_ISF_reference_width), widths in normalization.json.
   Named ESP-DL tensors: sers [1,256,18] NWC, scalars [1,135],
   delta_log [1,18], direct_log [1,4]. All target tensor addresses aligned16.
   Disabled residuals copy external baseline_log exactly, without requantization.
   This header is independent from include/immunotrace_optics.h. */
int32_t immunotrace014_pack_features(const ImtMeasurements*, const ImtTelemetry*, const ImtInversion*, uint32_t revision, Imt014ModelInputs*);
int32_t immunotrace014_quantize_features(const Imt014ModelInputs*, const int32_t (*)[2], Imt014QuantizedInputs*);
int32_t immunotrace014_reconstruct(const Imt014ModelInputs*, const Imt014QuantizedOutput*, const int32_t (*)[2], uint32_t baseline_valid, uint32_t revision, const Imt014RevisionPolicies*, Imt014Prediction*);
void immunotrace014_named_bindings(Imt014QuantizedInputs*, Imt014QuantizedOutput*, Imt014NamedBindings*);
#if defined(__cplusplus)
}
static_assert(sizeof(Imt014QuantizedInputs)==4752);
static_assert(sizeof(Imt014QuantizedOutput)==48);
static_assert(sizeof(Imt014Prediction)==96);
#else
_Static_assert(sizeof(Imt014QuantizedInputs)==4752,"input layout");
_Static_assert(sizeof(Imt014QuantizedOutput)==48,"output layout");
_Static_assert(sizeof(Imt014Prediction)==96,"prediction layout");
#endif
