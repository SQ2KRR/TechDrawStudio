"""Wymiarowanie cech, rozmieszczanie i kontrola rysunku wykonawczego.

Wszystkie nowe wymiary są natywne. Propozycje zatwierdza użytkownik; położenia
ręczne pozostają niezmienione. Nie tworzymy tolerancji na podstawie geometrii.
"""
from rt_zgodnosc import arkusz_widoku
from rt_zgodnosc import krawedzie_rzutu
import math
import os
import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q = QtGui
from rt_bryla import ten_sam
from rt_wymiary import (luki_widoku, wspolokregowe, wycinek_krawedzi, parametry_pisma,
    obwiednia_z_geometrii, tekst_wartosci, postaw, nieprzesuniety, komunikat, ciecia_na_widoku)
from rt_wskaznik import (widoki_strony, widok_grafiki, rez, istniejacy_wymiar, rodzaj_wymiaru)
from rt_plan_wymiarow import Wymiar, rozplanuj, obszar_napisu, kolizje, jednoznaczny_punkt, stopnie_profilu, napis_z_formatu

KATALOG = os.path.dirname(__file__)


def wybor_widoku():
    zaz = Gui.Selection.getSelectionEx()
    if len(zaz)!=1 or not zaz[0].Object.isDerivedFrom('TechDraw::DrawViewPart'):
        raise ValueError('Zaznacz jeden rzut lub przekrój TechDraw, ewentualnie jego krawędzie/punkty.')
    return zaz[0].Object, list(zaz[0].SubElementNames)


def wymiary_widoku(v):
    from rt_tozsamosc import unikalne
    return list(unikalne(o for o in v.InList if o.isDerivedFrom('TechDraw::DrawViewDimension')
            and any(ten_sam(ob,v) for ob,_ in (o.References2D or []))))


def widoczne_luki(v):
    """Powiązanie indeksów z rzeczywiście widocznymi łukami HLR."""
    from rt_widocznosc_lukow import indeksy_widoczne
    s = float(v.getScale())
    if not math.isfinite(s) or s <= 0:
        return []
    def opisy(krawedzie):
        wynik = []
        for e in krawedzie:
            if isinstance(e.Curve, Part.Circle):
                c = e.Curve.Center
                p, r = wycinek_krawedzi(e, (c.x, c.y))
                wynik.append(dict(srodek=(c.x/s, c.y/s), promien=e.Curve.Radius/s,
                                  poczatek=p, rozpietosc=r))
        return wynik
    widoczne = opisy(krawedzie_rzutu(v.getVisibleEdges))
    ukryte = opisy(krawedzie_rzutu(v.getHiddenEdges)) if hasattr(v, 'getHiddenEdges') else None
    natywne = luki_widoku(v)
    # Porządek potwierdzony w źródłach tej wersji FreeCAD.
    kolejnosc = tuple(App.Version()[:3]) == ('1', '1', '3')
    geometria = []
    for luk in natywne:
        if not hasattr(v, 'getCosmeticEdgeBySelection'):
            kolejnosc = False
            continue  # bez API nie potwierdzamy pochodzenia krawędzi
        try:
            kosmetyczna = v.getCosmeticEdgeBySelection(f'Edge{luk["indeks"]}')
        except ValueError:
            kosmetyczna = None  # odpowiedź dla zwykłej krawędzi
        except (RuntimeError, TypeError, AttributeError):
            kolejnosc = False
            continue
        if kosmetyczna is not None:
            kolejnosc = False
            continue
        geometria.append(luk)
    indeksy = set(indeksy_widoczne(geometria, widoczne, ukryte, kolejnosc=kolejnosc))
    luki = [luk.copy() for luk in geometria if luk['indeks'] in indeksy]
    # Sumujemy tylko widoczne łuki, aby niewidoczna geometria nie zmieniła R na Ø.
    from rt_geometria import suma_wycinkow
    for luk in luki:
        luk['rozpietosc_okregu'] = suma_wycinkow([(x['poczatek'],x['rozpietosc']) for x in luki if wspolokregowe(x,luk)])
    return luki


def okregi(v, pod=()):
    luki = widoczne_luki(v)
    wynik = []
    krawedzie = {n for n in pod if n.startswith('Edge')}
    for luk in sorted(luki, key=lambda x:(-x['rozpietosc'],x['indeks'])):
        if krawedzie and f'Edge{luk["indeks"]}' not in krawedzie:
            continue
        if not any(wspolokregowe(luk,x) for x in wynik): wynik.append(luk)
    return wynik, luki


def punkty_widoku(v):
    """Indeksy rzeczywistych wierzchołków, sprawdzone przez API wyboru."""
    wynik = []
    if not hasattr(v,'getCosmeticVertexBySelection'):
        return wynik  # brak możliwości odróżnienia punktów kosmetycznych
    for i in range(10000):
        try:
            p = v.getVertexByIndex(i).Point
        except Exception:
            break
        nazwa = f'Vertex{i}'
        try:
            q = v.getVertexBySelection(nazwa).Point
            if math.hypot(p.x-q.x,p.y-q.y)>1e-5: continue
            if v.getCosmeticVertexBySelection(nazwa) is not None:
                continue
        except Exception:
            continue
        wynik.append((nazwa,(p.x,p.y)))
    return wynik


def proste_widoczne(v):
    """Powiązanie prostych HLR bez ukrytych i kosmetycznych krawędzi."""
    return _proste_rzutu(v, ukryte_docelowe=False)


def proste_ukryte(v):
    """Jednoznaczne natywne krawędzie ukryte, bez pokrywających się widocznych."""
    if not getattr(v, 'HardHidden', False):
        return []
    return _proste_rzutu(v, ukryte_docelowe=True)


