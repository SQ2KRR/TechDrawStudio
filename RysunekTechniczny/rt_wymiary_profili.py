"""Powiązanie rozpoznanych profili obrotowych z natywnymi wymiarami X/Y.
Nie tworzy wymiarów pozornych. Profil wewnętrzny wymaga przekroju osiowego.
Fazę/stożek opisują dwa niezależne wymiary składowe zamiast zgadywanego kąta.
"""
from collections import defaultdict
from math import dist
from rt_cechy import jednostkowy, prostopadly, odejmij
from rt_geometria import skalarny, wektorowy
from rt_powiazania import rownolegle, rzutuj, TOL_POZ
from rt_plan_calego import Pomiar, zgodny_odcinek, grupy_stopni


def _klucz(nazwa, profil, skladnik):
    return ('profil_wymiar', (nazwa, profil.sciany), skladnik)


def _cele(nazwa, p, zs):
    """Wartości i wspólne klucze z istniejącym planem długości stopni."""
    kl = lambda s: _klucz(nazwa, p, s)
    if p.rodzaj.startswith('rowek_pierscieniowy_'):
        szer = kl('szerokosc')
        if p.rodzaj.endswith('zewnetrzna'):
            # Szerokość rowka zewnętrznego jest tą samą informacją co
            # długość walca dna. Nie produkujemy drugiego wymiaru.
            pas = [k for z in zs if z.zrodlo == nazwa and z.rodzaj == 'profil_zewnetrzny'
                   for k, ss in grupy_stopni(z).items() if k[1] == (p.sciany[0],)
                   and abs(ss[-1].koniec-ss[0].poczatek-p.dlugosc) <= TOL_POZ]
            szer = ('dlugosc', pas[0]) if len(pas) == 1 else None
        wynik = [(szer, 'szerokość', p.dlugosc, 0)] if szer else []
        if len(p.glebokosci) == 2:
            # Głębokości od obu sąsiednich średnic mogą się różnić.
            wynik += [(kl('uskok'+str(i+1)), 'różnica promieni '+str(i+1), r, i+1)
                      for i,r in enumerate(p.glebokosci)]
        return wynik
    if p.rodzaj=='glebokosc_do_dna_fazowana':
        return [(kl('glebokosc'),'głębokość od płaskiego wlotu do dna',p.dlugosc,0)]
    if p.rodzaj in ('faza_obrotowa_zewnetrzna','poglebienie_stozkowe','stozek_wewnetrzny_z_wierzcholkiem'):
        return [(kl('osiowy'),'zakres osiowy',p.dlugosc,0),
                (kl('promieniowy'),'zakres promieniowy',abs(p.srednice[1]-p.srednice[0])/2,1)]
    return []


def wymagane_profile(nazwa, profile, zs):
    wynik = {}
    for p in profile:
        for k, opis, wartosc, _ in _cele(nazwa,p,zs):
            wynik[k] = f'{nazwa} {p.sciany}: {opis} {wartosc:.9g} mm'
    return wynik


