"""Odnośniki patentowe do rzeczywistych punktów widocznych krawędzi.
Nie rozpoznają funkcji części ani nie są oznaczeniami wykonawczymi.
Współrzędne w mm papieru (Y w dół); nie modyfikują geometrii.
"""
from dataclasses import dataclass
from math import hypot


@dataclass(frozen=True)
class Odnosnik:
    litera: str
    indeks: int
    punkt: tuple
    koniec: tuple
    podpis: tuple
    rodzaj: str


def odnosnik(kreski, kontury, komorka, skala, litera):
    """Najpierw rzeczywisty zarys HLR, potem skrajna widoczna krawędź.
    Linie wychodzą na zewnątrz prostokąta obwiedni, a nie przecinają wnętrza.
    Przy braku miejsca pomijamy odnośnik, nie zmniejszamy pisma.
    """
    if not kreski or sum(map(len,kreski))>300000 or skala<=0:
        return None
    x,y,w,h=komorka
    punkty=[(u,v,i) for i,k in enumerate(kreski) for u,v in k]
    if not punkty: return None
    lewy=min(p[0] for p in punkty); prawy=max(p[0] for p in punkty)
    gora=min(p[1] for p in punkty); dol=max(p[1] for p in punkty)
    if min(prawy-lewy,dol-gora)<12*skala: return None
    # Pole litery 4,2 × 4,8 mm w skali A3. Odstęp od kreski i brzegów.
    szer=4.2*skala; wys=4.8*skala; brzeg=.8*skala; dyst=2.2*skala
    zarys=set(kontury); kandydaci=[]
    for znak,granica in ((-1,lewy),(1,prawy)):
        for u,v,i in punkty:
            if abs(u-granica)>1e-8: continue
            k=u+znak*dyst; tx=k+znak*(szer/2+.5*skala)
            if tx-szer/2<x+brzeg or tx+szer/2>x+w-brzeg: continue
            if v-wys/2<y+brzeg or v+wys/2>y+h-brzeg: continue
            # Linia biegnie wyłącznie poza skrajną współrzędną całego rzutu.
            # Jedynym wyjątkiem jest jej punkt zakotwienia.
            a=Odnosnik(litera,i,(u,v),(k,v),(tx,v+1.15*skala),
                        'zarys HLR' if i in zarys else 'krawędź widoczna')
            ocena=(i in zarys, min(v-gora,dol-v), znak==1, -i, -v)
            kandydaci.append((ocena,a))
    return max(kandydaci,key=lambda q:q[0])[1] if kandydaci else None


def zrodlo_figury(widok):
    """Tożsamość jawnego pojedynczego źródła, także przez BaseView.
    Dla przekrojów i szczegółów wymagamy spójnego łańcucha natywnych
    powiązań w tym samym dokumencie. Nie utożsamiamy konturów ani części
    złożenia. Niejednoznaczność oznacza odnośnik lokalny, nie zgadywanie.
    """
    pochodne=('TechDraw::DrawViewSection','TechDraw::DrawViewDetail')
    def klucz(o):
        doc=getattr(getattr(o,'Document',None),'Name',None)
        nazwa=getattr(o,'Name',None)
        return (str(doc),str(nazwa)) if doc and nazwa else None
    odwiedzone=set()
    def odczytaj(v,glebokosc=0):
        if v is None or glebokosc>8 or getattr(v,'XSource',()) or any(s in getattr(v,'State',()) for s in ('Touched','Invalid','Error')):
            return None
        zrodla=getattr(v,'Source',()) or ()
        if len(zrodla)>1: return None
        bezposrednie=klucz(zrodla[0]) if zrodla else None
        if zrodla and bezposrednie is None: return None
        if zrodla and any(s in getattr(zrodla[0],'State',()) for s in ('Touched','Invalid','Error')): return None
        if getattr(v,'TypeId','') not in pochodne:
            k=klucz(v)
            return bezposrednie if k is None or (bezposrednie and bezposrednie[0]==k[0]) else None
        k=klucz(v); baza=getattr(v,'BaseView',None); kb=klucz(baza)
        if k is None or kb is None or k[0]!=kb[0] or k in odwiedzone: return None
        odwiedzone.add(k)
        korzen=odczytaj(baza,glebokosc+1)
        if korzen is None or korzen[0]!=k[0] or (zrodla and bezposrednie!=korzen): return None
        return korzen
    try: return odczytaj(widok)
    except (RuntimeError,AttributeError,TypeError): return None


def litery_figur(widoki):
    """Wspólna litera wyłącznie dla potwierdzonego wspólnego obiektu źródłowego.
    Bez takiego dowodu litera identyfikuje konkretny odnośnik, nie część 3D.
    """
    tablica={}
    for i,w in enumerate(widoki):
        klucz=('zrodlo',w.zrodlo) if w.zrodlo is not None else ('figura',i)
        if klucz not in tablica: tablica[klucz]=chr(65+len(tablica))
        yield tablica[klucz],w.zrodlo is not None
