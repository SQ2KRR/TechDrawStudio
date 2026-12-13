"""Natywne wymiary TechDraw: gabaryty, rozpoznawanie wskazanej krawędzi i ustawienia wymiarowania."""
from rt_zgodnosc import arkusz_widoku
from rt_zgodnosc import krawedzie_rzutu
import math
import os
import Part
from rt_zgodnosc import raport_bledu
from rt_bryla import przewidywanie_widoku, osie_widoku, ten_sam
from rt_geometria import wycinek, suma_wycinkow
import FreeCAD as App
import FreeCADGui as Gui
import TechDraw
from PySide import QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q = QtGui

ODSTEP_MM = 12.0
KATALOG = os.path.dirname(__file__)
PREF = 'User parameter:BaseApp/Preferences/Mod/TechDraw/'
# Pozycje wymiarów porównujemy z dokładnością do setnej milimetra arkusza.
TOLERANCJA_POZYCJI = 0.01


def parametry_pisma():
    """Wysokość pisma i strzałki wymiarów z preferencji TechDraw (wartości domyślne jak w 26.3)."""
    p = App.ParamGet(PREF + 'Dimensions')
    return p.GetFloat('FontSize', 5.0), p.GetFloat('ArrowSize', 3.5)


def obwiednia_z_geometrii(v):
    """Obwiednia widocznych krawędzi (mm arkusza, Y w górę) albo None przed końcem HLR."""
    krawedzie = krawedzie_rzutu(v.getVisibleEdges)
    if not krawedzie:
        return None
    b = krawedzie[0].BoundBox
    for e in krawedzie[1:]:
        b.add(e.BoundBox)
    return b.XMin, b.XMax, b.YMin, b.YMax


def obwiednia_widoku(v):
    """Najpierw przewidywanie ze źródła (aktualne, bez czekania na HLR), potem gotowa geometria."""
    try:
        przewidziana = przewidywanie_widoku(v)
    except Exception as e:
        App.Console.PrintLog(f'Rysunek techniczny: przewidywanie obwiedni {v.Label}: {e}\n')
        przewidziana = None
    if przewidziana is not None:
        return przewidziana[0]
    return obwiednia_z_geometrii(v)


def ciecia_na_widoku(v):
    """Kierunki linii przekrojów narysowanych na widoku: {'pion', 'poziom'}."""
    ox, oy, _ = osie_widoku(v.Direction, v.XDirection)
    wynik = set()
    for o in v.InList:
        if not o.isDerivedFrom('TechDraw::DrawViewSection') or not ten_sam(o.BaseView, v):
            continue
        normalna = App.Vector(o.SectionNormal)
        if abs(normalna.dot(ox)) > 0.99:
            wynik.add('pion')
        elif abs(normalna.dot(oy)) > 0.99:
            wynik.add('poziom')
    return wynik


def tekst_wartosci(wartosc):
    return f'{wartosc:.2f}'.rstrip('0').rstrip('.').replace('.', ',')


def pozycja_gabarytu(b, k, odstep=ODSTEP_MM, ciecia=(), czcionka=5.0):
    """Tekst gabarytu: szerokość nad widokiem, wysokość z lewej, oba na środku.

    Linia przekroju wychodzi poza widok o dwie wysokości pisma (QGIViewPart::drawSectionLine),
    a litera oznaczenia stoi na jej końcu. Gdy cięcie przecina daną stronę, linia wymiarowa
    idzie za literę, zamiast przecinać strzałkę i oznaczenie.
    """
    xmin, xmax, ymin, ymax = b
    za_symbolem = max(odstep, 3 * czcionka + 2)
    if k == 0:
        return (xmin + xmax) / 2, ymax + (za_symbolem if 'pion' in ciecia else odstep)
    return xmin - (za_symbolem if 'poziom' in ciecia else odstep), (ymin + ymax) / 2


