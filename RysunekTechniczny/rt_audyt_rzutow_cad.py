"""Diagnostyka brakujących przeciwległych rzutów w zestawie arkuszy.
Odczyt HLR w głównym wątku CAD. Nie dodaje widoków ani wymiarów.
"""
from rt_odbior_wykonawczy import Pozycja
from rt_wybor_rzutow import nazwa, unikalne
from rt_dowod_rzutow import brakujace


def pozycje_brakow(kierunki, projektuj, probkuj, obiekt):
    wynik=[]
    for k,stan in brakujace(unikalne(kierunki),projektuj,probkuj):
        n=nazwa(k)
        if stan=='rozne_probki':
            wynik.append(Pozycja('rzut_przeciwny','uzupelnij',n+': brak w zestawie arkuszy; próbki widocznych krawędzi różnią się od strony przeciwnej. Sprawdź potrzebę rzutu lub przekroju.',obiekt))
        elif stan=='nieustalone':
            wynik.append(Pozycja('rzut_przeciwny','nieustalone',n+': nie ukończono porównania HLR.',obiekt))
        else:
            wynik.append(Pozycja('rzut_przeciwny','sprawdz',n+': próbki podobne; nie dowodzi to identyczności cech ani głębokości. Potwierdź pominięcie.',obiekt))
    return wynik


def audyt(strony):
    from rt_rzuty_epoki import przygotuj_projekcje, projektuj, linie
    from rt_wskaznik import widoki_strony
    from rt_wybor_rzutow import dodatkowy
    grupy={}; wynik=[]
    for p in strony:
        try:
            zwykle=[v for v in widoki_strony(p) if not dodatkowy(v) and not getattr(v,'Perspective',False)]
            if not zwykle: raise ValueError('Brak rzutów podstawowych.')
            klucz=tuple(o.Name for o in zwykle[0].Source)
            if not klucz or any(tuple(o.Name for o in v.Source)!=klucz or getattr(v,'XSource',[]) for v in zwykle):
                raise ValueError('Niejednorodne źródła rzutów.')
            if klucz not in grupy: grupy[klucz]=(p,[])
            grupy[klucz][1].extend(tuple(v.Direction) for v in zwykle)
        except (ValueError,RuntimeError,AttributeError,TypeError) as e:
            wynik.append(Pozycja('rzuty','nieustalone',str(e),p.Name))
    for p,kierunki in grupy.values():
        try:
            s,_=przygotuj_projekcje(p)
            wynik.extend(pozycje_brakow(kierunki,lambda k:projektuj(s,k),linie,p.Name))
        except (ValueError,RuntimeError,AttributeError,TypeError,OverflowError) as e:
            wynik.append(Pozycja('rzuty','nieustalone','Nie ukończono audytu przeciwległych stron: '+str(e),p.Name))
    return wynik
