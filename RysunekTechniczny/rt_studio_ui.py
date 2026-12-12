# SPDX-License-Identifier: MIT
"""STUDIO Precision 1.0 — wspólny język interfejsu dodatków FreeCAD.

Plik jest szablonem do skopiowania do innego modu (np. jako `ss_studio_ui.py`)
razem z `precision_tokens.json`. Nie zawiera logiki CAD. Zasady, nazwy ról
i wzorce układu opisuje STANDARD_STUDIO_UI.md.

Dlaczego osobny plik w każdym modzie: katalogi Mod FreeCAD są płaskie na
sys.path, więc wspólna nazwa modułu w dwóch dodatkach powodowałaby konflikt
wersji. Kopia z prefiksem modu jest przewidywalna i nie wymaga instalatora.
"""
from rt_jezyk import tr

try:
    from PySide import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg
except ImportError:  # poza FreeCAD (próby, podgląd) — czyste PySide6
    from PySide6 import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg

import rt_kaliber as K

WERSJA = '2.0.0'
TOKENY = K.TOKENY
MOTYWY = (('system', 'Jak FreeCAD'), ('light', 'Jasny'), ('dark', 'Ciemny'), ('contrast', 'Wysoki kontrast'))
Suwak = K.SuwakSkali


# ---------------------------------------------------------------- motyw

def paleta(motyw, modul=None):
    p = K.paleta(motyw, modul)
    return p, p['nazwa']


def _modul(akcent):
    """Zgodność wstecz: dawniej przekazywano kolor akcentu zamiast nazwy dodatku."""
    if akcent in TOKENY['module_themes']:
        return akcent
    return next((m for m, k in TOKENY['module'].items() if k == akcent), None)


def arkusz_stylow(motyw='system', gestosc='standard', akcent=None):
    """QSS ograniczony do drzewa widżetu z `studio_root=true` — nie zmienia FreeCAD.

    Wygląd pochodzi ze wspólnego `rt_kaliber.py` (STUDIO Precision 02).
    """
    return K.arkusz(motyw, gestosc, _modul(akcent))


# ---------------------------------------------------------------- podpowiedzi

class Podpowiedzi(C.QObject):
    """Globalny włącznik dymków dla jednego drzewa widżetów (nie dla całego FreeCAD).

    Filtr na QApplication przechwytuje tylko zdarzenia ToolTip widżetów
    leżących wewnątrz `korzen`; pozostałe okna FreeCAD działają bez zmian.
    """

    def __init__(self, korzen, wlaczone=True):
        super().__init__(korzen)
        self.korzen = korzen; self.wlaczone = wlaczone
        Q.QApplication.instance().installEventFilter(self)

    def eventFilter(self, obiekt, zdarzenie):
        if (not self.wlaczone and zdarzenie.type() == C.QEvent.ToolTip and isinstance(obiekt, Q.QWidget)
                and (obiekt is self.korzen or self.korzen.isAncestorOf(obiekt))):
            return True
        return False

    def odlacz(self):
        app = Q.QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)


# ---------------------------------------------------------------- komponenty

def rola(widzet, nazwa, **wlasciwosci):
    widzet.setProperty('studio_rola', nazwa)
    for k, v in wlasciwosci.items():
        widzet.setProperty(k, v)
    return widzet


def odswiez_styl(widzet):
    s = widzet.style(); s.unpolish(widzet); s.polish(widzet); widzet.update()


