/**
 * FIRMWARE THIẾT BỊ ĐIỂM DANH SINH VIÊN BẰNG ESP32 & IOT
 * Ngôn ngữ: C++ (Arduino IDE / PlatformIO)
 * Hỗ trợ: ESP32 NodeMCU, LCD I2C 2004/1602, Dual LED, Active Buzzer
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ArduinoJson.h>

// ==========================================
// 1. CẤU HÌNH KẾT NỐI WI-FI & BACKEND SERVER
// ==========================================
const char* WIFI_SSID     = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Địa chỉ IP của máy chủ backend FastAPI (cùng mạng Wi-Fi LAN)
const char* SERVER_URL    = "http://192.168.1.100:8000/api/v1/attendance/qr/validate";
const char* DEVICE_CODE   = "DEV_ESP32_LAB302";

// ==========================================
// 2. KHỞI TẠO CHÂN GPIO & MÀN HÌNH LCD
// ==========================================
#define PIN_LED_GREEN  18
#define PIN_LED_RED    19
#define PIN_BUZZER     23
#define RXD2           16
#define TXD2           17

// Khởi tạo LCD I2C tại địa chỉ 0x27 (20 cột x 4 hàng)
LiquidCrystal_I2C lcd(0x27, 20, 4);

void updateLCD(const char* l1, const char* l2, const char* l3, const char* l4) {
  lcd.clear();
  lcd.setCursor(0, 0); lcd.print(l1);
  lcd.setCursor(0, 1); lcd.print(l2);
  lcd.setCursor(0, 2); lcd.print(l3);
  lcd.setCursor(0, 3); lcd.print(l4);
}

void triggerSuccess() {
  digitalWrite(PIN_LED_GREEN, HIGH);
  digitalWrite(PIN_LED_RED, LOW);
  
  // Phát 1 tiếng bíp ngắn
  digitalWrite(PIN_BUZZER, HIGH);
  delay(150);
  digitalWrite(PIN_BUZZER, LOW);
  
  delay(2000);
  digitalWrite(PIN_LED_GREEN, LOW);
}

void triggerError() {
  digitalWrite(PIN_LED_GREEN, LOW);
  digitalWrite(PIN_LED_RED, HIGH);
  
  // Phát 2 tiếng bíp cảnh báo lỗi
  digitalWrite(PIN_BUZZER, HIGH); delay(200); digitalWrite(PIN_BUZZER, LOW);
  delay(100);
  digitalWrite(PIN_BUZZER, HIGH); delay(250); digitalWrite(PIN_BUZZER, LOW);
  
  delay(2000);
  digitalWrite(PIN_LED_RED, LOW);
}

void setup() {
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N1, RXD2, TXD2); // Cổng giao tiếp với đầu đọc QR GM65

  // Cấu hình chân GPIO Output
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);

  digitalWrite(PIN_LED_GREEN, LOW);
  digitalWrite(PIN_LED_RED, LOW);
  digitalWrite(PIN_BUZZER, LOW);

  // Khởi động màn hình LCD
  Wire.begin(21, 22);
  lcd.init();
  lcd.backlight();
  updateLCD("HE THONG DIEM DANH", "KHOI DONG ESP32...", "DANG KET NOI WIFI", "");

  // Kết nối Wi-Fi
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  int retry = 0;
  while (WiFi.status() != WL_CONNECTED && retry < 20) {
    delay(500);
    Serial.print(".");
    retry++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi Connected!");
    Serial.print("IP Address: "); Serial.println(WiFi.localIP());
    updateLCD("THIET BI SAN SANG", WiFi.localIP().toString().c_str(), "QUET MA QR THE...", "IOT ATTENDANCE");
  } else {
    updateLCD("LOI KET NOI WIFI", "KIEM TRA MAT KHAU", "KHOI DONG LAI...", "");
  }
}

void loop() {
  // Đọc dữ liệu QR từ đầu đọc qua cổng Serial2
  if (Serial2.available()) {
    String qrString = Serial2.readStringUntil('\n');
    qrString.trim();

    if (qrString.length() > 0) {
      Serial.print("QR Scanned: "); Serial.println(qrString);
      updateLCD("-- DANG TRA CUU --", ("MSSV: " + qrString).c_str(), "XAC MINH MAY CHU...", "");

      // Gửi yêu cầu HTTP POST tới Backend FastAPI
      if (WiFi.status() == WL_CONNECTED) {
        HTTPClient http;
        http.begin(SERVER_URL);
        http.addHeader("Content-Type", "application/json");

        StaticJsonDocument<200> reqDoc;
        reqDoc["mssv"] = qrString;
        String reqPayload;
        serializeJson(reqDoc, reqPayload);

        int httpResponseCode = http.POST(reqPayload);

        if (httpResponseCode == 200) {
          String response = http.getString();
          StaticJsonDocument<512> resDoc;
          deserializeJson(resDoc, response);

          bool isValid = resDoc["is_valid"];
          const char* studentName = resDoc["student_name"];

          if (isValid) {
            updateLCD("-- HOP LE --", ("SV: " + String(studentName)).c_str(), "MO WEBCAM XAC MINH", "XIN MOI NHIN CAMERA");
            triggerSuccess();
          } else {
            const char* msg = resDoc["message"];
            updateLCD("-- THAT BAI --", ("MSSV: " + qrString).c_str(), "LOI: KHONG HOP LE", msg);
            triggerError();
          }
        } else {
          updateLCD("-- LOI MAY CHU --", "KHONG KET NOI HTTP", "MA LOI: " + String(httpResponseCode), "");
          triggerError();
        }
        http.end();
      } else {
        updateLCD("-- MAT KET NOI --", "WIFI DISCONNECTED", "VUI LONG THU LAI", "");
        triggerError();
      }

      // Trở lại màn hình chờ sau khi xử lý
      updateLCD("THIET BI SAN SANG", "DUA THE QR VAO", "HOAC WEBCAM LAPTOP", "IOT ATTENDANCE");
    }
  }

  delay(50);
}
