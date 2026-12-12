"""Rozpoznanie pełnych regularnych i prostokątnych rozstawów osi otworów przelotowych.
Wynik jest geometryczną propozycją, nie deklaracją normy ani operacji CAD.
Nie wybieramy podzbiorów dopasowanych na siłę z większej grupy otworów.
"""
from dataclasses import dataclass
from math import atan2, pi, dist, isfinite, sin
from rt_otwory import punkt, os_kanoniczna
from rt_cechy import jednostkowy, prostopadly, odejmij
from rt_geometria import skalarny, wektorowy
from rt_plan_calego import klucz_otworu
from rt_powiazania import rownolegle

TOL_ROZSTAW = 1e-5  # mm, dopasowanie geometryczne, nie tolerancja wykonawcza
LIMIT_OTWOROW = 256

@dataclass(frozen=True)
class Rozstaw:
    zrodlo: str
    otwory: tuple
    rodzaj: str
    srodek: tuple
    os: tuple
    srednica_otworu: float
    podzialka: float  # średnica okręgu albo odległość kolejnych osi
    podzialka2: float = 0.0  # drugi bok pełnego prostokąta


def _otwor(z):
    if z.rodzaj!='przelotowy' or z.wloty!=(-1,1) or not z.stopnie: return None
    r=z.stopnie[0].promien
    if not isfinite(r) or r<=0 or any(abs(s.promien-r)>1e-9 for s in z.stopnie): return None
    n=os_kanoniczna(z.os); a,b=(punkt(z.punkt_osi,z.os,t) for t in z.zakres)
    t=sorted((skalarny(a,n),skalarny(b,n)))
    p=tuple((u+v)/2 for u,v in zip(a,b))
    return z,n,r,t,p


def _prostokat(mapa):
    """Dwie pary przeciwległych boków; bez dopasowania podzbiorów.
    Sprawdzamy sześć długości oraz wspólny środek przekątnych.
    Kwadrat pozostaje w dotychczasowym mechanizmie PCD.
    """
    if len(mapa)!=4: return ()
    pary=sorted((dist(mapa[a],mapa[b]),(a,b)) for i,a in enumerate(sorted(mapa)) for b in sorted(mapa)[i+1:])
    a,b,c,d,e,f=(q[0] for q in pary)
    t=TOL_ROZSTAW
    if not (a>t and c-b>t and e-d>t and abs(a-b)<=t and abs(c-d)<=t and abs(e-f)<=t): return ()
    if abs(e-(a*a+c*c)**.5)>t: return ()
    for i in (0,2,4):
        if set(pary[i][1]) & set(pary[i+1][1]): return ()
    def srodek(para):
        return tuple((u+v)/2 for u,v in zip(*(mapa[k] for k in para)))
    if dist(srodek(pary[4][1]),srodek(pary[5][1]))>t: return ()
    return tuple((pary[i][0],tuple(sorted((pary[i][1],pary[i+1][1])))) for i in (0,2))


def rozpoznaj_rozstawy(zs):
    dane=[q for z in zs if (q:=_otwor(z)) is not None]
    if len(dane)>LIMIT_OTWOROW: return [],['Przekroczono budżet rozpoznawania rozstawów.']
    grupy=[]; wynik=[]; uwagi=[]
    def zgodne(a,b):
        return a[0].zrodlo==b[0].zrodlo and rownolegle(a[1],b[1]) and abs(a[2]-b[2])<=TOL_ROZSTAW and dist(a[3],b[3])<=TOL_ROZSTAW
    for a in sorted(dane,key=lambda q:klucz_otworu(q[0])):
        pas=[g for g in grupy if all(zgodne(a,b) for b in g)]
        if len(pas)==1: pas[0].append(a)
        else: grupy.append([a])
    for g in grupy:
        if len(g)<3: continue
        z,n,r,_,_=g[0]; pp=[q[4] for q in g]; m=len(pp)
        if any(dist(p,q)<=2*r+TOL_ROZSTAW for i,p in enumerate(pp) for q in pp[i+1:]):
            uwagi.append(z.zrodlo+': nakładające się osie/otwory — rozstaw nieustalony.'); continue
        c=tuple(sum(p[i] for p in pp)/m for i in range(3))
        # Najdalsza para daje jednoznaczną oś rzędu; nie zakładamy osi globalnej.
        a,b=max(((p,q) for i,p in enumerate(pp) for q in pp[i+1:]),key=lambda pq:dist(*pq))
        kier=jednostkowy(odejmij(b,a)); t=sorted(skalarny(odejmij(p,a),kier) for p in pp)
        d=(t[-1]-t[0])/(m-1)
        keys=tuple(klucz_otworu(q[0]) for q in g)
        if all(dist(p,tuple(u+skalarny(odejmij(p,a),kier)*v for u,v in zip(a,kier)))<=TOL_ROZSTAW for p in pp) and all(abs(v-(t[0]+i*d))<=TOL_ROZSTAW for i,v in enumerate(t)):
            wynik.append(Rozstaw(z.zrodlo,keys,'liniowy',c,kier,2*r,d)); continue
        radii=[dist(p,c) for p in pp]; R=sum(radii)/m
        if R<=r or any(abs(v-R)>TOL_ROZSTAW for v in radii): continue
        x=prostopadly(n,odejmij(pp[0],c)); y=wektorowy(n,x)
        ang=sorted(atan2(skalarny(odejmij(p,c),y),skalarny(odejmij(p,c),x)) for p in pp)
        kroki=[b-a for a,b in zip(ang,ang[1:]+[ang[0]+2*pi])]
        if all(abs(a-2*pi/m)*R<=TOL_ROZSTAW for a in kroki):
            wynik.append(Rozstaw(z.zrodlo,keys,'kolowy',c,n,2*r,2*R)); continue
        prostokat=_prostokat(dict(zip(keys,pp)))
        if prostokat:
            wynik.append(Rozstaw(z.zrodlo,keys,'prostokatny',c,n,2*r,prostokat[0][0],prostokat[1][0]))
    return wynik,uwagi


