"""Ø/R wskazaniem – tryb ciągły na otwartym arkuszu TechDraw.

Ruch kursora podświetla najbliższy okrąg lub łuk (także półokrąg i otwór) i pokazuje
jego wartość. Kliknięcie tworzy natywny wymiar TechDraw z tekstem obok kliknięcia.
Łuk krótszy niż półokrąg dostaje R, pozostałe Ø; Shift odwraca wybór. Okrąg, który ma
już wymiar Ø lub R, nie dostaje drugiego (Ctrl+klik wymusza). Esc albo prawy przycisk kończy tryb. Krawędzie gwintu, linie i elipsy nie są
kandydatami, więc gęsty rysunek nie przeszkadza w trafieniu otworu.
"""
from rt_zgodnosc import arkusz_widoku
import math
import os
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q = QtGui
from rt_geometria import wybierz_okrag, kandydat_okregu
from rt_wymiary import komunikat, tekst_wartosci, parametry_pisma, luki_widoku, opis_luku, wspolokregowe
from rt_bryla import ten_sam

KATALOG = os.path.dirname(__file__)
TOLERANCJA_MM = 3.0
KOLOR = QtGui.QColor(255, 110, 0)
# Jedyny aktywny tryb; referencja utrzymuje filtr zdarzeń przy życiu.
_aktywny = None
# Zakończony tryb trzymamy do następnego uruchomienia: usunięcie obiektu Qt wewnątrz
# jego własnego eventFilter (Esc, prawy przycisk) kończyło się awarią programu.
_zakonczony = None


def rez():
    """Jednostki sceny TechDraw na milimetr arkusza (Rez::getParameter)."""
    return App.ParamGet('User parameter:BaseApp/Preferences/Mod/TechDraw/Rez').GetFloat('Resolution', 10.0)


def prostokat_arkusza(page, gv=None):
    """Faktyczny obszar papieru w scenie, nie rozmiar obszaru roboczego."""
    from rt_szablony import rozpoznaj_szablon
    from rt_uklad import FORMATY
    from rt_scena_arkusza import prostokat_papieru
    fmt,_,ori,_=rozpoznaj_szablon(page.Template.Template)
    w,h=FORMATY[fmt]
    if ori=='P': w,h=h,w
    if abs(float(page.Template.Width)-w)>.1 or abs(float(page.Template.Height)-h)>.1:
        raise ValueError('Niezgodny rzeczywisty rozmiar szablonu.')
    gv=widok_grafiki(page) if gv is None else gv
    if gv is None: raise ValueError('Brak sceny arkusza.')
    sr=gv.scene().sceneRect()
    return QtCore.QRectF(*prostokat_papieru((sr.x(),sr.y(),sr.width(),sr.height()),w,h,rez()))


def widok_grafiki(strona):
    """QGraphicsView (QGVPage) okna danej strony TechDraw."""
    glowne = Gui.getMainWindow()
    mdi = glowne.findChild(Q.QMdiArea)
    okno = mdi.activeSubWindow() if mdi is not None else None
    if okno is not None:
        for gv in okno.widget().findChildren(Q.QGraphicsView):
            if gv.objectName() == strona.Name + 'View':
                return gv
    for gv in glowne.findChildren(Q.QGraphicsView):
        if gv.objectName() == strona.Name + 'View':
            return gv
    return None


def widoki_strony(strona):
    wynik = []
    for v in strona.Views:
        if v.isDerivedFrom('TechDraw::DrawProjGroup'):
            wynik.extend(x for x in v.Views if x.isDerivedFrom('TechDraw::DrawViewPart'))
        elif v.isDerivedFrom('TechDraw::DrawViewPart'):
            wynik.append(v)
    from rt_tozsamosc import unikalne
    return list(unikalne(wynik))


def pozycja(ev):
    """Położenie kursora w pikselach widoku (Qt6: position(), Qt5: pos())."""
    return ev.position().toPoint() if hasattr(ev, 'position') else ev.pos()


