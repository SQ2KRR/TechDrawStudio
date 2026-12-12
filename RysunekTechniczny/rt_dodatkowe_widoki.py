"""Rozmieszczenie widoków uzupełniających. Milimetry papieru i modelu jawnie rozdzielone."""
from dataclasses import dataclass
from math import dist, isfinite
from rt_szczegoly_model import SKALE_SZCZEGOLU

EPS = 1e-9  # mm papieru, wyłącznie błąd arytmetyki zmiennoprzecinkowej


def poprawny(r):
    return len(r)==4 and all(isfinite(a) for a in r) and r[0]<r[1] and r[2]<r[3]


def obrys(xy, szer, wys):
    x,y=xy
    return x-szer/2,x+szer/2,y-wys/2,y+wys/2


def powieksz(r, luz):
    return r[0]-luz,r[1]+luz,r[2]-luz,r[3]+luz


def miesci(r, granice, przeszkody):
    return (poprawny(r) and granice[0]-EPS<=r[0] and r[1]<=granice[1]+EPS and granice[2]-EPS<=r[2] and r[3]<=granice[3]+EPS
            and not any(r[0]<b-EPS and a<r[1]-EPS and r[2]<d-EPS and c<r[3]-EPS for a,b,c,d in przeszkody))


def miejsce(granice, przeszkody, szer, wys, preferowany):
    """Przemiatanie po X i wolne przedziały Y. Styczność dopuszczalna;
    wymagany zapas musi wcześniej wejść do obwiedni. Nie ma siatki próbkowania.
    """
    przeszkody=tuple(przeszkody)
    if not poprawny(granice) or not all(poprawny(r) for r in przeszkody) or not all(isfinite(v) for v in (szer,wys,*preferowany)) or min(szer,wys)<=0:
        raise ValueError('Nieprawidłowa obwiednia rozmieszczenia.')
    if len(przeszkody)>200: return None
    a,b,c,d=granice; w,h=szer/2,wys/2
    l,p,bot,top=a+w,b-w,c+h,d-h
    if l>p or bot>top: return None
    px,py=preferowany
    xs={l,p,min(p,max(l,px))}
    for r in przeszkody: xs.update((r[0]-w,r[1]+w))
    wynik=[]
    for x in sorted(t for t in xs if l<=t<=p):
        # Łączymy tylko nakładające się otwarte przedziały; punkt styczny
        # między dwiema przeszkodami jest poprawny dzięki wcześniejszym zapasom.
        zabronione=[]
        for r in sorted(przeszkody,key=lambda r:r[2]):
            if not (x-w<r[1]-EPS and r[0]<x+w-EPS): continue
            u,v=r[2]-h,r[3]+h
            if zabronione and u<zabronione[-1][1]-EPS:
                zabronione[-1]=(zabronione[-1][0],max(v,zabronione[-1][1]))
            else: zabronione.append((u,v))
        y=min(top,max(bot,py)); ys={y,bot,top}
        for u,v in zabronione:
            if u<y<v: ys.update((u,v)); break
        for y in sorted((t for t in ys if bot-EPS<=t<=top+EPS),key=lambda t:(abs(t-py),-t)):
            if miesci(obrys((x,y),szer,wys),granice,przeszkody):
                wynik.append((x,y)); break
    return min(wynik,key=lambda q:(dist(q,preferowany),-q[1],q[0])) if wynik else None


@dataclass(frozen=True)
class ObszarCechy:
    klucz: tuple
    srodek: tuple  # mm modelu
    promien: float
    rozmiar: float  # wielkość informacji wymiarowej w mm modelu


@dataclass(frozen=True)
class SzczegolPlan:
    klucze: tuple
    srodek: tuple
    promien: float
    skala: float
    xy: tuple  # mm papieru w układzie rzutu bazowego
    obwiednia: tuple


def obszar_cechy(klucz, wymiar, skala):
    """Tylko lokalne cechy; rozstawy i wymiary od bazy nie są szczegółami.
    Punkty planu Wymiar są w mm papieru, natomiast AnchorPoint w mm modelu.
    """
    if klucz[0] not in ('srednica','przejscie','profil_wymiar','glebokosc','dlugosc'): return None
    if not isfinite(skala) or skala<=0: raise ValueError('Nieprawidłowa skala źródła.')
    a,b=(tuple(v/skala for v in p) for p in (wymiar.a,wymiar.b))
    d=wymiar.wartosc
    if not all(isfinite(v) for v in (*a,*b,d)) or d<=0: return None
    if wymiar.rodzaj in ('Diameter','Radius'):
        c=a; r=dist(a,b)*1.35
    else:
        c=tuple((u+v)/2 for u,v in zip(a,b)); r=dist(a,b)*.75
    return ObszarCechy(klucz,c,max(.05,r),d)


