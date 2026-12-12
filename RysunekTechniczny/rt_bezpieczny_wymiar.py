"""Ochrona przed myleniem długości rzutu z długością przestrzenną."""
from rt_izometria import pomocnicza

KOMUNIKAT = ('Izometria jest widokiem poglądowym. Wymiar rzutowany może mieć inną wartość '
             'niż rzeczywista długość. Wybierz rzut prostokątny lub przekrój.')


def sprawdz_widok(widok):
    if pomocnicza(widok):
        raise ValueError(KOMUNIKAT)


def sprawdz_zaznaczenie(obiekty):
    for obiekt in obiekty:
        sprawdz_widok(obiekt)


def audyt_izometrii(strona):
    """Nie zmienia dokumentu. Bez dowodu 3D nie uznaje wymiaru za wykonawczy."""
    from rt_odbior_wykonawczy import Pozycja
    wynik = []
    for wymiar in strona.Views:
        if not wymiar.isDerivedFrom('TechDraw::DrawViewDimension'):
            continue
        if any(pomocnicza(widok) for widok, _ in (wymiar.References2D or ())):
            wynik.append(Pozycja('izometria', 'blokada', KOMUNIKAT,
                                 strona.Name + '/' + wymiar.Name))
    return wynik


def rejestruj_natywne(polecenia):
    """Osłona poleceń dostępnych w menu dodatku, nie globalnych narzędzi FreeCAD."""
    import FreeCADGui as Gui
    import FreeCAD as App
    from PySide import QtWidgets as Q
    class Polecenie:
        def __init__(self, identyfikator, nazwa):
            self.identyfikator, self.nazwa = identyfikator, nazwa
        def GetResources(self):
            return {'MenuText': self.nazwa, 'ToolTip': 'Wymiar na wskazanym rzucie wykonawczym.'}
        def IsActive(self):
            return App.ActiveDocument is not None
        def Activated(self):
            try:
                obiekty = Gui.Selection.getSelection()
                if not obiekty or any(not o.isDerivedFrom('TechDraw::DrawViewPart') for o in obiekty):
                    raise ValueError('Najpierw zaznacz krawędź, punkty lub rzut wykonawczy.')
                sprawdz_zaznaczenie(obiekty)
                Gui.runCommand(self.identyfikator)
            except ValueError as blad:
                Q.QMessageBox.information(Gui.getMainWindow(), 'Wymiarowanie', str(blad))
    for identyfikator, nazwa in polecenia:
        if identyfikator in Gui.listCommands():
            Gui.addCommand('RT_Bezpieczny_' + identyfikator, Polecenie(identyfikator, nazwa))