def wlasny_gabaryt(doc, v, k):
    klucz = f'{v.Name}:{k}'
    return next((o for o in doc.Objects if getattr(o, 'RTGabaryt', '') == klucz), None)


def rownowazny_natywny(doc, v, k):
    """Ręcznie dodany natywny gabaryt całego widoku w tym samym kierunku – nie dublujemy go."""
    for o in doc.Objects:
        if o.TypeId != 'TechDraw::DrawViewDimExtent' or getattr(o, 'RTGabaryt', ''):
            continue
        refs = list(o.References2D or [])
        if int(o.DirExtent) == k and len(refs) == 1 and ten_sam(refs[0][0], v) and not any(refs[0][1]):
            return o
    return None


def nieprzesuniety(wym):
    """Czy wymiar stoi tam, gdzie go postawiliśmy (użytkownik go nie przesunął)."""
    zapis = getattr(wym, 'RTPozycja', None)
    if zapis is None:
        return False
    return (abs(float(wym.X) - zapis.x) <= TOLERANCJA_POZYCJI
            and abs(float(wym.Y) - zapis.y) <= TOLERANCJA_POZYCJI)


def postaw(wym, xy):
    wym.X, wym.Y = xy
    if 'RTPozycja' not in wym.PropertiesList:
        wym.addProperty('App::PropertyVector', 'RTPozycja', 'Rysunek techniczny',
                        'Ostatnie położenie nadane automatycznie')
        wym.setEditorMode('RTPozycja', 2)
    wym.RTPozycja = App.Vector(xy[0], xy[1], 0)


def nowy_gabaryt(doc, v, k, nazwa):
    from rt_bezpieczny_wymiar import sprawdz_widok
    sprawdz_widok(v)
    # Native makeExtentDim w C++ wykonuje kod w globalnej konsoli Pythona
    # (App.activeDocument()), która w makrze i CI nie musi mieć aliasu App.
    # Tworzymy ten sam natywny typ i identyczne powiązania bez wykonywania kodu
    # tekstowego. Pusty pod-element oznacza całą obwiednię widoku, nie atrapę.
    if k not in (0, 1):
        raise ValueError('Nieprawidłowy kierunek gabarytu.')
    page = arkusz_widoku(v)
    if (page is None or page.Document.Name != doc.Name or v.Document.Name != doc.Name
            or not ten_sam(doc.getObject(v.Name), v) or not ten_sam(doc.getObject(page.Name), page)):
        raise ValueError('Widok lub arkusz nie należy do wskazanego dokumentu.')
    wym = doc.addObject('TechDraw::DrawViewDimExtent', 'DimExtent')
    wym.Type = 'DistanceX' if k == 0 else 'DistanceY'
    wym.DirExtent = k
    wym.Source = [(v, [''])]
    wym.References2D = [(v, [''])]
    page.addView(wym)
    wym.recompute()
    wym.Label = nazwa
    wym.addProperty('App::PropertyString', 'RTGabaryt', 'Rysunek techniczny')
    wym.RTGabaryt = f'{v.Name}:{k}'
    wym.setEditorMode('RTGabaryt', 1)
    # Wygląd (pismo, styl ISO, grubość) pochodzi z preferencji TechDraw, tak jak w wymiarach
    # ręcznych – automatyczne i ręczne wymiary na arkuszu wyglądają jednakowo.
    return wym


