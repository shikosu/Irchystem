#!/usr/bin/env python3
"""scenarios10.py : les bancs S95 (Page haut), S96 (Tab), S97 (jokers : ls, cat, cp, mv, wc, grep) S98 (rm, cp et mv qui demandent) et S99 (flèches gauche et droite ; S99b : un programme écrit pendant la saisie ; S99c : Tab et la marge ; S99d : Suppr, Début, Fin, Retour arrière tenu) du rapport 10 (rapports/10_terminal_confortable.md).

    python3 scenarios10.py [--noyau IRCHYS.IMX] [--apps DIR] [S95 | S98a ...]

L'écran est lu par reconnaissance des caractères et comparé, ligne pour ligne, à ce qui doit y être ; les fichiers sont relus sur la carte par mtools."""
import argparse
import os
import sys
import traceback

import numpy as np

import scenarios8t as T
import scenarios8 as S8
import modeles6 as MO
import banc as BA

TAB, PGHAUT, PGBAS = 0x2B, 0x4B, 0x4E
INV = T.INVITE


class E10(T.EssaiT):
    def t(self, hid, images=6):
        self.banc.touche(hid)
        self.banc.images(images)

    def ecran(self):
        return self.lt()[0]

    def px(self):
        return np.asarray(self.banc.ecran()).copy()

    def ligne(self):
        """la ligne où est le curseur, sans l'invite, avec ses espaces de fin (d'après la colonne du curseur)"""
        l, c, a = self.lt()
        if not c:
            return None
        s = l[c[0]].ljust(c[1])[:c[1]]
        return s[len(INV) + 1:] if s.startswith(INV + ' ') else s

    def saisie(self):
        """(la ligne du curseur, sa colonne) ; sur un caractère, le curseur est ce caractère en blanc sur noir"""
        l, c, a = self.lt()
        if c:
            return l[c[0]], c[1]
        z = BA.vers565(self.banc.ecran())[self.y0:self.y0 + 340, self.x0:self.x0 + 600]
        if len(a) != 1:
            return 'anomalies : %s' % a, None
        r, k = a[0]
        cell = z[2 + 16 * r:18 + 16 * r, 15 + 8 * k:23 + 8 * k] == 0xFFFF
        g = np.flatnonzero((MO._G == cell).reshape(256, -1).all(1))
        ch = ' ' if not cell.any() else chr(int(g[0])) if len(g) else '?'
        s = l[r].ljust(k + 1)
        return (s[:k] + ch + s[k + 1:]).rstrip(), k

    def autour(self):
        """la zone du Terminal, la ligne du curseur masquée"""
        _, c, a = self.lt()
        r = c[0] if c else a[0][0]             # curseur sur un caractère : l'OCR le voit en « anomalie »
        z = self.px()[self.y0:self.y0 + 340, self.x0:self.x0 + 600]
        z[2 + 16 * r:18 + 16 * r] = 0
        return z

    def tab(self, texte):
        """tape texte puis Tab ; rend la ligne ; la ligne est ensuite effacée par Retour arrière"""
        self.taper_t(texte)
        self.t(TAB, 40)
        r = self.ligne()
        return r

    def vide(self):
        for _ in range(len(self.ligne() or '')):
            self.banc.touche(T.HID_RETOUR)
        self.banc.images(2)


def S95a_page_haut(noyau):
    """S95 : 60 lignes, puis Page haut jusqu'en haut et Page bas jusqu'en bas : chaque page exacte, l'écran revient au pixel près."""
    n60 = ['ligne %03d %s' % (i, 'abcdefghij' * 6 if i % 7 == 0 else 'fin') for i in range(60)]
    e = E10('S95a', noyau, fichiers=[('f', 'N.TXT', ('\n'.join(n60) + '\n').encode())])
    e.boot_t()
    e.cmd('cat n.txt')
    tout = [INV + ' cat n.txt'] + n60 + [INV]
    e.egal('avant : les 21 dernières lignes', e.ecran(), tout[-21:])
    p0 = e.px()
    haut = len(tout) - 21
    v = 0
    for k in range(4):
        e.t(PGHAUT)
        v = min(v + 20, haut)
        l, c, a = e.lt()
        e.egal('Page haut n° %d : remonté de %d lignes' % (k + 1, v), l, tout[haut - v:haut - v + 21])
        if k == 0:
            e.ok('le curseur n\'est pas dessiné dans le texte passé', c is None, str(c))
    while v:
        e.t(PGBAS)
        v = max(v - 20, 0)
        e.egal('Page bas : remonté de %d lignes' % v, e.ecran(), tout[haut - v:haut - v + 21])
    e.ok('en bas, l\'écran est le même qu\'avant, au pixel près', np.array_equal(p0, e.px()))
    e.t(PGBAS)
    e.ok('Page bas en bas ne fait rien', np.array_equal(p0, e.px()))
    e.t(PGHAUT)
    e.taper_t('echo oui')
    e.banc.images(4)
    e.egal('taper une touche ramène en bas, et le caractère est pris', e.ecran(), (tout[:-1] + [INV + ' echo oui'])[-21:])
    e.t(PGHAUT)
    e.entree_t()
    r = e.attendre_invite(120)
    e.egal('Entrée depuis le texte passé : la commande marche', r.lignes, (tout[:-1] + [INV + ' echo oui', 'oui', INV])[-21:])
    e.efface()
    e.t(PGHAUT)
    fin = tout[:-1] + [INV + ' echo oui', 'oui', INV + ' efface']
    e.egal('après efface, le texte d\'avant est encore au-dessus', e.ecran(), (fin + [INV])[-21:])
    return e


def S95b_anneau(noyau):
    """S95 : plus de 448 lignes : l'anneau tourne, on remonte à la 448e et pas plus loin ; les accents et les lignes pleines ; un programme attaché ; un script."""
    n = ['n%04d' % i + ('x' * 68 if i % 50 == 0 else ' \xe9t\xe9') for i in range(500)]
    e = E10('S95b', noyau, fichiers=[('f', 'G.TXT', ('\n'.join(n) + '\n').encode('latin-1')),
                                     ('f', 'LONG.TXT', b'\n'.join([b'echo a'] * 60) + b'\n')])
    e.boot_t()
    e.cmd('cat g.txt', max_images=3000)
    tout = ([INV + ' cat g.txt'] + n)[-448:] + [INV]
    e.egal('500 lignes : la fin', e.ecran(), tout[-21:])
    for k in range(25):
        e.t(PGHAUT)
    e.egal('Page haut 25 fois : les 448 lignes gardées, pas plus', e.ecran(), tout[:21])
    for k in range(11):
        e.t(PGBAS)
    e.egal('Page bas 11 fois', e.ecran(), tout[220:241])
    for k in range(12):
        e.t(PGBAS)
    e.egal('en bas', e.ecran(), tout[-21:])
    e.efface()
    e.taper_t('lit')
    e.entree_t()
    e.banc.images(15)
    a = e.ecran()
    e.taper_t('ab')
    e.t(PGHAUT, 20)
    b = e.ecran()
    e.ok('un programme attend une ligne : Page haut marche et la page reste (rien ne la redessine)', b != a and n[499] in b, str(b[-4:]))
    e.taper_t('c')
    e.entree_t()
    e.banc.images(15)
    e.ok('la ligne tapée est entière : ABC', 'ABC' in e.ecran(), str(e.ecran()[:5]))
    e.t(PGHAUT)
    e.ctrl_d()
    r = e.attendre_invite(120)
    e.ok('Ctrl+D depuis le texte passé finit le programme', r.ok, str(r.lignes[:5]))
    e.taper_t('sh long.txt')
    e.entree_t()
    e.banc.images(12)
    e.t(PGHAUT, 2)
    r = e.attendre_invite(400)
    e.ok('une sortie qui arrive ramène en bas : le script finit sur l\'invite', r.ok and r.lignes[-2] == 'a', str(r.lignes[-3:]))
    return e


