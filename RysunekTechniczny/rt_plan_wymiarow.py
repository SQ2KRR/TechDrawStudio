"""Plan rozmieszczenia napisów w mm arkusza. Bez FreeCAD i bez zmian modelu.

Prostokąty mają kolejność (xmin, xmax, ymin, ymax). Obszary napisów są
oszacowaniem, a nie rzeczywistymi obrysami glifów ani liniami pomocniczymi.
"""
from dataclasses import dataclass
from math import cos, sin, radians, hypot, isfinite


@dataclass(frozen=True)
class Wymiar:
    klucz: str
    rodzaj: str
    a: tuple
    b: tuple
    wartosc: float
    pismo: float = 3.5
    napis: str = ''
    prefiks: str = ''
    format_spec: str = ''  # opcjonalny natywny format nowego wymiaru, nie wartość zastępcza
    ramiona: tuple = ()  # Angle3Pt: (punkt, wierzchołek, punkt), mm papieru
    dowod_oznaczenia: object = None  # tylko aktualny plan, nie trwałe dane dokumentu
    dowody_rozstawu: tuple = ()  # pełny zestaw zweryfikowanych alternatywnych par
    zapis_bazy: str = ''  # migawka jawnej bazy położenia
    dowod_przekroju: str = ''  # lokalny dowód długości / głębokości, nie trwałe dane
    tekst_wzdluz: bool = False  # ISO Oriented: napis biegnie wzdłuż linii wymiarowej
    strona: str = ''  # 'lewo'/'prawo'/'gora'/'dol': najpierw ta strona (krótsze linie pomocnicze)


def prostokat(xy, szer, wys):
    x, y = xy
    return x-szer/2, x+szer/2, y-wys/2, y+wys/2


def przecina(a, b, luz=0.0):
    return (a[0] < b[1]+luz and a[1] > b[0]-luz
            and a[2] < b[3]+luz and a[3] > b[2]-luz)


def zawiera(a, b):
    return a[0] <= b[0] <= b[1] <= a[1] and a[2] <= b[2] <= b[3] <= a[3]


def obszar_napisu(w, xy):
    # Zapas na strzałki i tolerancje; napisy pionowe mogą być obrócone.
    napis = w.napis or f'{w.wartosc:.2f}'
    if not isfinite(w.pismo) or w.pismo<=0:
        raise ValueError('Nieprawidłowa wysokość pisma wymiaru.')
    # Wiersze tolerancji lub opisów zajmują także wysokość, nie tylko szerokość.
    wiersze=napis.splitlines() or ['']
    szer = max(3*w.pismo, (max(map(len,wiersze))+2)*.85*w.pismo)
    wys = (1.8+1.4*(len(wiersze)-1))*w.pismo
    if w.rodzaj == 'Distance' and getattr(w.dowod_oznaczenia,'rodzaj',None)=='rozstaw':
        # Nowe zwarte rozstawy: FreeCAD rysuje napis poziomo albo wzdłuż
        # linii wymiarowej (ISO oriented), bez ręcznego nadpisania kąta.
        # Obwiednia obu orientacji, zamiast kwadratu o boku długości tekstu.
        dx,dy=abs(w.b[0]-w.a[0]),abs(w.b[1]-w.a[1]); dl=hypot(dx,dy)
        if dl>1e-12:
            a,b=dx/dl,dy/dl
            szer,wys=max(szer,a*szer+b*wys),max(wys,b*szer+a*wys)
        else:
            szer=wys=max(szer,wys)
    elif w.rodzaj == 'DistanceY' and w.tekst_wzdluz:
        # ISO Oriented: napis pionowego wymiaru jest obrócony o 90°. Kwadrat o boku
        # długości tekstu zasłaniał sąsiednie pasy i odrzucał kolejne średnice wałka.
        szer, wys = wys, szer
    elif w.rodzaj in ('DistanceY','Distance'):
        # Nieznana orientacja tekstu: poprzedni konserwatywny szacunek.
        szer = wys = max(szer, wys)
    return prostokat(xy, szer, wys)


