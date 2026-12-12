"""Wymiary głębokości z osiowych przekrojów. Wszystkie współrzędne w mm modelu.
Nie interpretuje skoku gwintu, dna stożkowego ani baz funkcjonalnych.
"""
from math import dist, isfinite
from rt_cechy import jednostkowy, prostopadly, odejmij
from rt_geometria import skalarny, wektorowy
from rt_otwory import punkt
from rt_powiazania import TOL_POZ, rownolegle, rzutuj


def uporzadkuj(z):
    """Wybierz udowodniony wlot. Dla przelotu tylko monotoniczny profil od większego wlotu."""
    from rt_plan_calego import grupy_stopni
    if z.rodzaj.startswith('slepy_plaski') and len(z.wloty)==1 and z.wloty[0] in (-1,1):
        wej=z.wloty[0]
    elif z.rodzaj=='przelotowy_stopniowany' and z.wloty==(-1,1):
        r=[s.promien for s in z.stopnie]
        if r[0]>r[-1]+TOL_POZ and all(a>=b for a,b in zip(r,r[1:])): wej=-1
        elif r[-1]>r[0]+TOL_POZ and all(a<=b for a,b in zip(r,r[1:])): wej=1
        else: return None
    else: return None
    grupy=list(grupy_stopni(z).values())
    if wej==1: grupy=[list(reversed(g)) for g in reversed(grupy)]
    od=lambda g: g[0].poczatek if wej==-1 else g[0].koniec
    do=lambda g: g[-1].koniec if wej==-1 else g[-1].poczatek
    return wej,[(od(g),do(g),g[0].promien,tuple(s.sciana for s in g)) for g in grupy]


def cele(z):
    """Niezależne informacje: głębokość całkowita ślepego, głębokości uskoków od wlotu."""
    uporz=uporzadkuj(z)
    if uporz is None: return []
    wej,grupy=uporz; pocz=grupy[0][0]
    k=(z.zrodlo,tuple(s.sciana for s in z.stopnie))
    return [(('glebokosc',k,wej,g[3]),pocz,g[1],abs(g[1]-pocz)) for i,g in enumerate(grupy)
            if i<len(grupy)-1 or z.rodzaj.startswith('slepy_plaski')]


def _pasujacy(odcinki,a,b):
    from rt_plan_calego import zgodny_odcinek
    pas=[o for o in odcinki if zgodny_odcinek(o,a,b)]
    return pas[0] if len(pas)==1 else None


def _punkt(punkty,p):
    pas=[r for r,q in punkty if dist(q,p)<=TOL_POZ]
    return pas[0] if len(pas)==1 else None