FIC = [('f', 'ALPHA.TXT', b'un\ndeux\n'), ('f', 'ALPHB.TXT', b'trois\n'), ('f', 'BETA.C', b'int x;\n'), ('f', 'BETA.CC', b'y'), ('d', 'JEUX'), ('f', 'JEUX/PONG.C', b'pong\n'),
       ('f', 'JEUX/PONG.S', b'nop\n'), ('d', 'JEUX/SOUS'), ('f', 'SEUL.DAT', b'1')]


def S96a_tab(noyau):
    """S96 : Tab : fichier seul, dossier, partie commune, liste, commande, programme de /BIN, chemin, rien, redirection, casse."""
    e = E10('S96a', noyau, fichiers=FIC)
    e.boot_t()
    for quoi, tape, veut in [
            ('un seul fichier : fini, avec une espace', 'cat seu', 'cat seul.dat '),
            ('une majuscule tapée : en majuscules', 'cat SEU', 'cat SEUL.DAT '),
            ('un dossier : fini, avec « / »', 'ls j', 'ls jeux/'),
            ('la partie commune seulement', 'cat al', 'cat alph'),
            ('dans un dossier', 'cat jeux/s', 'cat jeux/sous/'),
            ('un chemin depuis la racine', 'cat /jeux/p', 'cat /jeux/pong.'),
            ('après une redirection', 'ls >seu', 'ls >seul.dat '),
            ('une commande du Terminal', 'effa', 'efface '),
            ('un programme de /BIN, sans .IRX', 'hexd', 'hexdump '),
            ('un programme de la racine', 'horl', 'horloge '),
            ('un programme par son chemin', '/bin/upt', '/bin/uptime.irx '),
            ('rien ne répond : rien ne change', 'cat zz', 'cat zz'),
            ('un joker dans le mot : rien ne change', 'cat *', 'cat *'),
            ('un nom fini qui en commence un autre : pas d\'espace', 'cat beta.c', None)]:
        r = e.tab(tape)
        if veut is None:
            l = e.ecran()
            e.ok(quoi + ', la liste s\'affiche', r == tape and any('BETA.C ' in x and 'BETA.CC' in x for x in l), '%r %s' % (r, l))
        else:
            e.egal('Tab : ' + quoi, r, veut)
        e.vide()
    e.efface()
    r = e.tab('cat alph')
    l, c, a = e.lt()
    e.egal('rien à ajouter : les réponses, puis la même ligne', ([' '.join(x.split()) for x in l[:3]], r), ([INV + ' cat alph', 'ALPHA.TXT ALPHB.TXT', INV + ' cat alph'], 'cat alph'))
    e.taper_t('a')
    e.t(TAB, 40)
    e.entree_t()
    r = e.attendre_invite(200)
    e.egal('on finit le nom et la commande marche', r.lignes[r.cur[0] - 2:r.cur[0]], ['un', 'deux'])
    e.efface()
    e.taper_t('cd jeux')
    e.entree_t()
    e.banc.images(20)
    e.taper_t('uptim')
    e.t(TAB, 40)
    l, c, a = e.lt()
    e.egal('dans un dossier : les programmes de /BIN sont trouvés', l[c[0]], 'irchystem /JEUX> uptime')
    for _ in range(7):
        e.banc.touche(T.HID_RETOUR)
    e.taper_t('horlo')
    e.t(TAB, 40)
    l, c, a = e.lt()
    e.egal('et ceux de la racine', l[c[0]], 'irchystem /JEUX> horloge')
    return e


def S96b_tab_bord(noyau):
    """S96 : Tab : ligne vide, ligne pleine (60 caractères), pendant un programme."""
    e = E10('S96b', noyau, fichiers=[('d', 'ABCDEFGH'), ('d', 'ABCDEFGH/ABCDEFGH'), ('d', 'ABCDEFGH/ABCDEFGH/ABCDEFGH'), ('f', 'ABCDEFGH/ABCDEFGH/ABCDEFGH/LONGNOM.TXT', b'ok\n')])
    e.boot_t()
    r = e.tab('')
    l = ' '.join(e.ecran())
    e.ok('ligne vide : les commandes et les programmes', r == '' and all(m in l for m in ('efface', 'WC', 'HORLOGE')), l[:300])
    e.efface()
    ligne = 'echo ' + 'x' * 22 + ' abcdefgh/abcdefgh/abcdefgh/l'          # 56 caractères : il en reste 4
    r = e.tab(ligne)
    e.egal('ligne pleine : coupée à 60 caractères, rien ne déborde', r, (ligne + 'ongnom.txt')[:60])
    e.vide()
    e.efface()
    e.taper_t('lit')
    e.entree_t()
    e.banc.images(15)
    a = e.ecran()
    e.t(TAB, 10)
    e.egal('un programme attend une ligne : Tab ne fait rien', e.ecran(), a)
    e.ctrl_d()
    e.ok('l\'invite revient', e.attendre_invite(120).ok)
    return e


