"""Średnica z rzeczywistego przekroju osiowego ściany walcowej.
Wszystkie współrzędne w mm modelu. Dowód wymaga dwóch przeciwległych
prostych tej samej ściany BREP, pełnego przecięcia oraz widocznego HLR.
Nie ustala drożności ani głębokości od zakrzywionego wlotu.
"""
from math import dist, isfinite
from rt_cechy import jednostkowy, prostopadly, odejmij
from rt_geometria import skalarny, wektorowy
from rt_powiazania import TOL_POZ, rownolegle, rzutuj, klucz_stopnia, RODZAJE_OTWOROW
from rt_otwory import punkt
from rt_plan_calego import Pomiar, zgodny_odcinek
from rt_oznaczenia_dowod import DowodOznaczenia


def rozlaczne_odcinki(odcinki, os):
    """Dopuszcza podzieloną tworzącą, ale nie nakładające się dowody.
    Odcinki mogą stykać się końcami. Luka oznacza przerwanie ściany,
    nie jest automatycznie uzupełniana wirtualną geometrią.
    """
    zakresy=sorted(tuple(sorted((o.a[os],o.b[os]))) for o in odcinki)
    return bool(zakresy) and all(b-a>TOL_POZ for a,b in zakresy) and all(
        b<=c+TOL_POZ for (_,b),(c,_) in zip(zakresy,zakresy[1:]))


def planuj_srednice(zs, sciany, przeciecie, widoczne, punkty, centrum, n, x):
    n=jednostkowy(n); x=prostopadly(n,x); y=wektorowy(n,x)
    wynik={}; dowody={}; uwagi=[]
    def unikat(odc, a, b):
        pas=[o for o in odc if zgodny_odcinek(o,a,b)]
        return pas[0] if len(pas)==1 else None
    def ref(p):
        rr=[r for r,q in punkty if dist(p,q)<=TOL_POZ]
        return rr[0] if len(rr)==1 else None
    for z in zs:
        if z.rodzaj not in RODZAJE_OTWOROW and z.rodzaj not in ('profil_zewnetrzny','srednica_przycieta','srednica_osiowa'): continue
        if z.strona not in ('wewnetrzna','zewnetrzna') or abs(skalarny(z.os,n))>1e-7 or abs(skalarny(odejmij(z.punkt_osi,centrum),n))>1e-6: continue
        os=0 if rownolegle(z.os,x) else 1 if rownolegle(z.os,y) else None
        if os is None: continue
        c=rzutuj(z.punkt_osi,centrum,n,x); pop=1-os
        for s in z.stopnie:
            r=s.promien
            if not isfinite(r) or r<=TOL_POZ: continue
            k=('srednica',klucz_stopnia(z,s)); strony=[[],[]]
            lo,hi=sorted(rzutuj(punkt(z.punkt_osi,z.os,t),centrum,n,x)[os] for t in (s.poczatek,s.koniec))
            for o in sciany.get(s.sciana,()):
                if dist(o.a,o.b)<=TOL_POZ or not all(lo-TOL_POZ<=p[os]<=hi+TOL_POZ for p in (o.a,o.b)): continue
                for i,znak in enumerate((-1,1)):
                    if all(abs(p[pop]-c[pop]-znak*r)<=TOL_POZ for p in (o.a,o.b)) and unikat(przeciecie,o.a,o.b) and unikat(widoczne,o.a,o.b): strony[i].append(o)
            if not all(rozlaczne_odcinki(g,os) for g in strony): continue
            pary=[]
            for a in {p for o in strony[0] for p in (o.a,o.b)}:
                for b in {p for o in strony[1] for p in (o.a,o.b)}:
                    if abs(a[os]-b[os])>1e-6 or abs(dist(a,b)-2*r)>1e-6: continue
                    ra,rb=ref(a),ref(b)
                    if ra and rb and ra!=rb: pary.append((a,b,ra,rb))
            if not pary: continue
            # Zachowujemy wszystkie równoważne, potwierdzone pary. Po zmianie
            # podziału tworzącej nie dublujemy już poprawnego wymiaru.
            pary.sort(key=lambda p:(p[0][os],p[2],p[3]),reverse=True)
            a,b,ra,rb=pary[0]; rr=(ra,rb); typ=('DistanceX','DistanceY')[pop]
            alt=tuple(((u,v),pa,pb) for pa,pb,u,v in pary[1:])
            q=Pomiar(k,typ,rr,a,b,2*r,tuple(t[0] for t in alt),alt)
            if k in wynik:
                # Przy wielu stopniach tej samej średnicy wybieramy stabilny
                # pierwszy dowód; konflikt różnych cech sprawdzamy niżej.
                continue
            wynik[k]=q
            dowody[k]={tuple(sorted((u,v))):DowodOznaczenia('srednica_przekroju',typ,(u,v),2*r,'')
                       for _,_,u,v in pary}
    wlasciciele={}
    for k,ds in dowody.items():
        for rr in ds: wlasciciele.setdefault(rr,set()).add(k)
    konkurencja=set().union(*(ks for ks in wlasciciele.values() if len(ks)>1))
    for k in konkurencja:
        wynik.pop(k); dowody.pop(k); uwagi.append(str(k)+': wspólna para referencji różnych średnic.')
    return list(wynik.values()),dowody,sorted(uwagi)


