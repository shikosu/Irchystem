#!/usr/bin/env python3
"""test_modeles8e.py : essai de modeles8e.py (l'OCR de l'éditeur sur un écran dessiné avec le moteur du modèle de la carte, le modèle du texte, la comparaison) :
python3 -m unittest test_modeles8e (ou le lancer tel quel)."""
import unittest

import modeles8e as M


def ocr(lignes, curseur, gauche, droite, **kw):
    return M.lire_zone(M.zone_editeur(lignes, curseur, gauche, droite, **kw))


class TestOCR(unittest.TestCase):
    def test_texte_curseur_etat(self):
        L = ['int main() {', '    return 0;', '}', 'Étoile é à ç ù']
        o = ocr(L, (1, 4), 'A.C  ligne 2/4  col 5', 'enregistré : 4 lignes')
        self.assertEqual(o['lignes'][:4], [M.canon(x) for x in L])
        self.assertEqual(o['curseurs'], [(1, 4)])
        self.assertEqual(o['anom'], [])
        self.assertEqual(o['etat']['nom'], 'A.C')
        self.assertEqual((o['etat']['ligne'], o['etat']['total'], o['etat']['col']), (2, 4, 5))
        self.assertEqual(o['etat']['msg'], 'enregistré : 4 lignes')

    def test_curseur_sur_fin_de_ligne_et_sur_espace(self):
        o = ocr(['abc'], (0, 3), 'X  ligne 1/1  col 4', '')
        self.assertEqual(o['curseurs'], [(0, 3)])
        self.assertEqual(o['lignes'][0], 'abc')
        o = ocr(['a bc'], (0, 1), 'X  ligne 1/1  col 2', '')
        self.assertEqual((o['curseurs'], o['lignes'][0]), ([(0, 1)], 'a bc'))
        o = ocr(['gqy_|'], (0, 1), 'X  ligne 1/1  col 2', '')
        self.assertEqual((o['curseurs'], o['lignes'][0]), ([(0, 1)], 'gqy_|'))

    def test_curseur_dans_les_coins(self):
        for (l, c) in ((0, 0), (29, 79), (0, 79), (29, 0)):
            o = ocr(['x' * 80] * 30, (l, c), 'X  ligne 1/1  col 1', '')
            self.assertEqual(o['curseurs'], [(l, c)])
            self.assertEqual(o['lignes'], ['x' * 80] * 30)

    def test_etat_sans_message_et_message_long(self):
        o = ocr([''], (0, 0), 'LUNE.C  ligne 376/376  col 169', '')
        self.assertEqual((o['etat']['nom'], o['etat']['ligne'], o['etat']['col'], o['etat']['msg']), ('LUNE.C', 376, 169, ''))
        o = ocr([''], (0, 0), 'X  ligne 1/1  col 1', 'Enregistrer ? o / n / Échap')
        self.assertEqual(o['etat']['msg'], 'Enregistrer ? o / n / Échap')

    def test_etat_message_sur_une_autre_grille(self):
        o = ocr([''], (0, 0), 'X.C  ligne 1/1  col 1', 'nouveau fichier', x_droite=648 - 8 * 15 - 3)
        self.assertEqual(o['etat']['nom'], 'X.C')
        self.assertEqual(o['etat']['msg'], 'nouveau fichier')

    def test_etat_sans_nom(self):
        o = ocr([''], None, 'il manque le nom du fichier', '')
        self.assertIsNone(o['etat']['nom'])
        self.assertEqual(o['etat']['msg'], 'il manque le nom du fichier')

    def test_bande(self):
        z = M.zone_editeur(['a'], (0, 0), 'X  ligne 1/1  col 1', 'ok')
        self.assertTrue(M.bande_ok(z)[0], M.bande_ok(z))


class TestFichier(unittest.TestCase):
    def test_lire_fichier(self):
        self.assertEqual(M.lire_fichier(b'a\r\nb\r\n\r\nc'), ['a', 'b', '', 'c'])
        self.assertEqual(M.lire_fichier(b'a\n\n'), ['a', ''])
        self.assertEqual(M.lire_fichier(b''), [])
        self.assertEqual(M.lire_fichier(b'\n'), [''])
        self.assertEqual(M.octets_enregistres(['a', 'b', '', 'c']), b'a\nb\n\nc\n')

    def test_trop_grand(self):
        self.assertIsNone(M.trop_grand(b'x\n' * 416))
        self.assertEqual(M.trop_grand(b'x\n' * 417), 417)
        self.assertIsNone(M.trop_grand(b'x' * 255))
        self.assertEqual(M.trop_grand(b'a\nb\n' + b'x' * 256 + b'\n'), 3)
        self.assertIsNone(M.trop_grand((b'x' * 255 + b'\r\n') * 3))


