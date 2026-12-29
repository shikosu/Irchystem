/* emu.c : émulateur rapide de l'IM-1, pour les tests du compilateur (Mac, clang).
 *
 *   emu [-v] [-a] [-s] [-n instructions] [-g fichier] [-m fichier] [-p symboles] [-c coûts] programme.imx [arguments]
 *
 * Mêmes instructions, drapeaux et cycles qu'outils/im1emu.py, mais le moniteur n'y est pas : ses
 * appels 0x10 (putc), 0x11 (getc), 0x12 (puts), 0x13 et l'API fichiers 0x15 sont faits par le Mac et
 * ne comptent aucun cycle. La preuve finale se fait toujours avec le vrai moniteur dans im1emu.py.
 *
 * Pour débusquer les fautes, la RAM et la SDRAM partent remplies de 0xA5A5, chaque appel du moniteur
 * détruit R2, R3 (et R5 pour 0x15), et le programme doit rendre R4, R5 et R6 comme il les a reçus.
 * Deux comptes de cycles : l'ancien cœur (3 / LW 5 / division 20, comme im1emu.py) et le nouveau
 * (rapport 03 §1 et §3, ISA v1.2), dont les coûts se règlent : -c alu,saut,sautpris,sw,lw,div,div0,ligne,ecriture,swmem
 * (défaut 1,1,1,1,3,18,1,10,5,1). swmem (correctifs 2 et 3 de la carte CPU, 22/12/2026) : cycles ajoutés à un LW, LWX, SW
 * ou SWX qui suit tout de suite un SW / SWX écrit en BSRAM (0x0F00-0x8FFF : RAM, VRAM, attributs) ; rien si cette
 * instruction vient d'une ligne absente du cache d'instructions (le cœur attendait déjà) ; 0 = carte d'avant. Le nouveau compte comprend les deux caches du rapport 03 §3 : lignes de
 * 8 mots, une seule place, étiquette = adresse réelle en SDRAM ; instructions 256 lignes (PC dans
 * 0xC000-0xDFFF), données 128 lignes (LW, LWX, SW, SWX dans 0xA000-0xDFFF). Une ligne absente coûte
 * « ligne » cycles de plus. Une écriture en SDRAM coûte 1 cycle mais occupe la SDRAM « ecriture » cycles :
 * le SW suivant vers la SDRAM ou une ligne absente attend qu'elle soit finie. Elle met à jour le cache
 * de données et oublie la ligne du cache d'instructions.
 * ISA v1.2 : LWX, SWX (0xD), SLLI, SRLI, SRAI (0xE). Avec -a (ancien cœur), 0xD et 0xE sont des HALT.
 *
 * Chronomètre, pour tests/c/perf : écrire 1 en 0xF0F8 le lance, 0 l'arrête ; -v l'affiche.
 * -t suit chaque instruction, -v affiche les cycles et la pile au plus profond, -g garde les mots écrits dans GFX_CMD,
 * -m garde, à la fin ou à l'arrêt sur une faute, les 8 192 mots de la fenêtre 0xA000 (octet haut d'abord),
 * -p mesure le temps passé dans chaque fonction (table de « as -s »).
 * -s compte les paires d'instructions qu'une instruction nouvelle ferait en une (gain d'un cycle chacune) :
 *    LLI puis décalage par ce registre, ADD puis LW/SW dont c'est la base, comparaison dans R0 puis Bcc,
 *    LLI puis LUI ; et les LW en SDRAM. Total, puis pendant le chronomètre.                */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint16_t mem[65536], r[8], bank[2] = {0, 1};
static uint16_t *sd;
static uint64_t cyc, cyn, ins, maxi = 4000000000ull;
static uint64_t prof[65536];
static int K[10] = {1, 1, 1, 1, 3, 18, 1, 10, 5, 1};   /* LIGNE 10, ECR 5 : mesurés sur le Verilog (contrat 03 v1.2) ; SWM : correctif 3 */
enum { ALU, SAUT, PRIS, SW_, LW_, DIV_, DIV0, LIGNE, ECR, SWM };
static int swb;                      /* 1 : l'instruction d'avant a écrit une BSRAM (SW / SWX dans 0x0F00-0x8FFF), voir SWM */
static int ancien;                   /* -a : ISA v1.1 seulement */
static uint32_t itag[256], dtag[128];/* caches : numéro de ligne réelle + 1, 0 = vide */
static uint64_t occupe;              /* la SDRAM finit d'écrire à ce cycle (nouveau compte) */
static uint64_t nmi, nmd;            /* lignes absentes : instructions, données */
static void attend(void) { if (cyn < occupe) cyn = occupe; }
static uint32_t reelle(uint16_t a) { return bank[a >> 14 & 1] << 13 | (a & 0x1FFF); }
static int minsp = 0xFFFF, verb, suit, fini;
static FILE *fin, *fout, *gfx;
static char nom[64];
static long ngfx;
static uint64_t chr, chn, dc, dn;    /* chronomètre : totaux, départs */
static uint64_t st[2][5];            /* -s : paires, en tout et pendant le chronomètre */
static int stat, chon, pop = -1, pd, pfn;

