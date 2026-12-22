#!/usr/bin/env python3
"""test_modeles8d.py : les essais des modèles et des oracles de modeles8d.py, SANS émulateur (« lancer8d.sh --essais ») :
  1. le lecteur direct d'image (Image) donne le même arbre que mdir, sur une image faite par mtools ; « . » et « .. » justes, aucun cluster perdu, fsck propre ;
  2. des MUTANTS de carte (un « .. » faux, un cluster perdu, deux fichiers qui se croisent, une taille fausse, deux FAT différentes) sont tous vus par les oracles ;
  3. normaliser() : les règles du §6.2 ;
  4. ModeleFS contre mtools : des suites d'opérations au hasard donnent le même arbre dans le modèle et sur l'image (et le même succès / échec) ;
  5. presque_pleine() : exactement N clusters libres, et le moniteur n'aurait plus de place ;
  6. l'invite (T3) et la longueur de ligne permise."""
import os
import struct
import sys
import tempfile
import unittest

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import modeles8d as M    # noqa: E402
import sdcard8 as SD8    # noqa: E402

TMP = tempfile.mkdtemp(prefix='t8d_')


def img_exemple(nom='ex.img', spc=1):
    ent = [('d', 'A'), ('d', 'A/B'), ('d', 'A/B/C'), ('d', 'P'), ('f', 'A/X.C', b'int main() {}\n'), ('f', 'A/B/Y.TXT', SD8.donnees_motif(5000)),
           ('f', 'GROS.BIN', SD8.donnees_motif(70000)), ('f', 'P/Q.TXT', b'q\n'), ('f', 'VIDE.TXT', b'')]
    return SD8.creer(os.path.join(TMP, nom), ent, spc=spc, size_mb=8)


def patch(chemin, dec, octets):
    with open(chemin, 'r+b') as fh:
        fh.seek(dec)
        fh.write(octets)


class TestLecteur(unittest.TestCase):
    def test_arbre_comme_mdir(self):
        ch = img_exemple()
        img = M.Image(ch)
        a = img.arbre()
        self.assertEqual(sorted(a), ['/', '/A', '/A/B', '/A/B/C', '/A/B/Y.TXT', '/A/X.C', '/GROS.BIN', '/P', '/P/Q.TXT', '/VIDE.TXT'])
        for dossier, pref in (('', '/'), ('A', '/A/'), ('A/B', '/A/B/'), ('P', '/P/')):
            for nom, est_d, taille in SD8.mdir(ch, dossier):
                v = a[pref + nom]
                self.assertEqual(v[0], 'd' if est_d else 'f', nom)
                if not est_d:
                    self.assertEqual(v[1], taille, nom)
        self.assertEqual(img.contenu('/A/B/Y.TXT'), SD8.mtype(ch, 'A/B/Y.TXT'))
        self.assertEqual(img.contenu('/GROS.BIN'), SD8.mtype(ch, 'GROS.BIN'))
        self.assertEqual(img.contenu('/VIDE.TXT'), b'')
        self.assertIsNone(img.contenu('/ABSENT'))

    def test_image_saine(self):
        for spc in (1, 8):
            ch = img_exemple('sain%d.img' % spc, spc)
            img = M.Image(ch)
            self.assertEqual(M.verifier_points(img), [])
            self.assertEqual(M.verifier_chaines(img), [])
            f, rc, txt = M.verifier(ch)
            self.assertEqual((f, rc), ([], 0), txt)

    def test_libres(self):
        ch = img_exemple()
        self.assertEqual(M.Image(ch).libres(), SD8.fat_info(ch)[0])


