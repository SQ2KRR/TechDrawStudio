"""Wersjonowany zapis jawnie wybranego wierzchołka. Bez zależności CAD."""
from dataclasses import dataclass, asdict
from math import isfinite, dist
import json
import re

POLE = 'RTBazaPolozenia'
TOL = 1e-4  # mm modelu; nie tolerancja wykonawcza


@dataclass(frozen=True)
class Baza:
    widok: str
    zrodlo: str
    brep: str
    ref: str
    punkt: tuple
    kierunek: tuple
    poziom: tuple
    wersja: int = 1

    def __post_init__(self):
        if type(self.wersja) is not int or self.wersja != 1:
            raise ValueError('Nieobsługiwana wersja zapisu bazy.')
        if not all(isinstance(s, str) and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,255}', s) for s in (self.widok, self.zrodlo)):
            raise ValueError('Nieprawidłowa nazwa widoku lub źródła.')
        if not isinstance(self.brep,str) or not re.fullmatch(r'[a-f0-9]{64}',self.brep) or not isinstance(self.ref,str) or not re.fullmatch(r'Vertex[0-9]{1,5}',self.ref):
            raise ValueError('Nieprawidłowy podpis lub referencja bazy.')
        for p,n in ((self.punkt,2),(self.kierunek,3),(self.poziom,3)):
            if not isinstance(p,tuple) or len(p)!=n or not all(type(v) in (float,int) and abs(v)<=1e12 and isfinite(v) for v in p):
                raise ValueError('Nieprawidłowe współrzędne bazy.')
        if any(abs(dist(p,(0,0,0))-1)>1e-6 for p in (self.kierunek,self.poziom)) or abs(sum(a*b for a,b in zip(self.kierunek,self.poziom)))>1e-6:
            raise ValueError('Nieprawidłowe osie rzutu.')

    def zapis(self):
        return json.dumps(asdict(self),ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))

    @classmethod
    def odczyt(cls,tekst):
        if not isinstance(tekst,str) or len(tekst)>4096: raise ValueError('Nieprawidłowy zapis bazy.')
        def unikalne(pary):
            d={}
            for k,v in pary:
                if k in d: raise ValueError('Powtórzone pole bazy.')
                d[k]=v
            return d
        try:
            d=json.loads(tekst,object_pairs_hook=unikalne)
            if not isinstance(d,dict) or set(d)!=set(cls.__dataclass_fields__): raise ValueError('Niepełny zapis bazy.')
            for k in ('punkt','kierunek','poziom'):
                if not isinstance(d[k],list): raise ValueError('Nieprawidłowy wektor bazy.')
                d[k]=tuple(d[k])
            return cls(**d)
        except (TypeError,OverflowError,RecursionError) as e: raise ValueError('Nieprawidłowy zapis bazy.') from e

    def zgodna(self,aktualna):
        return (isinstance(aktualna,Baza) and (self.widok,self.zrodlo,self.brep,self.ref)==(aktualna.widok,aktualna.zrodlo,aktualna.brep,aktualna.ref)
                and dist(self.punkt,aktualna.punkt)<=TOL
                and dist(self.kierunek,aktualna.kierunek)<=1e-7 and dist(self.poziom,aktualna.poziom)<=1e-7)


def punkt_bazowy(ref,punkty,konce,wierzcholki):
    """Tylko unikatowy punkt natywny, także widoczny koniec i wierzchołek BREP."""
    pp=[p for r,p in punkty if r==ref]
    if len(pp)!=1: raise ValueError('Brak jednoznacznego wierzchołka bazy.')
    p=pp[0]
    if (sum(dist(p,q)<=TOL for _,q in punkty)!=1 or not any(dist(p,q)<=TOL for q in konce)
            or not any(dist(p,q)<=TOL for q in wierzcholki)):
        raise ValueError('Baza nie jest jednoznacznym widocznym wierzchołkiem bryły.')
    return tuple(p)
