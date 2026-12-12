# SPDX-License-Identifier: MIT
"""STUDIO Precision 02 „Kaliber” — wspólny wygląd dodatków rodziny STUDIO.

Ten plik jest BAJTOWO IDENTYCZNY w każdym dodatku (TechDraw Studio:
`rt_kaliber.py`, Surface Studio: `kaliber.py`). Zawiera tylko wygląd:
tokeny, arkusz stylów, czcionki, suwak z podziałką, znak dodatku i znak
stanu. Nie zawiera logiki CAD ani układu paneli.

Dlaczego kopia pod różnymi nazwami: katalogi Mod FreeCADa trafiają płasko
na sys.path, więc wspólna nazwa modułu w dwóch dodatkach dawałaby konflikt
wersji. Zgodność kopii pilnuje test sumy kontrolnej w obu dodatkach.
"""
import json
from pathlib import Path

try:
    from PySide import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg
except ImportError:  # poza FreeCADem (testy, podgląd)
    try:
        from PySide6 import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg
    except ImportError:
        from PySide2 import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg

WERSJA = '2.0.0'
TOKENY = json.loads(Path(__file__).with_name('precision_tokens.json').read_text(encoding='utf-8'))
KATALOG_CZCIONEK = Path(__file__).with_name('czcionki')
PISMO = "'IBM Plex Sans', 'Segoe UI', 'Noto Sans', sans-serif"
PISMO_LICZB = "'IBM Plex Mono', Consolas, 'DejaVu Sans Mono', monospace"

# Ostatnio zastosowana paleta. Suwaki i znaki stanu rysują się sami
# (QPainter), więc muszą znać kolory bez pytania arkusza stylów.
AKTUALNA = {}
_czcionki = []


# ---------------------------------------------------------------- tokeny

def zaladuj_czcionki():
    """Rejestruje dołączone czcionki raz na sesję; brak plików nie jest błędem."""
    if _czcionki or Q.QApplication.instance() is None:
        return bool(_czcionki and _czcionki[0])
    pliki = sorted(KATALOG_CZCIONEK.glob('*.ttf')) if KATALOG_CZCIONEK.is_dir() else []
    wynik = [G.QFontDatabase.addApplicationFont(str(p)) for p in pliki]
    _czcionki.append(any(w >= 0 for w in wynik))
    return _czcionki[0]


def nazwa_motywu(motyw):
    """'system' i nieznane nazwy rozstrzygamy według jasności okna FreeCADa."""
    if motyw in TOKENY['themes']:
        return motyw
    app = Q.QApplication.instance()
    jasnosc = app.palette().color(G.QPalette.Window).lightness() if app else 255
    return 'dark' if jasnosc < 128 else 'light'


def mieszaj(kolor, cel, udzial):
    a, b = G.QColor(kolor), G.QColor(cel)
    s = [round(x + (y - x) * udzial) for x, y in ((a.red(), b.red()), (a.green(), b.green()), (a.blue(), b.blue()))]
    return '#{:02x}{:02x}{:02x}'.format(*s)


def paleta(motyw, modul=None):
    """Kolory motywu; z modułem akcent i przycisk główny przyjmują barwę dodatku."""
    nazwa = nazwa_motywu(motyw)
    p = dict(TOKENY['themes'][nazwa])
    if modul in TOKENY['module_themes']:
        p['accent'] = p['primary'] = TOKENY['module_themes'][modul][nazwa]
    p['tint'] = mieszaj(p['accent'], p['base'], 0.86 if nazwa == 'light' else 0.74)
    p['nazwa'] = nazwa
    return p


# ---------------------------------------------------------------- arkusz stylów

def arkusz(motyw='system', gestosc='standard', modul=None, korzen='QWidget[studio_root="true"]'):
    """QSS ograniczony do drzewa `korzen` — nie zmienia wyglądu FreeCADa ani innych dodatków."""
    zaladuj_czcionki()
    p = paleta(motyw, modul)
    AKTUALNA.clear(); AKTUALNA.update(p)
    d = TOKENY['density'][gestosc if gestosc in TOKENY['density'] else 'standard']
    m = TOKENY['metrics']
    wymiary = dict(h=d['control'] - 8, pismo=d['font'], r1=m['radius_field'], r2=m['radius'], r3=m['radius_card'])
    R = korzen
    return _SZABLON.replace('$R', R).format(P=PISMO, PL=PISMO_LICZB, **p, **wymiary)


