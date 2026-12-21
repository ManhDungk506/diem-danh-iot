#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

// These checks run in addition to signature verification. Also used by native tests.
namespace server_policy {
constexpr uint64_t LEASE_MS = 86400000ULL;
constexpr uint64_t CLOCK_SKEW_MS = 300000ULL;

inline bool live(uint64_t issued, uint64_t now) {
    return issued && issued <= now + CLOCK_SKEW_MS && issued + LEASE_MS > now;
}

inline bool newer(uint64_t issued, uint64_t active, uint64_t pending, uint64_t now) {
    return issued > active && issued > pending && live(issued, now);
}

inline bool valid_host(const char* url) {
    constexpr char suffix[] = ".trycloudflare.com";
    const size_t length = strlen(url);
    if (length <= 8 + sizeof(suffix) - 1 || strncmp(url, "https://", 8)) return false;
    const size_t end = length - (sizeof(suffix) - 1);
    if (end > 71 || strcmp(url + end, suffix) || url[8] == '-' || url[end-1] == '-') return false;
    for (size_t i = 8; i < end; ++i) {
        char c = url[i];
        if (!(c >= 'a' && c <= 'z') && !(c >= '0' && c <= '9') && c != '-') return false;
    }
    return true;
}
}
