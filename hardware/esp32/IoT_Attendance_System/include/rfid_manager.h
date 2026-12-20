#pragma once
#include <Arduino.h>
#include <SPI.h>
#include <functional>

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
    String mssv;
    String error_message;
};

bool rfid_init(SPIClass* spi_bus);
RfidReadResult rfid_poll_card();
RfidReadResult rfid_issue_card(const String& mssv,
    const std::function<bool(const String&, String&)>& authorize);
bool rfid_write_mssv(const String& mssv, String& out_error);