static const char *fmem;             /* -m */
static void garde(void) {
    FILE *f;
    int i;
    if (!fmem || !(f = fopen(fmem, "wb"))) return;
    for (i = 0; i < 8192; i++) { putc(sd[bank[0] << 13 | i] >> 8, f); putc(sd[bank[0] << 13 | i] & 255, f); }
    fclose(f);
}

static void mort(const char *m, int pc) {
    fflush(stdout);
    garde();
    fprintf(stderr, "emu : %s ; PC=%04X R1=%04X R2=%04X R3=%04X R4=%04X R5=%04X R6=%04X R7=%04X, %llu instructions\n",
            m, pc, r[1], r[2], r[3], r[4], r[5], r[6], r[7], (unsigned long long)ins);
    exit(99);
}

static uint16_t lit(uint16_t a) {
    if (a < 0x8000 || (a >= 0x9000 && a < 0xA000)) return mem[a];
    if (a < 0x9000) return a < 0x8D80 ? mem[a] : 0;
    if (a < 0xE000) {
        uint32_t x = reelle(a);
        st[0][4]++; st[1][4] += chon; cyc += 7;
        if (dtag[x >> 3 & 127] != (x >> 3) + 1) { attend(); cyn += K[LIGNE]; nmd++; dtag[x >> 3 & 127] = (x >> 3) + 1; }
        return sd[x];
    }
    switch (a) {
    case 0xF020: return cyc * 1000 / 25200000;
    case 0xF040: return 2;
    case 0xF060: return bank[0];
    case 0xF061: return bank[1];
    case 0xF062: return 1;
    case 0xF0A0: return 0x6F01;
    case 0xF0A1: return 0x15;
    case 0xF0A2: return 1024;
    }
    return a >= 0xF000 && a < 0xF100 ? mem[a] : 0;
}

static void ecrit(uint16_t a, uint16_t v) {
    if (a < 0x0F00 || (a >= 0x9000 && a < 0xA000)) mort("écriture dans la ROM", a);
    if (a >= 0xA000 && a < 0xE000) {
        uint32_t x = reelle(a);
        cyc += 5;
        attend();
        occupe = cyn + K[ECR];
        if (itag[x >> 3 & 255] == (x >> 3) + 1) itag[x >> 3 & 255] = 0;
        sd[x] = v;
        return;
    }
    if (a >= 0x0F00 && a < 0x9000) swb = 1;
    if (a == 0xF060 || a == 0xF061) { bank[a & 1] = v & 0x1FF; return; }
    if (a == 0xF0A3) { ngfx++; if (gfx) fprintf(gfx, "%04X\n", v); return; }
    if (a == 0xF0F8) { chon = v != 0; if (v) { dc = cyc; dn = cyn; } else { chr += cyc - dc; chn += cyn - dn - K[SW_]; } }
    mem[a] = v;
}

