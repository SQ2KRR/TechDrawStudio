"""Deterministyczna analiza powierzchni i propozycje widoków, bez zależności CAD.
Wszystkie długości w mm, pola w mm². Cechy dotyczą powierzchni, nie technologii.
"""
from dataclasses import dataclass
from math import sqrt, isfinite, pi
from rt_geometria import skalarny, wektorowy, OSIE

TOL_KAT = 1e-6
TOL_GEOM = 1e-6


def jednostkowy(v):
    v = tuple(float(a) for a in v)
    if len(v) != 3 or not all(isfinite(a) for a in v):
        raise ValueError('Nieprawidłowy wektor.')
    d = sqrt(skalarny(v, v))
    if d < 1e-12:
        raise ValueError('Wektor zerowy.')
    return tuple(a/d for a in v)


def odejmij(a,b):
    return tuple(x-y for x,y in zip(a,b))


def prostopadly(n, x):
    n = jednostkowy(n); x = jednostkowy(x)
    return jednostkowy(odejmij(x, tuple(skalarny(n,x)*a for a in n)))


def radialny(p, c, os):
    v = odejmij(p,c); os = jednostkowy(os)
    return jednostkowy(odejmij(v, tuple(skalarny(v,os)*a for a in os)))


def strona_materialu(probki, promien, czy_wewnatrz):
    """Próbki (punkt, radialny kierunek na zewnątrz osi). Wymagamy zgodności.
    Badamy materiał po dwóch stronach powierzchni, na dwóch odległościach.
    Pustka po obu stronach, zbyt cienka ścianka, konflikt: nierozstrzygnięte.
    """
    if not isfinite(promien) or promien <= 0: return 'nieustalona'
    krok = min(.02, promien*.002)
    if krok < 10*TOL_GEOM: return 'nieustalona'
    glosy=[]
    for p,r in probki:
        glos=[]
        for k in (krok, krok/2):
            plus=czy_wewnatrz(tuple(a+k*b for a,b in zip(p,r)))
            minus=czy_wewnatrz(tuple(a-k*b for a,b in zip(p,r)))
            glos.append('wewnetrzna' if plus and not minus else 'zewnetrzna' if minus and not plus else 'nieustalona')
        if glos[0] != glos[1] or glos[0]=='nieustalona': return 'nieustalona'
        glosy.append(glos[0])
    return glosy[0] if len(glosy)>=3 and len(set(glosy))==1 else 'nieustalona'


@dataclass(frozen=True)
class Cecha:
    zrodlo: str
    sciana: int
    rodzaj: str
    pole: float
    os: tuple = ()
    srodek: tuple = ()
    promien: float = 0.
    dlugosc: float = 0.
    strona: str = 'nieustalona'
    pelna: bool = False

    def __post_init__(self):
        if self.sciana < 1 or not self.zrodlo or not all(isfinite(v) and v>=0 for v in (self.pole,self.promien,self.dlugosc)):
            raise ValueError('Nieprawidłowe dane powierzchni.')
        if self.os: object.__setattr__(self,'os',jednostkowy(self.os))
        if self.srodek and (len(self.srodek)!=3 or not all(isfinite(v) for v in self.srodek)):
            raise ValueError('Nieprawidłowy środek powierzchni.')


def pelny_walec(pole, r, dl, zakres_u):
    """Warunek konieczny pełnej powierzchni, nie dowód istnienia otworu."""
    if r<=0 or dl<=0 or abs(zakres_u-2*pi)>1e-5: return False
    return abs(pole/(2*pi*r*dl)-1) <= 1e-5


def kandydaci_kierunkow(cechy):
    wynik=list(OSIE)
    for c in sorted(cechy,key=lambda c:(-c.pole,c.zrodlo,c.sciana)):
        if c.rodzaj not in ('plaska','walcowa') or not c.os: continue
        osie=[c.os]
        if c.rodzaj=='walcowa' and c.strona=='zewnetrzna':
            # Dla obróconego wałka szukamy prawdziwego widoku bocznego,
            # a nie najbliższego rzutu w globalnych osiach.
            for k in ((1,0,0),(0,1,0),(0,0,1)):
                if abs(skalarny(k,c.os))<1-TOL_KAT: osie.append(prostopadly(c.os,k))
        for os in osie:
            for n in (os,tuple(-a for a in os)):
                if not any(skalarny(n,w)>1-TOL_KAT for w in wynik) and len(wynik)<64: wynik.append(n)
        if len(wynik)>=64: break
    return wynik


