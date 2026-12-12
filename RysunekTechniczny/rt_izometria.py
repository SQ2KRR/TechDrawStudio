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


def planuj_izometrie(rozmiary,skala_glowna,granice,przeszkody,zapas=8.):
    w,h=rozmiary[:2]
    # Nie zmniejszamy rzutów wykonawczych tylko dla widoku pomocniczego.
    # Podziałki zalecane, nie mniejsze niż 1:5 lub skala główna dla wielkich części.
    for s in sorted({skala_glowna,*(q for q in SKALE if min(.2,skala_glowna)<=q<=skala_glowna)},reverse=True):
        xy=miejsce(granice,przeszkody,w*s+2*zapas,h*s+2*zapas,(granice[1],granice[3]))
        if xy is not None: return s,xy,obrys(xy,w*s+2*zapas,h*s+2*zapas)
    return None


def pomocnicza(v):
    # Własne, jawnie oznaczone widoki; obcego rzutu nie klasyfikujemy po nazwie.
    return getattr(v,'RTIzometria',False) is True