class TestMutants(unittest.TestCase):
    def setUp(self):
        self.ch = img_exemple('mut.img')
        self.img = M.Image(self.ch)

    def entree_off(self, chemin):
        """Le décalage (dans l'image) de l'entrée de dossier `chemin`."""
        img = self.img
        parent, _, nom = chemin.upper().rpartition('/')
        p = img.arbre()[parent or '/']
        for cc in img.chaine(p[1]):
            b = img.octets_cluster(cc)
            base = (img.debut_donnees + (cc - 2) * img.spc) * img.bps
            for i in range(0, len(b), 32):
                if b[i] and b[i] != 0xE5 and b[i + 11] != 0x0F and M.nom83(b[i:i + 11]) == nom:
                    return base + i
        raise KeyError(chemin)

    def test_point_point_faux(self):
        c = self.img.arbre()['/A/B'][1]
        o = (self.img.debut_donnees + (c - 2) * self.img.spc) * self.img.bps + 32      # l'entrée « .. » de /A/B
        patch(self.ch, o + 26, struct.pack('<H', 0))                                     # « .. » = 0 : la racine (faux : le parent est /A)
        f = M.verifier_points(M.Image(self.ch))
        self.assertTrue(any('/A/B' in x and '..' in x for x in f), f)

    def test_point_faux(self):
        c = self.img.arbre()['/A'][1]
        o = (self.img.debut_donnees + (c - 2) * self.img.spc) * self.img.bps
        patch(self.ch, o + 26, struct.pack('<H', c + 1))
        self.assertTrue(M.verifier_points(M.Image(self.ch)))

    def test_parent_racine_doit_etre_zero(self):
        c = self.img.arbre()['/A'][1]
        o = (self.img.debut_donnees + (c - 2) * self.img.spc) * self.img.bps + 32
        patch(self.ch, o + 26, struct.pack('<H', self.img.racine))                       # « .. » = la racine : faux (0 attendu)
        self.assertTrue(M.verifier_points(M.Image(self.ch)))

    def test_cluster_perdu(self):
        img = self.img
        libre = next(c for c in range(2, img.nclusters + 2) if img.fat(c) == 0)
        for n in range(img.nfat):
            patch(self.ch, (img.reserves + n * img.fatlen) * img.bps + 4 * libre, struct.pack('<I', 0x0FFFFFFF))
        f = M.verifier_chaines(M.Image(self.ch))
        self.assertTrue(any('PERDU' in x for x in f), f)
        self.assertEqual(M.Image(self.ch).libres(), img.libres() - 1)

    def test_croisement(self):
        img = self.img
        a = img.arbre()
        c1, c2 = a['/A/B/Y.TXT'][2], a['/P/Q.TXT'][2]
        o = self.entree_off('/P/Q.TXT')
        patch(self.ch, o + 26, struct.pack('<H', c1 & 0xFFFF))
        f = M.verifier_chaines(M.Image(self.ch))
        self.assertTrue(any('croisement' in x for x in f), f)
        self.assertTrue(any('PERDU' in x for x in f), f)                                  # et l'ancien cluster de Q.TXT est perdu

    def test_taille_fausse(self):
        o = self.entree_off('/A/B/Y.TXT')
        patch(self.ch, o + 28, struct.pack('<I', 9000))
        f = M.verifier_chaines(M.Image(self.ch))
        self.assertTrue(any('Y.TXT' in x and 'chaîne' in x for x in f), f)

    def test_deux_fat_differentes(self):
        img = self.img
        patch(self.ch, (img.reserves + img.fatlen) * img.bps + 4 * (img.nclusters - 3), struct.pack('<I', 5))
        f = M.verifier_chaines(M.Image(self.ch))
        self.assertTrue(any('FAT 1 et FAT 2' in x for x in f), f)

    def test_chaine_en_boucle(self):
        img = self.img
        c = img.arbre()['/A/B/Y.TXT'][2]
        for n in range(img.nfat):
            patch(self.ch, (img.reserves + n * img.fatlen) * img.bps + 4 * c, struct.pack('<I', c))
        f = M.verifier_chaines(M.Image(self.ch))
        self.assertTrue(any('boucle' in x for x in f), f)


class TestChemins(unittest.TestCase):
    def test_normaliser(self):
        N = M.normaliser
        self.assertEqual(N('/'), (0, '/'))
        self.assertEqual(N('/a/b'), (0, '/A/B'))
        self.assertEqual(N('a', '/P'), (0, '/P/A'))
        self.assertEqual(N('..', '/P/Q'), (0, '/P'))
        self.assertEqual(N('..', '/'), (0, '/'))
        self.assertEqual(N('/..'), (0, '/'))
        self.assertEqual(N('A/B/../B/.'), (0, '/A/B'))
        self.assertEqual(N('A//B/'), (0, '/A/B'))
        self.assertEqual(N('', '/X'), (0, '/X'))
        self.assertEqual(N('/A/B/C/D/E/F/G/H'), (0, '/A/B/C/D/E/F/G/H'))
        self.assertEqual(N('/A/B/C/D/E/F/G/H/I'), (-6, None))                    # 9 niveaux
        self.assertEqual(N('/' + 'A' * 8 + '/' + 'B' * 8 + '/' + 'C' * 8 + '/' + 'D' * 8 + '/' + 'E' * 8 + '/' + 'F' * 7 + '/G'), (0, '/' + '/'.join(['A' * 8, 'B' * 8, 'C' * 8, 'D' * 8, 'E' * 8, 'F' * 7, 'G'])))
        self.assertEqual(N('/' + '/'.join(['AAAAAAAA'] * 7 + ['X'])), (-6, None))   # 64 caractères
        self.assertEqual(N('TROPLONGNOM'), (-6, None))
        self.assertEqual(N('A.TXTX'), (-6, None))
        self.assertEqual(N('A B'), (-6, None))
        self.assertEqual(N('A*B'), (-6, None))
        self.assertEqual(N('A.B.C'), (-6, None))
        self.assertEqual(N('X.IRX'), (0, '/X.IRX'))

    def test_invite(self):
        self.assertEqual(M.invite('/'), 'irchystem>')
        self.assertEqual(M.invite('/A/B/C/D'), 'irchystem /A/B/C/D>')
        self.assertEqual(M.longueur_ligne_permise('/'), 60)
        self.assertEqual(M.longueur_ligne_permise('/A/B/C/D'), 52)                 # T3 : « 52 caractères dans /A/B/C/D »
        self.assertEqual(M.longueur_ligne_permise('/A'), 58)