def _proste_rzutu(v, *, ukryte_docelowe):
    from rt_widocznosc_krawedzi import indeksy_widoczne, zgodny_odcinek, odfiltruj_kosmetyke
    s = float(v.getScale())
    if not math.isfinite(s) or s <= 0 or not hasattr(v,'getHiddenEdges'):
        return []
    def opis(e, skala):
        if not isinstance(e.Curve,(Part.Line,Part.LineSegment)) or len(e.Vertexes)!=2:
            return None
        return dict(konce=tuple(sorted((p.Point.x/skala,p.Point.y/skala) for p in e.Vertexes)))
    def lista(krawedzie):
        return [p for e in krawedzie if (p:=opis(e,s)) is not None]
    widoczne, ukryte = lista(krawedzie_rzutu(v.getVisibleEdges)), lista(krawedzie_rzutu(v.getHiddenEdges))
    kolejnosc = tuple(App.Version()[:3]) == ('1','1','3')
    natywne, kosmetyczne = [], []
    for i in range(10000):
        try: e = v.getEdgeByIndex(i)
        except Exception: break
        p = opis(e,1)
        if p is None: continue
        ref = f'Edge{i}'
        try:
            for metoda in ('getCosmeticEdgeBySelection','getCenterLineBySelection'):
                try: dodatkowa = getattr(v,metoda)(ref)
                except ValueError: dodatkowa = None
                if dodatkowa is not None:
                    if metoda == 'getCosmeticEdgeBySelection' and zgodny_odcinek(p,opis(v.getEdgeBySelection(ref),1)):
                        kosmetyczne.append(dict(p,indeks=i))
                        break
                    kolejnosc = False
                    break
            else:
                if zgodny_odcinek(p,opis(v.getEdgeBySelection(ref),1)):
                    natywne.append(dict(p,indeks=i))
                    continue
        except (RuntimeError,TypeError,AttributeError,IndexError,ValueError):
            pass
        if not kosmetyczne or kosmetyczne[-1]['indeks'] != i:
            kolejnosc = False
    else:
        return []  # nie potwierdzono pełnej listy
    if kolejnosc and kosmetyczne:
        oczyszczone = odfiltruj_kosmetyke(natywne,widoczne,kosmetyczne,zgodny_odcinek)
        if oczyszczone is None:
            kolejnosc = False
        else:
            widoczne = oczyszczone
    if ukryte_docelowe:
        # Nakładające się krawędzie nie dają pewnego punktu zaczepienia wymiaru.
        widoczne, ukryte = ukryte, widoczne
        kolejnosc = False
    indeksy = set(indeksy_widoczne(natywne,widoczne,ukryte,zgodny_odcinek,kolejnosc=kolejnosc))
    return [(f'Edge{p["indeks"]}',*p['konce']) for p in natywne if p['indeks'] in indeksy]


def propozycje_stopni(v, os, istniejace):
    s=v.getScale(); f=parametry_pisma()[0]; wynik=[]; uwagi=[]
    odcinki=proste_widoczne(v); mapa={n:(a,b) for n,a,b in odcinki}
    stopnie=stopnie_profilu(odcinki,os); punkty=punkty_widoku(v)
    wzdluz=('DistanceX','DistanceY')[os]; wpoprzek=('DistanceY','DistanceX')[os]
    if not stopnie: return [],['Nie znaleziono jednoznacznych symetrycznych stopni.']
    for q in stopnie:
        n=q['krawedz']; refs=(n,); a,b=mapa[n]; wartosc=q['dlugosc']; klucz=wzdluz+n
        if not istnieje(v,wzdluz,refs) and klucz not in istniejace:
            wynik.append((Wymiar(klucz,wzdluz,tuple(x*s for x in a),tuple(x*s for x in b),wartosc,f),refs,'Długość stopnia: '+tekst_wartosci(wartosc)))
        p1=jednoznaczny_punkt(punkty,q['a']); p2=jednoznaczny_punkt(punkty,q['b'])
        if not p1 or not p2:
            uwagi.append('Stopień Ø'+tekst_wartosci(q['srednica'])+': nie znaleziono jednoznacznych końców średnicy.'); continue
        refs=tuple(sorted((p1,p2))); klucz=wpoprzek+':'+':'.join(refs)
        if istnieje(v,wpoprzek,refs) or klucz in istniejace: continue
        wartosc=q['srednica']; napis='Ø'+tekst_wartosci(wartosc)
        wynik.append((Wymiar(klucz,wpoprzek,tuple(x*s for x in q['a']),tuple(x*s for x in q['b']),wartosc,f,napis,'Ø'),refs,'Średnica stopnia: '+napis))
    uwagi.append('Rozpoznano '+str(len(stopnie))+' symetrycznych odcinków profilu. Zatwierdź wyłącznie rzeczywiste stopnie obrotowe; fazy, gwinty i głębokości rowków wymagają kontroli.')
    return wynik,uwagi


def refs_wymiaru(o,v):
    return tuple(sorted(n for ob,pod in o.References2D if ten_sam(ob,v) for n in pod if n))


def istnieje(v, rodzaj, refs):
    return any(str(o.Type)==rodzaj and refs_wymiaru(o,v)==tuple(sorted(refs)) for o in wymiary_widoku(v))


