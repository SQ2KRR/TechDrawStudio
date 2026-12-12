"""Porównanie położenia widocznych krawędzi, nie tylko ich długości.
Wynik dodatni oznacza zgodność próbek, nie dowód tożsamości bryły.
Wszystkie współrzędne w mm modelu. Nie dopasowujemy osobno każdej krawędzi.
"""
from collections import Counter
from math import isfinite

TOL_PROBKI_MM = .001
LIMIT_PUNKTOW = 50000


def _sprawdz(kreski):
    if not kreski or sum(map(len,kreski)) > LIMIT_PUNKTOW:
        raise ValueError('Brak próbek lub przekroczono limit porównania rzutów.')
    if any(len(l)<2 or any(len(p)!=2 or not all(isfinite(x) for x in p) for p in l) for l in kreski):
        raise ValueError('Nieprawidłowe próbki rzutu.')


def _podpis(kreski, sx, sy):
    x0=min(sx*x for l in kreski for x,y in l)
    y0=min(sy*y for l in kreski for x,y in l)
    wynik=Counter()
    for l in kreski:
        p=tuple((round((sx*x-x0)/TOL_PROBKI_MM),round((sy*y-y0)/TOL_PROBKI_MM)) for x,y in l)
        # Odwrócenie parametryzacji otwartej krawędzi nie zmienia konturu.
        wynik[min(p,p[::-1])]+=1
    return wynik


def zgodne_probki(a,b):
    """Dopuszcza translację całego rzutu i zmianę znaku osi, nie dowolne
    przesuwanie cech. Różne podziały krzywych mogą dać fałszywy alarm;
    to celowo bezpieczniejszy kierunek błędu niż pominięcie widoku.
    """
    _sprawdz(a); _sprawdz(b)
    if len(a)!=len(b) or sum(map(len,a))!=sum(map(len,b)): return False
    p=_podpis(a,1,1)
    return any(p==_podpis(b,sx,sy) for sx,sy in ((1,1),(-1,1),(1,-1),(-1,-1)))


def brakujace(kierunki, projektuj, probkuj):
    """Zwraca (kierunek, stan) dla przeciwległych brakujących stron.
    Wyjątek HLR nie może stać się potwierdzeniem równoważności.
    """
    from rt_rzuty_epoki import przeciwlegle
    wynik=[]
    for k in przeciwlegle(kierunki):
        try:
            a=probkuj(projektuj(k)); b=probkuj(projektuj(tuple(-x for x in k)))
            stan='podobne_probki' if zgodne_probki(a,b) else 'rozne_probki'
        except (ValueError,RuntimeError,TypeError,AttributeError,OverflowError):
            stan='nieustalone'
        wynik.append((k,stan))
    return tuple(wynik)
