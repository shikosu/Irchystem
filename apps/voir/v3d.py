#!/usr/bin/env python3
"""v3d.py objet.glb|objet.obj SORTIE.V3D [--triangles N] [--lisse] [--sans MOT] : prépare un objet 3D pour VOIR.IRX (rapport 25).

  --triangles N   réduit l'objet à N triangles environ (1000, 2000, 4000...) ; sans cette option, il garde tous les siens
  --lisse         dégradé sur les triangles (Gouraud) ; sinon, à facettes
  --sans MOT      ignore les matériaux dont le nom contient MOT (peut servir plusieurs fois)

Il faut numpy et Pillow. Le fichier .V3D : des mots de 16 bits, poids fort d'abord.
  0-1   0x5633 0x4401 : « V3D », puis la version (1)
  2-3   n, le nombre de mots de la liste (fort, faible)
  4     le nombre de triangles
  5     SET_STATE : 3 à facettes, 7 dégradé
  6-13  la liste en 8 morceaux au plus, pour CALL : leurs longueurs, 0 après le dernier. Une coupure ne tombe jamais dans une commande.
  14    la somme des mots de la liste, modulo 65 536
  15    0
  16-   la liste : seulement des VERTEX (0x13, 5 mots) et des TRI (0x14, 2 mots)"""
import argparse
import collections
import heapq
import io
import json
import os
import re
import struct
import sys

import numpy as np

R = 13000                                    # le point le plus loin du centre, en unités de la carte
LUM = np.array([.35, .5, .79])               # la lumière, fixée à l'objet : un peu à droite, en haut, devant
MAXMOTS, MAXTRI, MORCEAU = 306000, 30000, 60000
COULEURS = dict(vert=(154, 225, 164), gris=(215, 215, 219), rouge=(235, 118, 118), bleu=(123, 174, 245), jaune=(245, 235, 113),
                orange=(245, 174, 82), peau=(234, 199, 186))      # celles du modeleur, face en pleine lumière


def arret(m):
    sys.exit('v3d : ' + m)


# ---- lire -------------------------------------------------------------------------------------------------------------------------

def lineaire(c): return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def srgb(c): return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - .055)