def napis_z_formatu(fmt, wartosc):
    """Przybliżony napis z FormatSpec (%.2w, Ø%.0f…), gdy FreeCAD nie udostępnia getText()."""
    import re
    def liczba(m):
        precyzja=int(m.group(2)) if m.group(2) else 2
        tekst=f'{wartosc:.{precyzja}f}'
        return tekst.rstrip('0').rstrip('.') if m.group(3) in 'wW' else tekst
    wynik,ile=re.subn(r'%([-+ #0]*\d*)(?:\.(\d+))?([wWfFgGeE])',liczba,fmt,count=1)
    return wynik if ile else f'{wartosc:g}'


def _strona(xy, obrys):
    xmin,xmax,ymin,ymax = obrys
    if xy[0] < xmin: return 'lewo'
    if xy[0] > xmax: return 'prawo'
    return 'gora' if xy[1] > ymax else 'dol'


def _po_stronach(strony, odleglosci, najpierw_pierwsza):
    """Bez preferencji: naprzemiennie obie strony na każdym poziomie (dotychczasowa kolejność).
    Z preferencją: wszystkie poziomy wskazanej strony, potem druga strona."""
    if najpierw_pierwsza:
        for punkt in strony:
            for d in odleglosci:
                yield punkt(d)
        return
    for d in odleglosci:
        for punkt in strony:
            yield punkt(d)


def kandydaci(w, obrys, odstep, poziomy=8, preferuj_poziom=True):
    xmin,xmax,ymin,ymax = obrys
    ax,ay = w.a; bx,by = w.b
    cx,cy = (ax+bx)/2,(ay+by)/2
    krok = max(5.0, 2.2*w.pismo)
    szer = obszar_napisu(w, (0,0))
    if w.rodzaj == 'DistanceX':
        poziomy_d = [max(odstep, szer[3]+2) + n*krok for n in range(poziomy)]
        strony = [lambda d: (cx, ymax+d), lambda d: (cx, ymin-d)]
        if w.strona == 'dol': strony.reverse()
        yield from _po_stronach(strony, poziomy_d, w.strona in ('gora', 'dol'))
    elif w.rodzaj == 'DistanceY':
        poziomy_d = [max(odstep, szer[1]+2) + n*krok for n in range(poziomy)]
        strony = [lambda d: (xmin-d, cy), lambda d: (xmax+d, cy)]
        if w.strona == 'prawo': strony.reverse()
        yield from _po_stronach(strony, poziomy_d, w.strona in ('lewo', 'prawo'))
    elif w.rodzaj == 'Distance':
        dl=hypot(bx-ax,by-ay)
        if dl<=1e-12: return
        ux,uy=-(by-ay)/dl,(bx-ax)/dl
        # Po obu stronach odcinka, poza obwiednią i z zapasem na obrót tekstu.
        for znak in (1,-1):
            dx,dy=znak*ux,znak*uy
            rzuty=[(px-cx)*dx+(py-cy)*dy for px in (xmin,xmax) for py in (ymin,ymax)]
            # Rzut osiowo wyrównanej obwiedni na normalną jest wystarczający;
            # promień jej okręgu opisanego niepotrzebnie odsuwa długi napis.
            zwarty=getattr(w.dowod_oznaczenia,'rodzaj',None)=='rozstaw'
            zapas=abs(dx)*szer[1]+abs(dy)*szer[3] if zwarty else hypot(szer[1],szer[3])
            baza=max(rzuty)+zapas+max(odstep,2)
            for n in range(poziomy):
                x,y=cx+dx*(baza+n*krok),cy+dy*(baza+n*krok)
                yield x,y
                if zwarty:
                    # Przesunięcie wzdłuż linii nie zmienia odległości osi.
                    # Każda pozycja nadal podlega pełnej kontroli obwiedni.
                    for t in (-krok,krok,-2*krok,2*krok):
                        yield x+uy*t,y-ux*t
    elif w.rodzaj == 'Angle3Pt':
        # Tylko sektor wewnętrzny: położenie po przeciwnej stronie mogłoby
        # zmienić sposób prezentacji kąta w natywnym rendererze.
        dl=hypot(bx-ax,by-ay)
        if dl<=1e-12: return
        dx,dy=(bx-ax)/dl,(by-ay)/dl
        rzuty=[(px-ax)*dx+(py-ay)*dy for px in (xmin,xmax) for py in (ymin,ymax)]
        baza=max(dl,max(rzuty)+hypot(szer[1],szer[3])+odstep)
        for n in range(poziomy): yield ax+dx*(baza+n*krok),ay+dy*(baza+n*krok)
    elif w.rodzaj in ('Diameter','Radius'):
        r = hypot(bx-ax, by-ay)
        # Dla średnic pozioma oś jest pierwszą propozycją, nie nakazem.
        # Promienie pozostają ukośne, aby nie sugerować średnicy.
        katy = (0,180,45,135,315,225,90,270) if w.rodzaj == 'Diameter' and preferuj_poziom else (45,135,315,225,0,180,90,270)
        osie = {0:(1.,0.), 180:(-1.,0.), 90:(0.,1.), 270:(0.,-1.)}
        kierunki = []
        for i, k in enumerate(katy):
            dx,dy = osie.get(k, (cos(radians(k)),sin(radians(k))))
            # Zaczynamy poza obwiednią detalu: nie zakrywamy wnętrza.
            odleglosci = [r]
            if dx > 1e-8: odleglosci.append((xmax-ax+szer[1])/dx)
            if dx < -1e-8: odleglosci.append((xmin-ax-szer[1])/dx)
            if dy > 1e-8: odleglosci.append((ymax-ay+szer[3])/dy)
            if dy < -1e-8: odleglosci.append((ymin-ay-szer[3])/dy)
            # Wystarczy opuścić obrys jednym kierunkiem, nie obydwoma.
            baza = max(r, min(odleglosci[1:], default=r))
            kierunki.append((baza, i, dx, dy))
        # Otwór w rogu opisujemy od strony bliskiego brzegu, a nie ukośną linią przez
        # cały rzut: kierunki wyraźnie dłuższe od najkrótszego idą na koniec. Wśród
        # porównywalnych zostaje dotychczasowa kolejność (najpierw poziom).
        m = min(k[0] for k in kierunki)
        bliskie = [k for k in kierunki if k[0] <= m + max(10., .5*m)]
        dalekie = sorted(k for k in kierunki if k[0] > m + max(10., .5*m))
        kierunki = sorted(bliskie, key=lambda k: k[1]) + dalekie
        for n in range(poziomy):
            for baza, _, dx, dy in kierunki:
                d = baza+max(2.0, odstep/2)+n*krok
                yield ax+dx*d, ay+dy*d