class Naglowek(Q.QFrame):
    """Tytuł modu, podtytuł i przyciski: podpowiedzi, motyw, menu narzędzi."""

    def __init__(self, tytul, podtytul, ikona=None, modul=None):
        super().__init__(); rola(self, 'naglowek'); self.modul = modul
        u = Q.QHBoxLayout(self); u.setContentsMargins(10, 8, 6, 8); u.setSpacing(10)
        self.znak = Q.QLabel()
        if modul:
            self.znak.setPixmap(K.znak_dodatku(modul, 28)); u.addWidget(self.znak)
        elif ikona:
            self.znak.setPixmap(G.QIcon(str(ikona)).pixmap(28, 28)); u.addWidget(self.znak)
        t = Q.QVBoxLayout(); t.setSpacing(0)
        self.tytul = rola(Q.QLabel(tr(tytul)), 'tytul'); self.podtytul = rola(Q.QLabel(tr(podtytul)), 'podtytul')
        self.podtytul.setWordWrap(True)
        t.addWidget(self.tytul); t.addWidget(self.podtytul); u.addLayout(t, 1)
        self.podpowiedzi = self._ikona('?', 'Dymki z opisem skutków ustawień (włącz/wyłącz)', True)
        self.motyw = self._ikona('◐', 'Motyw panelu: jak FreeCAD, jasny, ciemny, kontrastowy')
        self.menu = self._ikona('⋯', 'Wszystkie narzędzia i polecenia')
        for b in (self.podpowiedzi, self.motyw, self.menu):
            u.addWidget(b)
        self.odswiez()

    def odswiez(self, motyw='system'):
        """Znak i ikony zależą od jasności motywu — wołać po każdej zmianie motywu."""
        p = K.paleta(motyw, self.modul)
        if self.modul:
            self.znak.setPixmap(K.znak_dodatku(self.modul, 28, motyw))
        for b, nazwa in ((self.podpowiedzi, 'pomoc'), (self.motyw, 'motyw'), (self.menu, 'menu')):
            b.setIcon(K.ikona_interfejsu(nazwa, p['muted']))

    @staticmethod
    def _ikona(znak, opis, przelaczany=False):
        b = rola(Q.QToolButton(), 'ikona'); b.setText(tr(znak)); b.setToolTip(tr(opis)); b.setAccessibleName(tr(opis))
        b.setCheckable(przelaczany); b.setAutoRaise(True); b.setPopupMode(Q.QToolButton.InstantPopup)
        b.setToolButtonStyle(C.Qt.ToolButtonIconOnly); b.setIconSize(C.QSize(16, 16))
        return b


class Komunikat(Q.QLabel):
    def __init__(self, tekst=''):
        super().__init__(tr(tekst)); rola(self, 'komunikat', poziom='info'); self.setWordWrap(True)
        self.setTextInteractionFlags(C.Qt.TextSelectableByMouse)
        self.znak = K.ZnakStanu(self)   # kształt stanu: czytelny bez rozróżniania barw

    def ustaw(self, tekst, poziom='info'):
        self.setText(tr(tekst)); self.setProperty('poziom', poziom); odswiez_styl(self)


class Krok(Q.QFrame):
    """Zwijana karta kroku: numer, tytuł, streszczenie wyboru i treść."""
    przelaczono = C.Signal(bool)

    def __init__(self, numer, tytul, otwarty=True):
        super().__init__(); rola(self, 'karta', otwarta='true' if otwarty else 'false')
        u = Q.QVBoxLayout(self); u.setContentsMargins(8, 6, 8, 8); u.setSpacing(6)
        g = Q.QHBoxLayout(); g.setSpacing(8)
        self.numer = rola(Q.QLabel(str(numer)), 'numer')
        if numer in (None, ''):
            self.numer.hide()
        self.przycisk = rola(Q.QToolButton(), 'krok'); self.przycisk.setText(tr(tytul))
        self.przycisk.setToolButtonStyle(C.Qt.ToolButtonTextBesideIcon)
        self.przycisk.setArrowType(C.Qt.DownArrow if otwarty else C.Qt.RightArrow)
        self.przycisk.setCheckable(True); self.przycisk.setChecked(otwarty)
        self.streszczenie = rola(Q.QLabel(), 'streszczenie'); self.streszczenie.setAlignment(C.Qt.AlignRight | C.Qt.AlignVCenter)
        self.streszczenie.setSizePolicy(Q.QSizePolicy.Ignored, Q.QSizePolicy.Preferred)
        g.addWidget(self.numer); g.addWidget(self.przycisk); g.addWidget(self.streszczenie, 1); u.addLayout(g)
        self.tresc = Q.QWidget(); self.uklad = Q.QVBoxLayout(self.tresc); self.uklad.setContentsMargins(2, 0, 2, 0)
        self.uklad.setSpacing(6); u.addWidget(self.tresc); self.tresc.setVisible(otwarty)
        self.przycisk.toggled.connect(self._zmien)

    def _zmien(self, otwarty):
        self.tresc.setVisible(otwarty)
        self.przycisk.setArrowType(C.Qt.DownArrow if otwarty else C.Qt.RightArrow)
        self.setProperty('otwarta', 'true' if otwarty else 'false'); odswiez_styl(self)
        self.przelaczono.emit(otwarty)

    def otworz(self, v=True):
        self.przycisk.setChecked(v)

    def formularz(self):
        f = Q.QFormLayout(); f.setRowWrapPolicy(Q.QFormLayout.WrapLongRows)
        f.setFieldGrowthPolicy(Q.QFormLayout.AllNonFixedFieldsGrow); f.setHorizontalSpacing(10); f.setVerticalSpacing(6)
        self.uklad.addLayout(f); return f