def lit_glb(nom):
    """rend P (n, 3, 3), C (n, 3) de 0 à 255, M (n) : les coins, la couleur moyenne, le matériau de chaque triangle"""
    from PIL import Image
    d = open(nom, 'rb').read()
    if d[:4] != b'glTF' or struct.unpack('<I', d[4:8])[0] != 2:
        arret('ce fichier n\'est pas un .glb (glTF 2)')
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + n])
    B = d[28 + n:]
    if [e for e in j.get('extensionsRequired', []) if 'draco' in e or 'meshopt' in e]:
        arret('géométrie compressée (%s) : la réenregistrer sans compression, avec Blender par exemple' % ', '.join(j['extensionsRequired']))
    T = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    K = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)

    def acc(i):
        a = j['accessors'][i]
        if 'sparse' in a or 'bufferView' not in a:
            arret('accesseur creux : pas prévu')
        v = j['bufferViews'][a['bufferView']]
        t = np.dtype(T[a['componentType']])
        k = K[a['type']]
        o, s = v.get('byteOffset', 0) + a.get('byteOffset', 0), v.get('byteStride', 0) or t.itemsize * k
        r = np.lib.stride_tricks.as_strided(np.frombuffer(B, np.uint8, s * (a['count'] - 1) + t.itemsize * k, o), (a['count'], t.itemsize * k), (s, 1))
        r = r.copy().view(t).reshape(a['count'], k)
        return r / np.iinfo(t).max if a.get('normalized') else r

    images = {}

    def image(i):
        if i not in images:
            m = j['images'][i]
            if 'bufferView' not in m:
                arret('texture hors du fichier : pas prévu')
            v = j['bufferViews'][m['bufferView']]
            o = v.get('byteOffset', 0)
            images[i] = np.asarray(Image.open(io.BytesIO(B[o:o + v['byteLength']])).convert('RGBA')) / 255.
        return images[i]

    def locale(q):
        if 'matrix' in q:
            return np.array(q['matrix'], float).reshape(4, 4).T
        x, y, z, w = q.get('rotation', (0, 0, 0, 1))
        m = np.eye(4)
        m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                              [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * q.get('scale', (1, 1, 1))
        m[:3, 3] = q.get('translation', (0, 0, 0))
        return m

    P, C, M = [], [], []
    poids = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [3, 3, 1], [1, 3, 3], [3, 1, 3]], float)     # sept points par triangle
    poids /= poids.sum(1)[:, None]

    def maille(q, G):
        for p in j['meshes'][q['mesh']]['primitives']:
            if p.get('mode', 4) != 4:
                continue
            pos = acc(p['attributes']['POSITION']) @ G[:3, :3].T + G[:3, 3]
            f = (acc(p['indices'])[:, 0] if 'indices' in p else np.arange(len(pos))).astype(int).reshape(-1, 3)
            mt = j['materials'][p['material']] if 'material' in p else {}
            b = mt.get('pbrMetallicRoughness', {})
            c = np.ones((len(f), len(poids), 4))
            if 'baseColorTexture' in b:
                t = b['baseColorTexture']
                im = image(j['textures'][t['index']]['source'])
                uv = np.einsum('kc,fcu->fku', poids, acc(p['attributes']['TEXCOORD_%d' % t.get('texCoord', 0)])[f])
                h, w = im.shape[:2]
                c = im[np.floor(uv[..., 1] % 1 * h).astype(int) % h, np.floor(uv[..., 0] % 1 * w).astype(int) % w]
            c = np.concatenate([lineaire(c[..., :3]), c[..., 3:]], -1) * b.get('baseColorFactor', (1, 1, 1, 1))
            if 'COLOR_0' in p['attributes']:
                v = acc(p['attributes']['COLOR_0'])
                v = np.concatenate([v, np.ones((len(v), 1))], 1) if v.shape[1] == 3 else v
                c = c * np.einsum('kc,fcu->fku', poids, v[f])
            a = c[..., 3].mean(1)
            c = srgb(c[..., :3].mean(1)) * 255
            g = a > .35 if mt.get('alphaMode', 'OPAQUE') != 'OPAQUE' else np.ones(len(f), bool)      # un voile presque invisible n'est pas gardé
            P.append(pos[f][g])
            C.append(c[g])
            M.extend([mt.get('name', 'sans nom')] * int(g.sum()))

    def noeud(i, G):
        q = j['nodes'][i]
        G = G @ locale(q)
        if 'mesh' in q:
            maille(q, np.eye(4) if 'skin' in q else G)        # une peau animée ignore la place de son noeud (glTF 2, §3.7.3.3)
        for k in q.get('children', []):
            noeud(k, G)
    s = j.get('scenes')
    for i in s[j.get('scene', 0)].get('nodes', []) if s else range(len(j.get('nodes', []))):
        noeud(i, np.eye(4))
    if not P:
        arret('aucun triangle')
    return np.concatenate(P), np.concatenate(C), np.array(M)


def en_triangles(p):
    """un polygone plan ou presque, creux ou non : par les oreilles"""
    if len(p) == 3:
        return [(0, 1, 2)]
    n = sum(np.cross(p[i] - p[0], p[(i + 1) % len(p)] - p[0]) for i in range(len(p)))
    k = np.argmax(abs(n))
    s = np.sign(n[k]) or 1
    q = np.delete(p, k, 1) * ([1, s] if k != 1 else [1, -s])
    aire = lambda a, b, c: (q[b][0] - q[a][0]) * (q[c][1] - q[a][1]) - (q[b][1] - q[a][1]) * (q[c][0] - q[a][0])
    r, reste = [], list(range(len(p)))
    while len(reste) > 3:
        for i in range(len(reste)):
            a, b, c = reste[i - 1], reste[i], reste[(i + 1) % len(reste)]
            if aire(a, b, c) > 0 and not any(aire(a, b, z) >= 0 and aire(b, c, z) >= 0 and aire(c, a, z) >= 0 for z in reste if z not in (a, b, c)):
                break
        else:
            i, a, b, c = 0, reste[-1], reste[0], reste[1]     # face tordue ou aplatie : tant pis pour cette oreille
        r.append((a, b, c))
        reste.pop(i)
    return r + [tuple(reste)]


