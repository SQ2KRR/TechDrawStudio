# SPDX-License-Identifier: MIT
"""Pasek na karcie natywnego arkusza. Bez przejmowania widoku od FreeCAD."""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets as Q
from rt_eksport import FORMATY, dialog_zapisu, zapisz_arkusz
from rt_jezyk import tr

NAZWA = 'RTStudioEksportArkusza'


def aktywny_arkusz(okno):
    # Zaznaczenie w drzewie może dotyczyć innego arkusza lub samego modelu.
    doc = App.ActiveDocument
    if doc is None or Gui.activeDocument() is None or okno is None:
        return None
    widok = Gui.activeDocument().activeView()
    if hasattr(widok, 'getPage'):
        page = widok.getPage()
        if page is not None and getattr(page, 'TypeId', '') == 'TechDraw::DrawPage':
            if page.Document.Name == doc.Name and (okno.objectName() in ('', page.Name)
                                                   or okno.inherits('TechDrawGui::MDIViewPage')):
                return page
    # Starsze wydania udostępniają tylko nazwę karty i jej scenę QGVPage.
    nazwa = okno.objectName()
    if nazwa and okno.findChild(Q.QGraphicsView, nazwa+'View') is not None:
        page = doc.getObject(nazwa)
        if page is not None and page.TypeId == 'TechDraw::DrawPage':
            return page
    return None


class PaskiEksportu(QtCore.QObject):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.mdi = Gui.getMainWindow().findChild(Q.QMdiArea)
        self.wlaczone = False
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.odswiez)
        if self.mdi is not None:
            self.mdi.subWindowActivated.connect(self.zaplanuj)
        # Zapasowe miejsce dla wydań, które nie wystawiają QMainWindow arkusza.
        self.zapas = Q.QWidget(panel.korzen)
        uklad = Q.QHBoxLayout(self.zapas)
        uklad.setContentsMargins(6, 2, 6, 2)
        for klucz, tekst in FORMATY:
            b = Q.QPushButton(tr(tekst))
            b.clicked.connect(lambda _, k=klucz: self.zapisz(k))
            uklad.addWidget(b)
        self.zapas.hide()
        panel.korzen.layout().insertWidget(2, self.zapas)

    def ustaw(self, wlaczone):
        self.wlaczone = wlaczone
        if wlaczone:
            self.zaplanuj()
        else:
            self.timer.stop()
            self.zapas.hide()
            if self.mdi is not None:
                for sub in self.mdi.subWindowList():
                    pasek = sub.findChild(Q.QToolBar, NAZWA)
                    if pasek is not None:
                        pasek.hide()

    def zaplanuj(self, *_):
        # FreeCAD wiąże aktywny dokument z kartą po obsłużeniu sygnału MDI.
        if self.wlaczone:
            self.timer.start(0)

    def karta(self):
        sub = self.mdi.activeSubWindow() if self.mdi is not None else None
        return sub.widget() if sub is not None else None

    def odswiez(self):
        if not self.wlaczone:
            return
        self.zapas.hide()
        try:
            okno = self.karta()
            if okno is None or okno.objectName() == 'RTStudioPlanszaHistoryczna':
                return
            if aktywny_arkusz(okno) is None:
                return
            if not isinstance(okno, Q.QMainWindow):
                self.zapas.show()
                return
            pasek = okno.findChild(Q.QToolBar, NAZWA)
            if pasek is None:
                pasek = Q.QToolBar(tr('Zapis arkusza'), okno)
                pasek.setObjectName(NAZWA)
                pasek.setMovable(False)
                pasek.setFloatable(False)
                pasek.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
                odstep = Q.QWidget()
                odstep.setSizePolicy(Q.QSizePolicy.Expanding, Q.QSizePolicy.Preferred)
                pasek.addWidget(odstep)
                for klucz, tekst in FORMATY:
                    akcja = pasek.addAction(tr(tekst))
                    akcja.setObjectName('RTZapis_'+klucz)
                    przycisk = pasek.widgetForAction(akcja)
                    if isinstance(przycisk, Q.QToolButton):
                        przycisk.setAutoRaise(False)
                    akcja.triggered.connect(lambda _=False, k=klucz: self.zapisz(k))
                okno.addToolBar(QtCore.Qt.TopToolBarArea, pasek)
            pasek.show()
        except (RuntimeError, ReferenceError):
            # W chwili zamykania karty obiekt Qt może już nie istnieć.
            return

    def zapisz(self, format_pliku):
        if self.panel.zajety:
            return
        try:
            okno = self.karta()
            page = aktywny_arkusz(okno)
            if page is None:
                raise ValueError(tr('Otwórz arkusz TechDraw do zapisu.'))
            nazwa = page.Document.Label + '_' + page.Name
            klucz = (page.Document.Name, page.Name)
            def wykonaj(plik):
                # Ten sam arkusz może otrzymać inne opakowanie Pythona po otwarciu dialogu.
                aktualny = aktywny_arkusz(self.karta())
                if aktualny is None or (aktualny.Document.Name, aktualny.Name) != klucz:
                    raise ValueError(tr('Zmieniono aktywny arkusz. Ponów zapis.'))
                zapisz_arkusz(aktualny, format_pliku, plik)
            dialog_zapisu(okno, nazwa, format_pliku, wykonaj)
        except Exception as blad:
            Q.QMessageBox.warning(self.panel, tr('Nie zapisano arkusza'), str(blad))
