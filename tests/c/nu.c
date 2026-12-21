/* programme sans bibliothèque */
int main(void) {
    int *u = (int *)0xF041;
    char *s = "sans libc\r";
    while (*s) { *(char *)0x7B00 = *s; asm("LI R1,0x7B00\nLW R1,0(R1)\nJALR R7,R0,0x10"); s++; }
    return 0;
}
