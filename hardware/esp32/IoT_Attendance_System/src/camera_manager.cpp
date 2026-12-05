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
    config.frame_size   = FRAMESIZE_VGA; // 640x480: toi uu cho YuNet + SFace va Wi-Fi upload
    config.jpeg_quality = 12;            // 10-15 cho anh net, dung luong ~25-45KB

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

    // Tinh chinh cam bien OV3660 (lat anh neu module lap nguoc)
    sensor_t* s = esp_camera_sensor_get();
    if (s != nullptr) {
        Serial.printf("[CAM] Sensor PID: 0x%02X\n", s->id.PID);
        if (s->id.PID == OV3660_PID) {
            s->set_vflip(s, 1);      // Lat doc mac dinh cho OV3660 tren nhieu mach S3
            s->set_brightness(s, 1); // Tang sang nhe
            s->set_saturation(s, 0);
        }
    }

    s_camera_ready = true;
    Serial.println("[CAM] Khoi tao camera OV3660 thanh cong!");
    return true;
}

camera_fb_t* camera_capture_jpeg() {
    if (!s_camera_ready) {
        Serial.println("[CAM] Loi: Camera chua san sang!");
        return nullptr;
    }

    // Bo 1 frame cu de dam bao anh chup la frame moi nhat ngay thoi diem hien tai
    camera_fb_t* stale = esp_camera_fb_get();
    if (stale) {
        esp_camera_fb_return(stale);
    }

    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
        Serial.println("[CAM] Loi: Khong chup duoc khung hinh JPEG!");
        return nullptr;
    }

    Serial.printf("[CAM] Da chup anh JPEG: %ux%u, kich thuoc %u bytes\n",
                  fb->width, fb->height, fb->len);
    return fb;
}

void camera_release_frame(camera_fb_t* fb) {
    if (fb) {
        esp_camera_fb_return(fb);
    }
}

bool camera_is_ready() {
    return s_camera_ready;
}
