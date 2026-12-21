#pragma once
#include <stdint.h>

class RetryDelay {
    uint8_t step = 0;
public:
    uint32_t next() {
        static const uint8_t seconds[] = {2, 5, 10, 20, 30};
        const auto delay = seconds[step];
        if (step + 1U < sizeof(seconds)) ++step;
        return delay * 1000UL;
    }
    void reset() { step = 0; }
};
