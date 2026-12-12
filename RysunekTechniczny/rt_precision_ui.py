# SPDX-License-Identifier: MIT
"""STUDIO Precision 0.2 — nakładka na istniejące panele, bez logiki CAD."""
import json
import unicodedata
from pathlib import Path
try:
    from PySide import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg
except ImportError:
    try:
        from PySide6 import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg
    except ImportError:
        from PySide2 import QtCore as C, QtGui as G, QtWidgets as Q, QtSvg

DANE = json.loads(Path(__file__).with_name('precision_tokens.json').read_text(encoding='utf-8'))
WERSJA = '0.3.0'


def tlumacz(pl, en):
    # Surface Studio zachowuje własny wybór języka; nowe napisy mają PL/EN.
    jezyk = str(C.QSettings('SurfaceStudio','Panel').value('jezyk','') or '') if __package__ else ''
    polski = jezyk == 'pl' if jezyk else C.QLocale().language() == C.QLocale.Polish
    return pl if polski else en


class PreferencjeQt:
    def __init__(self, nazwa): self.dane=C.QSettings('SurfaceStudio',nazwa)
    def GetString(self,k,d): return str(self.dane.value(k,d))
    def SetString(self,k,v): self.dane.setValue(k,v)
    def GetInt(self,k,d):
        try: return int(self.dane.value(k,d))
        except (ValueError,TypeError): return d
    def SetInt(self,k,v): self.dane.setValue(k,v)



def klucz(tekst):
    return ''.join(c for c in unicodedata.normalize('NFKD', tekst.casefold().replace('ł', 'l')) if not unicodedata.combining(c))


def ikona(nazwa, kolor, rozmiar=28):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{kolor}" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round">'
           f'<path d="{DANE["icons"][nazwa]}"/></svg>')
    r = QtSvg.QSvgRenderer(C.QByteArray(svg.encode('utf-8')))
    obraz = G.QPixmap(2*rozmiar, 2*rozmiar)
    obraz.setDevicePixelRatio(2.0)
    obraz.fill(C.Qt.transparent)
    p = G.QPainter(obraz)
    try:
        r.render(p)
    finally:
        p.end()
    return G.QIcon(obraz)


def paleta(motyw):
    if motyw == 'system':
        motyw = 'dark' if Q.QApplication.palette().color(G.QPalette.Window).lightness() < 128 else 'light'
    return DANE['themes'][motyw]


def styl(p, gestosc):
    h = DANE['density'][gestosc]['control'] - 10
    return f'''
QDialog,QDockWidget,QScrollArea {{ background: {p['panel']}; color: {p['ink']}; }}
QWidget {{ color: {p['ink']}; }}
QFrame[studio_role="header"] {{ background: {p['raised']}; border: 1px solid {p['line']}; border-radius: 6px; }}
QLabel[studio_role="title"] {{ font-weight: 700; font-size: 15px; }}
QLabel[studio_role="muted"] {{ color: {p['muted']}; }}
QLabel[studio_role="status"] {{ background: {p['raised']}; border: 1px solid {p['line']}; padding: 6px; border-radius: 4px; }}
QGroupBox {{ border: 1px solid {p['line']}; border-radius: 5px; margin-top: 12px; padding: 7px 5px 5px 5px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 7px; padding: 0 4px; font-weight: 600; }}
QLineEdit,QComboBox,QAbstractSpinBox {{ background: {p['base']}; border: 1px solid {p['line']}; border-radius: 4px; min-height: {h}px; padding: 2px 5px; selection-background-color: {p['primary']}; selection-color: {p['on']}; }}
QPushButton,QToolButton {{ background: {p['raised']}; border: 1px solid {p['line']}; border-radius: 5px; min-height: {h}px; padding: 3px 7px; }}
QPushButton:hover,QToolButton:hover,QLineEdit:focus,QAbstractSpinBox:focus,QComboBox:focus {{ border: 1px solid {p['accent']}; }}
QPushButton:checked,QToolButton:checked {{ background: {p['primary']}; color: {p['on']}; border-color: {p['accent']}; }}
QPushButton[studio_role="primary"] {{ background: {p['primary']}; color: {p['on']}; font-weight: 700; }}
QPushButton:disabled,QToolButton:disabled,QAbstractSpinBox:disabled,QComboBox:disabled {{ color: {p['muted']}; background: {p['base']}; }}
QListView,QTableView,QTextEdit,QPlainTextEdit {{ background: {p['base']}; border: 1px solid {p['line']}; alternate-background-color: {p['panel']}; selection-background-color: {p['primary']}; selection-color: {p['on']}; }}
QListWidget::item {{ border: 1px solid transparent; border-radius: 5px; }}
QListWidget::item:selected {{ border-color: {p['accent']}; background: {p['primary']}; color: {p['on']}; }}
QSlider::groove:horizontal {{ height: 4px; border-radius: 2px; background: {p['line']}; }}
QSlider::handle:horizontal {{ width: 14px; margin: -5px 0; border-radius: 7px; background: {p['accent']}; }}
QSlider::handle:horizontal:disabled {{ background: {p['muted']}; }}
QProgressBar {{ border: 1px solid {p['line']}; border-radius: 4px; background: {p['base']}; text-align: center; }}
QProgressBar::chunk {{ background: {p['ok']}; border-radius: 3px; }}
QTabBar::tab {{ background: {p['raised']}; padding: 6px; border-bottom: 2px solid {p['line']}; }}
QTabBar::tab:selected {{ border-bottom-color: {p['accent']}; font-weight: 600; }}
QHeaderView::section {{ background: {p['raised']}; border: 1px solid {p['line']}; padding: 4px; }}
'''