def pojedynczy_gabaryt(doc, v, k, nazwa, polozenie=None):
    from rt_bezpieczny_wymiar import sprawdz_widok
    sprawdz_widok(v)
    """Dodaje brakujący gabaryt; własny nieprzesunięty – przestawia; przesunięty – zostawia.

    Zwraca 'dodano', 'przestawiono', 'zachowano' albo 'pominieto'. Wymiar powstaje
    od razu: TechDraw sam przeliczy jego wartość po zakończeniu obliczeń widoku.
    """
    wym = wlasny_gabaryt(doc, v, k)
    if wym is not None:
        if polozenie is not None and nieprzesuniety(wym):
            postaw(wym, polozenie)
            return 'przestawiono'
        return 'zachowano'
    if rownowazny_natywny(doc, v, k) is not None:
        return 'pominieto'
    przed = {o.Name for o in doc.Objects}
    try:
        wym = nowy_gabaryt(doc, v, k, nazwa)
        if polozenie is not None:
            postaw(wym, polozenie)
        return 'dodano'
    except Exception:
        # Nie zostawiamy połowicznie utworzonego obiektu.
        for nazwa_ob in {o.Name for o in doc.Objects} - przed:
            doc.removeObject(nazwa_ob)
        raise


def plan_gabarytow(front, drugi, kierunek, *, rzuty_zapasowe=()):
    """Zadania: (widok, kierunek, nazwa, położenie tekstu albo None)."""
    czcionka = parametry_pisma()[0]
    zadania = []
    obwiednia_frontu = obwiednia_widoku(front)
    ciecia = ciecia_na_widoku(front)
    for v, k, nazwa in [(front, 0, 'Szerokość całkowita'), (front, 1, 'Wysokość całkowita')] + (
            [(drugi, kierunek, 'Głębokość całkowita')] if drugi is not None else []):
        if rzuty_zapasowe and obwiednia_z_geometrii(v) is None:
            os = osie_widoku(v.Direction, v.XDirection)[k]
            zastepstwo = nastepny_rzut_gabarytu(os, rzuty_zapasowe)
            if zastepstwo is None:
                continue
            v, k = zastepstwo
        b = obwiednia_frontu if ten_sam(v, front) else obwiednia_widoku(v)
        if b is None:
            zadania.append((v, k, nazwa, None))
            continue
        # Ten sam odstęp na widoku bocznym/górnym: gabaryty stoją w jednej linii z frontowymi.
        xy = pozycja_gabarytu(b, k, ciecia=ciecia, czcionka=czcionka)
        zadania.append((v, k, nazwa, xy))
    return zadania


def nastepny_rzut_gabarytu(os, rzuty):
    """Przenieś wymiar na inną gotową projekcję tej samej grupy."""
    for v in rzuty:
        if obwiednia_z_geometrii(v) is None or any(t in v.State for t in ('Invalid', 'Error', 'Touched')):
            continue
        for k, kierunek in enumerate(osie_widoku(v.Direction, v.XDirection)[:2]):
            if abs(os.dot(kierunek)) >= 1 - 1e-7:
                return v, k
    return None


def gabaryty(doc, front, drugi=None, kierunek=1, *, rzuty_zapasowe=()):
    """Szerokość i wysokość na widoku głównym, głębokość na bocznym (nad nim) lub górnym (z lewej).

    Jedna transakcja „Gabaryty”: cofnięcie usuwa wymiary, arkusz zostaje.
    Błąd jednego wymiaru nie przerywa pozostałych.
    """
    if App.ActiveDocument is None or doc.Name != App.ActiveDocument.Name:
        # Polecenie dotyczy aktywnego dokumentu; nie zapisujemy w tle do innego.
        raise RuntimeError('Dokument nie jest aktywny.')
    wyniki = {'dodano': 0, 'przestawiono': 0, 'zachowano': 0, 'pominieto': 0}
    bledy = []
    doc.openTransaction('Gabaryty')
    try:
        for v, k, nazwa, xy in plan_gabarytow(front, drugi, kierunek, rzuty_zapasowe=rzuty_zapasowe):
            try:
                wyniki[pojedynczy_gabaryt(doc, v, k, nazwa, xy)] += 1
            except Exception as e:
                bledy.append(f'{v.Label} – {nazwa}: {e}')
        doc.recompute()
    finally:
        doc.commitTransaction()
    if bledy:
        raise RuntimeError(f'Dodano {wyniki["dodano"]} wymiarów. Pozostałe:\n' + '\n'.join(bledy))
    return wyniki


