"""emu.py : Irchystem dans l'émulateur d'IM-1 (cœur en C im1rapide, nouveau cœur : ISA v1.2, caches, exécution en
SDRAM ; carte graphique de l'étape 10 ; carte SD en image FAT32 ; le VRAI moniteur, « RUN IRCHYS.IMX » tapé sur l'UART).

    m = Machine('build/os/irchys.img')      # démarre le moniteur, tape RUN IRCHYS.IMX
    m.images(30)                             # 30 images (1/60 s chacune)
    m.souris(dx, dy, boutons) ; m.touche(code) ; m.png('build/os/x.png')

Mesures : m.carte_ms (temps du moteur de la carte par image, en ms, entre deux SWAP), m.mots (mots écrits dans GFX_CMD)."""
import os, sys
sys.dont_write_bytecode = True
RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IM1 = os.environ.get('IM1_DIR', os.path.join(RACINE, 'build', 'im1k'))
sys.path.insert(0, os.path.join(IM1, 'outils'))
sys.path.insert(0, os.path.join(RACINE, 'tests', 'os'))
import carte as CA                                # IM1_CARTE : la carte émulée (défaut : étape 10)
import im1emu, im1rapide, gfx_card
from fs_test_util import load_card, dump_card

IMAGE_CYCLES = 25_200_000 // 60


class Mesure:
    """Temps du moteur de la carte, commande par commande (on enveloppe GfxCard._run, sans rien y changer)."""

    def __init__(self, carte):
        self.carte = carte
        self.occupe = 0.0              # cycles CPU où le moteur travaille, depuis le dernier SWAP
        self.mots = 0
        self.images = []               # (occupé en cycles, mots) de chaque image, au SWAP
        orig = carte._run

        def run(start, words):
            orig(start, words)
            self.mots += len(words)
            if words[0] >> 8 == 0x07:
                t_dec = carte.swap_log[-1][2]
                self.occupe += t_dec - start
                self.images.append((self.occupe, self.mots))
                self.occupe = 0.0
                self.mots = 0
            else:
                self.occupe += carte.eng_t - start
        carte._run = run


class Machine:
    def __init__(self, img, moniteur=None, etape=None, lancer=True):
        self.img = img
        self.sd = im1emu.SDCard(load_card(img))
        self.carte = CA.spec(etape)                  # None : IM1_CARTE ; 9 ou 10 : ce que le banc exige
        self.gfx = CA.fabriquer(im1rapide.GfxCardRapide, etape, p720=True)
        self.mesure = Mesure(self.gfx)
        mon = moniteur or os.path.join(IM1, 'monitor_uart.hex')
        self.s = im1rapide.SessionRapide(mon, self.sd, gfx=self.gfx, timing='nouveau')
        self.cpu = self.s.cpu
        self.cpu.regler_coeur('nouveau')
        self.cpu.souris(0, 0, 0)       # souris branchée
        self.uart_vu = 0
        if lancer:
            self.cpu.uart_rx.extend(b'RUN IRCHYS.IMX\r')

    def cycles(self, n):
        try:
            self.cpu.run(1 << 40, self.cpu.cycles + n)
        except im1emu.Halt as e:
            raise RuntimeError(f'HALT : {e}\n{self.cpu.dump_state()}')

    def images(self, n=1):
        self.cycles(n * IMAGE_CYCLES)

    def ms(self, t):
        self.cycles(int(t * 25_200))

    def souris(self, dx, dy, b=0):
        """Un rapport de souris ; les grands déplacements sont coupés en rapports de 127 au plus."""
        while True:
            x = max(-127, min(127, dx)); y = max(-127, min(127, dy))
            self.cpu.souris(x, y, b)
            dx -= x; dy -= y
            if not dx and not dy:
                return

    def touche(self, code, mods=()):
        for m in mods:
            self.cpu.touche(m, True)
        self.cpu.touche(code, True)
        self.cpu.touche(code, False)
        for m in mods:
            self.cpu.touche(m, False)

    def uart(self):
        t = bytes(self.cpu.uart_tx[self.uart_vu:]).decode('latin-1')
        self.uart_vu = len(self.cpu.uart_tx)
        return t

    def png(self, chemin):
        self.gfx.save_png(chemin, self.cpu.cycles)

    def ecran(self):
        return self.gfx.screen(self.cpu.cycles)

    def pc(self):
        return self.cpu.pc


def symboles(chemin):
    """Les étiquettes d'un fichier .sym d'as (« ADRESSE nom » par ligne)."""
    s = {}
    for l in open(chemin):
        p = l.split()
        if len(p) == 2:
            try:
                s[p[1]] = int(p[0], 16)
            except ValueError:
                pass
    return s


def lit(m, sym, nom, n=None):
    """Variable du noyau (signée sur 16 bits) ; n : un tableau de n mots."""
    a = sym['_' + nom]
    v = [(m.cpu.mem[a + i] ^ 0x8000) - 0x8000 for i in range(n or 1)]
    return v if n else v[0]