def linie_planistyczne(w, xy):
    """Konserwatywny korytarz średnicy, wyłącznie do wyboru położenia.

    Nie jest rzeczywistą ścieżką renderera (styl, łuk i groty mogą ją zmienić).
    Nie używać jako dowodu audytu. Rezerwujemy całą oś Ø, aby nie nakładać
    współśrodkowych średnic i nie prowadzić ich przez cudzy napis.
    """
    from rt_kolizje_linii import przebieg, Linia
    if w.rodzaj != 'Diameter':
        return przebieg(w, xy)
    ax,ay=w.a; bx,by=w.b; x,y=xy
    if not all(isfinite(q) for q in (ax,ay,bx,by,x,y)):
        raise ValueError('Nieprawidłowa geometria średnicy.')
    r=hypot(bx-ax,by-ay); d=hypot(x-ax,y-ay)
    if r<=1e-8 or d<=1e-8:
        return ()
    ux,uy=(x-ax)/d,(y-ay)/d
    box=obszar_napisu(w, (0,0))
    polowy=[h/abs(u) for h,u in ((box[1],ux),(box[3],uy)) if abs(u)>1e-8]
    koniec=max(r,d-min(polowy))
    return (Linia((ax-r*ux,ay-r*uy),(ax+koniec*ux,ay+koniec*uy),'wymiarowa'),)


