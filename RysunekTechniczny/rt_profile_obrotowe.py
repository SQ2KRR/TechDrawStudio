"""Rozpoznanie pełnych powierzchni obrotowych przez wspólne obrzeża BREP.
Wymiary geometryczne w mm; nazwy nie określają metody obróbki ani normy.
"""
from dataclasses import dataclass
from math import atan2, degrees, dist, hypot, isfinite, pi
from rt_cechy import jednostkowy, odejmij
from rt_geometria import skalarny

TOL = 1e-6
LIMIT_OBRZEZY = 512


@dataclass(frozen=True)
class Pierscien:
    id: int
    srodek: tuple
    os: tuple
    r: float


@dataclass(frozen=True)
class Sciana:
    nr: int
    rodzaj: str
    pole: float
    pierscienie: tuple
    strona: str = 'nieustalona'
    normalna: tuple = ()
    wierzcholki: tuple = ()


@dataclass(frozen=True)
class Profil:
    rodzaj: str
    sciany: tuple
    dlugosc: float
    srednice: tuple
    kat: float = 0.
    glebokosci: tuple = ()


def rownolegle(a,b):
    a,b=jednostkowy(a),jednostkowy(b)
    return min(dist(a,b),dist(a,tuple(-v for v in b)))<=TOL


def na_osi(p,obr):
    n=jednostkowy(obr.os); d=odejmij(p,obr.srodek)
    return dist(d,tuple(skalarny(d,n)*a for a in n))<=TOL


def wspolosiowe(a,b):
    return rownolegle(a.os,b.os) and na_osi(b.srodek,a)


def pole_zgodne(a,b):
    return isfinite(a) and b>0 and abs(a-b)<=max(1e-9,b*1e-6)


def walec_z_obrzezami(f):
    """Dwie rzeczywiste, pełne krawędzie kołowe tej samej powierzchni.
    Brak pełnego pola może wynikać z bocznego otworu; nie jest dowodem
    pełnego walca ani podstawą rozpoznawania rowka.
    """
    if f.rodzaj!='walcowa' or len(f.pierscienie)!=2: return False
    a,b=f.pierscienie
    if not wspolosiowe(a,b) or abs(a.r-b.r)>TOL or min(a.r,b.r,dist(a.srodek,b.srodek))<=TOL or a.id==b.id: return False
    pole=2*pi*a.r*dist(a.srodek,b.srodek)
    return isfinite(f.pole) and 0<f.pole<=pole+max(1e-9,pole*1e-6)


def pelny_walec(f):
    if f.rodzaj!='walcowa' or len(f.pierscienie)!=2: return False
    a,b=f.pierscienie
    return (wspolosiowe(a,b) and abs(a.r-b.r)<=TOL and dist(a.srodek,b.srodek)>TOL
            and pole_zgodne(f.pole,2*pi*a.r*dist(a.srodek,b.srodek)))


def pelny_pierscien(f):
    if f.rodzaj!='plaska' or len(f.pierscienie)!=2: return False
    a,b=f.pierscienie
    return (dist(a.srodek,b.srodek)<=TOL and rownolegle(a.os,b.os)
            and f.normalna and rownolegle(a.os,f.normalna)
            and pole_zgodne(f.pole,pi*abs(a.r*a.r-b.r*b.r)))