def lit_obj(nom):
    V, P, C, M, mtl, c, m = [], [], [], [], {}, (200, 200, 200), 'sans nom'
    for no, l in enumerate(open(nom, encoding='utf-8', errors='replace'), 1):
        t = l.split('#')[0].split()
        try:
            if not t:
                continue
            if t[0] == 'v':
                V.append([float(x) for x in t[1:4]])
                if len(V[-1]) < 3:
                    raise ValueError
            elif t[0] == 'mtllib':
                q = os.path.join(os.path.dirname(nom), l.split(None, 1)[1].strip())
                if os.path.exists(q):
                    k = ''
                    for z in open(q, encoding='utf-8', errors='replace'):
                        z = z.split()
                        if z[:1] == ['newmtl']:
                            k = ' '.join(z[1:])
                        elif z[:1] == ['Kd']:
                            mtl[k] = [255 * float(x) for x in z[1:4]]
            elif t[0] == 'usemtl':
                m = ' '.join(t[1:])
                c = mtl.get(m) or COULEURS.get(m.lower().split('.')[0]) or (200, 200, 200)
            elif t[0] == 'f':
                i = [int(x.split('/')[0]) for x in t[1:]]
                if len(i) < 3 or 0 in i or max(i) > len(V) or -min(i) > len(V):
                    raise ValueError
                p = np.array([V[k - 1 if k > 0 else k] for k in i])
                for z in en_triangles(p):
                    P.append(p[list(z)])
                    C.append(c)
                    M.append(m)
        except (ValueError, IndexError):
            arret('%s, ligne %d : illisible' % (nom, no))
    if not P:
        arret('aucune face')
    return np.array(P), np.array(C, float), np.array(M)


# ---- réduire ----------------------------------------------------------------------------------------------------------------------

def soude(P):
    u, i = np.unique(np.round(P.reshape(-1, 3), 5), axis=0, return_inverse=True)
    F = i.reshape(-1, 3)
    return u, F, (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])


def reduit(V, F, C, M, but):
    """contraction d'arêtes, erreur quadrique (Garland et Heckbert, 1997) ; les bords et les limites de matériau ou de couleur tiennent en place"""
    V, F, viv = [v.copy() for v in V], [list(f) for f in F], [True] * len(F)
    inc, Q, ar = [set() for _ in V], np.zeros((len(V), 4, 4)), collections.defaultdict(list)
    nor = lambda a, b, c: np.array([(b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]), (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]),
                                    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])])
    for i, f in enumerate(F):
        n = nor(*[V[j] for j in f])
        s = np.linalg.norm(n)
        for j in f:
            inc[j].add(i)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            ar[tuple(sorted((f[a], f[b])))].append(i)
        if s > 1e-14:
            n /= s
            p = np.append(n, -n @ V[f[0]])
            for j in f:
                Q[j] += np.outer(p, p) * s / 2
    for (a, b), l in ar.items():
        limite = len(l) > 1 and (M[l[0]] != M[l[1]] or abs(C[l[0]] - C[l[1]]).max() > 60)
        if len(l) == 1 or limite:
            e = V[b] - V[a]
            for i in l[:2]:
                n = np.cross(e, nor(*[V[j] for j in F[i]]))
                s = np.linalg.norm(n)
                if s > 1e-14:
                    n /= s
                    p = np.append(n, -n @ V[a])
                    q = np.outer(p, p) * (e @ e) * (1. if len(l) == 1 else .5)
                    Q[a] += q
                    Q[b] += q
    ver, mort, h = [0] * len(V), [False] * len(V), []

    def met(a, b):
        q, m = Q[a] + Q[b], (V[a] + V[b]) / 2
        c, A = [V[a], V[b], m], q[:3, :3]
        if np.linalg.cond(A) < 1e4:
            x = np.linalg.solve(A, -q[:3, 3])
            if np.linalg.norm(x - m) < 2 * np.linalg.norm(V[a] - V[b]):
                c.append(x)
        r = []
        for k, x in enumerate(c):
            x = np.append(x, 1)
            r.append((x @ q @ x, k))
        e, k = min(r)
        heapq.heappush(h, (e + 1e-9 * np.sum((V[a] - V[b]) ** 2), a, b, ver[a], ver[b], tuple(c[k])))
    for a, b in ar:
        met(a, b)
    n = len(F)
    while h and n > but:
        e, a, b, va, vb, x = heapq.heappop(h)
        if mort[a] or mort[b] or ver[a] != va or ver[b] != vb:
            continue
        x, com, mal = np.array(x), inc[a] & inc[b], False
        for i in (inc[a] | inc[b]) - com:
            p = [V[j] for j in F[i]]
            n0, n1 = nor(*p), nor(*[x if j in (a, b) else V[j] for j in F[i]])
            if n0 @ n1 < .2 * np.sqrt((n0 @ n0) * (n1 @ n1)):          # le triangle se retournerait
                mal = True
                break
        if mal:
            if e < 1e3:
                heapq.heappush(h, (max(e * 4, 1e-9), a, b, va, vb, tuple(x)))
            continue
        for i in com:
            viv[i] = False
            n -= 1
            for j in F[i]:
                inc[j].discard(i)
        for i in inc[b]:
            F[i] = [a if j == b else j for j in F[i]]
            inc[a].add(i)
        V[a] = x
        Q[a] += Q[b]
        mort[b] = True
        ver[a] += 1
        inc[b] = set()
        for j in {j for i in inc[a] for j in F[i]} - {a}:
            met(a, j)
    g = [i for i in range(len(F)) if viv[i]]
    return np.array([[V[j] for j in F[i]] for i in g]), M[g]