def grupa_z_wyboru(ob):
    if ob.TypeId == 'TechDraw::DrawProjGroup':
        return ob
    if ob.TypeId == 'TechDraw::DrawPage':
        grupy = [v for v in ob.Views if v.TypeId == 'TechDraw::DrawProjGroup']
        if len(grupy) == 1:
            return grupy[0]
        raise ValueError('Arkusz musi mieć jedną grupę rzutów. Wybierz właściwą grupę.')
    for rodzic in ob.InList:
        if rodzic.TypeId == 'TechDraw::DrawProjGroup':
            return rodzic
    return None


def widoki_do_gabarytow(ob):
    """(widok główny, drugi widok, kierunek głębokości) dla arkusza, grupy lub widoku."""
    g = grupa_z_wyboru(ob)
    if g is None:
        if not ob.isDerivedFrom('TechDraw::DrawViewPart'):
            raise ValueError('Zaznacz arkusz, grupę rzutów lub widok TechDraw.')
        return ob, None, 0
    boczny = next((x for x in g.Views if str(x.Type) in ('Left', 'Right')), None)
    gorny = next((x for x in g.Views if str(x.Type) in ('Top', 'Bottom')), None)
    if boczny is not None:
        return g.Anchor, boczny, 0
    return g.Anchor, gorny, 1


class Gabaryty:
    def GetResources(self):
        return {'MenuText': 'Gabaryty całego modelu',
                'ToolTip': 'Zaznacz arkusz, grupę lub dowolny jej rzut. Dodaje brakującą szerokość, '
                           'wysokość i głębokość; nieprzesunięte gabaryty ustawia ponownie, '
                           'przesunięte ręcznie zostawia.',
                'Pixmap': os.path.join(KATALOG, 'ikona_gabaryty.svg')}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        try:
            wybrane = Gui.Selection.getSelection()
            if len(wybrane) != 1:
                raise ValueError('Zaznacz jeden arkusz, grupę rzutów lub widok.')
            front, drugi, k = widoki_do_gabarytow(wybrane[0])
            w = gabaryty(App.ActiveDocument, front, drugi, k)
            App.Console.PrintMessage(
                f'Gabaryty: dodano {w["dodano"]}, ustawiono ponownie {w["przestawiono"]}, '
                f'pozostawiono przesunięte ręcznie {w["zachowano"]}, '
                f'pominięto istniejące natywne {w["pominieto"]}.\n')
        except Exception as e:
            komunikat('Gabaryty', e)


def komunikat(tytul, e):
    App.Console.PrintWarning(raport_bledu(tytul, e, App.Version()))
    Q.QMessageBox.warning(Gui.getMainWindow(), tytul, f'{e}\n\nSzczegóły: widok raportu FreeCAD.')


POLECENIA = [
    ('Średnica Ø (okrąg, półokrąg, łuk)', 'TechDraw_DiameterDimension'),
    ('Promień R', 'TechDraw_RadiusDimension'),
    ('Odległość pozioma', 'TechDraw_HorizontalDimension'),
    ('Odległość pionowa', 'TechDraw_VerticalDimension'),
    ('Długość / odległość rzeczywista', 'TechDraw_LengthDimension'),
    ('Kąt', 'TechDraw_AngleDimension'),
    ('Gabaryt poziomy (obwiednia)', 'TechDraw_HorizontalExtentDimension'),
    ('Gabaryt pionowy (obwiednia)', 'TechDraw_VerticalExtentDimension'),
    ('Automatyczny dobór TechDraw', 'TechDraw_Dimension')]


def kierunek_odcinka(a, b):
    """Dla odcinków osiowych sugerujemy właściwy kierunek, nie długość ukośną."""
    dx, dy = abs(a.x-b.x), abs(a.y-b.y)
    if max(dx, dy) <= 1e-8:
        return 'TechDraw_Dimension'
    if dy <= dx*.02:
        return 'TechDraw_HorizontalDimension'
    if dx <= dy*.02:
        return 'TechDraw_VerticalDimension'
    return 'TechDraw_LengthDimension'


