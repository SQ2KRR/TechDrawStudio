"""Warstwa śladu narzędzia na rzeczywistych osiach CAD, w mm arkusza.
Nie rozpoznaje rodzaju krawędzi i nie tworzy fikcyjnych przekrojów.
Profile są autorskimi nastawami prezentacji, a nie wymaganiami norm.
"""
from dataclasses import dataclass
from math import cos, sin, radians, hypot, isfinite, floor, ceil
import hashlib

ROLE = ('kontur','widoczna','niewidoczna','przekroj','cien','odnosnik','pomocnicza')
LIMIT_PUNKTOW = 300_000
LIMIT_KRESEK = 20_000

@dataclass(frozen=True)
class Profil:
    nazwa: str
    narzedzie: str
    tusz: str
    papier: str
    szerokosci_mm: tuple
    nacisk: float = 0.
    grafit: float = 0.
    kreskowanie_mm: float = 1.
    kat_kreskowania: float = 45.

PROFILY = {
    'leonardo': Profil('Leonardo 1490','pióro ptasie','#593b27','#f4e9d4',(.38,.25,.13,.20,.12,.12,.10),.34,0.,1.15,42),
    'edison': Profil('Edison 1880','stalówka patentowa','#161616','#ffffff',(.39,.25,.14,.16,.12,.12,.10),.10,0.,1.05,45),
    'tesla': Profil('Tesla 1888','tusz patentowy','#000000','#ffffff',(.43,.29,.16,.16,.12,.12,.10),0.,0.,.85,45),
    'lwow': Profil('Lwów 1935','grafion i ołówek','#28251f','#ffffff',(.48,.32,.20,.20,.15,.15,.13),.04,0.,1.25,45),
    '1955': Profil('Biuro 1955','grafion i szablon','#151515','#ffffff',(.50,.35,.25,.25,.18,.18,.18),0.,0.,1.4,45),
    '1985': Profil('Dokumentacja 1985','rapidograf','#111111','#ffffff',(.50,.35,.18,.18,.18,.18,.18),0.,0.,1.2,45),
    '1989': Profil('Ploter 1989','pisak plotera','#151515','#ffffff',(.35,.25,.18,.18,.18,.18,.18),0.,0.,1.0,45),
    'iso': Profil('Współczesny 2026','natywny CAD','#000000','#ffffff',(.50,.35,.25,.25,.18,.18,.18)),
}
GRAFIT = Profil('Lwów 1935 — szkic','ołówek grafitowy','#474744','#ffffff',(.42,.29,.18,.18,.13,.13,.12),.20,.30,1.25,45)


def _sprawdz(punkty):
    p=tuple(tuple(v) for v in punkty)
    if not 2<=len(p)<=LIMIT_PUNKTOW or any(len(v)!=2 or not all(isfinite(x) and abs(x)<=1e6 for x in v) for v in p):
        raise ValueError('Nieprawidłowa polilinia w mm arkusza.')
    return p


def fragmenty(punkty, profil, rola, *, ziarno='', naturalnosc=1.):
    """Dzieli oś bez przesuwania wierzchołków. Stałe szerokości dla tuszu technicznego.
    Zmienność zależy od długości fizycznej, nie od liczby próbek krzywej.
    """
    p=_sprawdz(punkty)
    if rola not in ROLE or not isfinite(naturalnosc) or not 0<=naturalnosc<=1: raise ValueError('Nieznana rola lub naturalność.')
    szer=profil.szerokosci_mm[ROLE.index(rola)]
    dl=sum(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(p,p[1:]))
    if dl<=1e-10: return ()
    if not profil.nacisk or not naturalnosc: return ((p,szer,1.),)
    liczba=max(1,min(256 if profil.grafit else 128,ceil(dl/(.65 if profil.grafit else 3.5))))
    krok=dl/liczba
    h=hashlib.sha256(str(ziarno).encode()).digest(); faza=int.from_bytes(h[:2],'little')/65536*6.283185307
    wynik=[]; frag=[p[0]]; przeb=0.; gran=krok
    def dodaj(f):
        i=len(wynik); u=(i+.5)/liczba
        # Gładka obwiednia nacisku, a nie niezależny szum każdego punktu.
        zm=.64*sin(faza+u*6.283185307)+.36*sin(faza*1.7+u*15.707963267)
        nac=1+profil.nacisk*naturalnosc*zm
        wynik.append((tuple(f),szer*nac,1.-profil.grafit*naturalnosc*(.5+.45*sin(faza+u*19.))) )
    for a,b in zip(p,p[1:]):
        d=hypot(b[0]-a[0],b[1]-a[1])
        if d<=1e-12: continue
        while len(wynik)<liczba-1 and gran<przeb+d:
            t=(gran-przeb)/d; q=(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))
            frag.append(q); dodaj(frag); frag=[q]; gran+=krok
        frag.append(b); przeb+=d
    if len(frag)>1: dodaj(frag)
    return tuple(wynik)


