"""Minimalny zestaw rzutów dla jawnego, skończonego inwentarza wymagań.
Inspiracja free-drawing (MIT). W odróżnieniu od preselekcji kierunkowej
używamy kandydatów z istniejącego planu BREP/HLR. Nie kasujemy rzutów.
"""
from itertools import combinations
from collections import defaultdict
from math import isfinite

LIMIT_WIDOKOW = 16


def minimum(pokrycie, wymagane, zachowaj=(), zaleznosci=None):
    """Dokładne pokrycie zbioru (maks. 16 widoków); stabilny remis po nazwach.
    Brak pokrycia jest jawny. Wynik nie dowodzi kompletności całego detalu.
    """
    widoki=tuple(sorted(pokrycie)); wymagane=set(wymagane); zachowaj=set(zachowaj)
    if len(widoki)>LIMIT_WIDOKOW: raise ValueError('Ponad 16 widoków: ogranicz zakres analizy.')
    if not zachowaj<=set(widoki): raise ValueError('Nieznany widok obowiązkowy.')
    zaleznosci={k:set(v) for k,v in (zaleznosci or {}).items()}
    if any(k not in pokrycie or not v<=set(widoki) for k,v in zaleznosci.items()):
        raise ValueError('Nieustalona zależność widoków.')
    # Zamiana zbiorów na maski bitowe: stały koszt każdej kombinacji,
    # również gdy inwentarz zawiera setki wymagań.
    dostepne=set().union(*(set(pokrycie[w]) for w in widoki))
    brak=wymagane-dostepne; cel=wymagane-brak
    indeks={k:i for i,k in enumerate(sorted(cel,key=repr))}
    maski={w:sum(1<<indeks[k] for k in set(pokrycie[w]) & cel) for w in widoki}
    pelna=(1<<len(cel))-1
    pozostale=tuple(w for w in widoki if w not in zachowaj)
    for n in range(len(pozostale)+1):
        for dodane in combinations(pozostale,n):
            wybrane=zachowaj|set(dodane)
            if not all(zaleznosci.get(w,set())<=wybrane for w in wybrane): continue
            maska=0
            for w in wybrane: maska |= maski[w]
            if maska==pelna:
                return tuple(sorted(wybrane)),tuple(sorted(brak,key=repr))
    raise ValueError('Nie znaleziono zestawu z zachowaniem zależności.')


def z_planu(plan, zachowaj=(), zaleznosci=None):
    """Oblicza pokrycie z niesprzecznych natywnych kandydatów. Położenie
    uznaje wyłącznie w ramach jednego widoku i jednej bazy. Nie łączy wartości
    z różnych rzutów. Widoki istniejących wymiarów zachowuje adapter CAD.
    """
    wid,inw,kand,_,_,_=plan
    pok={w:set() for w in wid}; grupy=defaultdict(list)
    for k in kand: grupy[k.klucz].append(k)
    for kl,ks in grupy.items():
        if not kl or kl[0] in ('kontrola_widoku','kontrola_cechy'): continue
        if kl not in inw: continue
        try:
            if any(k.stan not in ('potwierdzony','propozycja') or not k.refs or k.widok not in pok or type(k.wartosc) not in (int,float) or not isfinite(k.wartosc) or k.wartosc<=0 for k in ks): continue
            if max(k.wartosc for k in ks)-min(k.wartosc for k in ks)>1e-6: continue
        except (TypeError,ValueError,OverflowError):
            continue
        for k in ks:
            if len(kl)==5 and kl[0]=='polozenie' and k.widok!=kl[4]: continue
            pok[k.widok].add(kl)
    polozenia=defaultdict(set)
    for kl in inw:
        if len(kl)==5 and kl[0]=='polozenie' and kl[2] in (0,1):
            polozenia[kl[1],kl[3],kl[4]].add(kl)
    # Składowe są wariantami wymagania rodzica, nie globalnymi wymaganiami
    # wszystkich możliwych baz i widoków.
    wymagane=set(inw)|set(grupy)
    for (cecha,baza,w),klucze in polozenia.items():
        rodzic=('polozenie',cecha)
        if rodzic not in inw: continue
        wymagane-=klucze
        if w in pok and klucze<=pok[w]: pok[w].add(rodzic)
    wybrane,brak=minimum(pok,wymagane,zachowaj,zaleznosci)
    # Przy brakach nie rekomendujemy usunięcia żadnego widoku. Minimum
    # częściowe pozostaje w raporcie jako informacja, nie decyzja.
    bezpieczne=bool(wymagane) and not brak
    return dict(wybrane=wybrane,brak=brak,
                pozostale=tuple(sorted(set(wid)-set(wybrane))) if bezpieczne else (),
                komplet_inwentarza=bezpieczne,liczba_wymagan=len(wymagane))
