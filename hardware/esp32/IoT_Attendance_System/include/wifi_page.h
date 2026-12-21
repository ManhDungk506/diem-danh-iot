#pragma once
#include <Arduino.h>

static const char WIFI_PAGE[] PROGMEM = R"html(<!doctype html>
<html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Wi-Fi điểm danh</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#edf3f7;font:16px/1.48 system-ui;color:#102b3c}
main{margin:6vh auto;padding:24px;max-width:430px;background:white;border-radius:18px}
small{font-weight:bold;color:#00665c;letter-spacing:1.4px}
h1{font-size:26px;margin:8px 0}p{color:#405768;font-size:15px}
label{display:block;font-weight:600;margin-top:16px}input,button,select{font:inherit;padding:12px;border-radius:9px;width:100%;margin:6px 0;border:1px solid #aec0cb;background:white;color:inherit}
button{background:#00665c;color:white;border:0;font-weight:bold;cursor:pointer}
a{color:#00665c}output{display:block;background:#edf7f6;border-radius:9px;padding:12px}
</style><main><small>ESP32-S3 · ĐIỂM DANH</small><h1>Kết nối Wi-Fi</h1>
<output id="status">%STATUS%</output>
<form method="post" action="/save" autocomplete="off">
<input type="hidden" name="nonce" value="%NONCE%">
<label for="nets">Mạng 2,4 GHz gần đây</label>
<select id="nets" onchange="document.getElementById('ssid').value=this.value"><option value="">Chọn mạng hoặc nhập tên</option>%OPTIONS%</select>
<a href="/scan?n=%NONCE%">Quét lại</a>
<label for="ssid">Tên Wi-Fi</label><input id="ssid" name="ssid" maxlength="32" required autocapitalize="none" spellcheck="false">
<label for="pass">Mật khẩu</label><input id="pass" name="pass" type="password" maxlength="63" autocomplete="new-password">
<p>Nếu dùng chính điện thoại này phát Wi-Fi, hãy nhập tên và mật khẩu điểm phát sóng. Sau khi bấm kết nối, bật ngay điểm phát sóng trong vòng 60 giây.</p>
<button>Kết nối và lưu</button></form>
<p>Khi kết nối thành công, mạch sẽ tắt mạng cài đặt. Nếu không, hãy xem lại trạng thái trên trang này.</p>
</main></html>)html";