def S97a_ls_cat(noyau):
    """S97 : ls et cat avec des jokers ; echo ne les touche pas."""
    e = E10('S97a', noyau, fichiers=FIC)
    e.boot_t()

    def noms(c):
        return [x.split()[0] for x in e.cmd(c).sortie]
    e.egal('ls -l alph*', noms('ls -l alph*'), ['ALPHA.TXT', 'ALPHB.TXT'])
    e.egal('ls -l ALPH?.TXT', noms('ls -l ALPH?.TXT'), ['ALPHA.TXT', 'ALPHB.TXT'])
    e.egal('ls -l *.c : pas BETA.CC', noms('ls -l *.c'), ['BETA.C'])
    e.egal('ls -l *.c?', noms('ls -l *.c?'), ['BETA.CC'])
    e.egal('ls -l jeux/* : les dossiers aussi', noms('ls -l jeux/*'), ['PONG.C', 'PONG.S', 'SOUS'])
    e.egal('ls -l /jeux/*o*s*', noms('ls -l /jeux/*o*s*'), ['PONG.S', 'SOUS'])
    r = e.cmd('ls b*.c*')
    e.egal('ls sans -l : deux par ligne', [x.split() for x in r.sortie], [['BETA.C', '7', 'BETA.CC', '1']])
    e.essai('ls z* : rien', 'ls z*', ['Z* : fichier introuvable'], code=1)
    e.essai('ls absent/* : le dossier manque', 'ls absent/*', ['ABSENT/* : dossier introuvable'], code=1)
    e.essai('cat alph* : les deux', 'cat alph*', ['un', 'deux', 'trois'], code=0)
    e.essai('cat jeux/* : sans le dossier', 'cat jeux/*', ['pong', 'nop'], code=0)
    e.essai('cat z*', 'cat z*', ['Z* : fichier introuvable'], code=1)
    e.essai('echo * : tel quel', 'echo *.c ?', ['*.c ?'], code=0)
    e.cmd('cat alph* > tout.txt')
    e.egal('cat alph* > tout.txt', e.fichier('TOUT.TXT'), b'un\ndeux\ntrois\n')
    return e


def S97b_cp_mv_wc_grep(noyau):
    """S97 : cp, mv, wc et grep avec des jokers."""
    beaucoup = [('f', 'M%02d.S' % i, b'mot %d\n' % i) for i in range(30)]
    e = E10('S97b', noyau, fichiers=FIC + beaucoup + [('d', 'SAUVE')])
    e.boot_t()
    e.essai('cp alph* jeux', 'cp alph* jeux', [], code=0)
    e.egal('les deux copies sont exactes', (e.fichier('JEUX/ALPHA.TXT'), e.fichier('JEUX/ALPHB.TXT')), (b'un\ndeux\n', b'trois\n'))
    e.essai('cp alph* seul.dat : DEST n\'est pas un dossier', 'cp alph* seul.dat', ['SEUL.DAT : ce n\'est pas un dossier'], code=1)
    e.essai('cp alph* absent', 'cp alph* absent', ['ABSENT : dossier introuvable'], code=1)
    e.egal('rien n\'a changé', e.fichier('SEUL.DAT'), b'1')
    e.essai('mv m*.s sauve : 30 fichiers', 'mv m*.s sauve', [], code=0, max_images=900)
    e.egal('les 30 sont partis, aucun oublié', ([n for n in e.noms() if n.endswith('.S')], sorted(e.noms('SAUVE'))), ([], ['M%02d.S' % i for i in range(30)]))
    e.egal('leur contenu a suivi', [e.fichier('SAUVE/M%02d.S' % i) for i in (0, 17, 29)], [b'mot 0\n', b'mot 17\n', b'mot 29\n'])
    r = e.cmd('mv alph* .')
    e.ok('mv alph* . (déjà là) finit et ne perd rien', r.ok and e.fichier('ALPHA.TXT') == b'un\ndeux\n' and e.fichier('ALPHB.TXT') == b'trois\n', str(r.sortie))
    r = e.cmd('wc alph*')
    e.egal('wc alph* : deux lignes et un total', [x.split() for x in r.sortie], [['2', '2', '8', 'ALPHA.TXT'], ['1', '1', '6', 'ALPHB.TXT'], ['3', '3', '14', 'total']])
    r = e.cmd('wc seul*')
    e.egal('wc seul* : un fichier, pas de total', [x.split() for x in r.sortie], [['0', '1', '1', 'SEUL.DAT']])
    e.essai('grep o alph* : NOM: devant', 'grep o alph*', ['ALPHB.TXT:trois'], code=0)
    e.essai('grep : le motif n\'est pas un joker', 'grep * alph*', [], code=1)
    e.essai('grep -c mot sauve/m0?.s', 'grep -c mot sauve/m0?.s', ['sauve/M%02d.S:1' % i for i in range(10)], code=0, lignes=12)
    return e


def S98a_rm(noyau):
    """S98 : rm avec un joker : la question, o, n, Entrée, Ctrl+D ; aucun fichier oublié ; les dossiers restent."""
    e = E10('S98a', noyau, fichiers=FIC + [('f', 'T%02d.S' % i, b'x') for i in range(40)])
    e.boot_t()

    def demande(cmd, rep):
        e.efface()
        e.taper_t(cmd)
        e.entree_t()
        e.banc.images(60)
        l = [x for x in e.ecran() if x]
        q = l[-1]
        if rep is None:
            e.ctrl_d()
        else:
            e.taper_t(rep)
            e.entree_t()
        r = e.attendre_invite(900, cmd)
        return q, r.sortie, e.code()
    avant = e.noms()
    for rep in ('n', '', None, 'non'):
        q, s, c = demande('rm t*.s', rep)
        e.egal('rm t*.s, réponse %r : la question, rien n\'est effacé, code 1' % rep, (q, s[-1:], c, e.noms()), ('effacer 40 fichiers ? o/n', ['rien n\'est effac\xe9'], 1, avant))
    q, s, c = demande('rm t*.s', 'o')
    e.egal('réponse « o » : les 40 sont effacés, eux seulement', (q, c, e.noms()), ('effacer 40 fichiers ? o/n', 0, [n for n in avant if not (n.startswith('T') and n.endswith('.S'))]))
    q, s, c = demande('rm seul.dat beta.c*', 'O')
    e.egal('deux mots, un seul joker : trois fichiers, « O » aussi', (q, c, [n for n in ('SEUL.DAT', 'BETA.C', 'BETA.CC') if n in e.noms()]), ('effacer 3 fichiers ? o/n', 0, []))
    q, s, c = demande('rm jeux/*.s', 'o')
    e.egal('un seul fichier : au singulier', (q, c, e.noms('JEUX')), ('effacer 1 fichier ? o/n', 0, ['PONG.C', 'SOUS']))
    q, s, c = demande('rm jeux/*', 'n')
    e.egal('un dossier répond aussi (SOUS) : il n\'est pas compté', (q, c, e.noms('JEUX')), ('effacer 1 fichier ? o/n', 1, ['PONG.C', 'SOUS']))
    e.essai('rm z* : rien à effacer, pas de question', 'rm z*', ['Z* : fichier introuvable'], code=1)
    e.essai('rm alpha.txt : pas de joker, pas de question', 'rm alpha.txt', [], code=0)
    e.ok('ALPHA.TXT est effacé', 'ALPHA.TXT' not in e.noms())
    e.essai('rm -f jeux/* : sans question ; le dossier SOUS reste', 'rm -f jeux/*', [], code=0)
    e.egal('JEUX n\'a plus que SOUS', e.noms('JEUX'), ['SOUS'])
    e.essai('rm -x : option inconnue', 'rm -x a', ['rm : option inconnue -x'], code=2)
    e.essai('rm -f sans nom', 'rm -f', ['rm : il manque le nom du fichier'], code=2)
    return e