# Role z obu słowników: TechDraw (`studio_rola`) i Surface (`studio_role`).
_SZABLON = '''
$R, $R QWidget {{ font-family: {P}; font-size: {pismo}px; color: {ink}; }}
$R {{ background: {panel}; }}
$R QScrollArea, $R QScrollArea > QWidget > QWidget, $R QWidget#SurfaceStudioTresc {{ background: {panel}; border: none; }}
$R QFrame[studio_rola="naglowek"], $R QFrame[studio_role="header"] {{ background: {raised}; border: none; border-bottom: 1px solid {line}; }}
$R QLabel[studio_rola="tytul"], $R QLabel[studio_role="title"] {{ font-size: 15px; font-weight: 600; }}
$R QLabel[studio_rola="podtytul"], $R QLabel[studio_rola="opis"], $R QLabel[studio_role="muted"] {{ color: {muted}; }}
$R QLabel[studio_rola="streszczenie"] {{ color: {faint}; }}
$R QLabel[studio_rola="sekcja"] {{ color: {faint}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
$R QLabel[studio_role="section"] {{ font-weight: 600; }}
$R QFrame[studio_rola="karta"] {{ background: {raised}; border: 1px solid {line}; border-radius: {r3}px; }}
$R QFrame[studio_rola="karta"][otwarta="true"] {{ border-color: {field}; }}
$R QToolButton[studio_rola="krok"] {{ background: transparent; border: none; font-weight: 600; text-align: left; padding: 4px 2px; }}
$R QLabel[studio_rola="numer"] {{ background: {accent}; color: {on}; border-radius: 10px; min-width: 20px; max-width: 20px; min-height: 20px; max-height: 20px; font-family: {PL}; font-weight: 600; qproperty-alignment: AlignCenter; }}

$R QLineEdit, $R QComboBox, $R QAbstractSpinBox {{ background: {base}; color: {ink}; border: 1px solid {field}; border-radius: {r1}px; min-height: {h}px; padding: 1px 6px; selection-background-color: {accent}; selection-color: {on}; }}
$R QAbstractSpinBox {{ font-family: {PL}; font-weight: 500; }}
$R QLineEdit:focus, $R QComboBox:focus, $R QAbstractSpinBox:focus {{ border: 2px solid {accent}; padding: 0px 5px; }}
$R QLineEdit:disabled, $R QComboBox:disabled, $R QAbstractSpinBox:disabled {{ color: {faint}; background: {sunken}; border-color: {line}; }}
$R QComboBox QAbstractItemView {{ background: {base}; color: {ink}; border: 1px solid {line}; selection-background-color: {tint}; selection-color: {ink}; }}

$R QPushButton, $R QToolButton[studio_rola="przycisk"] {{ background: {base}; color: {ink}; border: 1px solid {field}; border-radius: {r2}px; min-height: {h}px; padding: 2px 12px; }}
$R QPushButton:hover, $R QToolButton[studio_rola="przycisk"]:hover {{ background: {raised}; border-color: {accent}; }}
$R QPushButton:pressed {{ background: {sunken}; }}
$R QPushButton:focus {{ border: 1px solid {accent}; }}
$R QPushButton:checked {{ background: {tint}; border-color: {accent}; }}
$R QPushButton[studio_rola="glowny"], $R QPushButton[studio_role="primary"] {{ background: {accent}; color: {on}; border: 1px solid {accent}; font-weight: 600; min-height: {h}px; padding: 3px 14px; }}
$R QPushButton[studio_rola="glowny"]:hover, $R QPushButton[studio_role="primary"]:hover {{ border-color: {ink}; }}
$R QPushButton:disabled, $R QPushButton[studio_rola="glowny"]:disabled, $R QPushButton[studio_role="primary"]:disabled {{ color: {faint}; background: {sunken}; border-color: {line}; }}

$R QToolButton {{ background: transparent; color: {ink}; border: 1px solid transparent; border-radius: {r2}px; padding: 2px 6px; }}
$R QToolButton:hover {{ background: {base}; border-color: {line}; }}
$R QToolButton[studio_rola="segment"] {{ background: {base}; color: {muted}; border: 1px solid {field}; border-radius: 0px; min-height: {h}px; padding: 1px 8px; }}
$R QToolButton[studio_rola="segment"]:checked {{ background: {tint}; color: {ink}; border-color: {accent}; font-weight: 600; }}
$R QToolButton[studio_rola="segment"][pierwszy="true"] {{ border-top-left-radius: {r1}px; border-bottom-left-radius: {r1}px; }}
$R QToolButton[studio_rola="segment"][ostatni="true"] {{ border-top-right-radius: {r1}px; border-bottom-right-radius: {r1}px; }}
$R QToolButton[studio_rola="opcja"], $R QToolButton[studio_role="opcja"] {{ background: {base}; color: {muted}; border: 1px solid {field}; border-radius: {r1}px; min-height: {h}px; padding: 2px 6px; }}
$R QToolButton[studio_rola="opcja"]:checked, $R QToolButton[studio_role="opcja"]:checked {{ background: {tint}; color: {ink}; border-color: {accent}; font-weight: 600; }}
$R QToolButton[studio_rola="kafel"] {{ background: {base}; border: 1px solid {line}; border-radius: {r2}px; padding: 4px 4px 6px 4px; }}
$R QToolButton[studio_rola="kafel"]:hover {{ border-color: {field}; }}
$R QToolButton[studio_rola="kafel"]:checked {{ border: 2px solid {accent}; background: {tint}; font-weight: 600; }}
$R QToolButton[studio_rola="ikona"], $R QToolButton[studio_role="ikona"] {{ background: transparent; color: {muted}; border: 1px solid transparent; border-radius: {r2}px; min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; padding: 0px; }}
$R QToolButton[studio_rola="ikona"]:hover, $R QToolButton[studio_role="ikona"]:hover {{ background: {base}; border-color: {line}; }}
$R QToolButton[studio_rola="ikona"]:checked, $R QToolButton[studio_role="ikona"]:checked {{ background: {tint}; border-color: {tint}; color: {ink}; }}
$R QToolButton[studio_rola="ikona"]::menu-indicator, $R QToolButton[studio_role="ikona"]::menu-indicator {{ image: none; width: 0px; }}

$R QTabBar {{ qproperty-drawBase: 0; }}
$R QTabBar::tab {{ background: transparent; color: {muted}; padding: 6px 10px; border: none; border-bottom: 2px solid {line}; }}
$R QTabBar::tab:hover {{ color: {ink}; }}
$R QTabBar::tab:selected {{ color: {ink}; border-bottom: 2px solid {accent}; font-weight: 600; }}

$R QListView, $R QListWidget, $R QTableView, $R QTreeView, $R QTextEdit, $R QPlainTextEdit {{ background: {base}; border: 1px solid {line}; border-radius: {r2}px; alternate-background-color: {raised}; selection-background-color: {tint}; selection-color: {ink}; }}
$R QListView::item, $R QListWidget::item {{ border: 1px solid transparent; border-radius: {r2}px; padding: 2px; }}
$R QListView::item:hover, $R QListWidget::item:hover {{ background: {raised}; }}
$R QListView::item:selected, $R QListWidget::item:selected {{ background: {tint}; color: {ink}; border: 1px solid {accent}; }}
$R QHeaderView::section {{ background: {raised}; color: {muted}; border: none; border-bottom: 1px solid {line}; padding: 4px 6px; font-weight: 600; }}

$R QCheckBox, $R QRadioButton {{ spacing: 8px; background: transparent; }}
$R QCheckBox[studio_rola="przelacznik"]::indicator {{ width: 30px; height: 16px; border-radius: 8px; background: {sunken}; border: 1px solid {field}; }}
$R QCheckBox[studio_rola="przelacznik"]::indicator:checked {{ background: {accent}; border-color: {accent}; }}

$R QLabel[studio_rola="komunikat"], $R QLabel[studio_role="status"] {{ background: {raised}; border: 1px solid {line}; border-radius: {r2}px; padding: 7px 10px 7px 30px; }}
$R QLabel[studio_rola="komunikat"][poziom="ok"], $R QLabel[studio_role="status"][poziom="ok"] {{ border-color: {ok}; }}
$R QLabel[studio_rola="komunikat"][poziom="ostrzezenie"], $R QLabel[studio_role="status"][poziom="ostrzezenie"] {{ border-color: {warn}; }}
$R QLabel[studio_rola="komunikat"][poziom="blad"], $R QLabel[studio_role="status"][poziom="blad"] {{ border-color: {error}; }}
$R QFrame[studio_rola="akcje"], $R QWidget#SurfaceStudioDol {{ background: {raised}; border: none; border-top: 1px solid {line}; }}
$R QLabel[studio_rola="podglad"] {{ background: {canvas2}; border: 1px solid {line}; border-radius: {r2}px; }}

$R QGroupBox {{ background: transparent; border: none; border-top: 1px solid {line}; border-radius: 0px; margin-top: 14px; padding: 12px 0px 0px 0px; }}
$R QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top left; left: 0px; padding: 0px 8px 0px 0px; color: {faint}; font-size: 11px; font-weight: 600; background: {panel}; }}

$R QSlider {{ background: transparent; }}
$R QSlider::groove:horizontal {{ height: 2px; background: {field}; }}
$R QSlider::sub-page:horizontal {{ background: {accent}; }}
$R QSlider::handle:horizontal {{ width: 7px; margin: -6px 0px; border-radius: 1px; background: {accent}; border: 1px solid {base}; }}
$R QProgressBar {{ border: none; border-radius: 2px; background: {line}; text-align: center; color: {ink}; min-height: 22px; }}
$R QProgressBar::chunk {{ background: {accent}; }}
$R QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0px; }}
$R QScrollBar::handle:vertical {{ background: {line}; border-radius: 4px; min-height: 32px; margin: 2px; }}
$R QScrollBar::handle:vertical:hover {{ background: {field}; }}
$R QScrollBar::add-line:vertical, $R QScrollBar::sub-line:vertical {{ height: 0px; }}
$R QScrollBar::add-page:vertical, $R QScrollBar::sub-page:vertical {{ background: transparent; }}
$R QToolTip {{ background: {raised}; color: {ink}; border: 1px solid {line}; padding: 4px; }}
'''


