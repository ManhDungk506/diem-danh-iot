#pragma once
#include <Arduino.h>
#include <SPI.h>

enum class RfidStatus {
    NO_CARD,
    OK,
    AUTH_ERROR,
    READ_ERROR,
    WRITE_ERROR,
    EMPTY_OR_INVALID
};

struct RfidReadResult {
    RfidStatus status;
    String uid;
    String card_type;
    String mssv;
    String error_message;
};

bool rfid_init(SPIClass* spi_bus);
bool rfid_is_ready();
bool rfid_check_health();
void rfid_print_diagnostics();
bool rfid_set_gain(byte level);
RfidReadResult rfid_poll_card();
bool rfid_is_card_still_present();
bool rfid_inspect_card_for_write(String& out_uid, String& out_block_mssv, String& out_error, bool* out_card_detected = nullptr);
bool rfid_write_mssv(const String& mssv, String& out_error, bool* out_card_detected = nullptr, String* out_uid = nullptr, const String& expected_uid = "");