def recolore(P, M, P0, C0, M0):
    """la couleur d'un triangle réduit : sept points, et pour chacun le triangle d'origine le plus proche, du même matériau"""
    w = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [3, 3, 1], [1, 3, 3], [3, 1, 3]], float)
    X = np.einsum('kc,fcu->fku', w / w.sum(1)[:, None], P)
    C, G = np.zeros((len(P), 3)), P0.mean(1)
    for m in np.unique(M):
        i, o = np.nonzero(M == m)[0], np.nonzero(M0 == m)[0]
        for k in range(0, len(i), 200):
            x = X[i[k:k + 200]]
            d = ((x[:, :, None] - G[o]) ** 2).sum(-1)
            C[i[k:k + 200]] = C0[o[d.argmin(-1)]].mean(1)
    return C


# ---- la liste de la carte ---------------------------------------------------------------------------------------------------------

def rvb(c): c = np.clip(np.round(c), 0, 255).astype(int); return int(c[0]) >> 3 << 11 | int(c[1]) >> 2 << 5 | int(c[2]) >> 3
def eclaire(c, n): return rvb(c * (.35 + .65 * abs(n @ LUM)))


def fabrique(P, C, lisse):
    """rend la liste. Un paquet : 256 VERTEX au plus, puis ses TRI ; un sommet sert à tous ses triangles du paquet, s'il a la bonne couleur"""
    V, F, ok = soude(P)
    F, C = F[ok], C[ok]
    S = np.round(V * R).astype(int) * [1, 1, -1]             # la carte regarde vers z positif
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    A = np.linalg.norm(N, axis=1)
    N = N / (A[:, None] + 1e-15)
    vo = collections.defaultdict(list)
    for i, f in enumerate(F):
        for v in f:
            vo[v].append(i)
    if lisse:                                               # par coin : la moyenne des voisins de même allure (pli de moins de 50°, couleur proche)
        coin = np.zeros((len(F), 3), int)
        for i, f in enumerate(F):
            for k, v in enumerate(f):
                q = np.array(vo[v])
                q = q[(N[q] @ N[i] > .64) & (abs(C[q] - C[i]).max(1) < 40)]
                q = q if len(q) else np.array([i])
                n, a = (N[q] * A[q, None]).sum(0), A[q, None] + 1e-15
                coin[i, k] = eclaire((C[q] * a).sum(0) / a.sum(), n / (np.linalg.norm(n) + 1e-15))
    else:
        plat = [eclaire(C[i], N[i]) for i in range(len(F))]
    vu, ordre = np.zeros(len(F), bool), []                   # de proche en proche, pour que les sommets servent plusieurs fois
    for d in range(len(F)):
        q = collections.deque([] if vu[d] else [d])
        vu[d] = True
        while q:
            i = q.popleft()
            ordre.append(i)
            for v in F[i]:
                for j in vo[v]:
                    if not vu[j]:
                        vu[j] = True
                        q.append(j)
    L, coupe, debut, som, tri, par = [], [], 0, [], [], {}

    def vide():
        for k, (v, c) in enumerate(som):
            L.extend([0x1300 | k, *S[v], c or 0])
        for a, b, c in tri:
            L.extend([0x1400 | a, b << 8 | c])
        som.clear(), tri.clear(), par.clear()

    def place(v, c):                                         # un sommet v de couleur c (None : n'importe laquelle)
        for z in par.get(v, []):
            if c is None or som[z][1] == c:
                return z
        for z in par.get(v, []):
            if som[z][1] is None:
                som[z] = (v, c)
                return z
        som.append((v, c))
        par.setdefault(v, []).append(len(som) - 1)
        return len(som) - 1
    for i in ordre:
        if len(som) > 253:
            vide()
        f = F[i]
        if lisse:
            tri.append([place(v, int(c)) for v, c in zip(f, coin[i])])
        else:                                                # à facettes, la carte prend la couleur du premier coin : le choisir bien
            c = plat[i]

            def cout(r):
                k = [som[z][1] for z in par.get(f[r], [])]
                return 0 if c in k else 1 if None in k else 2 if not k else 3
            r = min(range(3), key=lambda r: (cout(r), -len(vo[f[r]])))
            tri.append([place(f[r], c), place(f[(r + 1) % 3], None), place(f[(r + 2) % 3], None)])
    vide()
    i = 0
    while i < len(L):
        k = 5 if L[i] >> 8 == 0x13 else 2
        if i + k - debut > MORCEAU:
            coupe.append(i - debut)
            debut = i
        i += k
    coupe.append(len(L) - debut)
    if len(F) > MAXTRI or len(L) > MAXMOTS:
        arret('%d triangles et %d mots : trop pour la carte (%d et %d au plus) ; essayer --triangles 4000' % (len(F), len(L), MAXTRI, MAXMOTS))
    L = np.array(L, np.int64) & 65535
    tete = [0x5633, 0x4401, len(L) >> 16, len(L) & 65535, len(F), 7 if lisse else 3] + coupe + [0] * (8 - len(coupe)) + [int(L.sum()) & 65535, 0]
    return np.concatenate([tete, L]).astype('>u2'), len(F)


