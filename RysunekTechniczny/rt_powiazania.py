"""Jednoznaczne dopasowanie pełnych obrzeży walcowych 3D do okręgów 2D.
Milimetry modelu, współrzędne rzutu z osią Y w górę. Bez zależności CAD.
Nie ustala widoczności ani nie interpretuje norm gwintów.
"""
from dataclasses import dataclass
from math import dist, isfinite
from rt_cechy import jednostkowy, odejmij, prostopadly
from rt_geometria import skalarny, wektorowy
from rt_otwory import punkt

TOL_POZ = 1e-4  # mm: tolerancja dopasowania geometrii rzutu, nie wykonawcza
TOL_OS = 1e-7
RODZAJE_OTWOROW = frozenset(('przelotowy', 'przelotowy_stopniowany',
    'slepy_plaski', 'slepy_plaski_stopniowany'))


@dataclass(frozen=True)
class Obrzeze:
    srodek: tuple
    os: tuple
    promien: float
    pelne: bool = True


@dataclass(frozen=True)
class OkragRzutu:
    ref: str
    srodek: tuple
    promien: float
    pelny: bool = True
    poczatek: float = 0.
    rozpietosc: float = 0.  # tylko rzeczywiście widoczny łuk, stopnie


@dataclass(frozen=True)
class Powiazanie:
    klucz: tuple  # źródło + identyfikatory ścian jednego zespołu + średnica
    ref: str
    srodek: tuple
    srednica: float


def rownolegle(a, b):
    a, b = jednostkowy(a), jednostkowy(b)
    return min(dist(a,b), dist(a,tuple(-v for v in b))) <= TOL_OS


def rzutuj(p, centrum, n, x):
    n = jednostkowy(n); x = prostopadly(n,x); y = wektorowy(n,x)
    d = odejmij(p,centrum)
    return skalarny(d,x), skalarny(d,y)


def blisko(a, b, tol=TOL_POZ):
    return abs(a.promien-b.promien)<=tol and dist(a.srodek,b.srodek)<=tol


def klucz_stopnia(z,s):
    # Tylko przylegające stopnie o identycznym promieniu. Dwa końce
    # wałka oddzielone inną średnicą nie są tą samą cechą.
    grupa=[]
    for q in z.stopnie:
        if grupa and (abs(grupa[-1].koniec-q.poczatek)>1e-6 or
                      abs(grupa[0].promien-q.promien)>1e-9):
            if s in grupa: break
            grupa=[]
        grupa.append(q)
    return (z.zrodlo,tuple(q.sciana for q in grupa),grupa[0].promien)


def wybierz_luk(kola):
    """Pełny okrąg lub rzeczywisty łuk co najmniej 180°. Gdy HLR
    podzielił okrąg, wymagamy rozłącznych kątowo krawędzi bez duplikatów.
    Nadal potrzebny jednoznaczny dowód właściciela 3D.
    """
    from rt_geometria import suma_wycinkow
    if len(kola)==1 and kola[0].pelny: return kola[0]
    if not kola or any(o.pelny or not isfinite(o.poczatek) or not isfinite(o.rozpietosc) or not 0<o.rozpietosc<360 for o in kola): return None
    if len({o.ref for o in kola})!=len(kola): return None
    suma=sum(o.rozpietosc for o in kola)
    if abs(suma-suma_wycinkow([(o.poczatek,o.rozpietosc) for o in kola]))>.001: return None
    pas=[o for o in kola if o.rozpietosc>=180-1e-6]
    return min(pas,key=lambda o:(-o.rozpietosc,o.ref)) if pas else None


def przypisz(zs, obrz, kola, centrum, n, x):
    """Wymaga pełnego rzeczywistego obrzeża 3D i widocznej krawędzi kołowej.
    Wszystkie obrzeża źródła, również niepotwierdzone otwory, są konkurentami.
    Dwa obrzeża tej samej cechy mogą rzutować się na jeden okrąg; konkurencja
    różnych stopni/cech blokuje automatyczne przypisanie. Bez wyboru po promieniu.
    """
    n = jednostkowy(n); x = prostopadly(n,x)
    zs=list(zs); obrz=list(obrz); kola=list(kola)
    kandydaci=[]; uwagi=[]; trafienia=[]
    for z in zs:
        if not rownolegle(z.os,n): continue
        for s in z.stopnie:
            if s.promien<=0 or not isfinite(s.promien): continue
            k=klucz_stopnia(z,s)
            konce=[punkt(z.punkt_osi,z.os,t) for t in (s.poczatek,s.koniec)]
            trafienia.append((k,z,s,konce))
    for b in obrz:
        if not rownolegle(b.os,n): continue
        projekcja=OkragRzutu('',rzutuj(b.srodek,centrum,n,x),b.promien,b.pelne)
        wlasciciele=set()
        for k,z,s,konce in trafienia:
            if abs(s.promien-b.promien)<=TOL_POZ and any(dist(p,b.srodek)<=TOL_POZ for p in konce):
                # Sztuczny szew o tej samej średnicy w tym samym ciągłym zespole
                # traktujemy jako jedną informację średnicową, bez utraty listy ścian.
                wlasciciele.add(k)
        kandydaci.append((projekcja,wlasciciele))
    wynik=[]; obsluzone=set()
    for k,z,s,konce in trafienia:
        if z.rodzaj not in RODZAJE_OTWOROW and z.rodzaj not in ('profil_zewnetrzny','srednica_przycieta'): continue
        klucz=k
        if klucz in obsluzone: continue
        obsluzone.add(klucz)
        cel=OkragRzutu('',rzutuj(konce[0],centrum,n,x),s.promien)
        dop=[b for b in kandydaci if blisko(b[0],cel)]
        pas=wybierz_luk([o for o in kola if blisko(o,cel)])
        opis=f'{z.zrodlo} / Face{s.sciana} Ø{2*s.promien:g}'
        if not dop or not any(b.pelny and w=={klucz} for b,w in dop):
            uwagi.append(opis+': brak potwierdzonego obrzeża 3D.'); continue
        if any(w!={klucz} for _,w in dop):
            uwagi.append(opis+': nakładające się obrzeża różnych cech.'); continue
        if pas is None:
            uwagi.append(opis+': brak jednoznacznej widocznej krawędzi kołowej (minimum półokrąg).'); continue
        wynik.append(Powiazanie(klucz,pas.ref,pas.srodek,2*s.promien))
    # W razie konfliktu po stronie 2D nie wybieramy arbitralnie.
    refs=[p.ref for p in wynik]
    for r in sorted(set(refs)):
        if refs.count(r)>1: uwagi.append(r+': kilka cech pasuje do tej samej krawędzi.')
    return [p for p in wynik if refs.count(p.ref)==1],uwagi
