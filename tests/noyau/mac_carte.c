/* mac_carte.c : os/fat.c sur le Mac (rapport 18), sans émulateur : le noyau compilé par clang, un moniteur recopié de fs_fragment.asm et
   monitor_ext.asm (IM-1-irchystem) dans sa RAM simulée (mram_mac), et une image de carte FAT32. Des opérations tirées au hasard, par les
   fonctions du noyau et par des ops du moniteur que le noyau ne voit pas (programmes d'avant) ; après chacune, l'image est relue à part :
     - les copies de la FAT sont égales, aucun cluster perdu ni partagé, chaque fichier a exactement son contenu ;
     - une écriture n'est refusée (« carte pleine ») que si elle ne tient pas dans ce qui était libre ;
     - ce que le noyau croit : tout secteur de FAT qui a un cluster libre a son bit à 1 (banque 45).
   mac_carte IMAGE graine opérations libres : IMAGE est faite par mac_carte.sh ; tout y est pris, sauf « libres » clusters éparpillés. */
#include "../../os/noyau.c"
#include <fcntl.h>

#define M mram_mac
#define M32(a) ((unsigned)M[(a) + 1] << 16 | M[a])
static void met32(int a, unsigned v) { M[a] = v; M[a + 1] = v >> 16; }

static int fd, ops;
static unsigned long graine;
static unsigned hasard(unsigned n) { graine = graine * 6364136223846793005ul + 1442695040888963407ul; return (graine >> 33) % n; }
static void rate(const char *f, int a, int b) { printf("ECHEC op %d : %s (%d, %d)\n", ops, f, a, b); exit(1); }

/* ---- le moniteur ---- */
static unsigned char sec[512];
static int nlu_fat;                /* secteurs de FAT lus par le moniteur */
static void lba_lit(unsigned l, unsigned char *b) { if (pread(fd, b, 512, l * 512L) != 512) rate("lecture hors de l'image", l, 0); }
static void lba_met(unsigned l, unsigned char *b) { if (pwrite(fd, b, 512, l * 512L) != 512) rate("ecriture hors de l'image", l, 0); }
static unsigned u16(unsigned char *b, int k) { return b[k] | b[k + 1] << 8; }
static unsigned u32(unsigned char *b, int k) { return u16(b, k) | u16(b, k + 2) << 16; }
static unsigned g_fat, g_fsz, g_dat, g_max, g_nfat, g_spc, g_root;
static unsigned char nom83[11], xwn[11];
static unsigned dlba, doff, wdlba, wdoff, prevc;
static int wnew;
static unsigned fscl;

