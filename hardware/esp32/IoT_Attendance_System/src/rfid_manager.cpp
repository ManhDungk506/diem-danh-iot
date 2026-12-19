#include "rfid_manager.h"
#include "pin_config.h"
#include <MFRC522.h>

// Lưu MSSV trên Sector 1 - Block 4 của thẻ MIFARE Classic 1K (16 bytes ASCII)
static const byte MSSV_BLOCK_ADDR = 4;
static MFRC522* mfrc522 = nullptr;
static MFRC522::MIFARE_Key default_key;
static bool s_rfid_ready = false;
static byte s_last_version = 0x00;
static byte s_last_tx_control = 0x00;

static String format_uid(const MFRC522::Uid& uid) {
    String out = "";
    for (byte i = 0; i < uid.size; i++) {
        if (uid.uidByte[i] < 0x10) out += "0";
        out += String(uid.uidByte[i], HEX);
    }
    out.toUpperCase();
    return out;
}

static const char* describe_version(byte ver) {
    switch (ver) {
        case 0x91: return "MFRC522 v1.0 (chuan)";
        case 0x92: return "MFRC522 v2.0 (chuan)";
        case 0x88: return "MFRC522 clone (0x88)";
        case 0x12: return "Counterfeit/FM17522 (0x12)";
        case 0x00: return "LOI SPI: Doc duoc 0x00 (Kiem tra MISO/MOSI/SCK/CS/RST/3.3V)";
        case 0xFF: return "LOI SPI: Doc duoc 0xFF (Day bi dut, sai chan, hoac thieu nguon 3.3V)";
        default:   return "Phien ban la (co phan hoi SPI nhung khong chuan)";
    }
}

static void print_block_hex(const byte* buf, byte len) {
    Serial.print("[RC522] Block 4 HEX: ");
    for (byte i = 0; i < len; i++) {
        if (buf[i] < 0x10) Serial.print("0");
        Serial.print(buf[i], HEX);
        Serial.print(" ");
    }
    Serial.println();
}

static inline void ensure_tft_deselected() {
#if TFT_PIN_CS >= 0
    pinMode(TFT_PIN_CS, OUTPUT);
    digitalWrite(TFT_PIN_CS, HIGH);
#endif
}

static String decode_error_reg(byte err) {
    if (err == 0) return "None";
    String s = "";
    if (err & 0x01) s += "ProtocolErr ";
    if (err & 0x02) s += "ParityErr ";
    if (err & 0x04) s += "CRCErr ";
    if (err & 0x08) s += "CollErr ";
    if (err & 0x10) s += "BufferOvfl ";
    if (err & 0x40) s += "TempErr ";
    if (err & 0x80) s += "WrErr ";
    s.trim();
    return s;
}

