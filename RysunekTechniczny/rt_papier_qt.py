"""Wspólna próbka papieru dla arkusza i plakatu."""
from rt_jezyk import tr
from PySide import QtCore, QtGui, QtSvg
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q=QtGui
from rt_podklad import SIATKI,BARWY,ZESTAWY,DOMYSLNY,ustawienia_papieru,svg_siatki


class Papier(Q.QWidget):
    def __init__(self,plakat=True):
        super().__init__()
        self.plakat=plakat
        self.pola={}
        self.etykiety={}
        f=Q.QFormLayout(self)
        self.probka=Q.QLabel()
        self.probka.setAlignment(QtCore.Qt.AlignCenter)
        f.addRow(self.probka)
        if plakat:
            wzor=Q.QPushButton(tr('Ustaw wzorzec z narożnikami L i kratką 5 mm'))
            wzor.clicked.connect(lambda *_: self.wczytaj(dict(typ='5',strefy=True,sila=70)))
            f.addRow(wzor)
        def pole(k,n,w):
            self.pola[k]=w
            f.addRow(tr(n),w)
            self.etykiety[k]=f.labelForField(w)
            return w
        self.typ=pole('typ','Siatka',Q.QComboBox())
        for klucz,n in SIATKI.items():
            self.typ.addItem(tr(n),klucz)
        zestaw=Q.QComboBox()
        zestaw.addItem(tr('Wybierz zestaw…'),None)
        for kod in ZESTAWY: zestaw.addItem(tr(kod),kod)
        f.addRow(tr('Gotowe barwy'),zestaw)
        def wybierz(i):
            if i>0:
                for k,v in zip(BARWY,ZESTAWY[zestaw.itemData(i)]):
                    self.barwa(k,v)
                zestaw.setCurrentIndex(0)
                self.odswiez()
        zestaw.currentIndexChanged.connect(wybierz)
        if plakat:
            self.strefy=pole('strefy','Ramka jak we wzorcu',Q.QCheckBox(tr('Strefy i narożniki L')))
            self.strefy.setToolTip(tr('Zastępuje ramę z zakładki Oprawa. Znaczniki dochodzą do krawędzi papieru.'))
            self.strefy.toggled.connect(self.odswiez)
            obs=pole('obszar','Zasięg',Q.QComboBox())
            for kod in ['Cały arkusz','W ramce','Tylko ilustracje']: obs.addItem(tr(kod),kod)
        czysty=pole('czysty','Tło',Q.QCheckBox(tr('Jednolity papier pod siatką')))
        czysty.toggled.connect(self.odswiez)
        for k,n in zip(BARWY,('Papier','Linie 1 mm','Linie 5 mm','Linie 10 mm','Ramka strefowa')):
            if not plakat and k=='obramowanie':
                continue
            b=pole(k,n,Q.QPushButton())
            b.clicked.connect(lambda _,klucz=k:self.wybierz_kolor(klucz))
        for k,n,a,b in [('sila','Krycie siatki',0,100),('grubosc','Grubość linii',40,200)]:
            w=pole(k,n,Q.QSpinBox())
            w.setRange(a,b)
            w.setSuffix(' %')
            w.valueChanged.connect(self.odswiez)
        self.typ.currentIndexChanged.connect(self.odswiez)
        self.wczytaj({})

    def barwa(self,k,kod):
        if k not in self.pola: return
        probka=QtGui.QPixmap(46,14)
        probka.fill(QtGui.QColor(kod))
        self.pola[k].setIcon(QtGui.QIcon(probka))
        self.pola[k].setIconSize(probka.size())
        self.pola[k].setText(kod)

    def wybierz_kolor(self,k):
        kolor=Q.QColorDialog.getColor(QtGui.QColor(self.pola[k].text()),self,tr('Wybierz kolor'))
        if kolor.isValid():
            self.barwa(k,kolor.name())
            self.odswiez()

    def wczytaj(self,dane):
        self.blokada=True
        for k,v in ustawienia_papieru(dane).items():
            if k not in self.pola: continue
            pole=self.pola[k]
            if k in BARWY: self.barwa(k,v)
            elif k=='typ': pole.setCurrentIndex(pole.findData(v))
            elif k=='obszar': pole.setCurrentIndex(pole.findData(v))
            elif type(v)==bool: pole.setChecked(v)
            else: pole.setValue(v)
        self.blokada=False
        self.odswiez()

    def dane(self):
        wynik={}
        for k,pole in self.pola.items():
            if k in BARWY: v=pole.text()
            elif k=='typ': v=pole.currentData()
            elif k=='obszar': v=pole.currentData()
            elif type(DOMYSLNY[k])==bool: v=pole.isChecked()
            else: v=pole.value()
            wynik[k]=v
        return wynik

    def odswiez(self,*_):
        if getattr(self,'blokada',True): return
        u=self.dane()
        t=u['typ']
        for k,aktywny in [('drobna',t=='1'),('posrednia',t in ('5','1','punkty','izo')),
                          ('glowna',t in ('10','1')),('kartka',u['czysty'] and t!='brak'),
                          ('obramowanie',u.get('strefy',False)),('obszar',t!='brak'),
                          ('czysty',t!='brak'),('grubosc',t!='brak'),('sila',t!='brak')]:
            if k in self.pola:
                self.pola[k].setEnabled(aktywny)
                self.etykiety[k].setEnabled(aktywny)
        tlo=u['kartka'] if u['czysty'] and t!='brak' else '#ffffff'
        obraz=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 15"><rect width="90" height="15" fill="{tlo}"/>'
        obraz+=svg_siatki(90,15,t,(0,0,0,0),(0,0),u)
        if u.get('strefy'):
            obraz+=f'<path fill="{u["obramowanie"]}" d="M0 0H10V5H5V10H0Z"/>'
        r=QtSvg.QSvgRenderer(QtCore.QByteArray((obraz+'</svg>').encode()))
        pix=QtGui.QPixmap(432,72)
        pix.fill(QtCore.Qt.transparent)
        malarz=QtGui.QPainter(pix)
        r.render(malarz)
        malarz.end()
        self.probka.setPixmap(pix)


def edytuj_arkusz(panel):
    import json
    okno=Q.QDialog(panel)
    okno.setWindowTitle(tr('TechDraw Studio · Papier i siatka arkusza'))
    pion=Q.QVBoxLayout(okno)
    karta=Papier(False)
    pion.addWidget(karta)
    u=ustawienia_papieru(panel.barwy_siatki)
    u['typ']=panel.siatka.currentData()
    karta.wczytaj(u)
    przyciski=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel)
    przyciski.accepted.connect(okno.accept)
    przyciski.rejected.connect(okno.reject)
    pion.addWidget(przyciski)
    if okno.exec_():
        dane=karta.dane()
        panel.barwy_siatki=json.dumps(dane,separators=(',',':'))
        panel.pref.SetString('BarwySiatki1',panel.barwy_siatki)
        panel.siatka.setCurrentIndex(panel.siatka.findData(dane['typ']))
        panel.zmieniono_podklad()