def rozplanuj(wymiary, obrys, przeszkody=(), granice=None, odstep=8.0, linie_istniejace=(), twarde=()):
    """Krótsze odcinki bliżej obrysu, brak miejsca = brak propozycji.

    Każde istniejące położenie traktujemy jako przeszkodę; nic nie przesuwamy
    bez decyzji wywołującego. Granice opcjonalne, w układzie lokalnym widoku.
    twarde — prostokąty (tabliczka), których nie może przeciąć żadna linia wymiaru.
    """
    if not isfinite(odstep) or odstep <= 0:
        raise ValueError('Odstęp musi być dodatni.')
    from rt_kolizje_linii import ocena, przecina_prostokat
    przeszkody=tuple(przeszkody); linie_istniejace=tuple(linie_istniejace)
    uporzadkowane=sorted(wymiary, key=lambda x: (x.rodzaj in ('Diameter','Radius'), x.wartosc, x.klucz))

    def przebieg_planu(optymalizuj, preferuj_poziom=True, kolejnosc=None):
        zajete=list(przeszkody); linie=list(linie_istniejace)
        wynik, pominiete = {}, []
        suma=[0,0,0]; zmieniono=False
        for w in (uporzadkowane if kolejnosc is None else kolejnosc):
            najlepszy=None; pierwszy=None
            for xy in kandydaci(w, obrys, odstep, preferuj_poziom=preferuj_poziom):
                r=obszar_napisu(w,xy)
                if granice is not None and not zawiera(granice,r): continue
                if przecina(r,obrys,1.5) or any(przecina(r,z,1.5) for z in zajete): continue
                nowe=linie_planistyczne(w,xy)
                # Linia wymiarowa przez tabliczkę czyni rysunek nieczytelnym — odrzucamy.
                if any(przecina_prostokat(l,z) for l in nowe for z in twarde): continue
                # Obrys własnego modelu nie jest przeszkodą dla linii pomocniczej.
                a,b,c=ocena(nowe,zajete,linie)
                a+=sum(przecina_prostokat(l,r) for l in linie)
                # Strona preferowana wygrywa z drugą mimo przecięcia z gabarytem
                # (linia wymiarowa i wspólna linia pomocnicza): wywołujący cofa
                # gabaryt o pas i stawia nowy wymiar bliżej rzutu.
                if w.strona and _strona(xy,obrys)!=w.strona: a+=2
                oc=(a,b,c)
                if pierwszy is None: pierwszy=xy
                if najlepszy is None or oc<najlepszy[0]: najlepszy=(oc,xy,r,nowe)
                if not optymalizuj or oc==(0,0,0): break
            if najlepszy is None: pominiete.append(w.klucz)
            else:
                oc,xy,r,nowe=najlepszy
                zmieniono |= xy!=pierwszy
                wynik[w.klucz]=xy; zajete.append(r); linie.extend(nowe)
                suma=[a+b for a,b in zip(suma,oc)]
        return wynik,pominiete,tuple(suma),zmieniono

    nowy=przebieg_planu(True)
    # Zachowujemy liczbę rozmieszczonych wymiarów co najmniej taką jak w
    # dotychczasowym algorytmie. Przy remisie wybieramy mniejszą liczbę kolizji.
    if nowy[3]:
        stary=przebieg_planu(False)
        if (len(stary[1]),stary[2]) < (len(nowy[1]),nowy[2]): nowy=stary
    # Nie poświęcamy kompletności na rzecz poziomej kreski. W ciasnym
    # arkuszu zachowujemy także wariant dotychczasowej kolejności kierunków.
    if nowy[1] and any(w.rodzaj=='Diameter' for w in uporzadkowane):
        for opt in (True,False):
            alternatywa=przebieg_planu(opt,False)
            if (len(alternatywa[1]),alternatywa[2]) < (len(nowy[1]),nowy[2]):
                nowy=alternatywa
    # Jeśli pierwszy plan zgubił napisy, sprawdź dwa ograniczone warianty
    # kolejności. Nie obniżaj wymagań kolizji i nie zmieniaj referencji.
    if nowy[1] and 2 <= len(uporzadkowane) <= 24:
        def mozliwosci(w):
            liczba=0
            for xy in kandydaci(w,obrys,odstep):
                r=obszar_napisu(w,xy)
                if granice is not None and not zawiera(granice,r): continue
                if przecina(r,obrys,1.5) or any(przecina(r,z,1.5) for z in przeszkody): continue
                if any(przecina_prostokat(l,z) for l in linie_planistyczne(w,xy) for z in twarde): continue
                liczba+=1
            return liczba
        warianty=(sorted(uporzadkowane,key=lambda w:(w.rodzaj not in ('Diameter','Radius'),w.wartosc,w.klucz)),
                  sorted(uporzadkowane,key=lambda w:(-w.wartosc,w.klucz)),
                  sorted(uporzadkowane,key=lambda w:(mozliwosci(w),w.wartosc,w.klucz)))
        for kolejnosc in warianty:
            if kolejnosc==uporzadkowane: continue
            alternatywa=przebieg_planu(True,kolejnosc=kolejnosc)
            if (len(alternatywa[1]),alternatywa[2]) < (len(nowy[1]),nowy[2]): nowy=alternatywa
            if not nowy[1]: break
    return nowy[0],nowy[1]