def main():
    a = argparse.ArgumentParser(description='objet 3D -> .V3D pour VOIR.IRX (rapport 25)')
    a.add_argument('objet')
    a.add_argument('sortie')
    a.add_argument('--triangles', type=int, default=0)
    a.add_argument('--lisse', action='store_true')
    a.add_argument('--sans', action='append', default=[])
    a = a.parse_args()
    if not re.fullmatch(r'[A-Z0-9_\-]{1,8}\.V3D', os.path.basename(a.sortie)):
        arret('la sortie doit s\'appeler NOM.V3D, 8 lettres ou chiffres au plus, en majuscules')
    ext = a.objet.lower().rsplit('.', 1)[-1]
    if ext not in ('glb', 'obj'):
        arret('il faut un .glb ou un .obj')
    P, C, M = (lit_glb if ext == 'glb' else lit_obj)(a.objet)
    g = np.array([not any(s in m for s in a.sans) for m in M])
    if not g.any():
        arret('--sans enlève tout')
    P, C, M = P[g].astype(float), C[g], M[g]
    P -= (P.reshape(-1, 3).min(0) + P.reshape(-1, 3).max(0)) / 2
    r = np.sqrt((P ** 2).sum(-1).max())
    if not np.isfinite(r) or r <= 0:
        arret('objet vide ou sans taille')
    P /= r
    print('%s : %d triangles, matériaux : %s' % (os.path.basename(a.objet), len(P), ', '.join(np.unique(M))))
    if a.triangles and len(P) > a.triangles:
        V, F, ok = soude(P)
        P1, M1 = reduit(V, F[ok], C[ok], M[ok], a.triangles)
        C, P, M = recolore(P1, M1, P, C, M), P1, M1
    m, n = fabrique(P, C, a.lisse)
    m.tofile(a.sortie)
    print('%s : %d triangles, %d octets, %s' % (a.sortie, n, m.nbytes, 'lissé' if a.lisse else 'à facettes'))


if __name__ == '__main__':
    main()
