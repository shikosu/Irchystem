#!/usr/bin/env python3
"""forme.py sortie.h : la pièce de référence du rapport 12 (contour de 16 points, 4 niveaux) en tableaux C pour modele.c.
Proportions lues à l'oeil sur la capture de Téo, épaisseur inventée. XYZ sommets (64, puis les 2 x 16 des bouchons répétés pour leur couleur),
NOR normales x 63, PROV face dont le sommet donne la couleur, TRI triangles, ARE arêtes et leurs deux faces, CEN centres, QUA côtés."""
import sys, math
C=[(-164,588),(164,588),(195,560),(195,325),(325,258),(325,192),(195,129),(195,-560),(164,-588),(-164,-588),(-195,-560),(-195,129),(-325,192),(-325,258),(-195,325),(-195,560)]
n=16
def inset(P,d):               # contour horaire : l'interieur est a droite
    R=[]
    for i in range(n):
        a,b,c=P[i-1],P[i],P[(i+1)%n]
        def nr(p,q):
            dx,dy=q[0]-p[0],q[1]-p[1];l=math.hypot(dx,dy);return dy/l,-dx/l
        n1,n2=nr(a,b),nr(b,c);k=1+n1[0]*n2[0]+n1[1]*n2[1]
        R.append((b[0]+d*(n1[0]+n2[0])/k,b[1]+d*(n1[1]+n2[1])/k))
    return R
I=inset(C,40)
rings=[[(x,y,-70) for x,y in I],[(x,y,-30) for x,y in C],[(x,y,30) for x,y in C],[(x,y,70) for x,y in I]]
V=[p for r in rings for p in r]
S=8
# triangulation par oreilles du bouchon
def ears(P):
    idx=list(range(n));T=[]
    cr=lambda a,b,c:(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    while len(idx)>3:
        for k in range(len(idx)):
            a,b,c=idx[k-1],idx[k],idx[(k+1)%len(idx)]
            if cr(P[a],P[b],P[c])>=-1e-6: continue
            if any(cr(P[a],P[b],P[q])<=0 and cr(P[b],P[c],P[q])<=0 and cr(P[c],P[a],P[q])<=0 for q in idx if q not in(a,b,c)): continue
            T.append((a,b,c));idx.pop(k);break
        else: raise SystemExit('oreilles')
    T.append(tuple(idx));return T
E=ears(I)
faces=[];tris=[]
for r in range(3):
    for k in range(n):
        q=(r*n+k,r*n+(k+1)%n,(r+1)*n+(k+1)%n,(r+1)*n+k);f=len(faces);faces.append(q)
        tris+=[(q[0],q[1],q[2],f),(q[0],q[2],q[3],f)]
V2=V+[V[k] for k in range(n)]+[V[48+k] for k in range(n)]
faces.append((0,1,2));tris+=[(64+a,64+b,64+c,48) for a,b,c in E]
faces.append((48,49,50));tris+=[(80+a,80+b,80+c,49) for a,b,c in E]
cen=lambda ps:[sum(p[i] for p in ps)/len(ps) for i in range(3)]
def cross(a,b,c):
    u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
    return [u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
N=[]
for f,q in enumerate(faces):
    if f==48: N.append((0,0,-1));continue
    if f==49: N.append((0,0,1));continue
    r,k=divmod(f,16)
    dx,dy=C[(k+1)%n][0]-C[k][0],C[(k+1)%n][1]-C[k][1];l=math.hypot(dx,dy)
    o=(-dy/l,dx/l);z=(-1,0,1)[r]
    m=math.hypot(1,z);N.append((o[0]/m,o[1]/m,z/m))
# orientation : D>0 a l'ecran (y vers le bas) = face avant ; z s'eloigne. On oriente contre la normale geometrique
T=[]
for a,b,c,f in tris:
    g=cross(V2[a],V2[b],V2[c]);d=sum(g[i]*N[f][i] for i in range(3))
    T.append((a,b,c,f) if (d>0) else (a,c,b,f))
ed={}
for f,q in enumerate(faces[:48]):
    for i in range(4):
        e=tuple(sorted((q[i],q[(i+1)%4])));ed.setdefault(e,[]).append(f)
for e in ed:
    if len(ed[e])==1: ed[e].append(48 if e[0]<16 else 49)
assert len(V)==64 and len(ed)==112 and len(faces)==50 and len(T)==124, (len(V),len(ed),len(faces),len(T))
prov=[-1]*96
for a,b,c,f in T:
    assert prov[a] in(-1,f);prov[a]=f
prov=[p if p>=0 else 0 for p in prov]
print('sommets 64 aretes 112 faces 50 : Euler',64-112+50,'; triangles',len(T))
def fl(L):
    w=[str(int(round(x))) for x in L];return ',\n'.join(','.join(w[i:i+12]) for i in range(0,len(w),12))
with open(sys.argv[1],'w') as h:
    for nom,L in (('XYZ',[x*S for p in V2 for x in p]),('NOR',[x*63 for p in N for x in p]),('PROV',prov),('TRI',[x for a,b,c,f in T for x in(a,b,c)]),
                  ('ARE',[x for e,g in ed.items() for x in e+tuple(g)])):
        h.write('int %s[%d]={%s};\n'%(nom,len(L),fl(L)))
    cc=[cen([V[i] for i in (q if f<48 else (range(16) if f==48 else range(48,64)))]) for f,q in enumerate(faces)]
    h.write('int CEN[150]={%s};\nint QUA[192]={%s};\n'%(fl(x*S for p in cc for x in p),fl(i for q in faces[:48] for i in q)))
