#include <stdint.h>

extern uint32_t rustyren_abi_probe(uint32_t value);

uint32_t rustyren_c_wrapper(uint32_t value)
{
    return rustyren_abi_probe(value);
}
