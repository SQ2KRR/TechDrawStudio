"""Obliczenia rzutu izometrycznego i jego rezerwacji miejsca (mm papieru)."""
from rt_cechy import jednostkowy, prostopadly
from rt_geometria import wektorowy
from rt_dodatkowe_widoki import miejsce, obrys
from rt_uklad import SKALE


def osie_izometrii(n,x):
    n=jednostkowy(n); x=prostopadly(n,x); y=wektorowy(n,x)
    # Widz od przodu, lewej strony i góry. Wszystkie trzy osie mają
    # jednakowe skrócenie, poziom obrazu wynika z poziomu rzutu głównego.
    ni=jednostkowy(tuple(a-b+c for a,b,c in zip(n,x,y)))
    xi=jednostkowy(tuple(a+b for a,b in zip(n,x)))
    return ni,xi


def planuj_izometrie(rozmiary,skala_glowna,granice,przeszkody,zapas=8., *, glowny=None):
    w,h=rozmiary[:2]
    # Izometria ma pozostać dodatkiem do rzutu z wymiarami.
    # Limit dotyczy rozmiaru obrysu na papierze, a nie samej podziałki.
    limit = skala_glowna
    if glowny is not None:
        bok = max(glowny[1]-glowny[0], glowny[3]-glowny[2])
        limit = min(limit, 1.05 * bok / max(w, h))
    skale = {q for q in SKALE if min(.2, limit) <= q <= limit}
    if not skale or limit == skala_glowna:
        skale.add(limit)
    for s in sorted(skale, reverse=True):
        szer, wys = w*s+2*zapas, h*s+2*zapas
        if glowny is None:
            preferowany = (granice[1],granice[3])
        else:
            preferowany = (glowny[1] + szer/2 + zapas, (glowny[2]+glowny[3])/2)
        xy=miejsce(granice,przeszkody,szer,wys,preferowany)
        if xy is not None: return s,xy,obrys(xy,szer,wys)
    return None


def pomocnicza(v):
    # Własne, jawnie oznaczone widoki; obcego rzutu nie klasyfikujemy po nazwie.
    return getattr(v,'RTIzometria',False) is True
