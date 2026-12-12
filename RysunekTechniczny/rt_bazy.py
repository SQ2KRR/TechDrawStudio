"""Propozycja geometrycznej (nie funkcjonalnej) bazy otworów.
Preferuje rzeczywisty dolny lewy narożnik obwiedni, potwierdzony dwoma
prostopadłymi widocznymi odcinkami. Nie wymyśla wirtualnego narożnika.
"""
from math import dist
from rt_powiazania import TOL_POZ
from rt_plan_calego import pozycje


def proponuj_baze(zs,pas,punkty,odcinki,konce,wierzcholki,obrys=None):
    if not konce or not pas: return None
    minx=min(p[0] for p in konce); miny=min(p[1] for p in konce)
    cel=(minx,miny)
    if obrys is not None and dist(cel,(obrys[0],obrys[2]))>TOL_POZ: return None
    rr=[r for r,q in punkty if dist(q,cel)<=TOL_POZ]
    if len(rr)!=1 or not any(dist(q,cel)<=TOL_POZ for q in wierzcholki): return None
    kier=set()
    for o in odcinki:
        for a,b in ((o.a,o.b),(o.b,o.a)):
            if dist(a,cel)>TOL_POZ: continue
            for i in (0,1):
                if b[i]-a[i]>TOL_POZ and abs(b[1-i]-a[1-i])<=TOL_POZ: kier.add(i)
    if kier!={0,1}: return None
    p,_,pokrycie=pozycje(zs,pas,punkty,rr[0],konce,wierzcholki)
    if not p: return None
    return rr[0],cel,len(pokrycie),len(p)


def proponuj_bazy(zs,pas,punkty,odcinki,konce,wierzcholki,obrys=None,*,dodatkowe=None):
    """Cztery rzeczywiste narożniki obwiedni, według pokrycia informacji.
    Nie zastępuje baz funkcjonalnych; narożnik ucięty fazą nie jest punktem.
    """
    if not konce or (not pas and dodatkowe is None): return []
    l,p=min(q[0] for q in konce),max(q[0] for q in konce)
    b,t=min(q[1] for q in konce),max(q[1] for q in konce)
    if obrys is not None and any(abs(a-c)>TOL_POZ for a,c in zip((l,p,b,t),obrys)): return []
    wynik=[]
    for cel,znak in (((l,b),(1,1)),((p,b),(-1,1)),((l,t),(1,-1)),((p,t),(-1,-1))):
        rr=[r for r,q in punkty if dist(q,cel)<=TOL_POZ]
        if len(rr)!=1 or not any(dist(q,cel)<=TOL_POZ for q in wierzcholki): continue
        kier=set()
        for o in odcinki:
            for a,c in ((o.a,o.b),(o.b,o.a)):
                if dist(a,cel)>TOL_POZ: continue
                for i in (0,1):
                    if (c[i]-a[i])*znak[i]>TOL_POZ and abs(c[1-i]-a[1-i])<=TOL_POZ: kier.add(i)
        if kier!={0,1}: continue
        pom,_,pok=pozycje(zs,pas,punkty,rr[0],konce,wierzcholki)
        if dodatkowe is not None:
            dp,_,dk=dodatkowe(rr[0]); pom=[*pom,*dp]; pok={**pok,**dk}
        if pom: wynik.append((rr[0],cel,len(pok),len(pom)))
    return sorted(wynik,key=lambda b:(-b[2],-b[3]))
