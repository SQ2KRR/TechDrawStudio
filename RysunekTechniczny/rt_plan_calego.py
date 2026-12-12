"""Plan wymiarów cech całego arkusza, bez zależności CAD.
Klucze są ważne dla aktualnego kształtu, nie są trwałymi identyfikatorami topologii.
"""
from dataclasses import dataclass
from math import dist, isfinite
from rt_otwory import punkt
from rt_powiazania import (klucz_stopnia, rownolegle, rzutuj, TOL_POZ,
                            RODZAJE_OTWOROW)
from rt_geometria import skalarny, wektorowy
from rt_cechy import jednostkowy, prostopadly


@dataclass(frozen=True)
class Odcinek:
    ref: str
    a: tuple
    b: tuple


@dataclass(frozen=True)
class Pomiar:
    klucz: tuple
    rodzaj: str
    refs: tuple
    a: tuple
    b: tuple
    wartosc: float
    alternatywy: tuple = ()
    alternatywy_punktow: tuple = ()  # (referencje, punkt A, punkt B), osobny dowód geometrii


def grupy_stopni(z):
    grupy = {}
    for s in z.stopnie:
        grupy.setdefault(klucz_stopnia(z,s), []).append(s)
    return grupy


def klucz_otworu(z):
    return (z.zrodlo, tuple(s.sciana for s in z.stopnie))


def wymagane(zs):
    """Inwentarz informacji, NIE ocena kompletności technologicznej całej części."""
    wynik = {}
    for z in zs:
        if z.rodzaj not in RODZAJE_OTWOROW and z.rodzaj not in ('profil_zewnetrzny','srednica_przycieta','srednica_osiowa'):
            if z.strona=='nieustalona' and z.stopnie:
                wynik[('kontrola_cechy',klucz_otworu(z))]=f'{z.zrodlo} {tuple(s.sciana for s in z.stopnie)}: nierozstrzygnięta powierzchnia walcowa — sprawdź średnicę, położenie i głębokość.'
            continue
        for k, ss in grupy_stopni(z).items():
            wynik[('srednica',k)] = f'{z.zrodlo} {k[1]}: Ø{2*ss[0].promien:g}'
            if z.rodzaj == 'profil_zewnetrzny':
                wynik[('dlugosc',k)] = f'{z.zrodlo} {k[1]}: długość walcowa {ss[-1].koniec-ss[0].poczatek:g} mm'
            elif z.rodzaj in ('srednica_przycieta','srednica_osiowa'):
                wynik[('dlugosc',k)] = (f'{z.zrodlo} {k[1]}: długość nominalna przyciętej powierzchni zewnętrznej' if z.strona=='zewnetrzna' else f'{z.zrodlo} {k[1]}: długość lub głębokość przyciętej powierzchni — sprawdź ręcznie.')
                if z.strona=='wewnetrzna': wynik[('polozenie',klucz_otworu(z))]=f'{z.zrodlo} {k[1]}: położenie osi przyciętej powierzchni — sprawdź ręcznie.'
        if z.rodzaj in RODZAJE_OTWOROW:
            k = klucz_otworu(z)
            wynik[('polozenie',k)] = f'{z.zrodlo} {k[1]}: położenie osi od bazy'
            if z.rodzaj.startswith('slepy') or 'stopniowany' in z.rodzaj:
                from rt_przekroje import cele
                wymagania=cele(z)
                if wymagania:
                    for kl,_,_,wartosc in wymagania:
                        wynik[kl]=f'{z.zrodlo} {k[1]}: głębokość od potwierdzonego wlotu do {kl[-1]}: {wartosc:g} mm'
                else:
                    wynik[('glebokosc',k)] = f'{z.zrodlo} {k[1]}: głębokość/stopnie od powierzchni wejścia (nieustalona baza lub przekrój)'
    return wynik


def zgodny_odcinek(o,a,b):
    return min(max(dist(o.a,a),dist(o.b,b)),max(dist(o.a,b),dist(o.b,a))) <= TOL_POZ


