#include <stdint.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "esp_log.h"
#include "esp_timer.h"
extern bool wake_init(void);
extern int wake_step(const int16_t *audio);
#include "settings.h"
#include "pump.h"
#if DOVE_COLLECTION
#include "collection.h"
#endif
#if DOVE_CAPTURE
#include "capture.h"
#endif


// CoreZero S3 header pins 12, 35, 38, 40, 22 and 16 respectively.
#define BCLK GPIO_NUM_8
#define LRCLK GPIO_NUM_7
#define MIC_DATA GPIO_NUM_15
#define SPEAKER_DATA GPIO_NUM_9
#define LED GPIO_NUM_39
#define BUTTON GPIO_NUM_41
#define FS 16000
#define BLOCK 160
#define BEEP_SAMPLES 2240
#define GAIN 16
static i2s_chan_handle_t tx, rx;
static TaskHandle_t feedback_task;
static int16_t beep[BEEP_SAMPLES];
#if DOVE_ONE_WIRE
#include "reply.h"
#define REPLY_SAMPLES (sizeof(reply)/sizeof(reply[0]))
_Static_assert(REPLY_SAMPLES >= 87 * BLOCK && REPLY_SAMPLES % BLOCK == 0, "Regenerate reply.h");
_Static_assert(OUTPUT_DIVISOR > 0, "Check speaker level");
static atomic_bool playing;
#endif
static const char *TAG="MIC2";

static void start_audio(void) {
    gpio_config_t button={.pin_bit_mask=1ULL<<BUTTON,.mode=GPIO_MODE_INPUT,
        .pull_up_en=GPIO_PULLUP_ENABLE,.intr_type=GPIO_INTR_DISABLE};
    ESP_ERROR_CHECK(gpio_config(&button));
    ESP_ERROR_CHECK(gpio_reset_pin(LED));
    ESP_ERROR_CHECK(gpio_set_direction(LED,GPIO_MODE_INPUT_OUTPUT));
    ESP_ERROR_CHECK(gpio_set_level(LED,0));
    i2s_chan_config_t bus=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
    bus.dma_desc_num=6;
    bus.dma_frame_num=BLOCK;
    bus.auto_clear_after_cb=true;
    ESP_ERROR_CHECK(i2s_new_channel(&bus,&tx,&rx));
    i2s_std_config_t fmt={
        .clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(FS),
        .slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT,I2S_SLOT_MODE_STEREO),
        .gpio_cfg={.mclk=I2S_GPIO_UNUSED,.bclk=BCLK,.ws=LRCLK,.dout=SPEAKER_DATA,.din=MIC_DATA}
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(tx,&fmt));
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx,&fmt));
    ESP_ERROR_CHECK(gpio_set_pull_mode(MIC_DATA,GPIO_PULLDOWN_ONLY));
    ESP_ERROR_CHECK(i2s_channel_enable(tx));
    ESP_ERROR_CHECK(i2s_channel_enable(rx));
    for(int i=0;i<BEEP_SAMPLES;i++){
        float env=fminf(1.f,fminf(i,BEEP_SAMPLES-1-i)/128.f);
        beep[i]=(int16_t)(env*2700.f*sinf(2.f*M_PI*880.f*i/FS));
    }
}

static bool play(const int16_t *samples,int count) {
    int32_t stereo[BLOCK*2];
    for(int pos=0;pos<count;pos+=BLOCK){
        for(int i=0;i<BLOCK;i++){
            int32_t val=(pos+i<count)?(int32_t)samples[pos+i]*65536:0;
            stereo[2*i]=stereo[2*i+1]=val;
        }
        size_t sent=0;
        esp_err_t err=i2s_channel_write(tx,stereo,sizeof(stereo),&sent,250);
        if(err!=ESP_OK || sent!=sizeof(stereo)){
            ESP_LOGE(TAG,"TX error %s bytes=%u",esp_err_to_name(err),(unsigned)sent);
            return false;
        }
    }
    return true;
}