# ---------------------------------------------------------------- suwak z podziałką

class SuwakSkali(Q.QSlider):
    """Suwak z podziałką noniusza: wskaźnik nad skalą, dokładna wartość obok w polu.

    Rysujemy go sami, bo QSS nie rysuje podziałki. Przeciąganie szanuje
    `tracking` — przy wyłączonym wartość zatwierdza się po zwolnieniu.
    """

    def __init__(self, *argumenty):
        orientacja = argumenty[0] if argumenty and not isinstance(argumenty[0], Q.QWidget) else C.Qt.Horizontal
        rodzic = argumenty[-1] if argumenty and isinstance(argumenty[-1], Q.QWidget) else None
        super().__init__(orientacja, rodzic)
        self.setMinimumHeight(18)

    def sizeHint(self):
        return C.QSize(super().sizeHint().width(), 18)

    def _x(self, pozycja):
        zakres = max(1, self.maximum() - self.minimum())
        return 5 + (self.width() - 10) * (pozycja - self.minimum()) / zakres

    def paintEvent(self, zdarzenie):
        k = AKTUALNA or paleta('system')
        aktywny = self.isEnabled()
        m = G.QPainter(self)
        try:
            m.setRenderHint(G.QPainter.Antialiasing)
            szer, x = self.width() - 10, self._x(self.sliderPosition())
            m.fillRect(C.QRectF(5, 5, szer, 2), G.QColor(k['field']))
            m.fillRect(C.QRectF(5, 5, x - 5, 2), G.QColor(k['accent'] if aktywny else k['faint']))
            for i in range(21):
                dlugosc = 5 if i % 10 == 0 else (3 if i % 2 == 0 else 2)
                m.fillRect(C.QRectF(5 + szer * i / 20 - 0.5, 10, 1, dlugosc), G.QColor(k['scale']))
            m.setPen(G.QPen(G.QColor(k['base']), 1))
            m.setBrush(G.QColor(k['accent'] if aktywny else k['faint']))
            m.drawRoundedRect(C.QRectF(x - 3.5, 0.5, 7, 11), 1.5, 1.5)
            if self.hasFocus():
                m.setPen(G.QPen(G.QColor(k['accent']), 1)); m.setBrush(C.Qt.NoBrush)
                m.drawRoundedRect(C.QRectF(x - 5.5, -0.5, 11, 13), 2, 2)
        finally:
            m.end()

    def _pozycja(self, x):
        udzial = min(max((x - 5) / max(1, self.width() - 10), 0.0), 1.0)
        return round(self.minimum() + udzial * (self.maximum() - self.minimum()))

    def mousePressEvent(self, e):
        if e.button() != C.Qt.LeftButton or not self.isEnabled():
            return super().mousePressEvent(e)
        self.setSliderDown(True); self.setSliderPosition(self._pozycja(e.pos().x())); e.accept()

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self.setSliderPosition(self._pozycja(e.pos().x())); e.accept()

    def mouseReleaseEvent(self, e):
        if self.isSliderDown():
            self.setSliderPosition(self._pozycja(e.pos().x())); self.setSliderDown(False); e.accept()


