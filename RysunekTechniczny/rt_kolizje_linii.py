"""Szacowane przebiegi linii wymiarowych w mm papieru.
Nie są to ścieżki z renderera TechDraw. Nie uznajemy przecięć linii
pomocniczych za bezwarunkowy błąd; służą do wyboru czytelniejszego układu.
"""
from dataclasses import dataclass
from math import hypot, isfinite, atan2, cos, sin, pi, ceil

EPS = 1e-7


@dataclass(frozen=True)
class Linia:
    a: tuple
    b: tuple
    rodzaj: str


def przebieg(w, xy):
    """Wymiary liniowe i potwierdzony Angle3Pt. Łuk kąta jest przybliżony.
    Ø/R oraz inne kąty nadal zależą od sposobu prowadzenia strzałki.
    Nie zastępujemy ich zmyślonymi odcinkami.
    """
    a,b=w.a,w.b
    if not all(len(p)==2 and all(isfinite(q) for q in p) for p in (a,b,xy)):
        raise ValueError('Nieprawidłowa geometria wymiaru.')
    if w.rodzaj=='Angle3Pt': return luk_kata(w,xy)
    if w.rodzaj=='DistanceX':
        c,d=(a[0],xy[1]),(b[0],xy[1])
    elif w.rodzaj=='DistanceY':
        c,d=(xy[0],a[1]),(xy[0],b[1])
    elif w.rodzaj=='Distance':
        dx,dy=b[0]-a[0],b[1]-a[1]; dl=hypot(dx,dy)
        if dl<=EPS: return ()
        nx,ny=-dy/dl,dx/dl
        od=(xy[0]-a[0])*nx+(xy[1]-a[1])*ny
        c,d=(a[0]+nx*od,a[1]+ny*od),(b[0]+nx*od,b[1]+ny*od)
    else: return ()
    return tuple(Linia(p,q,t) for p,q,t in ((a,c,'pomocnicza'),(b,d,'pomocnicza'),(c,d,'wymiarowa')) if hypot(p[0]-q[0],p[1]-q[1])>EPS)


def luk_kata(w,xy):
    """Wewnętrzny sektor; poza sektorem nie zgadujemy przebiegu renderera.
    Odcinki łuku do 5°, maks. 36, bez grotów i odsunięć linii pomocniczych.
    """
    from rt_katy import wartosc_kata
    if len(w.ramiona)!=3: return ()
    a,b,c=w.ramiona
    try: kat=wartosc_kata(a,b,c)
    except ValueError: return ()
    if not isfinite(w.wartosc) or abs(kat-w.wartosc)>1e-6: return ()
    u=atan2(a[1]-b[1],a[0]-b[0]); v=atan2(c[1]-b[1],c[0]-b[0])
    delta=(v-u+pi)%(2*pi)-pi
    r=hypot(xy[0]-b[0],xy[1]-b[1])
    if r<=EPS: return ()
    t=(atan2(xy[1]-b[1],xy[0]-b[0])-u+pi)%(2*pi)-pi
    if not min(0,delta)-EPS<=t<=max(0,delta)+EPS: return ()
    n=max(1,ceil(abs(delta)*36/pi))
    pp=[(b[0]+r*cos(u+delta*i/n),b[1]+r*sin(u+delta*i/n)) for i in range(n+1)]
    linie=[Linia(p,q,'wymiarowa') for p,q in zip(pp,pp[1:])]
    for p,q in ((a,pp[0]),(c,pp[-1])):
        if hypot(p[0]-q[0],p[1]-q[1])>EPS: linie.append(Linia(p,q,'pomocnicza'))
    return tuple(linie)


def przecina_prostokat(linia,r):
    """Przecięcie otwartego wnętrza prostokąta (Liang–Barsky). Styk nie jest kolizją."""
    a,b=linia.a,linia.b; lo,hi=0.,1.
    for i in (0,1):
        p,q=r[2*i]+EPS,r[2*i+1]-EPS; d=b[i]-a[i]
        if p>=q: return False
        if abs(d)<=EPS:
            if not p<a[i]<q: return False
            continue
        u,v=sorted(((p-a[i])/d,(q-a[i])/d)); lo=max(lo,u); hi=min(hi,v)
        if hi-lo<=EPS: return False
    return True


def relacja(a,b):
    """Przecięcie, styk T albo nakładanie; wspólny koniec pomijamy."""
    p,q,r,s=a.a,a.b,b.a,b.b
    ux,uy=q[0]-p[0],q[1]-p[1]; vx,vy=s[0]-r[0],s[1]-r[1]
    du,dv=hypot(ux,uy),hypot(vx,vy)
    if min(du,dv)<=EPS: return None
    dx,dy=r[0]-p[0],r[1]-p[1]; det=ux*vy-uy*vx
    if abs(det)<=EPS*du*dv:
        if abs(dx*uy-dy*ux)>EPS*du: return None
        t0=(dx*ux+dy*uy)/du; t1=((s[0]-p[0])*ux+(s[1]-p[1])*uy)/du
        return 'nakladanie' if min(du,max(t0,t1))-max(0.,min(t0,t1))>EPS else None
    t=(dx*vy-dy*vx)/det; u=(dx*uy-dy*ux)/det
    if -EPS/du<=t<=1+EPS/du and -EPS/dv<=u<=1+EPS/dv:
        if EPS/du<t<1-EPS/du or EPS/dv<u<1-EPS/dv: return 'przeciecie'
    return None


def ocena(linie, napisy, inne):
    """Priorytet: nie zasłaniać cudzego tekstu, potem nie nakładać linii.
    Wspólne linie pomocnicze są dopuszczalne (np. wymiarowanie od jednej bazy).
    """
    tekst=sum(przecina_prostokat(l,r) for l in linie for r in napisy)
    nakl=przec=0
    for a in linie:
        for b in inne:
            t=relacja(a,b)
            if t=='nakladanie' and (a.rodzaj=='wymiarowa' or b.rodzaj=='wymiarowa'): nakl+=1
            elif t=='przeciecie': przec+=1
    return tekst,nakl,przec


def audyt(wymiary):
    """Pary (Wymiar, xy). Raportuje tylko obsługiwane, oszacowane przebiegi."""
    from rt_plan_wymiarow import obszar_napisu
    dane=[(w.klucz,przebieg(w,xy),obszar_napisu(w,xy)) for w,xy in wymiary]
    wynik=[]
    for i,(n,linie,r) in enumerate(dane):
        for m,inne,s in dane[i+1:]:
            a,b,c=ocena(linie,[s],inne)
            a+=sum(przecina_prostokat(l,r) for l in inne)
            if a: wynik.append((n,m,'linia / napis'))
            if b: wynik.append((n,m,'nakładanie linii wymiarowych'))
            if c: wynik.append((n,m,'przecięcie linii'))
    return wynik,tuple(n for n,linie,_ in dane if not linie)
