"""Zachowawczy dowód prostokątnego zagłębienia w pojedynczej bryle.
Tylko płaskie dno i ściany prostopadłe do osi globalnych. Nie jest to
rozpoznanie operacji frezowania, narzędzia ani tolerancji wykonawczej.
"""
from dataclasses import dataclass
from math import dist, isfinite
from rt_geometria import skalarny
from rt_powiazania import rzutuj, TOL_POZ
from rt_plan_calego import Pomiar, zgodny_odcinek

TOL = 1e-6
LIMIT_KIESZENI = 64


def os_ze_znakiem(v):
    if len(v)!=3 or not all(isfinite(x) for x in v): return None
    i=max(range(3),key=lambda j:abs(v[j])); znak=1 if v[i]>0 else -1
    if abs(v[i]-znak)>TOL or any(abs(v[j])>TOL for j in range(3) if j!=i): return None
    return i,znak


def normalna(i,znak): return tuple(znak if j==i else 0 for j in range(3))


def prostokat(f):
    """Dokładnie cztery proste boki, bez dodatkowych otworów i przycięć."""
    ns=os_ze_znakiem(f.normalna)
    if f.rodzaj!='plaska' or ns is None or len(f.krawedzie)!=4: return None
    i,_=ns; osie=tuple(j for j in range(3) if j!=i)
    if any(e.rodzaj!='linia' or len(e.a)!=3 or len(e.b)!=3 or not all(isfinite(q) for q in (*e.a,*e.b)) for e in f.krawedzie): return None
    pkt=[p for e in f.krawedzie for p in (e.a,e.b)]
    lo=tuple(min(p[j] for p in pkt) for j in range(3)); hi=tuple(max(p[j] for p in pkt) for j in range(3))
    if hi[i]-lo[i]>TOL or min(hi[j]-lo[j] for j in osie)<=TOL: return None
    pole=(hi[osie[0]]-lo[osie[0]])*(hi[osie[1]]-lo[osie[1]])
    if not isfinite(f.pole) or abs(f.pole-pole)>max(TOL,pole*1e-7): return None
    strony={}
    for e in f.krawedzie:
        zm=[j for j in osie if abs(e.a[j]-e.b[j])>TOL]
        if len(zm)!=1 or not isfinite(e.dlugosc) or abs(e.dlugosc-dist(e.a,e.b))>TOL: return None
        j=zm[0]; k=next(k for k in osie if k!=j)
        if abs(min(e.a[j],e.b[j])-lo[j])>TOL or abs(max(e.a[j],e.b[j])-hi[j])>TOL: return None
        if abs(e.a[k]-lo[k])<=TOL: znak=-1
        elif abs(e.a[k]-hi[k])<=TOL: znak=1
        else: return None
        if (k,znak) in strony: return None
        strony[k,znak]=e
    return ns,lo,hi,strony


@dataclass(frozen=True)
class Kieszen:
    dno: int
    os: int
    znak: int
    lo: tuple
    hi: tuple
    otwarte: tuple  # (oś, strona) na zewnętrznej obwiedni modelu
    obrys: tuple   # (oś długości, punkt A, punkt B), rzeczywiste krawędzie
    pionowe: tuple # (oś otwarcia, strona, punkt A, punkt B)


