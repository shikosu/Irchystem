#!/usr/bin/env python3
"""modeles8t.py : les modèles Python des bancs du Terminal (S82 à S86 : contrat 08 §3, §4, §8), refaits d'après le CONTRAT seul et les OCTETS du fichier :
wc, head, tail, grep, hexdump, ls, ps, mem, uptime, version, carte, aide, df. Aucun n'est lu dans apps/terminal.c ni dans apps/term/ : un banc qui recopie le code
ne prouve rien. Chaque fonction cite le paragraphe du contrat qu'elle applique. Les « sorties » sont des octets (ce que la commande écrit avec ecrit(), §4.6), les
« lignes d'écran » sont des chaînes sans espace à droite (l'OCR du Terminal ne voit pas les espaces de fin).
Les essais des modèles eux-mêmes : test_modeles8t.py."""
import re

COLONNES = 73                       # §3.1 : une ligne de l'écran du Terminal


# ---------------------------------------------------------------- lignes d'un fichier
def lignes_fichier(data):
    """Les lignes d'un fichier, sans leur LF. « Une dernière ligne sans LF compte comme une ligne » (§4.1, head/tail) ; fichier vide : aucune ligne."""
    L = data.split(b'\n')
    if L and L[-1] == b'':
        L.pop()
    return L


def en_sortie(lignes):
    """Ce qu'une commande de lignes écrit : chaque ligne suivie d'un LF."""
    return b''.join(l + b'\n' for l in lignes)


def ecran(sortie, largeur=COLONNES):
    """Les lignes de l'écran que montre la sortie `sortie` (octets Latin-1) : « \\n » passe à la ligne, « \\r » est ignoré, la tabulation vaut une espace (§3.6) ;
    une ligne de plus de `largeur` colonnes continue sur la suivante ; espaces de fin ôtés (l'OCR ne les voit pas). La dernière ligne vide (après le dernier LF) n'en est pas une."""
    if not sortie:
        return []                                         # rien n'est écrit : l'écran ne change pas
    t = sortie.decode('latin-1').replace('\r', '').replace('\t', ' ')
    out = []
    for l in t.split('\n'):
        out += [l[i:i + largeur].rstrip() for i in range(0, max(len(l), 1), largeur)]
    if t.endswith('\n'):
        out.pop()
    return out


# ---------------------------------------------------------------- ls (§4.1)
def ls_court(entrees):
    """`ls` sans -l : deux entrées par ligne, nom sur 12 colonnes à gauche, taille sur 6 colonnes à droite, 3 espaces entre les deux couples ; taille plafonnée à 65535 ;
    un dossier : son nom suivi de « / » et « <DOS> » à la place de la taille. entrees : [(nom, est_dossier, taille)]. Rend les lignes de l'écran."""
    cases = [('%-12s%6s' % (n + '/', '<DOS>')) if d else '%-12s%6d' % (n, min(t, 65535)) for n, d, t in entrees]
    return ['   '.join(cases[i:i + 2]).rstrip() for i in range(0, len(cases), 2)]


def ls_long(entrees, barre=False, droite=True):
    """`ls -l` : une entrée par ligne, nom sur 12 colonnes, une espace, taille exacte sur 10 colonnes à droite, ou « <dossier> » sur 10 colonnes.
    Le contrat ne dit pas si le nom d'un dossier garde sa « / » (barre) ni si « <dossier> » est collé à droite ou à gauche : les deux variantes sont permises."""
    out = []
    for n, d, t in entrees:
        if d:
            out.append(('%-12s %s' % (n + ('/' if barre else ''), ('%10s' if droite else '%-10s') % '<dossier>')).rstrip())
        else:
            out.append('%-12s %10d' % (n, t))
    return out


# ---------------------------------------------------------------- wc (§4.1)
def compte_mots(data):
    """Les mots : suites de caractères sans espace, tabulation, CR ni LF (et seulement ceux-là)."""
    return len(re.findall(rb'[^ \t\r\n]+', data))


def wc_ligne(nom, data):
    """`%7u %7u %7u NOM` : lignes (nombre de LF), mots, octets (la taille du fichier). Plus de 7 chiffres : la colonne s'élargit (le format C le fait seul)."""
    return '%7u %7u %7u %s' % (data.count(b'\n'), compte_mots(data), len(data), nom)