def planuj_szczegoly(cechy, skala_bazy, granice, przeszkody, istniejace=(), prog=8., limit=6, zapas=10.):
    """Powiększamy lokalną informację mniejszą niż prog mm na papierze.
    Utrzymujemy niezależną skalę >=2:1, większą od bazy; nie zmniejszamy
    powiększenia poniżej progu czytelności tylko po to, aby zmieścić widok.
    Istniejące obszary (środek, promień, skala) chronią przed duplikatem.
    """
    if not all(isfinite(v) for v in (skala_bazy,prog,zapas)) or min(skala_bazy,prog,zapas)<=0 or not isinstance(limit,int) or not 0<=limit<=12:
        raise ValueError('Nieprawidłowe parametry automatyki szczegółów.')
    zajete=list(przeszkody); obszary=list(istniejace); wynik=[]; brak=[]
    for c in sorted(cechy,key=lambda c:(c.rozmiar,repr(c.klucz))):
        if not all(isfinite(v) for v in (*c.srodek,c.promien,c.rozmiar)) or min(c.promien,c.rozmiar)<=0: raise ValueError('Nieprawidłowy obszar cechy.')
        if c.rozmiar*skala_bazy>=prog: continue
        if any(dist(p,c.srodek)+c.promien<=r+1e-8 and s>skala_bazy and c.rozmiar*s>=prog for p,r,s in obszary): continue
        if len(wynik)>=limit: brak.append((c.klucz,'limit szczegółów')); continue
        skale=[s for s in SKALE_SZCZEGOLU if s>skala_bazy and c.rozmiar*s>=prog]
        if not skale:
            brak.append((c.klucz,'wymagana skala przekracza zakres automatu 100:1')); continue
        # Najmniejsza wystarczająca podziałka pozostawia miejsce na wymiary i inne widoki.
        s=skale[0]; d=2*(c.promien*s+zapas)
        cel=(c.srodek[0]*skala_bazy,c.srodek[1]*skala_bazy)
        xy=miejsce(granice,zajete,d,d,cel)
        if xy is None: brak.append((c.klucz,'brak miejsca przy wymaganej podziałce')); continue
        r=obrys(xy,d,d); zajete.append(r); obszary.append((c.srodek,c.promien,s))
        wynik.append(SzczegolPlan((c.klucz,),c.srodek,c.promien,s,xy,r))
    return wynik,brak


def planuj_ciecia(kandydaci, wymagane, granice, przeszkody, limit=6, zapas=10.):
    """Kandydat: (Ciecie, szerokość papierowa, wysokość papierowa).
    Wybieramy największe nowe pokrycie, nigdy nie rezerwujemy informacji
    dla przekroju, którego nie udało się rozmieścić.
    """
    if not isinstance(limit,int) or not 0<=limit<=12 or not isfinite(zapas) or zapas<=0:
        raise ValueError('Nieprawidłowe parametry przekrojów.')
    pozostale=set(wymagane); zajete=list(przeszkody); wynik=[]; kandydaci=list(kandydaci)
    if any(not all(isfinite(a) and a>0 for a in (w,h)) for _,w,h in kandydaci):
        raise ValueError('Nieprawidłowa obwiednia przekroju.')
    while pozostale and len(wynik)<limit:
        mozliwe=[]
        for c,w,h in kandydaci:
            nowe=pozostale.intersection(c.cechy)
            if not nowe: continue
            xy=miejsce(granice,zajete,w+2*zapas,h+2*zapas,(0,0))
            if xy is not None: mozliwe.append((c,xy,obrys(xy,w+2*zapas,h+2*zapas),len(nowe)))
        if not mozliwe: break
        c,xy,b,_=max(mozliwe,key=lambda q:(q[3],-abs(q[0].procent-50)))
        wynik.append((c,xy,b)); zajete.append(b); pozostale.difference_update(c.cechy)
    return wynik,tuple(sorted(pozostale))
