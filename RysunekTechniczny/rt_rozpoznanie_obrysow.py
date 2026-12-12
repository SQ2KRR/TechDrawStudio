"""Ostrożne rozpoznawanie pierścieni i sześciokątów. Współrzędne w mm.
Inspiracja rejestrem X1 (MIT). Dopasowania siatkowe są wyłącznie diagnostyką.
"""
from dataclasses import dataclass
from collections import Counter, defaultdict
from math import atan2, cos, dist, hypot, isfinite, pi, sin, sqrt

TOL_DOKLADNA_MM = 1e-6
LIMIT_TROJKATOW = 40000
LIMIT_OBRYSOW = 256
LIMIT_PAR = 1024

@dataclass(frozen=True)
class Obrys:
    rodzaj: str
    srodek: tuple
    promien: float
    rozstaw_plaskich: float
    blad_mm: float
    liczba_punktow: int
    punkty: tuple


def obrys(punkty, *, siatka=False):
    """Punkty uporządkowanego zamkniętego konturu 2D (bez końca powtórzonego).
    Wymaga jednego obiegu bez skoków. Nie zastępuje testu pustki/materiału.
    """
    p=tuple(tuple(map(float,q)) for q in punkty)
    if len(p)<6 or len(p)>2048 or any(len(q)!=2 or not all(isfinite(x) for x in q) for q in p): return None
    if p[0]==p[-1]: p=p[:-1]
    if len(p)<6 or len(set(p))!=len(p): return None
    cx=sum(q[0] for q in p)/len(p); cy=sum(q[1] for q in p)/len(p)
    r=[hypot(x-cx,y-cy) for x,y in p]; prom=sum(r)/len(r)
    if prom<=TOL_DOKLADNA_MM: return None
    kat=[atan2(y-cy,x-cx) for x,y in p]
    roznice=[(b-a+pi)%(2*pi)-pi for a,b in zip(kat,kat[1:]+kat[:1])]
    if not (all(d>0 for d in roznice) or all(d<0 for d in roznice)): return None
    if abs(abs(sum(roznice))-2*pi)>1e-6 or max(map(abs,roznice))>=pi/2: return None
    blad=max(abs(v-prom) for v in r)
    tol=max(TOL_DOKLADNA_MM,prom*.02) if siatka else TOL_DOKLADNA_MM
    if blad>tol: return None
    if len(p)==6:
        # Regularny sześciokąt, a nie sześciopunktowa aproksymacja dowolnego łuku.
        if any(abs(abs(d)-pi/3)>max(1e-8,tol/prom*2) for d in roznice): return None
        boki=[dist(a,b) for a,b in zip(p,p[1:]+p[:1])]
        if max(boki)-min(boki)>2*tol: return None
        return Obrys('szesciokat',(cx,cy),prom,sqrt(3)*prom,blad,len(p),p)
    if siatka and len(p)>=12:
        return Obrys('pierscien',(cx,cy),prom,0.,blad,len(p),p)
    return None


def petle(krawedzie):
    """Zwraca wyłącznie zamknięte komponenty stopnia 2; brak łączenia szczelin."""
    sas=defaultdict(set)
    for a,b in krawedzie:
        if a==b: continue
        sas[a].add(b); sas[b].add(a)
    wynik=[]; pozostale=set(sas)
    while pozostale:
        start=min(pozostale); stos=[start]; grupa=set()
        while stos:
            a=stos.pop()
            if a in grupa: continue
            grupa.add(a); stos.extend(sas[a]-grupa)
        pozostale-=grupa
        if len(grupa)<6 or len(grupa)>2048 or any(len(sas[a])!=2 for a in grupa): continue
        p=[start]; poprzedni=None; a=start
        while True:
            b=min(sas[a]-({poprzedni} if poprzedni is not None else set()))
            if b==start: break
            if b in p: break
            p.append(b); poprzedni,a=a,b
        if len(p)==len(grupa) and b==start: wynik.append(tuple(p))
    return wynik


