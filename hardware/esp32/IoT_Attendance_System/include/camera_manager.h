#pragma once
#include <Arduino.h>
#include "esp_camera.h"

bool camera_init();
void camera_warmup_flush(int frames = 3);
bool camera_set_profile(framesize_t frame_size, int jpeg_quality, int sharpness = 2);
void camera_run_benchmark();
camera_fb_t* camera_capture_jpeg();
void camera_release_frame(camera_fb_t* fb);
bool camera_is_ready();
