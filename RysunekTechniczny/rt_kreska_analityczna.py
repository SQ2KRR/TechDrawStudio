"""Tworzące walców i stożków, z próbkowaną kontrolą widoczności.
Osie kresek wynikają z parametryzacji B-Rep, nie z przepływu po siatce.
Siatka służy wyłącznie do zachowawczego testu zasłonięcia. To nie jest
ścisły analityczny dowód widoczności na całej długości odcinka.
"""
from dataclasses import dataclass
from math import ceil, floor, hypot, isfinite, sqrt
from typing import Callable
from rt_budzet_siatki import teseluj_sciane

ROZDZIELCZOSC = 220
LIMIT_TROJKATOW = 30000
LIMIT_PROBEK = 80000
LIMIT_KLASYFIKACJI = 20000
LIMIT_SCIAN = 200
LICZBA_TWORZACYCH = 120


@dataclass(frozen=True)
class Powierzchnia:
    """Współrzędne w osiach rzutu; normalna jednostkowa, Z do obserwatora."""
    zakres: tuple[float, float, float, float]
    punkt: Callable[[float, float], tuple[float, float, float]]
    normalna: Callable[[float, float], tuple[float, float, float]]
    wewnatrz: Callable[[float, float], bool]


def kreski_tworzacych(siatki, powierzchnie, granice, tolerancja_siatki, styl='tesla'):
    """Każda siatka ma identyfikator ściany, także dla ścian niekreskowanych.
    None oznacza brak obsługi/budżetu (wywołujący może użyć starej metody).
    Pusty wynik oznacza poprawny brak widocznych kresek. Nigdy nie łączymy
    fragmentów po obu stronach otworu ani zasłonięcia.
    """
    if styl not in ('tesla', 'edison'):
        raise ValueError('Nieznany profil kreski analitycznej.')
    if not powierzchnie or len(siatki) > LIMIT_SCIAN:
        return None
    if sum(len(t) for t in siatki) > LIMIT_TROJKATOW:
        return None
    x0,x1,y0,y1 = granice
    if not all(isfinite(q) for q in (*granice,tolerancja_siatki)) or min(x1-x0,y1-y0,tolerancja_siatki)<=0:
        raise ValueError('Nieprawidłowy obszar kreskowania.')
    krok = max(x1-x0,y1-y0)/ROZDZIELCZOSC
    nx,ny = ceil((x1-x0)/krok),ceil((y1-y0)/krok)
    glebia = [float('-inf')]*(nx*ny)
    sciany = [-1]*(nx*ny)
    # Przy równej głębokości różnych ścian nie wybieramy arbitralnego właściciela.
    for id_sciany,trojkaty in enumerate(siatki):
        for a,b,c in trojkaty:
            if any(not isfinite(q) for p in (a,b,c) for q in p):
                raise ValueError('Nieprawidłowy wierzchołek siatki.')
            ux,uy,uz=(b[i]-a[i] for i in range(3)); vx,vy,vz=(c[i]-a[i] for i in range(3))
            wyz=ux*vy-uy*vx
            if abs(wyz)<1e-14: continue
            xa=max(0,floor((min(a[0],b[0],c[0])-x0)/krok)); xb=min(nx-1,floor((max(a[0],b[0],c[0])-x0)/krok))
            ya=max(0,floor((min(a[1],b[1],c[1])-y0)/krok)); yb=min(ny-1,floor((max(a[1],b[1],c[1])-y0)/krok))
            for j in range(ya,yb+1):
                dy=y0+(j+.5)*krok-a[1]
                for i in range(xa,xb+1):
                    dx=x0+(i+.5)*krok-a[0]
                    l=(dx*vy-dy*vx)/wyz; m=(ux*dy-uy*dx)/wyz
                    if l<0 or m<0 or l+m>1: continue
                    z=a[2]+l*uz+m*vz; k=j*nx+i
                    if z>glebia[k]+1e-8:
                        glebia[k]=z; sciany[k]=id_sciany
                    elif abs(z-glebia[k])<=1e-8 and sciany[k]!=id_sciany:
                        sciany[k]=-2
    def widoczny(p,n,id_sciany):
        i=floor((p[0]-x0)/krok); j=floor((p[1]-y0)/krok)
        if not (1<=i<nx-1 and 1<=j<ny-1) or n[2]<.22: return False
        # Rezerwa jednej komórki od obrysu, szwu między ścianami i otworu.
        if any(sciany[(j+dj)*nx+i+di]!=id_sciany for di in (-1,0,1) for dj in (-1,0,1)): return False
        dx=x0+(i+.5)*krok-p[0]; dy=y0+(j+.5)*krok-p[1]
        z_styczna=p[2]-(n[0]*dx+n[1]*dy)/n[2]
        return abs(z_styczna-glebia[j*nx+i])<=2*tolerancja_siatki+.3*krok
    kandydaci=[]; zuzyte=0; klasyfikacje=0
    for id_sciany, f in powierzchnie.items():
        u0,u1,v0,v1=f.zakres
        if not all(isfinite(q) for q in f.zakres) or u1<=u0 or v1<=v0: continue
        vm=(v0+v1)/2; probne=[]
        for k in range(LICZBA_TWORZACYCH):
            u=u0+(k+.5)*(u1-u0)/LICZBA_TWORZACYCH
            n=f.normalna(u,vm)
            if not all(isfinite(q) for q in n) or n[2]<.22: continue
            jasnosc=max(0.,min(1.,-.48*n[0]+.62*n[1]+.62*n[2]))
            probne.append((k,u,n,jasnosc))
        if not probne: continue
        minimum=min(p[3] for p in probne); maksimum=max(p[3] for p in probne)
        # Szeroki, biały refleks jest ważniejszy od dużej liczby kresek.
        # Gęstość zmniejszamy w kierunku światła, bez imitowania rowków.
        faza=0.
        for k,u,n,jasnosc in probne:
            jasnosc_wzgledna=(jasnosc-minimum)/max(.15,maksimum-minimum)
            if jasnosc>(.88 if styl=='tesla' else .79) or jasnosc_wzgledna>(.76 if styl=='tesla' else .67): continue
            gestosc=1.-.72*jasnosc_wzgledna
            poprzednia=floor(faza); faza+=gestosc
            if floor(faza)==poprzednia: continue
            a=f.punkt(u,v0); b=f.punkt(u,v1); m=f.punkt(u,vm)
            if not all(isfinite(q) for p in (a,b,m) for q in p): continue
            # Stałe U na walcu/stożku daje rzeczywistą prostą. Nie stosować
            # skrótu do powierzchni o dowolnej parametryzacji.
            if sqrt(sum((m[i]-(a[i]+b[i])/2)**2 for i in range(3)))>1e-7*max(1.,sqrt(sum((a[i]-b[i])**2 for i in range(3)))): continue
            dl=hypot(b[0]-a[0],b[1]-a[1]); liczba=max(1,ceil(dl/(krok*.45)))
            if dl<3*krok: continue
            zuzyte+=liczba+1
            if zuzyte>LIMIT_PROBEK: return None
            pocz=None; kon=None
            for j in range(liczba+1):
                t=j/liczba; v=v0+(v1-v0)*t
                p=tuple(a[i]+(b[i]-a[i])*t for i in range(3))
                # Normalna tworzącej walca/stożka jest stała z V. Otwory
                # odrzuca test właściciela siatki i klasyfikacja UV/B-Rep.
                dobry=widoczny(p,n,id_sciany)
                if dobry:
                    klasyfikacje+=1
                    if klasyfikacje>LIMIT_KLASYFIKACJI: return None
                    dobry=f.wewnatrz(u,v)
                if dobry:
                    if pocz is None: pocz=p[:2]
                    kon=p[:2]
                if (not dobry or j==liczba) and pocz is not None:
                    if hypot(kon[0]-pocz[0],kon[1]-pocz[1])>=2*krok:
                        kandydaci.append((jasnosc,id_sciany,k,pocz,kon))
                    pocz=None; kon=None
    # Ciemne partie najpierw, a przy remisie długie, nie krótkie fragmenty.
    kandydaci.sort(key=lambda q:(q[0],-hypot(q[4][0]-q[3][0],q[4][1]-q[3][1]),q[1],q[2],q[3]))
    return tuple((a,b) for _,_,_,a,b in kandydaci)