def wc_sortie(fichiers):
    """fichiers : [(nom, octets)]. Plus d'un fichier : une ligne « total » à la fin (mêmes colonnes ; le contrat ne montre pas le format de la ligne : lecture stricte)."""
    out = [wc_ligne(n, d) for n, d in fichiers]
    if len(fichiers) > 1:
        out.append('%7u %7u %7u total' % (sum(d.count(b'\n') for n, d in fichiers), sum(compte_mots(d) for n, d in fichiers), sum(len(d) for n, d in fichiers)))
    return out


# ---------------------------------------------------------------- head et tail (§4.1)
def head_modele(data, n=10):
    return en_sortie(lignes_fichier(data)[:n])


def tail_modele(data, n=10):
    L = lignes_fichier(data)
    return en_sortie(L[len(L) - n:] if 0 < n < len(L) else (L if n >= len(L) else []))


# ---------------------------------------------------------------- grep (§4.1)
def _plie(b):
    """Majuscules et minuscules confondues : lettres ASCII et lettres Latin-1 (0xC0-0xDE sauf 0xD7 -> +0x20)."""
    return bytes((c + 32) if (65 <= c <= 90 or (0xC0 <= c <= 0xDE and c != 0xD7)) else c for c in b)


def grep_modele(fichiers, motif, i=False, n=False, v=False, c=False):
    """grep MOTIF FICHIER... : chaîne fixe ; une ligne est comparée et écrite sur ses 200 premiers caractères ; -i, -n (N:ligne), -v, -c (N, ou NOM:N) ;
    plus d'un fichier : NOM: devant. fichiers : [(nom, octets)] ; motif : octets. Rend (octets de sortie, code 0 ou 1)."""
    out, choisies = b'', 0
    for nom, data in fichiers:
        pre = (nom + ':').encode('latin-1') if len(fichiers) > 1 else b''
        k = 0
        for num, l in enumerate(lignes_fichier(data), 1):
            l = l[:200]
            a, m = (_plie(l), _plie(motif)) if i else (l, motif)
            if (m in a) != v:
                k += 1
                if not c:
                    out += pre + ((b'%d:' % num) if n else b'') + l + b'\n'
        choisies += k
        if c:
            out += pre + (b'%d' % k) + b'\n'
    return out, (0 if choisies else 1)


# ---------------------------------------------------------------- hexdump (§4.1)
def hexdump_modele(data, n=None):
    """16 octets par ligne : position sur 6 chiffres hexadécimaux (majuscules), 2 espaces, 16 octets séparés par une espace, 2 espaces, les caractères (32 à 126 tels quels,
    les autres en « . »). La dernière ligne garde l'alignement. -n N : les N premiers octets. Rend les octets de la sortie."""
    if n is not None:
        data = data[:n]
    out = ''
    for p in range(0, len(data), 16):
        b = data[p:p + 16]
        out += '%06X  %-47s  %s\n' % (p, ' '.join('%02X' % x for x in b), ''.join(chr(x) if 32 <= x <= 126 else '.' for x in b))
    return out.encode('latin-1')


# ---------------------------------------------------------------- les commandes de système (§4.2)
ENTETE_PS = '  N  NOM          FEN  MOTS  TEMPS  PARENT'


