/* obj.c : lire un .OBJ et l'envoyer dans la carte graphique (rapport 27). Inclus par voir.c.

   Le fichier est lu deux fois. Passe 1 : les sommets vont dans les banques de données, les faces sont seulement vérifiées. Ensuite l'objet
   est centré et mis à la taille 13 000. Passe 2 : chaque face est découpée, éclairée et envoyée ; aucune n'est gardée.
   Tout refus de la passe 1 laisse donc l'objet d'avant en place.

   Le programme rend la main toutes les 30 ms environ : le bureau reste vivant, l'avancement se voit, Échap abandonne.

   Un sommet dans les banques : d'abord 6 mots (105 x 13 = 1 365 par banque), puis 4 mots, dont 3 servent (2 048 par banque). */

enum { SMAX = 16000, TMAX = 30000, NCF = 64, TL = 512, BLOC = 105, NTRI = 512, MORCEAU = 60000, GRIS_CLAIR = 7 };

#include "secteur.c"

char *refus;                                  /* pourquoi le fichier est refusé ; 0 : tout va bien */
unsigned nolig, lrefus;                       /* la ligne en cours, celle du refus (0 : tout le fichier) */
int tl[TL + 1], *pl, car;                     /* un secteur, un octet par mot, -1 au bout ; le caractère en cours */
unsigned lus, blocs, reste, passe;            /* secteurs lus, secteurs pleins du fichier, octets du dernier */
unsigned ns, nt;                              /* sommets, triangles */
unsigned util[SMAX / 16];                     /* un bit par sommet dont une face se sert */
int K[NCF], P[NCF * 3], ncf;                  /* une face : les numéros de ses sommets, leurs places */

void refuse(char *s) { if (!refus) { refus = s; lrefus = nolig; } }

/* ---- le texte ---- */
void avancement(void) {
    char *d;
    unsigned p;
    p = blocs ? muldiv(lus > blocs ? blocs : lus, 50, blocs) : 50;
    d = cat(cat(cat(lig, "Lecture de "), voulu), " : ");
    cat(nombre(d, passe == 2 ? p + 50 : p), " %     \xC9chap : abandonner");
    bandeau();
}
void pause(void) {                            /* de temps en temps, laisser tourner le bureau, et regarder Échap */
    if (ms() - der < 26) return;
    avancement();
    if (tour()) { nolig = 0; refuse("lecture abandonn\xE9""e"); }
}
void remplit(void) {                          /* le morceau suivant, et son premier caractère ; car = -1 à la fin, ou après un refus */
    int *p;
    unsigned *q, v;
    car = tl[0] = -1;
    pl = tl;
    if (refus || lus > blocs || lus == blocs && !reste) return;
    pause();
    if (refus) return;
    if (!secteur()) { nolig = 0; refuse("la carte ne se lit pas"); return; }
    for (p = tl, q = sec; q != sec + 256; ) { v = *q++; *p++ = v >> 8; *p++ = v & 255; }
    tl[lus == blocs ? reste : TL] = -1;
    lus++;
    car = *pl++;
}
void suite(void) { car = *pl++; if (car < 0) remplit(); }
int fin_ligne(void) { return car < 0 || car == 10 || car == '#'; }
int blanc(void) { return car == ' ' || car == 9 || car == 13; }
void blancs(void) { while (blanc()) suite(); }
int fin_mot(void) { return car <= ' ' || car == '#'; }

/* ---- un nombre : mantisse de 23 bits, comme un « float ». d[0], d[1] : m m m m m m m m m m m m m m m m, m m m m m m m s e e e e e e e e ;
   valeur = 0,m x 2^(e - 128) ; zéro : d[0] = 0 ---- */
