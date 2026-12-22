; repli3d.s : le repli 3D du noyau sans LINE_V (rapport 05 §6, n° 24 et 25 ; rapport 16 §11.1), en assembleur.
; Mêmes nombres que la carte avec LINE_V (gfx_model : geo_transformer, geo_projeter, R24 et R25) ;
; tests/noyau/repli3d.py le vérifie sur des sommets tirés au hasard et sur les cas limites.
;
; void gsommet(int i, int x, int y, int z, int c) (n° 24) : envoie VERTEX ; sans LINE_V (gcarte bit 0 à 0), calcule aussi
; le sommet, comme la carte :
;   xe, ye, ze = sat16(((m[r][0] x + m[r][1] y + m[r][2] z + 8192) >> 14) + t[r]) ;
;   derrière si ze <= NEAR (1) ; sinon q = floor((|e f| 16 + (ze >> 1)) / ze) pour e = xe puis ye,
;   xs = cx + sgn(xe f) q, ys = cy - sgn(ye f) q ; hors format si xs ou ys sort de [-32768, 32767].
;   vsom[4i] = xs >> 4, vsom[4i+1] = ys >> 4 (en pixels), vsom[4i+2] = c, vsom[4i+3] = 1 si le sommet est utilisable.
; La table vmt (gmatrice) donne, pour chaque ligne r : m[r][0], m[r][1], m[r][2], puis t[r]·16384 + 8192 sur 32 bits
; (bas, haut) : (somme + t·16384) >> 14 = (somme >> 14) + t. Si |x|, |y|, |z| <= 16384 (et |m| <= 32768), tout tient
; sur 32 bits signés ; sinon gcoord_exact (gpu.c, sur 48 bits) fait le calcul.
; La division (32 bits par ze de 15 bits) : si le mot haut du dividende est >= ze, le quotient dépasse 65535 et le
; sommet est hors format (|cx| et |cy| <= 32768) ; sinon 16 pas de décalage et soustraction.
;
; void glignes(int i0, int i1, int i2) (n° 25) : LINE_V, ou, sans LINE_V, LINE(x, y) de i0 à i1 si les deux sommets sont
; utilisables, puis de i1 à i2 si i2 != i1 (couleur du premier sommet de chaque trait), comme LINE_V (rapport 16 §29).
;
; Pile de gsommet : 0 z pour gcoord_exact, 1 adresse de vsom[4i], 2 x, 3 y, 4 xe, 5 ye, 6 ze, 8-10 R4 R5 R7 ;
; ceux de l'appelant : 11 z, 12 c.
.func _gsommet
        ADDI R6,R6,-11
        SW   R4,8(R6)
        SW   R5,9(R6)
        SW   R7,10(R6)
        LLI  R4,255
        AND  R1,R1,R4
        LI   R4,_glibrecmd      ; gplace(5)
        LW   R4,0(R4)
        TST  R4
        BNE  gs_pl
        LI   R4,_glibre
        LW   R5,0(R4)
        ADDI R5,R5,-5
        BLT  gs_pl
        SW   R5,0(R4)
gs_vx:  LI   R4,0xF0A3          ; VERTEX i, x, y, z, c
        MOV  R5,R1
        LUI  R5,0x13
        SW   R5,0(R4)
        SW   R2,0(R4)
        SW   R3,0(R4)
        LW   R5,11(R6)
        SW   R5,0(R4)
        LW   R5,12(R6)
        SW   R5,0(R4)
        LI   R4,_gcarte
        LW   R4,0(R4)
        LLI  R5,1
        AND  R4,R4,R5
        BNE  gs_fin             ; LINE_V : la carte fait le reste
        SLLI R1,R1,2
        LI   R4,_vsom
        ADD  R1,R1,R4
        SW   R0,3(R1)           ; pas utilisable tant qu'il n'est pas fini
        SW   R1,1(R6)
        SW   R2,2(R6)
        SW   R3,3(R6)
        LW   R5,11(R6)
        SLLI R1,R2,1            ; bit 15 de (v << 1) ^ v : v hors de [-16384, 16383]
        XOR  R1,R1,R2
        SLLI R4,R3,1
        XOR  R4,R4,R3
        OR   R1,R1,R4
        SLLI R4,R5,1
        XOR  R4,R4,R5
        OR   R1,R1,R4
        BLT  gs_grand
        LI   R7,_vmt
        LW   R4,0(R7)
        LW   R5,2(R6)
        MULH R2,R4,R5
        MUL  R1,R4,R5
        LW   R4,1(R7)
        LW   R5,3(R6)
        MULH R3,R4,R5
        MUL  R4,R4,R5
        ADD  R1,R1,R4
        BGEU gs_0a
        ADDI R3,R3,1