def planuj_profile(nazwa, profile, sciany, zs, widoczne, punkty, centrum, n, x, przeciecie=None):
    """Dwie strony każdego obrotowego odcinka muszą wystąpić jednoznacznie
    w widocznym profilu, a dla wnętrza również w niezależnym przecięciu BREP.
    Brak wierzchołka lub konkurencyjna geometria blokują propozycję.
    Współrzędne w mm modelu. Przekrój=None oznacza zwykły rzut boczny.
    """
    n = jednostkowy(n); x = prostopadly(n,x); y = wektorowy(n,x)
    mapa = {f.nr:f for f in sciany}; wynik=[]; uwagi=[]; konkurencja=defaultdict(set)
    plany=[]
    for p in profile:
        if p.rodzaj=='glebokosc_do_dna_fazowana':
            if przeciecie is not None:
                pom=glebokosc_fazowana(nazwa,p,mapa,widoczne,punkty,centrum,n,x,przeciecie)
                if pom is not None: wynik.append(pom)
                else: uwagi.append(f'{nazwa} {p.sciany}: nie potwierdzono wlotu, płaskiego dna i linii przekroju.')
            continue
        f=mapa.get(p.sciany[0]); cele=_cele(nazwa,p,zs)
        if not f or not f.pierscienie or not cele: continue
        wewn = p.rodzaj != 'faza_obrotowa_zewnetrzna' and not p.rodzaj.endswith('zewnetrzna')
        if wewn and przeciecie is None: continue
        a=f.pierscienie[0]; os=jednostkowy(a.os)
        if abs(skalarny(n,os))>1e-7: continue
        if przeciecie is not None and abs(skalarny(odejmij(a.srodek,centrum),n))>1e-6: continue
        kier=0 if rownolegle(os,x) else 1 if rownolegle(os,y) else None
        if kier is None: continue
        def naroze(c,r,znak):
            q=list(rzutuj(c,centrum,n,x)); q[1-kier]+=znak*r; return tuple(q)
        if p.rodzaj.startswith('rowek_'):
            if len(f.pierscienie)!=2 or len(p.sciany)!=5: continue
            b=f.pierscienie[1]; pary=[]; boki=[]
            for i,(obr,nr) in enumerate(zip((a,b),(p.sciany[1],p.sciany[3]))):
                g=mapa.get(nr)
                q=next((q for q in g.pierscienie if q.id!=obr.id),None) if g else None
                if q is None or abs(abs(q.r-obr.r)-p.glebokosci[i])>TOL_POZ: break
                k=mapa.get(p.sciany[2+2*i])
                drugi=next((v for v in k.pierscienie if v.id!=q.id),None) if k else None
                if drugi is None: break
                pary.append((obr,q)); boki.append((q,drugi))
            if len(pary)!=2: continue
            odc=[[(naroze(a.srodek,a.r,z),naroze(b.srodek,b.r,z)),
                  *[(naroze(o.srodek,o.r,z),naroze(q.srodek,q.r,z)) for o,q in pary]] for z in (1,-1)]
            # W rzucie bocznym HLR może nie zwrócić odcinka uskoku:
            # krawędź kołowa jest widoczna krawędziowo. Potwierdzamy wtedy
            # końce przez obie linie sąsiednich pełnych walców (nie przez
            # wymyślony odcinek). W przekroju nadal wymagamy uskoku.
            if przeciecie is None:
                boczne=[[(naroze(q.srodek,q.r,z),naroze(d.srodek,d.r,z)) for q,d in boki] for z in (1,-1)]
            else: boczne=None
        else:
            boczne=None
            if len(f.pierscienie)==2: b=f.pierscienie[1]; c2,r2=b.srodek,b.r
            elif p.rodzaj=='stozek_wewnetrzny_z_wierzcholkiem':
                from rt_profile_obrotowe import na_osi
                pas=[v for v in f.wierzcholki if na_osi(v,a) and dist(v,a.srodek)>TOL_POZ]
                if len(pas)!=1: continue
                c2,r2=pas[0],0.
            else: continue
            odc=[[(naroze(a.srodek,a.r,z),naroze(c2,r2,z))] for z in (1,-1)]
        # Najpierw zbierz konkurencję wszystkich rozpoznanych profili.
        for strona in odc:
            for u,v in (strona[:1] if boczne is not None else strona):
                for o in widoczne:
                    if zgodny_odcinek(o,u,v): konkurencja[o.ref].add(p.sciany)
        plany.append((p,cele,kier,odc,boczne))
    for p,cele,kier,odc,boczne in plany:
        dowody=[]
        for j,strona in enumerate(odc):
            potw=[]
            for i,(u,v) in enumerate(strona):
                if boczne is not None and i>0:
                    a,b=boczne[j][i-1]
                    pas=[o for o in widoczne if zgodny_odcinek(o,a,b)]
                    if len(pas)!=1: break
                    potw.append((pas[0],u,v)); continue
                pas=[o for o in widoczne if zgodny_odcinek(o,u,v)]
                if len(pas)!=1 or len(konkurencja[pas[0].ref])!=1: break
                if przeciecie is not None and sum(zgodny_odcinek(o,u,v) for o in przeciecie)!=1: break
                potw.append((pas[0],u,v))
            dowody.append(potw)
        if any(len(d)!=len(o) for d,o in zip(dowody,odc)) or len({o.ref for d in dowody for o,_,_ in d})!=sum(map(len,dowody)):
            uwagi.append(f'{nazwa} {p.sciany}: brak jednoznacznego pełnego konturu profilu.'); continue
        for kl,opis,wartosc,i in cele:
            rowek=p.rodzaj.startswith('rowek_')
            os=kier if i==0 else 1-kier
            pary=[]
            for d in dowody:
                o,u,v=d[i if rowek else 0]
                if abs(abs(u[os]-v[os])-wartosc)>TOL_POZ: continue
                if rowek and i==0:
                    refs=(o.ref,)
                else:
                    rr=[[r for r,q in punkty if dist(q,t)<=TOL_POZ] for t in (u,v)]
                    if any(len(r)!=1 for r in rr) or rr[0]==rr[1]: continue
                    refs=(rr[0][0],rr[1][0])
                pary.append((refs,u,v))
            if not pary:
                uwagi.append(f'{nazwa} {p.sciany}: brak referencji: {opis}.'); continue
            refs,u,v=pary[0]; alt=tuple(pary[1:]); typ=('DistanceX','DistanceY')[os]
            wynik.append(Pomiar(kl,typ,refs,u,v,wartosc,tuple(a[0] for a in alt),alt))
    # Identyczna para punktów i typ wymiaru nie mogą opisywać różnych cech.
    kolizje=defaultdict(set)
    for p in wynik:
        for refs in (p.refs,*p.alternatywy): kolizje[(p.rodzaj,tuple(sorted(refs)))].add(p.klucz)
    zle={k for ks in kolizje.values() if len(ks)>1 for k in ks}
    if zle: uwagi.append('Konkurencja referencji kilku wymiarów profili; pominięto.')
    return [p for p in wynik if p.klucz not in zle],uwagi