def ocen_kierunek(n, cechy):
    """Heurystyka ekspozycji powierzchni, nie obliczenie widoczności HLR."""
    plaskie=[c for c in cechy if c.rodzaj=='plaska' and c.os]
    walce=[c for c in cechy if c.rodzaj=='walcowa' and c.os and c.pelna]
    suma=sum(c.pole for c in plaskie) or 1
    p=sum(c.pole*max(0,skalarny(n,c.os)) for c in plaskie)/suma
    w=0.
    for c in walce:
        dot=abs(skalarny(n,c.os))
        if c.strona=='wewnetrzna': w+=dot
        elif c.strona=='zewnetrzna': w+=.8*(1-min(1,dot))
    return p+w/max(1,len(walce))


def zaproponuj_osie(cechy):
    n=max(kandydaci_kierunkow(cechy),key=lambda n:round(ocen_kierunek(n,cechy),10))
    # Dla dominującego walca zewnętrznego w widoku bocznym oś wału jest pozioma.
    walce=[c for c in cechy if c.rodzaj=='walcowa' and c.pelna and c.strona=='zewnetrzna'
           and abs(skalarny(n,c.os))<TOL_KAT]
    if walce:
        c=max(walce,key=lambda c:(c.pole,c.zrodlo,-c.sciana)); x=prostopadly(n,c.os)
        if next(a for a in x if abs(a)>TOL_KAT)<0: x=tuple(-a for a in x)
    elif abs(n[2])>.99: x=prostopadly(n,(1,0,0))
    else: x=jednostkowy(wektorowy((0,0,1),n))
    return jednostkowy(n),x


def zaproponuj_przekroj(cechy,n,x,rozmiary,centrum):
    """Propozycja cięcia przechodzącego przez oś możliwie wielu pełnych ścian
    wewnętrznych. Tylko warianty obsługiwane przez dotychczasowe TechDraw.
    """
    walce=[c for c in cechy if c.rodzaj=='walcowa' and c.strona=='wewnetrzna' and c.pelna and c.os and c.srodek]
    kandydaci=[]
    for nazwa,normalna,zakres in (('Pionowy',x,rozmiary[0]),('Poziomy',wektorowy(n,x),rozmiary[1])):
        if zakres<=TOL_GEOM: continue
        pas=[c for c in walce if abs(skalarny(c.os,normalna))<TOL_KAT]
        for c in pas:
            przes=skalarny(odejmij(c.srodek,centrum),normalna)
            procent=100*(.5+przes/zakres)
            if not 1<=procent<=99: continue
            liczba=sum(abs(skalarny(odejmij(o.srodek,c.srodek),normalna))<=TOL_GEOM for o in pas)
            kandydaci.append((liczba,-abs(procent-50),nazwa,procent))
    if not kandydaci: return None
    ile,_,nazwa,procent=max(kandydaci)
    return nazwa,procent,ile


def raport(cechy,ostrzezenia):
    linie=['ANALIZA GEOMETRII 3D — propozycja, nie dokumentacja zatwierdzona.']
    for c in cechy:
        tekst=f'{c.zrodlo} / Face{c.sciana}: {c.rodzaj}, pole {c.pole:.3f} mm²'
        if c.rodzaj=='walcowa':
            tekst+=f'; Ø{2*c.promien:.3f} mm, zakres osiowy {c.dlugosc:.3f} mm, strona {c.strona}'
            tekst+='; pełna powierzchnia walcowa' if c.pelna else '; powierzchnia częściowa'
        linie.append(tekst)
    linie.extend(['','Nie rozstrzygamy na tej podstawie: gwintu nominalnego, głębokości otworu, rodzaju obróbki, tolerancji, materiału.'])
    linie.extend('UWAGA: '+o for o in ostrzezenia)
    return '\n'.join(linie)