# ---------------------------------------------------------------- znak dodatku

# Płytka ze ściętym narożem — faza jako podpis rodziny STUDIO.
PLYTKA = 'M8 0 H36 L48 12 V40 A8 8 0 0 1 40 48 H8 A8 8 0 0 1 0 40 V8 A8 8 0 0 1 8 0 Z'
ZNAKI = {
    'surface': '<g fill="none" stroke="{k}" stroke-width="3" stroke-linecap="square">'
               '<path d="M12 28 L28 12 M12 36 L36 12 M20 36 L36 20 M12 20 L28 36 M12 12 L36 36 M20 12 L36 28"/>'
               '<rect x="12" y="12" width="24" height="24" stroke-width="2.5"/></g>',
    # Arkusz z tabliczką i linią wymiarową — rysunek techniczny czytelny także w 16 px.
    'tech': '<g fill="none" stroke="{k}" stroke-linejoin="round"><rect x="10" y="9" width="28" height="30" stroke-width="3"/>'
            '<path d="M24 31 H38 M24 31 V39" stroke-width="2.5"/><path d="M16 15 V24 M32 15 V24 M16 19.5 H32" stroke-width="2.25"/></g>',
    'thread': '<g fill="none" stroke="{k}" stroke-linejoin="round"><path d="M16.5 11 H31.5 L39 24 L31.5 37 H16.5 L9 24 Z" stroke-width="3"/>'
              '<circle cx="24" cy="24" r="6" stroke-width="3"/><path d="M33.5 24 A9.5 9.5 0 1 1 24 14.5" stroke-width="1.75"/></g>',
    'color': '<g stroke="{k}" stroke-width="2" stroke-linejoin="round"><path d="M24 10 L37 17.5 L24 25 L11 17.5 Z" fill="{k}"/>'
             '<path d="M11 17.5 L24 25 V39 L11 31.5 Z" fill="{k}" fill-opacity="0.6"/>'
             '<path d="M24 25 L37 17.5 V31.5 L24 39 Z" fill="{k}" fill-opacity="0.25"/></g>',
}


