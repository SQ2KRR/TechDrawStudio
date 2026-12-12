"""Kontrola spójności tabliczek oraz jawnych powiązań wielu arkuszy.
Nie ustala technologii, materiału ani norm; nie zmienia dokumentów.
"""
from dataclasses import dataclass
import re
from math import isfinite, isclose
from rt_uklad import skala_z_opisu
from rt_tozsamosc import tozsamosc_arkusza


@dataclass(frozen=True)
class Arkusz:
    nazwa: str
    pola: dict
    format: str
    skala: float
    zrodla: tuple
    # (nazwa wymiaru, powiązane widoki, odczytana wartość, stan)
    wymiary: tuple = ()
    widoki: tuple = ()
    identyfikator: str = ''


def wartosc(pola,k):
    t=str(pola.get(k,'')).strip()
    from rt_dane_tabliczki import brak_danych
    return '' if brak_danych(t) else t


def kontroluj(arkusze):
    """Spójność jednej jawnie wskazanej dokumentacji; nie zgadujemy danych.
    Brak pozycji nie oznacza poprawności geometrycznej lub technologicznej.
    """
    arkusze=list(arkusze); uw=[]
    if not arkusze: return ['Nie wskazano arkuszy.']
    if len({tozsamosc_arkusza(a) for a in arkusze})!=len(arkusze): uw.append('Powtórzony arkusz w zestawie.')
    numery=[]; wid={}; dims=set()
    for a in arkusze:
        for k in ('Nazwa','Numer','Material','Tolerancje','Technologia','Rewizja'):
            if not wartosc(a.pola,k): uw.append(f'{a.nazwa}: uzupełnij lub jawnie zatwierdź pole {k}.')
        if not a.format or wartosc(a.pola,'Format')!=a.format: uw.append(f'{a.nazwa}: niepotwierdzony format tabliczki.')
        try:
            if not isfinite(a.skala) or a.skala<=0 or not isclose(skala_z_opisu(wartosc(a.pola,'Skala')),a.skala,rel_tol=1e-5,abs_tol=1e-8): raise ValueError()
        except (ValueError,TypeError): uw.append(f'{a.nazwa}: niezgodna lub nieustalona podziałka główna.')
        if not a.zrodla: uw.append(f'{a.nazwa}: brak potwierdzonego źródła modelu.')
        m=re.fullmatch(r'\s*(\d+)\s*/\s*(\d+)\s*',wartosc(a.pola,'Arkusz'))
        if m is None or int(m[2])!=len(arkusze) or not 1<=int(m[1])<=int(m[2]): uw.append(f'{a.nazwa}: niezgodna lub nieustalona numeracja arkusza.')
        else: numery.append(int(m[1]))
        for v in a.widoki:
            if v in wid: uw.append(f'{a.nazwa}: widok {v} występuje na więcej niż jednym arkuszu.')
            wid[v]=a.nazwa
        for d,refs,raw,stan in a.wymiary:
            if d in dims: uw.append(f'{a.nazwa}: powtórzony obiekt wymiaru {d}.')
            dims.add(d)
            if not refs or any(v not in a.widoki for v in refs): uw.append(f'{a.nazwa}: wymiar {d} bez potwierdzonych odniesień do własnych widoków.')
            if raw is None or not isfinite(raw) or any(t in stan for t in ('Touched','Invalid','Error')): uw.append(f'{a.nazwa}: wymiar {d} nieprzeliczony lub nieprawidłowy.')
    if sorted(numery)!=list(range(1,len(arkusze)+1)): uw.append('Nie potwierdzono pełnej, niepowtarzalnej numeracji zestawu.')
    for k in ('Nazwa','Numer','Material','Tolerancje','Technologia','Rewizja'):
        if len({wartosc(a.pola,k) for a in arkusze if wartosc(a.pola,k)})>1: uw.append(f'Niespójne pole {k} między arkuszami.')
    if len({tuple(sorted(set(a.zrodla))) for a in arkusze})>1: uw.append('Arkusze nie mają identycznego zestawu źródeł; sprawdź, czy należą do jednej części.')
    return uw