def rozpoznaj(sciany, granice, dowod):
    """Dowód to funkcja (lo, hi, oś, znak) badająca pustkę i materiał dna.
    Brak dowodu/niezgodne ściany oznaczają brak potwierdzonej kieszeni.
    Granice to dokładna obwiednia BREP, nie siatka wyświetlania.
    """
    sciany=tuple(sciany); lo_b,hi_b=granice
    if len(sciany)>2000 or len(lo_b)!=3 or len(hi_b)!=3 or not all(isfinite(t) for t in (*lo_b,*hi_b)): raise ValueError('Nieprawidłowy zakres analizy kieszeni.')
    sas={}; prost={}
    for f in sciany:
        prost[f.nr]=prostokat(f)
        for e in f.krawedzie: sas.setdefault(e.id,[]).append(f)
    wynik=[]; uwagi=[]; proby=0
    for f in sciany:
        p=prost[f.nr]
        if not p: continue
        (i,znak),lo,hi,strony=p
        poziom=lo[i]; wlot=hi_b[i] if znak==1 else lo_b[i]
        gleb=znak*(wlot-poziom)
        if gleb<=TOL: continue
        otwarte=[]; obrys=[]; pionowe=[]; sciany_boczne=[]
        def przesun(q): return tuple(wlot if j==i else q[j] for j in range(3))
        for (k,sk),e in strony.items():
            g=[g for g in sas[e.id] if g.nr!=f.nr]
            if len(g)!=1: break
            g=g[0]; ng=os_ze_znakiem(g.normalna)
            if g.rodzaj!='plaska': break
            j=next(j for j in range(3) if j not in (i,k))
            if ng==(k,sk):
                # Brak ściany tylko na rzeczywistej zewnętrznej płaszczyźnie.
                if abs(e.a[k]-(lo_b[k] if sk==-1 else hi_b[k]))>TOL: break
                otwarte.append((k,sk)); obrys.append((j,e.a,e.b)); continue
            if ng!=(k,-sk) or prost[g.nr] is None: break
            _,lg,hg,boki_sciany=prost[g.nr]
            if abs(lg[j]-lo[j])>TOL or abs(hg[j]-hi[j])>TOL or abs(lg[i]-min(poziom,wlot))>TOL or abs(hg[i]-max(poziom,wlot))>TOL: break
            # Wlot musi należeć do rzeczywistej płaskiej ściany zewnętrznej.
            # Sama obwiednia nie jest bazą głębokości rowka na walcu.
            brzeg=boki_sciany[i,znak]
            sasiedzi=[h for h in sas[brzeg.id] if h.nr!=g.nr]
            if len(sasiedzi)!=1 or sasiedzi[0].rodzaj!='plaska' or os_ze_znakiem(sasiedzi[0].normalna)!=(i,znak): break
            sciany_boczne.append(g.nr)
            obrys.append((j,przesun(e.a),przesun(e.b)))
            for q in (e.a,e.b):
                for m,sm in ((j,-1),(j,1)):
                    if abs(q[m]-(lo[m] if sm==-1 else hi[m]))<=TOL:
                        pionowe.append((m,sm,q,przesun(q)))
        else:
            # Zamknięta kieszeń lub nacięcie otwarte z jednej/dwóch stron.
            # Dwa otwarte boki muszą być przeciwległe; narożne podcięcia odpadają.
            if len(set(sciany_boczne))!=4-len(otwarte) or len(otwarte)>2: continue
            if len(otwarte)==2 and otwarte[0][0]!=otwarte[1][0]: continue
            a=list(lo); b=list(hi); a[i]=min(poziom,wlot); b[i]=max(poziom,wlot)
            proby+=1
            if proby>LIMIT_KIESZENI:
                uwagi.append('Osiągnięto budżet dokładnych badań kieszeni.'); break
            try:
                if not dowod(tuple(a),tuple(b),i,znak): continue
            except (ValueError,RuntimeError,TypeError,AttributeError) as e:
                uwagi.append(f'Face{f.nr}: niepotwierdzona pustka lub dno — {e}'); continue
            wynik.append(Kieszen(f.nr,i,znak,tuple(a),tuple(b),tuple(sorted(otwarte)),tuple(obrys),tuple(p for p in pionowe if p[:2] in otwarte)))
    # Ta sama pustka otwarta w kilku kierunkach może mieć kilka poprawnych
    # interpretacji. Wybieramy największe prostokątne dno geometryczne,
    # a przy remisie nie narzucamy technologicznego kierunku obróbki.
    grupy=[]
    for k in wynik:
        pas=[g for g in grupy if dist(g[0].lo,k.lo)<=TOL and dist(g[0].hi,k.hi)<=TOL]
        if pas: pas[0].append(k)
        else: grupy.append([k])
    wynik=[]
    for g in grupy:
        def pole(k):
            a,b=[j for j in range(3) if j!=k.os]
            return (k.hi[a]-k.lo[a])*(k.hi[b]-k.lo[b])
        g.sort(key=lambda k:-pole(k))
        if len(g)>1 and abs(pole(g[0])-pole(g[1]))<=max(TOL,pole(g[0])*1e-7):
            uwagi.append(f'Face{g[0].dno}: pustka otwarta w kilku kierunkach; wybierz dno odniesienia.')
            continue
        if len(g)>1:
            uwagi.append(f'Face{g[0].dno}: największe geometryczne dno nacięcia; kierunek technologiczny wymaga potwierdzenia.')
        wynik.append(g[0])
    return wynik,uwagi


def klucz(nazwa,k,i): return ('kieszen',(nazwa,(k.dno,)),i)


def wymagane_kieszenie(nazwa,ks):
    wynik={}
    for k in ks:
        for i in range(3):
            rodzaj='głębokość' if i==k.os else 'wymiar w osi '+ 'XYZ'[i]
            typ='Nacięcie' if k.otwarte else 'Kieszeń'
            wynik[klucz(nazwa,k,i)]=f'{typ} {nazwa} Face{k.dno}: {rodzaj} {k.hi[i]-k.lo[i]:g} mm'
    return wynik