gs_0a: ADD  R2,R2,R3
        LW   R4,2(R7)
        LW   R5,11(R6)
        MULH R3,R4,R5
        MUL  R4,R4,R5
        ADD  R1,R1,R4
        BGEU gs_0b
        ADDI R3,R3,1
gs_0b: ADD  R2,R2,R3
        LW   R4,3(R7)
        ADD  R1,R1,R4
        BGEU gs_0c
        ADDI R2,R2,1
gs_0c: LW   R4,4(R7)
        ADD  R2,R2,R4
        SRAI R3,R2,13           ; -1 ou 0 : la somme est dans [-2^29, 2^29), le résultat tient sur 16 bits
        ADDI R3,R3,1
        ADDI R0,R3,-2           ; C = 1 si R3 >= 2 (non signé)
        BLTU gs_0s
        SLLI R2,R2,2
        SRLI R1,R1,14
        OR   R1,R1,R2           ; (somme) >> 14
        B    gs_0d
gs_0s: TST  R2
        LI   R1,0x7FFF
        BGE  gs_0d
        LI   R1,0x8000
gs_0d:
        SW   R1,4(R6)
        ADDI R7,R7,5
        LW   R4,0(R7)
        LW   R5,2(R6)
        MULH R2,R4,R5
        MUL  R1,R4,R5
        LW   R4,1(R7)
        LW   R5,3(R6)
        MULH R3,R4,R5
        MUL  R4,R4,R5
        ADD  R1,R1,R4
        BGEU gs_1a
        ADDI R3,R3,1
gs_1a: ADD  R2,R2,R3
        LW   R4,2(R7)
        LW   R5,11(R6)
        MULH R3,R4,R5
        MUL  R4,R4,R5
        ADD  R1,R1,R4
        BGEU gs_1b
        ADDI R3,R3,1
gs_1b: ADD  R2,R2,R3
        LW   R4,3(R7)
        ADD  R1,R1,R4
        BGEU gs_1c
        ADDI R2,R2,1
gs_1c: LW   R4,4(R7)
        ADD  R2,R2,R4
        SRAI R3,R2,13           ; -1 ou 0 : la somme est dans [-2^29, 2^29), le résultat tient sur 16 bits
        ADDI R3,R3,1
        ADDI R0,R3,-2           ; C = 1 si R3 >= 2 (non signé)
        BLTU gs_1s
        SLLI R2,R2,2
        SRLI R1,R1,14
        OR   R1,R1,R2           ; (somme) >> 14
        B    gs_1d
gs_1s: TST  R2
        LI   R1,0x7FFF
        BGE  gs_1d
        LI   R1,0x8000
gs_1d:
        SW   R1,5(R6)
        ADDI R7,R7,5
        LW   R4,0(R7)
        LW   R5,2(R6)
        MULH R2,R4,R5
        MUL  R1,R4,R5
        LW   R4,1(R7)
        LW   R5,3(R6)
        MULH R3,R4,R5
        MUL  R4,R4,R5
        ADD  R1,R1,R4
        BGEU gs_2a
        ADDI R3,R3,1
gs_2a: ADD  R2,R2,R3
        LW   R4,2(R7)
        LW   R5,11(R6)
        MULH R3,R4,R5
        MUL  R4,R4,R5
        ADD  R1,R1,R4
        BGEU gs_2b
        ADDI R3,R3,1
gs_2b: ADD  R2,R2,R3
        LW   R4,3(R7)
        ADD  R1,R1,R4
        BGEU gs_2c
        ADDI R2,R2,1
gs_2c: LW   R4,4(R7)
        ADD  R2,R2,R4
        SRAI R3,R2,13           ; -1 ou 0 : la somme est dans [-2^29, 2^29), le résultat tient sur 16 bits
        ADDI R3,R3,1
        ADDI R0,R3,-2           ; C = 1 si R3 >= 2 (non signé)
        BLTU gs_2s
        SLLI R2,R2,2
        SRLI R1,R1,14
        OR   R1,R1,R2           ; (somme) >> 14
        B    gs_2d
gs_2s: TST  R2
        LI   R1,0x7FFF
        BGE  gs_2d
        LI   R1,0x8000
gs_2d:
gs_ze:  ADDI R0,R1,-2           ; R1 = ze
        BLT  gs_fin             ; ze <= NEAR : derrière
        SW   R1,6(R6)
        MOV  R2,R1
        LW   R1,4(R6)
        CALL gs_proj
        LI   R4,_vcx
        LW   R4,0(R4)
        TST  R3
        BNE  gs_xn
        LI   R5,0x7FFF          ; xs = cx + q : hors si q > 32767 - cx
        SUB  R5,R5,R4
        CMP  R5,R1
        BLTU gs_fin
        ADD  R1,R4,R1
        B    gs_xok