static void api(void) {
    int op = r[1], c, n;
    r[1] = 0;
    switch (op) {
    case 0: break;
    case 1:
        for (n = 0; n < 63 && (c = lit(r[2] + n)); n++) nom[n] = c;
        nom[n] = 0;
        break;
    case 5: if (remove(nom)) r[1] = 0x1002; break;
    case 6:
        if (fin) fclose(fin);
        fin = fopen(nom, "rb");
        if (!fin) r[1] = 0x1002;
        break;
    case 7:
        if (!fin) { r[1] = 0x1009; break; }
        for (n = 0; n < r[4]; ) {
            if ((c = getc(fin)) == EOF) break;
            if (r[3]) { if (c != 13) ecrit(r[2] + n++, c); }
            else { int d = getc(fin); ecrit(r[2] + n++, c << 8 | (d == EOF ? 0 : d)); }
        }
        r[2] = n; r[3] = 0xDEAD; r[5] = 0xDEAD;
        return;
    case 8:
        fout = fopen(nom, "wb");
        if (!fout) r[1] = 0x1004;
        break;
    case 9:
        if (!fout) { r[1] = 0x1009; break; }
        for (n = 0; n < r[4]; n++) {
            c = lit(r[2] + (r[3] ? n : n >> 1));
            putc(r[3] ? c & 255 : n & 1 ? c & 255 : c >> 8, fout);
        }
        break;
    case 10:
        if (!fout) { r[1] = 0x1009; break; }
        fclose(fout); fout = 0;
        break;
    default: mort("opération de fichier inconnue", op);
    }
    r[2] = r[3] = r[5] = 0xDEAD;
}

static void moniteur(int pc) {
    int c;
    uint64_t s = cyc, sn = cyn;
    switch (pc) {
    case 0x10: putchar(r[1] == 13 ? '\n' : r[1]); r[2] = r[3] = 0xDEAD; break;
    case 0x11: c = getchar(); r[1] = c == EOF ? 27 : c == '\n' ? 13 : c; r[2] = r[3] = 0xDEAD; break;
    case 0x12: for (c = r[1]; lit(c); c++) putchar(lit(c) == 13 ? '\n' : lit(c)); r[1] = r[2] = r[3] = 0xDEAD; break;
    case 0x13: printf("%04X", r[1]); r[1] = r[2] = r[3] = 0xDEAD; break;
    case 0x15: api(); break;
    case 0x0FFF: fini = 1; return;
    default: mort("saut hors du programme", pc);
    }
    cyc = s; cyn = sn;
}

struct sy { int a; char n[40]; } sy[20000];
static int nsy;
static int csy(const void *a, const void *b) { return ((struct sy *)a)->a - ((struct sy *)b)->a; }