static int ens(void) {
    int s;
    if (M[FS_OK]) return 0;
    lba_lit(0, sec);
    g_spc = sec[13]; g_nfat = sec[16]; g_fat = u16(sec, 14); g_fsz = u32(sec, 36); g_root = u32(sec, 44);
    g_dat = g_fat + g_nfat * g_fsz;
    for (s = 0; 1 << s != g_spc; s++) ;
    g_max = ((u32(sec, 32) ? u32(sec, 32) : u16(sec, 19)) - g_dat) / g_spc + 2;
    M[FS_SH] = s; M[FS_NFAT] = g_nfat;
    met32(FS_FAT, g_fat); met32(FS_FSZ, g_fsz); met32(FS_DAT, g_dat); met32(FS_ROOT, g_root); met32(FS_MAXCL, g_max);
    met32(FS_FSI, u16(sec, 48)); met32(FC_LBA, 0xFFFFFFFF); met32(FS_HINT, 2);
    M[FS_DIRTY] = 0; M[FS_OK] = 1;
    return 0;
}
static int fatbuf(unsigned c) {
    unsigned char b[512];
    unsigned l = g_fat + (c >> 7);
    int i;
    if (M32(FC_LBA) != l) {
        lba_lit(l, b);
        nlu_fat++;
        for (i = 0; i < 256; i++) M[FATBUF + i] = b[2 * i] << 8 | b[2 * i + 1];
        met32(FC_LBA, l);
    }
    return FATBUF + 2 * (c & 127);
}
static unsigned fget(unsigned c) { int k = fatbuf(c); return (unsigned)fa_sw(M[k]) | (unsigned)(fa_sw(M[k + 1]) & 0xFFF) << 16; }
static void fset(unsigned c, unsigned v) {
    unsigned char b[512];
    int i, k = fatbuf(c);
    M[k] = fa_sw(v); M[k + 1] = fa_sw(v >> 16);
    for (i = 0; i < 256; i++) { b[2 * i] = M[FATBUF + i] >> 8; b[2 * i + 1] = M[FATBUF + i]; }
    for (i = 0; i < g_nfat; i++) lba_met(M32(FC_LBA) + i * g_fsz, b);
}
static int bout(unsigned v) { return v < 2 || v >= 0x0FFFFFF8; }
static unsigned clba(unsigned c, int s) { return g_dat + (c - 2) * g_spc + s; }
static int alloc1(unsigned *c) {
    int tour = 0;
    for (*c = M32(FS_HINT); ; (*c)++) {
        if (*c >= g_max) { if (tour++) return E_FULLC; *c = 2; }
        if (!fget(*c)) break;
    }
    fset(*c, 0x0FFFFFFF);
    met32(FS_HINT, *c + 1);
    return 0;
}
static void rend(unsigned c) {
    while (c >= 2) {
        unsigned v = fget(c);
        met32(T2, v);
        fset(c, 0);
        if (bout(v)) return;
        c = v;
    }
}
static int trouve(unsigned char *n) {          /* fs_find ; n = 0 : fs_slot */
    unsigned c = M32(FS_ROOT);
    int s, k;
    for (;;) {
        for (s = 0; s < g_spc; s++) {
            lba_lit(clba(c, s), sec);
            for (k = 0; k < 512; k += 32) {
                dlba = clba(c, s); doff = k;
                if (!n) { if (!sec[k] || sec[k] == 0xE5) return 0; continue; }
                if (!sec[k]) return E_NOTF;
                if (sec[k] == 0xE5 || sec[k + 11] & 0x0E || memcmp(sec + k, n, 11)) continue;
                M[FS_ATTR] = sec[k + 11];
                fscl = u16(sec, k + 26) | u16(sec, k + 20) << 16;
                return 0;
            }
        }
        c = fget(c);
        if (bout(c)) return n ? E_NOTF : E_FULLD;
    }
}
static int op_mon(int op, char *nom) {
    int e, i, j;
    if (op == 1) {
        memset(nom83, ' ', 11);
        for (i = j = 0; nom[i]; i++) if (nom[i] == '.') j = 8; else nom83[j++] = nom[i];
        return 0;
    }
    ens();
    if (op == 0) return 0;
    if (op == 5 || op == 8) {
        if (!M[FS_DIRTY]) { lba_lit(M32(FS_FSI), sec); memset(sec + 488, 255, 8); lba_met(M32(FS_FSI), sec); M[FS_DIRTY] = 1; }
    }
    if (op == 8) {
        M[X_WON] = 0;
        e = trouve(nom83);
        if (e) {
            if (e != E_NOTF || (e = trouve(0))) return e;
            met32(W_OCL, 0); wnew = 1;
        } else {
            if (M[FS_ATTR] & 0x10) return E_ISDIR;
            met32(W_OCL, fscl); wnew = 0;
        }
        wdlba = dlba; wdoff = doff; prevc = 0;
        met32(W_FC, 0); met32(FS_LEN, 0);
        memcpy(xwn, nom83, 11);
        M[X_WON] = 1;
        return 0;
    }
    if (op == 10) {
        if (!M[X_WON]) return 0x1009;
        M[X_WON] = 0;
        lba_lit(wdlba, sec);
        if (wnew) { memset(sec + wdoff, 0, 32); memcpy(sec + wdoff, xwn, 11); sec[wdoff + 11] = 0x20; }
        i = M[W_FC + 1]; j = M[W_FC];
        sec[wdoff + 20] = i; sec[wdoff + 21] = i >> 8; sec[wdoff + 26] = j; sec[wdoff + 27] = j >> 8;
        for (i = 0; i < 4; i++) sec[wdoff + 28 + i] = M32(FS_LEN) >> 8 * i;
        lba_met(wdlba, sec);
        rend(M32(W_OCL));
        return 0;
    }
    e = trouve(nom83);
    if (e) return e;
    if (M[FS_ATTR] & 0x10) return E_ISDIR;
    if (op == 5) { lba_lit(dlba, sec); sec[doff] = 0xE5; lba_met(dlba, sec); rend(fscl); }
    return 0;
}
static int op9(int *adr, int mode, int n) {
    unsigned len, c, k;
    int p, e;
    if (!M[X_WON]) return 0x1009;
    n &= 0xFFFF;
    for (k = 0; k < n; ) {
        len = M32(FS_LEN);
        if (!(len & (g_spc * 512 - 1))) {
            e = alloc1(&c);
            if (e) return e;
            if (prevc) fset(prevc, c); else met32(W_FC, c);
            prevc = c;
        }
        p = len >> 9 & g_spc - 1;
        if (len & 511) lba_lit(clba(prevc, p), sec); else memset(sec, 0, 512);
        do { sec[len++ & 511] = mode ? adr[k] : k & 1 ? adr[k >> 1] : adr[k >> 1] >> 8; k++; } while (k < n && len & 511);
        lba_met(clba(prevc, p), sec);
        met32(FS_LEN, len);
    }
    return 0;
}

