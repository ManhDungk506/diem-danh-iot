#include "camera_manager.h"
#include "pin_config.h"

static bool s_camera_ready = false;

bool camera_init() {
    camera_config_t config;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer   = LEDC_TIMER_0;
    config.pin_d0       = CAM_PIN_D0;
    config.pin_d1       = CAM_PIN_D1;
    config.pin_d2       = CAM_PIN_D2;
    config.pin_d3       = CAM_PIN_D3;
    config.pin_d4       = CAM_PIN_D4;
    config.pin_d5       = CAM_PIN_D5;
    config.pin_d6       = CAM_PIN_D6;
    config.pin_d7       = CAM_PIN_D7;
    config.pin_xclk     = CAM_PIN_XCLK;
    config.pin_pclk     = CAM_PIN_PCLK;
    config.pin_vsync    = CAM_PIN_VSYNC;
    config.pin_href     = CAM_PIN_HREF;
    config.pin_sccb_sda = CAM_PIN_SIOD;
    config.pin_sccb_scl = CAM_PIN_SIOC;
    config.pin_pwdn     = CAM_PIN_PWDN;
    config.pin_reset    = CAM_PIN_RESET;

    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    // Cap phat buffer PSRAM muc SVGA de co the chuyen linh hoat giua VGA (640x480) va SVGA (800x600)
    config.frame_size   = FRAMESIZE_SVGA;
    config.jpeg_quality = 10;

    if (psramFound()) {
        Serial.printf("[CAM] Phat hien PSRAM: %u bytes. Su dung 2 frame buffer.\n", ESP.getPsramSize());
        config.fb_location = CAMERA_FB_IN_PSRAM;
        config.fb_count    = 2;
        config.grab_mode   = CAMERA_GRAB_LATEST;
    } else {
        Serial.println("[CAM] CANH BAO: Khong phat hien PSRAM! Kiem tra cau hinh board_build.psram_type=opi.");
        config.fb_location = CAMERA_FB_IN_DRAM;
        config.fb_count    = 1;
        config.grab_mode   = CAMERA_GRAB_WHEN_EMPTY;
    }

    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("[CAM] Loi khoi tao camera OV3660: 0x%x\n", err);
        s_camera_ready = false;
        return false;
    }

    // Tinh chinh cam bien OV3660 cho anh chup trong nha ro net va phoi sang on dinh
    sensor_t* s = esp_camera_sensor_get();
    if (s != nullptr) {
        Serial.printf("[CAM] Sensor PID: 0x%02X\n", s->id.PID);
        if (s->id.PID == OV3660_PID) {
            s->set_vflip(s, 1);                      // Giu nguyen huong anh da test
            s->set_hmirror(s, 0);
            s->set_exposure_ctrl(s, 1);              // Bat tu dong phoi sang (AEC)
            s->set_aec2(s, 1);                       // Bat AEC DSP
            s->set_ae_level(s, 1);                   // Tang nhe phoi sang trong nha (+1)
            s->set_gain_ctrl(s, 1);                  // Bat tu dong tang loi (AGC)
            s->set_gainceiling(s, GAINCEILING_4X);   // Giam nhieu hat khi phoi sang
            s->set_whitebal(s, 1);                   // Bat can bang trang (AWB)
            s->set_awb_gain(s, 1);
            s->set_sharpness(s, 2);                  // ISP sharpness phan cung OV3660
            s->set_contrast(s, 1);
            s->set_brightness(s, 0);
            s->set_saturation(s, 0);
            s->set_denoise(s, 0);                    // Tat denoise manh de tranh lam bet canh
        }
    }

    s_camera_ready = true;
    // Mac dinh dung VGA 640x480 chat luong JPEG 8 (chi tiet cao, nhanh qua Wi-Fi)
    camera_set_profile(FRAMESIZE_VGA, 8, 2);
    Serial.println("[CAM] Khoi tao camera OV3660 thanh cong (VGA 640x480, JPEG Q=8, sharpness=2, AEC2 ON)!");
    return true;
}

void camera_warmup_flush(int frames) {
    if (!s_camera_ready) return;
    for (int i = 0; i < frames; i++) {
        camera_fb_t* stale = esp_camera_fb_get();
        if (stale) {
            esp_camera_fb_return(stale);
        }
        delay(45);
    }
}

