"""Arkusz w oknie roboczym FreeCAD: cały arkusz w oknie albo rzeczywista wielkość 1:1.

Po „Opracuj rysunek” arkusz otwiera się w głównym polu pracy dopasowany do okna,
a nie w przypadkowym powiększeniu. Rzeczywista wielkość liczy skalę z fizycznej
rozdzielczości ekranu (QScreen), więc 10 mm arkusza ≈ 10 mm na monitorze,
o ile system zna rzeczywisty rozmiar ekranu.
"""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

from rt_wskaznik import prostokat_arkusza, rez, widok_grafiki

MARGINES_MM = 6  # oddech wokół papieru przy dopasowaniu do okna


def _scena(page):
    """Otwiera kartę arkusza (aktywną) i zwraca jej widok Qt oraz prostokąt papieru."""
    vo = Gui.getDocument(page.Document.Name).getObject(page.Name)
    vo.show()
    QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
    gv = widok_grafiki(page)
    if gv is None:
        raise ValueError('Nie udało się otworzyć arkusza w oknie roboczym.')
    try:
        papier = prostokat_arkusza(page, gv)
    except ValueError:
        # Obcy szablon: cała scena zamiast potwierdzonego obszaru papieru.
        papier = gv.scene().itemsBoundingRect()
    # Kartę aktywuje FreeCAD w show(); bezpośrednia zmiana podokna Qt
    # psuła listę okien MDI w FreeCAD 1.1 (awaria w _updateActions).
    return gv, papier


def dopasuj(page):
    """Cały arkusz w oknie z niewielkim marginesem."""
    gv, papier = _scena(page)
    m = MARGINES_MM * rez()
    gv.fitInView(papier.adjusted(-m, -m, m, m), QtCore.Qt.KeepAspectRatio)
    return 'Arkusz w oknie: ' + page.Label + '.'


def rzeczywista_wielkosc(page):
    """1 mm arkusza = 1 mm ekranu (fizyczne DPI), środek arkusza na środku okna."""
    gv, papier = _scena(page)
    ekran = gv.screen() if hasattr(gv, 'screen') else None
    dpi = ekran.physicalDotsPerInch() if ekran is not None else gv.physicalDpiX()
    if not 40 <= dpi <= 1200:
        raise ValueError('System nie podaje rzeczywistej rozdzielczości ekranu.')
    s = dpi / 25.4 / rez()
    gv.resetTransform()
    gv.scale(s, s)
    gv.centerOn(papier.center())
    return f'Rzeczywista wielkość (ekran {dpi:.0f} dpi): ' + page.Label + '.'


def po_opracowaniu(page):
    """Wywoływane po utworzeniu arkusza; błąd widoku nie może zepsuć wyniku."""
    def pokaz():
        try:
            dopasuj(page)
        except Exception as e:
            App.Console.PrintWarning('Widok arkusza: ' + str(e) + '\n')
    # Po powrocie do pętli zdarzeń: scena TechDraw dopiero kończy rysowanie.
    QtCore.QTimer.singleShot(250, pokaz)
