/* The same loop by somebody who worked out by hand what Baby works out: x is below 65536, so x / 3 is below 1000003, and the rest is at most
   one subtraction. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uint32_t mix(uint32_t n) {
    uint32_t x = 1, total = 0;
    for (uint32_t i = 1; i <= n; i++) {
        x = (x * 1103 + 12345) % 65536;
        total += x / 3;
        if (total >= 1000003) total -= 1000003;
    }
    return total;
}

int main(int argc, char **argv) {
    printf("%u\n", mix((uint32_t)atol(argv[argc - 1])));
}