def svg_znaku(modul, motyw='light'):
    nazwa = nazwa_motywu(motyw)
    tlo = TOKENY['module_themes'][modul]['dark' if nazwa == 'dark' else 'light']
    kreska = '#0d0f12' if nazwa == 'dark' else '#ffffff'
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="{}" fill="{}"/>{}</svg>'
            .format(PLYTKA, tlo, ZNAKI[modul].format(k=kreska)))


def znak_dodatku(modul, rozmiar=28, motyw='system'):
    """QPixmap znaku dodatku w podwójnej rozdzielczości (ostry na HiDPI)."""
    renderer = QtSvg.QSvgRenderer(C.QByteArray(svg_znaku(modul, motyw).encode('utf-8')))
    mapa = G.QPixmap(2 * rozmiar, 2 * rozmiar); mapa.fill(C.Qt.transparent)
    m = G.QPainter(mapa)
    try:
        renderer.render(m)
    finally:
        m.end()
    mapa.setDevicePixelRatio(2.0)
    return mapa


# ---------------------------------------------------------------- ikony nagłówka

IKONY_INTERFEJSU = {
    'pomoc': '<circle cx="12" cy="12" r="8.25"/><path d="M9.5 9.5 A2.5 2.5 0 1 1 12 12 V13.5"/><path d="M12 16.5 V17"/>',
    'motyw': '<circle cx="12" cy="12" r="8.25"/><path d="M12 3.75 A8.25 8.25 0 0 1 12 20.25 Z" fill="{k}"/>',
    'menu': '<path d="M5.5 12 H6.5 M11.5 12 H12.5 M17.5 12 H18.5" stroke-width="2.5"/>',
}