static bool is_valid_jpeg_fb(const camera_fb_t* fb) {
    if (!fb || !fb->buf || fb->len < 4000) return false;
    if (fb->buf[0] != 0xFF || fb->buf[1] != 0xD8) return false;
    if (fb->buf[fb->len - 2] != 0xFF || fb->buf[fb->len - 1] != 0xD9) return false;
    return true;
}

bool camera_set_profile(framesize_t frame_size, int jpeg_quality, int sharpness) {
    if (!s_camera_ready) return false;
    sensor_t* s = esp_camera_sensor_get();
    if (!s) return false;
    s->set_framesize(s, frame_size);
    s->set_quality(s, jpeg_quality);
    s->set_sharpness(s, sharpness);
    delay(120);
    camera_warmup_flush(3);
    Serial.printf("[CAM] Profile: framesize=%d | quality=%d | sharpness=%d | status.sharpness=%d\n",
                  (int)frame_size, jpeg_quality, sharpness, s->status.sharpness);
    return true;
}

void camera_run_benchmark() {
    if (!s_camera_ready) {
        Serial.println("[CAM][BENCH] Camera chua san sang!");
        return;
    }
    struct BenchCfg { const char* name; framesize_t fs; int q; };
    BenchCfg cfgs[] = {
        {"VGA_640x480_Q10",  FRAMESIZE_VGA,  10},
        {"VGA_640x480_Q8",   FRAMESIZE_VGA,  8},
        {"SVGA_800x600_Q10", FRAMESIZE_SVGA, 10},
        {"SVGA_800x600_Q8",  FRAMESIZE_SVGA, 8},
    };
    Serial.println("---------- [OV3660 CAMERA BENCHMARK] ----------");
    for (int i = 0; i < 4; i++) {
        camera_set_profile(cfgs[i].fs, cfgs[i].q, 2);
        unsigned long t0 = millis();
        camera_fb_t* fb = camera_capture_jpeg();
        unsigned long dt = millis() - t0;
        if (fb) {
            Serial.printf("[CAM][BENCH] %-18s -> %ux%u | %u bytes | %lu ms | valid=OK\n",
                          cfgs[i].name, fb->width, fb->height, fb->len, dt);
            camera_release_frame(fb);
        } else {
            Serial.printf("[CAM][BENCH] %-18s -> CAPTURE FAILED (%lu ms)\n", cfgs[i].name, dt);
        }
    }
    // Khoi phuc cau hinh mac dinh sau benchmark
    camera_set_profile(FRAMESIZE_VGA, 8, 2);
    Serial.println("-----------------------------------------------");
}

camera_fb_t* camera_capture_jpeg() {
    if (!s_camera_ready) {
        Serial.println("[CAM] Loi: Camera chua san sang!");
        return nullptr;
    }

    // Xa 3 frame cu trong PSRAM ring buffer de loai bo frame dong tu luc dem nguoc va on dinh AEC/AWB
    camera_warmup_flush(3);

    for (int attempt = 0; attempt < 2; attempt++) {
        camera_fb_t* fb = esp_camera_fb_get();
        if (!fb) {
            Serial.printf("[CAM] Loi: esp_camera_fb_get tra nullptr (thu %d/2)\n", attempt + 1);
            delay(40);
            continue;
        }
        if (!is_valid_jpeg_fb(fb)) {
            Serial.printf("[CAM] Canh bao: Frame JPEG loi hoac qua nho (%u bytes), huy va thu lai...\n", fb->len);
            esp_camera_fb_return(fb);
            delay(40);
            continue;
        }
        Serial.printf("[CAM] Da chup anh JPEG hop le: %ux%u | %u bytes\n", fb->width, fb->height, fb->len);
        return fb;
    }

    Serial.println("[CAM] Loi: Khong lay duoc frame JPEG hop le sau 2 lan thu!");
    return nullptr;
}

void camera_release_frame(camera_fb_t* fb) {
    if (fb) {
        esp_camera_fb_return(fb);
    }
}

bool camera_is_ready() {
    return s_camera_ready;
}