unsigned mh, ml;                              /* la mantisse, 32 bits, le premier vaut 1 */
int ex;
const unsigned dix[27] = {                    /* 10, puis 10^-1 à 10^-8 */
    40960, 0, 4,  52428, 52429, -3,  41943, 2621, -6,  33554, 28312, -9,  53687, 5977, -13,  42949, 44103, -16,
    34359, 48390, -19,  54975, 38102, -23,  43980, 30482, -26
};
const unsigned p10[5] = { 1, 10, 100, 1000, 10000 };
void fois(unsigned *q) {                      /* mantisse x mantisse, à 3 unités près sur 2^32 */
    unsigned h, l, t;
    h = mulhu(mh, q[0]);
    l = mh * q[0];
    t = mulhu(mh, q[1]); l += t; if (l < t) h++;
    t = mulhu(ml, q[0]); l += t; if (l < t) h++;
    ex += q[2];
    if (h < 0x8000) { h = h << 1 | l >> 15; l <<= 1; ex--; }
    mh = h; ml = l;
}
void lit_nombre(unsigned *d) {                /* -12.5   .5   1.5e-3 : huit chiffres utiles, les suivants ne changent rien de visible */
    unsigned a, b;
    int neg, moins, n, e, pt, vu, x;
    d[0] = d[1] = 0;
    blancs();
    neg = car == '-';
    if (neg || car == '+') suite();
    a = b = n = e = pt = vu = 0;
    for (;; suite()) {
        if (car >= '0' && car <= '9') {
            vu = 1;
            if (n < 8) {
                if (n < 4) a = a * 10 + car - '0'; else b = b * 10 + car - '0';
                if (a) n++;
                if (pt) e--;
            } else if (!pt) e++;
        } else if (car == '.' && !pt) pt = 1;
        else break;
    }
    if (vu && (car == 'e' || car == 'E')) {
        suite();
        moins = car == '-';
        if (moins || car == '+') suite();
        for (vu = x = 0; car >= '0' && car <= '9'; suite()) { vu = 1; if (x < 1000) x = x * 10 + car - '0'; }
        e += moins ? -x : x;
    }
    if (!vu || !fin_mot()) { refuse("nombre attendu"); return; }
    if (!a || e < -60) return;
    if (e > 40) { refuse("nombre trop grand"); return; }
    n = p10[n > 4 ? n - 4 : 0];
    mh = mulhu(a, n);
    ml = a * n + b;
    if (ml < b) mh++;
    ex = 32;
    if (!mh) { mh = ml; ml = 0; ex = 16; }
    for (; mh < 0x8000; ex--) { mh = mh << 1 | ml >> 15; ml <<= 1; }
    for (; e <= -8; e += 8) fois(dix + 24);
    if (e < 0) fois(dix - e * 3);
    for (; e > 0; e--) fois(dix);
    if (ex > 126) { refuse("nombre trop grand"); return; }
    if (ex < -126) return;
    d[0] = mh;
    d[1] = ml & 0xFE00 | neg << 8 | ex + 128;
}
int numero(void) {                            /* un coin : a, a/t, a//n, a/t/n ; négatif : compté depuis le dernier sommet. Rend son rang */
    unsigned n;
    int neg;
    neg = car == '-';
    if (neg) suite();
    if (car < '0' || car > '9') { refuse("nombre attendu"); return 0; }
    for (n = 0; car >= '0' && car <= '9'; suite()) n = n < 3000 ? n * 10 + car - '0' : 30000;
    if (car == '/') while (!fin_mot()) suite();
    if (!fin_mot()) { refuse("nombre attendu"); return 0; }
    if (!n || n > ns) { refuse("sommet inconnu"); return 0; }
    return neg ? ns - n : n - 1;
}
char mot[8];                                  /* un mot, en minuscules, coupé à 7 lettres */
void lit_mot(int fin) {                       /* fin : un caractère qui l'arrête aussi */
    int i;
    blancs();
    for (i = 0; !fin_mot() && car != fin; suite()) if (i < 7) mot[i++] = car >= 'A' && car <= 'Z' ? car + 32 : car;
    mot[i] = 0;
}
const char couleurs[7][8] = { "vert", "gris", "rouge", "bleu", "jaune", "orange", "peau" };
const int teintes[24] = {                     /* celles du modeleur, face en pleine lumière ; la dernière : matériau inconnu */
    154, 225, 164,  215, 215, 219,  235, 118, 118,  123, 174, 245,  245, 235, 113,  245, 174, 82,  234, 199, 186,  200, 200, 200
};
int couleur(void) {                           /* « rouge », ou « rouge.001 » comme Blender nomme une copie */
    int i;
    lit_mot('.');
    while (!fin_mot()) suite();
    blancs();
    if (fin_ligne()) for (i = 0; i < 7; i++) if (!strcmp(mot, couleurs[i])) return i;
    return GRIS_CLAIR;
}
void lit_face(void) {                         /* K, ncf */
    for (ncf = 0; ; ncf++) {
        blancs();
        if (fin_ligne() || refus) break;
        if (ncf == NCF) { ncf = 0; break; }
        K[ncf] = numero();
    }
    if (ncf < 3) refuse("une face a de 3 \xE0 64 coins");
}