def planuj_kieszenie(nazwa,ks,odcinki,centrum,n,x):
    """Tylko widoczna rzeczywista krawędź, nigdy głębokość z ukrytej linii.
    Wymiar w otworze prostopadłym do kierunku patrzenia, bez skrótu rzutu.
    Głębokość zamkniętej kieszeni pozostaje do przekroju/ręcznego uzupełnienia.
    """
    wynik=[]
    for k in ks:
        grupy={}
        if skalarny(n,normalna(k.os,k.znak))>=1-TOL:
            pary=list(k.obrys)
        else:
            pary=[(k.os,a,b) for i,z,a,b in k.pionowe if skalarny(n,normalna(i,z))>=1-TOL]
        for i,a,b in pary:
            aa,bb=rzutuj(a,centrum,n,x),rzutuj(b,centrum,n,x)
            dl=k.hi[i]-k.lo[i]
            if abs(dist(aa,bb)-dl)>TOL_POZ: continue
            os2=max(range(2),key=lambda j:abs(aa[j]-bb[j]))
            if abs(aa[1-os2]-bb[1-os2])>TOL_POZ: continue
            pas=[o for o in odcinki if zgodny_odcinek(o,aa,bb)]
            if len(pas)!=1: continue
            o=pas[0]; grupy.setdefault(i,{})[o.ref]=(o,os2,dl)
        for i,gr in grupy.items():
            # Alternatywy dotyczą tej samej cechy i są sprawdzane natywnie.
            ps=sorted(gr.values(),key=lambda p:p[0].ref)
            o,os2,dl=ps[0]
            wynik.append(Pomiar(klucz(nazwa,k,i),('DistanceX','DistanceY')[os2],(o.ref,),o.a,o.b,dl,tuple((q.ref,) for q,_,_ in ps[1:])))
    return wynik


def planuj_glebokosc_przekroju(nazwa,ks,widoczne,przeciecie,centrum,n,x):
    """Przekrój musi przechodzić przez wnętrze pustki, a rzeczywisty ślad
    przecięcia BREP i widoczny odcinek HLR muszą potwierdzić tę samą ścianę.
    Nie wyznaczamy głębokości przez różnicę gabarytów całej bryły.
    """
    ns=os_ze_znakiem(n)
    if ns is None: return []
    k,_=ns; wynik=[]
    for z in ks:
        i=z.os
        if k==i or not z.lo[k]+TOL_POZ<centrum[k]<z.hi[k]-TOL_POZ: continue
        j=next(j for j in range(3) if j not in (i,k)); pas=[]
        for sk in (-1,1):
            if (j,sk) in z.otwarte: continue
            a=list(centrum); b=list(centrum)
            a[j]=b[j]=z.lo[j] if sk==-1 else z.hi[j]
            a[i]=z.lo[i]; b[i]=z.hi[i]
            aa,bb=rzutuj(a,centrum,n,x),rzutuj(b,centrum,n,x)
            dl=z.hi[i]-z.lo[i]
            os2=max(range(2),key=lambda q:abs(aa[q]-bb[q]))
            if abs(dist(aa,bb)-dl)>TOL_POZ or abs(aa[1-os2]-bb[1-os2])>TOL_POZ: continue
            pc=[o for o in przeciecie if zgodny_odcinek(o,aa,bb)]
            pv=[o for o in widoczne if zgodny_odcinek(o,aa,bb)]
            if len(pc)==len(pv)==1: pas.append((pv[0],os2,dl))
        # Wymagamy dowodu obu obecnych ścian. Nie używamy samotnej krawędzi,
        # gdy przecięcie nie potwierdziło drugiej strony zamkniętej kieszeni.
        ocz=sum((j,sk) not in z.otwarte for sk in (-1,1))
        if not pas or len(pas)!=ocz or len({o.ref for o,_,_ in pas})!=len(pas): continue
        pas.sort(key=lambda t:t[0].ref); o,os2,dl=pas[0]
        wynik.append(Pomiar(klucz(nazwa,z,i),('DistanceX','DistanceY')[os2],(o.ref,),o.a,o.b,dl,tuple((a.ref,) for a,_,_ in pas[1:])))
    return wynik


def planuj_glebokosc_ukryta(nazwa, ks, odcinki, centrum, n, x):
    """Głębokość kieszeni zamkniętej potwierdzają obie ukryte ściany w rzucie bocznym."""
    ns = os_ze_znakiem(n)
    if ns is None or not odcinki:
        return []
    os_patrzenia, _ = ns
    wynik = []
    for k in ks:
        if k.otwarte or k.os == os_patrzenia:
            continue
        os_szerokosci = next(i for i in range(3) if i not in (os_patrzenia, k.os))
        glebokosc = k.hi[k.os] - k.lo[k.os]
        sciany = []
        for brzeg in (k.lo, k.hi):
            a, b = list(k.lo), list(k.lo)
            a[os_szerokosci] = b[os_szerokosci] = brzeg[os_szerokosci]
            b[k.os] = k.hi[k.os]
            aa, bb = rzutuj(a, centrum, n, x), rzutuj(b, centrum, n, x)
            os2 = max(range(2), key=lambda i: abs(aa[i] - bb[i]))
            if abs(abs(aa[os2] - bb[os2]) - glebokosc) > TOL_POZ or abs(aa[1-os2] - bb[1-os2]) > TOL_POZ:
                break
            pasujace = [o for o in odcinki if zgodny_odcinek(o, aa, bb)]
            if len(pasujace) != 1:
                break
            sciany.append((pasujace[0], os2))
        else:
            (a, os2), (b, _) = sorted(sciany, key=lambda para: para[0].ref)
            if a.ref != b.ref:
                wynik.append(Pomiar(klucz(nazwa, k, k.os), ('DistanceX', 'DistanceY')[os2],
                                     (a.ref,), a.a, a.b, glebokosc, ((b.ref,),)))
    return wynik