class Precision:
    def __init__(self, panel, uklad, pref, modul, podtytul, glowny, status):
        self.panel, self.uklad, self.pref, self.modul = panel, uklad, pref, modul
        self.glowny = glowny
        self.glowny.setProperty('studio_role', 'primary')
        # Tylko poprzedni, lokalny zielony styl głównego przycisku Surface.
        if glowny.objectName() == 'SurfaceStudioGlowny':
            glowny.setStyleSheet('')
        status.setProperty('studio_role', 'status')
        self.ramka = Q.QFrame()
        self.ramka.setProperty('studio_role', 'header')
        v = Q.QVBoxLayout(self.ramka)
        w = Q.QHBoxLayout(); v.addLayout(w)
        self.znak = Q.QLabel(); w.addWidget(self.znak)
        tekst = Q.QVBoxLayout(); w.addLayout(tekst, 1)
        nazwa = Q.QLabel(('Surface' if modul == 'surface' else 'TechDraw') + ' Studio')
        nazwa.setProperty('studio_role', 'title'); tekst.addWidget(nazwa)
        opis = Q.QLabel(podtytul); opis.setWordWrap(True); opis.setProperty('studio_role', 'muted'); tekst.addWidget(opis)
        w = Q.QHBoxLayout(); v.addLayout(w)
        self.motyw = Q.QComboBox(); self.gestosc = Q.QComboBox()
        for kod, pl, en in [('system','Systemowy','System'),('light','Jasny','Light'),('dark','Ciemny','Dark'),('contrast','Kontrastowy','Contrast')]:
            self.motyw.addItem(tlumacz(pl,en),kod)
        for kod,pl,en in [('standard','Standardowy','Standard'),('compact','Kompaktowy','Compact')]:
            self.gestosc.addItem(tlumacz(pl,en),kod)
        self.motyw.setAccessibleName(tlumacz('Motyw interfejsu','Interface theme'))
        self.gestosc.setAccessibleName(tlumacz('Gęstość interfejsu','Interface density'))
        self.motyw.setCurrentIndex(max(0,self.motyw.findData(pref.GetString('PrecisionMotyw','system'))))
        self.gestosc.setCurrentIndex(max(0,self.gestosc.findData(pref.GetString('PrecisionGestosc','standard'))))
        w.addWidget(self.motyw,1); w.addWidget(self.gestosc,1)
        uklad.insertWidget(0,self.ramka)
        self.motyw.currentIndexChanged.connect(self.odswiez)
        self.gestosc.currentIndexChanged.connect(self.odswiez)
        self.odswiez()

    def odswiez(self,*_):
        motyw,gestosc = self.motyw.currentData(),self.gestosc.currentData()
        p = paleta(motyw)
        self.pref.SetString('PrecisionMotyw',motyw); self.pref.SetString('PrecisionGestosc',gestosc)
        k = G.QPalette(self.panel.palette())
        for rola,token in [('Window','panel'),('WindowText','ink'),('Base','base'),('AlternateBase','raised'),('Text','ink'),('Button','raised'),('ButtonText','ink'),('Highlight','primary'),('HighlightedText','on'),('ToolTipBase','raised'),('ToolTipText','ink')]:
            k.setColor(getattr(G.QPalette,rola),G.QColor(p[token]))
        self.panel.setPalette(k); self.panel.setStyleSheet(styl(p,gestosc))
        self.uklad.setSpacing(6 if gestosc == 'compact' else 10)
        self.uklad.setContentsMargins(*( (6,6,6,6) if gestosc == 'compact' else (10,10,10,10) ))
        kolor = DANE['module'][self.modul] if G.QColor(p['base']).lightness() < 128 else p['accent']
        self.znak.setPixmap(ikona(self.modul,kolor).pixmap(28,28))
        self.glowny.setIcon(ikona('check',p['on'],20))
        if hasattr(self.panel,'ostrzezenia'):
            self.panel.ostrzezenia.setStyleSheet('color: '+p['warn'])


