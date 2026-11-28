#ifndef IMMUNOTRACE_FEATURES_H
#define IMMUNOTRACE_FEATURES_H
#include "../include/immunotrace_optics.h"
/* Separate ABI: existing ImtMeasurements/Telemetry/Inversion stay float64. */
typedef struct {float sers[4608], scalars[135], baseline_log[21];} ImtModelInputs;
#ifdef __cplusplus
extern "C" {
#endif
int32_t immunotrace_pack_features(const ImtMeasurements*,const ImtTelemetry*,const ImtInversion*,uint32_t revision,ImtModelInputs*);
uint32_t immunotrace_decode_prediction(const float output_log[21], double isf[22]);
#ifdef __cplusplus
}
#endif
/* All pointers must be non-null, aligned, valid and non-overlapping.
 * Callers must inspect inverse validity/QC and apply the exported fallback policy.
 * Return pack: 0 success, -2 invalid revision. Decode returns valid analyte bits.
 * Fields require exactly the train-only scaling constants in the companion Rust
 * crate. Source raw float64 measurements must first be rounded through float32
 * before preprocessing to reproduce the Python bridge numerically. */
#endif