/* ---- la carte relue, et ce qu'elle doit contenir ---- */
enum { NF = 24 };
struct f { int la, dos, taille, g; char nom[24]; } fic[NF];        /* taille en octets ; g : graine du contenu */
static unsigned char octet_de(int g, int i) { return (g * 7919 + i * 31 + (i >> 8) * 17) >> 3; }
static unsigned *f1, *f2;
static char *vu_cl;
static int nl;                     /* clusters libres */

static void prend(unsigned c) {
    for (; ; c = f1[c]) {
        if (c < 2 || c >= g_max) rate("chaine hors de la carte", c, 0);
        if (!f1[c]) rate("chaine vers un cluster libre", c, 0);
        if (vu_cl[c]) rate("cluster partage", c, 0);
        vu_cl[c] = 1;
        if (f1[c] >= 0x0FFFFFF8) return;
    }
}
static int nvus;
static void dossier_relu(unsigned c0, char *ici) {
    unsigned char *b = malloc(g_spc * 512), *d = malloc(1 << 20);
    unsigned c, c1;
    int k, i, j, n, t;
    char nom[80];
    prend(c0);
    for (c = c0; c < 0x0FFFFFF8; c = f1[c]) {
        if (pread(fd, b, g_spc * 512, clba(c, 0) * 512L) < 0) exit(2);
        for (k = 0; k < g_spc * 512; k += 32) {
            if (!b[k]) goto fin;
            if (b[k] == 0xE5 || b[k] == '.' || b[k + 11] & 8) continue;
            n = sprintf(nom, "%s", ici);
            for (i = 0; i < 11; i++) { if (i == 8 && b[k + 8] != ' ') nom[n++] = '.'; if (b[k + i] != ' ') nom[n++] = b[k + i]; }
            nom[n] = 0;
            c1 = u16(b, k + 26) | u16(b, k + 20) << 16;
            t = u32(b, k + 28);
            if (!strcmp(nom, "/PLEIN.BIN")) { prend(c1); continue; }
            for (i = 0; i < NF && !(fic[i].la && !strcmp(fic[i].nom, nom)); i++) ;
            if (i == NF) { printf("%s\n", nom); rate("fichier en trop", 0, 0); }
            nvus++;
            if (b[k + 11] & 0x10) { if (!fic[i].dos) rate("dossier ?", i, 0); strcat(nom, "/"); dossier_relu(c1, nom); continue; }
            if (t != fic[i].taille) rate("taille", t, fic[i].taille);
            if (!t) { if (c1) rate("vide avec un cluster", c1, 0); continue; }
            prend(c1);
            for (j = 0; j < t; j += g_spc * 512, c1 = f1[c1]) if (pread(fd, d + j, g_spc * 512, clba(c1, 0) * 512L) < 0) exit(2);
            for (j = 0; j < t; j++) if (d[j] != octet_de(fic[i].g, j)) { printf("%s\n", nom); rate("contenu", j, d[j]); }
        }
    }
fin:
    free(b); free(d);
}
static void relit(void) {
    unsigned c;
    if (pread(fd, f1, g_fsz * 512, g_fat * 512L) < 0) exit(2);
    if (g_nfat > 1 && pread(fd, f2, g_fsz * 512, (g_fat + g_fsz) * 512L) > 0 && memcmp(f1, f2, g_fsz * 512)) rate("les FAT different", 0, 0);
    for (c = 0; c < g_max; c++) f1[c] &= 0x0FFFFFFF;
}
static void verifie_tout(void) {
    unsigned c;
    int i, n;
    relit();
    memset(vu_cl, 0, g_max);
    nvus = 0;
    dossier_relu(g_root, "/");
    for (i = n = 0; i < NF; i++) n += fic[i].la;
    if (n != nvus) rate("fichiers manquants", nvus, n);
    for (nl = 0, c = 2; c < g_max; c++) {
        if (f1[c] && !vu_cl[c] && !(M[X_WON])) rate("cluster perdu", c, f1[c]);
        nl += !f1[c];
    }
    if (M[X_WON]) return;
    cn_vu();                       /* ce que ferait le début de l'appel suivant */
    for (c = 2; c < g_max; c++) if (!f1[c] && c >> 7 < 65536 && !(CN[c >> 11] >> (c >> 7 & 15) & 1)) rate("le noyau croit pris un cluster libre", c, 0);
}