def dlugosci(zs, obrz, odcinki, centrum, n, x):
    """Pełny walcowy profil zewnętrzny: oba obrzeża 3D i obie linie konturu.
    Brak dzielenia/łączenia HLR na siłę. Długość geometryczna, nie operacja toczenia.
    """
    n=jednostkowy(n); x=prostopadly(n,x); y=wektorowy(n,x)
    wynik=[]; uwagi=[]; konkurenci=[]
    for z in zs:
        if abs(skalarny(z.os,n))>1e-7: continue
        poziom=rownolegle(z.os,x); pion=rownolegle(z.os,y)
        if not (poziom or pion): continue
        for k,ss in grupy_stopni(z).items():
            r=ss[0].promien
            p=punkt(z.punkt_osi,z.os,ss[0].poczatek); q=punkt(z.punkt_osi,z.os,ss[-1].koniec)
            a,b=rzutuj(p,centrum,n,x),rzutuj(q,centrum,n,x)
            os=0 if poziom else 1
            pary=[]
            for znak in (-1,1):
                u=list(a); v=list(b); u[1-os]+=znak*r; v[1-os]+=znak*r
                pary.append((tuple(u),tuple(v)))
            konkurenci.append((z,k,p,q,r,os,pary,ss[-1].koniec-ss[0].poczatek))
    for z,k,p,q,r,os,pary,l in konkurenci:
        if z.rodzaj!='profil_zewnetrzny' or l<=TOL_POZ: continue
        if not all(any(b.pelne and abs(b.promien-r)<=TOL_POZ and rownolegle(b.os,z.os)
                       and dist(b.srodek,t)<=TOL_POZ for b in obrz) for t in (p,q)):
            uwagi.append(f'{k[1]}: nie potwierdzono obu obrzeży stopnia.'); continue
        pas=[[o for o in odcinki if zgodny_odcinek(o,*para)] for para in pary]
        if any(len(g)!=1 for g in pas):
            uwagi.append(f'{k[1]}: nie znaleziono obu jednoznacznych linii profilu.'); continue
        if pas[0][0].ref==pas[1][0].ref: continue
        # Gdy inna cecha rzutuje się na którąkolwiek z tych linii, nie wybieramy arbitralnie.
        if any(kk!=k and any(zgodny_odcinek(o,*para) for para in pp for o in (pas[0][0],pas[1][0]))
               for _,kk,_,_,_,_,pp,_ in konkurenci):
            uwagi.append(f'{k[1]}: wspólna linia rzutowania kilku cech.'); continue
        o=pas[1][0]
        if abs(abs(o.a[os]-o.b[os])-l)>TOL_POZ: continue
        wynik.append(Pomiar(('dlugosc',k),('DistanceX','DistanceY')[os],(o.ref,),o.a,o.b,l,((pas[0][0].ref,),)))
    return wynik,uwagi


def pozycje(zs, powiazania, punkty, baza, widoczne_konce, wierzcholki_3d):
    """Współrzędne środka względem JAWNIE wskazanej bazy. Punkt środka musi
    być jednoznacznym natywnym punktem, bez konkurencji końca krawędzi.
    Współrzędne 2D w mm modelu; przy zerowej różnicy pozostaje informacja w raporcie.
    """
    wynik=[]; uwagi=[]; pokrycie={}
    from rt_baza_zapisana import punkt_bazowy
    try: a=punkt_bazowy(baza,punkty,widoczne_konce,wierzcholki_3d)
    except ValueError: return [],['Wskaż jednoznaczny widoczny wierzchołek bryły jako bazę.'],{}
    for z in zs:
        if z.rodzaj not in RODZAJE_OTWOROW: continue
        grupy=grupy_stopni(z)
        pas=[p for p in powiazania if p.klucz in grupy]
        if not pas: continue
        c=pas[0].srodek; k=klucz_otworu(z)
        if any(dist(p.srodek,c)>TOL_POZ for p in pas): continue
        if any(p.klucz not in grupy and dist(p.srodek,c)<=TOL_POZ for p in powiazania):
            uwagi.append(f'{k[1]}: środek wspólny dla różnych zespołów; potrzebny wybór bazy i cechy.'); continue
        refs=[r for r,q in punkty if dist(q,c)<=TOL_POZ]
        if len(refs)!=1 or refs[0]==baza or any(dist(c,q)<=TOL_POZ for q in (*widoczne_konce,*wierzcholki_3d)):
            uwagi.append(f'{k[1]}: brak jednoznacznego środka natywnego.'); continue
        pokrycie[k]=[]
        for i,typ in enumerate(('DistanceX','DistanceY')):
            v=abs(c[i]-a[i])
            if v<=TOL_POZ:
                uwagi.append(f'{k[1]}: oś pokrywa się z bazą w {"XY"[i]} (bez wymiaru zerowego).'); continue
            kl=('polozenie',k,i,baza)
            wynik.append(Pomiar(kl,typ,(baza,refs[0]),a,c,v)); pokrycie[k].append(kl)
    return wynik,uwagi,pokrycie


@dataclass(frozen=True)
class Kandydat:
    klucz: tuple
    widok: str
    refs: tuple
    stan: str  # potwierdzony, propozycja, konflikt
    wartosc: float
    priorytet: int = 0


