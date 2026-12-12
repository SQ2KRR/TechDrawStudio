"""Propozycje płaszczyzn przekroju potwierdzonych zamkniętych kieszeni.
Współrzędne w mm modelu; pokrycie geometryczne nie zastępuje dowodu HLR.
"""
from dataclasses import dataclass
from math import isfinite
from rt_geometria import wektorowy
from rt_kieszenie import os_ze_znakiem, LIMIT_KIESZENI
from rt_dobor_widokow import Ciecie
from rt_powiazania import TOL_POZ


@dataclass(frozen=True)
class CiecieKieszeni(Ciecie):
    kieszenie: tuple


def planuj(nazwa, kieszenie, ciecia, n, x, roz, centrum):
    """Uzupełnij istniejące przekroje osiowe, nie zmieniając ich położenia.
    Dobieraj cięcia przez wnętrze pustki, tylko z widoku od strony wlotu.
    Próbkuj środki rozłącznych przedziałów oraz pozycje wcześniejszych cięć.
    """
    ciecia=tuple(ciecia); kieszenie=tuple(kieszenie)
    if len(kieszenie)>LIMIT_KIESZENI: raise ValueError('Przekroczono budżet kieszeni.')
    if len(roz)!=3 or len(centrum)!=3 or not all(isfinite(q) for q in (*roz,*centrum)) or min(roz)<=0:
        raise ValueError('Nieprawidłowa obwiednia przekroju.')
    ns=os_ze_znakiem(n); xs=os_ze_znakiem(x)
    if ns is None or xs is None or ns[0]==xs[0]: return list(ciecia),set()
    ks=[k for k in kieszenie if not k.otwarte and (k.os,k.znak)==ns]
    if not ks: return list(ciecia),set()
    kl=lambda k:(nazwa,(k.dno,))
    wymagane={kl(k) for k in ks}
    wynik=[]
    for rodzaj,kier,zakres in (('Pionowy',x,roz[0]),('Poziomy',wektorowy(n,x),roz[1])):
        os,znak=os_ze_znakiem(kier); granice=[]
        for k in ks:
            a,b=sorted((znak*(k.lo[os]-centrum[os]),znak*(k.hi[os]-centrum[os])))
            a=max(a+TOL_POZ,-.49*zakres); b=min(b-TOL_POZ,.49*zakres)
            if a<b: granice.append((a,b,kl(k)))
        stare=[q for q in ciecia if q.rodzaj==rodzaj]
        punkty=sorted({p for a,b,_ in granice for p in (a,b)})
        def pokrycie(t): return {k for a,b,k in granice if a<t<b}
        for q in stare:
            t=(q.procent/100-.5)*zakres
            pok=pokrycie(t)
            wynik.append(CiecieKieszeni(rodzaj,q.procent,tuple(sorted(set(q.cechy)|pok)),tuple(sorted(pok))) if pok else q)
        for a,b in zip(punkty,punkty[1:]):
            t=(a+b)/2; pok=pokrycie(t)
            if not pok: continue
            p=100*(.5+t/zakres)
            if any(q.rodzaj==rodzaj and abs(q.procent-p)*zakres/100<=TOL_POZ for q in wynik): continue
            wynik.append(CiecieKieszeni(rodzaj,p,tuple(sorted(pok)),tuple(sorted(pok))))
    # Zachowaj starsze cięcia nietypowe, gdyby pojawiły się w nowych wersjach.
    wynik.extend(q for q in ciecia if q.rodzaj not in ('Pionowy','Poziomy'))
    return sorted(wynik,key=lambda q:(-len(q.cechy),abs(q.procent-50),q.rodzaj,q.procent)),wymagane