class SynchronizacjaSuwaka(C.QObject):
    """Zachowuje natywne pole jako jedyne źródło wartości i zakresu."""
    def __init__(self, pole, suwak, kroki):
        super().__init__(suwak)
        self.pole, self.suwak, self.kroki = pole, suwak, kroki
        pole.installEventFilter(self)
        suwak.installEventFilter(self)
        pole.valueChanged.connect(self.odczytaj)
        suwak.valueChanged.connect(self.zapisz)
        self.odczytaj()

    def odczytaj(self, *_):
        p, s = self.pole, self.suwak
        a, b = p.minimum(), p.maximum()
        n = max(1, min(self.kroki, int(b-a))) if isinstance(p,Q.QSpinBox) else self.kroki
        poprzednie = s.blockSignals(True)
        try:
            s.setRange(0,n)
            s.setValue(round((p.value()-a)/(b-a)*n) if b>a else 0)
        finally:
            s.blockSignals(poprzednie)
        s.setEnabled(p.isEnabled() and b>a)
        s.setVisible(not p.isHidden())

    def zapisz(self, wartosc):
        p,s = self.pole,self.suwak
        if p.isEnabled() and p.maximum()>p.minimum() and s.maximum()>0:
            v=p.minimum()+(p.maximum()-p.minimum())*wartosc/s.maximum()
            p.setValue(round(v) if isinstance(p,Q.QSpinBox) else v)
        self.odczytaj()

    def eventFilter(self, obiekt, zdarzenie):
        if obiekt is self.pole and zdarzenie.type() in (C.QEvent.EnabledChange,C.QEvent.Show,C.QEvent.Hide):
            self.odczytaj()
        elif obiekt is self.suwak and zdarzenie.type() in (C.QEvent.MouseButtonPress,C.QEvent.KeyPress,C.QEvent.Wheel):
            self.odczytaj()
        return False


def suwak_pola(formularz, pole, nazwa, kroki=1000):
    """Suwak nie zmienia wpisu w polu; przeciąganie zatwierdzane przy zwolnieniu."""
    r,_=formularz.getWidgetPosition(pole)
    if r<0 or pole.minimum()>=pole.maximum() or kroki<1: return None
    if getattr(pole,'_precision_suwak',None) is not None: return pole._precision_suwak
    suwak=Q.QSlider(C.Qt.Horizontal); suwak.setTracking(False)
    suwak.setAccessibleName(nazwa); suwak.setToolTip(nazwa)
    formularz.insertRow(r+1,suwak)
    pole._precision_suwak=suwak
    suwak._precision_sync=SynchronizacjaSuwaka(pole,suwak,kroki)
    return suwak

