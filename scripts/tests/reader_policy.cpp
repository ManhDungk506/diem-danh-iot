#include "../../hardware/esp32/IoT_Attendance_System/include/retry.h"
#include "../../hardware/esp32/IoT_Attendance_System/include/server_policy.h"
#include <cassert>

int main() {
    using namespace server_policy;
    assert(valid_host("https://demo-2.trycloudflare.com"));
    assert(!valid_host("https://.trycloudflare.com"));
    assert(!valid_host("http://demo.trycloudflare.com"));
    assert(!valid_host("https://a.b.trycloudflare.com"));
    assert(!valid_host("https://a@b.trycloudflare.com"));
    assert(!valid_host("https://a.trycloudflare.com.evil.test"));
    assert(!valid_host("https://a-.trycloudflare.com"));
    assert(!valid_host("https://demo.trycloudflare.com/"));
    const uint64_t now = 1797869613554ULL;
    assert(newer(now, now-2, now-1, now));
    assert(!newer(now-1, now, 0, now));
    assert(!newer(now, now, 0, now));
    assert(!newer(now, now-1, now+1, now));
    assert(!newer(now+300001, 0, 0, now));
    assert(!live(now-86400000, now));
    assert(live(now-86399999, now));
    RetryDelay d;
    const int expected[] = {2, 5, 10, 20, 30, 30, 30};
    for (int seconds : expected) assert(d.next() == seconds * 1000UL);
    d.reset();
    assert(d.next() == 2000);
}