def prosta_krzywa(e):
    """Czy krzywa (np. B-spline z rzutu) jest w praktyce odcinkiem."""
    a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
    cieciwa = (b - a).Length
    return cieciwa > 1e-9 and abs(e.Length - cieciwa) <= 1e-6 * max(1.0, cieciwa)


def wycinek_krawedzi(e, srodek):
    if e.isClosed():
        return 0.0, 360.0
    t = (e.FirstParameter, (e.FirstParameter + e.LastParameter) / 2, e.LastParameter)
    return wycinek(*[(p.x, p.y) for p in (e.valueAt(u) for u in t)], srodek)


def luki_widoku(v):
    """Okręgi i łuki widoku (mm modelu, Y w górę – układ getEdgeByIndex).

    'rozpietosc' – samej krawędzi, 'rozpietosc_okregu' – suma łuków tego samego okręgu.
    Krzywe B-spline pomijamy: TechDraw nie liczy na nich średnicy (wymiar niepoprawny).
    """
    luki = []
    i = 0
    while True:
        try:
            e = v.getEdgeByIndex(i)
        except Exception:
            break
        if isinstance(e.Curve, Part.Circle):
            srodek = (e.Curve.Center.x, e.Curve.Center.y)
            poczatek, rozpietosc = wycinek_krawedzi(e, srodek)
            luki.append(dict(indeks=i, krawedz=e, srodek=srodek, promien=e.Curve.Radius,
                             poczatek=poczatek, rozpietosc=rozpietosc))
        i += 1
    for luk in luki:
        wspolne = [(x['poczatek'], x['rozpietosc']) for x in luki if wspolokregowe(x, luk)]
        luk['rozpietosc_okregu'] = suma_wycinkow(wspolne)
    return luki


def wspolokregowe(a, b, tolerancja=1e-4):
    return (abs(a['promien'] - b['promien']) <= tolerancja * max(1.0, a['promien'])
            and math.hypot(a['srodek'][0] - b['srodek'][0], a['srodek'][1] - b['srodek'][1])
            <= tolerancja * max(1.0, a['promien']))


def opis_luku(rozpietosc, promien):
    if rozpietosc >= 359.9:
        return f'okrąg Ø{tekst_wartosci(2 * promien)}'
    rodzaj = 'półokrąg' if abs(rozpietosc - 180.0) <= 1.0 else f'łuk {rozpietosc:.0f}°'
    return f'{rodzaj} R{tekst_wartosci(promien)} (Ø{tekst_wartosci(2 * promien)})'


def rozpoznaj_krawedz(e, rozpietosc_okregu=None):
    """(polecenie, opis) dla krawędzi z getEdgeBySelection – wartości w mm modelu.

    Okrąg, półokrąg i łuk większy: Ø. Mniejszy łuk (np. zaokrąglenie): R. Gdy okrąg
    jest podzielony na kilka łuków, decyduje ich suma. Elipsa i dowolna krzywa nie są
    traktowane jak okrąg.
    """
    c = e.Curve
    if isinstance(c, Part.Circle):
        rozpietosc = rozpietosc_okregu
        if rozpietosc is None:
            rozpietosc = wycinek_krawedzi(e, (c.Center.x, c.Center.y))[1]
        opis = opis_luku(rozpietosc, c.Radius)
        if rozpietosc >= 179.0:
            return 'TechDraw_DiameterDimension', opis
        return 'TechDraw_RadiusDimension', opis
    if isinstance(c, (Part.Ellipse, Part.ArcOfEllipse)):
        return 'TechDraw_Dimension', 'elipsa – to nie okrąg, średnica byłaby przybliżona'
    if isinstance(c, (Part.Line, Part.LineSegment)) or prosta_krzywa(e):
        a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
        return kierunek_odcinka(a, b), f'odcinek {tekst_wartosci(e.Length)}'
    return 'TechDraw_Dimension', f'krzywa {type(c).__name__} – nie okrąg'


