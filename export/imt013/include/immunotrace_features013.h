#pragma once
/* Separate f32 NN adapter contract. Never reinterpret optics-core f64 structs. */
#include <stdint.h>
#include "../../../include/immunotrace_optics.h"
#if defined(__cplusplus)
#define IMT013_ALIGN16 alignas(16)
extern "C" {
#else
#define IMT013_ALIGN16 _Alignas(16)
#endif
typedef struct { float sers[4608]; float scalars[135]; float baseline_log[21]; } Imt013ModelInputs;
/* C alignment is enforced by aligned first members and struct stride. */
typedef struct { IMT013_ALIGN16 int8_t sers_nwc[4608]; int8_t scalars[135]; int8_t padding[9]; } Imt013QuantizedInputs;
typedef struct { IMT013_ALIGN16 int8_t delta_log[21]; int8_t delta_padding[11]; int8_t tac_log[1]; int8_t tac_padding[15]; } Imt013QuantizedOutput;
typedef struct { uint32_t mask_rev_a, mask_rev_b, calibrated_rev_a, calibrated_rev_b; } Imt013RevisionPolicies;
typedef struct { float concentration_log[22]; uint32_t calibrated_valid_mask, baseline_valid_mask; } Imt013Prediction;
typedef struct { const uint8_t *name; int8_t *data; uint32_t shape[3], rank, bytes; } Imt013TensorBinding;
typedef struct { Imt013TensorBinding inputs[2], outputs[2]; } Imt013NamedBindings;
/* Scale order: inputs sers/scalars; outputs delta_log/tac_log. Revision 0=A,1=B.
   delta order is canonical analytes excluding6. TAC is canonical index6.
   log units: log1p(native_ISF / healthy_ISF_reference_width), widths in normalization.json.
   Named ESP-DL tensors: sers [1,256,18] NWC, scalars [1,135],
   delta_log [1,21], tac_log [1,1]. All target tensor addresses aligned16.
   Disabled residuals copy external baseline_log exactly, without requantization.
   This header is independent from include/immunotrace_optics.h. */
int32_t immunotrace013_pack_features(const ImtMeasurements*, const ImtTelemetry*, const ImtInversion*, uint32_t revision, Imt013ModelInputs*);
int32_t immunotrace013_quantize_features(const Imt013ModelInputs*, const int32_t (*)[2], Imt013QuantizedInputs*);
int32_t immunotrace013_reconstruct(const Imt013ModelInputs*, const Imt013QuantizedOutput*, const int32_t (*)[2], uint32_t baseline_valid, uint32_t revision, const Imt013RevisionPolicies*, Imt013Prediction*);
void immunotrace013_named_bindings(Imt013QuantizedInputs*, Imt013QuantizedOutput*, Imt013NamedBindings*);
#if defined(__cplusplus)
}
static_assert(sizeof(Imt013QuantizedInputs)==4752);
static_assert(sizeof(Imt013QuantizedOutput)==48);
static_assert(sizeof(Imt013Prediction)==96);
#else
_Static_assert(sizeof(Imt013QuantizedInputs)==4752,"input layout");
_Static_assert(sizeof(Imt013QuantizedOutput)==48,"output layout");
_Static_assert(sizeof(Imt013Prediction)==96,"prediction layout");
#endif