def S98b_rm_script(noyau):
    """S98 : dans un script : rm -f ne demande rien ; rm avec un joker demande, « n » arrête le script ; avec & : rien n'est effacé."""
    e = E10('S98b', noyau, fichiers=[('f', '%s%d.S' % (c, i), b'x') for c in 'ABC' for i in range(3)] +
            [('f', 'UN.TXT', b'rm -f a*.s\necho fini\n'), ('f', 'DEUX.TXT', b'rm b*.s\necho fini\n')])
    e.boot_t()
    r = e.cmd('sh un.txt')
    e.egal('rm -f dans un script', (r.sortie, [n for n in e.noms() if n[0] == 'A' and n.endswith('.S')]), (['fini'], []))
    e.efface()
    e.taper_t('sh deux.txt')
    e.entree_t()
    e.banc.images(80)
    e.taper_t('n')
    e.entree_t()
    r = e.attendre_invite(200, 'sh deux.txt')
    e.egal('rm sans -f dans un script : « n » l\'arrête', (r.sortie[1:], [n for n in e.noms() if n.endswith('.S') and n[0] == 'B']),
           (['rien n\'est effac\xe9', 'sh : DEUX.TXT ligne 1 : arr\xeat (code 1)'], ['B0.S', 'B1.S', 'B2.S']))
    e.cmd('rm c*.s &')
    e.banc.images(60)
    e.egal('rm c*.s & : personne ne peut répondre, rien n\'est effacé', [n for n in e.noms() if n.endswith('.S') and n[0] == 'C'], ['C0.S', 'C1.S', 'C2.S'])
    return e


def S98c_cp_mv(noyau):
    """S98 : cp et mv avec un joker demandent avant de remplacer : le compte juste, o, n, Entrée, Ctrl+D, -f, script, & ; pas de question s'il n'y a rien à remplacer."""
    src = [('f', 'V%d.C' % i, b'neuf %d\n' % i) for i in range(6)]
    e = E10('S98c', noyau, fichiers=src + [('d', 'SAUVE'), ('d', 'SAUVE/V5.C'), ('d', 'VIDE')] + [('f', 'SAUVE/V%d.C' % i, b'vieux') for i in range(3)] +
            [('f', 'W1.S', b'w1'), ('f', 'W2.S', b'w2'), ('f', 'SAUVE/W1.S', b'vieux'), ('f', 'SEUL.DAT', b'1'), ('f', 'SAUVE/SEUL.DAT', b'vieux'),
             ('f', 'UN.TXT', b'cp -f w1.s sauve\ncp w*.s sauve\necho fini\n')])
    e.boot_t()

    def lit(d=''):
        return {n: e.fichier(d + n) for n in e.noms(d.rstrip('/')) if n[0] in 'VWS' and '.' in n and n != 'V5.C'}

    def demande(cmd, rep):
        e.efface()
        e.taper_t(cmd)
        e.entree_t()
        e.banc.images(60)
        q = [x for x in e.ecran() if x][-1]
        if rep is None:
            e.ctrl_d()
        else:
            e.taper_t(rep)
            e.entree_t()
        r = e.attendre_invite(900, cmd)
        return q, r.sortie, e.code()
    a0, s0 = lit(), lit('SAUVE/')
    for cmd, fait in (('cp', 'copi\xe9'), ('mv', 'd\xe9plac\xe9')):
        for rep in ('n', '', None):
            q, s, c = demande(cmd + ' v?.c sauve', rep)
            e.egal('%s, réponse %r : 3 fichiers (ni les neufs, ni le dossier V5.C), rien ne change, code 1' % (cmd, rep), (q, s[-1:], c, lit(), lit('SAUVE/')),
                   ('remplacer 3 fichiers ? o/n', ["rien n'est " + fait], 1, a0, s0))
    e.essai('cp vers un dossier vide : pas de question', 'cp w*.s vide', [], code=0)
    e.egal('les copies y sont', lit('VIDE/'), {'W1.S': b'w1', 'W2.S': b'w2'})
    r = e.cmd('mv w*.s .')
    e.ok('mv w*.s . (sur eux-mêmes) : pas de question, rien de perdu', r.ok and not any('remplacer' in x for x in r.sortie) and lit() == a0, str(r.sortie))
    r = e.cmd('cp w*.s /')
    e.ok('cp w*.s / (sur eux-mêmes) : pas de question', r.ok and not any('remplacer' in x for x in r.sortie) and lit() == a0, str(r.sortie))
    e.essai('cp sans joker : pas de question (choix T13)', 'cp seul.dat sauve', [], code=0)
    e.egal('SEUL.DAT est remplacé', e.fichier('SAUVE/SEUL.DAT'), b'1')
    q, s, c = demande('cp w*.s sauve', 'n')
    e.egal('un seul fichier : au singulier', (q, c), ('remplacer 1 fichier ? o/n', 1))
    e.cmd('cp w*.s sauve &')
    e.banc.images(60)
    e.egal('avec & : personne ne peut répondre, rien n\'est copié', (e.fichier('SAUVE/W1.S'), 'W2.S' in e.noms('SAUVE')), (b'vieux', False))
    e.efface()
    e.taper_t('sh un.txt')
    e.entree_t()
    e.banc.images(80)
    e.taper_t('n')
    e.entree_t()
    r = e.attendre_invite(200, 'sh un.txt')
    e.egal('dans un script : -f ne demande rien, « n » arrête le script', (r.sortie, e.fichier('SAUVE/W1.S')),
           (['remplacer 1 fichier ? o/n n', "rien n'est copi\xe9", 'sh : UN.TXT ligne 2 : arr\xeat (code 1)'], b'w1'))
    q, s, c = demande('cp v?.c sauve', 'o')
    e.egal('cp, « o » : tous copiés ; V5.C, dossier là-bas, donne une erreur', (q, c, [e.fichier('SAUVE/V%d.C' % i) for i in range(5)], lit()),
           ('remplacer 3 fichiers ? o/n', 1, [b'neuf %d\n' % i for i in range(5)], a0))
    e.essai('rm v5.c', 'rm v5.c', [], code=0)
    q, s, c = demande('mv v?.c sauve', 'O')
    e.egal('mv, « O » : les cinq sont partis', (q, c, [n for n in e.noms() if n[0] == 'V' and n.endswith('.C')], [e.fichier('SAUVE/V%d.C' % i) for i in range(5)]),
           ('remplacer 5 fichiers ? o/n', 0, [], [b'neuf %d\n' % i for i in range(5)]))
    e.essai('mv -f w*.s sauve : sans question', 'mv -f w*.s sauve', [], code=0)
    e.egal('W1 et W2 sont dans SAUVE seulement', ([n for n in e.noms() if n[0] == 'W'], e.fichier('SAUVE/W1.S'), e.fichier('SAUVE/W2.S')), ([], b'w1', b'w2'))
    e.essai('cp -x : option inconnue', 'cp -x a b', ['cp : option inconnue -x'], code=2)
    e.essai('mv -f a : il manque un argument', 'mv -f a', ['mv : il manque un argument'], code=2)
    return e