def odczytaj_id(pref, nazwa):
    try: dane=json.loads(pref.GetString(nazwa,'[]'))
    except (ValueError,TypeError): return []
    if not isinstance(dane,list): return []
    return list(dict.fromkeys(x for x in dane if isinstance(x,str) and x))[:30]


def wpisz_id(pref,nazwa,dane):
    pref.SetString(nazwa,json.dumps(list(dict.fromkeys(dane))[:30],ensure_ascii=False))


def pasujace_polecenia(grupy,dostepne,tekst,tryb,ulubione,ostatnie):
    obecne=set(dostepne); szukane=klucz(tekst).split(); wynik={}
    for grupa,pozycje in grupy:
        for ident,nazwa in pozycje:
            if ident in obecne and all(s in klucz(grupa+' '+nazwa+' '+ident) for s in szukane):
                wynik.setdefault(ident,nazwa)
    kolejnosc=ulubione if tryb=='fav' else ostatnie if tryb=='recent' else wynik
    return [(i,wynik[i]) for i in kolejnosc if i in wynik]

def techniczny(panel, pref, grupy, dostepne):
    if hasattr(panel,'precision'): return
    layout=panel.uklad
    # Zapamiętaj istniejące grupy przed dodaniem nagłówka. Nie twórz ponownie kontrolek CAD.
    strony={0:[],1:[],2:[],3:[]}
    for i in range(layout.count()):
        w=layout.itemAt(i).widget()
        if isinstance(w,Q.QGroupBox):
            t=w.title()
            nr=2 if t.startswith('1.') or t.startswith('Wygląd') else 1 if t in ('Wymiarowanie','Gwinty i osie') else 3 if t in ('Dane wykonawcze i kontrola','Eksport') else 0
            strony[nr].append(w)
        elif w is panel.opis_stylu: strony[2].append(w)
        elif w is panel.podglad_ukladu or (isinstance(w,Q.QLabel) and w.text()=='Podgląd rozmieszczenia'):
            strony[0].append(w)
    panel.precision=Precision(panel,layout,pref,'tech','Dokumentacja • rzuty • wymiary',panel.glowny,panel.status)
    # Wyszukiwanie i ulubione: identyfikatory poleceń, nie tekst etykiet.
    szukaj=Q.QLineEdit(); szukaj.setPlaceholderText('Szukaj polecenia…'); szukaj.setAccessibleName('Szukaj polecenia')
    lista=Q.QComboBox(); lista.setAccessibleName('Wyniki wyszukiwania poleceń')
    tryb=Q.QComboBox()
    for kod,nazwa in [('all','Wszystkie'),('fav','Ulubione'),('recent','Ostatnio uruchamiane')]: tryb.addItem(nazwa,kod)
    gwiazda=Q.QToolButton(); gwiazda.setCheckable(True); gwiazda.setText('★'); gwiazda.setAccessibleName('Dodaj lub usuń z ulubionych')
    wykonaj=Q.QPushButton('Uruchom'); w=Q.QHBoxLayout(); w.addWidget(lista,1); w.addWidget(gwiazda); w.addWidget(wykonaj)
    layout.insertWidget(1,szukaj); layout.insertWidget(2,tryb); layout.insertLayout(3,w)
    ulubione=odczytaj_id(pref,'PrecisionUlubione'); ostatnie=odczytaj_id(pref,'PrecisionOstatnie')
    def stan(*_):
        ident=lista.currentData(); aktywny=bool(ident and ident in set(dostepne()))
        wykonaj.setEnabled(aktywny); gwiazda.setEnabled(aktywny)
        gwiazda.setChecked(aktywny and ident in ulubione)
    def filtr(*_):
        ident=lista.currentData(); poprzednie=lista.blockSignals(True)
        try:
            lista.clear()
            for i,n in pasujace_polecenia(grupy,dostepne(),szukaj.text(),tryb.currentData(),ulubione,ostatnie): lista.addItem(n,i)
            if lista.findData(ident)>=0: lista.setCurrentIndex(lista.findData(ident))
        finally: lista.blockSignals(poprzednie)
        stan()
    def ulubione_zmien(*_):
        ident=lista.currentData()
        if ident not in set(dostepne()): filtr(); return
        if ident in ulubione: ulubione.remove(ident)
        else: ulubione.insert(0,ident); del ulubione[30:]
        wpisz_id(pref,'PrecisionUlubione',ulubione); filtr()
    def uruchom(*_):
        ident=lista.currentData()
        if not ident or ident not in set(dostepne()): filtr(); return
        panel.polecenie(ident)
        ostatnie[:]=[ident]+[i for i in ostatnie if i!=ident][:29]
        wpisz_id(pref,'PrecisionOstatnie',ostatnie); filtr()
    szukaj.textChanged.connect(filtr); tryb.currentIndexChanged.connect(filtr)
    lista.currentIndexChanged.connect(stan); gwiazda.clicked.connect(ulubione_zmien)
    wykonaj.clicked.connect(uruchom); szukaj.returnPressed.connect(lista.setFocus); filtr()
    zakladki=Q.QTabBar(); zakladki.setUsesScrollButtons(True); zakladki.setExpanding(False)
    for n in ('Arkusz','Wymiary','Wygląd','Kontrola'): zakladki.addTab(n)
    layout.insertWidget(4,zakladki)
    def wybierz(i):
        for nr,widety in strony.items():
            for w in widety: w.setVisible(nr==i)
        pref.SetInt('PrecisionKarta',i)
    zakladki.currentChanged.connect(wybierz)
    i=max(0,min(3,pref.GetInt('PrecisionKarta',0))); zakladki.setCurrentIndex(i); wybierz(i)
    panel.precision.zakladki=zakladki; panel.precision.szukaj=szukaj; panel.precision.lista=lista; panel.precision.tryb_polecen=tryb; panel.precision.ulubione=gwiazda
    for nazwa in ('rezerwa','odstep','ciecie'):
        pole=getattr(panel,nazwa,None)
        if pole is not None:
            for formularz in panel.findChildren(Q.QFormLayout):
                if formularz.getWidgetPosition(pole)[0]>=0:
                    etykieta=formularz.labelForField(pole)
                    suwak_pola(formularz,pole,etykieta.text() if etykieta is not None else nazwa); break