class TestModele(unittest.TestCase):
    def test_entree_retrait_et_colle(self):
        m = M.Ed('A', ['  abc', 'x'])
        m.poser(0, 4)
        m.entree()
        self.assertEqual((m.lignes, m.l, m.c), (['  ab', '  c', 'x'], 1, 2))
        m.retour()
        m.retour()
        m.retour()
        self.assertEqual((m.lignes, m.l, m.c), (['  abc', 'x'], 0, 4))
        m = M.Ed('A', ['ab', 'cd'])
        m.poser(0, 2)
        m.suppr()
        self.assertEqual((m.lignes, m.l, m.c), (['abcd'], 0, 2))

    def test_decalage_40(self):
        m = M.Ed('A', ['x' * 200])
        for k in range(79):
            m.droite()
        self.assertEqual((m.c, m.hs), (79, 0))
        m.droite()
        self.assertEqual((m.c, m.hs), (80, 40))
        m.poser(0, 119)
        self.assertEqual(m.hs, 40)
        m.droite()
        self.assertEqual((m.c, m.hs), (120, 80))
        m.poser(0, 79)
        self.assertEqual(m.hs, 40)
        m.poser(0, 39)
        self.assertEqual(m.hs, 0)
        m.fin()
        self.assertEqual((m.c, m.hs), (200, 160))
        m.debut()
        self.assertEqual((m.c, m.hs), (0, 0))

    def test_presse_papiers(self):
        m = M.Ed('A', ['1', '2', '3', '4'])
        m.ctrl_k()
        m.ctrl_k()
        m.ctrl_k()
        self.assertEqual((m.lignes, m.clip), (['4'], ['1', '2', '3']))
        m.ctrl_v()
        self.assertEqual(m.lignes, ['1', '2', '3', '4'])
        m.ctrl_c()
        self.assertEqual(m.clip, ['4'])
        m = M.Ed('A', [str(i) for i in range(40)])
        for i in range(35):
            m.ctrl_k()
        self.assertEqual(len(m.clip), 32)

    def test_comparer(self):
        m = M.Ed('A.C', ['  ab', 'c'])
        m.poser(1, 1)
        z = M.zone_editeur(['  ab', 'c'], (1, 1), 'A.C  ligne 2/2  col 2', 'ok')
        ok, det, vu = M.comparer(M.lire_zone(z), m)
        self.assertTrue(ok, det)
        self.assertEqual(vu['base'], 1)
        z = M.zone_editeur(['  ab', 'c'], (1, 1), 'A.C  ligne 2/2  col 1', 'ok')
        ok, det, vu = M.comparer(M.lire_zone(z), m)
        self.assertTrue(ok, det)
        self.assertEqual(vu['base'], 0)
        ok, det, vu = M.comparer(M.lire_zone(z), m, base=1)
        self.assertFalse(ok)
        z = M.zone_editeur(['  ab', 'X'], (1, 1), 'A.C  ligne 2/2  col 2', 'ok')
        ok, det, vu = M.comparer(M.lire_zone(z), m)
        self.assertFalse(ok)
        self.assertIn('attendu', det)

    def test_comparer_defilement_et_decalage(self):
        L = ['l%d' % i for i in range(100)]
        m = M.Ed('A.C', L)
        m.poser(60, 0)
        z = M.zone_editeur(L[40:70], (20, 0), 'A.C  ligne 61/100  col 1', '')
        ok, det, vu = M.comparer(M.lire_zone(z), m)
        self.assertTrue(ok, det)
        self.assertEqual(vu['top'], 40)
        long = ['y' * 150]
        m = M.Ed('A.C', long)
        m.poser(0, 100)
        self.assertEqual(m.hs, 40)
        z = M.zone_editeur([long[0][40:120]], (0, 60), 'A.C  ligne 1/1  col 101', '')
        ok, det, vu = M.comparer(M.lire_zone(z), m, hs_strict=True)
        self.assertTrue(ok, det)
        self.assertEqual(vu['hs'], 40)
        z = M.zone_editeur([long[0][0:80]], (0, 79), 'A.C  ligne 1/1  col 101', '')
        ok, det, vu = M.comparer(M.lire_zone(z), m)
        self.assertFalse(ok)


if __name__ == '__main__':
    unittest.main()