def propozycje(v, pod=(), od_bazy=False, rozstaw=False, odcinki=False, profil=None):
    """(propozycje, ostrzeżenia); wartość jest kontrolą, nie nadpisaniem TechDraw."""
    from rt_bezpieczny_wymiar import sprawdz_widok
    sprawdz_widok(v)
    if obwiednia_z_geometrii(v) is None:
        raise ValueError('Widok nie ma gotowej geometrii. Poczekaj na przeliczenie TechDraw.')
    s = v.getScale(); f = parametry_pisma()[0]
    wynik, uwagi = [], []
    kola,luki = okregi(v,pod)
    for o in kola:
        if istniejacy_wymiar(v,o,luki): continue
        r = o['promien']; x,y = o['srodek']; rodzaj=rodzaj_wymiaru(o)
        ref=f'Edge{o["indeks"]}'; wartosc=r*(2 if rodzaj=='Diameter' else 1)
        napis=('Ø' if rodzaj=='Diameter' else 'R')+tekst_wartosci(wartosc)
        wynik.append((Wymiar(rodzaj+ref,rodzaj,(x*s,y*s),((x+r)*s,y*s),wartosc,f,napis),(ref,),napis))
    # Wymiary od bazy i rozstaw wyłącznie z natywnych wierzchołków, nie krawędzi okręgów.
    if od_bazy or rozstaw:
        punkty = punkty_widoku(v); mapa=dict(punkty)
        pelne = [o for o in kola if o['rozpietosc_okregu']>=359.9]
        centra = []
        for o in pelne:
            n = jednoznaczny_punkt(punkty,o['srodek'])
            if n is None:
                uwagi.append(f'Ø{tekst_wartosci(2*o["promien"])}: brak jednoznacznego natywnego środka; pominięto położenie.')
            elif n not in centra: centra.append(n)
        pary=[]
        if od_bazy:
            bazy=[n for n in pod if n.startswith('Vertex') and n in mapa]
            if len(bazy)!=1: uwagi.append('Wymiary od bazy wymagają jednego zaznaczonego rzeczywistego punktu.')
            else: pary.extend((bazy[0],n,'Od bazy') for n in centra if n!=bazy[0])
        if rozstaw:
            if len([n for n in pod if n.startswith('Edge')])==2 and len(centra)==2: pary.append((*centra,'Rozstaw osi'))
            else: uwagi.append('Rozstaw osi: zaznacz dokładnie dwa pełne okręgi o różnych środkach.')
        for a,b,opis in pary:
            for k,rodzaj in enumerate(('DistanceX','DistanceY')):
                wartosc=abs(mapa[a][k]-mapa[b][k]); refs=tuple(sorted((a,b)))
                if wartosc<1e-5 or istnieje(v,rodzaj,refs): continue
                klucz=rodzaj+':'+':'.join(refs)
                if any(w.klucz==klucz for w,_,_ in wynik): continue
                napis=f'{opis} {"X" if k==0 else "Y"}: {tekst_wartosci(wartosc)}'
                wynik.append((Wymiar(klucz,rodzaj,tuple(x*s for x in mapa[a]),tuple(x*s for x in mapa[b]),wartosc,f),refs,napis))
    if odcinki:
        # Tylko jawnie wskazane proste; nie zgadujemy, że każdy stopień jest średnicą wału.
        for n in pod:
            if not n.startswith('Edge'): continue
            e=v.getEdgeBySelection(n)
            if not isinstance(e.Curve,(Part.Line,Part.LineSegment)) or len(e.Vertexes)!=2: continue
            a,b=[p.Point for p in e.Vertexes]; dx,dy=abs(a.x-b.x),abs(a.y-b.y)
            if max(dx,dy)<1e-5 or min(dx,dy)>1e-5: continue
            rodzaj='DistanceX' if dx>dy else 'DistanceY'; wartosc=max(dx,dy)
            if istnieje(v,rodzaj,(n,)): continue
            napis=f'Odcinek {n}: {tekst_wartosci(wartosc)}'
            wynik.append((Wymiar(rodzaj+n,rodzaj,(a.x*s,a.y*s),(b.x*s,b.y*s),wartosc,f),(n,),napis))
    if profil is not None:
        nowe,komentarz=propozycje_stopni(v,profil,{w.klucz for w,_,_ in wynik})
        wynik.extend(nowe); uwagi.extend(komentarz)
    return wynik, uwagi


def tekst_wzdluz_linii(o=None):
    """ISO Oriented (domyślny styl TechDraw): napis biegnie wzdłuż linii wymiarowej."""
    try:
        styl=getattr(getattr(o,'ViewObject',None),'StandardAndStyle',None)
        if styl is not None: return str(styl)=='ISO Oriented'
    except Exception:
        pass
    return App.ParamGet('User parameter:BaseApp/Preferences/Mod/TechDraw/Dimensions').GetInt('StandardAndStyle',0)==0


def opis_istniejacego(o):
    f=float(getattr(o.ViewObject,'Fontsize',parametry_pisma()[0]))
    try: wartosc=abs(float(o.getRawValue()))
    except Exception: wartosc=0.0
    try:
        tekst=o.getText()
        if not isinstance(tekst,str) or not tekst: raise ValueError('Brak napisu.')
    except Exception:
        # Bez getText() (FreeCAD 1.1/26.3) formatujemy wartość wg FormatSpec; dawny
        # zapis „%.2w 24.000000” zawyżał napis do 42 mm i blokował cały pas wymiarów.
        tekst=napis_z_formatu(str(getattr(o,'FormatSpec','') or '%.2w'),wartosc)
    if getattr(o,'OverTolerance',0) or getattr(o,'UnderTolerance',0): tekst+=' ±000.00'
    return Wymiar(o.Name,str(o.Type),(0,0),(0,0),wartosc,max(f,1.0),tekst,tekst_wzdluz=tekst_wzdluz_linii(o))


