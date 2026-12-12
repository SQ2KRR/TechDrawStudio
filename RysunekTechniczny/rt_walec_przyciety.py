"""Średnica nominalnej powierzchni walcowej przerwanej inną cechą.
Nie jest to dowód długości, drożności otworu ani pełnej bryły obrotowej.
"""
from math import dist,isfinite
from rt_cechy import odejmij
from rt_geometria import skalarny
from rt_otwory import Zespol,Stopien,os_kanoniczna
from rt_powiazania import rownolegle,TOL_POZ


def zespol_srednicy(c,obrzeza):
    if c.rodzaj!='walcowa' or c.pelna or c.strona not in ('wewnetrzna','zewnetrzna') or not c.os or not c.srodek or not isfinite(c.promien) or min(c.promien,c.dlugosc)<=TOL_POZ: return None
    n=os_kanoniczna(c.os); r=c.promien; h=c.dlugosc/2
    for b in obrzeza:
        if not b.pelne or abs(b.promien-r)>TOL_POZ or not rownolegle(b.os,n): continue
        d=odejmij(b.srodek,c.srodek); t=skalarny(d,n)
        if abs(abs(t)-h)<=TOL_POZ and dist(d,tuple(t*v for v in n))<=TOL_POZ:
            return Zespol(c.zrodlo,c.strona,c.srodek,n,(Stopien(c.sciana,-h,h,r),),'srednica_przycieta','Potwierdzono nominalną średnicę przyciętej ściany; głębokość i długość wymagają osobnego dowodu.')
    return None