def z_scian_freecad(ksztalty, rzutuj, rzutuj_normalna, granice, skala, styl):
    """Adapter FreeCAD; bez nowych zależności w instalacji dodatku."""
    sciany=[f for s in ksztalty for f in s.Faces]
    if len(sciany)>LIMIT_SCIAN: return None
    typy=[type(f.Surface).__name__ for f in sciany]
    if not any(t in ('Cylinder','Cone') for t in typy): return None
    # Inne powierzchnie zakrzywione pozostają przy poprzedniej metodzie.
    if any(t not in ('Cylinder','Cone','Plane') for t in typy): return None
    siatki=[]; powierzchnie={}; licznik=0
    odchylka=.05
    for i,(f,typ) in enumerate(zip(sciany,typy)):
        punkty,trojkaty=teseluj_sciane(f,odchylka)
        licznik+=len(trojkaty)
        if not trojkaty or licznik>LIMIT_TROJKATOW: return None
        p=[rzutuj(q) for q in punkty]
        siatki.append([tuple(p[j] for j in t) for t in trojkaty])
        if typ in ('Cylinder','Cone'):
            powierzchnie[i]=Powierzchnia(tuple(f.ParameterRange),
                lambda u,v,f=f: rzutuj(f.valueAt(u,v)),
                lambda u,v,f=f: rzutuj_normalna(f.normalAt(u,v)),
                lambda u,v,f=f: bool(f.isInside(f.valueAt(u,v),1e-6,False)))
    return kreski_tworzacych(siatki,powierzchnie,granice,odchylka*skala,styl)