/* ---- la carte de départ : tout est pris par PLEIN.BIN, sauf n clusters éparpillés ---- */
static void remplit(int n) {
    unsigned c, av, prem, np;
    int i, k;
    unsigned char *l = calloc(g_max, 1);
    relit();
    for (i = 0; i < n; ) {
        c = hasard(6) ? 2 + hasard(g_max - 2) : hasard(2) ? g_max - 1 - hasard(3) : 3 + hasard(3);
        for (k = 1 + hasard(4); k-- && i < n && c < g_max; c++) if (!f1[c] && !l[c]) { l[c] = 1; i++; }
    }
    if (pread(fd, f1, g_fsz * 512, g_fat * 512L) < 0) exit(2);
    for (av = prem = np = 0, c = 2; c < g_max; c++) if (!(f1[c] & 0x0FFFFFFF) && !l[c]) { if (av) f1[av] = c; else prem = c; av = c; np++; f1[c] = 0x0FFFFFFF; }
    for (i = 0; i < g_nfat; i++) if (pwrite(fd, f1, g_fsz * 512, (g_fat + i * g_fsz) * 512L) < 0) exit(2);
    lba_lit(clba(g_root, 0), sec);
    for (k = 0; sec[k]; k += 32) ;
    memcpy(sec + k, "PLEIN   BIN", 11); sec[k + 11] = 0x20;
    sec[k + 20] = prem >> 16; sec[k + 26] = prem; sec[k + 27] = prem >> 8; for (np *= g_spc * 512, i = 0; i < 4; i++) sec[k + 28 + i] = np >> 8 * i;
    lba_met(clba(g_root, 0), sec);
    free(l);
}

static int adr[70000];
static char *noms[] = { "A.TXT", "B.TXT", "C.TXT", "D.TXT", "E.TXT", "F.TXT", "G.TXT", "H.TXT" };
static char *doss[] = { "/", "/D1/", "/D2/" };