def glebokosci(zs, przeciecie, widoczne, punkty, centrum, n, x):
    """Płaszczyzna musi zawierać oś otworu; potwierdzamy obie ściany każdego
    stopnia w niezależnym przecięciu BREP i w HLR. Nie mierzymy cięciwy poza osią.
    Dla wlotu wymagamy odcinków płaskiej powierzchni wejścia po obu stronach.
    Wymiarujemy od wlotu do uskoku/dna; punkt musi być natywny i jednoznaczny.
    """
    from rt_plan_calego import Pomiar
    n=jednostkowy(n); x=prostopadly(n,x); y=wektorowy(n,x)
    wynik=[]; uwagi=[]
    for z in zs:
        wymagane=cele(z)
        if not wymagane: continue
        opis=f'{z.zrodlo} {tuple(s.sciana for s in z.stopnie)}'
        if abs(skalarny(z.os,n))>1e-7 or abs(skalarny(odejmij(z.punkt_osi,centrum),n))>1e-6:
            uwagi.append(opis+': przekrój nie przechodzi przez oś otworu.'); continue
        if rownolegle(z.os,x): os=0
        elif rownolegle(z.os,y): os=1
        else:
            uwagi.append(opis+': oś otworu nie jest pozioma ani pionowa.'); continue
        wej,grupy=uporzadkuj(z)
        def naroze(t,r,znak):
            p=list(rzutuj(punkt(z.punkt_osi,z.os,t),centrum,n,x)); p[1-os]+=znak*r; return tuple(p)
        # Dowód ścian każdego odcinka. Nie sklejamy przyciętych krawędzi na siłę.
        linie=[]
        for a,b,r,_ in grupy:
            for znak in (-1,1):
                u,v=naroze(a,r,znak),naroze(b,r,znak)
                s=_pasujacy(przeciecie,u,v); w=_pasujacy(widoczne,u,v)
                if s is None or w is None: break
                linie.append(w)
            else: continue
            break
        if len(linie)!=2*len(grupy) or len({o.ref for o in linie})!=len(linie):
            uwagi.append(opis+': brak obu jednoznacznych ścian każdego stopnia.'); continue
        # Wlot: płaska powierzchnia prostopadła do osi, od obrzeża na zewnątrz.
        a,_,r,_=grupy[0]
        def powierzchnia_wlotu(znak):
            p=naroze(a,r,znak); pas=[]
            for o in przeciecie:
                for u,v in ((o.a,o.b),(o.b,o.a)):
                    if (dist(u,p)<=TOL_POZ and abs(v[os]-p[os])<=1e-6
                            and znak*(v[1-os]-p[1-os])>TOL_POZ): pas.append(o)
            return len(pas)==1 and _pasujacy(widoczne,pas[0].a,pas[0].b) is not None
        if not all(powierzchnia_wlotu(znak) for znak in (-1,1)):
            uwagi.append(opis+': nie potwierdzono płaskiej powierzchni wejścia.'); continue
        # Każdy uskok musi mieć rzeczywistą płaską krawędź przejścia po obu stronach.
        if any(_pasujacy(przeciecie,naroze(g[1],g[2],znak),naroze(h[0],h[2],znak)) is None
               or _pasujacy(widoczne,naroze(g[1],g[2],znak),naroze(h[0],h[2],znak)) is None
               for g,h in zip(grupy,grupy[1:]) for znak in (-1,1)):
            uwagi.append(opis+': nie potwierdzono obu krawędzi uskoku.'); continue
        # Ślepy: niezależny dowód dna na płaszczyźnie cięcia, nie sama długość walca.
        if z.rodzaj.startswith('slepy_plaski'):
            _,b,r,_=grupy[-1]; u,v=naroze(b,r,-1),naroze(b,r,1)
            if _pasujacy(przeciecie,u,v) is None or _pasujacy(widoczne,u,v) is None:
                uwagi.append(opis+': nie potwierdzono pełnego płaskiego dna w przekroju.'); continue
        for kl,a,b,wartosc in wymagane:
            if not isfinite(wartosc) or wartosc<=TOL_POZ: continue
            g=next(g for g in grupy if g[3]==kl[-1]); r0=grupy[0][2]; r=g[2]
            # Po obu stronach mogą istnieć równoważne referencje; wybór dodatniej jest deterministyczny.
            pary=[]
            for znak in (1,-1):
                u,v=naroze(a,r0,znak),naroze(b,r,znak)
                ru,rv=_punkt(punkty,u),_punkt(punkty,v)
                if ru and rv and ru!=rv and abs(abs(u[os]-v[os])-wartosc)<=TOL_POZ:
                    pary.append((ru,rv,u,v))
            if not pary:
                uwagi.append(opis+': brak jednoznacznych wierzchołków głębokości.'); continue
            ru,rv,u,v=pary[0]
            alt=tuple(((r1,r2),a1,b1) for r1,r2,a1,b1 in pary[1:])
            wynik.append(Pomiar(kl,('DistanceX','DistanceY')[os],(ru,rv),u,v,wartosc,
                                 tuple(refs for refs,_,_ in alt),alt))
    # Dwie cechy o tych samych referencjach nie mogą zostać wymiarowane arbitralnie.
    refs=[tuple(sorted(p.refs)) for p in wynik]
    for r in sorted(set(refs)):
        if refs.count(r)>1: uwagi.append(str(r)+': konflikt referencji kilku głębokości.')
    return [p for p in wynik if refs.count(tuple(sorted(p.refs)))==1],uwagi


def format_pomiaru(tekst,rodzaj,pcd=False):
    """Zachowawcza akceptacja pojedynczego natywnego pola liczbowego.
    Opisy użytkownika (np. 2×, gwint, stała liczba) pozostają do kontroli,
    nie są traktowane jako potwierdzenie zwykłej średnicy lub odległości.
    """
    import re
    # TechDraw używa printf-owego pola liczbowego; dopuszczamy symbol średnicy
    # oraz jednostkę mm, nie dodatkową stałą liczbę ani dowolny tekst.
    if pcd and rodzaj!='Distance': return False
    # Krotność „4×” tylko przed symbolem średnicy otworów grupy (rt_plan_calego.grupy_otworow).
    symbol=r'[Ø⌀ø]\s*' if pcd else {'Diameter':r'(?:\d+\s*[×x]\s*[Ø⌀ø]\s*|(?:[Ø⌀ø]\s*)?)','Radius':r'(?:R\s*)?'}.get(rodzaj,'')
    sufiks=r'\s+PCD' if pcd else ''
    return re.fullmatch(r'\s*'+symbol+r'%[-+ #0]*\d*(?:\.\d+)?[fFgGeEw]\s*(?:mm)?'+sufiks+r'\s*',tekst) is not None


def format_glebokosci(wartosc):
    """Zgodność ze starszymi wywołaniami; wspólny format wszystkich wymiarów 3D."""
    from rt_format_wymiaru import format_liczbowy
    return format_liczbowy(wartosc,'DistanceX')