def rodzaj_wymiaru(okrag, odwroc=False):
    """Ø dla okręgu, półokręgu i większego łuku (także złożonego z kilku krawędzi), R dla mniejszego."""
    srednica = okrag['rozpietosc_okregu'] >= 179.0
    return 'Diameter' if srednica != bool(odwroc) else 'Radius'


def tekst_wymiaru(okrag, rodzaj):
    if rodzaj == 'Diameter':
        return 'Ø' + tekst_wartosci(2 * okrag['promien'])
    return 'R' + tekst_wartosci(okrag['promien'])


def polozenie_napisu(okrag, skala, xy):
    """Tekst na zewnątrz krzywej, w kierunku kliknięcia (mm arkusza względem widoku, Y w górę)."""
    cx, cy = okrag['srodek'][0] * skala, okrag['srodek'][1] * skala
    dx, dy = xy[0] - cx, xy[1] - cy
    d = math.hypot(dx, dy)
    if d < 1e-6:
        dx, dy, d = 1.0, 1.0, math.sqrt(2.0)
    odsuniecie = okrag['promien'] * skala + max(6.0, 1.5 * parametry_pisma()[0])
    return cx + dx / d * odsuniecie, cy + dy / d * odsuniecie


def istniejacy_wymiar(v, okrag, luki):
    """Wymiar Ø lub R już nadany temu okręgowi (dowolnemu z jego łuków) na tym widoku."""
    for o in v.InList:
        if not o.isDerivedFrom('TechDraw::DrawViewDimension') or o.Type not in ('Diameter', 'Radius'):
            continue
        for ob, podnazwy in (o.References2D or []):
            if not ten_sam(ob, v):
                continue
            for nazwa in podnazwy:
                luk = next((x for x in luki if nazwa == f'Edge{x["indeks"]}'), None)
                if luk is not None and wspolokregowe(luk, okrag):
                    return o
    return None


def wymiar_okregu(v, indeks, rodzaj, xy):
    """Natywny wymiar Ø lub R – te same właściwości, które ustawia polecenie TechDraw."""
    from rt_bezpieczny_wymiar import sprawdz_widok
    sprawdz_widok(v)
    doc = v.Document
    doc.openTransaction('Ø/R wskazaniem')
    try:
        d = doc.addObject('TechDraw::DrawViewDimension', 'Dimension')
        d.translateLabel('DrawViewDimension', 'Dimension', d.Name)
        d.Type = rodzaj
        d.MeasureType = 'Projected'
        d.References2D = [(v, f'Edge{indeks}')]
        arkusz_widoku(v).addView(d)
        d.X, d.Y = xy
        # Jak polecenie natywne: przeliczamy sam wymiar, nie cały dokument (ciężkie modele).
        d.recompute()
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()
    return d