def wybierz(kandydaci):
    """Jeden wymiar dla jednej cechy; potwierdzony istniejący ma pierwszeństwo.
    Nie usuwa duplikatów użytkownika. Konflikt blokuje automatyczne dokładanie.
    """
    grupy={}; wynik={}; uwagi=[]
    for k in kandydaci: grupy.setdefault(k.klucz,[]).append(k)
    for kl,ks in grupy.items():
        ks.sort(key=lambda k:(k.priorytet,k.widok,k.refs))
        if any(not isfinite(k.wartosc) or k.wartosc<=0 for k in ks) or max(k.wartosc for k in ks)-min(k.wartosc for k in ks)>TOL_POZ:
            uwagi.append((kl,'sprzeczne wartości')); continue
        gotowe=[k for k in ks if k.stan=='potwierdzony']
        if any(k.stan=='konflikt' for k in ks):
            uwagi.append((kl,'istniejący wymiar wymaga kontroli')); continue
        if gotowe:
            wynik[kl]=gotowe[0]
            if len(gotowe)>1: uwagi.append((kl,'wiele potwierdzonych wymiarów — pozostawiono'))
        else:
            propo=[k for k in ks if k.stan=='propozycja']
            if propo: wynik[kl]=propo[0]
    return wynik,uwagi


def konflikty_referencji(kandydaci, rodzaj, alternatywy=lambda k:()):
    """Ta sama natywna referencja i typ nie mogą opisywać różnych cech.
    Nie utożsamiamy różnych informacji wyłącznie dlatego, że wartości są równe.
    Zwracamy kandydatów do kontroli, również gdy wartość wygląda poprawnie.
    """
    grupy={}
    for k in kandydaci:
        for rr in (k.refs,*alternatywy(k)):
            kl=(k.widok,rodzaj(k),tuple(sorted(rr)))
            grupy.setdefault(kl,[]).append(k)
    return {k for g in grupy.values() if len({k.klucz for k in g})>1 for k in g}


def pokrycie_polozen(inw,wybrane):
    """Położenie jest pokryte tylko przez komplet wymaganych niezerowych
    składowych z jednego widoku i jednej jawnej bazy. Nie łączymy osi różnych
    rzutów. Wymagania wpisuje adapter po geometrycznej kontroli położenia.
    """
    grupy={}
    for k in inw:
        if len(k)==5 and k[0]=='polozenie' and k[2] in (0,1):
            grupy.setdefault((k[1],k[3],k[4]),[]).append(k)
    wynik={}
    for (cecha,_,_),klucze in grupy.items():
        rodzic=('polozenie',cecha)
        if rodzic not in inw: continue
        ps=[wybrane.get(k) for k in klucze]
        if all(p is not None and p.klucz==k and p.widok==k[4] and p.stan in ('potwierdzony','propozycja') for p,k in zip(ps,klucze)):
            stan='potwierdzony' if all(p.stan=='potwierdzony' for p in ps) else 'propozycja'
            if wynik.get(rodzic)!='potwierdzony': wynik[rodzic]=stan
    return wynik


def grupy_otworow(zs, rzut=None):
    """Identyczne otwory jednej części: klucz średnicy → (klucz reprezentanta, liczba).

    Ten sam rodzaj, równoległe osie, te same promienie i długości stopni. Na
    rysunku wykonawczym wymiarujemy jeden otwór z krotnością „4×Ø5”, nie każdy
    osobno — cztery osobne Ø5 zaśmiecały rzut i przecinały go odnośnikami.
    rzut=(środek, normalna, oś x): reprezentantem jest otwór najbliżej prawego
    górnego rogu rzutu, skąd krótki odnośnik wychodzi na wolne pole arkusza.
    """
    from rt_otwory import os_kanoniczna
    from rt_powiazania import klucz_stopnia
    grupy = {}
    for z in zs:
        if z.strona != 'wewnetrzna' or z.rodzaj not in RODZAJE_OTWOROW or not z.stopnie or not z.os:
            continue
        # Równe rozmiary nie oznaczają równych wlotów. Zachowujemy znak
        # względem kanonicznej osi, także dla odwróconej osi wejściowej.
        os = os_kanoniczna(z.os)
        znak = 1 if skalarny(os,z.os)>0 else -1
        wloty = tuple(sorted(znak*w for w in z.wloty))
        stopnie = z.stopnie if znak>0 else z.stopnie[::-1]
        podpis = (z.zrodlo, z.rodzaj, tuple(round(v, 6) + 0. for v in os), wloty,
                  tuple((round(s.promien, 6), round(s.koniec - s.poczatek, 6)) for s in stopnie))
        grupy.setdefault(podpis, []).append((z,stopnie))
    wynik = {}
    for ze in grupy.values():
        if len(ze) < 2:
            continue
        if rzut is not None:
            from rt_powiazania import rzutuj
            ze = sorted(ze, key=lambda zs: -sum(rzutuj(zs[0].punkt_osi, *rzut)))
        for i in range(len(ze[0][1])):
            klucze = [('srednica', klucz_stopnia(z, ss[i])) for z,ss in ze]
            rep = klucze[0] if rzut is not None else min(klucze)
            for k in set(klucze):
                wynik[k] = (rep, len(set(klucze)))
    return wynik

