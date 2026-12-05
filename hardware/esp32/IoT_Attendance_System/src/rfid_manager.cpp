#include "rfid_manager.h"
#include "pin_config.h"
#include <MFRC522.h>

// Lưu MSSV trên Sector 1 - Block 4 của thẻ MIFARE Classic 1K (16 bytes ASCII)
static const byte MSSV_BLOCK_ADDR = 4;
static MFRC522* mfrc522 = nullptr;
static MFRC522::MIFARE_Key default_key;

static String format_uid(const MFRC522::Uid& uid) {
    String out = "";
    for (byte i = 0; i < uid.size; i++) {
        if (uid.uidByte[i] < 0x10) out += "0";
        out += String(uid.uidByte[i], HEX);
    }
    out.toUpperCase();
    return out;
}

bool rfid_init(SPIClass* spi_bus) {
    (void)spi_bus; // MFRC522 su dung doi tuong SPI mac dinh da khoi tao trong main.cpp
    if (mfrc522 == nullptr) {
        mfrc522 = new MFRC522(RC522_PIN_SS, RC522_PIN_RST);
    }
    mfrc522->PCD_Init();
    delay(50);

    // Khởi tạo khóa mặc định FFFFFFFFFFFF của thẻ trắng MIFARE
    for (byte i = 0; i < 6; i++) {
        default_key.keyByte[i] = 0xFF;
    }

    byte ver = mfrc522->PCD_ReadRegister(MFRC522::VersionReg);
    Serial.printf("[RC522] Firmware version: 0x%02X\n", ver);
    if (ver == 0x00 || ver == 0xFF) {
        Serial.println("[RC522] CANH BAO: Khong giao tiep duoc voi RC522! Kiem tra day SPI & nguon 3.3V.");
        return false;
    }
    Serial.println("[RC522] Khoi tao dau doc the NFC thanh cong.");
    return true;
}

RfidReadResult rfid_poll_card() {
    RfidReadResult res;
    res.status = RfidStatus::NO_CARD;

    if (!mfrc522) return res;
    if (!mfrc522->PICC_IsNewCardPresent()) return res;
    if (!mfrc522->PICC_ReadCardSerial()) return res;

    res.uid = format_uid(mfrc522->uid);

    // Xác thực sector 1 (Block 4) bằng Key A mặc định
    MFRC522::StatusCode status = mfrc522->PCD_Authenticate(
        MFRC522::PICC_CMD_MF_AUTH_KEY_A,
        MSSV_BLOCK_ADDR,
        &default_key,
        &(mfrc522->uid)
    );
    if (status != MFRC522::STATUS_OK) {
        res.status = RfidStatus::AUTH_ERROR;
        res.error_message = String("Loi xac thuc the: ") + mfrc522->GetStatusCodeName(status);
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
        res.status = RfidStatus::READ_ERROR;
        res.error_message = String("Loi doc block the: ") + mfrc522->GetStatusCodeName(status);
        return res;
    }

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
        res.error_message = "The trang hoac chua ghi MSSV hop le (UID: " + res.uid + ")";
        return res;
    }

    res.status = RfidStatus::OK;
    res.mssv = raw_mssv;
    return res;
}

bool rfid_write_mssv(const String& mssv, String& out_error) {
    if (!mfrc522) {
        out_error = "RC522 chua khoi tao";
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

    if (!mfrc522->PICC_IsNewCardPresent() || !mfrc522->PICC_ReadCardSerial()) {
        out_error = "Khong phat hien the tren dau doc RC522";
        return false;
    }

    MFRC522::StatusCode status = mfrc522->PCD_Authenticate(
        MFRC522::PICC_CMD_MF_AUTH_KEY_A,
        MSSV_BLOCK_ADDR,
        &default_key,
        &(mfrc522->uid)
    );
    if (status != MFRC522::STATUS_OK) {
        out_error = String("Loi xac thuc khi ghi: ") + mfrc522->GetStatusCodeName(status);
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
    mfrc522->PICC_HaltA();
    mfrc522->PCD_StopCrypto1();

    if (status != MFRC522::STATUS_OK) {
        out_error = String("Loi ghi block the: ") + mfrc522->GetStatusCodeName(status);
        return false;
    }

    Serial.printf("[RC522] Da ghi MSSV '%s' vao the thanh cong!\n", clean.c_str());
    return true;
}