class Segmenty(Q.QWidget):
    """Wybór jednej z kilku opcji (A4 | A3) — zamiast listy rozwijanej przy 2–4 wartościach."""
    zmieniono = C.Signal(object)

    def __init__(self, opcje, wartosc=None, wielokrotny=False):
        super().__init__()
        u = Q.QHBoxLayout(self); u.setContentsMargins(0, 0, 0, 0); u.setSpacing(0)
        self.grupa = Q.QButtonGroup(self); self.grupa.setExclusive(not wielokrotny); self.przyciski = {}
        for i, (k, n) in enumerate(opcje):
            b = rola(Q.QToolButton(), 'segment', pierwszy='true' if i == 0 else 'false',
                     ostatni='true' if i == len(opcje) - 1 else 'false')
            b.setText(tr(n)); b.setCheckable(True); b.setSizePolicy(Q.QSizePolicy.Expanding, Q.QSizePolicy.Fixed)
            self.grupa.addButton(b); self.przyciski[k] = b; u.addWidget(b)
            b.toggled.connect(lambda v, k=k: v and self.zmieniono.emit(k))
        if wartosc in self.przyciski:
            self.przyciski[wartosc].setChecked(True)

    def wartosc(self):
        return next((k for k, b in self.przyciski.items() if b.isChecked()), None)

    def ustaw(self, k):
        if k in self.przyciski:
            self.przyciski[k].setChecked(True)


def przelacznik(tekst, stan=False, opis=''):
    c = rola(Q.QCheckBox(tr(tekst)), 'przelacznik'); c.setChecked(stan)
    if opis:
        c.setToolTip(tr(opis))
    return c


class Kafel(Q.QToolButton):
    """Karta wyboru z miniaturą (np. styl rysunku)."""

    def __init__(self, klucz, tytul, podpis, obraz=None, rozmiar=(96, 67)):
        super().__init__(); rola(self, 'kafel'); self.klucz = klucz
        self.setCheckable(True); self.setToolButtonStyle(C.Qt.ToolButtonTextUnderIcon)
        self.setText(tr(tytul) + ('\n' + tr(podpis) if podpis else '')); self.setIconSize(C.QSize(*rozmiar))
        self.setSizePolicy(Q.QSizePolicy.Expanding, Q.QSizePolicy.Fixed); self.setMinimumWidth(rozmiar[0] + 8)
        # Miejsce na miniaturę i dwa wiersze podpisu — inaczej Qt przycina dolny wiersz.
        self.setMinimumHeight(rozmiar[1] + 2 * self.fontMetrics().lineSpacing() + 22)
        if obraz is not None:
            self.setIcon(G.QIcon(obraz))
        self.setAccessibleName(tr(tytul))


