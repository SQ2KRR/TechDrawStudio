"""Jawny rejestr wymagań i dowodów natywnych dla jednego odczytu dokumentu.
Inspiracja X1 (rejestr dowodów) i free-drawing (wymaganie przed wymiarem).
Nie wyznaczamy sztucznego prawdopodobieństwa ani nie promujemy dopasowań siatki.
"""
from collections import defaultdict
from math import isfinite
from rt_plan_calego import pokrycie_polozen
from rt_proces import sprawdzone_wybrane
from rt_powiazania import TOL_POZ


def _liczba(v):
    try:
        return float(v) if type(v) in (float,int) and isfinite(v) else None
    except (ValueError,TypeError,OverflowError):
        return None


def _kandydat(k,wpisy):
    w=wpisy.get(k)
    rodzaj=getattr(w[0],'rodzaj',None) if w else None
    jednostka=('deg' if rodzaj in ('Angle','Angle3Pt') else 'mm'
               if rodzaj in ('Distance','DistanceX','DistanceY','Diameter','Radius') else None)
    return dict(widok=k.widok,referencje=list(k.refs),stan=k.stan,
                wartosc=_liczba(k.wartosc),typ_pomiaru=rodzaj,jednostka=jednostka)


def rejestr_planu(plan):
    """Wymagania, kandydaci i decyzje z istniejącego planu BREP/HLR.
    Brak kandydata jest jawną pozycją. Referencje są lokalne dla bieżącej
    geometrii, nie są trwałymi identyfikatorami modelu po jego przebudowie.
    """
    wid,inw,kand,_,wpisy,uw=plan
    grupy=defaultdict(list); polozenia=defaultdict(list)
    for k in kand:
        grupy[k.klucz].append(k)
        if k.klucz and k.klucz[0]=='polozenie' and len(k.klucz)>2:
            polozenia[k.klucz[:2]].append(k)
    bezpieczne=sprawdzone_wybrane(plan)
    pokrycie=pokrycie_polozen(inw,bezpieczne)
    pozycje=[]
    for kl in sorted(set(inw)|set(grupy),key=repr):
        ks=polozenia.get(kl,[]) + grupy[kl] if kl[0]=='polozenie' and len(kl)==2 else grupy[kl]
        wybor=bezpieczne.get(kl)
        wartosci=[_liczba(k.wartosc) for k in ks]
        konflikt=any(k.stan=='konflikt' for k in ks) or any(v is None or v<=0 for v in wartosci)
        if wartosci and not konflikt and kl[0]!='polozenie':
            konflikt=max(wartosci)-min(wartosci)>TOL_POZ
        if kl[0] in ('kontrola_widoku','kontrola_cechy'):
            stan='nieustalone'; przyczyna='Brak potwierdzenia pełnego dowodu.'; wybor=None
        elif konflikt:
            stan='konflikt'; przyczyna='Sprzeczne albo nieprawidłowe obserwacje; nie zatwierdzono automatycznie.'
            wybor=None
        elif kl in pokrycie:
            stan=pokrycie[kl]; przyczyna='Wymagane składowe jednej bazy i jednego widoku.'
        elif wybor is not None and kl in inw:
            stan=wybor.stan; przyczyna='Wybrano zgodnego kandydata z natywnymi referencjami.'
        else:
            stan='do_uzupelnienia'; przyczyna='Brak potwierdzonego wymagania lub bezpiecznego kandydata.'
        pozycje.append(dict(klucz=kl,opis=inw.get(kl,''),stan=stan,przyczyna=przyczyna,
                            wybrany=_kandydat(wybor,wpisy) if wybor is not None else None,
                            kandydaci=[_kandydat(k,wpisy) for k in ks]))
    return dict(wersja_schematu=1,stan='odczyt',pozycje=pozycje,uwagi=list(dict.fromkeys(uw)),
                zastrzezenie='Nie jest dopuszczeniem do produkcji; brak pełnego inwentarza nie oznacza kompletności.')


def zapisz(sciezka,dane):
    """Atomowy zapis do pliku jawnie wskazanego przez użytkownika."""
    import json,os,tempfile
    from pathlib import Path
    p=Path(sciezka)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=p.parent,
                                        prefix='.techdraw-',suffix='.tmp',delete=False) as f:
            temp=Path(f.name)
            json.dump(dane,f,ensure_ascii=False,allow_nan=False,indent=2)
            f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(temp,p)
    finally:
        if temp is not None and temp.exists(): temp.unlink()