gs_xn:  ADDI R0,R3,-2
        BEQ  gs_fin             ; q >= 65536
        LI   R5,0x8000          ; xs = cx - q : hors si q > cx + 32768
        ADD  R5,R5,R4
        CMP  R5,R1
        BLTU gs_fin
        SUB  R1,R4,R1
gs_xok: SRAI R1,R1,4
        LW   R2,1(R6)
        SW   R1,0(R2)
        LW   R1,5(R6)
        LW   R2,6(R6)
        CALL gs_proj
        LI   R4,_vcy
        LW   R4,0(R4)
        TST  R3
        BNE  gs_yn
        LI   R5,0x8000          ; ys = cy - q
        ADD  R5,R5,R4
        CMP  R5,R1
        BLTU gs_fin
        SUB  R1,R4,R1
        B    gs_yok
gs_yn:  ADDI R0,R3,-2
        BEQ  gs_fin
        LI   R5,0x7FFF          ; ys = cy + q
        SUB  R5,R5,R4
        CMP  R5,R1
        BLTU gs_fin
        ADD  R1,R4,R1
gs_yok: SRAI R1,R1,4
        LW   R2,1(R6)
        SW   R1,1(R2)
        LW   R1,12(R6)
        SW   R1,2(R2)
        LLI  R1,1
        SW   R1,3(R2)
gs_fin: LW   R4,8(R6)
        LW   R5,9(R6)
        LW   R7,10(R6)
        ADDI R6,R6,11
        RET
gs_pl:  SW   R1,1(R6)           ; gplace(5) en C : la file est pleine, ou un programme envoie ses commandes
        SW   R2,2(R6)
        SW   R3,3(R6)
        LLI  R1,5
        CALL _gplace
        LW   R1,1(R6)
        LW   R2,2(R6)
        LW   R3,3(R6)
        B    gs_vx
gs_grand:                       ; x, y ou z hors de [-16384, 16383] : calcul sur 48 bits, en C
        LW   R1,11(R6)
        SW   R1,0(R6)
        LLI  R1,0
        LW   R2,2(R6)
        LW   R3,3(R6)
        CALL _gcoord_exact
        SW   R1,4(R6)
        LW   R1,11(R6)
        SW   R1,0(R6)
        LLI  R1,1
        LW   R2,2(R6)
        LW   R3,3(R6)
        CALL _gcoord_exact
        SW   R1,5(R6)
        LW   R1,11(R6)
        SW   R1,0(R6)
        LLI  R1,2
        LW   R2,2(R6)
        LW   R3,3(R6)
        CALL _gcoord_exact
        B    gs_ze

; R1 = e, R2 = ze (2 à 32767) -> R1 = q = floor((|e f| 16 + (ze >> 1)) / ze), R3 = 0 si e >= 0, 1 si e < 0, 2 si q > 65535.
; Détruit R4 et R5.
gs_proj:
        LI   R4,_vf
        LW   R4,0(R4)
        LLI  R3,0
        TST  R1
        BGE  gp_p
        SUB  R1,R0,R1           ; |e| (32768 reste 0x8000, lu sans signe)
        LLI  R3,1
gp_p:   MULHU R5,R1,R4
        MUL  R1,R1,R4           ; (R5:R1) = |e| f, moins de 2^25
        SLLI R5,R5,4
        SRLI R4,R1,12
        OR   R5,R5,R4
        SLLI R1,R1,4
        SRLI R4,R2,1
        ADD  R1,R1,R4
        BGEU gp_c
        ADDI R5,R5,1
gp_c:   CMP  R5,R2
        BGEU gp_h               ; mot haut >= ze : q >= 65536
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_0a
        ADDI R5,R5,1
gp_0a: SUB  R4,R5,R2
        BLTU gp_0b
        MOV  R5,R4
        ADDI R1,R1,1
gp_0b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_1a
        ADDI R5,R5,1
gp_1a: SUB  R4,R5,R2
        BLTU gp_1b
        MOV  R5,R4
        ADDI R1,R1,1
gp_1b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_2a
        ADDI R5,R5,1
gp_2a: SUB  R4,R5,R2
        BLTU gp_2b
        MOV  R5,R4
        ADDI R1,R1,1
gp_2b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_3a
        ADDI R5,R5,1
gp_3a: SUB  R4,R5,R2
        BLTU gp_3b
        MOV  R5,R4
        ADDI R1,R1,1
gp_3b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_4a
        ADDI R5,R5,1
gp_4a: SUB  R4,R5,R2
        BLTU gp_4b
        MOV  R5,R4
        ADDI R1,R1,1