class SiatkaKafli(Q.QWidget):
    """Kafle w siatce dopasowanej do szerokości panelu (2–4 kolumny)."""
    wybrano = C.Signal(str)

    def __init__(self, kafle, kolumny_min=2):
        super().__init__(); self.kafle = list(kafle); self.kolumny_min = kolumny_min
        self.siatka = Q.QGridLayout(self); self.siatka.setContentsMargins(0, 0, 0, 0); self.siatka.setSpacing(6)
        self.grupa = Q.QButtonGroup(self); self.grupa.setExclusive(True)
        for k in self.kafle:
            self.grupa.addButton(k); k.clicked.connect(lambda _=False, k=k: self.wybrano.emit(k.klucz))
        self._kolumny = 0; self._rozloz(kolumny_min)

    def _rozloz(self, n):
        if n == self._kolumny:
            return
        self._kolumny = n
        for k in self.kafle:
            self.siatka.removeWidget(k)
        for i, k in enumerate(self.kafle):
            self.siatka.addWidget(k, i // n, i % n)

    def resizeEvent(self, e):
        szer = max(1, self.width())
        self._rozloz(max(self.kolumny_min, min(4, szer // 116)))
        super().resizeEvent(e)

    def ustaw(self, klucz):
        for k in self.kafle:
            k.setChecked(k.klucz == klucz)


class Podglad(Q.QLabel):
    """Podgląd obrazu z zachowaniem proporcji; dwuklik otwiera powiększenie."""
    powieksz = C.Signal()

    def __init__(self, wysokosc=230):
        super().__init__(); rola(self, 'podglad'); self.setAlignment(C.Qt.AlignCenter)
        self.setMinimumHeight(wysokosc); self.obraz = None
        self.setSizePolicy(Q.QSizePolicy.Expanding, Q.QSizePolicy.Fixed); self.setFixedHeight(wysokosc)

    def ustaw_obraz(self, obraz):
        self.obraz = obraz; self._odswiez()

    def ustaw_tekst(self, tekst):
        self.obraz = None; self.setPixmap(G.QPixmap()); self.setText(tekst)

    def _odswiez(self):
        if self.obraz is None or self.obraz.isNull():
            return
        r = self.devicePixelRatioF() if hasattr(self, 'devicePixelRatioF') else 1.
        pix = G.QPixmap.fromImage(self.obraz).scaled(int((self.width() - 8) * r), int((self.height() - 8) * r),
                                                     C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation)
        pix.setDevicePixelRatio(r); self.setPixmap(pix)

    def resizeEvent(self, e):
        super().resizeEvent(e); self._odswiez()

    def mouseDoubleClickEvent(self, e):
        self.powieksz.emit()


def svg_na_obraz(svg, szerokosc_px, tlo=C.Qt.white):
    r = QtSvg.QSvgRenderer(C.QByteArray(svg.encode('utf-8')))
    if not r.isValid():
        raise ValueError('Nieprawidłowy SVG podglądu.')
    vb = r.viewBoxF(); w = max(1., vb.width()); h = max(1., vb.height())
    obraz = G.QImage(int(szerokosc_px), max(1, int(szerokosc_px * h / w)), G.QImage.Format_ARGB32_Premultiplied)
    obraz.fill(tlo)
    p = G.QPainter(obraz); p.setRenderHint(G.QPainter.Antialiasing); p.setRenderHint(G.QPainter.SmoothPixmapTransform)
    try:
        r.render(p)
    finally:
        p.end()
    return obraz


class PasekAkcji(Q.QFrame):
    """Stały pasek u dołu panelu: jedna akcja główna, do dwóch pomocniczych."""

    def __init__(self):
        super().__init__(); rola(self, 'akcje')
        self.u = Q.QHBoxLayout(self); self.u.setContentsMargins(8, 8, 8, 8); self.u.setSpacing(6)

    def glowny(self, tekst, opis=''):
        b = rola(Q.QPushButton(tr(tekst)), 'glowny'); b.setToolTip(tr(opis)); self.u.addWidget(b, 2); return b

    def pomocniczy(self, tekst, opis=''):
        b = Q.QPushButton(tr(tekst)); b.setToolTip(tr(opis)); self.u.addWidget(b, 1); return b


def etykieta_sekcji(tekst):
    return rola(Q.QLabel(tr(tekst).upper()), 'sekcja')


def opis(tekst):
    l = rola(Q.QLabel(tr(tekst)), 'opis'); l.setWordWrap(True); return l


class OknoPodgladu(Q.QDialog):
    """Powiększony podgląd (np. planszy) z dopasowaniem do okna."""

    def __init__(self, rodzic, obraz, tytul='Podgląd'):
        super().__init__(rodzic); self.setWindowTitle(tr(tytul)); self.resize(1000, 760)
        u = Q.QVBoxLayout(self); obszar = Q.QScrollArea(); obszar.setWidgetResizable(True); u.addWidget(obszar)
        l = Q.QLabel(); l.setAlignment(C.Qt.AlignCenter); l.setPixmap(G.QPixmap.fromImage(obraz)); obszar.setWidget(l)
        b = Q.QDialogButtonBox(Q.QDialogButtonBox.Close); b.rejected.connect(self.reject); u.addWidget(b)