def ligne_ps(p, nom, fen, mots, secondes, parent, terminal=False):
    """`ps` : colonne 0 « * » pour le Terminal qui écrit, sinon une espace ; puis « %2u  %-12s %3u %5u %3u:%02u » ; «
    %u » si le programme a un parent (info_place t[3] >= 0)."""
    s = '%s%2u  %-12s %3u %5u %3u:%02u' % ('*' if terminal else ' ', p, nom, fen, mots, secondes // 60, secondes % 60)
    return (s + '  %u' % parent if parent >= 0 else s).rstrip()


def analyse_ps(lignes):
    """Les lignes de `ps` (sans l'en-tête) -> [(terminal, p, nom, fen, mots, minutes, secondes, parent ou -1)] ; None si une ligne n'a pas la forme du §4.2."""
    out = []
    for l in lignes:
        m = re.match(r'^([* ])\s?(\d+)  (\S+)\s+(\d+)\s+(\d+)\s+(\d+):(\d\d)(?:  (\d+))?$', l)
        if not m:
            return None
        out.append((m.group(1) == '*', int(m.group(2)), m.group(3), int(m.group(4)), int(m.group(5)), int(m.group(6)), int(m.group(7)), int(m.group(8)) if m.group(8) else -1))
    return out


def mem_modele(t):
    """`mem` d'après memoire_libre t[0..4] : programmes = 16 − t[0], fenêtres = 20 − t[1], carte graphique t[2] × 64 mots libres et t[3] × 64, pile t[4]."""
    return ['%-16s %d sur 16' % ('programmes', 16 - t[0]),
            '%-16s %d sur 20' % ('fenêtres', 20 - t[1]),
            '%-16s %d mots libres, plus grand morceau %d' % ('carte graphique', t[2] * 64, t[3] * 64),
            '%-16s %d mots jamais touchés' % ('pile du noyau', t[4])]


def analyse_mem(lignes):
    """Les 4 lignes de `mem` -> (programmes, fenêtres, libres, plus grand, pile) ou None."""
    if len(lignes) != 4:
        return None
    r = [re.match(p, l) for p, l in zip((r'^programmes {7}(\d+) sur 16$', r'^fenêtres {9}(\d+) sur 20$', r'^carte graphique {2}(\d+) mots libres, plus grand morceau (\d+)$',
                                       r'^pile du noyau {4}(\d+) mots jamais touchés$'), lignes)]
    if not all(r):
        return None
    return (int(r[0].group(1)), int(r[1].group(1)), int(r[2].group(1)), int(r[2].group(2)), int(r[3].group(1)))


def analyse_uptime(ligne):
    """`uptime` : « 14:03:22  en marche depuis 0 j 02:05:12, 5 programmes » -> (heure en s, jours, depart en s, nombre de programmes) ou None."""
    m = re.match(r'^(\d\d):(\d\d):(\d\d)  en marche depuis (\d+) j (\d\d):(\d\d):(\d\d), (\d+) programmes?$', ligne)
    if not m:
        return None
    g = [int(x) for x in m.groups()]
    return g[0] * 3600 + g[1] * 60 + g[2], g[3], g[4] * 3600 + g[5] * 60 + g[6], g[7]


def version_modele(version):
    """`version` : « Irchystem 0.8, noyau 0802, Terminal 0.8 » (le noyau : version() en 4 chiffres hexadécimaux, en minuscules : %04x de libc.c)."""
    return 'Irchystem 0.8, noyau %04x, Terminal 0.8' % version


CARTES = {0: 'étape 9', 1: 'étape 10 avec LINE_V', 2: 'v2', 3: 'v2 avec LINE_V'}


def carte_modele(c):
    """`carte` : « carte graphique : v2 avec LINE_V (carte() = 3) » ; autre valeur : « inconnue »."""
    return 'carte graphique : %s (carte() = %d)' % (CARTES.get(c, 'inconnue'), c)


LISTE_AIDE = ['fichiers   : ls cat rm cp mv wc head tail grep hexdump df',
              'dossiers   : cd pwd mkdir rmdir',
              'programmes : ps kill mem uptime version carte bureau heure eteindre',
              '             cc as edit ccd debug ; NOM [ARG...] [&] lance NOM.IRX',
              'médias     : gif play ; run PROG.IMX [ARG...]',
              'shell      : echo set unset sh exit efface aide ; NOM=valeur ; > >>',
              'scripts    : if while for break continue test [ ] true false let read',       # rapport 31 §7
              'enchaîner  : ; && || | (aide enchainer, aide tubes) ; more',
              'noms       : * et ? (aide jokers) ; Tab, Page haut (aide touches)',
              "aide CMD   : la syntaxe d'une commande"]


def aide_section(texte, cmd):
    """`aide CMD` : les lignes qui suivent « @CMD » jusqu'au prochain « @ » (§4.5) ; None : pas de section."""
    L = texte.split('\n')
    if L and L[-1] == '':
        L.pop()
    out, dedans = [], False
    for l in L:
        if l.startswith('@'):
            if dedans:
                break
            dedans = l[1:].strip() == cmd
            continue
        if dedans:
            out.append(l.rstrip('\r'))
    return out if dedans or out else None


def df_modele(libres_clusters, spc, ko_total):
    """`df` : « carte SD : LIBRE Ko libres sur TOTAL Ko » (LIBRE = les clusters libres de la FAT × secteurs par cluster / 2, TOTAL = la zone de données en Ko)."""
    return 'carte SD : %d Ko libres sur %d Ko' % (libres_clusters * spc // 2, ko_total)


def chaine_repetee(n, graine='abcdefghij'):
    """Une chaîne de n caractères reproductible (lettres) : pour les variables de 40 caractères et les lignes développées."""
    return (graine * (n // len(graine) + 1))[:n]