/* ---- l'objet à la taille de la fenêtre ---- */
void range(int j) { ecrire_banque(banque(j / 13), j % 13 * (BLOC * 6), tampon, BLOC * 6); }
void reprend(int j) { pause(); lire_banque(banque(j / 13), j % 13 * (BLOC * 6), tampon, BLOC * 6); }
int sert(unsigned i) { return util[i >> 4] >> (i & 15) & 1; }

int bash[3], hauth[3];
unsigned basl[3], hautl[3];
void fixe(void) {                             /* flottants -> entiers de 32 bits au même exposant ; la boîte */
    unsigned i, j, h, l, *p;
    int k, e, n, a, neg;
    e = 0;
    for (i = j = 0; i < ns; j++) {
        reprend(j);
        for (p = (unsigned *)tampon, n = 0; n < BLOC && i < ns; n++, i++, p += 6)
            if (sert(i)) for (a = 0; a < 6; a += 2) if (p[a] && (k = p[a + 1] & 255) > e) e = k;
    }
    for (a = 0; a < 3; a++) { bash[a] = 0x7FFF; hauth[a] = 0x8000; basl[a] = hautl[a] = 0; }
    for (i = j = 0; i < ns; j++) {
        reprend(j);
        for (p = (unsigned *)tampon, n = 0; n < BLOC && i < ns; n++, i++, p += 6) {
            if (!sert(i)) continue;
            for (a = 0; a < 3; a++) {
                h = p[a * 2]; l = p[a * 2 + 1];
                k = e - (l & 255) + 2;        /* deux bits de marge : une différence tient encore */
                if (!h || k > 31) h = l = 0;
                else {
                    neg = l & 0x100;
                    l &= 0xFE00;
                    if (k >= 16) { l = h; h = 0; k -= 16; }
                    for (; k; k--) { l = l >> 1 | h << 15; h >>= 1; }
                    if (neg) { l = -l; h = l ? ~h : -h; }
                }
                p[a * 2] = h; p[a * 2 + 1] = l;
                if ((int)h < bash[a] || h == bash[a] && l < basl[a]) { bash[a] = h; basl[a] = l; }
                if ((int)h > hauth[a] || h == hauth[a] && l > hautl[a]) { hauth[a] = h; hautl[a] = l; }
            }
        }
        range(j);
    }
}
int centre(void) {                            /* le milieu de la boîte à zéro, le point le plus loin à 13 000 ; puis 4 mots par sommet.
                                                 Rend 0 si l'objet n'a pas de taille */
    unsigned i, j, h, l, ph, pw, g, gl, *p, *q;
    int a, k, n, v, r, dec;
    g = gl = 0;
    for (a = 0; a < 3; a++) {                 /* g : le plus grand côté ; bas : le milieu */
        h = hauth[a] - bash[a] - (hautl[a] < basl[a]);
        l = hautl[a] - basl[a];
        if (h > g || h == g && l > gl) { g = h; gl = l; }
        l = h << 15 | l >> 1;
        h >>= 1;
        basl[a] += l;
        bash[a] += h + (basl[a] < l);
    }
    if (!g && gl < 16) return 0;
    for (dec = 0; g < 0x4000; dec++) { g = g << 1 | gl >> 15; gl <<= 1; }
    ph = pw = 0;
    for (i = j = 0; i < ns; j++) {
        reprend(j);
        for (p = (unsigned *)tampon, n = 0; n < BLOC && i < ns; n++, i++, p += 6) {
            if (!sert(i)) { p[0] = p[1] = p[2] = 0; continue; }
            acl = ach = 0;
            for (a = 0; a < 3; a++) {
                h = p[a * 2] - bash[a] - (p[a * 2 + 1] < basl[a]);
                l = p[a * 2 + 1] - basl[a];
                for (k = dec; k; k--) { h = h << 1 | l >> 15; l <<= 1; }
                p[a] = v = h + (l >> 15);
                ajoute(v, v);
            }
            if ((unsigned)ach > ph || ach == ph && acl > pw) { ph = ach; pw = acl; }
        }
        range(j);
    }
    ach = ph; acl = pw;
    r = racine();
    r = muldiv(13000, 16384, r);              /* entre 7 500 et 26 000 */
    q = (unsigned *)som;
    k = 0;
    for (i = j = 0; i < ns; j++) {
        reprend(j);
        for (p = (unsigned *)tampon, n = 0; n < BLOC && i < ns; n++, i++, p += 6) {
            for (a = 0; a < 3; a++) {
                acl = 8192; ach = 0;
                ajoute(p[a], r);
                v = ach << 2 | acl >> 14;
                *q++ = a == 2 ? -v : v;       /* la carte compte z vers le fond */
            }
            q++;
            if ((i & 255) == 255) { ecrire_banque(banque(i >> 11), (i & 0x700) << 2, som, 1024); q = (unsigned *)som; }
        }
    }
    ecrire_banque(banque(i >> 11), (i & 0x700) << 2, som, (i & 255) << 2);
    return 1;
}

