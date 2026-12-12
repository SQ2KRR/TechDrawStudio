"""Rozmieszczenie niezależnych widoków z zachowaniem skali i obszarów zablokowanych.
Wszystkie obwiednie są w mm papieru. Brak wyniku nie upoważnia do przesuwania.
"""
from dataclasses import dataclass
from math import dist, isfinite
from rt_dodatkowe_widoki import miejsce, miesci, poprawny, obrys


@dataclass(frozen=True)
class Blok:
    nazwa: str
    obwiednia: tuple
    zablokowany: bool = False


def srodek(r):
    return ((r[0]+r[1])/2,(r[2]+r[3])/2)


def przesun(r,xy):
    x,y=xy
    return r[0]+x,r[1]+x,r[2]+y,r[3]+y


def planuj_bloki(granice, bloki, przeszkody=()):
    """Kilka deterministycznych kolejności. Jeśli układ jest poprawny, nie ruszaj.
    Brak rozwiązania oznacza brak bezpiecznej propozycji, nie dowód niemożliwości.
    Zwraca przesunięcia względem obecnego położenia albo None (bez zmian).
    """
    bloki=list(bloki); przeszkody=list(przeszkody)
    if len(bloki)>12 or len({b.nazwa for b in bloki})!=len(bloki):
        raise ValueError('Wymagane do 12 różnych bloków.')
    if not poprawny(granice) or not all(poprawny(r) for r in przeszkody) or not all(poprawny(b.obwiednia) for b in bloki):
        raise ValueError('Nieprawidłowa obwiednia.')
    stale=przeszkody+[b.obwiednia for b in bloki if b.zablokowany]
    ruch=[b for b in bloki if not b.zablokowany]
    if any(not miesci(b.obwiednia,granice,przeszkody+[o.obwiednia for o in bloki if o.zablokowany and o!=b]) for b in bloki if b.zablokowany):
        return None
    if all(miesci(b.obwiednia,granice,stale+[o.obwiednia for o in ruch if o!=b]) for b in ruch):
        return {b.nazwa:(0.,0.) for b in ruch}
    w=lambda b:b.obwiednia[1]-b.obwiednia[0]
    h=lambda b:b.obwiednia[3]-b.obwiednia[2]
    kolejnosci=[sorted(ruch,key=lambda b:(-f(b),b.nazwa)) for f in (lambda b:w(b)*h(b),w,h,lambda b:max(w(b),h(b)))]
    kolejnosci += [sorted(ruch,key=lambda b:b.nazwa), sorted(ruch,key=lambda b:b.nazwa,reverse=True)]
    kand=[]
    for kolejnosc in kolejnosci:
        zajete=stale.copy(); wynik={}
        for b in kolejnosc:
            r=b.obwiednia; c=srodek(r)
            xy=miejsce(granice,zajete,w(b),h(b),c)
            if xy is None: break
            delta=(xy[0]-c[0],xy[1]-c[1]); wynik[b.nazwa]=delta
            zajete.append(przesun(r,delta))
        else:
            kand.append(wynik)
    return min(kand,key=lambda p:(sum(dist((0,0),d) for d in p.values()),tuple(sorted(p.items())))) if kand else None
