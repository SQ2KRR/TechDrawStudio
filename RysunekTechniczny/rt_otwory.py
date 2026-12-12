"""Zespoły współosiowych powierzchni. Wynik geometryczny, nie technologia.
Długości w mm, współrzędne globalne. Dowody BREP dostarcza jawny adapter.
"""
from dataclasses import dataclass
from math import sqrt, isfinite
from rt_cechy import jednostkowy, odejmij, TOL_GEOM
from rt_geometria import skalarny

TOL_OS = 1e-8
TOL_POL = 1e-6
LIMIT_WERYFIKACJI = 64


def punkt(p, n, t):
    return tuple(a+b*t for a,b in zip(p,n))


def odleglosc(a,b):
    d=odejmij(a,b)
    return sqrt(skalarny(d,d))


def os_kanoniczna(n):
    n=jednostkowy(n)
    i=max(range(3),key=lambda j:abs(n[j]))
    return n if n[i]>=0 else tuple(-v for v in n)


def wspolosiowe(a,b):
    if a.zrodlo!=b.zrodlo or a.strona!=b.strona: return False
    n=os_kanoniczna(a.os); m=os_kanoniczna(b.os)
    # Porównanie wektorów, nie 1-dot (ten ostatni zlewa małe kąty).
    if min(odleglosc(n,m),odleglosc(n,tuple(-v for v in m)))>TOL_OS: return False
    d=odejmij(b.srodek,a.srodek)
    return odleglosc(d,tuple(skalarny(d,n)*v for v in n))<=TOL_POL


@dataclass(frozen=True)
class Stopien:
    sciana: int
    poczatek: float
    koniec: float
    promien: float

    @property
    def dlugosc(self): return self.koniec-self.poczatek


@dataclass(frozen=True)
class Zespol:
    zrodlo: str
    strona: str
    punkt_osi: tuple
    os: tuple
    stopnie: tuple
    rodzaj: str = 'nieustalony'
    uwaga: str = ''
    wloty: tuple = ()  # -1: początek osi kanonicznej, +1: koniec

    @property
    def zakres(self): return self.stopnie[0].poczatek,self.stopnie[-1].koniec


def zespoly(cechy):
    """Grupuj tylko pełne, zweryfikowane walce jednego źródła i strony.
    Brak przejścia przez lukę (także współosiowe otwory przeciwległe).
    Nakładające się odcinki są niejednoznaczne, nie łączymy ich w stopnie.
    """
    grupy=[]
    for c in sorted(cechy,key=lambda c:(c.zrodlo,c.sciana)):
        if not (c.rodzaj=='walcowa' and c.pelna and c.os and c.srodek and
                c.promien>10*TOL_GEOM and c.dlugosc>10*TOL_GEOM and c.strona in ('wewnetrzna','zewnetrzna')): continue
        # Wszystkie pary muszą pasować, nie tylko sąsiad (brak łańcuchowego dryfu).
        pas=[g for g in grupy if all(wspolosiowe(c,o) for o in g)]
        if len(pas)==1: pas[0].append(c)
        else: grupy.append([c])
    wynik=[]
    for g in grupy:
        p=g[0].srodek; n=os_kanoniczna(g[0].os)
        s=[]
        for c in g:
            t=skalarny(odejmij(c.srodek,p),n)
            s.append(Stopien(c.sciana,t-c.dlugosc/2,t+c.dlugosc/2,c.promien))
        s.sort(key=lambda a:(a.poczatek,a.koniec,a.sciana))
        # Konflikt zakresów: pozostaw pojedyncze, nie obliczaj z nich łącznej głębokości.
        if any(b.poczatek<a.koniec-TOL_POL for a,b in zip(s,s[1:])):
            wynik.extend(Zespol(g[0].zrodlo,g[0].strona,p,n,(a,),uwaga='Nakładające się zakresy współosiowe.') for a in s)
            continue
        ciag=[]
        for a in s:
            if ciag and abs(a.poczatek-ciag[-1].koniec)>TOL_POL:
                wynik.append(Zespol(g[0].zrodlo,g[0].strona,p,n,tuple(ciag))); ciag=[]
            ciag.append(a)
        if ciag: wynik.append(Zespol(g[0].zrodlo,g[0].strona,p,n,tuple(ciag)))
    return wynik