def geometria_strony(v, rygorystycznie=False, linie_sasiadow=None):
    """Ograniczenia z otwartej sceny: rzeczywiste położenia rzutów, ramka i tabliczka.

    Dla nieznanych szablonów nie zakładamy wymiarów ramki. Bez sceny nie planujemy.
    """
    page=arkusz_widoku(v); gv=widok_grafiki(page)
    if gv is None: raise ValueError('Otwórz arkusz TechDraw przed automatycznym rozmieszczaniem.')
    elementy={i.data(1):i for i in gv.scene().items() if i.data(0)=='QGIV'}
    el=elementy.get(v.Name); r=rez()
    if el is None or r<=0: raise ValueError('Nie znaleziono gotowego rzutu na arkuszu.')
    # Prostokąty innych rzutów i napisów w układzie lokalnym bieżącego rzutu.
    def przenies(inny, box):
        p=[el.mapFromScene(inny.mapToScene(QtCore.QPointF(x*r,-y*r)))
           for x in box[:2] for y in box[2:]]
        return min(q.x() for q in p)/r,max(q.x() for q in p)/r,-max(q.y() for q in p)/r,-min(q.y() for q in p)/r
    przeszkody=[]
    for inny in widoki_strony(page):
        i=elementy.get(inny.Name)
        if i is None:
            if rygorystycznie: raise ValueError(f"Brak elementu sceny: {inny.Label}.")
            continue
        if not ten_sam(v,inny):
            b=obwiednia_z_geometrii(inny)
            gotowa_geometria = b is not None
            if b is None and rygorystycznie:
                # Chroń obszar pustego rzutu. Obwiednia służy wyłącznie
                # do rezerwowania miejsca, nigdy jako referencja pomiarowa.
                from rt_bryla import przewidywanie_widoku
                przewidywana = przewidywanie_widoku(inny)
                if przewidywana is None:
                    raise ValueError(f"Nieprzeliczony widok: {inny.Label}.")
                b = przewidywana[0]
            if b is not None:
                przeszkody.append((inny.Label,przenies(i,b)))
            for o in wymiary_widoku(inny):
                przeszkody.append((o.Label,przenies(i,obszar_napisu(opis_istniejacego(o),(float(o.X),float(o.Y))))))
            if linie_sasiadow is not None and gotowa_geometria:
                from rt_kolizje_linii import Linia
                def punkt_lokalny(p):
                    q=el.mapFromScene(i.mapToScene(QtCore.QPointF(p[0]*r,-p[1]*r)))
                    wynik=(q.x()/r,-q.y()/r)
                    if not all(math.isfinite(x) for x in wynik): raise ValueError('Niepotwierdzona transformacja linii.')
                    return wynik
                # Szacowane linie sąsiednich rzutów wpływają na dobór położenia,
                # ale nie są twardą przeszkodą: zachowujemy liczbę wymiarów.
                ll,_,_=odczytaj_linie(inny, planistycznie=True)
                linie_sasiadow.extend(Linia(punkt_lokalny(l.a),punkt_lokalny(l.b),l.rodzaj) for l in ll)
    # Szablony dodatku: wymiary i marginesy wynikają z tego samego generatora SVG.
    from rt_uklad import FORMATY,STYLE,rozmiar_tabliczki
    nazwa=os.path.splitext(os.path.basename(page.Template.Template))[0].split('_')
    granice=None
    if len(nazwa) in (3,4) and nazwa[0] in FORMATY and nazwa[1] in STYLE and nazwa[2] in ('L','P'):
        w,h=FORMATY[nazwa[0]]
        if nazwa[2]=='P': w,h=h,w
        l,p,t,b=STYLE[nazwa[1]]
        # QGSPage dopasowuje prostokąt sceny do szablonu. Weryfikujemy rozmiar,
        # zamiast zakładać początek układu współrzędnych sceny.
        from rt_wskaznik import prostokat_arkusza
        try: sr=prostokat_arkusza(page,gv)
        except ValueError: sr=None
        if sr is not None:
            def lokalny(box):
                pp=[el.mapFromScene(QtCore.QPointF(sr.left()+x*r,sr.top()+y*r))
                    for x in box[:2] for y in box[2:]]
                return min(q.x() for q in pp)/r,max(q.x() for q in pp)/r,-max(q.y() for q in pp)/r,-min(q.y() for q in pp)/r
            granice=lokalny((l+2,w-p-2,t+2,h-b-2))
            tw,th=rozmiar_tabliczki(nazwa[1])
            przeszkody.append(('Tabliczka rysunkowa',lokalny((w-p-tw,w-p,h-b-th,h-b))))
            from rt_gwint_operacji_cad import obwiednia_notatki
            for o in page.Views:
                if o.TypeId=='TechDraw::DrawViewAnnotation' and getattr(o,'RTGwintDane',''):
                    a,b0,c,d=obwiednia_notatki(o)
                    przeszkody.append(('Opis gwintu',lokalny((a,b0,h-d,h-c))))
    return przeszkody,granice


def geometria_wymiaru(v,o):
    """Odczyt liniowych referencji w mm papieru; niepewne pozostają nieobsługiwane."""
    from dataclasses import replace
    w=opis_istniejacego(o)
    if w.rodzaj=='Angle3Pt':
        # Nie sortujemy referencji: środkowy punkt jest wierzchołkiem kąta.
        from rt_katy_cad import odczyt
        from rt_katy import z_punktow,dwusieczna
        from rt_tekst_natywny_cad import zwykly
        if (o.Arbitrary or getattr(o,'ShowSupplementary',False) or o.Inverted or str(o.MeasureType)!='Projected'
                or any(k in o.State for k in ('Touched','Invalid','Error')) or any(not ten_sam(ob,v) for ob,_ in o.References2D)):
            return None
        refs=tuple(r for ob,rr in o.References2D for r in rr)
        punkty,odc=odczyt(v); k=z_punktow(refs,punkty,odc)
        if not math.isfinite(w.wartosc) or abs(k.wartosc-w.wartosc)>1e-6 or not zwykly(o,'Angle3Pt',k.wartosc): return None
        skala=float(v.getScale()); a,b=dwusieczna(k.punkty)
        return replace(w,a=tuple(x*skala for x in a),b=tuple(x*skala for x in b),
                       ramiona=tuple(tuple(x*skala for x in p) for p in k.punkty))
    if w.rodzaj not in ('DistanceX','DistanceY','Distance'): return None
    if getattr(o,'Arbitrary',False) or str(o.MeasureType)!='Projected' or any(k in o.State for k in ('Touched','Invalid','Error')): return None
    s=float(v.getScale())
    if not math.isfinite(s) or s<=0: return None
    if getattr(o,'RTGabaryt',''):
        obw=obwiednia_z_geometrii(v)
        if obw is None: return None
        a,b=(obw[0],obw[2]),(obw[1],obw[3])
    else:
        if any(not ten_sam(ob,v) for ob,_ in o.References2D): return None
        refs=refs_wymiaru(o,v)
        if len(refs)==2 and all(n.startswith('Vertex') for n in refs):
            pp=[v.getVertexBySelection(n).Point for n in refs]
        elif len(refs)==1 and refs[0].startswith('Edge'):
            e=v.getEdgeBySelection(refs[0])
            if not isinstance(e.Curve,(Part.Line,Part.LineSegment)): return None
            pp=[p.Point for p in e.Vertexes]
        else: return None
        if len(pp)!=2: return None
        a,b=[(p.x*s,p.y*s) for p in pp]
    wartosc=(abs(a[0]-b[0]) if w.rodzaj=='DistanceX' else abs(a[1]-b[1]) if w.rodzaj=='DistanceY' else math.dist(a,b))/s
    if not math.isclose(wartosc,w.wartosc,abs_tol=1e-4,rel_tol=1e-6): return None
    return replace(w,a=a,b=b)