int main(int argc, char **argv) {
    int i = 1, a, n, hi, lo, org;
    char *syf = 0, lg[80];
    FILE *f;
    for (; i < argc && argv[i][0] == '-'; i++) {
        if (argv[i][1] == 'v') verb = 1;
        else if (argv[i][1] == 't') suit = 1;
        else if (argv[i][1] == 'n') maxi = strtoull(argv[++i], 0, 0);
        else if (argv[i][1] == 'g') gfx = fopen(argv[++i], "w");
        else if (argv[i][1] == 'm') fmem = argv[++i];
        else if (argv[i][1] == 'p') syf = argv[++i];
        else if (argv[i][1] == 's') stat = 1;
        else if (argv[i][1] == 'a') ancien = 1;
        else if (argv[i][1] == 'c') { char *t = strtok(argv[++i], ","); for (n = 0; n < 10 && t; n++) { K[n] = atoi(t); t = strtok(0, ","); } }
        else { fprintf(stderr, "option inconnue %s\n", argv[i]); return 2; }
    }
    if (i >= argc || !(f = fopen(argv[i], "rb"))) { fprintf(stderr, "usage : emu [-v] [-t] [-a] [-s] [-n max] [-c couts] [-g gfx] [-p sym] programme.imx [arguments]\n"); return 2; }
    sd = malloc(1 << 23);
    for (n = 0; n < 1 << 22; n++) sd[n] = 0xA5A5;
    for (n = 0; n < 65536; n++) mem[n] = n < 0xF000 ? 0xA5A5 : 0;
    hi = getc(f); org = a = hi << 8 | getc(f);
    while ((hi = getc(f)) != EOF && (lo = getc(f)) != EOF) {
        if (a >= 0xA000 && a < 0xE000) sd[bank[a >> 14 & 1] << 13 | (a & 0x1FFF)] = hi << 8 | lo;
        else mem[a] = hi << 8 | lo;
        a++;
    }
    fclose(f);
    /* La ligne que le moniteur aurait reçue : « run nom.imx arguments » (le nom sans son dossier, comme sur la carte SD).
       Coupée à la taille de lg : un chemin long ne doit pas déborder (snprintf rend la longueur voulue, pas écrite). */
    n = snprintf(lg, sizeof lg, "run");
    for (int p = i; i < argc && n < (int)sizeof lg - 1; i++) {
        char *s = argv[i], *b = i == p && strrchr(s, '/') ? strrchr(s, '/') + 1 : s;
        n += snprintf(lg + n, sizeof lg - n, " %s", b);
    }
    if (n > (int)sizeof lg - 1) n = sizeof lg - 1;
    for (n = 0; lg[n]; n++) mem[0x0F10 + n] = lg[n];
    mem[0x0F10 + n] = 0;
    r[1] = 0x1111; r[2] = 0x2222; r[3] = 0x3333; r[4] = 0x4444; r[5] = 0x5555; r[6] = 0x7FE0; r[7] = 0x0FFF;
    uint16_t pc = org;
    int Z = 0, N = 0, C = 0, V = 0;
    while (1) {
        if (pc < 0x1000) {
            moniteur(pc);
            swb = 0;
            if (fini) break;
            pc = r[7];
            continue;
        }
        if (pc >= 0x7C00 && (pc < 0xC000 || pc >= 0xE000)) mort("exécution hors de la mémoire", pc);
        uint16_t ir, x, y, z, q = pc;
        uint64_t c0 = cyn;
        int sp = swb, absente = 0;
        swb = 0;
        if (pc < 0x8000) ir = mem[pc];
        else {
            uint32_t a = reelle(pc);
            if (itag[a >> 3 & 255] != (a >> 3) + 1) { attend(); cyn += K[LIGNE]; nmi++; itag[a >> 3 & 255] = (a >> 3) + 1; absente = 1; }
            ir = sd[a];
        }
        int op = ir >> 12, d = ir >> 9 & 7, s1 = ir >> 6 & 7, s2 = ir >> 3 & 7, fn = ir & 7, t;
        if (sp && !absente && (op == 2 || op == 3 || op == 13 && fn <= 1)) cyn += K[SWM];   /* correctifs 2 et 3 : un cycle d'attente */
        uint16_t im = (ir & 63) | (ir & 32 ? 0xFFC0 : 0);
        r[0] = 0;
        if (suit) fprintf(stderr, "%04X %04X  %04X %04X %04X %04X %04X %04X %04X\n", pc, ir, r[1], r[2], r[3], r[4], r[5], r[6], r[7]);
        cyc += 3; cyn += K[op == 6 || op == 7 || op == 8 ? SAUT : op == 2 || op == 13 && !fn ? LW_ : op == 3 || op == 13 ? SW_ : ALU];
        if (stat) {
            int k = -1;
            if (op == 0 && fn >= 5 && pop == 4 && pd == s2) k = 0;
            else if ((op == 2 || op == 3) && pop == 0 && pfn == 0 && pd == s1 && pd) k = 1;
            else if (op == 6 && d && (pop == 0 || pop == 1) && !pd) k = 2;
            else if (op == 5 && pop == 4 && pd == d) k = 3;
            if (k >= 0) { st[0][k]++; st[1][k] += chon; }
            pop = op; pd = d; pfn = fn;
        }
        pc++;
        if (++ins > maxi) mort("trop d'instructions", q);
        switch (op) {
        case 0: case 1:
            x = r[s1]; y = op ? im : r[s2];
            C = V = 0;
            switch (op ? 0 : fn) {
            case 0: z = x + y; C = z < x; V = (~(x ^ y) & (x ^ z)) >> 15 & 1; break;
            case 1: z = x - y; C = x < y; V = ((x ^ y) & (x ^ z)) >> 15 & 1; break;
            case 2: z = x & y; break;
            case 3: z = x | y; break;
            case 4: z = x ^ y; break;
            case 5: z = x << (y & 15); break;
            case 6: z = x >> (y & 15); break;
            default: z = (int16_t)x >> (y & 15);
            }
            r[d] = z; Z = !z; N = z >> 15;
            if (d == 6 && z < minsp && z >= 0x1000 && z <= 0x7C00) minsp = z;
            break;
        case 2: cyc += 2; r[d] = lit(r[s1] + im); break;
        case 3: ecrit(r[s1] + im, r[d]); break;
        case 4: r[d] = ir & 255; break;
        case 5: r[d] = (ir & 255) << 8 | (r[d] & 255); break;
        case 6:
            t = d == 0 ? 1 : d == 1 ? Z : d == 2 ? !Z : d == 3 ? N != V : d == 4 ? N == V : d == 5 ? C : d == 6 ? !C : !Z && N == V;
            if (t) cyn += K[PRIS] - K[SAUT], pc += (ir & 511) | (ir & 256 ? 0xFE00 : 0);
            break;
        case 7: cyn += K[PRIS] - K[SAUT]; r[7] = pc; pc += (ir & 4095) | (ir & 2048 ? 0xF000 : 0); break;
        case 8: cyn += K[PRIS] - K[SAUT]; x = r[s1] + im; r[d] = pc; pc = x; break;
        case 10:
            x = r[s1]; y = r[s2];
            if (fn >= 4) { if (y) cyc += 17; cyn += K[y ? DIV_ : DIV0] - K[ALU]; }
            switch (fn) {
            case 0: z = x * y; break;
            case 1: z = (uint32_t)x * y >> 16; break;
            case 2: z = (int32_t)(int16_t)x * (int16_t)y >> 16; break;
            case 4: z = y ? x / y : 0xFFFF; break;
            case 5: z = y ? x % y : x; break;
            case 6: z = y ? (int16_t)x / (int16_t)y : 0xFFFF; break;
            case 7: z = y ? (int16_t)x % (int16_t)y : x; break;
            default: mort("instruction réservée", q); z = 0;
            }
            r[d] = z;
            break;
        case 13:                    /* ISA v1.2 : LWX, SWX */
            if (ancien || fn > 1) mort("HALT (0xD)", q);
            if (fn) ecrit(r[s1] + r[s2], r[d]);
            else { cyc += 2; r[d] = lit(r[s1] + r[s2]); }
            break;
        case 14:                    /* ISA v1.2 : SLLI, SRLI, SRAI */
            t = ir >> 4 & 3; x = r[s1]; y = ir & 15;
            if (ancien || t == 3) mort("HALT (0xE)", q);
            z = t == 0 ? x << y : t == 1 ? x >> y : (uint16_t)((int16_t)x >> y);
            r[d] = z; Z = !z; N = z >> 15; C = V = 0;
            break;
        default: mort(ir == 0x9000 ? "HALT" : "instruction réservée", q);
        }
        prof[q] += cyn - c0;
    }
    fflush(stdout);
    garde();
    if (r[4] != 0x4444 || r[5] != 0x5555 || r[6] != 0x7FE0) mort("R4, R5 ou R6 non rendus au moniteur", 0x0FFF);
    if (verb) fprintf(stderr, "cycles %llu nouveau %llu instructions %llu pile %d gfx %ld\n", (unsigned long long)cyc, (unsigned long long)cyn, (unsigned long long)ins,
                      minsp == 0xFFFF ? 0 : 0x7C00 - minsp, ngfx);
    if (verb && (nmi || nmd)) fprintf(stderr, "lignes absentes : instructions %llu, données %llu\n", (unsigned long long)nmi, (unsigned long long)nmd);
    if (verb && chr) fprintf(stderr, "chrono %llu nouveau %llu\n", (unsigned long long)chr, (unsigned long long)chn);
    for (i = 0; stat && i < 2; i++) {
        double t = i ? chn : cyn;
        if (t) fprintf(stderr, "%s : décalage-constante %.1f %%, LW/SW (a+b) %.1f %%, comparaison+Bcc %.1f %%, LLI+LUI %.1f %%, LW en SDRAM %llu (%.1f %% des cycles)\n",
                       i ? "chrono" : "tout", 100 * st[i][0] / t, 100 * st[i][1] / t, 100 * st[i][2] / t, 100 * st[i][3] / t,
                       (unsigned long long)st[i][4], 100 * st[i][4] * (double)K[LW_] / t);
    }
    if (syf && (f = fopen(syf, "r"))) {
        while (nsy < 20000 && fscanf(f, "%x %39s", &sy[nsy].a, sy[nsy].n) == 2) if (sy[nsy].n[0] != 'L') nsy++; else if (0) break;
        qsort(sy, nsy, sizeof sy[0], csy);
        uint64_t tot = 0, *sm = calloc(nsy + 1, 8);
        for (a = 0, n = -1; a < 65536; a++) {
            while (n + 1 < nsy && sy[n + 1].a <= a) n++;
            if (n >= 0) sm[n] += prof[a];
            tot += prof[a];
        }
        for (i = 0; i < 40; i++) {
            int m = 0;
            for (n = 1; n < nsy; n++) if (sm[n] > sm[m]) m = n;
            if (!sm[m]) break;
            fprintf(stderr, "%5.1f %%  %s\n", 100.0 * sm[m] / tot, sy[m].n);
            sm[m] = 0;
        }
    }
    return r[1] & 255;
}