static bool detect_and_select_card(bool allow_wakeup, String& out_uid, String& out_type, bool& out_card_detected, String& out_error) {
    ensure_tft_deselected();
    out_uid = "";
    out_type = "";
    out_card_detected = false;
    out_error = "";

    if (!mfrc522 || !s_rfid_ready) {
        out_error = "RC522 chua san sang (VersionReg=0x" + String(s_last_version, HEX) + ", TxCtrl=0x" + String(s_last_tx_control, HEX) + ")";
        return false;
    }

    // Đảm bảo anten RF luôn ở trạng thái bật trước khi quét (chỉ kiểm tra nếu nghi chưa bật)
    if ((s_last_tx_control & 0x03) != 0x03) {
        byte tx_ctrl = mfrc522->PCD_ReadRegister(MFRC522::TxControlReg);
        if ((tx_ctrl & 0x03) != 0x03) {
            Serial.printf("[RC522] CANH BAO: Anten TX1/TX2 bi tat (TxControlReg=0x%02X), dang bat lai...\n", tx_ctrl);
            mfrc522->PCD_AntennaOn();
            tx_ctrl = mfrc522->PCD_ReadRegister(MFRC522::TxControlReg);
        }
        s_last_tx_control = tx_ctrl;
    }

    // Chỉ reset các thanh ghi framing nếu cần (allow_wakeup hoặc vừa gặp giao dịch trước), giữ poll rảnh nhẹ nhất
    if (allow_wakeup) {
        mfrc522->PCD_StopCrypto1();
        mfrc522->PCD_ClearRegisterBitMask(MFRC522::CollReg, 0x80);
    }
    mfrc522->PCD_WriteRegister(MFRC522::TxModeReg, 0x00);
    mfrc522->PCD_WriteRegister(MFRC522::RxModeReg, 0x00);
    mfrc522->PCD_WriteRegister(MFRC522::ModWidthReg, 0x26);
    mfrc522->PCD_WriteRegister(MFRC522::BitFramingReg, 0x07);

    byte atqa[2] = {0, 0};
    byte atqa_len = sizeof(atqa);
    bool via_wakeup = false;
    MFRC522::StatusCode req_status = mfrc522->PICC_RequestA(atqa, &atqa_len);
    bool card_present = (req_status == MFRC522::STATUS_OK || req_status == MFRC522::STATUS_COLLISION);

    if (!card_present && allow_wakeup) {
        // Nếu thẻ đã nằm sẵn trên đầu đọc ở trạng thái HALT, đánh thức bằng WUPA (0x52)
        delay(12);
        atqa[0] = 0;
        atqa[1] = 0;
        atqa_len = sizeof(atqa);
        req_status = mfrc522->PICC_WakeupA(atqa, &atqa_len);
        if (req_status == MFRC522::STATUS_OK || req_status == MFRC522::STATUS_COLLISION) {
            card_present = true;
            via_wakeup = true;
        }
    }

    if (!card_present) {
        out_error = "Khong phat hien the tren dau doc RFID";
        return false;
    }

    out_card_detected = true;
    Serial.printf("[RC522] Phat hien %s! Status=%s | ATQA=0x%02X 0x%02X (len=%d)\n",
                  via_wakeup ? "WUPA" : "REQA",
                  mfrc522->GetStatusCodeName(req_status),
                  atqa[0], atqa[1], atqa_len);

    MFRC522::StatusCode sel_status = MFRC522::STATUS_TIMEOUT;
    int max_select_tries = allow_wakeup ? 4 : 3;
    for (int retry = 0; retry < max_select_tries; retry++) {
        mfrc522->PCD_ClearRegisterBitMask(MFRC522::CollReg, 0x80);
        sel_status = mfrc522->PICC_Select(&(mfrc522->uid));
        if (sel_status == MFRC522::STATUS_OK) break;
        delay(30);
        mfrc522->PCD_WriteRegister(MFRC522::TxModeReg, 0x00);
        mfrc522->PCD_WriteRegister(MFRC522::RxModeReg, 0x00);
        mfrc522->PCD_WriteRegister(MFRC522::ModWidthReg, 0x26);
        atqa_len = sizeof(atqa);
        if (allow_wakeup || (retry % 2 == 1)) {
            mfrc522->PICC_WakeupA(atqa, &atqa_len);
        } else {
            mfrc522->PICC_RequestA(atqa, &atqa_len);
        }
    }

    if (sel_status != MFRC522::STATUS_OK) {
        byte err_reg = mfrc522->PCD_ReadRegister(MFRC522::ErrorReg);
        byte irq_reg = mfrc522->PCD_ReadRegister(MFRC522::ComIrqReg);
        byte rx_gain = mfrc522->PCD_GetAntennaGain();
        Serial.printf("[RC522][TECH] Doc UID that bai (PICC_Select=%s, ATQA=0x%02X%02X, ErrorReg=0x%02X [%s], ComIrqReg=0x%02X, RxGain=0x%02X)\n",
                      mfrc522->GetStatusCodeName(sel_status), atqa[0], atqa[1],
                      err_reg, decode_error_reg(err_reg).c_str(), irq_reg, rx_gain);
        Serial.println("[RC522] Goi y: Giu the cach anten 0.5-1.5cm (tranh ep sat), thu GAIN:3/GAIN:4/GAIN:5, va kiem tra nguon 3.3V.");
        // Thông báo thân thiện cho màn hình TFT (không lộ chi tiết kỹ thuật thanh ghi)
        out_error = "Khong doc duoc ma the. Vui long giu yen the cach dau doc 1cm roi thu lai";
        return false;
    }

    out_uid = format_uid(mfrc522->uid);
    MFRC522::PICC_Type picc_type = mfrc522->PICC_GetType(mfrc522->uid.sak);
    out_type = String(mfrc522->PICC_GetTypeName(picc_type));

    Serial.printf("[RC522] Phat hien the! UID=%s | SAK=0x%02X | Loai=%s\n",
                  out_uid.c_str(), mfrc522->uid.sak, out_type.c_str());

    if (picc_type != MFRC522::PICC_TYPE_MIFARE_MINI &&
        picc_type != MFRC522::PICC_TYPE_MIFARE_1K &&
        picc_type != MFRC522::PICC_TYPE_MIFARE_4K) {
        Serial.printf("[RC522] CANH BAO: The '%s' khong phai MIFARE Classic 1K, viec xac thuc Block 4 co the that bai!\n",
                      out_type.c_str());
    }

    return true;
}

