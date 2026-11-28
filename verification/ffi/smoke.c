#include "immunotrace_optics.h"
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
extern void imt_test_measurements(ImtMeasurements *);
extern size_t imt_test_input_size(void);
extern size_t imt_test_output_size(void);
extern size_t imt_test_telemetry_size(void);
int main(void) {
 assert(sizeof(ImtMeasurements)==imt_test_input_size());
 assert(sizeof(ImtInversion)==imt_test_output_size());
 assert(sizeof(ImtTelemetry)==imt_test_telemetry_size());
 void *ctx=NULL;
 assert(posix_memalign(&ctx,immunotrace_preprocessor_alignment(),immunotrace_preprocessor_size())==0);
 assert(immunotrace_preprocessor_init(ctx)==0);
 static ImtMeasurements input;
 imt_test_measurements(&input);
 ImtTelemetry t={37.0,0.140,1.0,0.08,0.0015};
 ImtInversion result;
 assert(immunotrace_preprocess_sample(ctx,&input,&t,0,&result)==0);
 assert(result.valid_mask==(((1u<<22)-1u) & ~(1u<<6)));
 assert(result.volume_ul>1.999999 && result.volume_ul<2.000001);
 assert(immunotrace_preprocess_sample(NULL,&input,&t,0,&result)==-1);
 printf("C ABI smoke passed; workspace=%zu input=%zu output=%zu telemetry=%zu\n",
 immunotrace_preprocessor_size(),sizeof(input),sizeof(result),sizeof(t));
 free(ctx);
 return 0;
}
