"""Rozsuwa bryły ilustracji wzdłuż osi ekranu, nie wyznacza kolejności montażu."""
from math import isfinite


def przesuniecia(przedzialy, odstep):
    p=tuple((float(a),float(b)) for a,b in przedzialy)
    if len(p)<2: raise ValueError('Widok rozstrzelony wymaga co najmniej dwóch odrębnych brył.')
    if not isfinite(odstep) or odstep<=0 or any(not isfinite(a) or not isfinite(b) or a>b for a,b in p):
        raise ValueError('Nieprawidłowe przedziały rozsunięcia.')
    kolejnosc=sorted(range(len(p)),key=lambda i:(sum(p[i])/2,i))
    wynik=[0.]*len(p); koniec=None
    for i in kolejnosc:
        a,b=p[i]; wynik[i]=max(0.,koniec+odstep-a) if koniec is not None else 0.
        koniec=b+wynik[i]
    srodek=(min(a for a,b in p)+max(b for a,b in p))/2
    nowy=(min(a+d for (a,b),d in zip(p,wynik))+max(b+d for (a,b),d in zip(p,wynik)))/2
    return tuple(d+srodek-nowy for d in wynik)
