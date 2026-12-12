"""Natywny edytor Qt. Preferencje zmieniamy dopiero po zatwierdzeniu."""
from rt_jezyk import tr
import json
from PySide import QtCore, QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q=QtGui
from rt_styl_plakatu import DOMYSLNE, LISTY, ZAKRESY, ustawienia


class Edytor(Q.QDialog):
    def __init__(self, rodzic, dane):
        super().__init__(rodzic)
        self.setWindowTitle(tr('TechDraw Studio · Opracowanie plakatu'))
        self.resize(610,570)
        self.pola={}
        self.grupy={}
        uklad=Q.QVBoxLayout(self)
        self.karty=Q.QTabWidget()
        uklad.addWidget(self.karty)
        self.karta('Model', 'Automat korzysta z materiału i palety papieru. Wybierz kolorowy model w panelu plakatu. Pióro pozostaje monochromatyczne.')
        self.lista('tryb','Tryb')
        self.lista('paleta','Paleta modelu')
        self.dodaj('wlasna_barwa','Zastąp pierwszy kolor palety',Q.QCheckBox())
        self.barwa('barwa_modelu','Kolor modelu')
        self.barwa('kolor','Kolor główny')
        self.barwa('akcent','Drugi kolor części')
        for k,n in [('kat','Kierunek światła'),('wysokosc','Wysokość światła'),('cien','Siła cienia'),('polysk','Połysk'),('jasnosc','Jasność'),('krycie','Krycie'),('kontur','Grubość konturu')]:
            self.suwak(k,n)
        self.karta('Oprawa','Wyłączony model kolorowy pozostawia rysunek liniowy. Oprawę możesz też wyłączyć niezależnie.')
        self.lista('motyw','Narożniki')
        self.lista('rama','Rama')
        self.barwa('tusz','Kolor ramy i kart')
        self.suwak('grubosc','Grubość ramy')
        for k,n in [('ornament','Ozdobnik pod tytułem'),('roza','Róża wiatrów'),('pieczec','Pieczęć'),('winieta','Przyciemnione brzegi'),('plamy','Plamy papieru')]:
            self.dodaj(k,n,Q.QCheckBox())
        from rt_papier_qt import Papier
        self.papier=Papier()
        self.karty.addTab(self.papier,tr('Papier'))
        self.papier.strefy.toggled.connect(self.odswiez)
        self.karta('Tekst','Własne pola zastępują dolne dane lub spis części. Podgląd pozwala sprawdzić, czy treść mieści się na arkuszu.')
        self.lista('pola','Dolny pas')
        self.lista('liczba','Liczba pól')
        self.lista('obrys','Obramowanie')
        self.suwak('pismo','Wielkość pisma')
        self.zakladki=Q.QTabWidget()
        self.form.addRow(self.zakladki)
        for nr in '123':
            strona=Q.QWidget()
            self.zakladki.addTab(strona,tr('Pole ')+nr)
            pion=Q.QVBoxLayout(strona)
            t=Q.QLineEdit()
            t.setPlaceholderText(tr('Nagłówek'))
            t.setMaxLength(60)
            e=Q.QPlainTextEdit()
            e.setPlaceholderText(tr('Treść do 600 znaków. Enter rozpoczyna nowy akapit.'))
            pion.addWidget(t)
            pion.addWidget(e)
            self.pola['tytul'+nr]=t
            self.pola['tekst'+nr]=e
        dol=Q.QHBoxLayout()
        uklad.addLayout(dol)
        for nazwa,akcja in [('Przywróć ustawienia',lambda:self.wczytaj({})),('Anuluj',self.reject),('Zastosuj',self.zatwierdz)]:
            if nazwa=='Anuluj':
                dol.addStretch()
            b=Q.QPushButton(tr(nazwa))
            b.setAutoDefault(False)
            b.clicked.connect(akcja)
            dol.addWidget(b)
        for k in ('tryb','paleta','pola','liczba','rama'):
            self.pola[k].currentIndexChanged.connect(self.odswiez)
        self.pola['wlasna_barwa'].toggled.connect(self.odswiez)
        self.wczytaj(dane)

    def karta(self,nazwa,opis):
        strona=Q.QWidget()
        self.karty.addTab(strona,tr(nazwa))
        self.form=Q.QFormLayout(strona)
        pomoc=Q.QLabel(tr(opis))
        pomoc.setWordWrap(True)
        self.form.addRow(pomoc)

    def dodaj(self,k,n,pole,grupa=None):
        self.pola[k]=pole
        self.grupy[k]=grupa or pole
        self.form.addRow(tr(n),self.grupy[k])

    def lista(self,k,n):
        pole=Q.QComboBox()
        for kod in LISTY[k]: pole.addItem(tr(kod),kod)
        self.dodaj(k,n,pole)

    def suwak(self,k,n):
        a,b,_=ZAKRESY[k]
        pole=Q.QSpinBox()
        pole.setRange(a,b)
        pole.setSuffix('°' if k in ('kat','wysokosc') else ' %')
        suwak=Q.QSlider(QtCore.Qt.Horizontal)
        suwak.setRange(a,b)
        pole.valueChanged.connect(suwak.setValue)
        suwak.valueChanged.connect(pole.setValue)
        grupa=Q.QWidget()
        poziom=Q.QHBoxLayout(grupa)
        poziom.setContentsMargins(0,0,0,0)
        poziom.addWidget(suwak)
        poziom.addWidget(pole)
        self.dodaj(k,n,pole,grupa)

    def barwa(self,k,n):
        pole=Q.QPushButton()
        def wybierz():
            kolor=Q.QColorDialog.getColor(QtGui.QColor(pole.text()),self,tr(n))
            if kolor.isValid():
                self.ustaw_barwe(pole,kolor.name())
        pole.clicked.connect(wybierz)
        self.dodaj(k,n,pole)

    def ustaw_barwe(self,pole,kod):
        pole.setText(kod)
        probka=QtGui.QPixmap(26,16)
        probka.fill(QtGui.QColor(kod))
        pole.setIcon(QtGui.QIcon(probka))

    def wczytaj(self,dane):
        for k,v in ustawienia(dane).items():
            if k=='podklad':
                self.papier.wczytaj(v)
                continue
            p=self.pola[k]
            if k in LISTY: p.setCurrentIndex(p.findData(v))
            elif k in ZAKRESY: p.setValue(v)
            elif isinstance(v,bool): p.setChecked(v)
            elif k.startswith('tekst'): p.setPlainText(v)
            elif k.startswith('tytul'): p.setText(v)
            else: self.ustaw_barwe(p,v)
        self.odswiez()

    def odswiez(self,*_):
        tryb=self.pola['tryb'].currentData()
        reczny=tryb=='Ręczny'
        for k in ('kat','wysokosc','cien','polysk','jasnosc','krycie','kontur','paleta'):
            self.grupy[k].setEnabled(reczny)
        zastap=self.pola['wlasna_barwa'].isChecked()
        self.grupy['wlasna_barwa'].setEnabled(tryb!='Wyłączony')
        self.grupy['barwa_modelu'].setEnabled(tryb!='Wyłączony' and zastap)
        wlasna=reczny and self.pola['paleta'].currentData()=='Własna'
        self.grupy['kolor'].setEnabled(wlasna and not zastap)
        self.grupy['akcent'].setEnabled(wlasna)
        wlasne=self.pola['pola'].currentData()=='Własne pola'
        for k in ('liczba','obrys','pismo'):
            self.grupy[k].setEnabled(wlasne)
        self.zakladki.setEnabled(wlasne)
        for i in range(3):
            self.zakladki.setTabEnabled(i,i<int(self.pola['liczba'].currentData()))
        for k in ('motyw','rama','grubosc','winieta','plamy','ornament','roza','pieczec'):
            zastapione=k in ('motyw','rama','grubosc') and self.papier.strefy.isChecked()
            self.grupy[k].setEnabled(tryb!='Wyłączony' and not zastapione)

    def dane(self):
        wynik={}
        for k,p in self.pola.items():
            if k in LISTY: v=p.currentData()
            elif k in ZAKRESY: v=p.value()
            elif isinstance(DOMYSLNE[k],bool): v=p.isChecked()
            elif k.startswith('tekst'): v=p.toPlainText()
            else: v=p.text()
            wynik[k]=v
        from rt_podklad import DOMYSLNY
        papier=self.papier.dane()
        wynik['podklad']=papier if papier!=DOMYSLNY else {}
        return wynik

    def zatwierdz(self):
        if any(len(self.pola['tekst'+i].toPlainText())>600 for i in '123'):
            Q.QMessageBox.warning(self,tr('Tekst'),tr('Każde pole mieści do 600 znaków.'))
            return
        self.accept()


def edytuj(panel):
    dialog=Edytor(panel,panel.stylizacja)
    if dialog.exec_():
        panel.stylizacja=dialog.dane()
        panel.pref.SetString('StylizacjaPlakatu1',json.dumps(panel.stylizacja))
        panel.odswiez_barwe()
        panel.zaplanuj_podglad()