class Tryb(QtCore.QObject):
    """Filtr zdarzeń widoku strony: podświetlenie pod kursorem, wymiar po kliknięciu."""

    def __init__(self, strona, gv):
        super().__init__()
        self.strona, self.gv, self.scena = strona, gv, gv.scene()
        self.rez = rez()
        self.pamiec = {}
        self.wybor = None
        self.elementy = []
        gv.viewport().installEventFilter(self)
        gv.installEventFilter(self)
        gv.viewport().setMouseTracking(True)
        gv.viewport().setCursor(QtCore.Qt.CrossCursor)
        self.stan('Ø/R wskazaniem: najedź na okrąg lub łuk i kliknij. Shift – zamiana Ø/R. Esc – koniec.')

    def stan(self, tekst):
        Gui.getMainWindow().statusBar().showMessage(tekst)

    def dane_widoku(self, v):
        """(element QGIV, okręgi) widoku; pamięć odświeżana po przebudowie sceny."""
        if v.Name not in self.pamiec:
            element = next((i for i in self.scena.items()
                            if i.data(0) == 'QGIV' and i.data(1) == v.Name), None)
            self.pamiec[v.Name] = (element, luki_widoku(v) if element is not None else [])
        return self.pamiec[v.Name]

    def kandydaci(self, punkt_sceny):
        wynik = []
        from rt_izometria import pomocnicza
        for v in widoki_strony(self.strona):
            if pomocnicza(v): continue
            element, okregi = self.dane_widoku(v)
            if element is None or not okregi:
                continue
            lokalny = element.mapFromScene(punkt_sceny)
            xy = (lokalny.x() / self.rez, -lokalny.y() / self.rez)
            s = v.getScale()
            punkt = (xy[0] / s, xy[1] / s)
            for o in okregi:
                k = kandydat_okregu(punkt, o['srodek'], o['promien'], o['poczatek'], o['rozpietosc'])
                # Porównujemy w milimetrach arkusza, bo widoki mogą mieć różne skale.
                k['odleglosc'] *= s
                k['promien'] *= s
                if k['odleglosc'] <= TOLERANCJA_MM or k['wewnatrz']:
                    k.update(widok=v, okrag=o, xy=xy, element=element, skala=s)
                    wynik.append(k)
        return wynik

    def znajdz(self, punkt_sceny):
        try:
            return wybierz_okrag(self.kandydaci(punkt_sceny), TOLERANCJA_MM)
        except RuntimeError:
            # Element Qt usunięty przy przebudowie strony – budujemy pamięć od nowa.
            self.pamiec.clear()
            return wybierz_okrag(self.kandydaci(punkt_sceny), TOLERANCJA_MM)

    def wyczysc(self):
        for el in self.elementy:
            try:
                self.scena.removeItem(el)
            except Exception:
                pass
        self.elementy = []

    def rysuj(self, punkt_sceny, odwroc):
        self.wyczysc()
        if self.wybor is None:
            self.stan('Ø/R wskazaniem: brak okręgu lub łuku w pobliżu (elipsy i krzywe B-spline, np. otwór '
                      'pocięty gwintem, nie są okręgami – wymiaruj go na innym widoku). Esc – koniec.')
            return
        w = self.wybor
        o, s, el = w['okrag'], w['skala'], w['element']
        punkty = o['krawedz'].discretize(Number=max(16, int(o['rozpietosc'] / 6)))
        sciezka = QtGui.QPainterPath()
        for i, p in enumerate(punkty):
            q = el.mapToScene(QtCore.QPointF(p.x * s * self.rez, -p.y * s * self.rez))
            if i == 0:
                sciezka.moveTo(q)
            else:
                sciezka.lineTo(q)
        linia = Q.QGraphicsPathItem(sciezka)
        pioro = QtGui.QPen(KOLOR, 3)
        pioro.setCosmetic(True)
        linia.setPen(pioro)
        linia.setZValue(1e6)
        rodzaj = rodzaj_wymiaru(o, odwroc)
        napis = Q.QGraphicsSimpleTextItem(tekst_wymiaru(o, rodzaj))
        napis.setBrush(QtGui.QBrush(KOLOR))
        czcionka = napis.font(); czcionka.setPointSize(12); czcionka.setBold(True); napis.setFont(czcionka)
        napis.setFlag(Q.QGraphicsItem.ItemIgnoresTransformations, True)
        napis.setPos(punkt_sceny + QtCore.QPointF(2 * self.rez, -6 * self.rez))
        napis.setZValue(1e6)
        for element in (linia, napis):
            self.scena.addItem(element)
            self.elementy.append(element)
        self.stan(f'{opis_luku(o["rozpietosc_okregu"], o["promien"])} → {tekst_wymiaru(o, rodzaj)} – '
                  'kliknij, aby dodać wymiar. Shift – zamiana Ø/R. Esc – koniec.')

    def przesun(self, punkt_sceny, odwroc=False):
        self.wybor = self.znajdz(punkt_sceny)
        self.rysuj(punkt_sceny, odwroc)

    def klik(self, punkt_sceny, odwroc, mimo_to=False):
        self.przesun(punkt_sceny, odwroc)
        if self.wybor is None:
            Q.QApplication.beep()
            return None
        w = self.wybor
        rodzaj = rodzaj_wymiaru(w['okrag'], odwroc)
        # Ten sam okrąg zwymiarowany drugi raz to zdublowana informacja (także Ø i R naraz).
        jest = istniejacy_wymiar(w['widok'], w['okrag'], self.dane_widoku(w['widok'])[1])
        if jest is not None and not mimo_to:
            Q.QApplication.beep()
            self.stan(f'Ten okrąg ma już wymiar „{jest.Label}”. Ctrl+klik doda mimo to; Esc – koniec.')
            return None
        try:
            d = wymiar_okregu(w['widok'], w['okrag']['indeks'], rodzaj,
                              polozenie_napisu(w['okrag'], w['skala'], w['xy']))
        except Exception as e:
            komunikat('Ø/R wskazaniem', e)
            return None
        self.pamiec.clear()
        self.stan(f'Dodano {tekst_wymiaru(w["okrag"], rodzaj)}. Wskaż kolejny okrąg lub Esc.')
        return d

    def eventFilter(self, obj, ev):
        t = ev.type()
        try:
            if t == QtCore.QEvent.MouseMove:
                odwroc = bool(ev.modifiers() & QtCore.Qt.ShiftModifier)
                self.przesun(self.gv.mapToScene(pozycja(ev)), odwroc)
                return False
            if t in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonDblClick):
                if ev.button() == QtCore.Qt.LeftButton:
                    if t == QtCore.QEvent.MouseButtonPress:
                        self.klik(self.gv.mapToScene(pozycja(ev)),
                                  bool(ev.modifiers() & QtCore.Qt.ShiftModifier),
                                  bool(ev.modifiers() & QtCore.Qt.ControlModifier))
                    return True
                if ev.button() == QtCore.Qt.RightButton:
                    zakoncz()
                    return True
            if t == QtCore.QEvent.MouseButtonRelease and ev.button() in (QtCore.Qt.LeftButton, QtCore.Qt.RightButton):
                return True
            if t == QtCore.QEvent.KeyPress and ev.key() == QtCore.Qt.Key_Escape:
                zakoncz()
                return True
        except Exception as e:
            zakoncz()
            komunikat('Ø/R wskazaniem', e)
            return True
        return False

    def odlacz(self):
        self.wyczysc()
        for obiekt in (self.gv.viewport(), self.gv):
            try:
                obiekt.removeEventFilter(self)
            except Exception:
                pass
        try:
            self.gv.viewport().unsetCursor()
        except Exception:
            pass
        self.stan('')