GAUCHE, DROITE = 0x50, 0x4F


def S99_fleches(noyau):
    """S99 : flèches gauche et droite : insérer, effacer, bords, historique, Tab, ligne pleine, Page haut, entrée d'un programme ; ligne et curseur comparés à un modèle."""
    e = E10('S99', noyau, fichiers=FIC)
    e.boot_t()

    saisie = e.saisie

    def joue(quoi, touches, depart='', prompt=INV + ' ', maxi=60):
        """touches : texte à taper, < gauche, > droite, # Retour arrière ; le modèle suit"""
        s, p = depart, len(depart)
        for t in touches:
            if t == '<':
                e.banc.touche(GAUCHE)
                p = max(p - 1, 0)
            elif t == '>':
                e.banc.touche(DROITE)
                p = min(p + 1, len(s))
            elif t == '#':
                e.banc.touche(T.HID_RETOUR)
                if p:
                    s, p = s[:p - 1] + s[p:], p - 1
            else:
                e.taper_t(t)
                if len(s) < maxi:
                    s, p = s[:p] + t + s[p:], p + 1
        e.banc.images(4)
        e.egal(quoi, saisie(), ((prompt + s).rstrip(), len(prompt) + p))
        return s

    def entree(quoi, veut):
        e.entree_t()
        r = e.attendre_invite(200)
        i = r.cur[0]
        e.egal(quoi, r.lignes[i - len(veut):i], veut)
        e.efface()
    e.efface()
    joue('trois fois à gauche : sur un caractère', 'eco oui<<<')
    joue_s = 'eco oui'
    for _ in range(4):
        e.banc.touche(DROITE)
    e.banc.images(2)
    e.egal('à droite jusqu\'au bout, pas plus loin', saisie(), (INV + ' ' + joue_s, len(INV) + 1 + len(joue_s)))
    joue('corriger au milieu : eco devient echo', '<<<<<h', joue_s)
    entree('Entrée au milieu de la ligne : toute la ligne part', ['oui'])
    joue('le curseur sur une espace', 'echo a b<<')
    entree('la ligne part entière', ['a b'])
    joue('à gauche au-delà du début : on s\'arrête à l\'invite', 'cho x' + '<' * 9 + 'e')
    entree('la commande marche', ['x'])
    joue('Retour arrière au milieu', 'echo abXXcd<<##')
    entree('les deux X sont partis', ['abcd'])
    joue('Retour arrière au début ne fait rien', 'ab<<##')
    for h in (DROITE, DROITE, T.HID_RETOUR, T.HID_RETOUR):
        e.banc.touche(h)
    e.banc.images(4)
    e.egal('tout effacé', saisie(), (INV, len(INV) + 1))
    e.taper_t('echo un')
    e.banc.touche(GAUCHE)
    e.banc.touche(T.HID_HAUT)
    e.banc.touche(T.HID_HAUT)
    e.banc.images(4)
    e.egal('l\'historique remet le curseur au bout', saisie(), (INV + ' echo abcd', len(INV) + 10))
    e.vide()
    joue('ligne pleine (60) : rien ne s\'insère', 'echo ' + 'y' * 55 + '<<<zz')
    joue_p = 'echo ' + 'y' * 55
    e.banc.touche(T.HID_RETOUR)
    e.taper_t('z')
    e.banc.images(4)
    e.egal('ligne pleine : on en efface un, on en met un', saisie(), (INV + ' ' + joue_p[:56] + 'z' + joue_p[57:], len(INV) + 1 + 57))
    entree('et la ligne part', [('y' * 51 + 'z' + 'yyy')])
    joue('avant Tab', 'cat seu x<<')
    e.t(TAB, 40)
    e.egal('Tab au milieu complète le mot avant le curseur', saisie(), (INV + ' cat seul.dat  x', len(INV) + 1 + 13))
    entree('la commande part', ['1', 'X : fichier introuvable'])
    joue('avant Tab, plusieurs réponses', 'cat alph fin<<<<')
    e.t(TAB, 40)
    l = [' '.join(x.split()) for x in e.ecran()[:2]]
    e.egal('Tab montre la liste, la ligne revient et le curseur aussi', (l[1], saisie()), ('ALPHA.TXT ALPHB.TXT', (INV + ' cat alph fin', len(INV) + 1 + 8)))
    p0 = e.px()
    e.t(PGHAUT)
    e.t(PGBAS)
    e.ok('Page haut puis Page bas : le même écran, curseur compris', np.array_equal(p0, e.px()))
    for _ in range(4):
        e.banc.touche(DROITE)
    e.vide()
    e.efface()
    e.taper_t('echo ' + 'abcdefghij' * 5)
    bout = len(INV) + 1 + 55
    pas = []
    e.banc.cpu.touche(GAUCHE, True)
    for n in (15, 45, 30):
        e.banc.images(n)
        pas.append(bout - saisie()[1])
    e.banc.cpu.touche(GAUCHE, False)
    e.banc.images(3)
    p = bout - saisie()[1]
    e.banc.images(40)
    e.ok('← tenue : un seul pas en 15 images, puis elle se répète (mesuré après 15, 60 et 90 images : %s) ; relâchée, elle s\'arrête' % pas,
         pas[0] == 1 and 8 <= pas[1] <= 18 and pas[2] - pas[1] >= 8 and bout - saisie()[1] == p <= pas[2] + 1, '%s, %d puis %d' % (pas, p, bout - saisie()[1]))
    e.banc.cpu.touche(GAUCHE, True)
    e.banc.images(200)
    a = saisie()
    e.banc.cpu.touche(GAUCHE, False)
    e.egal('← tenue longtemps : arrêt à l\'invite, la ligne est intacte', a, (INV + ' echo ' + 'abcdefghij' * 5, len(INV) + 1))
    e.banc.cpu.touche(DROITE, True)
    e.banc.images(240)
    a = saisie()
    e.banc.cpu.touche(DROITE, False)
    e.egal('→ tenue : arrêt au bout', a, (INV + ' echo ' + 'abcdefghij' * 5, bout))
    e.banc.cpu.touche(GAUCHE, True)
    e.banc.images(50)
    e.banc.touche(T.HID_RETOUR)
    a = saisie()
    e.banc.images(40)
    e.egal('une autre touche arrête la répétition', saisie(), a)
    e.banc.cpu.touche(GAUCHE, False)
    e.banc.images(2)
    e.entree_t()
    e.attendre_invite(200)
    e.efface()
    e.taper_t('lit')
    e.entree_t()
    e.banc.images(15)
    e.taper_t('acd')
    e.banc.touche(GAUCHE)
    e.banc.touche(GAUCHE)
    e.taper_t('bx')
    e.banc.touche(T.HID_RETOUR)
    e.banc.images(6)
    a = saisie()
    e.entree_t()
    e.banc.images(15)
    e.ok('dans la ligne d\'un programme : abcd corrigé, le programme lit ABCD', a[0].endswith('abcd') and 'ABCD' in ' '.join(e.ecran()), '%s %s' % (a, e.ecran()[:6]))
    e.ctrl_d()
    e.ok('l\'invite revient', e.attendre_invite(120).ok)
    return e


