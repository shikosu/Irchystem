/* CRC-16 de 500 octets, bit par bit */
#include "perf.h"
int d[500];
int noyau(int *p, int n);

#ifdef ASM
asm(".include \"crc16.s\"");
#else
int noyau(int *p, int n) {
    int i;
    unsigned crc;
    crc = 0xFFFF;
    while (n--) {
        crc ^= *p++ << 8;
        for (i = 0; i < 8; i++)
            if (crc & 0x8000) crc = crc << 1 ^ 0x1021;
            else crc <<= 1;
    }
    return crc;
}
#endif

int main(void) {
    int i;
    for (i = 0; i < 500; i++) d[i] = hasard() & 255;
    CHRONO = 1;
    i = noyau(d, 500);
    CHRONO = 0;
    printf("%x\n", i);
    return 0;
}