bool rfid_init(SPIClass* spi_bus) {
    (void)spi_bus; // MFRC522 su dung doi tuong SPI mac dinh da khoi tao trong main.cpp
    ensure_tft_deselected();

    Serial.printf("[RC522] Cau hinh chan: SCK=%d, MOSI=%d, MISO=%d, SS=%d, RST=%d | SPI=%luHz\n",
                  SHARED_SPI_SCK, SHARED_SPI_MOSI, SHARED_SPI_MISO, RC522_PIN_SS, RC522_PIN_RST,
                  (unsigned long)MFRC522_SPICLOCK);

    // Đảm bảo CS ở mức HIGH và thực hiện xung Reset phần cứng rõ ràng trước khi gọi PCD_Init()
    pinMode(RC522_PIN_SS, OUTPUT);
    digitalWrite(RC522_PIN_SS, HIGH);
    pinMode(RC522_PIN_RST, OUTPUT);
    digitalWrite(RC522_PIN_RST, LOW);
    delay(10);
    digitalWrite(RC522_PIN_RST, HIGH);
    delay(50);

    if (mfrc522 == nullptr) {
        mfrc522 = new MFRC522(RC522_PIN_SS, RC522_PIN_RST);
    }
    mfrc522->PCD_Init();
    delay(50);

    // Đọc VersionReg ngay sau PCD_Init để xác minh giao tiếp SPI
    s_last_version = mfrc522->PCD_ReadRegister(MFRC522::VersionReg);
    Serial.printf("[RC522] VersionReg = 0x%02X -> %s\n", s_last_version, describe_version(s_last_version));
    if (s_last_version == 0x82) {
        Serial.println("[RC522] LUU Y: Chip tra ve 0x82 (thuong la chip clone FM175xx/khong phai NXP chuan).");
    }

    // Bật anten với độ lợi mặc định 33dB (RxGain_avg) để tránh bão hòa mạch thu khi đặt thẻ sát anten
    mfrc522->PCD_AntennaOn();
    mfrc522->PCD_SetAntennaGain(MFRC522::RxGain_avg);
    delay(10);

    s_last_tx_control = mfrc522->PCD_ReadRegister(MFRC522::TxControlReg);
    byte rx_gain = mfrc522->PCD_GetAntennaGain();
    bool antenna_on = (s_last_tx_control & 0x03) == 0x03;

    Serial.printf("[RC522] TxControlReg = 0x%02X -> Anten TX1/TX2: %s | RxGain = 0x%02X\n",
                  s_last_tx_control, antenna_on ? "BAT (OK)" : "TAT (LOI)", rx_gain);

    // Khởi tạo khóa mặc định FFFFFFFFFFFF của thẻ trắng MIFARE
    for (byte i = 0; i < 6; i++) {
        default_key.keyByte[i] = 0xFF;
    }

    if (s_last_version == 0x00 || s_last_version == 0xFF) {
        s_rfid_ready = false;
        Serial.println("[RC522] CANH BAO NGHIEM TRONG: Khong giao tiep duoc voi RC522 qua SPI!");
        Serial.println("[RC522] Kiem tra: (1) Nguon 3.3V & GND, (2) Day SCK=14, MOSI=21, MISO=47, SS=42, RST=2, (3) Chan han RC522.");
        return false;
    }

    if (!antenna_on) {
        s_rfid_ready = false;
        Serial.println("[RC522] CANH BAO: Anten RF khong bat duoc (TxControlReg bit 0-1 = 0)!");
        return false;
    }

    s_rfid_ready = true;
    Serial.println("[RC522] Khoi tao dau doc the NFC thanh cong.");
    return true;
}