def ikona_interfejsu(nazwa, kolor, rozmiar=16):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{k}" stroke-width="1.5" '
           'stroke-linecap="round" stroke-linejoin="round">' + IKONY_INTERFEJSU[nazwa] + '</svg>').format(k=kolor)
    renderer = QtSvg.QSvgRenderer(C.QByteArray(svg.encode('utf-8')))
    mapa = G.QPixmap(2 * rozmiar, 2 * rozmiar); mapa.fill(C.Qt.transparent)
    m = G.QPainter(mapa)
    try:
        renderer.render(m)
    finally:
        m.end()
    mapa.setDevicePixelRatio(2.0)
    return G.QIcon(mapa)


# ---------------------------------------------------------------- znak stanu

class ZnakStanu(Q.QWidget):
    """Kształt stanu w lewym polu komunikatu — czytelny także bez rozróżniania barw.

    Poziom bierzemy z właściwości `poziom` etykiety-rodzica: info ○, ok ●,
    ostrzezenie ▲, blad ■.
    """

    def __init__(self, etykieta):
        super().__init__(etykieta)
        self.setFixedSize(16, 16); self.setAttribute(C.Qt.WA_TransparentForMouseEvents)
        etykieta.installEventFilter(self)
        self._ustaw()

    def _ustaw(self):
        e = self.parentWidget()
        y = 9 if e.height() > 40 else max(0, (e.height() - 16) // 2)
        self.move(9, y)

    def eventFilter(self, obiekt, zdarzenie):
        if zdarzenie.type() in (C.QEvent.Resize, C.QEvent.DynamicPropertyChange):
            self._ustaw(); self.update()
        return False

    def paintEvent(self, zdarzenie):
        k = AKTUALNA or paleta('system')
        poziom = str(self.parentWidget().property('poziom') or 'info')
        m = G.QPainter(self)
        try:
            m.setRenderHint(G.QPainter.Antialiasing)
            if poziom == 'ok':
                m.setPen(C.Qt.NoPen); m.setBrush(G.QColor(k['ok'])); m.drawEllipse(C.QRectF(2, 2, 12, 12))
            elif poziom == 'ostrzezenie':
                m.setPen(C.Qt.NoPen); m.setBrush(G.QColor(k['warnfill']))
                m.drawPolygon(G.QPolygonF([C.QPointF(8, 1.5), C.QPointF(15, 14.5), C.QPointF(1, 14.5)]))
                m.fillRect(C.QRectF(7.25, 6, 1.5, 4.5), G.QColor('#16191e')); m.fillRect(C.QRectF(7.25, 11.5, 1.5, 1.5), G.QColor('#16191e'))
            elif poziom == 'blad':
                m.setPen(C.Qt.NoPen); m.setBrush(G.QColor(k['error'])); m.drawRoundedRect(C.QRectF(1.5, 1.5, 13, 13), 1.5, 1.5)
                m.setPen(G.QPen(G.QColor(k['base']), 1.75))
                m.drawLine(C.QPointF(5, 5), C.QPointF(11, 11)); m.drawLine(C.QPointF(11, 5), C.QPointF(5, 11))
            else:
                m.setPen(G.QPen(G.QColor(k['muted']), 1.5)); m.drawEllipse(C.QRectF(2, 2, 12, 12))
                m.drawLine(C.QPointF(8, 7), C.QPointF(8, 11.5)); m.drawPoint(C.QPointF(8, 4.9))
        finally:
            m.end()
