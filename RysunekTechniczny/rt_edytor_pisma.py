# SPDX-License-Identifier: MIT
"""Edycja pisma bieżącej planszy. Podgląd nie zmienia dokumentu ani preferencji."""
from copy import copy
import json

from PySide import QtCore, QtGui, QtWidgets as Q
import rt_studio_ui as S
from rt_jezyk import tr
from rt_pismo_wlasne import KROJE, POLA, GRUPY, ZAKRESY, DOMYSLNE, ustawienia, wzorzec
from rt_plansza_cad import liternictwo

ROLE = {'opis': 'notatka', 'tytul': 'tytul', 'naglowek': 'naglowek',
        'figura': 'fig', 'podpis': 'podpis'}


class EdytorPisma(Q.QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        self.setObjectName('RTPismoPlanszy')
        self.setProperty('studio_root', 'true')
        self.setStyleSheet(panel.korzen.styleSheet())
        self.styl = panel.styl
        self.lit = copy(liternictwo())
        self.lit.tryb = panel.pismo_planszy.wartosc() or 'pioro'
        self.dane = panel.typografia()
        self.setWindowTitle(tr('TechDraw Studio · Krój i kształt liter'))
        self.setMinimumWidth(530)
        uklad = Q.QVBoxLayout(self)
        uklad.setContentsMargins(18, 16, 18, 16)
        uklad.setSpacing(10)
        formularz = Q.QFormLayout()
        formularz.setFieldGrowthPolicy(Q.QFormLayout.AllNonFixedFieldsGrow)
        formularz.setVerticalSpacing(8)
        uklad.addLayout(formularz)
        self.grupa = Q.QComboBox()
        for klucz in POLA[self.styl]:
            self.grupa.addItem(tr(GRUPY[klucz]), klucz)
        formularz.addRow(tr('Zmień'), self.grupa)
        self.kroj = Q.QComboBox()
        for klucz, nazwa in KROJE.items():
            self.kroj.addItem(tr(nazwa), klucz)
        formularz.addRow(tr('Krój pisma'), self.kroj)
        self.probka = Q.QLabel()
        self.probka.setAlignment(QtCore.Qt.AlignCenter)
        self.probka.setSizePolicy(Q.QSizePolicy.Ignored, Q.QSizePolicy.Fixed)
        self.probka.setFixedHeight(104)
        uklad.addWidget(self.probka)
        self.tekst = Q.QLineEdit(tr('Pokrętło moletowane · Ø40'))
        self.tekst.setMaxLength(100)
        self.tekst.setToolTip(tr('Wpisz własny tekst próbny. Nie trafi na rysunek.'))
        self.tekst.setAccessibleName(tr('Tekst próbny'))
        uklad.addWidget(self.tekst)
        tabela = Q.QGridLayout()
        tabela.setColumnStretch(1, 1)
        tabela.setHorizontalSpacing(14)
        tabela.setVerticalSpacing(7)
        uklad.addLayout(tabela)
        self.pola = {}
        self.suwaki = {}
        for i, (klucz, (nazwa, a, b, _, jednostka)) in enumerate(ZAKRESY.items()):
            suwak = S.Suwak(QtCore.Qt.Horizontal)
            pole = Q.QSpinBox()
            pole.setSuffix(jednostka)
            etykieta = Q.QLabel(tr(nazwa))
            etykieta.setBuddy(pole)
            for w in (pole, suwak):
                w.setAccessibleName(tr(nazwa))
                w.setRange(a, b)
            pole.setMinimumWidth(94)
            suwak.valueChanged.connect(pole.setValue)
            pole.valueChanged.connect(suwak.setValue)
            pole.valueChanged.connect(self.zmien)
            tabela.addWidget(etykieta, i, 0)
            tabela.addWidget(suwak, i, 1)
            tabela.addWidget(pole, i, 2)
            self.pola[klucz] = pole
            self.suwaki[klucz] = suwak
        self.uwaga = Q.QLabel()
        self.uwaga.setWordWrap(True)
        self.uwaga.setMinimumHeight(36)
        uklad.addWidget(self.uwaga)
        dol = Q.QHBoxLayout()
        uklad.addLayout(dol)
        self.cofnij = Q.QPushButton(tr('Przywróć pole'))
        self.wyczysc = Q.QPushButton(tr('Przywróć wszystko'))
        self.wyczysc.setToolTip(tr('Przywróć domyślne pismo we wszystkich polach tego stylu.'))
        self.cofnij.clicked.connect(self.przywroc_pole)
        self.wyczysc.clicked.connect(self.przywroc_wszystko)
        dol.addWidget(self.cofnij)
        dol.addWidget(self.wyczysc)
        dol.addStretch(1)
        anuluj = Q.QPushButton(tr('Anuluj'))
        anuluj.clicked.connect(self.reject)
        dol.addWidget(anuluj)
        zastosuj = Q.QPushButton(tr('Zastosuj'))
        zastosuj.setDefault(True)
        zastosuj.setProperty('studio_rola','glowny')
        zastosuj.clicked.connect(self.accept)
        dol.addWidget(zastosuj)
        self.grupa.currentIndexChanged.connect(self.wczytaj)
        self.kroj.currentIndexChanged.connect(self.zmien)
        self.tekst.textChanged.connect(self.pokaz)
        self.wczytaj()

    def przywroc_pole(self):
        self.dane.pop(self.grupa.currentData(), None)
        self.wczytaj()

    def przywroc_wszystko(self):
        self.dane.clear()
        self.wczytaj()

    def wczytaj(self, *_):
        self.wczytywanie = True
        try:
            u = self.dane.get(self.grupa.currentData(), DOMYSLNE)
            self.kroj.setCurrentIndex(self.kroj.findData(u['kroj']))
            for klucz, pole in self.pola.items():
                pole.setValue(u[klucz])
                self.suwaki[klucz].setValue(u[klucz])
        finally:
            self.wczytywanie = False
        self.pokaz()

    def zmien(self, *_):
        if self.wczytywanie:
            return
        grupa = self.grupa.currentData()
        u = {k: p.value() for k, p in self.pola.items()}
        u['kroj'] = self.kroj.currentData()
        self.dane[grupa] = u
        self.dane = ustawienia(self.dane, self.styl)
        self.pokaz()

    def pokaz(self, *_):
        grupa = self.grupa.currentData()
        rola = 'figura' if grupa == 'figura' and self.styl == 'plakat' else ROLE[grupa]
        self.lit.typografia = self.dane
        self.cofnij.setEnabled(grupa in self.dane)
        self.wyczysc.setEnabled(bool(self.dane))
        tekst = self.tekst.text().strip() or tr('Tekst próbny')
        kolor = '#34291f'
        try:
            w = self.lit.wlasny(self.styl, rola, tekst, 0, 0, 8, kolor)
            if w is None:
                w = wzorzec(self.lit, self.styl, rola, tekst, 8, kolor)
            x, y, szer, wys = w.obwiednia_mm
            # Zachowaj stałą skalę dla krótkich napisów, by zmiana szerokości była widoczna.
            pole = max(111., szer+6, (wys+3)*5)
            lewo, gora = x + (szer-pole)/2, y + (wys-pole/5)/2
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lewo} {gora} {pole} {pole/5}">'
                   f'{w.svg}</svg>')
            obraz = S.svg_na_obraz(svg, 1060, QtGui.QColor('#f6f1e7'))
            pix = QtGui.QPixmap.fromImage(obraz)
            self.probka.setPixmap(pix.scaled(490, 98, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
            if self.kroj.currentData() != 'szablon' and 'data-studio-kroj="szablon"' in w.svg:
                opis = 'Wybrany krój nie zawiera wszystkich znaków próbki. Użyto pisma szablonu.'
            else:
                opis = 'Ustawienia dotyczą wybranego stylu. Długie napisy dopasują się do szerokości pola.'
            self.uwaga.setText(tr(opis))
        except (ValueError, RuntimeError, OSError) as blad:
            self.probka.clear()
            self.uwaga.setText(tr('Próbka niedostępna: ')+str(blad)[:110])


def edytuj(panel):
    dialog = EdytorPisma(panel)
    try:
        if dialog.exec_():
            panel.pref.SetString('Typografia1_'+dialog.styl, json.dumps(dialog.dane))
            panel.probka_pisma()
            panel.zaplanuj_podglad()
    finally:
        dialog.deleteLater()