class TestModeleContreMtools(unittest.TestCase):
    def rejouer(self, graine, n=70):
        ch = SD8.creer(os.path.join(TMP, 'alea%d.img' % graine), [], spc=1, size_mb=8)
        m = M.ModeleFS()
        cwd = '/'
        faits = 0
        for k, (op, args) in enumerate(M.suite_alea(graine, n)):
            if op == 'cd':
                codes, nouveau = m.cd(args[0], cwd)
                if codes == {0}:
                    cwd = nouveau
                continue
            if op == 'mkdir':
                codes = m.mkdir(args[0], cwd)
            elif op == 'rmdir':
                codes = m.rmdir(args[0], cwd)
            elif op == 'rm':
                codes = m.supprimer(args[0], cwd)
            elif op == 'creer':
                codes = m.creer(args[0], args[1], cwd)
            else:
                codes = m.renommer(args[0], args[1], cwd)
            avant = M.plat_image(M.Image(ch))
            etat = {k2: dict(v) if isinstance(v, dict) else v for k2, v in m.racine.items()}
            ok = M.appliquer_mtools(ch, op, args, cwd)
            apres = M.plat_image(M.Image(ch))
            if codes == {0}:
                self.assertTrue(ok, 'graine %d, op %d : %s %r dans %s : le modèle dit réussi, mtools refuse' % (graine, k, op, args, cwd))
                faits += 1
            elif 0 not in codes:
                self.assertFalse(ok and apres != avant, 'graine %d, op %d : %s %r dans %s : le modèle dit %s, mtools a changé la carte' % (graine, k, op, args, cwd, codes))
                if not ok:
                    self.assertEqual(apres, avant)
            if op == 'creer' and 0 in codes:                      # le modèle garde la taille ; mtools aussi
                pass
            self.assertEqual(M.plat_image(M.Image(ch)), m.plat(), 'graine %d, op %d : %s %r dans %s' % (graine, k, op, args, cwd))
            del etat
        self.assertGreater(faits, 5)
        f, rc, txt = M.verifier(ch)
        self.assertEqual((f, rc), ([], 0), txt)
        return faits

    def test_rejeux(self):
        total = 0
        for g in (1, 2, 3, 4, 5):
            total += self.rejouer(g)
        self.assertGreater(total, 60)


class TestPresquePleine(unittest.TestCase):
    def test_n_clusters(self):
        for n, spc in ((0, 1), (1, 1), (4, 1), (7, 2), (3, 8)):
            ch = os.path.join(TMP, 'pp%d_%d.img' % (n, spc))
            r = M.presque_pleine(ch, [('f', 'OLD.TXT', M.remplir_octets(1500)), ('d', 'D')], n, spc=spc, size_mb=8)
            self.assertEqual(r, n)
            img = M.Image(ch)
            self.assertEqual(img.libres(), n)
            self.assertEqual(M.verifier_chaines(img), [])
            rc, txt = SD8.fsck(ch)
            self.assertEqual(rc, 0, txt)
            self.assertEqual(SD8.mtype(ch, 'OLD.TXT'), M.remplir_octets(1500))

    def test_contenu_lisible(self):
        b = M.remplir_octets(1500)
        self.assertEqual(len(b), 1500)
        self.assertNotIn(13, b)
        self.assertNotIn(0, b)
        self.assertTrue(b.endswith(b'\n'))


class TestMessages(unittest.TestCase):
    def test_messages(self):
        self.assertEqual(M.message('A', -3), "A : ce n'est pas un dossier")
        self.assertEqual(M.message('ABSENT', -1, dossier=True), 'ABSENT : dossier introuvable')
        self.assertEqual(M.message('X', -7), 'X : carte pleine')


class TestAmbigu(unittest.TestCase):
    def test_ambigu(self):
        m = M.ModeleFS()
        m.racine = {'A': {'B': {}}, 'F.TXT': 3}
        for ch, att in (('/A/B', False), ('/A/B/..', False), ('/A/../A', False), ('/F.TXT/..', True), ('/F.TXT/X', False), ('/ABSENT/../A', True),
                        ('/A/ABSENT', False), ('/A/ABSENT/..', True), ('/A/ABSENT/../B', True), ('B', False)):
            self.assertEqual(m.ambigu(ch, '/A'), att, ch)


if __name__ == '__main__':
    unittest.main(verbosity=1)