def glebokosc_fazowana(nazwa,p,mapa,widoczne,punkty,centrum,n,x,przeciecie):
    """Natywna odległość od płaszczyzny większego obrzeża stożka do
    płaskiego dna. Wymaga pełnego dowodu topologii z rozpoznaj(), obu
    linii stożka, dna i co najmniej jednej pełnej tworzącej walca.
    Nie wyznacza głębokości od powierzchni zakrzywionej.
    """
    if len(p.sciany)!=4: return None
    f,g,pl,dno=(mapa.get(i) for i in p.sciany)
    if not all((f,g,pl,dno)) or len(f.pierscienie)!=2 or len(g.pierscienie)!=2 or len(dno.pierscienie)!=1: return None
    a,b=sorted(f.pierscienie,key=lambda r:r.r); d=dno.pierscienie[0]
    if not any(r.id==d.id for r in g.pierscienie) or not any(r.id==a.id for r in g.pierscienie) or not any(r.id==b.id for r in pl.pierscienie): return None
    os=jednostkowy(a.os); y=wektorowy(n,x)
    if abs(skalarny(n,os))>1e-7 or abs(skalarny(odejmij(a.srodek,centrum),n))>1e-6: return None
    kier=0 if rownolegle(os,x) else 1 if rownolegle(os,y) else None
    if kier is None: return None
    def naroz(r,znak):
        q=list(rzutuj(r.srodek,centrum,n,x)); q[1-kier]+=znak*r.r; return tuple(q)
    def linia(u,v):
        return all(sum(zgodny_odcinek(o,u,v) for o in linie)==1 for linie in (przeciecie,widoczne))
    if not all(linia(naroz(a,z),naroz(b,z)) for z in (-1,1)): return None
    if not linia(naroz(d,-1),naroz(d,1)): return None
    if not any(linia(naroz(a,z),naroz(d,z)) for z in (-1,1)): return None
    # Wlot: po obu stronach większego obrzeża istnieje płaska krawędź
    # sięgająca dalej promieniowo. Sam punkt stożka nie wystarcza.
    for znak in (-1,1):
        u=naroz(b,znak); pas=[]
        for o in przeciecie:
            for q,v in ((o.a,o.b),(o.b,o.a)):
                if dist(u,q)<=TOL_POZ and abs(v[kier]-q[kier])<=1e-6 and znak*(v[1-kier]-q[1-kier])>TOL_POZ: pas.append(o)
        if len(pas)!=1 or not linia(pas[0].a,pas[0].b): return None
    pary=[]
    for znak in (1,-1):
        u,v=naroz(b,znak),naroz(d,znak)
        if abs(abs(u[kier]-v[kier])-p.dlugosc)>1e-6: continue
        rr=[[r for r,q in punkty if dist(q,t)<=TOL_POZ] for t in (u,v)]
        if any(len(r)!=1 for r in rr) or rr[0]==rr[1]: continue
        pary.append(((rr[0][0],rr[1][0]),u,v))
    if not pary: return None
    refs,u,v=pary[0]; alt=tuple(pary[1:]); kl=_klucz(nazwa,p,'glebokosc')
    return Pomiar(kl,('DistanceX','DistanceY')[kier],refs,u,v,p.dlugosc,tuple(t[0] for t in alt),alt)