#if DOVE_ONE_WIRE
// A separate task streams 10 ms at a time. The pump has its own one-shot timer.
static void feedback(void *arg) {
    for(;;){
        ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
        int32_t stereo[BLOCK*2];
        int edges=0;
        const int64_t start=esp_timer_get_time();
        size_t pos=0;
        for(;pos<REPLY_SAMPLES;pos+=BLOCK){
            const unsigned frame=pos/BLOCK;
            if(frame<87 && (frame%29==0 || frame%29==16)){
                const int level=frame%29==0;
                ESP_ERROR_CHECK(gpio_set_level(LED,level));
                edges+=gpio_get_level(LED)==level;
            }
            for(int i=0;i<BLOCK;i++){
                int32_t val=(int32_t)reply[pos+i]*65536/OUTPUT_DIVISOR;
                stereo[2*i]=stereo[2*i+1]=val;
            }
            size_t sent=0;
            esp_err_t err=i2s_channel_write(tx,stereo,sizeof(stereo),&sent,250);
            if(err!=ESP_OK || sent!=sizeof(stereo)){
                ESP_LOGE(TAG,"TX error %s bytes=%u",esp_err_to_name(err),(unsigned)sent);
                break;
            }
        }
        ESP_ERROR_CHECK(gpio_set_level(LED,0));
        // Drain queued DMA blocks before allowing the microphone to rearm.
        vTaskDelay(pdMS_TO_TICKS(80));
        ESP_LOGI(TAG,"reply blocks=%u/%u LED=%d/6 elapsed=%lldms",
            (unsigned)(pos/BLOCK),(unsigned)(REPLY_SAMPLES/BLOCK),edges,(long long)((esp_timer_get_time()-start)/1000));
        atomic_store(&playing,false);
    }
}

static void start_reply(void){
    atomic_store(&playing,true);
    xTaskNotifyGive(feedback_task);
}

#else
static void feedback(void *arg) {
    for(;;){
        uint32_t msg=0;
        xTaskNotifyWait(0,UINT32_MAX,&msg,portMAX_DELAY);
        if(msg!=1)continue;
        TickType_t next=xTaskGetTickCount();
        int edges=0;
        for(int i=0;i<3;i++){
            ESP_ERROR_CHECK(gpio_set_level(LED,1));
            edges+=gpio_get_level(LED)==1;
            if(i==0)play(beep,BEEP_SAMPLES);
            vTaskDelayUntil(&next,pdMS_TO_TICKS(160));
            ESP_ERROR_CHECK(gpio_set_level(LED,0));
            edges+=gpio_get_level(LED)==0;
            vTaskDelayUntil(&next,pdMS_TO_TICKS(130));
        }
        ESP_LOGI(TAG,"feedback: LED pin levels %d/6, 880 Hz beep",edges);
    }
}

static void start_reply(void){
    xTaskNotify(feedback_task,1,eSetValueWithOverwrite);
}
#endif

