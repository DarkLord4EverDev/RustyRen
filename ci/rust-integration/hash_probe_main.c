#include <stdint.h>

uint32_t rustyren_c_hash32(const void *data, intptr_t length, int kind);
uint64_t rustyren_c_hash64(const void *data, intptr_t length, int kind);

int main(void)
{
    const uint8_t ascii_a[] = { 'a' };
    const uint8_t foobar[] = { 'f', 'o', 'o', 'b', 'a', 'r' };
    const uint16_t bmp[] = { 0x00e9 };
    const uint32_t non_bmp[] = { 0x1f600 };
    const uint16_t surrogate[] = { 0xd800 };

    if (rustyren_c_hash32(0, 0, 1) != 0x811c9dc5u) return 1;
    if (rustyren_c_hash64(0, 0, 1) != UINT64_C(0xcbf29ce484222325)) return 2;

    if (rustyren_c_hash32(ascii_a, 1, 1) != 0xe40c292cu) return 3;
    if (rustyren_c_hash64(ascii_a, 1, 1) != UINT64_C(0xaf63dc4c8601ec8c)) return 4;

    if (rustyren_c_hash32(foobar, 6, 1) != 0xbf9cf968u) return 5;
    if (rustyren_c_hash64(foobar, 6, 1) != UINT64_C(0x85944171f73967e8)) return 6;

    if (rustyren_c_hash32(bmp, 1, 2) != 0x6c0b6c44u) return 7;
    if (rustyren_c_hash64(bmp, 1, 2) != UINT64_C(0xaf64644c8602d3a4)) return 8;

    if (rustyren_c_hash32(non_bmp, 1, 4) != 0x0650a71fu) return 9;
    if (rustyren_c_hash64(non_bmp, 1, 4) != UINT64_C(0xb115bd4c88e32ddf)) return 10;

    if (rustyren_c_hash32(surrogate, 1, 2) != 0x0481d51fu) return 11;
    if (rustyren_c_hash64(surrogate, 1, 2) != UINT64_C(0xb03bbd4c8770bfdf)) return 12;

    return 0;
}
