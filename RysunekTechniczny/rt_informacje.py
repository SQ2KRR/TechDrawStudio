"""Informacje o wydaniu, niezależne od danych opracowywanych rysunków."""
from rt_zgodnosc import WERSJA
from rt_jezyk import tr, jezyk_sesji

NAZWA = 'TechDraw Studio'
AUTOR = 'SQ2KRR, 2026'


def tresc(angielski=False):
    if angielski:
        return (f'{NAZWA} {WERSJA}\nPrecision 02 — Kaliber\nAuthor: {AUTOR}\n\n'
                'FreeCAD workbench for technical drawings, historical illustrations and technical posters.\n\n'
                'Main panel and selected dialogs: Polish or English. Some advanced diagnostics and drawing content remain Polish. Patent labels have a separate language setting. '
                'Installation and quick-start guide: Polish and English.\n'
                'Use the ? button to toggle tooltips in the main panel.\n\n'
                'Check dimensions and manufacturing requirements before releasing a drawing.')
    return (f'{NAZWA} {WERSJA}\nPrecision 02 — Kaliber\nAutor: {AUTOR}\n\n'
            'Dodatek FreeCAD do rysunków technicznych, plansz historycznych i plakatów technicznych.\n\n'
            'Panel główny i wybrane okna: polski lub angielski. Część zaawansowanej diagnostyki i treści rysunków pozostaje po polsku. Etykiety patentowe mają niezależny wybór języka. '
            'Instrukcja instalacji i szybkiego startu: polska i angielska.\n'
            'Przycisk ? włącza lub wyłącza podpowiedzi głównego panelu.\n\n'
            'Przed przekazaniem rysunku do wykonania sprawdź wymiary i wymagania technologiczne.')


def pokaz(rodzic=None):
    from PySide import QtCore, QtWidgets
    angielski = jezyk_sesji() == 'en'
    QtWidgets.QMessageBox.information(rodzic, 'About TechDraw Studio' if angielski else 'O programie TechDraw Studio', tresc(angielski))


class PolecenieInformacji:
    def GetResources(self):
        return {'MenuText': tr('O programie / About'), 'ToolTip': tr('TechDraw Studio — wersja i autor / version and author')}

    def IsActive(self):
        return True

    def Activated(self):
        import FreeCADGui as Gui
        pokaz(Gui.getMainWindow())