def siatka_obrysy(wierzcholki,trojkaty):
    """Granice spójnych płaskich warstw trójkątów równoległych do osi XYZ.
    Tylko zamknięte kontury rzeczywistych krawędzi. Bez próbkowania pustych
    przestrzeni, bez automatycznych wymiarów i bez obietnicy wykrycia każdego otworu.
    """
    if len(trojkaty)>LIMIT_TROJKATOW: raise ValueError('Siatka przekracza budżet 40 000 trójkątów.')
    if len(wierzcholki)>3*LIMIT_TROJKATOW: raise ValueError('Zbyt wiele wierzchołków siatki.')
    p=[tuple(map(float,q)) for q in wierzcholki]
    if any(len(q)!=3 or not all(isfinite(x) for x in q) for q in p): raise ValueError('Nieprawidłowe punkty siatki.')
    # Łączenie wierzchołków o identycznych współrzędnych; nie zszywamy szczelin.
    # Płaszczyzny nie są dopasowywane przybliżonym zaokrągleniem.
    warstwy=defaultdict(Counter)
    for t in trojkaty:
        if len(t)!=3 or any(type(i)!=int or not 0<=i<len(p) for i in t): raise ValueError('Nieprawidłowa topologia siatki.')
        a,b,c=(p[i] for i in t)
        if len({a,b,c})!=3: continue
        for i in range(3):
            if a[i]==b[i]==c[i]:
                osie=[j for j in range(3) if j!=i]
                u,v,w=[tuple(q[j] for j in osie) for q in (a,b,c)]
                if abs((v[0]-u[0])*(w[1]-u[1])-(v[1]-u[1])*(w[0]-u[0]))<=1e-12: continue
                warstwy[i,a[i]].update(tuple(sorted(e)) for e in ((u,v),(v,w),(w,u)))
    wynik=[]
    for (i,z),licznik in sorted(warstwy.items()):
        if any(n>2 for n in licznik.values()): continue
        for p2 in petle(e for e,n in licznik.items() if n==1):
            o=obrys(p2,siatka=True)
            if o:
                wynik.append((i,z,o))
                if len(wynik)>LIMIT_OBRYSOW: raise ValueError('Przekroczono budżet obrysów siatki.')
    return wynik


def pary_siatki(obrysy):
    """Współosiowe kontury na różnych płaszczyznach. Dwa dowody powierzchniowe
    nadal mogą oznaczać zewnętrzny walec; stan zawsze diagnostyczny.
    """
    wynik=[]
    for n,(i,z,a) in enumerate(obrysy):
        for j,y,b in obrysy[n+1:]:
            tol=max(TOL_DOKLADNA_MM,min(a.promien,b.promien)*.02)
            if i==j and a.rodzaj==b.rodzaj and abs(z-y)>tol and dist(a.srodek,b.srodek)<=tol and abs(a.promien-b.promien)<=tol:
                if len(wynik)>=LIMIT_PAR: raise ValueError('Przekroczono budżet par obrysów siatki; ogranicz zakres.')
                wynik.append(dict(os='XYZ'[i],poziomy=tuple(sorted((z,y))),srodek=a.srodek,rodzaj=a.rodzaj,
                                  srednica_szacunkowa_mm=2*(a.promien+b.promien)/2,
                                  odstep_mm=abs(z-y),stan='do_sprawdzenia',
                                  dowody=('dwa zamknięte kontury płaskich warstw',),
                                  uwaga='Może być obrysem zewnętrznym; brak dowodu pustki i głębokości.'))
    return wynik


def _iloczyn(a,b):
    return sum(x*y for x,y in zip(a,b))


def _wektor(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def _jednostkowy(v):
    l=sqrt(_iloczyn(v,v))
    return tuple(x/l for x in v) if l>1e-12 else None


def _normalna(a,b,c):
    n=_jednostkowy(_wektor(tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c))))
    if n is None: return None
    # Znak ustalany z największej składowej, niezależnie od kolejności trójkąta.
    i=max(range(3),key=lambda j:abs(n[j]))
    return tuple(-x for x in n) if n[i]<0 else n


def _ramka(n):
    baza=tuple(float(i==min(range(3),key=lambda j:abs(n[j]))) for i in range(3))
    u=_jednostkowy(_wektor(n,baza)); return u,_wektor(n,u)