def sugestia(zaz):
    """Proponowane polecenie i opis wskazanej geometrii."""
    if len(zaz) != 1 or not zaz[0].Object.isDerivedFrom('TechDraw::DrawViewPart'):
        return 'TechDraw_Dimension', ''
    v = zaz[0].Object
    pod = list(zaz[0].SubElementNames)
    if len(pod) == 1 and pod[0].startswith('Edge'):
        try:
            e = v.getEdgeBySelection(pod[0])
            indeks = int(pod[0][4:])
            luk = next((x for x in luki_widoku(v) if x['indeks'] == indeks), None)
            return rozpoznaj_krawedz(e, luk['rozpietosc_okregu'] if luk else None)
        except Exception as e:
            App.Console.PrintWarning(f'Rozpoznawanie krawędzi: {e}\n')
    elif len(pod) == 2 and all(x.startswith('Vertex') for x in pod):
        try:
            punkty = [v.getVertexBySelection(n).Point for n in pod]
            return kierunek_odcinka(*punkty), f'dwa punkty, odległość {tekst_wartosci((punkty[0] - punkty[1]).Length)}'
        except Exception:
            return 'TechDraw_LengthDimension', 'dwa punkty'
    elif not any(pod):
        return 'TechDraw_VerticalExtentDimension', 'cały widok'
    return 'TechDraw_Dimension', ''


def wykonaj_natywne(polecenie):
    from rt_bezpieczny_wymiar import sprawdz_zaznaczenie
    obiekty=Gui.Selection.getSelection()
    if not obiekty: raise ValueError("Najpierw zaznacz rzut wykonawczy lub jego geometrię.")
    sprawdz_zaznaczenie(obiekty)
    if polecenie not in Gui.listCommands():
        raise RuntimeError('To polecenie nie jest dostępne w tej wersji TechDraw.')
    Gui.runCommand(polecenie)


class Wskaznik:
    def GetResources(self):
        return {'MenuText': 'Wymiaruj zaznaczenie',
                'ToolTip': 'Zaznacz krawędź lub dwa punkty: program rozpozna okrąg, półokrąg, łuk lub '
                           'odcinek i zaproponuje rodzaj wymiaru. Bez zaznaczenia – natywne wymiarowanie.',
                'Pixmap': os.path.join(KATALOG, 'ikona_wymiar.svg')}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        try:
            if not Gui.Selection.getSelection():
                wykonaj_natywne('TechDraw_Dimension')
                return
            dostepne = [(n, p) for n, p in POLECENIA if p in Gui.listCommands()]
            from rt_bezpieczny_wymiar import sprawdz_zaznaczenie
            sprawdz_zaznaczenie(Gui.Selection.getSelection())
            s, opis = sugestia(Gui.Selection.getSelectionEx())
            indeks = next((i for i, (_, p) in enumerate(dostepne) if p == s), 0)
            etykieta = (f'Wykryto: {opis}\n' if opis else '') + 'Rodzaj wymiaru:'
            n, ok = Q.QInputDialog.getItem(Gui.getMainWindow(), 'Wymiaruj zaznaczenie', etykieta,
                                           [n for n, p in dostepne], indeks, False)
            if ok:
                wykonaj_natywne(dict(dostepne)[n])
        except Exception as e:
            komunikat('Wymiarowanie', e)


