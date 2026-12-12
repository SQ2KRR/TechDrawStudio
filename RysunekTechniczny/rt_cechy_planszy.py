"""Dane technologiczne planszy z jawnych operacji i metadanych modelu.
Geometria pozostaje bez zmian. Odnośnik tylko do potwierdzonej ściany.
"""
from dataclasses import replace


import re

# W zespole wymieniamy tylko cechy, które niosą informację wykonawczą.
# Zwykłe otwory i tak podsumowuje zdanie „Otwory: …” z opisu modelu.
CECHY_ZESPOLU = ('gwint', 'wzor_otworow', 'wielowypust', 'moletowanie', 'faktura')


# Kolejność ważności opisu jednej ściany należącej do kilku cech.
PIERWSZENSTWO = ('gwint', 'moletowanie', 'faktura', 'wielowypust', 'wzor_otworow', 'otwor')


def _istotna_w_zespole(cecha):
    # „2× otwór Ø14” to tylko para otworów; wzór liczy się, gdy leży na okręgu podziałowym.
    if cecha.rodzaj == 'wzor_otworow':
        return ' na Ø' in cecha.opis
    return cecha.rodzaj in CECHY_ZESPOLU


def czytelne_nazwy(etykiety):
    """„Boom001” → „Boom”, o ile skrócona nazwa pozostaje jednoznaczna.

    Łącza w złożeniu FreeCAD dostają przyrostek numeru; na planszy jest on szumem.
    „BucketLink003” i „BucketLink004” zostają bez zmian, bo skrót byłby wspólny.
    """
    rozne = list(dict.fromkeys(str(e) for e in etykiety))
    krotkie = {e: re.sub(r'\d{3}$', '', e.strip()).strip() or e.strip() for e in rozne}
    licznik = {}
    for k in krotkie.values():
        licznik[k] = licznik.get(k, 0) + 1
    mapa = {e: (k if licznik[k] == 1 else e.strip()) for e, k in krotkie.items()}
    return tuple(mapa[str(e)] for e in etykiety)


def opisy_i_sciany(obs, *, tylko_opisy=False):
    """Zwięzłe opisy cech (gwint, moletowanie, wielowypust, wzory otworów) i ich ściany.

    Źródłem jest rozpoznanie BREP z danymi PartDesign::Hole i Surface Studio
    (rt_rozpoznanie_cech). Tekst ma postać zapisu warsztatowego, np.
    „Gwint M3 – 6H”, „Moletowanie RGE 1 DIN 82 na Ø40”.
    """
    from rt_rozpoznanie_cech import rozpoznaj, opisy
    zdania = []
    przypisania = {}
    zespol = len(obs) > 1
    nazwy = czytelne_nazwy([getattr(o, 'Label', '') for o in obs])
    for i, src in enumerate(obs):
        try:
            r = rozpoznaj(src)
        except (ValueError, RuntimeError, AttributeError, TypeError) as e:
            zdania.append('Nie rozpoznano cech bryły ' + str(getattr(src, 'Label', '')) + ': ' + str(e))
            continue
        cechy = [c for c in r.cechy if _istotna_w_zespole(c)] if zespol else r.cechy
        for z in opisy(cechy):
            # Bez nazwy części zdanie „2× otwór Ø14” w zespole nic nie mówi.
            zdania.append((nazwy[i] + ': ' if zespol else '') + z.rstrip('.') + '.')
        if tylko_opisy:
            continue
        for c in r.cechy:
            if c.rodzaj not in PIERWSZENSTWO:
                continue
            ranga = PIERWSZENSTWO.index(c.rodzaj)
            krotki = c.opis[:1].upper() + c.opis[1:]
            for j in c.sciany:
                przypisania.setdefault((i, j), []).append((ranga, krotki))
    wynik = {}
    for klucz, opisy_sciany in przypisania.items():
        # Gwintowany otwór jest też otworem pod gwint — na rysunku liczy się gwint.
        najlepsza = min(r for r, _ in opisy_sciany)
        wynik[klucz] = '; '.join(dict.fromkeys(t for r, t in opisy_sciany if r == najlepsza))
    return tuple(dict.fromkeys(zdania)), wynik


def oznacz_figury(figury, przypisania, *, zrodlo=None):
    """Kopie figur: nie zmieniamy pamięci HLR ani opisów innych ścian."""
    from rt_scena_epoki import Cecha
    wynik=[]
    for f in figury:
        # Przekrój ma mapę ścian potwierdzoną geometrią (rt_scena_cad._mapa_po_cieciu).
        if zrodlo is not None and f.zrodlo!=zrodlo:
            wynik.append(f); continue
        if not any(k in przypisania and sid in f.sciany for sid,k in f.sciany_zrodla.items()):
            wynik.append(f); continue
        sciany=dict(f.sciany); cechy=dict(f.cechy); nr=max(cechy,default=-1)+1
        for sid,klucz in f.sciany_zrodla.items():
            if sid not in sciany or klucz not in przypisania: continue
            opis=przypisania[klucz]; sc=sciany[sid]
            # Stary opis grupowy pozostaje dla pozostałych ścian, ale nie jako osierocona litera.
            waga=cechy[sc.cecha].waga if sc.cecha in cechy else 1.
            cechy[nr]=Cecha(nr,opis,waga); sciany[sid]=replace(sc,cecha=nr); nr+=1
        uzyte={s.cecha for s in sciany.values()}
        cechy={k:v for k,v in cechy.items() if k in uzyte}
        wynik.append(replace(f,sciany=sciany,cechy=cechy))
    return wynik