def S99b_melange(noyau):
    """S99b : un programme attaché écrit pendant qu'une ligne est à moitié tapée, puis flèches, Retour arrière, insertion ; son texte ne bouge pas, la ligne envoyée est entière."""
    irx = T.P8.compiler('MELE', open(os.path.join(T.P8.SRC, 'MELE.c')).read())
    e = E10('S99b', noyau, fichiers=[('f', 'MELE.IRX', open(irx, 'rb').read())])
    e.boot_t()

    def joue(quoi, touches, veut, col=None):
        """touches : texte, < gauche, > droite, # Retour arrière ; veut : la ligne du curseur ; col : sa colonne (None : au bout)"""
        for t in touches:
            if t in '<>#':
                e.banc.touche({'<': GAUCHE, '>': DROITE, '#': T.HID_RETOUR}[t])
            else:
                e.taper_t(t)
        e.banc.images(4)
        e.egal(quoi, e.saisie(), (veut, len(veut) if col is None else col))

    def attends(cond):
        for _ in range(100):
            if cond():
                break
            e.banc.images(4)
        e.banc.images(4)

    autour = e.autour

    def tenir(hid, images=80):
        e.banc.cpu.touche(hid, True)
        e.banc.images(images)
        e.banc.cpu.touche(hid, False)
        e.banc.images(4)

    def lance(cmd):
        e.efface()
        e.taper_t(cmd)
        e.entree_t()
        e.banc.images(10)

    def recu():
        """la ligne au-dessus du curseur"""
        c = e.lt()[1]
        return e.ecran()[c[0] - 1] if c and c[0] else ''

    def rendu(quoi, veut):
        """Entrée ; le programme rend la ligne reçue entre crochets"""
        e.entree_t()
        attends(lambda: recu().startswith('['))
        e.egal(quoi, recu(), veut)

    # ---- Ctrl-D : le programme écrit au moment choisi, le curseur est au milieu de la ligne
    lance('mele d')
    joue('à moitié tapé, le curseur deux crans à gauche', 'abcd<<', 'abcd', 2)
    e.ctrl_d()
    attends(lambda: any('abcdXY' in l for l in e.ecran()))
    e.egal('le programme écrit : le curseur retourne au bout, sans reste en inverse', e.saisie(), ('abcdXY', 6))
    fixe = autour()
    joue('← ne va pas dans le texte du programme', '<<<', 'abcdXY')
    tenir(GAUCHE)
    e.egal('← tenue non plus', e.saisie(), ('abcdXY', 6))
    joue('→ au bout : rien', '>>', 'abcdXY')
    joue('on continue à taper derrière', 'eg', 'abcdXYeg')
    tenir(GAUCHE)
    e.egal('← tenue : arrêt au premier caractère tapé après l\'écriture', e.saisie(), ('abcdXYeg', 6))
    joue('insertion à cet endroit', 'f', 'abcdXYfeg', 7)
    joue('Retour arrière sur ce qui vient d\'être inséré', '#', 'abcdXYeg', 6)
    e.ok('rien n\'a bougé hors de la ligne de saisie', np.array_equal(fixe, autour()))
    joue('Retour arrière contre le texte du programme (curseur au milieu) : « XY » reste', '#', 'abcdXYeg', 6)
    e.echap(30)
    e.ok('Échap : l\'invite revient', e.attendre_invite(120).ok)

    # ---- quatre tours avec la ligne envoyée au programme
    lance('mele')
    joue('tour 1 : ligne à moitié tapée avant que le programme écrive', 'abcd', 'abcd')
    attends(lambda: e.saisie()[0] != 'abcd')
    e.egal('tour 1 : « XY » écrit à la suite, curseur au bout', e.saisie(), ('abcdXY', 6))
    fixe = autour()
    joue('tour 1 : ← s\'arrête tout de suite', '<<', 'abcdXY')
    joue('tour 1 : taper, puis ← jusqu\'à la limite', 'ef<<<<<', 'abcdXYef', 6)
    joue('tour 1 : insertion', 'g', 'abcdXYgef', 7)
    joue('tour 1 : Retour arrière puis autre lettre', '#h', 'abcdXYhef', 7)
    e.ok('tour 1 : rien n\'a bougé hors de la ligne', np.array_equal(fixe, autour()))
    rendu('tour 1 : Entrée au milieu : le programme reçoit tout', '[abcdhef]')

    e.banc.images(6)
    joue('tour 2 : ligne à moitié tapée', 'abcd', 'abcd')
    attends(lambda: e.saisie()[0] != 'abcd')
    e.egal('tour 2 : « ZZ » et un saut de ligne : curseur au début d\'une ligne vide', e.saisie(), ('', 0))
    fixe = autour()
    joue('tour 2 : ← → Retour arrière ne font rien sur la ligne vide', '<<>##', '')
    joue('tour 2 : taper puis ← : arrêt à la colonne 0', 'e<<<', 'e', 0)
    joue('tour 2 : insertion en colonne 0', 'f', 'fe', 1)
    joue('tour 2 : Retour arrière, puis retapé', '#f', 'fe', 1)
    e.ok('tour 2 : « abcdZZ » et le reste intacts', np.array_equal(fixe, autour()) and 'abcdZZ' in e.ecran(), str(e.ecran()[:8]))
    rendu('tour 2 : le programme reçoit aussi ce qui était tapé avant « ZZ »', '[abcdfe]')

    e.banc.images(6)
    joue('tour 3 : ligne à moitié tapée', 'abcd', 'abcd')
    attends(lambda: e.saisie()[0] != 'abcd')
    longue = 'abcd' + '=' * 66
    e.egal('tour 3 : le programme remplit presque la ligne', e.saisie(), (longue, 70))
    fixe = autour()
    joue('tour 3 : deux caractères encore, pas plus', 'efgh', longue + 'ef')
    joue('tour 3 : ← s\'arrête au texte du programme, rien ne s\'insère (ligne pleine)', '<<<<z', longue + 'ef', 70)
    joue('tour 3 : →, Retour arrière, une autre lettre', '>>#k', longue + 'ek')
    e.ok('tour 3 : aucun débordement sur les autres lignes', np.array_equal(fixe, autour()))
    rendu('tour 3 : le programme reçoit la ligne', '[abcdek]')

    e.banc.images(6)
    joue('tour 4 : ligne à moitié tapée', 'abcd', 'abcd')
    attends(lambda: e.saisie()[0] != 'abcd')
    e.egal('tour 4 : « XY »', e.saisie(), ('abcdXY', 6))
    joue('tour 4 : Retour arrière juste après l\'écriture : « XY » reste', '#', 'abcdXY')
    e.entree_t()
    e.ok('le programme finit, l\'invite revient', e.attendre_invite(200).ok, str(e.ecran()[:12]))
    return e


