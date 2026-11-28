#include "../../export/immunotrace_features.h"
#include <stddef.h>
#include "../../export/immunotrace_quantized_inputs.h"
_Static_assert(sizeof(ImtMeasurements)==37120, "measurement ABI drift");
_Static_assert(sizeof(ImtTelemetry)==40, "telemetry ABI drift");
_Static_assert(sizeof(ImtInversion)==464, "inverse ABI drift");
_Static_assert(sizeof(ImtModelInputs)==19056, "new feature ABI drift");
_Static_assert(offsetof(ImtModelInputs,scalars)==4608*4, "feature order drift");
_Static_assert(offsetof(ImtModelInputs,baseline_log)==(4608+135)*4, "baseline order drift");
_Static_assert(sizeof(ImtQuantizedInputs)==4784, "INT8 layout drift");
_Static_assert(_Alignof(ImtQuantizedInputs)==16, "INT8 alignment drift");
_Static_assert(offsetof(ImtQuantizedInputs,baseline_log)==4752, "INT8 baseline alignment drift");
int main(void){return 0;}