class UstawieniaWskaznika:
    """Jawna zmiana preferencji natywnych TechDraw; bez modyfikowania instalacji.

    W 26.3 (PreferencesGui.cpp, QGIPrimPath.cpp) domyślny tryb ekranowy TechDraw
    wyznacza obszar trafienia krawędzi z jej szerokości ekranowej (ScreenEdgeWidth, ok. 2 px),
    a EdgeFuzz działa dopiero po wyłączeniu trybu ekranowego.
    """
    def GetResources(self):
        return {'MenuText': 'Ustawienia wymiarowania',
                'ToolTip': 'Trafianie krawędzi (tryb ekranowy, obszar trafienia), Ø lub R dla łuków '
                           'i wysokość pisma wymiarów – preferencje natywnego TechDraw',
                'Pixmap': os.path.join(KATALOG, 'ikona_czulosc.svg')}

    def IsActive(self):
        return True

    def Activated(self):
        og = App.ParamGet(PREF + 'General')
        dm = App.ParamGet(PREF + 'dimensioning')
        wy = App.ParamGet(PREF + 'Dimensions')
        wd = App.ParamGet(PREF + 'View')
        o = Q.QDialog(Gui.getMainWindow())
        o.setWindowTitle('Ustawienia wymiarowania')
        f = Q.QFormLayout(o)
        ekran = Q.QCheckBox('Tryb ekranowy TechDraw (stała grubość linii na ekranie)')
        ekran.setChecked(wd.GetBool('ScreenMode', True)); f.addRow(ekran)
        fuzz = Q.QDoubleSpinBox(); fuzz.setRange(1, 30); fuzz.setDecimals(1)
        fuzz.setValue(og.GetFloat('EdgeFuzz', 10.0)); f.addRow('Obszar trafienia krawędzi (×0,1 mm)', fuzz)
        tryb = Q.QComboBox()
        tryb.addItems(['Automatyczny (łuk R, okrąg Ø)', 'Średnica Ø także dla łuków', 'Promień R'])
        r = dm.GetBool('DimensioningRadius', True); d = dm.GetBool('DimensioningDiameter', True)
        tryb.setCurrentIndex(0 if r == d else (1 if d else 2)); f.addRow('Okręgi i łuki', tryb)
        pismo = Q.QDoubleSpinBox(); pismo.setRange(1.8, 10); pismo.setDecimals(1); pismo.setSuffix(' mm')
        pismo.setValue(wy.GetFloat('FontSize', 5.0)); f.addRow('Wysokość pisma nowych wymiarów', pismo)
        info = Q.QLabel('W trybie ekranowym (domyślnym w FreeCAD 26.3) krawędź łapie się tylko w obrębie jej '
                        'szerokości na ekranie (ok. 2 px), a „obszar trafienia” nie działa – wyłącz tryb ekranowy, '
                        'aby łatwiej wskazywać krawędzie. Zmiany obowiązują po ponownym otwarciu arkusza.\n'
                        'Ustawienia dotyczą natywnego TechDraw i wszystkich nowych wymiarów, także ręcznych. '
                        'Pismo istniejących wymiarów zmienia się we właściwości „Fontsize”. '
                        'Do okręgów i półokręgów służy też „Ø/R wskazaniem”, niezależne od tych ustawień.')
        info.setWordWrap(True); f.addRow(info)
        zalecane = Q.QPushButton('Zalecane: bez trybu ekranowego, obszar 15, średnica, pismo 3,5 mm')
        zalecane.clicked.connect(lambda: (ekran.setChecked(False), fuzz.setValue(15), tryb.setCurrentIndex(1),
                                          pismo.setValue(3.5)))
        f.addRow(zalecane)
        b = Q.QDialogButtonBox(Q.QDialogButtonBox.Ok | Q.QDialogButtonBox.Cancel)
        b.accepted.connect(o.accept); b.rejected.connect(o.reject); f.addRow(b)
        if o.exec_():
            wd.SetBool('ScreenMode', ekran.isChecked())
            og.SetFloat('EdgeFuzz', fuzz.value())
            dm.SetBool('DimensioningRadius', tryb.currentIndex() != 1)
            dm.SetBool('DimensioningDiameter', tryb.currentIndex() != 2)
            wy.SetFloat('FontSize', pismo.value())
            App.Console.PrintMessage('Zmieniono preferencje wymiarowania TechDraw.\n')