def surface(panel,pref):
    if hasattr(panel,'precision'): return
    layout=panel.layout(); kol=layout.itemAt(0).layout(); gal=kol.itemAt(0).layout(); prawa=kol.itemAt(1).layout()
    panel.precision=Precision(panel,layout,pref,'surface',tlumacz('Struktury powierzchni • reliefy','Surface textures • reliefs'),panel.start,panel.status)
    r=Q.QHBoxLayout(); r.addWidget(Q.QLabel(tlumacz('Miniatury','Thumbnails')))
    rozmiar=Q.QSlider(C.Qt.Horizontal); rozmiar.setRange(52,100); rozmiar.setAccessibleName(tlumacz('Rozmiar miniatur','Thumbnail size')); r.addWidget(rozmiar,1)
    liczba=Q.QLabel(); r.addWidget(liczba); gal.insertLayout(3,r)
    def zmien(v):
        panel.lista.setIconSize(C.QSize(v,v)); panel.lista.setGridSize(C.QSize(v+48,v+34)); pref.SetInt('PrecisionMiniatury',v)
    rozmiar.valueChanged.connect(zmien); v=max(52,min(100,pref.GetInt('PrecisionMiniatury',76))); rozmiar.setValue(v); zmien(v)
    def policz(*_): liczba.setText(str(panel.lista.count()))
    model=panel.lista.model(); model.rowsInserted.connect(policz); model.rowsRemoved.connect(policz); model.modelReset.connect(policz); policz()
    skocz=Q.QComboBox(); skocz.addItem(tlumacz('Przejdź do parametrów…','Go to parameters…'))
    cele=[panel.pola['podzialka'],panel.kat_zeba,panel.drugi,panel.strefy_tabela,panel.profil]
    for pl,en in [('Relief','Relief'),('Moletowanie','Knurling'),('Mieszanie wzorów','Pattern blending'),('Obszary i maski','Regions and masks'),('Druk i obliczenia','Printing and computation')]: skocz.addItem(tlumacz(pl,en))
    scroll=next(prawa.itemAt(i).widget() for i in range(prawa.count()) if isinstance(prawa.itemAt(i).widget(),Q.QScrollArea))
    prawa.insertWidget(prawa.indexOf(scroll),skocz)
    def skok(i):
        if i>0: scroll.ensureWidgetVisible(cele[i-1],8,12)
    skocz.activated.connect(skok)
    for pole,pl,en in [(panel.pola['podzialka'],'Podziałka','Pitch'),(panel.pola['amplituda'],'Wysokość reliefu','Relief height'),(panel.kat_zeba,'Kąt zęba','Tooth angle'),(panel.mieszanie,'Udział wzoru','Pattern share')]:
        suwak_pola(panel.formularz,pole,tlumacz(pl,en))
    # Rozdziel długi dolny pasek; nie zastępuj żadnego przycisku ani połączenia.
    akcje=next(layout.itemAt(i).layout() for i in range(layout.count()) if layout.itemAt(i).layout() is not None and layout.itemAt(i).layout().indexOf(panel.start)>=0)
    drugi=Q.QHBoxLayout()
    for w in (panel.podpowiedzi,panel.zestawy_przycisk,panel.opcje):
        akcje.removeWidget(w); drugi.addWidget(w)
    drugi.addStretch(1); layout.addLayout(drugi)
    panel.precision.rozmiar=rozmiar
    schemat=Q.QLabel(); schemat.setAlignment(C.Qt.AlignCenter)
    schemat.setToolTip(tlumacz('Schemat wymiarów, nie render wyniku CAD.','Dimension diagram, not a CAD result.'))
    r,_=panel.formularz.getWidgetPosition(panel.pola['podzialka']); panel.formularz.insertRow(r,schemat)
    def rysuj(*_):
        p=paleta(panel.precision.motyw.currentData()); a=p['accent']; k=p['muted']; tusz=p['ink']
        P=panel.pola['podzialka'].value(); h=panel.pola['amplituda'].value()
        # Zarys poglądowy: nie przedstawia rzeczywistej funkcji aktualnego wzoru.
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="84" viewBox="0 0 240 84"><path d="M12 66H25L50 35L75 66H105L130 35L155 66H185" fill="none" stroke="{k}" stroke-width="1.5"/><g stroke="{a}" fill="none"><path d="M50 33V14M130 33V14M50 20H130M55 17L50 20L55 23M125 17L130 20L125 23M158 35H182M158 66H182M177 35V66M174 40L177 35L180 40M174 61L177 66L180 61"/></g><g font-family="sans-serif" font-size="11" fill="{tusz}"><text x="90" y="12" text-anchor="middle">P {P:.2f} mm</text><text x="183" y="54">{h:.2f}</text><text x="183" y="66">mm</text></g></svg>'
        renderer=QtSvg.QSvgRenderer(C.QByteArray(svg.encode('utf-8'))); pix=G.QPixmap(480,168); pix.setDevicePixelRatio(2); pix.fill(C.Qt.transparent)
        painter=G.QPainter(pix)
        try: renderer.render(painter)
        finally: painter.end()
        schemat.setPixmap(pix); schemat.setAccessibleName(tlumacz('Podziałka i wysokość reliefu','Pitch and relief height')+f': {P:.2f}, {h:.2f} mm')
    panel.pola['podzialka'].valueChanged.connect(rysuj); panel.pola['amplituda'].valueChanged.connect(rysuj)
    panel.precision.motyw.currentIndexChanged.connect(rysuj); rysuj()