def zakoncz():
    global _aktywny, _zakonczony
    if _aktywny is not None:
        tryb, _aktywny = _aktywny, None
        tryb.odlacz()
        _zakonczony = tryb


def strona_aktywna():
    widok = Gui.activeView()
    return widok.getPage() if widok is not None and hasattr(widok, 'getPage') else None


class WskaznikOkregow:
    def GetResources(self):
        return {'MenuText': 'Ø/R wskazaniem',
                'ToolTip': 'Tryb ciągły na otwartym arkuszu: najedź na okrąg, półokrąg lub łuk – '
                           'podświetli się z wartością; kliknięcie dodaje wymiar. '
                           'Shift – zamiana Ø/R, Ctrl – drugi wymiar tego samego okręgu, Esc – koniec.',
                'Pixmap': os.path.join(KATALOG, 'ikona_okrag.svg')}

    def IsActive(self):
        return App.ActiveDocument is not None and strona_aktywna() is not None

    def Activated(self):
        global _aktywny
        if _aktywny is not None:
            zakoncz()
            return
        try:
            strona = strona_aktywna()
            gv = widok_grafiki(strona) if strona is not None else None
            if gv is None:
                raise RuntimeError('Otwórz arkusz TechDraw i kliknij jego okno.')
            _aktywny = Tryb(strona, gv)
        except Exception as e:
            komunikat('Ø/R wskazaniem', e)
