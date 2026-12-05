#pragma once
#include <Arduino.h>
#include "esp_camera.h"

bool camera_init();
camera_fb_t* camera_capture_jpeg();
void camera_release_frame(camera_fb_t* fb);
bool camera_is_ready();