def _geometria_srednicy(v,o):
    """Oś istniejącej średnicy tylko po sprawdzeniu natywnej referencji i wartości."""
    from dataclasses import replace
    if (str(o.Type)!='Diameter' or getattr(o,'Arbitrary',False) or str(o.MeasureType)!='Projected'
            or any(k in o.State for k in ('Touched','Invalid','Error'))
            or any(not ten_sam(ob,v) for ob,_ in o.References2D)):
        return None
    refs=refs_wymiaru(o,v)
    if len(refs)!=1 or not refs[0].startswith('Edge'): return None
    c=v.getEdgeBySelection(refs[0]).Curve
    if not isinstance(c,Part.Circle): return None
    w=opis_istniejacego(o); s=float(v.getScale()); r=float(c.Radius)
    if not all(math.isfinite(x) and x>0 for x in (s,r,w.wartosc)): return None
    if not math.isclose(2*r,w.wartosc,abs_tol=1e-4,rel_tol=1e-6): return None
    a=(c.Center.x*s,c.Center.y*s)
    return replace(w,a=a,b=(a[0]+r*s,a[1]))


def odczytaj_linie(v, ruchome=(), *, planistycznie=False):
    from rt_kolizje_linii import przebieg
    from rt_plan_wymiarow import linie_planistyczne
    linie=[]; dane=[]; brak=[]
    for o in wymiary_widoku(v):
        if o.Name in ruchome: continue
        try:
            w=geometria_wymiaru(v,o)
            if w is None and planistycznie: w=_geometria_srednicy(v,o)
            if w is None: raise ValueError('Nieobsługiwany pomiar.')
            xy=(float(o.X),float(o.Y)); ll=(linie_planistyczne if planistycznie else przebieg)(w,xy)
            if not ll: raise ValueError('Brak linii.')
            linie.extend(ll); dane.append((w,xy))
        except Exception: brak.append(o.Name)
    return linie,dane,brak


def plan(v, wpisy, ruchome=(), rygorystycznie=False):
    b=obwiednia_z_geometrii(v)
    if b is None: raise ValueError('Brak gotowej geometrii widoku.')
    sasiednie=[]
    przeszkody,granice=geometria_strony(v,rygorystycznie=rygorystycznie,linie_sasiadow=sasiednie)
    if granice is None:
        raise ValueError('Nie rozpoznano granic arkusza. Użyj szablonu dodatku i otwórz arkusz; nie rozmieszczamy wymiarów poza zweryfikowanym obszarem.')
    if abs(float(getattr(v,'Rotation',0)))>1e-6:
        raise ValueError('Automatyczne rozmieszczanie obróconych rzutów nie jest jeszcze obsługiwane.')
    for o in wymiary_widoku(v):
        if o.Name not in ruchome:
            przeszkody.append((o.Label,obszar_napisu(opis_istniejacego(o),(float(o.X),float(o.Y)))))
    wpisy=list(wpisy)
    page=arkusz_widoku(v)
    tekst=getattr(page,'RTWyglad','')
    if isinstance(tekst,str) and tekst:
        from dataclasses import replace
        from rt_wyglad import Wyglad
        profil=Wyglad.odczytaj(tekst)
        wpisy=[replace(w,pismo=profil.wysokosc) for w in wpisy]
    from dataclasses import replace
    wzdluz=tekst_wzdluz_linii()
    wpisy=[replace(w,tekst_wzdluz=wzdluz) for w in wpisy]
    f=max([parametry_pisma()[0]]+[w.pismo for w in wpisy]); odstep= max(8,3*f+2) if ciecia_na_widoku(v) else 8
    linie,_,_=odczytaj_linie(v,ruchome,planistycznie=True)
    tabliczka=[r for nazwa,r in przeszkody if nazwa=='Tabliczka rysunkowa']
    return rozplanuj(wpisy,b,[r for _,r in przeszkody],granice,odstep,[*linie,*sasiednie],twarde=tabliczka)


