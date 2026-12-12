"""Położenie narożnika rzeczywistego wlotu względem wskazanej bazy.
Współrzędne w mm modelu. Żadnego automatycznego wyboru bazy funkcjonalnej.
"""
from itertools import product
from math import dist
from rt_baza_zapisana import punkt_bazowy
from rt_kieszenie import os_ze_znakiem, normalna
from rt_geometria import skalarny
from rt_powiazania import rzutuj, TOL_POZ
from rt_plan_calego import Pomiar, zgodny_odcinek


def identyfikator(nazwa, k):
    # Oddzielna przestrzeń identyfikatorów od osi otworów walcowych.
    return nazwa, ('kieszen', k.dno)


def wymagane_polozenia(nazwa, ks):
    return {('polozenie', identyfikator(nazwa,k)): f'{nazwa} Face{k.dno}: położenie narożnika wlotu od potwierdzonej bazy' for k in ks}


def planuj_polozenia(nazwa, ks, odcinki, punkty, baza, konce, wierzcholki, centrum, n, x):
    """Wybieramy najbliższy narożnik wlotu; przy remisie brak propozycji.
    Musi istnieć w BREP, być końcem potwierdzonej krawędzi wlotu i mieć
    jednoznaczny natywny indeks. Nie wymiarujemy ukrytych narożników.
    """
    wynik=[]; uwagi=[]; pokrycie={}
    try:
        w3=[rzutuj(p,centrum,n,x) for p in wierzcholki]
        a=punkt_bazowy(baza,punkty,konce,w3)
    except ValueError:
        return [], ['Wskaż rzeczywisty widoczny wierzchołek bazy kieszeni.'], {}
    if os_ze_znakiem(n) is None or os_ze_znakiem(x) is None or abs(skalarny(n,x))>TOL_POZ:
        return [], ['Położenia kieszeni wymagają osiowego rzutu od strony wlotu.'], {}
    for k in ks:
        if skalarny(n,normalna(k.os,k.znak))<1-TOL_POZ: continue
        wlot=k.hi[k.os] if k.znak==1 else k.lo[k.os]
        osie=[i for i in range(3) if i!=k.os]
        pp=[]
        for p,q in product(*[(k.lo[i],k.hi[i]) for i in osie]):
            v=[0.,0.,0.]; v[k.os]=wlot; v[osie[0]]=p; v[osie[1]]=q
            b=rzutuj(v,centrum,n,x); pp.append((dist(a,b),tuple(v),b))
        pp.sort(); _,v,b=pp[0]; et=f'{nazwa} Face{k.dno}'
        if pp[1][0]-pp[0][0]<=TOL_POZ:
            uwagi.append(et+': dwa równorzędne narożniki wlotu — wybierz inną bazę.'); continue
        if not any(dist(v,q)<=TOL_POZ for q in wierzcholki):
            uwagi.append(et+': narożnik wlotu nie jest rzeczywistym wierzchołkiem BREP.'); continue
        # Każda rzeczywista krawędź wlotu musi być jednoznacznie widoczna.
        # Otwarte boki nacięcia mogą mieć krawędzie na dnie, nie na wlocie.
        kraw=[]
        for _,p,q in k.obrys:
            if abs(p[k.os]-wlot)>TOL_POZ or abs(q[k.os]-wlot)>TOL_POZ: continue
            ap,bp=rzutuj(p,centrum,n,x),rzutuj(q,centrum,n,x)
            pas=[o for o in odcinki if zgodny_odcinek(o,ap,bp)]
            if len(pas)!=1: break
            kraw.append(pas[0])
        else:
            if kraw and any(dist(b,c)<=TOL_POZ for o in kraw for c in (o.a,o.b)):
                refs=[r for r,c in punkty if dist(b,c)<=TOL_POZ]
                if len(refs)==1 and any(dist(b,c)<=TOL_POZ for c in konce):
                    cecha=identyfikator(nazwa,k); klucze=[]
                    for i,typ in enumerate(('DistanceX','DistanceY')):
                        dl=abs(a[i]-b[i])
                        if dl<=TOL_POZ:
                            uwagi.append(et+f': położenie {"XY"[i]} pokrywa się z bazą (bez wymiaru zerowego).'); continue
                        kl=('polozenie',cecha,i,baza)
                        wynik.append(Pomiar(kl,typ,(baza,refs[0]),a,b,dl)); klucze.append(kl)
                    if klucze: pokrycie[cecha]=klucze
                    continue
        uwagi.append(et+': nie potwierdzono narożnika i pełnego widocznego wlotu.')
    return wynik,uwagi,pokrycie