/* ---- les paquets : 256 sommets au plus, puis leurs triangles ---- */
int nsom, ntri, iq;                           /* dans le paquet ; le morceau en cours (un CALL) */
int numS[256], premier[256], suivant[256];    /* le sommet de chaque place ; les places d'un même reste modulo 256, chaînées, + 1 ; 0 : fin */
char pris[256];                               /* la place a déjà sa couleur */
unsigned nmh, nml;                            /* mots envoyés */

void vide(void) {
    int n, i;
    n = nsom * 5 + ntri * 2;
    nml += n;
    if (nml < (unsigned)n) nmh++;
    if (nmh > 4 || nmh == 4 && nml > 43856) { nolig = 0; refuse("trop gros pour la carte graphique"); return; }
    if (tete[iq] + n > MORCEAU) iq++;
    tete[iq] += n;
    envoie(som, nsom * 5);
    envoie(tampon, ntri * 2);
    nsom = ntri = 0;
    for (i = 0; i < 256; i++) premier[i] = 0;
}
int ajoute_som(int i) {                       /* le coin i de la face prend une place */
    int *p, *q, v;
    v = K[i];
    p = som + nsom * 5;
    q = P + i * 3;
    p[0] = 0x1300 | nsom; p[1] = q[0]; p[2] = q[1]; p[3] = q[2]; p[4] = 0;
    numS[nsom] = v;
    pris[nsom] = 0;
    suivant[nsom] = premier[v & 255];
    premier[v & 255] = nsom + 1;
    return nsom++;
}
int *teinte;
int eclaire(int a, int b, int c) {            /* la couleur du triangle : teinte x (0,35 + 0,65 |n . lumière|) ; -1 s'il est plat */
    int u[3], v[3], h[3], i, j, k, r;
    unsigned l[3], t;
    for (i = 0; i < 3; i++) { r = P[a + i]; u[i] = P[b + i] - r; v[i] = P[c + i] - r; }
    for (i = 0; i < 3; i++) {
        j = i == 2 ? 0 : i + 1;
        k = i ? i - 1 : 2;
        acl = ach = 0;
        ajoute(u[j], v[k]);
        ajoute(-u[k], v[j]);
        l[i] = acl; h[i] = ach;
    }
    if (!(h[0] | l[0] | h[1] | l[1] | h[2] | l[2])) return -1;
    while (abs(h[0]) < 0x2000 && abs(h[1]) < 0x2000 && abs(h[2]) < 0x2000)
        for (i = 0; i < 3; i++) { h[i] = h[i] << 1 | l[i] >> 15; l[i] <<= 1; }
    acl = ach = 0;
    ajoute(h[0], h[0]); ajoute(h[1], h[1]); ajoute(h[2], h[2]);
    r = racine();
    acl = ach = 0;
    ajoute(h[0], 5734); ajoute(h[1], 8192); ajoute(h[2], -12943);             /* (0,35 0,5 0,79) ; z retourné */
    if (ach < 0) { acl = -acl; ach = acl ? ~ach : -ach; }
    t = 5734 + mulhu(divise(r), 42598);       /* 16 384 = pleine lumière */
    i = mulhu(teinte[0] << 8, t) + 32 >> 6;
    j = mulhu(teinte[1] << 8, t) + 32 >> 6;
    k = mulhu(teinte[2] << 8, t) + 32 >> 6;
    return i >> 3 << 11 | j >> 2 << 5 | k >> 3;
}
void triangle(int *c) {                       /* trois coins de la face. La carte prend la couleur du premier sommet : le choisir bien */
    int i, k, v, r, m, coul, cout[3], ici[3], la[3];
    nt++;
    coul = eclaire(c[0] * 3, c[1] * 3, c[2] * 3);
    if (coul == -1) return;
    if (nsom > 253 || ntri == NTRI) { vide(); if (refus) return; }
    r = 0; m = 9;
    for (i = 0; i < 3; i++) {
        v = K[c[i]];
        cout[i] = 2;                          /* 0 : une place a déjà cette couleur ; 1 : une place sans couleur ; 2 : nouvelle place ; 3 : en double */
        ici[i] = -1;
        for (k = premier[v & 255]; k; k = suivant[k - 1]) {
            if (numS[k - 1] != v) continue;
            ici[i] = k - 1;
            if (pris[k - 1] && som[k * 5 - 1] == coul) { cout[i] = 0; la[i] = k - 1; break; }
            if (!pris[k - 1]) { cout[i] = 1; la[i] = k - 1; }
            else if (cout[i] == 2) cout[i] = 3;
        }
        if (cout[i] < m) { m = cout[i]; r = i; }
    }
    k = m < 2 ? la[r] : ajoute_som(c[r]);
    pris[k] = 1;
    som[k * 5 + 4] = coul;
    v = ntri++ * 2;
    tampon[v] = 0x1400 | k;
    r = r == 2 ? 0 : r + 1;
    tampon[v + 1] = (ici[r] < 0 ? ajoute_som(c[r]) : ici[r]) << 8;
    r = r == 2 ? 0 : r + 1;
    tampon[v + 1] |= ici[r] < 0 ? ajoute_som(c[r]) : ici[r];
}