bool rfid_is_ready() {
    return s_rfid_ready;
}

bool rfid_check_health() {
    if (!mfrc522) {
        s_rfid_ready = false;
        return false;
    }
    ensure_tft_deselected();
    byte ver = mfrc522->PCD_ReadRegister(MFRC522::VersionReg);
    if (ver == 0x00 || ver == 0xFF) {
        s_last_version = ver;
        s_rfid_ready = false;
        return false;
    }
    byte tx_ctrl = mfrc522->PCD_ReadRegister(MFRC522::TxControlReg);
    if ((tx_ctrl & 0x03) != 0x03) {
        mfrc522->PCD_AntennaOn();
        tx_ctrl = mfrc522->PCD_ReadRegister(MFRC522::TxControlReg);
    }
    s_last_version = ver;
    s_last_tx_control = tx_ctrl;
    s_rfid_ready = ((tx_ctrl & 0x03) == 0x03);
    return s_rfid_ready;
}

bool rfid_is_card_still_present() {
    if (!mfrc522 || !s_rfid_ready) return false;
    ensure_tft_deselected();
    mfrc522->PCD_WriteRegister(MFRC522::TxModeReg, 0x00);
    mfrc522->PCD_WriteRegister(MFRC522::RxModeReg, 0x00);
    mfrc522->PCD_WriteRegister(MFRC522::ModWidthReg, 0x26);
    byte atqa[2] = {0, 0};
    byte len = sizeof(atqa);
    MFRC522::StatusCode st = mfrc522->PICC_WakeupA(atqa, &len);
    if (st == MFRC522::STATUS_OK || st == MFRC522::STATUS_COLLISION) {
        mfrc522->PICC_HaltA();
        return true;
    }
    return false;
}

bool rfid_inspect_card_for_write(String& out_uid, String& out_block_mssv, String& out_error, bool* out_card_detected) {
    if (out_card_detected) *out_card_detected = false;
    out_uid = "";
    out_block_mssv = "";
    out_error = "";

    String card_type;
    bool detected = false;
    if (!detect_and_select_card(true, out_uid, card_type, detected, out_error)) {
        if (out_card_detected) *out_card_detected = detected;
        return false;
    }
    if (out_card_detected) *out_card_detected = true;

    MFRC522::PICC_Type picc_type = mfrc522->PICC_GetType(mfrc522->uid.sak);
    if (picc_type != MFRC522::PICC_TYPE_MIFARE_MINI &&
        picc_type != MFRC522::PICC_TYPE_MIFARE_1K &&
        picc_type != MFRC522::PICC_TYPE_MIFARE_4K) {
        mfrc522->PICC_HaltA();
        mfrc522->PCD_StopCrypto1();
        out_error = "The '" + card_type + "' khong phai MIFARE Classic 1K";
        return false;
    }

    MFRC522::StatusCode status = mfrc522->PCD_Authenticate(
        MFRC522::PICC_CMD_MF_AUTH_KEY_A,
        MSSV_BLOCK_ADDR,
        &default_key,
        &(mfrc522->uid)
    );
    if (status == MFRC522::STATUS_OK) {
        byte buffer[18];
        byte size = sizeof(buffer);
        if (mfrc522->MIFARE_Read(MSSV_BLOCK_ADDR, buffer, &size) == MFRC522::STATUS_OK) {
            for (byte i = 0; i < 16; i++) {
                if (buffer[i] == 0x00) break;
                if (isPrintable(buffer[i])) out_block_mssv += (char)buffer[i];
            }
            out_block_mssv.trim();
        }
    } else {
        Serial.printf("[RC522] Inspect Block 4 auth warning (UID=%s): %s\n",
                      out_uid.c_str(), mfrc522->GetStatusCodeName(status));
    }

    mfrc522->PICC_HaltA();
    mfrc522->PCD_StopCrypto1();
    return true;
}

