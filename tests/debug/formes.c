/* formes.c : chaque forme d'instruction du C, pour l'essai « formes » d'essai_debug.py : la suite des lignes d'un pas à pas. */
int t[4], r;
int un(int x) {
    return x + 1;
}
int abandon(int x) {
    if (x) return 1;
    return 2;
}
int boucles(int n) {
    int i, s;
    s = 0;
    for (i = 0; i < 2; i++)
        s += i;
    while (n)
        n--;
    do {
        s++;
    } while (s < 3);
    for (;;) {
        if (s == 5) break;
        s++;
        if (s == 4) continue;
        s = 5;
    }
    return s;
}
int choix(int n) {
    int v;
    switch (n) {
    case 1:
        v = 10;
        break;
    case 2:
        v = 20;
    default:
        v = 30;
    }
    if (n == 1)
        v = 1;
    else if (n == 2)
        v = 2;
    else {
        v = 3;
    }
    v = n > 1 ? un(n) : 0;
    { int w = v; t[1] = w; }
    ;
    return v;
}
void vide(void) {
    r++;
}
int main(void) {
    int a = 1,
        b = 2;
    r = boucles(2);
    r = choix(1) +
        choix(2);
    vide();
    if (abandon(a) && b || r) t[0] = un(un(a));
    return 0;
}