def kreska_svg(punkty, profil, rola, *, ziarno='', naturalnosc=1.):
    """Wektorowy ślad; kreski ukryte tylko jeśli tak oznaczyło je źródło."""
    if profil is PROFILY['iso']: raise ValueError('Współczesny arkusz pozostaje natywny, bez stylizacji.')
    out=[]
    # W kresce przerywanej podział na fragmenty resetowałby fazę linii.
    # Dlatego stosujemy jeden ciągły path i jawny wzór kresek.
    n=0. if rola=='niewidoczna' else naturalnosc
    for frag,w,a in fragmenty(punkty,profil,rola,ziarno=ziarno,naturalnosc=n):
        d='M'+' L'.join(f'{x:.6f},{y:.6f}' for x,y in frag)
        dash=' stroke-dasharray="2.5 1.3"' if rola=='niewidoczna' else ''
        out.append(f'<path d="{d}" fill="none" stroke="{profil.tusz}" stroke-width="{w:.5f}" stroke-opacity="{a:.5f}" stroke-linecap="round" stroke-linejoin="round" data-studio-rola-kreski="{rola}"{dash}/>')
    return ''.join(out)


def kreskowanie(pierscienie, profil):
    """Przecina linie z JAWNIE dostarczonym zamkniętym obszarem przekroju.
    Reguła parzystości obsługuje otwory; brak klasyfikacji materiału z obrazu.
    Pierścienie proste, bez samoprzecięć, we wspólnych mm arkusza.
    """
    p=[_sprawdz(k) for k in pierscienie]
    if not p or sum(map(len,p))>LIMIT_PUNKTOW or any(len(k)<4 or k[0]!=k[-1] for k in p): raise ValueError('Wymagane zamknięte pierścienie przekroju.')
    kat=radians(profil.kat_kreskowania); c,s=cos(kat),sin(kat)
    q=[[(x*c+y*s,-x*s+y*c) for x,y in k] for k in p]
    mn=min(y for k in q for x,y in k); mx=max(y for k in q for x,y in k)
    krok=profil.kreskowanie_mm
    lo=floor(mn/krok)+1; hi=ceil(mx/krok)
    if hi-lo>LIMIT_KRESEK or (hi-lo)*sum(map(len,p))>2_000_000: raise ValueError('Przekroczono budżet kreskowania.')
    wynik=[]
    for i in range(lo,hi):
        y=i*krok; xs=[]
        for k in q:
            for (x1,y1),(x2,y2) in zip(k,k[1:]):
                if (y1<=y<y2) or (y2<=y<y1): xs.append(x1+(x2-x1)*(y-y1)/(y2-y1))
        xs.sort()
        if len(xs)%2: raise ValueError('Niespójny obszar przekroju.')
        for x1,x2 in zip(xs[::2],xs[1::2]):
            if x2-x1>1e-8:
                wynik.append(((x1*c-y*s,x1*s+y*c),(x2*c-y*s,x2*s+y*c)))
                if len(wynik)>LIMIT_KRESEK: raise ValueError('Przekroczono budżet kreskowania.')
    return tuple(wynik)