def planuj_dlugosci_zewnetrzne(zs, sciany, przeciecie, widoczne, punkty, centrum, n, x):
    """Długość nominalna przyciętego zewnętrznego walca, NIE głębokość otworu.
    Oba końce ściany muszą być widoczne po przeciwnych stronach osi, a co
    najmniej jedna tworząca musi być nieprzerwana na całej długości. To
    pozwala uwzględnić np. boczne wiercenie bez domykania luk fikcyjną linią.
    """
    n=jednostkowy(n); x=prostopadly(n,x); y=wektorowy(n,x)
    wynik=[]
    for z in zs:
        if z.rodzaj!='srednica_przycieta' or z.strona!='zewnetrzna' or len(z.stopnie)!=1: continue
        if abs(skalarny(z.os,n))>1e-7 or abs(skalarny(odejmij(z.punkt_osi,centrum),n))>1e-6: continue
        os=0 if rownolegle(z.os,x) else 1 if rownolegle(z.os,y) else None
        if os is None: continue
        pop=1-os; s=z.stopnie[0]; r=s.promien
        lo,hi=sorted(rzutuj(punkt(z.punkt_osi,z.os,t),centrum,n,x)[os] for t in (s.poczatek,s.koniec))
        if not all(isfinite(q) for q in (r,lo,hi)) or min(r,hi-lo)<=TOL_POZ: continue
        c=rzutuj(z.punkt_osi,centrum,n,x); pary=[]; komplet=True; ciagla=False
        for znak in (1,-1):
            linie=[o for o in sciany.get(s.sciana,()) if all(lo-TOL_POZ<=p[os]<=hi+TOL_POZ and
                   abs(p[pop]-c[pop]-znak*r)<=TOL_POZ for p in (o.a,o.b)) and
                   sum(zgodny_odcinek(w,o.a,o.b) for w in przeciecie)==1 and
                   sum(zgodny_odcinek(w,o.a,o.b) for w in widoczne)==1]
            if not rozlaczne_odcinki(linie,os): komplet=False; break
            punkty_linii={p for o in linie for p in (o.a,o.b)}
            ends=[[p for p in punkty_linii if abs(p[os]-t)<=TOL_POZ] for t in (lo,hi)]
            if any(len(g)!=1 for g in ends): komplet=False; break
            a,b=(g[0] for g in ends)
            if abs(abs(a[os]-b[os])-(hi-lo))>1e-6: komplet=False; break
            rr=[[ref for ref,q in punkty if dist(q,p)<=TOL_POZ] for p in (a,b)]
            if any(len(g)!=1 for g in rr) or rr[0]==rr[1]: komplet=False; break
            if any(zgodny_odcinek(o,a,b) for o in linie): ciagla=True
            pary.append(((rr[0][0],rr[1][0]),a,b))
        if not komplet or not ciagla: continue
        refs,a,b=pary[0]; alt=tuple(pary[1:]); kl=('dlugosc',klucz_stopnia(z,s))
        wynik.append(Pomiar(kl,('DistanceX','DistanceY')[os],refs,a,b,hi-lo,
                            tuple(t[0] for t in alt),alt))
    # Wspólne referencje różnych cech nie są dowodem dwóch długości.
    wlasciciele={}
    for p in wynik:
        for rr in (p.refs,*p.alternatywy): wlasciciele.setdefault(tuple(sorted(rr)),set()).add(p.klucz)
    konflikt=set().union(*(ks for ks in wlasciciele.values() if len(ks)>1))
    return [p for p in wynik if p.klucz not in konflikt]
