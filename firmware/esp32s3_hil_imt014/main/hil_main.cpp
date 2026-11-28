#include "sdkconfig.h"
#include "imt014_policy.h"
#include "golden_vectors.hpp"
#include "unified_model.h"
#include "dl_model_base.hpp"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_heap_caps.h"
#include "esp_idf_version.h"
#include "esp_psram.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <vector>
#include <map>
#include <string>
#if !CONFIG_IDF_TARGET_ESP32S3
#error "TP-ML-02 requires ESP32-S3 PIE target"
#endif
#if ESP_IDF_VERSION < ESP_IDF_VERSION_VAL(5,5,6)
#error "ESP-IDF >=5.5.6 required"
#endif
static_assert(sizeof(imt014_model)==139584);
static constexpr int32_t input_exponents[2]={-4,-6};
alignas(16) static Imt014ModelInputs model_inputs;
alignas(16) static Imt014QuantizedInputs qinput;
alignas(16) static Imt014QuantizedOutput qoutput;
static uint32_t ordered(float value) {uint32_t u;std::memcpy(&u,&value,4);return (u&0x80000000u)?~u:(u|0x80000000u);}
static uint32_t ulps(float a,float b) {uint32_t x=ordered(a),y=ordered(b);return x>y?x-y:y-x;}
static void require_tensor(dl::Model& model,const char* name,std::vector<int> shape,int exp,bool output) {
    dl::TensorBase* t=output?model.get_output(name):model.get_input(name);
    ESP_ERROR_CHECK(t&&t->get_shape()==shape&&t->get_exponent()==exp&&t->get_dtype()==dl::DATA_TYPE_INT8?ESP_OK:ESP_FAIL);
    ESP_ERROR_CHECK(reinterpret_cast<uintptr_t>(t->get_element_ptr())%16==0?ESP_OK:ESP_FAIL);
}
extern "C" void app_main() {
    esp_chip_info_t chip{};esp_chip_info(&chip);uint32_t flash=0;ESP_ERROR_CHECK(esp_flash_get_physical_size(nullptr,&flash));
    ESP_ERROR_CHECK(chip.model==CHIP_ESP32S3&&flash==16u*1024u*1024u&&esp_psram_get_size()==8u*1024u*1024u?ESP_OK:ESP_ERR_NOT_SUPPORTED);
    ESP_ERROR_CHECK(imt014_runtime_abi_version()==2?ESP_OK:ESP_FAIL);
    uint32_t rust_layout[8];imt014_ffi_layout(&rust_layout);
    const uint32_t cpp_layout[8]={sizeof(ImtMeasurements),sizeof(ImtTelemetry),sizeof(ImtInversion),sizeof(Imt014ModelInputs),sizeof(Imt014QuantizedInputs),sizeof(Imt014QuantizedOutput),sizeof(Imt014Prediction),alignof(Imt014QuantizedInputs)};
    ESP_ERROR_CHECK(std::memcmp(rust_layout,cpp_layout,sizeof(cpp_layout))==0?ESP_OK:ESP_FAIL);
    void* workspace=heap_caps_aligned_alloc(immunotrace_preprocessor_alignment(),immunotrace_preprocessor_size(),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    ESP_ERROR_CHECK(workspace?ESP_OK:ESP_ERR_NO_MEM);ESP_ERROR_CHECK(immunotrace_preprocessor_init(workspace));
    // Model construction, arena planning and core workspace initialization are startup costs.
    // Timed samples include all preprocessing/packing/copies, inference and clinical policy.
    dl::Model model(reinterpret_cast<const char*>(imt014_model),fbs::MODEL_LOCATION_IN_FLASH_RODATA,64*1024,dl::MEMORY_MANAGER_GREEDY);
    require_tensor(model,"sers",{1,256,18},-4,false);require_tensor(model,"scalars",{1,135},-6,false);
    require_tensor(model,"delta_log",{1,18},-8,true);require_tensor(model,"direct_log",{1,4},-6,true);
    dl::TensorBase sers({1,256,18},qinput.sers_nwc,-4,dl::DATA_TYPE_INT8,false);
    dl::TensorBase scalars({1,135},qinput.scalars,-6,dl::DATA_TYPE_INT8,false);
    dl::TensorBase delta({1,18},qoutput.delta_log,-8,dl::DATA_TYPE_INT8,false);
    dl::TensorBase direct({1,4},qoutput.direct_log,-6,dl::DATA_TYPE_INT8,false);
    std::map<std::string,dl::TensorBase*> inputs{{"sers",&sers},{"scalars",&scalars}};
    std::map<std::string,dl::TensorBase*> outputs{{"delta_log",&delta},{"direct_log",&direct}};
    bool passed=true;
    for(const auto& v:imt014_golden) {
        // Orthogonal negative-tie probe; never alter the physical frozen raw record.
        model_inputs.scalars[0]=-.5f/64.f;model_inputs.scalars[1]=-1.5f/64.f;model_inputs.scalars[2]=-2.5f/64.f;
        ESP_ERROR_CHECK(immunotrace014_quantize_features(&model_inputs,&input_exponents,&qinput));
        ESP_ERROR_CHECK(qinput.scalars[0]==0&&qinput.scalars[1]==-1&&qinput.scalars[2]==-2?ESP_OK:ESP_FAIL);
        int64_t start=esp_timer_get_time();ImtInversion inverse{};
        ESP_ERROR_CHECK(immunotrace_preprocess_sample(workspace,&v.m,&v.t,v.revision,&inverse));
        ESP_ERROR_CHECK(immunotrace014_pack_features(&v.m,&v.t,&inverse,v.revision,&model_inputs));
        ESP_ERROR_CHECK(immunotrace014_quantize_features(&model_inputs,&input_exponents,&qinput));
        bool input_match=std::memcmp(qinput.sers_nwc,v.sers,4608)==0&&std::memcmp(qinput.scalars,v.scalars,135)==0;
        if(!input_match)std::printf("{\"id\":\"%s\",\"input_lsb_parity\":false,\"passed\":false}\n",v.id);
        ESP_ERROR_CHECK(input_match&&inverse.valid_mask==v.valid&&inverse.qc_mask==v.qc?ESP_OK:ESP_FAIL);
        int64_t preproc_end=esp_timer_get_time();model.run(inputs,dl::RUNTIME_MODE_SINGLE_CORE,outputs);int64_t infer_end=esp_timer_get_time();
        Imt014ClinicalOutput clinical{};ESP_ERROR_CHECK(imt014_apply_policy(&model_inputs,&qoutput,inverse.valid_mask,v.revision,&clinical));
        Imt014HilPacket520 packet{};ESP_ERROR_CHECK(imt014_serialize_clinical520(&clinical,v.revision,&packet));int64_t finish=esp_timer_get_time();
        unsigned max_lsb=0,max_ulp=0;float max_abs=0;
        for(unsigned i=0;i<18;++i)max_lsb=std::max(max_lsb,unsigned(std::abs(int(qoutput.delta_log[i])-int(v.delta[i]))));
        for(unsigned i=0;i<4;++i)max_lsb=std::max(max_lsb,unsigned(std::abs(int(qoutput.direct_log[i])-int(v.direct[i]))));
        for(unsigned i=0;i<22;++i) {float expected;std::memcpy(&expected,&v.log_bits[i],4);float actual=clinical.diagnostic.concentration_log[i];max_abs=std::max(max_abs,std::fabs(actual-expected));max_ulp=std::max(max_ulp,ulps(actual,expected));}
        const int64_t pre=preproc_end-start,inf=infer_end-preproc_end,total=finish-start;
        const bool timing=pre<64000&&inf<42000&&total<110000;
        const bool ok=timing&&max_lsb==0&&max_ulp==0&&std::isnan(clinical.clinical_isf[6])&&!(clinical.diagnostic.calibrated_valid_mask&(1u<<6));passed &= ok;
        std::printf("{\"id\":\"%s\",\"revision\":%lu,\"input_lsb_difference\":0,\"max_output_lsb_delta\":%u,\"max_abs_output_delta\":%.9g,\"max_output_ulp_delta\":%u,\"preproc_us\":%lld,\"pinn_infer_us\":%lld,\"total_edge_us\":%lld,\"internal_sram_high_water_bytes\":%u,\"psram_high_water_bytes\":%u,\"heap_fields_are_minimum_free\":true,\"task_stack_high_water_bytes\":%u,\"passed\":%s}\n",v.id,(unsigned long)v.revision,max_lsb,double(max_abs),max_ulp,(long long)pre,(long long)inf,(long long)total,unsigned(heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL)),unsigned(heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM)),unsigned(uxTaskGetStackHighWaterMark(nullptr)),ok?"true":"false");
    }
    std::printf("{\"protocol\":\"TP-ML-02\",\"vectors\":10,\"passed\":%s}\n",passed?"true":"false");
    heap_caps_free(workspace);ESP_ERROR_CHECK(passed?ESP_OK:ESP_FAIL);
}