def S99c_tab_marge(noyau):
    """S99c : Tab avec le curseur loin à gauche (liste des réponses) : la marge grise de gauche reste intacte, la ligne et le curseur reviennent."""
    res = []
    for n in (13, 12):                  # 13 : curseur sur la 1re espace ; 12 : sur le premier « a » (l'ancien code dessinait à x = -1 et 7)
        e = E10('S99c', noyau, fichiers=FIC)
        e.res = res
        e.boot_t()
        _tab_marge(e, n)
        if n == 13:
            e.jeter()
    return e


def _tab_marge(e, n):
    def marge():
        return e.px()[e.y0:e.y0 + 340, e.x0:e.x0 + 15]
    ligne = INV + ' c abcdefghijkl'

    def garnit(car):
        """met car dans les deux mots qui précèdent ici[] (la fin de tmp[], un tampon de travail) : le curseur dessiné avant le début de la ligne y lit son caractère ;
        s'ils valent 0 (le cas après le démarrage), rien n'est dessiné et le défaut ne se voit pas. Rend le nombre d'endroits trouvés (ici[] est cherché en mémoire)."""
        m = np.frombuffer(e.banc.cpu.sdram, dtype=np.uint16)
        motif = np.array([ord(c) for c in ligne], dtype=np.uint16)
        i = np.flatnonzero(m[:-len(motif)] == motif[0])
        for k in range(1, len(motif)):
            i = i[m[i + k] == motif[k]]
        for j in i:
            m[j - 2:j] = ord(car)
        return len(i)
    e.efface()
    e.taper_t('c abcdefghijkl')
    for _ in range(n):
        e.banc.touche(GAUCHE)
    e.banc.images(4)
    col = len(INV) + 1 + 14 - n
    e.egal('%d fois ← : le curseur avant Tab' % n, e.saisie(), (ligne, col))
    e.egal('%d fois ← : un caractère mis devant ici[]' % n, garnit('W'), 1)
    avant = marge()
    e.t(TAB, 40)
    e.ok('%d fois ← : Tab montre la liste des réponses' % n, sum(l.startswith(INV) for l in e.ecran()) >= 2, str(e.ecran()[:8]))
    d = np.argwhere(avant != marge())
    e.ok('%d fois ← : la marge (x de 0 à 14) est la même au pixel près, sur toutes les lignes' % n, not len(d),
         '%d valeurs changées, y %d à %d, x %d à %d' % ((len(d), d[:, 0].min(), d[:, 0].max(), d[:, 1].min(), d[:, 1].max()) if len(d) else (0, 0, 0, 0, 0)))
    e.egal('%d fois ← : la ligne et le curseur reviennent' % n, e.saisie(), (ligne, col))


SUPPR, DEBUT, FINL = 0x4C, 0x4A, 0x4D