gp_4b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_5a
        ADDI R5,R5,1
gp_5a: SUB  R4,R5,R2
        BLTU gp_5b
        MOV  R5,R4
        ADDI R1,R1,1
gp_5b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_6a
        ADDI R5,R5,1
gp_6a: SUB  R4,R5,R2
        BLTU gp_6b
        MOV  R5,R4
        ADDI R1,R1,1
gp_6b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_7a
        ADDI R5,R5,1
gp_7a: SUB  R4,R5,R2
        BLTU gp_7b
        MOV  R5,R4
        ADDI R1,R1,1
gp_7b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_8a
        ADDI R5,R5,1
gp_8a: SUB  R4,R5,R2
        BLTU gp_8b
        MOV  R5,R4
        ADDI R1,R1,1
gp_8b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_9a
        ADDI R5,R5,1
gp_9a: SUB  R4,R5,R2
        BLTU gp_9b
        MOV  R5,R4
        ADDI R1,R1,1
gp_9b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_10a
        ADDI R5,R5,1
gp_10a: SUB  R4,R5,R2
        BLTU gp_10b
        MOV  R5,R4
        ADDI R1,R1,1
gp_10b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_11a
        ADDI R5,R5,1
gp_11a: SUB  R4,R5,R2
        BLTU gp_11b
        MOV  R5,R4
        ADDI R1,R1,1
gp_11b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_12a
        ADDI R5,R5,1
gp_12a: SUB  R4,R5,R2
        BLTU gp_12b
        MOV  R5,R4
        ADDI R1,R1,1
gp_12b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_13a
        ADDI R5,R5,1
gp_13a: SUB  R4,R5,R2
        BLTU gp_13b
        MOV  R5,R4
        ADDI R1,R1,1
gp_13b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_14a
        ADDI R5,R5,1
gp_14a: SUB  R4,R5,R2
        BLTU gp_14b
        MOV  R5,R4
        ADDI R1,R1,1
gp_14b:
        ADD  R5,R5,R5
        ADD  R1,R1,R1
        BGEU gp_15a
        ADDI R5,R5,1
gp_15a: SUB  R4,R5,R2
        BLTU gp_15b
        MOV  R5,R4
        ADDI R1,R1,1
gp_15b:
        RET
gp_h:   LLI  R3,2
        RET

.func _glignes
        ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        LLI  R4,255
        AND  R1,R1,R4
        AND  R2,R2,R4
        AND  R3,R3,R4
        LI   R4,_gcarte
        LW   R4,0(R4)
        LLI  R5,1
        AND  R4,R4,R5
        BEQ  gl_r
        CALL _glignev
        B    gl_fin
gl_r:   SLLI R1,R1,2
        SLLI R2,R2,2
        SLLI R3,R3,2
        LI   R4,_vsom
        ADD  R1,R1,R4
        ADD  R2,R2,R4
        ADD  R3,R3,R4
        LW   R5,3(R2)
        TST  R5
        BEQ  gl_fin             ; i1 pas utilisable : aucun trait
        LW   R5,3(R1)
        TST  R5
        BEQ  gl_2
        CALL gl_trait
gl_2:   CMP  R3,R2
        BEQ  gl_fin
        LW   R5,3(R3)
        TST  R5
        BEQ  gl_fin
        MOV  R1,R2
        MOV  R2,R3
        CALL gl_trait
gl_fin: LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
        RET
; LINE du sommet R1 au sommet R2 (adresses dans vsom), couleur du sommet R1 ; garde R2 et R3, détruit R4 et R5.
gl_trait:
        LI   R4,_glibrecmd      ; gplace(6)
        LW   R4,0(R4)
        TST  R4
        BNE  gt_pl
        LI   R4,_glibre
        LW   R5,0(R4)
        ADDI R5,R5,-6
        BLT  gt_pl
        SW   R5,0(R4)
gt_go:  LI   R4,0xF0A3
        LLI  R5,0
        LUI  R5,0x04
        SW   R5,0(R4)
        LW   R5,0(R1)
        SW   R5,0(R4)
        LW   R5,1(R1)
        SW   R5,0(R4)
        LW   R5,0(R2)
        SW   R5,0(R4)
        LW   R5,1(R2)
        SW   R5,0(R4)
        LW   R5,2(R1)
        SW   R5,0(R4)
        RET
gt_pl:  ADDI R6,R6,-4
        SW   R1,0(R6)
        SW   R2,1(R6)
        SW   R3,2(R6)
        SW   R7,3(R6)
        LLI  R1,6
        CALL _gplace
        LW   R1,0(R6)
        LW   R2,1(R6)
        LW   R3,2(R6)
        LW   R7,3(R6)
        ADDI R6,R6,4
        B    gt_go