def kolizje(napisy, przeszkody=(), granice=None):
    """Zwraca pary potencjalnych kolizji napisów, bez zmieniania rysunku."""
    wynik = []
    for i, (n, r) in enumerate(napisy):
        for m, s in list(napisy)[i+1:] + list(przeszkody):
            if przecina(r, s): wynik.append((n,m))
        if granice is not None and not zawiera(granice,r):
            wynik.append((n,'poza obszarem arkusza'))
    return wynik


def jednoznaczny_punkt(punkty, xy, tolerancja=1e-4):
    """Nie tworzymy kosmetycznych punktów, które nie śledzą zmian modelu."""
    trafienia = [n for n,p in punkty if hypot(p[0]-xy[0],p[1]-xy[1]) <= tolerancja]
    return trafienia[0] if len(trafienia)==1 else None


def stopnie_profilu(odcinki, os=0, tolerancja=1e-4):
    """Pary prostych tworzących symetryczne stopnie profilu obrotowego.

    odcinki: (nazwa, punkt A, punkt B) w mm modelu. Oś musi potwierdzić
    użytkownik; symetria sama w sobie nie dowodzi obrotowości części.
    Oś przechodzi w połowie zakresu poprzecznego. Pomijamy niepełne pary.
    """
    if os not in (0,1): raise ValueError('Oś musi być pozioma albo pionowa.')
    if not odcinki: return []
    pop=1-os
    srodek=(min(p[pop] for _,a,b in odcinki for p in (a,b))+
            max(p[pop] for _,a,b in odcinki for p in (a,b)))/2
    proste=[]
    for n,a,b in odcinki:
        if abs(a[pop]-b[pop])>tolerancja or abs(a[os]-b[os])<=tolerancja: continue
        lo,hi=sorted((a[os],b[os])); rr=(a[pop]+b[pop])/2-srodek
        if abs(rr)>tolerancja: proste.append((n,lo,hi,rr))
    wynik=[]
    for n,lo,hi,r in proste:
        if r<=0: continue
        pary=[q for q in proste if abs(q[1]-lo)<=tolerancja and abs(q[2]-hi)<=tolerancja and abs(q[3]+r)<=tolerancja]
        if len(pary)!=1: continue
        # Gdy kilka par nakłada się, tylko najbardziej zewnętrzna może być obrysem.
        if any(q[3]>r+tolerancja and q[1]<hi-tolerancja and q[2]>lo+tolerancja for q in proste): continue
        def xy(wzdluz,wpoprzek): return (wzdluz,wpoprzek) if os==0 else (wpoprzek,wzdluz)
        wynik.append(dict(krawedz=n, druga=pary[0][0], od=lo, do=hi,
                          dlugosc=hi-lo, srednica=2*r,
                          a=xy(lo,srodek-r), b=xy(lo,srodek+r)))
    return sorted(wynik,key=lambda q:(q['od'],q['do'],q['srednica']))