def inwentarz_rozstawow(zs):
    rozstawy,uwagi=rozpoznaj_rozstawy(zs); wynik={}
    for r in rozstawy:
        opis=(f'{len(r.otwory)} × Ø{r.srednica_otworu:.9g}, okrąg podziałowy Ø{r.podzialka:.9g} mm' if r.rodzaj=='kolowy'
              else f'{len(r.otwory)} × Ø{r.srednica_otworu:.9g}, rozstaw liniowy {r.podzialka:.9g} mm')
        if r.rodzaj=='prostokatny':
            opis=f'{len(r.otwory)} × Ø{r.srednica_otworu:.9g}, rozstaw prostokątny {r.podzialka:.9g} × {r.podzialka2:.9g} mm'
        from rt_oznaczenia import grupa
        wynik[('rozstaw',(r.zrodlo,r.otwory),r.rodzaj)]=opis+' — propozycja opisu: '+grupa(r)+'; potwierdź bazę i orientację; nie naniesiono opisu grupy'
    return wynik,uwagi


def _pary_rozstawu(r,zs):
    """Identyfikatory par niezależne od rzutu. Dla PCD rzeczywista średnica,
    nie cięciwa (nieparzysty układ nie ma przeciwległych osi)."""
    mapa={klucz_otworu(q[0]):q[4] for z in zs if (q:=_otwor(z)) is not None}
    if not all(k in mapa for k in r.otwory): return []
    if r.rodzaj=='kolowy':
        pary=[(a,b) for i,a in enumerate(r.otwory) for b in r.otwory[i+1:]
              if abs(dist(mapa[a],mapa[b])-r.podzialka)<=TOL_ROZSTAW]
        if len(r.otwory)%2:
            # Cięciwa jest rzeczywistym pomiarem, nie średnicą PCD.
            dl=r.podzialka*sin(pi/len(r.otwory))
            sas=[(a,b) for i,a in enumerate(r.otwory) for b in r.otwory[i+1:]
                 if abs(dist(mapa[a],mapa[b])-dl)<=TOL_ROZSTAW]
            if len(sas)!=len(r.otwory): return []
            return [(('rozstaw_cieciwa',(r.zrodlo,r.otwory)),tuple(sas))]
        if len(pary)!=len(r.otwory)//2: return []
        return [(("rozstaw_pcd",(r.zrodlo,r.otwory)),tuple(pary))]
    if r.rodzaj=='prostokatny':
        return [(('rozstaw_liniowy',(r.zrodlo,pary[0])),pary)
                for _,pary in _prostokat({k:mapa[k] for k in r.otwory})]
    kolejnosc=sorted(r.otwory,key=lambda k:skalarny(odejmij(mapa[k],r.srodek),r.os))
    return [(('rozstaw_liniowy',(r.zrodlo,tuple(sorted((a,b))))),((a,b),)) for a,b in zip(kolejnosc,kolejnosc[1:])]


