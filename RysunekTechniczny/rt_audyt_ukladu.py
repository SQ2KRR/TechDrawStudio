"""Kontrola wielu widoków w jednym układzie mm papieru.
Napisy i linie są oszacowaniami, nie ścieżkami natywnego renderera.
"""
from dataclasses import dataclass
from math import isfinite, hypot
from rt_kolizje_linii import EPS, Linia, ocena, przecina_prostokat
from rt_plan_wymiarow import przecina, zawiera
from rt_dodatkowe_widoki import poprawny


@dataclass(frozen=True)
class WymiarArkusza:
    nazwa: str
    widok: str
    napis: tuple
    linie: tuple = ()


def przesun_punkt(p,xy):
    return p[0]+xy[0],p[1]+xy[1]


def przesun_prostokat(r,xy):
    return r[0]+xy[0],r[1]+xy[0],r[2]+xy[1],r[3]+xy[1]


def przesun_wymiar(w,xy):
    return WymiarArkusza(w.nazwa,w.widok,przesun_prostokat(w.napis,xy),
                         tuple(Linia(przesun_punkt(l.a,xy),przesun_punkt(l.b,xy),l.rodzaj) for l in w.linie))


def obwiednia_wymiaru(w):
    """Obejmuje napis i wszystkie odcinki; zapas wyłącznie numeryczny.
    Długość najdłuższego odcinka uwzględnia tolerancję równoległości
    w relacja(), dlatego filtr nie usuwa niemal współliniowych par.
    """
    a,b,c,d=w.napis
    zapas=EPS
    for l in w.linie:
        x,y=l.a; u,v=l.b
        a=min(a,x,u); b=max(b,x,u); c=min(c,y,v); d=max(d,y,v)
        zapas=max(zapas, EPS*(1+hypot(u-x,v-y)))
    return a-zapas,b+zapas,c-zapas,d+zapas


def audyt(granice, tabliczki, widoki, wymiary, limit=400):
    """Wspólny układ arkusza, bez zmieniania położeń. Nie przeliczamy
    ujemnego wyniku jako dowodu braku wszystkich kolizji renderera.
    """
    wymiary=tuple(wymiary); tabliczki=tuple(tabliczki)
    if len(wymiary)>limit or len(widoki)>12 or sum(len(w.linie) for w in wymiary)>4000:
        raise ValueError('Przekroczono budżet kontroli układu.')
    if not poprawny(granice) or not all(poprawny(r) for r in (*tabliczki,*widoki.values(),*(w.napis for w in wymiary))):
        raise ValueError('Nieprawidłowa obwiednia kontroli układu.')
    if len({w.nazwa for w in wymiary})!=len(wymiary) or any(w.widok not in widoki for w in wymiary):
        raise ValueError('Nie potwierdzono przypisania wymiarów do widoków.')
    if any(len(p)!=2 or not all(isfinite(x) for x in p) for w in wymiary for l in w.linie for p in (l.a,l.b)):
        raise ValueError('Nieprawidłowy przebieg linii.')
    wynik=[]
    def wpis(k,a,b): wynik.append((k,a,b))
    def na_stronie(p): return granice[0]<=p[0]<=granice[1] and granice[2]<=p[1]<=granice[3]
    for i,(n,r) in enumerate(widoki.items()):
        if not zawiera(granice,r): wpis('widok_poza_ramka',n,'ramka')
        if any(przecina(r,t) for t in tabliczki): wpis('widok_tabliczka',n,'tabliczka')
        for m,s in list(widoki.items())[i+1:]:
            if przecina(r,s): wpis('widok_widok',n,m)
    obwiednie=[obwiednia_wymiaru(w) for w in wymiary]
    for i,w in enumerate(wymiary):
        if not zawiera(granice,w.napis): wpis('napis_poza_ramka',w.nazwa,'ramka')
        if any(not na_stronie(p) for l in w.linie for p in (l.a,l.b)): wpis('linia_poza_ramka',w.nazwa,'ramka')
        for n,r in [*widoki.items(),*((f'tabliczka {i+1}',t) for i,t in enumerate(tabliczki))]:
            if przecina(w.napis,r): wpis('napis_obszar',w.nazwa,n)
            if n!=w.widok and any(przecina_prostokat(l,r) for l in w.linie): wpis('linia_obszar',w.nazwa,n)
        for j in range(i+1,len(wymiary)):
            if not przecina(obwiednie[i],obwiednie[j]): continue
            q=wymiary[j]
            if przecina(w.napis,q.napis): wpis('napis_napis',w.nazwa,q.nazwa)
            a,b,c=ocena(w.linie,[q.napis],q.linie)
            a+=sum(przecina_prostokat(l,w.napis) for l in q.linie)
            if a: wpis('linia_napis',w.nazwa,q.nazwa)
            if b: wpis('nakladanie',w.nazwa,q.nazwa)
            if c: wpis('przeciecie',w.nazwa,q.nazwa)
    return dict(kolizje=wynik,bez_linii=[w.nazwa for w in wymiary if not w.linie],
                liczba_widokow=len(widoki),liczba_wymiarow=len(wymiary))