def sprawdz(z, zasieg, wolny, dno):
    """wolny(p,n,a,b,r): dowód pustego walca od a do b; dno(p,n,t,r):
    dowód pełnego płaskiego dna z materiałem po właściwej stronie.
    Zwracamy klasy geometryczne; nie zgadujemy normy gwintu ani metody obróbki.
    """
    from dataclasses import replace
    def wynik(rodzaj,uwaga='',wloty=()): return replace(z,rodzaj=rodzaj,uwaga=uwaga,wloty=wloty)
    if z.uwaga: return z
    if z.strona=='zewnetrzna': return wynik('profil_zewnetrzny','Stopnie powierzchni, nie dowód pełnego wałka ani procesu toczenia.')
    a,b=z.zakres; lo,hi=zasieg
    if not all(isfinite(v) for v in (a,b,lo,hi)) or not lo<a<b<hi:
        return wynik('nieustalony','Nieprawidłowy zasięg badania.')
    p,n=z.punkt_osi,z.os
    # Weryfikujemy pełną objętość wnętrza każdego stopnia, z małym luzem
    # od ścian; samo przejście osi nie dowodzi drożności całego przekroju.
    for s in z.stopnie:
        r=s.promien-max(10*TOL_GEOM,s.promien*1e-6)
        if r<=0 or not wolny(p,n,s.poczatek,s.koniec,r):
            return wynik('nieustalony','Materiał w nominalnej przestrzeni walca lub brak dowodu drożności.')
    # Minimalny promień pozwala badać wspólną drogę osiową; osobno
    # sprawdzamy pełny przekrój każdego zewnętrznego wylotu.
    r=min(s.promien for s in z.stopnie); r-=max(10*TOL_GEOM,r*1e-6)
    lewy=wolny(p,n,lo,a,z.stopnie[0].promien-max(10*TOL_GEOM,z.stopnie[0].promien*1e-6))
    prawy=wolny(p,n,b,hi,z.stopnie[-1].promien-max(10*TOL_GEOM,z.stopnie[-1].promien*1e-6))
    stopniowany=any(abs(s.promien-z.stopnie[0].promien)>TOL_POL for s in z.stopnie[1:])
    if lewy and prawy:
        if not wolny(p,n,lo,hi,r): return wynik('nieustalony','Brak ciągłej drogi przez wszystkie stopnie.')
        return wynik('przelotowy_stopniowany' if stopniowany else 'przelotowy',wloty=(-1,1))
    if lewy != prawy:
        t=b if lewy else a; promien=z.stopnie[-1 if lewy else 0].promien
        if dno(p,n,t,promien,1 if lewy else -1):
            return wynik('slepy_plaski_stopniowany' if stopniowany else 'slepy_plaski',wloty=(-1 if lewy else 1,))
        return wynik('jednostronny_nieustalone_dno','Drożny jeden wylot; nie ustalono dna ani pełnej głębokości.',(-1 if lewy else 1,))
    return wynik('nieustalony','Brak dwóch potwierdzonych wylotów; możliwa komora, przeszkoda lub złożony otwór.')


def raport_zespolow(zs):
    nazwy={'przelotowy':'otwór przelotowy (drożność osiowa)','przelotowy_stopniowany':'otwór przelotowy stopniowany (drożność osiowa)',
           'slepy_plaski':'otwór ślepy z płaskim dnem','slepy_plaski_stopniowany':'otwór ślepy stopniowany z płaskim dnem',
           'jednostronny_nieustalone_dno':'jeden drożny wylot, dno nieustalone',
           'profil_zewnetrzny':'profil powierzchni zewnętrznych','srednica_przycieta':'średnica przyciętej powierzchni; pozostałe wymiary nieustalone','srednica_osiowa':'średnica do potwierdzenia w przekroju osiowym; pozostałe wymiary nieustalone','nieustalony':'nierozstrzygnięte'}
    tekst=['ZESPOŁY WSPÓŁOSIOWE — wynik geometryczny do zatwierdzenia']
    for z in zs:
        tekst.append(f'{z.zrodlo}: {nazwy[z.rodzaj]} ({len(z.stopnie)} pow.)')
        for s in z.stopnie:
            tekst.append(f'  Face{s.sciana}: Ø{2*s.promien:.3f}'+(f', długość walca {s.dlugosc:.3f} mm' if z.rodzaj not in ('srednica_przycieta','srednica_osiowa') else ', długość niepotwierdzona'))
        if z.rodzaj.startswith(('przelotowy','slepy_plaski')):
            a,b=z.zakres; tekst.append(f'  Łączny potwierdzony zakres walcowy: {b-a:.3f} mm')
        if z.uwaga: tekst.append('  UWAGA: '+z.uwaga)
    if not zs: tekst.append('Nie znaleziono pełnych, jednoznacznych powierzchni walcowych.')
    return '\n'.join(tekst)