def rozpoznaj(sciany):
    """Wymaga wspólnych krawędzi topologicznych, nie zbieżności położenia.
    Fazy: pełna powierzchnia stożkowa przy walcu z pełnymi obrzeżami i płaszczyźnie.
    Rowki: pełny walec dna i dwa pełne pierścieniowe uskoki do walców bocznych.
    Pozostałe stożki i nierozpoznane powierzchnie raportujemy, nie zgadujemy.
    """
    sciany=list(sciany); wynik=[]; uwagi=[]; sasiedzi={}
    for f in sciany:
        for p in f.pierscienie: sasiedzi.setdefault(p.id,[]).append(f)
    def sasiad(f,p):
        g=sasiedzi[p.id]
        if len(g)!=2 or g[0].nr==g[1].nr: return None
        return next((o for o in g if o.nr!=f.nr),None)
    for f in sciany:
        if f.rodzaj!='stozkowa': continue
        ps=f.pierscienie
        if len(ps)==1:
            a=ps[0]; apex=[v for v in f.wierzcholki if na_osi(v,a) and dist(v,a.srodek)>TOL]
            g=sasiad(f,a)
            if (len(apex)==1 and f.strona=='wewnetrzna' and g and walec_z_obrzezami(g) and g.strona==f.strona):
                h=dist(a.srodek,apex[0])
                if pole_zgodne(f.pole,pi*a.r*hypot(h,a.r)):
                    wynik.append(Profil('stozek_wewnetrzny_z_wierzcholkiem',(f.nr,g.nr),h,(2*a.r,0.),2*degrees(atan2(a.r,h))))
                    continue
        if len(ps)==2:
            a,b=sorted(ps,key=lambda p:p.r); h=dist(a.srodek,b.srodek); dr=b.r-a.r
            if wspolosiowe(a,b) and h>TOL and dr>TOL and pole_zgodne(f.pole,pi*(a.r+b.r)*hypot(h,dr)):
                g,k=sasiad(f,a),sasiad(f,b)
                # Płaszczyzna rzeczywiście współdzieli obrzeże i jest prostopadła do osi.
                def para(wal,pl):
                    return (wal and pl and walec_z_obrzezami(wal) and wal.strona==f.strona
                            and pl.rodzaj=='plaska' and pl.normalna and rownolegle(pl.normalna,a.os))
                nazwa=None
                if f.strona=='wewnetrzna' and para(g,k): nazwa='poglebienie_stozkowe'
                elif f.strona=='zewnetrzna' and para(k,g): nazwa='faza_obrotowa_zewnetrzna'
                if nazwa:
                    wynik.append(Profil(nazwa,(f.nr,g.nr,k.nr),h,(2*a.r,2*b.r),degrees(atan2(dr,h)),(dr,)))
                    if nazwa=='poglebienie_stozkowe':
                        # Dno ma być całym płaskim krążkiem, po drugiej
                        # stronie walca niż stożek wlotowy. Otwór boczny
                        # nie zmienia odległości do dna, ale nie deklarujemy
                        # z tego powodu ślepego, nieprzelotowego kanału.
                        d=next((v for v in g.pierscienie if v.id!=a.id),None)
                        dno=sasiad(g,d) if d is not None else None
                        if (d is not None and dno and dno.rodzaj=='plaska' and len(dno.pierscienie)==1
                                and dno.normalna and rownolegle(dno.normalna,a.os) and pole_zgodne(dno.pole,pi*d.r*d.r)
                                and skalarny(odejmij(d.srodek,a.srodek),odejmij(a.srodek,b.srodek))>TOL*TOL):
                            wynik.append(Profil('glebokosc_do_dna_fazowana',(f.nr,g.nr,k.nr,dno.nr),dist(d.srodek,b.srodek),(2*a.r,2*b.r)))
                    continue
        uwagi.append(f'Face{f.nr}: powierzchnia stożkowa bez jednoznacznego pełnego przejścia.')
    for f in sciany:
        if not pelny_walec(f) or f.strona not in ('wewnetrzna','zewnetrzna'): continue
        a,b=f.pierscienie; boki=[]; promienie=[]; numery=[f.nr]
        for p in (a,b):
            g=sasiad(f,p)
            if not g or not pelny_pierscien(g): break
            q=next((q for q in g.pierscienie if q.id!=p.id),None)
            if not q: break
            k=sasiad(g,q)
            if not k or not pelny_walec(k) or k.strona!=f.strona: break
            # Walce boczne muszą wychodzić na zewnątrz zakresu dna, a nie nakładać się.
            drugi=next((o for o in k.pierscienie if o.id!=q.id),None)
            if not drugi: break
            kier=jednostkowy(odejmij(p.srodek,(b if p is a else a).srodek))
            if skalarny(odejmij(drugi.srodek,q.srodek),kier)<=TOL: break
            roznica=q.r-p.r if f.strona=='zewnetrzna' else p.r-q.r
            if roznica<=TOL: break
            boki.append(roznica); promienie.append(2*q.r); numery.extend((g.nr,k.nr))
        if len(boki)==2 and len(set(numery))==5:
            wynik.append(Profil('rowek_pierscieniowy_'+f.strona,tuple(numery),dist(a.srodek,b.srodek),(2*a.r,*promienie),glebokosci=tuple(boki)))
    for f in sciany:
        if f.rodzaj not in ('plaska','walcowa','stozkowa'):
            uwagi.append(f'Face{f.nr}: typ {f.rodzaj} poza rozpoznawaniem profili obrotowych; wymaga kontroli.')
    return wynik,uwagi


def inwentarz(zrodlo,profile):
    """Wpisy do raportu arkusza, bez udawania że istnieją już wymiary."""
    return {('profil',(zrodlo,p.sciany),p.rodzaj):
            raport_profili([p],[]).splitlines()[1]+' — wymagane sprawdzenie/naniesienie wymiarów'
            for p in profile}


def raport_profili(profile,uwagi):
    linie=['PROFILE OBROTOWE — geometria do zatwierdzenia, nie oznaczenia normatywne']
    nazwy={'poglebienie_stozkowe':'Pogłębienie stożkowe', 'faza_obrotowa_zewnetrzna':'Faza obrotowa zewnętrzna',
           'stozek_wewnetrzny_z_wierzcholkiem':'Stożek wewnętrzny z wierzchołkiem',
           'glebokosc_do_dna_fazowana':'Głębokość od płaskiego wlotu z fazą do płaskiego dna',
           'rowek_pierscieniowy_zewnetrzna':'Rowek pierścieniowy zewnętrzny',
           'rowek_pierscieniowy_wewnetrzna':'Rowek pierścieniowy wewnętrzny'}
    for p in profile:
        s=f'{nazwy.get(p.rodzaj,p.rodzaj)}, ściany {p.sciany}: zakres osiowy {p.dlugosc:.9g} mm, średnice '+', '.join(f'{d:.9g}' for d in p.srednice)+' mm'
        if p.kat: s+=f'; kąt {p.kat:.9g}°'+(' (pełny kąt wierzchołkowy)' if p.rodzaj=='stozek_wewnetrzny_z_wierzcholkiem' else f' względem osi (pełny kąt stożka {2*p.kat:.9g}°)')
        from rt_oznaczenia import profil
        propozycja=profil(p)
        if propozycja: s+='; propozycja zwartego opisu: '+propozycja+' (nie naniesiono)'
        if p.glebokosci: s+='; różnice promieni '+', '.join(f'{d:.9g}' for d in p.glebokosci)+' mm'
        linie.append(s)
    if not profile: linie.append('Nie potwierdzono pełnych faz, pogłębień ani rowków pierścieniowych.')
    linie.extend('UWAGA: '+u for u in uwagi)
    return '\n'.join(linie)