/* ---- une face : par les oreilles, comme v3d.py ---- */
int axu, axv;
int cote(int a, int b, int c) {               /* le coin c est à gauche de a -> b : 1 ; à droite : -1 ; aligné : 0 */
    int *p, *q, *r;
    p = P + a * 3; q = P + b * 3; r = P + c * 3;
    acl = ach = 0;
    ajoute(q[axu] - p[axu], r[axv] - p[axv]);
    ajoute(p[axv] - q[axv], r[axu] - p[axu]);
    return ach < 0 ? -1 : ach || acl ? 1 : 0;
}
void plan(void) {                             /* les deux axes gardés pour voir la face à plat, dans le sens direct */
    int i, j, a, b, m, s, h, *p;
    unsigned l, bas;
    m = -1;
    for (i = 0; i < 3; i++) {
        a = i == 2 ? 0 : i + 1;
        b = i ? i - 1 : 2;
        acl = ach = 0;
        for (j = 2, p = P + 3; j < ncf; j++, p += 3) {
            ajoute(p[a] - P[a], p[b + 3] - P[b]);
            ajoute(P[b] - p[b], p[a + 3] - P[a]);
        }
        h = ach;
        s = h < 0;
        if (s) h = ~h;
        l = s ? ~acl : acl;
        if (m < 0 || h > m || h == m && l > bas) { m = h; bas = l; axu = s ? b : a; axv = s ? a : b; }
    }
}
int oreille(int *r, int n, int i) {           /* le coin r[i] peut-il être coupé ? */
    int a, b, d, j, s;
    a = r[i ? i - 1 : n - 1]; b = r[i]; d = r[i + 1 < n ? i + 1 : 0];
    if (cote(a, b, d) <= 0) return 0;
    for (j = 0; j < n; j++) {
        s = r[j];
        if (s != a && s != b && s != d && cote(a, b, s) >= 0 && cote(b, d, s) >= 0 && cote(d, a, s) >= 0) return 0;
    }
    return 1;
}
void peint_face(void) {
    int r[NCF], t[3], i, j, k, n, v;
    for (i = 0; i < ncf; i++) {               /* les places : déjà dans le paquet, sinon dans les banques */
        v = K[i];
        for (k = premier[v & 255]; k && numS[k - 1] != v; k = suivant[k - 1]) ;
        if (k) { k = k * 5 - 4; j = i * 3; P[j] = som[k]; P[j + 1] = som[k + 1]; P[j + 2] = som[k + 2]; }
        else lire_banque(banque(v >> 11), (v & 2047) << 2, P + i * 3, 3);
        r[i] = i;
    }
    n = ncf;
    if (n > 3) plan();
    while (n > 3) {
        for (i = 0; i < n && !oreille(r, n, i); i++) ;
        if (i == n) i = 0;                    /* face qui se coupe, ou coins alignés : on avance quand même */
        t[0] = r[i ? i - 1 : n - 1]; t[1] = r[i]; t[2] = r[i + 1 < n ? i + 1 : 0];
        triangle(t);
        n--;
        for (j = i; j < n; j++) r[j] = r[j + 1];
    }
    triangle(r);
}