def utworz_wymiary(v,wpisy,polozenia):
    from rt_bezpieczny_wymiar import sprawdz_widok
    sprawdz_widok(v)
    doc=v.Document; dodano=[]
    if not polozenia: return dodano
    doc.openTransaction('Wymiarowanie cech')
    try:
        for w,refs,opis in wpisy:
            if w.klucz not in polozenia: continue
            d=doc.addObject('TechDraw::DrawViewDimension','Dimension')
            d.Label=opis.split(':')[0]; d.Type=w.rodzaj; d.MeasureType='Projected'
            d.References2D=[(v, list(refs))]
            if w.format_spec:
                d.FormatSpec=w.format_spec
            if w.prefiks:
                # Średnica w widoku bocznym jest odległością dwóch wierzchołków z oznaczeniem Ø.
                # Nie nadpisujemy wartości wymiaru i nie włączamy Arbitrary.
                format_spec=str(d.FormatSpec)
                if '%' not in format_spec: raise RuntimeError('Brak natywnego formatu liczbowego wymiaru.')
                d.FormatSpec=w.prefiks+format_spec
            page=arkusz_widoku(v); page.addView(d)
            # Profil stosujemy do nowych wymiarów również po ręcznym uruchomieniu polecenia.
            # Nie importujemy adaptera wyglądu dla starszych, zwykłych arkuszy.
            tekst=getattr(page,'RTWyglad','')
            if isinstance(tekst,str) and tekst:
                from rt_wyglad_cad import profil_arkusza, wyglad_nowego_wymiaru
                wyglad_nowego_wymiaru(d,profil_arkusza(page))
            postaw(d,polozenia[w.klucz])
            if w.dowod_oznaczenia is not None and w.dowod_oznaczenia.rodzaj=='srednica_przekroju':
                d.addProperty('App::PropertyBool','RTSrednicaPrzekroju','Rysunek techniczny','Średnica z potwierdzonego przekroju osiowego')
                d.RTSrednicaPrzekroju=True; d.setEditorMode('RTSrednicaPrzekroju',1)
            d.recompute()
            # Przeliczenie przekroju i dodanie znacznika mogą ponownie oznaczyć
            # wymiar jako Touched już po pierwszym odświeżeniu GUI.
            from rt_stabilizacja import poczekaj
            def przelicz():
                d.recompute()
                doc.recompute()
            def zdarzenia():
                QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
                if 'Touched' in d.State:
                    import time
                    time.sleep(.025)
            poczekaj(lambda: d.State, przelicz, zdarzenia)
            # Nie zatwierdzamy błędnego pomiaru, nawet jeżeli geometria wizualnie wygląda poprawnie.
            kat=w.rodzaj=='Angle3Pt'
            jednostka='°' if kat else ' mm'
            if kat:
                from rt_katy import klucz
                rr=tuple(r for ob,pod in d.References2D if ten_sam(ob,v) for r in pod)
                if (not all(ten_sam(ob,v) for ob,_ in d.References2D) or klucz(rr)!=klucz(refs) or d.Arbitrary or getattr(d,'ShowSupplementary',False) or d.Inverted
                        or str(d.Type)!='Angle3Pt' or str(d.MeasureType)!='Projected'
                        or any(t in d.State for t in ('Error','Invalid','Touched'))):
                    raise RuntimeError(f'Nie potwierdzono natywnego kąta: refs={rr!r}, oczekiwano={refs!r}, stan={list(d.State)!r}, typ={d.Type}, tryb={d.MeasureType}, Inverted={d.Inverted}.')
            odczyt=float(d.getRawValue()) if kat else abs(float(d.getRawValue()))
            if not math.isfinite(odczyt) or abs(odczyt-w.wartosc)>(1e-6 if kat else max(1e-4,w.wartosc*1e-6)):
                raise RuntimeError(f'{opis}: TechDraw zwrócił {odczyt:g}, oczekiwano {w.wartosc:g}{jednostka}. Cofnięto cały zestaw.')
            if w.format_spec:
                from rt_tekst_natywny_cad import zwykly, zwarty
                tekst=d.getText()
                if w.dowod_oznaczenia is not None:
                    from rt_oznaczenia_dowod import bez_tolerancji
                    rr=tuple(r for ob,pod in d.References2D if ten_sam(ob,v) for r in pod)
                    poprawny=(all(ten_sam(ob,v) for ob,_ in d.References2D)
                        and str(d.MeasureType)=='Projected' and not any(t in d.State for t in ('Error','Invalid','Touched'))
                        and bez_tolerancji(d) and zwarty(d,w.dowod_oznaczenia,rr))
                else:
                    poprawny=(str(d.FormatSpec)==w.format_spec and zwykly(d,w.rodzaj,w.wartosc,w.format_spec.endswith(' PCD')))
                if not poprawny:
                    raise RuntimeError(f'{opis}: napis {tekst!r}, format {d.FormatSpec!r}, stan {list(d.State)!r}, referencje {d.References2D!r}; nie potwierdzono wartości lub formatu {w.wartosc:g}{jednostka}. Cofnięto cały zestaw.')
            # Odczyt lub odświeżenie mogły zmienić stan obiektu. Nie zatwierdzamy
            # pomiaru, którego po odczycie nie można już uznać za aktualny.
            if any(t in d.State for t in ('Invalid','Error','Touched')):
                raise RuntimeError(f'{opis}: stan zmienił się po odczycie {list(d.State)!r}. Cofnięto cały zestaw.')
            dodano.append(d)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return dodano


class Cechy:
    def GetResources(self):
        return {'MenuText':'Wymiaruj cechy','ToolTip':'Propozycje Ø/R, wymiarów od bazy, rozstawów osi i wskazanych odcinków', 'Pixmap':os.path.join(KATALOG,'ikona_cechy.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            v,pod=wybor_widoku()
            opcje=Q.QDialog(Gui.getMainWindow()); opcje.setWindowTitle('Wymiaruj cechy'); f=Q.QVBoxLayout(opcje)
            f.addWidget(Q.QLabel('Zaznaczenie: '+v.Label+' • '+(', '.join(pod) or 'cały widok')))
            a=Q.QCheckBox('Ø i R widocznych okręgów oraz łuków'); a.setChecked(True); f.addWidget(a)
            b=Q.QCheckBox('Położenia osi od wskazanego punktu bazowego'); f.addWidget(b)
            c=Q.QCheckBox('Rozstaw osi dwóch wskazanych okręgów'); f.addWidget(c)
            d=Q.QCheckBox('Wymiary poziomych i pionowych wskazanych odcinków'); f.addWidget(d)
            profil=Q.QComboBox(); profil.addItems(['Bez rozpoznawania stopni','Profil obrotowy – oś pozioma','Profil obrotowy – oś pionowa']); f.addWidget(profil)
            info=Q.QLabel('Wybierz bazę w rzucie jako Vertex, rozstaw jako dwa okręgi. Okręgi nie zawsze oznaczają otwory.'); info.setWordWrap(True); f.addWidget(info)
            przyciski=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); przyciski.accepted.connect(opcje.accept); przyciski.rejected.connect(opcje.reject); f.addWidget(przyciski)
            if not opcje.exec_(): return
            wpisy,uwagi=propozycje(v,pod,b.isChecked(),c.isChecked(),d.isChecked(),None if profil.currentIndex()==0 else profil.currentIndex()-1)
            if not a.isChecked(): wpisy=[x for x in wpisy if x[0].rodzaj not in ('Radius','Diameter')]
            o=Q.QDialog(Gui.getMainWindow()); o.setWindowTitle('Zatwierdź proponowane wymiary'); o.resize(540,440); f=Q.QVBoxLayout(o)
            lista=Q.QListWidget(); f.addWidget(lista)
            for w,refs,opis in wpisy:
                item=Q.QListWidgetItem(opis+'  ['+', '.join(refs)+']'); item.setFlags(item.flags()|QtCore.Qt.ItemIsUserCheckable); item.setCheckState(QtCore.Qt.Unchecked if w.prefiks else QtCore.Qt.Checked); lista.addItem(item)
            if uwagi:
                tekst=Q.QPlainTextEdit('\n'.join(uwagi)); tekst.setReadOnly(True); tekst.setMaximumHeight(120); f.addWidget(tekst)
            f.addWidget(Q.QLabel('Niepotrzebne wymiary odznacz. Istniejące wymiary pozostaną bez zmian.'))
            p=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); p.accepted.connect(o.accept); p.rejected.connect(o.reject); f.addWidget(p)
            if not o.exec_(): return
            wpisy=[x for i,x in enumerate(wpisy) if lista.item(i).checkState()==QtCore.Qt.Checked]
            xy,brak=plan(v,[w for w,_,_ in wpisy]); nowe=utworz_wymiary(v,wpisy,xy)
            Q.QMessageBox.information(Gui.getMainWindow(),'Wymiarowanie',f'Dodano: {len(nowe)}. Bez miejsca: {len(brak)}.\n'+ '\n'.join(opis for w,_,opis in wpisy if w.klucz in brak))
        except Exception as e: komunikat('Wymiarowanie cech',e)