def _dlugosc_pary(r,k,zs):
    if r.rodzaj=='prostokatny':
        mapa={klucz_otworu(q[0]):q[4] for z in zs if (q:=_otwor(z)) is not None}
        a,b=k[1][1]
        return dist(mapa[a],mapa[b])
    return r.podzialka*sin(pi/len(r.otwory)) if k[0]=='rozstaw_cieciwa' else r.podzialka

def wymagane_rozstawy(zs):
    wynik={}
    for r in rozpoznaj_rozstawy(zs)[0]:
        for k,_ in _pary_rozstawu(r,zs):
            dl=_dlugosc_pary(r,k,zs)
            opis={'rozstaw_pcd':'średnica okręgu podziałowego','rozstaw_cieciwa':'cięciwa między sąsiednimi osiami (nie PCD)','rozstaw_liniowy':'rozstaw sąsiednich osi'}[k[0]]
            wynik[k]=f'{r.zrodlo}: {opis} {dl:.9g} mm (położenie grupy wymaga osobnego sprawdzenia)'
    return wynik


def planuj_rozstawy(zs,pas,punkty,konce,wierzcholki,centrum,n,x,*,dowody=None):
    """Każdy otwór grupy musi mieć zweryfikowany pełny okrąg rzutu i odrębny
    natywny punkt środka. Odległość dwóch osi pozostaje natywnym pomiarem.
    Dla PCD wykorzystujemy tylko parę o rzeczywistej odległości średnicowej.
    Nieparzyste grupy: pojedyncza rzeczywista cięciwa, osobny opis grupy.
    """
    from rt_plan_calego import Pomiar, grupy_stopni
    from rt_powiazania import rzutuj,TOL_POZ
    dane={klucz_otworu(q[0]):q for z in zs if (q:=_otwor(z)) is not None}
    wynik=[]; uwagi=[]
    for r in rozpoznaj_rozstawy(zs)[0]:
        pary=_pary_rozstawu(r,zs)
        if not pary:
            uwagi.append(f'{r.zrodlo}: brak rzeczywistej pary średnicowej PCD; wymaga innego oznaczenia.'); continue
        centra={}; osie_dowodu=[]; obwody_dowodu=[]
        for k in r.otwory:
            z,os,_,_,p=dane[k]
            if not rownolegle(os,n): break
            klucze=grupy_stopni(z); pp=[o for o in pas if o.klucz in klucze]
            c=rzutuj(p,centrum,n,x)
            if len(pp)!=1 or dist(pp[0].srodek,c)>TOL_POZ: break
            if any(o.klucz not in klucze and dist(o.srodek,c)<=TOL_POZ for o in pas): break
            rr=[ref for ref,q in punkty if dist(q,c)<=TOL_POZ]
            if len(rr)!=1 or any(dist(q,c)<=TOL_POZ for q in (*konce,*wierzcholki)): break
            centra[k]=(rr[0],c)
            osie_dowodu.append((rr[0],tuple(pp[0].srodek),pp[0].srednica))
            obwody_dowodu.append((rr[0],pp[0].ref,tuple(pp[0].srodek),pp[0].srednica))
        if len(centra)!=len(r.otwory) or len({o[0] for o in centra.values()})!=len(centra):
            uwagi.append(f'{r.zrodlo}: nie potwierdzono wszystkich odrębnych środków grupy rozstawu.'); continue
        for k,altern in pary:
            dl=_dlugosc_pary(r,k,zs)
            pp=[]
            for a,b in altern:
                ra,u=centra[a]; rb,v=centra[b]
                if abs(dist(u,v)-dl)<=TOL_POZ: pp.append(((ra,rb),u,v))
            if not pp: continue
            refs,u,v=pp[0]; alt=tuple(pp[1:])
            wynik.append(Pomiar(k,'Distance',refs,u,v,dl,tuple(q[0] for q in alt),alt))
            if dowody is not None and r.rodzaj=='kolowy' and len(pp)==len(altern):
                from rt_oznaczenia_dowod import rozstaw_kolowy
                try:
                    # Osobny dowód dla każdej równoważnej pary referencji.
                    d={tuple(sorted(rr)):rozstaw_kolowy(rzutuj(r.srodek,centrum,n,x),r.podzialka,
                       r.srednica_otworu,osie_dowodu,rr,dl) for rr,_,_ in pp}
                    from dataclasses import replace
                    dowody[k]={rr:replace(q,obwody=tuple(sorted(obwody_dowodu))) for rr,q in d.items()}
                except ValueError as e:
                    uwagi.append(f'{r.zrodlo}: pozostawiono zwykły wymiar rozstawu — {e}')
    return wynik,uwagi
