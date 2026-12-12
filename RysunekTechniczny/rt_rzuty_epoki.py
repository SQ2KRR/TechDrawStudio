"""Dodatkowe rzuty prezentacyjne z HLR. Nie zmieniają arkusza wykonawczego."""
from collections import Counter
from math import isfinite
from rt_cechy import jednostkowy
from rt_geometria import skalarny

TOL_DLUGOSCI_MM = .02


def przeciwlegle(kierunki):
    """Kierunki podpisane: przeciwna strona nie jest tym samym rzutem."""
    kierunki = [jednostkowy(k) for k in kierunki]
    wynik = []
    for k in kierunki:
        przeciwny = tuple(-x for x in k)
        if not any(skalarny(przeciwny, d) > 1-1e-7 for d in kierunki + wynik):
            wynik.append(przeciwny)
    return wynik


def podpis(dlugosci):
    """Konserwatywna heurystyka: różnice zbioru długości widocznych krawędzi.
    Równe podpisy nie dowodzą równoważności geometrii.
    """
    return Counter(round(d/TOL_DLUGOSCI_MM) for d in dlugosci
                   if isfinite(d) and d >= TOL_DLUGOSCI_MM)


def przygotuj_projekcje(page):
    from rt_wskaznik import widoki_strony
    from rt_bryla import ksztalt_globalny
    import FreeCAD as App
    import Part
    zwykle = [v for v in widoki_strony(page) if not getattr(v,'RTIzometria',False)
               and not any(v.isDerivedFrom(t) for t in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail'))
               and not getattr(v,'Perspective',False)]
    if not zwykle: raise ValueError("Brak rzutów bazowych.")
    zrodla = list(zwykle[0].Source)
    klucze = [o.Name for o in zrodla]
    if not zrodla or any([o.Name for o in v.Source]!=klucze or getattr(v,'XSource',[]) for v in zwykle):
        raise ValueError("Niejednorodne źródła rzutów.")
    ksztalty = [ksztalt_globalny(o) for o in zrodla]
    s = ksztalty[0] if len(ksztalty)==1 else Part.makeCompound(ksztalty)
    # Ograniczenie kosztu obliczeń; bardzo złożone bryły pozostają w trybie ręcznym.
    if len(s.Edges)>1500:
        App.Console.PrintWarning('Plansza: pominięto automatyczną kontrolę przeciwnych rzutów (złożony model).\n')
        raise ValueError("Model przekracza limit 1500 krawędzi.")
    return s,zwykle


class KrawedzieRzutu(list):
    """Krawędzie z udokumentowanym podzbiorem VO (visible outlines)."""
    def __init__(self):
        super().__init__(); self.kontury=[]


def projektuj(s,k):
    import FreeCAD as App, TechDraw
    # FreeCAD TechDraw.projectEx: widoczne krawędzie ostre (0) i kontury (3).
    grupy = TechDraw.projectEx(s,App.Vector(*k))
    if len(grupy)!=10: raise RuntimeError('Niezgodny kontrakt TechDraw.projectEx.')
    wynik=KrawedzieRzutu()
    for i in (0,3):
        g=grupy[i]
        if g is None or g.isNull(): continue
        # Krawędzie HLR mogą mieć tylko krzywe 2D; do pomiaru i
        # próbkowania potrzebne są ich krzywe 3D.
        if hasattr(TechDraw,'build3dCurves'):
            g=TechDraw.build3dCurves(g)
        if g is None or g.isNull(): continue
        nowe=[e for e in g.Edges if e.Length>1e-9]
        if i==3: wynik.kontury.extend(range(len(wynik),len(wynik)+len(nowe)))
        wynik.extend(nowe)
    return wynik


def linie(krawedzie):
    kreski=tuple(tuple((float(p.x),float(p.y)) for p in e.discretize(Deflection=.025)) for e in krawedzie)
    if not kreski or any(len(l)<2 for l in kreski) or sum(map(len,kreski))>50000:
        raise ValueError("Brak poprawnego rzutu lub przekroczono limit punktów.")
    return kreski


def uzupelnij(page, widoki, wymus=()):
    from rt_plansza_historyczna import Widok
    from rt_odnosniki_epoki import zrodlo_figury
    import FreeCAD as App
    if len(widoki)>=12: return list(widoki)
    try: s,zwykle=przygotuj_projekcje(page)
    except ValueError: return list(widoki)
    kierunki = [jednostkowy(tuple(v.Direction)) for v in zwykle]
    kand = przeciwlegle(kierunki)
    wymuszone = [jednostkowy(k) for k in wymus]
    # Jawny wybór płaszczyzny przez użytkownika ma pierwszeństwo.
    for k in reversed(wymuszone):
        if not any(skalarny(k,d)>1-1e-7 for d in kierunki):
            kand = [k]+[d for d in kand if skalarny(k,d)<1-1e-7]
    wynik=list(widoki)
    liczba=sum(len(l) for w in widoki for l in (*w.kreski,*w.cienie))
    for k in kand[:3]:
        if len(wynik)>=12: break
        try:
            nowy=projektuj(s,k)
            if not nowy: continue
            jawny=any(skalarny(k,d)>1-1e-7 for d in wymuszone)
            kreski=linie(nowy)
            if not jawny:
                from rt_dowod_rzutow import zgodne_probki
                try:
                    if zgodne_probki(kreski,linie(projektuj(s,tuple(-x for x in k)))): continue
                except (ValueError,RuntimeError,TypeError,AttributeError,OverflowError):
                    # Brak dowodu podobieństwa nie uzasadnia pominięcia strony.
                    pass
            if not kreski or any(len(l)<2 for l in kreski): continue
            ile=sum(len(l) for l in kreski)
            if ile>50000 or liczba+ile>300000: continue
            liczba+=ile
            nazwa='Widok uzupełniający'
            for i,os in enumerate('XYZ'):
                if abs(k[i])>1-1e-7:
                    nazwa='Widok od '+('+' if k[i]>0 else '-')+os
                    break
            wynik.append(Widok(nazwa,kreski,kontury=tuple(getattr(nowy,'kontury',())),zrodlo=zrodlo_figury(zwykle[0])))
        except Exception as e:
            App.Console.PrintWarning('Plansza: nie ukończono rzutu uzupełniającego: '+str(e)+'\n')
    return wynik


def izometria_prezentacyjna(page, przygotowane=None):
    """Prawdziwy rzut HLR z bryły bazowej, bez dodawania obiektu do FCStd.
    Brak zgodności układu osi z teselacją oznacza brak cieniowania, nie
    domyślne kreskowanie. Natywna izometria nadal ma pierwszeństwo.
    """
    from rt_izometria import osie_izometrii
    from rt_plansza_historyczna import Widok
    from rt_odnosniki_epoki import zrodlo_figury
    s,zwykle=przygotowane if przygotowane is not None else przygotuj_projekcje(page)
    front=zwykle[0]
    n,_=osie_izometrii(tuple(front.Direction),tuple(front.XDirection))
    krawedzie=projektuj(s,n)
    return Widok('Izometria bryły bazowej',linie(krawedzie),True,kontury=tuple(getattr(krawedzie,'kontury',())),zrodlo=zrodlo_figury(front))


def zapewnij_izometrie(page,widoki):
    """Nie kasuj wybranych figur ani nie zastępuj nieudanego HLR atrapą."""
    from rt_plansza_historyczna import _sprawdz
    wynik=list(widoki)
    if not any(w.izometria for w in wynik):
        if len(wynik)>=12: raise ValueError('Brak miejsca na dodatkową izometrię; ogranicz liczbę figur.')
        wynik.append(izometria_prezentacyjna(page))
    _sprawdz(wynik)
    return wynik