int main(int argc, char **argv) {
    int n, i, j, k, r, g, t, cl, bes, mode, vieux, pos, m, cache, refus = 0, tient = 0;
    int v[5];
    struct f *f;
    fd = sd_fd = open(argv[1], O_RDWR);
    graine = atol(argv[2]) * 1000003ul + 12345;
    n = atoi(argv[3]);
    mon_mac = op_mon; op9_mac = op9;
    met32(T2, 0x0FFFFFFF);         /* la RAM d'avant le départ */
    for (i = 0; i < 8192; i++) CN[i] = hasard(65536);
    ens();
    f1 = calloc(g_fsz, 512); f2 = calloc(g_fsz, 512); vu_cl = calloc(g_max, 1);
    remplit(atoi(argv[4]));
    cl = g_spc * 512;
    courante = 0; etat[0] = PRET;
    relit();
    for (nl = 0, i = 2; i < g_max; i++) nl += !f1[i];
    for (ops = 1; ops <= n; ops++) {
        f = fic + hasard(NF);
        if (!f->la) sprintf(f->nom, "%s%s", doss[hasard(3)], noms[hasard(8)]);
        for (i = 0; i < NF; i++) if (fic + i != f && fic[i].la && !strcmp(fic[i].nom, f->nom)) f = fic + i;
        k = hasard(100);
        vieux = hasard(4) == 0;
        cache = 0;
        gtemps_ms += hasard(700);
        if (f->la && f->dos) k = 99;
        if (k < 55) {                                              /* crée ou remplace */
            g = hasard(1000);
            t = hasard(12) ? hasard((nl < 40 ? nl + 3 : 40) * cl) : 0;
            if (nl && !hasard(5)) t = nl * cl;                     /* juste ce qui reste */
            if (t > 900000) t = 900000;
            bes = (t + cl - 1) / cl;
            if (vieux && strrchr(f->nom, '/') == f->nom && hasard(2)) {   /* ops 1 et 8 : le noyau n'en sait rien */
                op_mon(1, f->nom + 1);
                if (op_mon(8, 0)) continue;
                cache = 1;
            } else {
                r = n_fichier_op(2, f->nom, 0);
                if (r == -1 || r == -7) { if (r == -7 && nl) rate("creer refuse", nl, 0); verifie_tout(); continue; }     /* pas de dossier ; dossier plein et carte pleine */
                if (r) rate("creer", r, 0);
                relit();                                           /* un dossier agrandi a pris un cluster */
                for (nl = 0, i = 2; i < g_max; i++) nl += !f1[i];
            }
            mode = hasard(2);
            for (pos = r = 0; pos < t && !r; pos += m) {
                m = hasard(3) ? 512 : hasard(3) ? 1 + hasard(700) : 1 + hasard(65535);
                if (m > t - pos) m = t - pos;
                if (mode) for (j = 0; j < m; j++) adr[j] = octet_de(g, pos + j);
                else for (j = 0; j < m; j += 2) adr[j / 2] = octet_de(g, pos + j) << 8 | (j + 1 < m ? octet_de(g, pos + j + 1) : 0);
                r = vieux ? op9(adr, mode, m) : n_ecrire_carte(adr, mode, m);
                sdok = 0;
                if (!hasard(30)) n_place_carte(v);                 /* df au milieu */
            }
            if (r && r != E_FULLC) rate("ecrire", r, 0);
            if ((r != 0) != (bes > nl)) rate(r ? "refus a tort" : "accepte ?", bes, nl);
            if (r || !hasard(12)) { refus += r != 0; if (cache || hasard(2)) n_fichier_op(5, 0, 0); else fa_fin(0); if (M[X_WON]) rate("flux ouvert", 0, 0); }
            else {
                tient++;
                op_mon(10, 0);
                sdok = 0;
                f->la = 1; f->dos = 0; f->taille = t; f->g = g;
                i = hasard(NF);                                    /* puis, tout de suite, un op 5 que le noyau ne voit pas */
                if (!hasard(3) && fic[i].la && !fic[i].dos && strrchr(fic[i].nom, '/') == fic[i].nom) { op_mon(1, fic[i].nom + 1); op_mon(5, 0); fic[i].la = 0; }
            }
        } else if (k < 78) {                                       /* efface */
            if (!f->la) continue;
            if (vieux && strrchr(f->nom, '/') == f->nom) { op_mon(1, f->nom + 1); r = op_mon(5, 0); }
            else r = n_fichier_op(3, f->nom, 0);
            if (r) rate("effacer", r, 0);
            f->la = 0;
        } else if (k < 88) {                                       /* crée un dossier */
            sprintf(f->la ? (char *)adr : f->nom, "%s", hasard(2) ? "/D1" : "/D2");
            if (f->la) continue;
            for (i = 0; i < NF && !(fic[i].la && !strcmp(fic[i].nom, f->nom)); i++) ;
            r = n_creer_dossier(f->nom);
            if (r == -7 && nl) rate("mkdir refuse", nl, 0);
            if (r && r != -4 && r != -7) rate("mkdir", r, 0);
            if (!r) { f->la = f->dos = 1; f->taille = 0; }
        } else if (k < 90) n_place_carte(v), r = 0;
        else if (k < 92) cn_ok = 0;                 /* outil() */
        else if (k < 94) { M[FS_OK] = 0; }                         /* montée de nouveau */
        else if (k < 97 && f->la) {                                /* déplace à la racine */
            sprintf((char *)adr, "/%s", noms[hasard(8)]);
            r = n_renommer(f->nom, (char *)adr);
            if (r && r != -4 && r != -7) rate("renommer", r, 0);
            if (!r) strcpy(f->nom, (char *)adr);
        } else if (k == 99 && f->la && f->dos) {
            r = n_enlever_dossier(f->nom);
            if (r && r != -5) rate("rmdir", r, 0);
            if (!r) f->la = 0;
        }
        sdok = 0;
        verifie_tout();
        if (k == 88) {                                             /* df juste */
            gtemps_ms += 3000;
            while ((r = n_place_carte(v)) > 0) ;
            fa_ko(v + 2, nl >> 16, nl);
            if (v[0] != v[2] || (v[1] & 0xFFFF) != (v[3] & 0xFFFF)) rate("df", v[1], v[3]);
            verifie_tout();
        }
    }
    /* carte pleine et connue : un refus ne lit pas la FAT */
    n_fichier_op(2, "/Z.TXT", 0);
    while (!(r = n_ecrire_carte(adr, 1, 512))) ;
    sd_nlu = 0; nlu_fat = 0;
    r = n_ecrire_carte(adr, 1, 512);
    if (r != E_FULLC || sd_nlu || nlu_fat) rate("un refus connu lit la FAT", sd_nlu, nlu_fat);
    n_fichier_op(5, 0, 0);
    verifie_tout();
    printf("OK : %d operations, %d ecritures qui tiennent, %d refus, %d clusters libres a la fin\n", n, tient, refus, nl);
    return 0;
}