bool rfid_set_gain(byte level) {
    if (!mfrc522 || level > 7) return false;
    byte mask = (byte)((level & 0x07) << 4);
    mfrc522->PCD_SetAntennaGain(mask);
    byte actual = mfrc522->PCD_GetAntennaGain();
    byte rf_cfg = mfrc522->PCD_ReadRegister(MFRC522::RFCfgReg);
    Serial.printf("[RC522] Da dat RxGain level=%u (mask=0x%02X) -> Doc lai RxGain=0x%02X (RFCfgReg=0x%02X)\n",
                  level, mask, actual, rf_cfg);
    return true;
}

void rfid_print_diagnostics() {
    Serial.println("---------- [RC522 DIAGNOSTICS] ----------");
    Serial.printf("Pins: SCK=%d | MOSI=%d | MISO=%d | SS=%d | RST=%d | SPI=%luHz\n",
                  SHARED_SPI_SCK, SHARED_SPI_MOSI, SHARED_SPI_MISO, RC522_PIN_SS, RC522_PIN_RST,
                  (unsigned long)MFRC522_SPICLOCK);
    if (!mfrc522) {
        Serial.println("mfrc522 == nullptr (chua goi rfid_init)");
        Serial.println("-----------------------------------------");
        return;
    }
    byte ver = mfrc522->PCD_ReadRegister(MFRC522::VersionReg);
    byte tx_ctrl = mfrc522->PCD_ReadRegister(MFRC522::TxControlReg);
    byte rf_cfg = mfrc522->PCD_ReadRegister(MFRC522::RFCfgReg);
    byte tx_ask = mfrc522->PCD_ReadRegister(MFRC522::TxASKReg);
    byte mod_w = mfrc522->PCD_ReadRegister(MFRC522::ModWidthReg);
    byte mode_r = mfrc522->PCD_ReadRegister(MFRC522::ModeReg);
    byte err_reg = mfrc522->PCD_ReadRegister(MFRC522::ErrorReg);
    byte irq_reg = mfrc522->PCD_ReadRegister(MFRC522::ComIrqReg);
    s_last_version = ver;
    s_last_tx_control = tx_ctrl;
    s_rfid_ready = (ver != 0x00 && ver != 0xFF && ((tx_ctrl & 0x03) == 0x03));

    Serial.printf("VersionReg   = 0x%02X (%s)\n", ver, describe_version(ver));
    Serial.printf("TxControlReg = 0x%02X (TX1/TX2 RF: %s)\n", tx_ctrl, ((tx_ctrl & 0x03) == 0x03) ? "BAT" : "TAT");
    Serial.printf("RFCfgReg     = 0x%02X (RxGain=0x%02X)\n", rf_cfg, mfrc522->PCD_GetAntennaGain());
    Serial.printf("TxASKReg=0x%02X | ModWidthReg=0x%02X | ModeReg=0x%02X\n", tx_ask, mod_w, mode_r);
    Serial.printf("ComIrqReg    = 0x%02X | ErrorReg = 0x%02X (%s)\n", irq_reg, err_reg, decode_error_reg(err_reg).c_str());
    Serial.printf("Reader Ready = %s\n", s_rfid_ready ? "YES" : "NO");
    Serial.println("-----------------------------------------");
}