/* ---- le fichier ---- */
void lecture(int p) {                         /* une passe */
    int i, c, bloc;
    unsigned v;
    passe = p;
    lus = ns = nt = nolig = bloc = cls = fok = 0;
    if (fichier_op(1, voulu, 0)) { refuse("ne s'ouvre pas"); return; }
    cll = FS_CL[0]; clh = FS_CL[1];
    c = GRIS_CLAIR;
    remplit();
    for (nolig = 1; car >= 0 && !refus; ) {
        lit_mot(0);
        if (mot[0] == 'v' && !mot[1]) {
            if (ns == SMAX) refuse("plus de 16 000 sommets");
            else if (p == 1) {
                i = ns % BLOC * 6;
                lit_nombre((unsigned *)tampon + i); lit_nombre((unsigned *)tampon + i + 2); lit_nombre((unsigned *)tampon + i + 4);
                if (i == BLOC * 6 - 6) range(bloc++);
            }
            ns++;
        } else if (mot[0] == 'f' && !mot[1]) {
            lit_face();
            if (refus) break;
            if (p == 1) {
                nt += ncf - 2;
                if (nt > TMAX) refuse("plus de 30 000 triangles");
                for (i = 0; i < ncf; i++) { v = K[i]; util[v >> 4] |= 1 << (v & 15); }
            } else { teinte = teintes + c * 3; peint_face(); }
        } else if (!strcmp(mot, "usemtl")) c = couleur();
        while (car != 10 && car >= 0) {       /* le reste de la ligne : vite */
            while ((car = *pl++) != 10 && car >= 0) ;
            if (car < 0) remplit();
        }
        if (car == 10) { if (nolig && nolig < 65535) nolig++; else nolig = 0; suite(); }
    }
    if (p == 1 && !refus && ns % BLOC) range(bloc);
}
char *charge_obj(int *t) {                    /* voulu -> la carte ; t : la taille du fichier. Rend 0, ou le refus */
    int i;
    char *d;
    refus = 0;
    blocs = t[0] << 7 | (unsigned)t[1] >> 9;
    reste = t[1] & 511;
    for (i = 0; i < SMAX / 16; i++) util[i] = 0;
    lecture(1);
    nolig = 0;
    if (!refus && !nt) refuse("aucune face");
    if (!refus) { fixe(); if (!centre()) refuse("objet sans taille"); }
    if (!refus) {
        objet = 0;
        while (GFX_STAT & 2) ;                /* la carte lit peut-être encore l'ancienne liste */
        ah = lh; al = ll;
        for (i = 0; i < ENTETE; i++) tete[i] = 0;
        tete[5] = 3;
        iq = 6;
        nmh = nml = nsom = ntri = 0;
        for (i = 0; i < 256; i++) premier[i] = 0;
        lecture(2);
        if (!refus) vide();
        tete[4] = nt;
    }
    if (!refus) { objet = 1; return 0; }
    d = raison;
    if (lrefus) d = cat(nombre(cat(d, "ligne "), lrefus), " : ");
    cat(d, refus);
    return raison;
}