def siatka_obrysy_przestrzenne(wierzcholki,trojkaty):
    """Spójne płaty współpłaszczyznowe w dowolnej orientacji.
    Wymaga wspólnych, rzeczywistych krawędzi. Tolerancja płaszczyzny nie
    służy do zszywania siatki ani do ustalania tolerancji wykonawczej.
    """
    if len(trojkaty)>LIMIT_TROJKATOW or len(wierzcholki)>3*LIMIT_TROJKATOW:
        raise ValueError('Przekroczono budżet siatki.')
    p=[tuple(map(float,q)) for q in wierzcholki]
    if any(len(q)!=3 or not all(isfinite(x) for x in q) for q in p): raise ValueError('Nieprawidłowe punkty siatki.')
    if not p: return []
    # Współrzędne względne ograniczają błąd numeryczny od dużego przesunięcia.
    poczatek=p[0]; p=[tuple(x-y for x,y in zip(q,poczatek)) for q in p]
    troj=[]; normalne=[]; sas=defaultdict(list)
    for t in trojkaty:
        if len(t)!=3 or any(type(i)!=int or not 0<=i<len(p) for i in t): raise ValueError('Nieprawidłowa topologia siatki.')
        a,b,c=(p[i] for i in t); n=_normalna(a,b,c)
        if n is None: continue
        k=len(troj); troj.append((a,b,c)); normalne.append(n)
        for e in ((a,b),(b,c),(c,a)): sas[tuple(sorted(e))].append(k)
    pozostale=set(range(len(troj))); wynik=[]
    for start in range(len(troj)):
        if start not in pozostale: continue
        pozostale.remove(start); stos=[start]
        n=normalne[start]; u,v=_ramka(n); z=_iloczyn(n,troj[start][0]); licznik=Counter(); poprawny=True
        while stos:
            k=stos.pop(); a,b,c=troj[k]
            for e in ((a,b),(b,c),(c,a)):
                e=tuple(sorted(e)); licznik[e]+=1
                if len(sas[e])>2: poprawny=False; continue
                for j in sas[e]:
                    if j not in pozostale: continue
                    if abs(_iloczyn(n,normalne[j]))<1-1e-10: continue
                    if any(abs(_iloczyn(n,q)-z)>TOL_DOKLADNA_MM for q in troj[j]): continue
                    pozostale.remove(j); stos.append(j)
        if not poprawny or any(k>2 for k in licznik.values()): continue
        for cykl in petle(e for e,k in licznik.items() if k==1):
            ob=obrys(tuple((_iloczyn(u,q),_iloczyn(v,q)) for q in cykl),siatka=True)
            if ob is None: continue
            s=tuple(poczatek[i]+u[i]*ob.srodek[0]+v[i]*ob.srodek[1]+n[i]*z for i in range(3))
            wynik.append((n,s,ob))
            if len(wynik)>LIMIT_OBRYSOW: raise ValueError('Przekroczono budżet obrysów siatki.')
    return wynik


def pary_przestrzenne(obrysy):
    """Porównanie centrów przestrzennych i osi, bez utożsamiania pierścienia z otworem."""
    wynik=[]
    for i,(n,s,a) in enumerate(obrysy):
        for m,t,b in obrysy[i+1:]:
            if a.rodzaj!=b.rodzaj or abs(_iloczyn(n,m))<1-1e-10: continue
            tol=max(TOL_DOKLADNA_MM,min(a.promien,b.promien)*.02)
            d=tuple(y-x for x,y in zip(s,t)); z=_iloczyn(d,n)
            if abs(z)<=tol or abs(a.promien-b.promien)>tol: continue
            if sqrt(sum((q-z*r)**2 for q,r in zip(d,n)))>tol: continue
            if len(wynik)>=LIMIT_PAR: raise ValueError('Przekroczono budżet par obrysów siatki; ogranicz zakres.')
            wynik.append(dict(os_wektor=n,srodek_3d_mm=s,drugi_srodek_3d_mm=t,rodzaj=a.rodzaj,
                srednica_szacunkowa_mm=a.promien+b.promien,odstep_mm=abs(z),stan='do_sprawdzenia',
                dowody=('dwa zamknięte kontury płatów współpłaszczyznowych',),
                uwaga='Może być obrysem zewnętrznym; brak dowodu pustki i głębokości.'))
    return wynik
