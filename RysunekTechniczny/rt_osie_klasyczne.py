"""Ramki klasycznych rzutów dla korpusów z dominującym kanałem osiowym.
Oś wynika z współosiowych, rozpoznanych powierzchni walcowych materiału.
Nie wymaga, aby cały korpus był bryłą obrotową (uchwyty, boczne otwory).
Nie nadaje wymiarów i nie rozpoznaje przeznaczenia technologicznego kanału.
"""
from dataclasses import dataclass
from math import dist
from rt_cechy import odejmij, jednostkowy, prostopadly
from rt_geometria import skalarny, wektorowy, OSIE
from rt_otwory import os_kanoniczna
from rt_powiazania import rownolegle


@dataclass(frozen=True)
class Kanal:
    zrodlo: str
    os: tuple
    punkt: tuple
    sciany: tuple


def ta_sama_os(n, p, m, q):
    if not rownolegle(n, m):
        return False
    d=odejmij(p,q)
    return dist(d,tuple(skalarny(d,n)*a for a in n))<=1e-6


def kanal_glowny(cechy):
    """Wymaga dominującej powierzchni zewnętrznej i współosiowego wnętrza.
    Brak jednoznacznego dominującego kanału: pozostaw dotychczasowy planer.
    Powierzchnie przycięte mogą ustalić kierunek, ale nie są dowodem wymiaru.
    """
    walce=[c for c in cechy if c.rodzaj=='walcowa' and c.os and c.srodek
           and min(c.promien,c.dlugosc)>1e-6 and c.strona in ('wewnetrzna','zewnetrzna')]
    if not walce or len({c.zrodlo for c in cechy})!=1:
        return None
    zew=[c for c in walce if c.strona=='zewnetrzna']
    if not zew:
        return None
    # Największa współosiowa rodzina zewnętrzna; nie wybieramy osi małego otworu.
    a=max(zew,key=lambda c:(c.pole,-c.sciana))
    n=os_kanoniczna(a.os)
    zgodne=lambda c: ta_sama_os(n,a.srodek,c.os,c.srodek)
    z=[c for c in zew if zgodne(c)]
    w=[c for c in walce if c.strona=='wewnetrzna' and zgodne(c) and c.promien<a.promien-1e-6]
    if not w or sum(c.pole for c in z)<.5*sum(c.pole for c in zew):
        return None
    # Wymagamy także zauważalnego kanału, nie jedynie pierścienia o zerowej długości.
    if max(c.dlugosc for c in w)<.1*max(c.dlugosc for c in z):
        return None
    return Kanal(a.zrodlo,n,a.srodek,tuple(sorted(c.sciana for c in w)))


def ramki_kanalu(kanal, cechy):
    """Oś kanału zawsze pozioma; płaszczyzny dominujące definiują obrót.
    Dla części obróconej nie przyciągamy osi kanału do globalnego XYZ.
    Mała skośna ściana (np. z gwintu) nie może wybrać ramki.
    """
    os=kanal.os
    pl=[c for c in cechy if c.rodzaj=='plaska' and c.os and abs(skalarny(c.os,os))<=1e-7]
    if pl:
        baza=max(pl,key=lambda c:(c.pole,-c.sciana)).os
    else:
        baza=min(OSIE,key=lambda a:abs(skalarny(os,a)))
    n=prostopadly(os,baza)
    y=jednostkowy(wektorowy(n,os))
    return tuple((tuple(znak*a for a in q),tuple(znak_x*a for a in os))
                 for q in (n,y) for znak in (1,-1) for znak_x in (1,-1))


def ciecie_kanalu(kanal,n,x,rozmiary,centrum):
    """Płaszczyzna zawierająca oś kanału, nie domyślny środek gabarytu."""
    y=jednostkowy(wektorowy(n,x))
    if not rownolegle(kanal.os,x) or rozmiary[1]<=1e-6:
        return None
    procent=100*(.5+skalarny(odejmij(kanal.punkt,centrum),y)/rozmiary[1])
    return procent if 1<=procent<=99 else None


def strona_bocznego_kanalu(kanal, kierunek, cechy):
    """Kierunkowa preferencja fragmentów bocznego otworu, nie dowód wlotu.
    Gdy oś kanału głównego jest pozioma, preferujemy stronę rzeczywistych
    powierzchni wewnętrznych na osi prostopadłej do niego.
    """
    return round(sum(c.pole*(1 if t>0 else -1) for c in cechy
                     if c.rodzaj=='walcowa' and c.strona=='wewnetrzna' and c.os and c.srodek
                     and rownolegle(c.os,kierunek)
                     and abs(t:=skalarny(odejmij(c.srodek,kanal.punkt),kierunek))>1e-6),6)


def boczne_osie_w_cieciu(kanal, n, x, cechy):
    """Liczba różnych osi bocznych ścian wewnętrznych na płaszczyźnie cięcia.
    Gwint złożony z wielu przyciętych ścian nadal liczymy jako jedną oś.
    Jest to przesłanka wyboru płaszczyzny, nie dowód drożności ani widoczności.
    """
    y=jednostkowy(wektorowy(n,x)); osie=[]
    for c in cechy:
        if (c.zrodlo!=kanal.zrodlo or c.rodzaj!='walcowa' or c.strona!='wewnetrzna'
                or not c.os or not c.srodek or rownolegle(c.os,kanal.os)
                or abs(skalarny(c.os,y))>1e-7
                or abs(skalarny(odejmij(c.srodek,kanal.punkt),y))>1e-6): continue
        if not any(ta_sama_os(a,p,c.os,c.srodek) for a,p in osie): osie.append((c.os,c.srodek))
    return len(osie)