def struktury(panel,pref,zadanie):
    if hasattr(panel,'precision'): return
    layout=panel.layout(); i=layout.indexOf(panel.formularz)
    layout.removeWidget(panel.formularz); scroll=Q.QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(panel.formularz); layout.insertWidget(i,scroll,1)
    panel.precision=Precision(panel,layout,pref,'surface',tlumacz('Struktury przestrzenne • 3MF','Spatial structures • 3MF'),panel.generuj,panel.info)
    def suwaki(*_):
        for kl,pole in panel.ep.items():
            if kl in ('podzialka','szerokosc','luz','grubosc'):
                etykieta=panel.fp.labelForField(pole)
                suwak_pola(panel.fp,pole,etykieta.text() if etykieta is not None else kl)
    # Ostrzegaj przed wstawieniem/eksportem poprzedniej geometrii po edycji parametrów.
    zgodnosc=Q.QLabel(); zgodnosc.setWordWrap(True); zgodnosc.setTextFormat(C.Qt.PlainText)
    layout.insertWidget(layout.indexOf(panel.info),zgodnosc)
    def sprawdz(*_):
        wolny=panel.proces is None
        if panel.gotowy is None:
            zgodnosc.setText(tlumacz('Nie wygenerowano jeszcze wyniku.','No generated result yet.'))
            panel.wstaw.setEnabled(False); panel.eksport.setEnabled(False); return
        try:
            r=panel.rodzaj.currentData(); plaska=r in ('plytka','prostopadloscian')
            aktualne=zadanie(r,{k:w.value() for k,w in panel.ew.items()},{k:w.value() for k,w in panel.ep.items()},
                profil=panel.profil.currentData() if plaska else 'y',paleta=panel.kolory,
                kat=panel.kat.value() if plaska else 0.,cale=panel.cale.isChecked() if plaska else False,
                faza=tuple(e.value() for e in panel.faza) if plaska else (0.,0.),limit=panel.limit.value())
            zgodny=aktualne==panel.dane_gotowe
        except (ValueError,TypeError,KeyError): zgodny=False
        try: dokument=panel.dokument() is not None
        except Exception: dokument=False
        panel.wstaw.setEnabled(wolny and zgodny and dokument)
        panel.eksport.setEnabled(wolny and zgodny)
        if not zgodny:
            komunikat=tlumacz('Parametry zmieniono. Wygeneruj ponownie, aby wstawić lub wyeksportować.','Settings changed. Generate again before insert or export.')
        elif not dokument:
            komunikat=tlumacz('Wynik aktualny. Dokument zamknięty; dostępny jest tylko eksport.','Result is current. Document closed; only export is available.')
        else:
            komunikat=tlumacz('Wynik odpowiada ustawieniom.','Result matches settings.')
        zgodnosc.setText(komunikat)
    def odtworz(*_):
        suwaki()
        for pole in (*panel.ew.values(),*panel.ep.values()): pole.valueChanged.connect(sprawdz)
        sprawdz()
    odtworz(); panel.rodzaj.currentIndexChanged.connect(odtworz)
    for sygnal in (panel.profil.currentIndexChanged,panel.kat.valueChanged,panel.cale.toggled,panel.limit.valueChanged,
                  *(p.valueChanged for p in panel.faza),*(b.clicked for b in panel.przyciski),
                  panel.generuj.clicked,panel.anuluj.clicked,panel.timer.timeout): sygnal.connect(sprawdz)
    panel.precision.zgodnosc=zgodnosc
    # Kontrola zamknięcia dokumentu również wtedy, gdy proces nie pracuje.
    zegar=C.QTimer(panel); zegar.setInterval(350)
    zegar.timeout.connect(lambda: sprawdz() if panel.isVisible() else None); zegar.start()
    panel.precision.zegar_zgodnosci=zegar
    panel.podglad.setMinimumHeight(190)
    # Dwa rzędy zamiast czterech przycisków w jednym; oryginalny stan enabled pozostaje.
    akcje=next(layout.itemAt(i).layout() for i in range(layout.count()) if layout.itemAt(i).layout() is not None and layout.itemAt(i).layout().indexOf(panel.generuj)>=0)
    w=Q.QHBoxLayout()
    for b in (panel.wstaw,panel.eksport): akcje.removeWidget(b); w.addWidget(b)
    layout.addLayout(w)