RfidReadResult rfid_poll_card() {
    RfidReadResult res;
    res.status = RfidStatus::NO_CARD;

    String err;
    bool card_detected = false;
    if (!detect_and_select_card(false, res.uid, res.card_type, card_detected, err)) {
        if (card_detected) {
            res.status = RfidStatus::READ_ERROR;
            res.error_message = err;
        }
        return res;
    }

    // Xác thực sector 1 (Block 4) bằng Key A mặc định
    MFRC522::StatusCode status = mfrc522->PCD_Authenticate(
        MFRC522::PICC_CMD_MF_AUTH_KEY_A,
        MSSV_BLOCK_ADDR,
        &default_key,
        &(mfrc522->uid)
    );
    Serial.printf("[RC522] Xac thuc Block %d (Key A FFFFFFFFFFFF) -> %s\n",
                  MSSV_BLOCK_ADDR, mfrc522->GetStatusCodeName(status));
    if (status != MFRC522::STATUS_OK) {
        Serial.printf("[RC522][TECH] Loi xac thuc Block 4: %s\n", mfrc522->GetStatusCodeName(status));
        res.status = RfidStatus::AUTH_ERROR;
        res.error_message = "Khong xac thuc duoc du lieu the. Vui long thu lai";
        mfrc522->PICC_HaltA();
        mfrc522->PCD_StopCrypto1();
        return res;
    }

    byte buffer[18];
    byte size = sizeof(buffer);
    status = mfrc522->MIFARE_Read(MSSV_BLOCK_ADDR, buffer, &size);
    mfrc522->PICC_HaltA();
    mfrc522->PCD_StopCrypto1();

    if (status != MFRC522::STATUS_OK) {
        Serial.printf("[RC522][TECH] Loi doc Block 4: %s\n", mfrc522->GetStatusCodeName(status));
        res.status = RfidStatus::READ_ERROR;
        res.error_message = "Khong doc duoc du lieu tren the. Giu the yen roi thu lai";
        return res;
    }

    print_block_hex(buffer, 16);

    // Chuyển đổi 16 byte ASCII thành chuỗi MSSV (bỏ ký tự null/khoảng trắng)
    String raw_mssv = "";
    for (byte i = 0; i < 16; i++) {
        if (buffer[i] == 0x00) break;
        if (isPrintable(buffer[i])) {
            raw_mssv += (char)buffer[i];
        }
    }
    raw_mssv.trim();

    if (raw_mssv.length() < 4) {
        res.status = RfidStatus::EMPTY_OR_INVALID;
        res.error_message = "The trang hoac chua ghi MSSV hop le (UID: " + res.uid + ", Loai: " + res.card_type + ")";
        return res;
    }

    res.status = RfidStatus::OK;
    res.mssv = raw_mssv;
    return res;
}