def S99d_touches(noyau):
    """S99d : Suppr, Début, Fin, Retour arrière et Suppr tenus ; dans la ligne du shell et dans celle d'un programme ; ligne et curseur comparés à un modèle."""
    e = E10('S99d', noyau, fichiers=[('f', 'MELE.IRX', open(T.P8.compiler('MELE', open(os.path.join(T.P8.SRC, 'MELE.c')).read()), 'rb').read())])
    e.boot_t()
    RETOUR = T.HID_RETOUR
    s, p = '', 0                        # le modèle : ce qui est tapé, et le curseur dedans
    avant = INV + ' '                   # ce qui précède sur la ligne (l'invite, ou le texte d'un programme)

    def voit():
        return ((avant + s).rstrip(), len(avant) + p)

    def joue(quoi, *touches):
        """touches : textes à taper et codes HID ; le modèle suit"""
        nonlocal s, p
        for t in touches:
            if isinstance(t, str):
                e.taper_t(t)
                s, p = s[:p] + t + s[p:], p + len(t)
                continue
            e.banc.touche(t)
            if t == GAUCHE:
                p = max(p - 1, 0)
            elif t == DROITE:
                p = min(p + 1, len(s))
            elif t == DEBUT:
                p = 0
            elif t == FINL:
                p = len(s)
            elif t == SUPPR:
                s = s[:p] + s[p + 1:]
            elif t == RETOUR and p:
                s, p = s[:p - 1] + s[p:], p - 1
        e.banc.images(4)
        e.egal(quoi, e.saisie(), voit())

    def tenir(hid, images):
        e.banc.cpu.touche(hid, True)
        e.banc.images(images)
        e.banc.cpu.touche(hid, False)
        e.banc.images(3)

    def repetition(nom, hid):
        """tient hid : un pas en 15 images, puis elle se répète, puis s'arrête au relâchement ; le modèle suit"""
        nonlocal s, p
        n0 = len(s)
        pas = []
        e.banc.cpu.touche(hid, True)
        for n in (15, 45, 30):
            e.banc.images(n)
            pas.append(n0 - (len(e.saisie()[0]) - len(avant)))
        e.banc.cpu.touche(hid, False)
        e.banc.images(3)
        k = n0 - (len(e.saisie()[0]) - len(avant))
        if hid == RETOUR:
            s, p = s[:p - k] + s[p:], p - k
        else:
            s = s[:p] + s[p + k:]
        e.banc.images(40)
        e.ok('%s tenu : un seul pas en 15 images, puis répétition (après 15, 60 et 90 images : %s)' % (nom, pas),
             pas[0] == 1 and 8 <= pas[1] <= 18 and pas[2] - pas[1] >= 8 and pas[2] <= k <= pas[2] + 1, '%s puis %d' % (pas, k))
        e.egal('%s relâché : arrêt, la ligne est celle du modèle' % nom, e.saisie(), voit())

    # ---- la ligne du shell
    e.efface()
    joue('Suppr, Début, Fin sur une ligne vide : rien', SUPPR, DEBUT, FINL, SUPPR, RETOUR)
    joue('Suppr au bout : rien', 'echo abcdef', SUPPR)
    joue('Début', DEBUT)
    joue('Début une seconde fois : rien', DEBUT)
    joue('insertion au début', 'xy')
    joue('Suppr au début de la suite', SUPPR)
    joue('Fin', FINL)
    joue('insertion après Fin', 'z')
    joue('Suppr au milieu', GAUCHE, GAUCHE, GAUCHE, GAUCHE, SUPPR)
    joue('Suppr deux fois de plus', SUPPR, SUPPR)
    joue('Début puis on retape la commande', DEBUT, SUPPR, SUPPR, 'e')
    e.entree_t()
    r = e.attendre_invite(200)
    e.ok('la ligne corrigée part entière', r.ok and r.lignes[r.cur[0] - 1] == s[5:], '%s attendu %r' % (r.lignes[:6], s[5:]))

    long = 'abcdefghij' * 5
    s, p = '', 0
    e.efface()
    joue('une longue ligne', 'echo ' + long)
    fixe = e.autour()
    repetition('Retour arrière', RETOUR)
    tenir(RETOUR, 240)
    s, p = '', 0
    e.egal('Retour arrière tenu longtemps : arrêt à l\'invite', e.saisie(), voit())
    e.ok('l\'invite et le reste de l\'écran sont intacts', np.array_equal(fixe, e.autour()))
    joue('au milieu : cinq caractères après le curseur', 'echo ' + long, *[GAUCHE] * 5)
    repetition('Retour arrière au milieu', RETOUR)
    tenir(RETOUR, 240)
    s, p = s[p:], 0
    e.egal('Retour arrière tenu au milieu : la fin de la ligne reste', e.saisie(), voit())
    e.vide()
    joue('rien sous le curseur au début après tout ça', FINL, *[RETOUR] * 5)
    joue('encore la longue ligne, au début', 'echo ' + long, DEBUT)
    repetition('Suppr', SUPPR)
    joue('au milieu', DROITE, DROITE, DROITE)
    tenir(SUPPR, 240)
    s = s[:p]
    e.egal('Suppr tenu longtemps : tout ce qui suit est parti, le début reste', e.saisie(), voit())
    e.ok('l\'écran autour est intact', np.array_equal(fixe, e.autour()))
    joue('Début et Fin ne se répètent pas, la ligne est intacte', DEBUT)
    for h, col in ((FINL, len(s)), (DEBUT, 0)):
        tenir(h, 80)
        p = col
        e.egal('%s tenue' % ('Fin' if h == FINL else 'Début'), e.saisie(), voit())

    joue('une autre touche arrête la répétition : avant', FINL, long)
    e.banc.cpu.touche(RETOUR, True)
    e.banc.images(45)
    e.banc.touche(GAUCHE)
    a = e.saisie()
    e.banc.images(60)
    e.egal('← pendant Retour arrière tenu : plus rien ne bouge', e.saisie(), a)
    e.banc.cpu.touche(RETOUR, False)
    e.banc.images(3)
    e.banc.touche(FINL)
    e.banc.images(4)
    s = e.saisie()[0][len(avant):]
    p = len(s)
    e.banc.cpu.touche(RETOUR, True)
    e.banc.images(45)
    e.banc.touche(PGHAUT)
    e.banc.images(60)
    e.banc.cpu.touche(RETOUR, False)
    e.banc.touche(PGBAS)
    e.banc.images(4)
    a = e.saisie()
    n = len(s) - (len(a[0]) - len(avant))
    e.ok('Page haut pendant Retour arrière tenu : il n\'agit plus (%d effacés en tout)' % n, 2 <= n <= 12 and a[0] == (avant + s[:len(s) - n]).rstrip(), str(a))
    e.vide()

    # ---- la ligne d'un programme, avec son texte au milieu
    e.efface()
    e.taper_t('mele')
    e.entree_t()
    e.banc.images(10)
    e.taper_t('abcd')
    for _ in range(100):
        if e.saisie()[0] != 'abcd':
            break
        e.banc.images(4)
    e.banc.images(4)
    e.egal('le programme a écrit « XY »', e.saisie(), ('abcdXY', 6))
    fixe = e.autour()
    s, p, avant = '', 0, 'abcdXY'
    joue('Début, Fin, Suppr, Retour arrière contre le texte du programme : rien', DEBUT, FINL, SUPPR, DEBUT, RETOUR)
    joue('Début s\'arrête au texte du programme', 'efgh', DEBUT)
    joue('insertion là', 'i')
    joue('Suppr', SUPPR)
    joue('Retour arrière, puis encore : « XY » reste', RETOUR, RETOUR)
    joue('Fin', FINL)
    tenir(RETOUR, 200)
    s, p = '', 0
    e.egal('Retour arrière tenu : arrêt au texte du programme', e.saisie(), voit())
    joue('on retape, Début', 'jklm', DEBUT)
    tenir(SUPPR, 200)
    s = ''
    e.egal('Suppr tenu : « XY » reste', e.saisie(), voit())
    e.ok('rien n\'a bougé hors de la ligne', np.array_equal(fixe, e.autour()))
    joue('une ligne à envoyer', 'mnopqrstuvwxyz')
    e.banc.cpu.touche(RETOUR, True)
    e.banc.images(45)
    e.entree_t()
    e.banc.images(60)
    e.banc.cpu.touche(RETOUR, False)
    e.banc.images(4)
    l = e.ecran()
    i = next((i for i, x in enumerate(l) if x.startswith('[abcd')), 0)
    tape_ = l[i - 1][6:] if i else ''
    e.ok('Entrée pendant Retour arrière tenu : la ligne envoyée est celle de l\'écran, sans effacement après', bool(i) and l[i - 1].startswith('abcdXY')
         and l[i] == '[abcd%s]' % tape_ and 2 <= len(tape_) < 14, str(l[:10]))
    e.echap(30)
    e.ok('Échap : l\'invite revient', e.attendre_invite(200).ok)
    return e


SCENARIOS = [S95a_page_haut, S95b_anneau, S96a_tab, S96b_tab_bord, S97a_ls_cat, S97b_cp_mv_wc_grep, S98a_rm, S98b_rm_script, S98c_cp_mv, S99_fleches, S99b_melange, S99c_tab_marge, S99d_touches]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noyau', default=os.path.join(T.IRCH, 'build', 'os', 'IRCHYS.IMX'))
    ap.add_argument('--apps', default=T.CFG['apps'])
    ap.add_argument('noms', nargs='*')
    a = ap.parse_args()
    T.CFG['apps'] = os.path.abspath(a.apps)
    if not BA.CA.principal_verifie():
        return 2
    os.makedirs(T.SORTIE, exist_ok=True)
    T.compiler_essais()
    ok = tot = 0
    echecs = []
    for f in SCENARIOS:
        if a.noms and not any(f.__name__.startswith(x) for x in a.noms):
            continue
        print('== %s : %s' % (f.__name__, f.__doc__.split('\n')[0]), flush=True)
        try:
            e = f(os.path.abspath(a.noyau))
            e.fin()
            res = e.res
        except S8.Bloque as ex:
            res = [(False, 'scénario bloqué', str(ex))]
        except Exception as ex:      # noqa: BLE001
            traceback.print_exc()
            res = [(False, 'exception', str(ex))]
        tot += len(res)
        ok += sum(1 for r in res if r[0])
        echecs += ['[%s] %s : %s' % (f.__name__, r[1], str(r[2])[:700]) for r in res if not r[0]]
    for t in echecs:
        print('   ECHEC %s' % t)
    print('== bilan : %d / %d cas OK' % (ok, tot))
    return 1 if echecs else 0


if __name__ == '__main__':
    sys.exit(main())
