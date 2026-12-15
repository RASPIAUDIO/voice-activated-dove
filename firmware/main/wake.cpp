#include <algorithm>
#include <cstdint>
#include "esp_log.h"
#include "frontend_util.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_resource_variable.h"
extern const unsigned char model_data[] asm("_binary_wake_tflite_start");

static FrontendState front{};
static tflite::MicroMutableOpResolver<18> resolver;
static tflite::MicroInterpreter *engine;
alignas(16) static uint8_t arena[49152];
extern "C" bool wake_init(void){
  FrontendConfig cfg{};
  FrontendFillConfigWithDefaults(&cfg);
  cfg.window.size_ms=30;
  cfg.window.step_size_ms=10;
  cfg.filterbank.num_channels=40;
  cfg.filterbank.lower_band_limit=125;
  cfg.filterbank.upper_band_limit=7500;
  cfg.noise_reduction.smoothing_bits=10;
  cfg.noise_reduction.even_smoothing=0.025f;
  cfg.noise_reduction.odd_smoothing=0.06f;
  cfg.noise_reduction.min_signal_remaining=0.05f;
  cfg.pcan_gain_control.enable_pcan=true;
  cfg.pcan_gain_control.strength=.95f;
  cfg.pcan_gain_control.offset=80;
  cfg.pcan_gain_control.gain_bits=21;
  cfg.log_scale.enable_log=true;
  cfg.log_scale.scale_shift=6;
  if(!FrontendPopulateState(&cfg,&front,16000))return false;
  resolver.AddCallOnce(); resolver.AddVarHandle(); resolver.AddReshape();
  resolver.AddReadVariable(); resolver.AddStridedSlice();resolver.AddConcatenation();
  resolver.AddAssignVariable(); resolver.AddConv2D();resolver.AddMul();resolver.AddAdd();
  resolver.AddMean();resolver.AddFullyConnected();resolver.AddLogistic();
  resolver.AddQuantize();resolver.AddDepthwiseConv2D();resolver.AddDequantize();
  resolver.AddAveragePool2D();resolver.AddSplitV();
  auto *alloc=tflite::MicroAllocator::Create(arena,sizeof(arena));
  auto *vars=tflite::MicroResourceVariables::Create(alloc,16);
  static tflite::MicroInterpreter interpreter(tflite::GetModel(model_data),resolver,alloc,vars);
  engine=&interpreter;
  if(engine->AllocateTensors()!=kTfLiteOk)return false;
  auto *in=engine->input(0);
  auto *out=engine->output(0);
  ESP_LOGI("microWakeWord","arena=%u, in=%u scale=%.6f zero=%d, out=%u scale=%.6f zero=%d",
      (unsigned)engine->arena_used_bytes(),(unsigned)in->bytes,in->params.scale,in->params.zero_point,
      (unsigned)out->bytes,out->params.scale,out->params.zero_point);
  return in->type==kTfLiteInt8 && in->bytes==120 && out->type==kTfLiteUInt8 && out->bytes==1;
}
extern "C" int wake_step(const int16_t *audio){
  static int k=0;
  size_t used=0;
  auto f=FrontendProcessSamples(&front,audio,160,&used);
  if(!f.size)return -1;
  if(used!=160 || f.size!=40)abort();
  auto *in=engine->input(0)->data.int8;
  for(int j=0;j<40;j++)in[k*40+j]=std::min(255,(f.values[j]*256+333)/666)-128;
  if(++k<3)return -1;
  k=0;
  if(engine->Invoke()!=kTfLiteOk)abort();
  return engine->output(0)->data.uint8[0];
}
