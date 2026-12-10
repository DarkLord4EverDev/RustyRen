#include <stdint.h>

uint32_t rustyren_hash32(const void *data, intptr_t length, int kind);
uint64_t rustyren_hash64(const void *data, intptr_t length, int kind);

uint32_t rustyren_c_hash32(const void *data, intptr_t length, int kind)
{
    return rustyren_hash32(data, length, kind);
}

uint64_t rustyren_c_hash64(const void *data, intptr_t length, int kind)
{
    return rustyren_hash64(data, length, kind);
}