bool rfid_write_mssv(const String& mssv, String& out_error, bool* out_card_detected, String* out_uid, const String& expected_uid) {
    if (out_card_detected) *out_card_detected = false;
    if (out_uid) *out_uid = "";

    if (!mfrc522 || !s_rfid_ready) {
        out_error = "RC522 chua san sang (VersionReg=0x" + String(s_last_version, HEX) + ", TxCtrl=0x" + String(s_last_tx_control, HEX) + ")";
        return false;
    }

    // Bảo vệ an toàn: tuyệt đối không ghi đè Block 0 (Manufacturer) hoặc Sector Trailer (3, 7, 11...)
    if (MSSV_BLOCK_ADDR == 0 || ((MSSV_BLOCK_ADDR + 1) % 4 == 0)) {
        out_error = "Block muc tieu khong an toan (Sector Trailer), tu choi ghi!";
        return false;
    }

    String clean = mssv;
    clean.trim();
    if (clean.length() < 4 || clean.length() > 16) {
        out_error = "MSSV phai dai tu 4 den 16 ky tu de ghi vao Block 4";
        return false;
    }

    String uid, card_type;
    bool card_detected = false;
    // Cho phép reset nhẹ RF & thử chọn thẻ 2 vòng nếu thẻ vừa trải qua bước inspect trước đó
    bool selected_ok = false;
    for (int attempt = 0; attempt < 2; attempt++) {
        ensure_tft_deselected();
        mfrc522->PCD_StopCrypto1();
        delay(35);
        bool det_try = false;
        if (detect_and_select_card(true, uid, card_type, det_try, out_error)) {
            card_detected = true;
            selected_ok = true;
            break;
        }
        if (det_try) card_detected = true;
        mfrc522->PICC_HaltA();
    }
    if (!selected_ok) {
        if (out_card_detected) *out_card_detected = card_detected;
        return false;
    }
    if (out_card_detected) *out_card_detected = true;
    if (out_uid) *out_uid = uid;
    if (expected_uid.length() && uid != expected_uid) {
        out_error = "UID the da thay doi. Dat lai dung the da kiem tra.";
        mfrc522->PICC_HaltA();
        mfrc522->PCD_StopCrypto1();
        return false;
    }

    MFRC522::StatusCode status = mfrc522->PCD_Authenticate(
        MFRC522::PICC_CMD_MF_AUTH_KEY_A,
        MSSV_BLOCK_ADDR,
        &default_key,
        &(mfrc522->uid)
    );
    Serial.printf("[RC522] Xac thuc Block %d truoc khi ghi -> %s\n",
                  MSSV_BLOCK_ADDR, mfrc522->GetStatusCodeName(status));
    if (status != MFRC522::STATUS_OK) {
        Serial.printf("[RC522][TECH] Auth ghi Block 4 fail (UID=%s): %s\n",
                      uid.c_str(), mfrc522->GetStatusCodeName(status));
        out_error = "Khong xac thuc duoc the trang khi ghi. Vui long giu yen the va thu lai";
        mfrc522->PICC_HaltA();
        mfrc522->PCD_StopCrypto1();
        return false;
    }

    byte data_block[16];
    memset(data_block, 0x00, sizeof(data_block));
    for (size_t i = 0; i < clean.length() && i < 16; i++) {
        data_block[i] = (byte)clean[i];
    }

    status = mfrc522->MIFARE_Write(MSSV_BLOCK_ADDR, data_block, 16);
    Serial.printf("[RC522] MIFARE_Write Block %d ('%s') -> %s\n",
                  MSSV_BLOCK_ADDR, clean.c_str(), mfrc522->GetStatusCodeName(status));
    if (status != MFRC522::STATUS_OK) {
        Serial.printf("[RC522][TECH] Write Block 4 fail (UID=%s): %s\n",
                      uid.c_str(), mfrc522->GetStatusCodeName(status));
        out_error = "Ghi du lieu len the chua thanh cong. Giu yen the roi thu lai";
        mfrc522->PICC_HaltA();
        mfrc522->PCD_StopCrypto1();
        return false;
    }

    // Đọc kiểm tra lại Block 4 ngay sau khi ghi để xác nhận dữ liệu thực tế trên thẻ
    byte verify_buf[18];
    byte verify_size = sizeof(verify_buf);
    MFRC522::StatusCode verify_status = mfrc522->MIFARE_Read(MSSV_BLOCK_ADDR, verify_buf, &verify_size);
    mfrc522->PICC_HaltA();
    mfrc522->PCD_StopCrypto1();

    if (verify_status != MFRC522::STATUS_OK) {
        Serial.printf("[RC522][TECH] Doc xac minh Block 4 fail: %s\n", mfrc522->GetStatusCodeName(verify_status));
        out_error = "Khong doc xac minh lai duoc du lieu vua ghi. Vui long thu lai";
        return false;
    }

    if (memcmp(data_block, verify_buf, 16) != 0) {
        print_block_hex(verify_buf, 16);
        out_error = "Du lieu doc lai tu Block 4 khong khop voi MSSV vua ghi!";
        Serial.printf("[RC522] %s\n", out_error.c_str());
        return false;
    }

    Serial.printf("[RC522] THANH CONG! Da ghi & xac nhan MSSV '%s' tren the UID=%s (%s)\n",
                  clean.c_str(), uid.c_str(), card_type.c_str());
    return true;
}
