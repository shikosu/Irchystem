#!/usr/bin/env python3
"""test_modeles8t.py : essai des modèles de modeles8t.py contre les exemples écrits dans le contrat 08 (§4.1, §4.2, §4.5) : python3 -m unittest test_modeles8t (ou le lancer tel quel)."""
import unittest

import modeles8t as M


class TestModeles(unittest.TestCase):
    def test_hexdump_exemple_du_contrat(self):
        l = M.hexdump_modele(b'Hello Irchystem\n').decode()
        self.assertEqual(l, '000000  48 65 6C 6C 6F 20 49 72 63 68 79 73 74 65 6D 0A  Hello Irchystem.\n')
        self.assertEqual(len(l.rstrip('\n')), 73)                         # « 73 colonnes tout juste »

    def test_hexdump_alignement_derniere_ligne(self):
        l = M.hexdump_modele(b'A')
        self.assertEqual(l.decode(), '000000  41' + ' ' * 45 + '  A\n')
        self.assertEqual(M.hexdump_modele(b''), b'')
        self.assertEqual(M.hexdump_modele(bytes(range(256)) + bytes(44), 20).count(b'\n'), 2)
        self.assertTrue(M.hexdump_modele(bytes(40)).decode().split('\n')[2].startswith('000020  00 '))

    def test_ls_exemple_du_contrat(self):
        l = M.ls_court([('PROJETS', True, 0), ('VAGUE.IRX', False, 3970)])
        self.assertEqual(l, ['PROJETS/     <DOS>   VAGUE.IRX     3970'])
        self.assertEqual(M.ls_court([('A', False, 70001)]), ['A            65535'])
        self.assertEqual(M.ls_long([('A', False, 70001), ('S', True, 0)]), ['A' + ' ' * 17 + '70001', 'S' + ' ' * 13 + '<dossier>'])

    def test_ps_exemple_du_contrat(self):
        self.assertEqual(M.ligne_ps(0, 'BUREAUX.IRX', 1, 520, 4, -1), '  0  BUREAUX.IRX    1   520   0:04')
        self.assertEqual(M.ligne_ps(3, 'TERMINAL.IRX', 1, 6012, 31, -1, True), '* 3  TERMINAL.IRX   1  6012   0:31')
        self.assertEqual(M.ligne_ps(5, 'BONJOUR.IRX', 0, 230, 0, 3), '  5  BONJOUR.IRX    0   230   0:00  3')
        self.assertEqual(M.analyse_ps(['  5  BONJOUR.IRX    0   230   0:00  3', '* 3  TERMINAL.IRX   1  6012   0:31'])[0], (False, 5, 'BONJOUR.IRX', 0, 230, 0, 0, 3))

    def test_mem_exemple_du_contrat(self):
        t = [11, 13, 2088704 // 64, 2088704 // 64, 2310]
        self.assertEqual(M.mem_modele(t), ['programmes       5 sur 16', 'fenêtres         7 sur 20',
                                           'carte graphique  2088704 mots libres, plus grand morceau 2088704', 'pile du noyau    2310 mots jamais touchés'])
        self.assertEqual(M.analyse_mem(M.mem_modele(t)), (5, 7, 2088704, 2088704, 2310))

    def test_uptime_version_carte(self):
        self.assertEqual(M.analyse_uptime('14:03:22  en marche depuis 0 j 02:05:12, 5 programmes'), (14 * 3600 + 3 * 60 + 22, 0, 2 * 3600 + 5 * 60 + 12, 5))
        self.assertEqual(M.version_modele(0x802), 'Irchystem 0.8, noyau 0802, Terminal 0.8')
        self.assertEqual(M.carte_modele(3), 'carte graphique : v2 avec LINE_V (carte() = 3)')
        self.assertEqual(M.carte_modele(0), 'carte graphique : étape 9 (carte() = 0)')

    def test_wc_head_tail(self):
        d = b'un deux\ttrois\r\nquatre\n\ncinq'
        self.assertEqual(M.wc_ligne('F', d), '      3       5      %d F' % len(d))
        self.assertEqual(M.head_modele(d, 2), b'un deux\ttrois\r\nquatre\n')
        self.assertEqual(M.tail_modele(d, 2), b'\ncinq\n')                         # la dernière ligne sans LF compte
        self.assertEqual(M.tail_modele(d, 0), b'')
        self.assertEqual(M.tail_modele(d, 99), M.head_modele(d, 99))
        self.assertEqual(M.wc_sortie([('A', b'a\n'), ('B', b'b c\n')])[-1], '      2       3       6 total')

    def test_grep(self):
        d = b'Alpha\nbeta\nALPHA beta\n' + b'x' * 198 + b'abc\n'
        self.assertEqual(M.grep_modele([('F', d)], b'alpha', i=True, n=True), (b'1:Alpha\n3:ALPHA beta\n', 0))
        self.assertEqual(M.grep_modele([('F', d)], b'alpha'), (b'', 1))
        self.assertEqual(M.grep_modele([('F', d)], b'abc'), (b'', 1))                  # au-delà de 200 caractères : pas comparé
        self.assertEqual(M.grep_modele([('F', d), ('G', b'beta\n')], b'beta', c=True), (b'F:2\nG:1\n', 0))
        self.assertEqual(M.grep_modele([('F', b'a\nb\n')], b'a', v=True), (b'b\n', 0))
        self.assertEqual(M.grep_modele([('F', 'É\né\n'.encode('latin-1'))], 'é'.encode('latin-1'), i=True, c=True), (b'2\n', 0))

    def test_aide(self):
        t = '@ls\nuns\n\ndeux\n@cat\ntrois\n'
        self.assertEqual(M.aide_section(t, 'ls'), ['uns', '', 'deux'])
        self.assertEqual(M.aide_section(t, 'cat'), ['trois'])
        self.assertIsNone(M.aide_section(t, 'zzz'))

    def test_ecran(self):
        self.assertEqual(M.ecran(b'a\n\nb  \n'), ['a', '', 'b'])
        self.assertEqual(M.ecran(b'x' * 100 + b'\n'), ['x' * 73, 'x' * 27])


if __name__ == '__main__':
    unittest.main()
