; libc.s : la partie de la bibliothèque écrite en assembleur. as ne garde que les
; fonctions citées par le programme.

; void putchar(int c) : la fin de ligne du C (10) devient celle du moniteur (13)
.func _putchar
        ADDI R0,R1,-10
        BNE  putc
        LLI  R1,13
putc:   JALR R0,R0,0x10

; int getchar(void) : attend une touche ; Entrée donne '\n'
.func _getchar
        ADDI R6,R6,-1
        SW   R7,0(R6)
        JALR R7,R0,0x11
        ADDI R0,R1,-13
        BNE  getfin
        LLI  R1,10
getfin: LW   R7,0(R6)
        ADDI R6,R6,1
        RET

; int strlen(char *s)
.func _strlen
        MOV  R2,R1
slen:   LW   R3,0(R2)
        INC  R2
        TST  R3
        BNE  slen
        SUB  R1,R2,R1
        DEC  R1
        RET

; char *strcpy(char *d, char *s)
.func _strcpy
        ADDI R6,R6,-1
        SW   R4,0(R6)
        MOV  R3,R1
scpy:   LW   R4,0(R2)
        SW   R4,0(R3)
        INC  R2
        INC  R3
        TST  R4
        BNE  scpy
        LW   R4,0(R6)
        ADDI R6,R6,1
        RET

; int strcmp(char *a, char *b) : 0 si égales, sinon le signe de la différence
.func _strcmp
        ADDI R6,R6,-1
        SW   R4,0(R6)
scmp:   LW   R3,0(R1)
        LW   R4,0(R2)
        INC  R1
        INC  R2
        CMP  R3,R4
        BNE  sdif
        TST  R3
        BNE  scmp
sdif:   SUB  R1,R3,R4
        LW   R4,0(R6)
        ADDI R6,R6,1
        RET

; void *memset(void *d, int v, int n) : 4 mots par tour
.func _memset
        ADDI R6,R6,-1
        SW   R1,0(R6)
        ADDI R3,R3,-4
        BGEU ms1                ; pas de retenue : n < 4
ms4:    SW   R2,0(R1)
        SW   R2,1(R1)
        SW   R2,2(R1)
        SW   R2,3(R1)
        ADDI R1,R1,4
        ADDI R3,R3,-4
        BLTU ms4
ms1:    ADDI R3,R3,4
        BEQ  msf
msb:    SW   R2,0(R1)
        INC  R1
        DEC  R3
        BNE  msb
msf:    LW   R1,0(R6)
        ADDI R6,R6,1
        RET

; void *memcpy(void *d, void *s, int n) : 4 mots par tour
.func _memcpy
        ADDI R6,R6,-2
        SW   R1,0(R6)
        SW   R4,1(R6)
        ADDI R3,R3,-4
        BGEU mc1
mc4:    LW   R4,0(R2)
        SW   R4,0(R1)
        LW   R4,1(R2)
        SW   R4,1(R1)
        LW   R4,2(R2)
        SW   R4,2(R1)
        LW   R4,3(R2)
        SW   R4,3(R1)
        ADDI R1,R1,4
        ADDI R2,R2,4
        ADDI R3,R3,-4
        BLTU mc4
mc1:    ADDI R3,R3,4
        BEQ  mcf
mcb:    LW   R4,0(R2)
        SW   R4,0(R1)
        INC  R1
        INC  R2
        DEC  R3
        BNE  mcb
mcf:    LW   R1,0(R6)
        LW   R4,1(R6)
        ADDI R6,R6,2
        RET

; int moniteur(int op, int *adr, int mode, int n) : API fichiers 0x15 ; les mots lus
; (op 7) sont rangés dans nbfic.
.func _apific
        ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        LW   R4,3(R6)
        JALR R7,R0,0x15
        LI   R3,_nbfic
        SW   R2,0(R3)
        LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
        RET

; main(argc, argv) : la ligne tapée est en 0x0F10, « run prog.imx a b » ; argv[0] = prog.imx.
; Les mots sont recopiés dans argtxt, séparés par des 0.
.func __argmain
        ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        LI   R1,0x0F10
        LI   R2,argtxt
        LI   R3,argv
        LLI  R4,0
argb:   LW   R5,0(R1)           ; espaces
        INC  R1
        ADDI R0,R5,-32
        BEQ  argb
        TST  R5
        BEQ  argf
        INC  R4
        ADDI R0,R4,-1           ; le premier mot est « run »
        BEQ  argm
        SW   R2,0(R3)
        INC  R3
argm:   SW   R5,0(R2)
        INC  R2
        LW   R5,0(R1)
        INC  R1
        TST  R5
        BEQ  argz
        ADDI R0,R5,-32
        BNE  argm
        SW   R0,0(R2)
        INC  R2
        B    argb
argz:   SW   R0,0(R2)
argf:   SW   R0,0(R3)
        ADDI R1,R4,-1
        LI   R2,argv
        LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
        LI   R3,_main           ; pas J : allongé, il détruirait R7
        JR   R3
.bss
argtxt: .space 90
argv:   .space 42
.code
