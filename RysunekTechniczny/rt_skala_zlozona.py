"""Plan skalowania i rozmieszczania niezależnych bloków arkusza, mm papieru."""
from dataclasses import dataclass
from math import isfinite, isclose
from rt_dodatkowe_widoki import poprawny, powieksz, miesci
from rt_rozmieszczenie_zlozone import Blok, planuj_bloki, przesun


@dataclass(frozen=True)
class WidokSkali:
    nazwa: str
    grupa: str
    xy: tuple
    obrys: tuple
    skala: float
    szczegol: bool = False
    napisy: tuple = ()


def wspolrzedna(x,a,b,m):
    if x<a: return a*m+x-a
    if x>b: return b*m+x-b
    return x*m


def nowe_xy(xy,obrys,m):
    return tuple(wspolrzedna(x,obrys[2*i],obrys[2*i+1],m) for i,x in enumerate(xy))


def lacz(rr):
    return min(r[0] for r in rr),max(r[1] for r in rr),min(r[2] for r in rr),max(r[3] for r in rr)


def obwiednie(widoki,zapas=8.):
    if not isfinite(zapas) or zapas<0: raise ValueError('Nieprawidłowa rezerwa.')
    grupy={}; osobne={}; nazwy=set()
    for v in widoki:
        if v.nazwa in nazwy or not v.grupa or len(v.xy)!=2 or not all(isfinite(x) for x in (*v.xy,v.skala)) or v.skala<=0 or not poprawny(v.obrys) or not all(poprawny(r) for r in v.napisy):
            raise ValueError('Nieprawidłowe dane widoku.')
        nazwy.add(v.nazwa)
        r=powieksz(przesun(lacz([v.obrys,*v.napisy]),v.xy),zapas)
        osobne[v.nazwa]=r; grupy.setdefault(v.grupa,[]).append(r)
    return [Blok(k,lacz(rr)) for k,rr in grupy.items()],osobne


def planuj(granice,widoki,przeszkody,zapas=8.):
    bloki,_=obwiednie(widoki,zapas)
    return planuj_bloki(granice,bloki,przeszkody)


def sprawdz(granice,widoki,przeszkody,zapas=8.):
    """Sprawdzenie również wewnątrz grupy rzutów, a nie tylko obwiedni grupy."""
    _,osobne=obwiednie(widoki,zapas)
    for n,r in osobne.items():
        if not miesci(r,granice,[*przeszkody,*(q for k,q in osobne.items() if k!=n)]):
            raise ValueError('Niepotwierdzony układ widoku: '+n)


def weryfikuj_skale(przed,po,skala):
    """Sprawdzamy niezależne podziałki szczegółów i rzeczywisty rozmiar HLR."""
    if not isfinite(skala) or not .1<=skala<=5: raise ValueError('Skala główna: 10–500%.')
    a={v.nazwa:v for v in przed}; b={v.nazwa:v for v in po}
    if len(a)!=len(przed) or len(b)!=len(po) or a.keys()!=b.keys(): raise ValueError('Zmienił się zestaw widoków.')
    for n,v in a.items():
        u=b[n]; s=v.skala if v.szczegol else skala
        if u.grupa!=v.grupa or u.szczegol!=v.szczegol or not isclose(u.skala,s,rel_tol=0,abs_tol=1e-8): raise ValueError('Zmiana niezależnej podziałki lub grupy: '+n)
        m=s/v.skala
        if any(not isclose(u.obrys[j+1]-u.obrys[j],(v.obrys[j+1]-v.obrys[j])*m,rel_tol=1e-4,abs_tol=.02) for j in (0,2)):
            raise ValueError('Niepotwierdzona przeliczona geometria: '+n)