void app_main(void) {
    pump_init();
    vTaskDelay(pdMS_TO_TICKS(800));
    start_audio();
    if(!wake_init()){ESP_LOGE(TAG,"microWakeWord init failed");return;}
    const int n=BLOCK;
    int32_t *raw=calloc(2*n,sizeof(int32_t));
    int16_t *mono=calloc(n,sizeof(int16_t));
    if(n<=0 || !raw || !mono || (!DOVE_COLLECTION &&
       xTaskCreatePinnedToCore(feedback,"feedback",6144,NULL,5,&feedback_task,1)!=pdPASS)){
        ESP_LOGE(TAG,"audio setup failed");
        return;
    }
    if(play(beep,BEEP_SAMPLES)){
        vTaskDelay(pdMS_TO_TICKS(80));
        ESP_LOGI(TAG,"Startup beep: 880 Hz, %d ms",BEEP_SAMPLES*1000/FS);
    }
    ESP_LOGI(TAG,"READY offline | Dove | MIC+ | microWakeWord | %d Hz | frame=%d | BCLK=8 WS=7 DIN=15 DOUT=9 LED=39",FS,n);
    int scores[WINDOW]={0}, sum_scores=0, head=0, best_score=0, frames=0;
    int64_t max_us=0;
    ESP_LOGI(TAG,"cutoff=%d/256 window=%d gate=%d/110 minRMS=%d pump=%d",CUTOFF,WINDOW,MIN_ACTIVE,MIN_RMS,PUMP_ENABLED);
    ESP_LOGI(TAG,"one_wire=%d run=%dms cooldown=%dms",DOVE_ONE_WIRE,PULSE_MS,COOLDOWN_MS);
#if DOVE_V8_DISPENSER
    ESP_LOGI(TAG,"V8 dispenser | model=9caacc5f | GPIO1 | spoken reply | collection=0");
#endif
#if DOVE_ADAPTIVE_GATE
    ESP_LOGI(TAG,"Adaptive activity gate | background RMS on/off=%.0f/%.0f | multipliers=%.2f/%.2f",
             ACTIVITY_NOISY_ENTER_RMS,ACTIVITY_NOISY_EXIT_RMS,
             ACTIVITY_NOISE_MULTIPLIER,ACTIVITY_NOISY_MULTIPLIER);
#endif
#if DOVE_COLLECTION
    _Static_assert(BLOCK == COLLECTION_SAMPLES && FS == COLLECTION_SAMPLE_RATE, "USB audio format mismatch");
    ESP_LOGI(TAG,"COLLECTION USB ready | %d Hz PCM16 mono",FS);
    ESP_ERROR_CHECK(collection_init());
#endif
#if DOVE_CAPTURE
    // Detection keeps working without the partition. Only the recordings are lost.
    const esp_err_t capture_status=capture_init();
    if(capture_status!=ESP_OK)ESP_LOGW(TAG,"capture disabled: %s",esp_err_to_name(capture_status));
    ESP_LOGI(TAG,"capture=%d near_misses=%d",capture_status==ESP_OK,DOVE_CAPTURE_NEAR);
#endif
    int no_signal=0;
    uint8_t active_hist[110]={0};
    int activity=0, cursor=0, max_activity=0, blocked=0;
    int candidate_max=0, candidate_active=0;
    float noise=3.f, max_rms=0;
    bool noisy_background=false;
    int64_t next_arm_log=0;
    int data_frames=0;
    float gain=GAIN;
    float dc[2]={0},energy[2]={0};
    int ch=1, peaks[2]={0}, clipping=0, triggers=0;
    int64_t next_log=0,armed_at=esp_timer_get_time()+500000;
    int pressed=0;
    bool released=false;
#if DOVE_COLLECTION || DOVE_CAPTURE
    int16_t captured[BLOCK];
#endif
    for(;;){
        size_t bytes=0;
        esp_err_t err=i2s_channel_read(rx,raw,n*8,&bytes,500);
        if(err!=ESP_OK || bytes!=n*8){
            ESP_LOGE(TAG,"RX error %s bytes=%u",esp_err_to_name(err),(unsigned)bytes);
#if DOVE_COLLECTION
            collection_skip_frame();
#endif
            continue;
        }
        // Reject DC on both slots. Keep the more active slot with hysteresis.
        float sum[2]={0};
        bool has_data=false;
        int frame_peak[2]={0};
        for(int i=0;i<n;i++){
            for(int j=0;j<2;j++){
                if(raw[2*i+j]>>8)has_data=true;
                float x=(float)raw[2*i+j]/65536.f;
                dc[j]+=0.018f*(x-dc[j]);
                // Retain fractional bits until after digital gain, even on quiet ICS-43432 units.
                int centered=(int)((x-dc[j])*256.f);
                raw[2*i+j]=centered;
                int a=abs(centered)/256;
                sum[j]+=a;
                if(a>frame_peak[j])frame_peak[j]=a;
                if(a>peaks[j])peaks[j]=a;
            }
        }
        data_frames+=has_data;
        for(int j=0;j<2;j++)energy[j]=0.9f*energy[j]+0.1f*sum[j];
        if(energy[1-ch]>3.f*energy[ch])ch=1-ch;
        // Reduce gain immediately on loud syllables, recover over several frames.
        const float limit=29000.f/(1+frame_peak[ch]);
        gain=fminf(limit,gain+0.04f*(GAIN-gain));
        int64_t now=esp_timer_get_time();
#if DOVE_ONE_WIRE
        // Suppress speaker feedback. A button check has no motor cooldown.
        if(atomic_load(&playing))armed_at=now+(pump_ready()?800000:200000);
#endif
        if(!DOVE_COLLECTION && gpio_get_level(BUTTON)){
            pressed=0;
            released=true;
        }else if(!DOVE_COLLECTION && released && ++pressed>=100){
            released=false;
            if(now>=armed_at && frames>150 && (!DOVE_ONE_WIRE || pump_ready())){
                ESP_LOGI(TAG,"BUTTON feedback check only");
                start_reply();
                armed_at=now+1600000;
            }
        }
        const bool listening = now>=armed_at;
        float power_rms=0;
        for(int i=0;i<n;i++){
            float sample=raw[2*i+ch]/256.f;
            power_rms+=sample*sample;
            int val=(int)(sample*gain);
            if(abs(val)>32767)clipping++;
            const int16_t pcm=val>32767?32767:val< -32768?-32768:val;
            mono[i]=listening?pcm:0;
#if DOVE_COLLECTION || DOVE_CAPTURE
            captured[i]=pcm;
#endif
        }
        float rms=sqrtf(power_rms/n);
        max_rms=fmaxf(rms,max_rms);
        // Estimate background slowly upwards and quickly downwards. Require sustained sound.
        if(now>=armed_at){
            if(rms<noise)noise+=0.08f*(rms-noise);
            else noise+=0.004f*fminf(rms-noise,noise+1);
#if DOVE_ADAPTIVE_GATE
            // Use the slow noise floor with hysteresis so a syllable doesn't switch modes.
            noisy_background=noise>=(noisy_background?ACTIVITY_NOISY_EXIT_RMS:ACTIVITY_NOISY_ENTER_RMS);
#endif
        }
        const float multiplier=noisy_background?ACTIVITY_NOISY_MULTIPLIER:ACTIVITY_NOISE_MULTIPLIER;
        const float threshold=fmaxf((float)MIN_RMS,multiplier*noise);
        activity-=active_hist[cursor];
        active_hist[cursor]=(now>=armed_at && rms>=threshold);
        activity+=active_hist[cursor];
        cursor=(cursor+1)%110;
        if(activity>max_activity)max_activity=activity;
        int score=wake_step(mono);
#if DOVE_CAPTURE
        capture_feed(captured,score);
#endif
#if DOVE_COLLECTION
        bool detected=false;
#endif
        int64_t elapsed=esp_timer_get_time()-now;
        if(elapsed>max_us)max_us=elapsed;
        frames++;
        if(score>=0){
            sum_scores+=score-scores[head];
            scores[head]=score;
            head=(head+1)%WINDOW;
            if(sum_scores/WINDOW>best_score)best_score=sum_scores/WINDOW;
        }
        if(score>=0 && now>=armed_at && frames>150){
            if(sum_scores>=220*WINDOW && sum_scores>candidate_max){
                candidate_max=sum_scores;
                candidate_active=activity;
            }else if(candidate_max && sum_scores<120*WINDOW){
                if(now>=next_arm_log){
                    ESP_LOGI(TAG,"REJECTED peak=%d/256 active=%d noise=%.1f",candidate_max/WINDOW,candidate_active,noise);
                    next_arm_log=now+350000;
                }
                blocked++;
#if DOVE_CAPTURE && DOVE_CAPTURE_NEAR
                capture_trigger(CAPTURE_REJECTED,candidate_max,candidate_active,noise,noisy_background);
#endif
                candidate_max=0;
            }
        }
        if(score>=0 && sum_scores>=CUTOFF*WINDOW && activity>=MIN_ACTIVE && now>=armed_at && frames>150
           && (!DOVE_ONE_WIRE || pump_ready())){
            // The starter still beeps on a hit during cooldown.
            const bool accepted=pump_request();
            if(!DOVE_ONE_WIRE || accepted){
                if(!DOVE_COLLECTION)start_reply();
                candidate_max=0;
                triggers++;
                ESP_LOGI(TAG,"DETECTED wake phrase #%d score=%d/256 active=%d floor=%.1f",triggers,sum_scores/WINDOW,activity,noise);
                armed_at=now+1600000;
#if DOVE_CAPTURE
                capture_trigger(CAPTURE_DETECTED,sum_scores,activity,noise,noisy_background);
#endif
#if DOVE_COLLECTION
                detected=true;
#endif
            }
        }
#if DOVE_COLLECTION
        collection_publish(captured,score,sum_scores,activity,listening,detected,noisy_background);
#endif
        if(now>=next_log){
            no_signal=data_frames==0?no_signal+1:0;
            if(no_signal%10==3)ESP_LOGW(TAG,"NO MIC SIGNAL on either I2S slot. Check MIC+ connection and power.");
            ESP_LOGI(TAG,"mic=%c peak L=%d R=%d clip=%d armed=%d detections=%d max=%d/256 cpu_peak=%lldus frames=%d nonzero24=%d",ch?'R':'L',peaks[0],peaks[1],clipping,now>=armed_at && (!DOVE_ONE_WIRE || pump_ready()),triggers,best_score,(long long)max_us,frames,data_frames);
            ESP_LOGI(TAG,"rmsMax=%.1f noise=%.1f min=%.1f activeMax=%d rejected=%d",max_rms,noise,threshold,max_activity,blocked);
            max_rms=0;
            max_activity=0;
            data_frames=0;
            best_score=0;
            max_us=0;
            next_log=now+1000000;
            peaks[0]=peaks[1]=clipping=0;
        }
    }
}
