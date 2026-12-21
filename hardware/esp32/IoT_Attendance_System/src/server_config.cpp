#include "server_config.h"
#include "server_policy.h"
#include "config.h"
#include "server_public.h"
#include "wifi_manager.h"
#include <Preferences.h>
#include <mbedtls/base64.h>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>
#include <time.h>

namespace {
constexpr size_t MAX_MESSAGE = 320;
struct Announcement {
    String text;
    String url;
    uint64_t version = 0;
};
Announcement active, candidate;
bool loaded = false;
String incoming;

uint64_t now_ms() {
    return uint64_t(time(nullptr)) * 1000;
}

bool verify(const String& text, Announcement& output) {
    const String prefix = "v1|" DEVICE_CODE "|";
    const int start = prefix.length();
    const int split = text.lastIndexOf('|');
    if (!text.startsWith(prefix) || text.length() > MAX_MESSAGE || split <= start + 14 ||
        text[start + 13] != '|') return false;
    uint64_t version = 0;
    for (int i = start; i < start + 13; ++i) {
        if (!isDigit(text[i])) return false;
        version = version * 10 + (text[i] - '0');
    }
    String url = text.substring(start + 14, split);
    if (!server_policy::valid_host(url.c_str())) return false;
    unsigned char signature[80], hash[32];
    size_t bytes = 0;
    const auto* raw = reinterpret_cast<const unsigned char*>(text.c_str());
    if (mbedtls_base64_decode(signature, sizeof(signature), &bytes, raw + split + 1,
                              text.length() - split - 1) != 0 ||
        mbedtls_sha256_ret(raw, split, hash, 0) != 0) return false;
    mbedtls_pk_context key;
    mbedtls_pk_init(&key);
    bool ok = mbedtls_pk_parse_public_key(&key, SERVER_PUBLIC_KEY, sizeof(SERVER_PUBLIC_KEY)) == 0 &&
              mbedtls_pk_verify(&key, MBEDTLS_MD_SHA256, hash, sizeof(hash), signature, bytes) == 0;
    mbedtls_pk_free(&key);
    if (!ok) return false;
    output.text = text;
    output.url = url;
    output.version = version;
    return true;
}

void load_once() {
    if (loaded || !wifi_time_ready()) return;
    Preferences store;
    if (store.begin("server-v1", true)) {
        // Even an expired signed record provides a rollback floor.
        verify(store.getString("record", ""), active);
        store.end();
    }
    loaded = true;
}
}

void server_config_receive(const char* data, size_t length) {
    if (length && length <= MAX_MESSAGE && !memchr(data, 0, length)) {
        incoming = "";
        incoming.concat(data, length);
    }
}

bool server_config_received() {
    return incoming.length() && wifi_time_ready();
}

bool server_config_pending() {
    load_once();
    if (!loaded) return false;
    if (incoming.length()) {
        Announcement next;
        if (incoming != active.text && verify(incoming, next) &&
            server_policy::newer(next.version, active.version, candidate.version, now_ms())) {
            candidate = next;
        }
        incoming = "";
    }
    if (candidate.version && !server_policy::live(candidate.version, now_ms())) candidate = {};
    return candidate.version != 0;
}

String server_origin() {
    load_once();
    if (active.version) return server_policy::live(active.version, now_ms()) ? active.url : String();
    String initial = SERVER_BASE_URL;
    // Never send a key to a stale Quick Tunnel compiled into an older secrets.h.
    if (initial.indexOf("trycloudflare.com") >= 0 && strlen(BLYNK_AUTH_TOKEN)) return "";
    return initial;
}

String server_candidate() {
    return candidate.url;
}

bool server_accept() {
    if (!server_policy::live(candidate.version, now_ms())) return false;
    Preferences store;
    if (!store.begin("server-v1", false)) return false;
    bool ok = store.putString("record", candidate.text) == candidate.text.length();
    store.end();
    if (!ok) return false;
    active = candidate;
    candidate = {};
    return true;
}

bool server_needs_sync() {
    return server_origin().isEmpty();
}
