#include <stdint.h>

extern uint32_t rustyren_c_wrapper(uint32_t value);

int main(void)
{
    if (rustyren_c_wrapper(41) != 42) {
        return 1;
    }

    if (rustyren_c_wrapper(0) != 1) {
        return 2;
    }

    if (rustyren_c_wrapper(UINT32_MAX) != 0) {
        return 3;
    }

    return 0;
}