class Osie:
    def GetResources(self):
        return {'MenuText':'Osie i środki','ToolTip':'Natywne oznaczenia środków oraz osi wybranego widoku', 'Pixmap':os.path.join(KATALOG,'ikona_osie.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            v,_=wybor_widoku(); vp=v.ViewObject; o=Q.QDialog(Gui.getMainWindow()); o.setWindowTitle('Osie i środki'); f=Q.QVBoxLayout(o); pola=[]
            for nazwa,etykieta in [('ArcCenterMarks','Oznaczenia środków okręgów i łuków'),('HorizCenterLine','Oś pozioma przez środek widoku'),('VertCenterLine','Oś pionowa przez środek widoku')]:
                if nazwa not in vp.PropertiesList: continue
                c=Q.QCheckBox(etykieta); c.setChecked(bool(getattr(vp,nazwa))); f.addWidget(c); pola.append((nazwa,c))
            info=Q.QLabel('Osie przechodzą przez środek widoku, niekoniecznie przez oś wału. Włącz je tylko, gdy odpowiadają geometrii części.'); info.setWordWrap(True); f.addWidget(info)
            p=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); p.accepted.connect(o.accept); p.rejected.connect(o.reject); f.addWidget(p)
            if o.exec_():
                v.Document.openTransaction('Osie i środki')
                try:
                    for n,c in pola: setattr(vp,n,c.isChecked())
                    v.Document.commitTransaction()
                except Exception: v.Document.abortTransaction(); raise
        except Exception as e: komunikat('Osie i środki',e)


class Uporzadkuj:
    def GetResources(self):
        return {'MenuText':'Uporządkuj wymiary','ToolTip':'Przeplanuj automatyczne, nieprzesunięte wymiary wybranego rzutu', 'Pixmap':os.path.join(KATALOG,'ikona_uklad.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            v,_=wybor_widoku(); obw=obwiednia_z_geometrii(v)
            if obw is None: raise ValueError('Brak geometrii rzutu.')
            ruchome={}; wpisy=[]; s=v.getScale()
            for o in wymiary_widoku(v):
                if not nieprzesuniety(o): continue
                w=opis_istniejacego(o); a=b=None
                if w.rodzaj in ('DistanceX','DistanceY','Distance'):
                    # Gabaryty obejmują cały widok; dla innych wymiarów bierzemy rzeczywiste końce z API.
                    if getattr(o,'RTGabaryt',''):
                        a=(obw[0],obw[2]); b=(obw[1],obw[3])
                    else:
                        refs=refs_wymiaru(o,v)
                        if len(refs)==2 and all(n.startswith('Vertex') for n in refs):
                            pp=[v.getVertexBySelection(n).Point for n in refs]
                        elif len(refs)==1 and refs[0].startswith('Edge'):
                            e=v.getEdgeBySelection(refs[0]); pp=[p.Point for p in e.Vertexes]
                        else: continue
                        if len(pp)!=2: continue
                        a,b=[(p.x*s,p.y*s) for p in pp]
                elif w.rodzaj in ('Diameter','Radius'):
                    refs=refs_wymiaru(o,v)
                    if len(refs)!=1 or not refs[0].startswith('Edge'): continue
                    e=v.getEdgeBySelection(refs[0]); c=e.Curve
                    if not isinstance(c,Part.Circle): continue
                    a=(c.Center.x*s,c.Center.y*s); b=(a[0]+c.Radius*s,a[1])
                else: continue
                wpisy.append(Wymiar(w.klucz,w.rodzaj,a,b,w.wartosc,w.pismo,w.napis)); ruchome[o.Name]=o
            if not wpisy: raise ValueError('Brak wymiarów automatycznych z zachowanym położeniem. Ręczne nie są przesuwane.')
            # Wymiary bez miejsca pozostają w starym miejscu i stają się przeszkodami.
            while wpisy:
                xy,brak=plan(v,wpisy,{w.klucz for w in wpisy})
                if not brak: break
                wpisy=[w for w in wpisy if w.klucz not in brak]
            if not wpisy: xy={}
            if Q.QMessageBox.question(Gui.getMainWindow(),'Uporządkuj wymiary',f'Przestawić {len(xy)} wymiarów? Pozostałe pozostaną na miejscu.',Q.QMessageBox.Yes|Q.QMessageBox.No)!=Q.QMessageBox.Yes: return
            v.Document.openTransaction('Uporządkowanie wymiarów')
            try:
                for n,p in xy.items(): postaw(ruchome[n],p)
                v.Document.recompute(); v.Document.commitTransaction()
            except Exception: v.Document.abortTransaction(); raise
        except Exception as e: komunikat('Uporządkowanie wymiarów',e)


def raport_strony(page):
    linie=['KONTROLA WARSZTATOWA – pomoc, nie potwierdzenie zgodności z normami.','']
    pola=dict(getattr(page.Template,'EditableTexts',{}))
    from rt_dane_tabliczki import brak_danych
    for nazwa,opis in [('Nazwa','nazwa części'),('Numer','numer rysunku'),('Material','materiał'),('Skala','skala'),('Tolerancje','tolerancje ogólne'),('Technologia','technologia')]:
        if nazwa not in pola: linie.append('SPRAWDŹ: szablon nie ma pola '+opis)
        elif brak_danych(pola[nazwa]): linie.append('UZUPEŁNIJ: '+opis)
    for v in widoki_strony(page):
        linie.append('\n'+v.Label+':')
        dims=wymiary_widoku(v); linie.append(f'  Wymiary: {len(dims)}')
        from rt_izometria import pomocnicza
        if pomocnicza(v):
            if dims: linie.append('  BŁĄD: wymiary na izometrii wymagają potwierdzenia wartości 3D.')
            else: linie.append('  Widok poglądowy — bez wymiarów wykonawczych.')
            continue
        if not dims: linie.append('  SPRAWDŹ: widok bez wymiarów; może być celowo pomocniczy.')
        for o in dims:
            try:
                value=float(o.getRawValue()); stan=list(o.State)
                if getattr(o,'RTGwint',''):
                    if (not math.isclose(value,float(o.RTGwintPomiar),abs_tol=1e-5,rel_tol=1e-5) or not o.Arbitrary or o.FormatSpec!=o.RTGwint):
                        linie.append('  SPRAWDŹ GWINT: '+o.Label+' – zmienił się pomiar lub tekst oznaczenia.')
                    else: linie.append('  GWINT: '+o.RTGwint+' – oznaczenie zatwierdzone przez użytkownika; sprawdź specyfikację.')
                if str(o.Type)=='Angle3Pt':
                    if geometria_wymiaru(v,o) is None: linie.append('  SPRAWDŹ KĄT: '+o.Label+' — nie potwierdzono wierzchołków, wartości lub napisu.')
                    else: linie.append('  KĄT: '+o.Label+' — potwierdzono rzutowane ramiona, wartość i napis.')
                if not math.isfinite(value) or 'Invalid' in stan or 'Error' in stan:
                    linie.append('  BŁĄD: '+o.Label+' – nieprawidłowy wymiar.')
            except Exception as e: linie.append('  SPRAWDŹ: '+o.Label+' – nie można odczytać wartości: '+str(e))
        try:
            kola,luki=okregi(v)
            brak=sum(1 for o in kola if not istniejacy_wymiar(v,o,luki))
            if brak: linie.append(f'  SPRAWDŹ: {brak} okręgów/łuków bez lokalnego Ø/R (mogą być wymiarowane na innym rzucie).')
            przeszkody,granice=geometria_strony(v); obw=obwiednia_z_geometrii(v)
            if obw is not None: przeszkody.append(('obrys własnego rzutu',obw))
            napisy=[(o.Label+' ['+o.Name+']',obszar_napisu(opis_istniejacego(o),(float(o.X),float(o.Y)))) for o in dims]
            if granice is None: linie.append('  SPRAWDŹ: nie ustalono ramki arkusza; granice niezweryfikowane.')
            for a,b in kolizje(napisy,przeszkody,granice): linie.append(f'  MOŻLIWA KOLIZJA: {a} / {b}')
            from rt_kolizje_linii import audyt, przecina_prostokat
            _,dane,brak_linii=odczytaj_linie(v)
            for a,b,rodzaj in audyt(dane)[0]: linie.append(f'  SZACOWANA KOLIZJA LINII: {a} / {b} — {rodzaj}')
            from rt_kolizje_linii import przebieg
            for w,xy in dane:
                for n,r in przeszkody:
                    if n=='obrys własnego rzutu': continue
                    if any(przecina_prostokat(l,r) for l in przebieg(w,xy)):
                        linie.append(f'  SZACOWANA KOLIZJA LINII: {w.klucz} / {n}')
            if brak_linii: linie.append('  Nie oszacowano przebiegu linii: '+', '.join(brak_linii))
        except Exception as e: linie.append('  OGRANICZENIE kontroli geometrii: '+str(e))
    linie.extend(['','DO RĘCZNEGO ZATWIERDZENIA:','• Bazy wymiarowe i kompletność wymiarów wykonawczych.','• Średnice i głębokości otworów, gwinty, fazy, rowki, promienie.','• Pasowania, tolerancje geometryczne, chropowatość, obróbka i materiał.','• Czytelność strzałek, linii pomocniczych, przekrojów i tabliczki po eksporcie.','Ocena kolizji dotyczy przybliżonych obszarów tekstu i szacowanych przebiegów wymiarów liniowych i potwierdzonych Angle3Pt; nie jest analizą wszystkich linii renderera.'])
    from rt_punkt_kontrolny_cad import raport_strony as raport_rewizji
    linie.extend(['',raport_rewizji(page)])
    return '\n'.join(linie)


class Kontrola:
    def GetResources(self):
        return {'MenuText':'Kontrola rysunku','ToolTip':'Raport potencjalnych braków i kolizji bez zmiany arkusza', 'Pixmap':os.path.join(KATALOG,'ikona_kontrola.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1: raise ValueError('Zaznacz arkusz lub jeden rzut.')
            o=zaz[0]; page=o if o.TypeId=='TechDraw::DrawPage' else arkusz_widoku(o) if o.isDerivedFrom('TechDraw::DrawViewPart') else None
            if page is None: raise ValueError('Zaznacz arkusz lub jeden rzut.')
            tekst=raport_strony(page); okno=Q.QDialog(Gui.getMainWindow()); okno.setWindowTitle('Kontrola rysunku'); okno.resize(690,520); f=Q.QVBoxLayout(okno)
            ed=Q.QPlainTextEdit(tekst); ed.setReadOnly(True); f.addWidget(ed)
            b=Q.QPushButton('Kopiuj raport'); b.clicked.connect(lambda: Q.QApplication.clipboard().setText(tekst)); f.addWidget(b)
            p=Q.QDialogButtonBox(Q.QDialogButtonBox.Close); p.rejected.connect(okno.reject); f.addWidget(p); okno.exec_()
        except Exception as e: komunikat('Kontrola rysunku',e)


class Wymagania:
    def GetResources(self):
        return {'MenuText':'Wymagania wykonawcze','ToolTip':'Edytuj dane tabliczki lub otwórz natywne ustawienia wybranego wymiaru', 'Pixmap':os.path.join(KATALOG,'ikona_wymagania.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1: raise ValueError('Zaznacz arkusz, rzut lub jeden wymiar.')
            ob=zaz[0]
            if ob.isDerivedFrom('TechDraw::DrawViewDimension'):
                # Natywny edytor ma własną walidację, sposób zapisu tolerancji i formatowania.
                if not Gui.activeDocument().setEdit(ob.Name):
                    raise RuntimeError('Nie otwarto edytora wymiaru. Dwukrotnie kliknij wymiar w drzewie.')
                return
            page=ob if ob.TypeId=='TechDraw::DrawPage' else arkusz_widoku(ob) if ob.isDerivedFrom('TechDraw::DrawViewPart') else None
            if page is None or page.Template is None: raise ValueError('Zaznacz arkusz z szablonem lub rzut.')
            from rt_tabliczka import edytuj
            edytuj(page,Gui.getMainWindow())
        except Exception as e: komunikat('Wymagania wykonawcze',e)
