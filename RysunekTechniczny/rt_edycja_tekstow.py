"""Edycja tekstów rzeczywiście wygenerowanej planszy, bez zmiany arkusza CAD."""
from rt_jezyk import tr
from PySide import QtCore, QtWidgets as Q


def edytuj(rodzic, styl, wynik, opcje):
    dialog=Q.QDialog(rodzic)
    dialog.setWindowTitle(tr('Teksty planszy — ')+styl.capitalize())
    dialog.resize(640, 590)
    u=Q.QVBoxLayout(dialog)
    info=Q.QLabel(tr('Edytujesz treść bieżącej planszy. Puste pole przywraca wartość automatyczną, „-” ukrywa napis. Wymiary i geometria arkusza wykonawczego pozostają bez zmian.'))
    info.setWordWrap(True); u.addWidget(info)
    karty=Q.QTabWidget(); u.addWidget(karty,1)
    pola={}; pierwotne={}

    def karta(nazwa, pozycje):
        obszar=Q.QScrollArea(); obszar.setWidgetResizable(True)
        w=Q.QWidget(); f=Q.QFormLayout(w); obszar.setWidget(w); karty.addTab(obszar,tr(nazwa))
        for klucz, etykieta, wielowiersz in pozycje:
            wartosc=wynik.teksty.get(klucz,'')
            if not wartosc and opcje.teksty.get(klucz) in ('-','—','–'): wartosc='-'
            if wielowiersz:
                ed=Q.QPlainTextEdit(wartosc); ed.setMaximumHeight(150)
            else:
                ed=Q.QLineEdit(wartosc); ed.setClearButtonEnabled(True)
            pola[klucz]=(ed,wielowiersz); pierwotne[klucz]=wartosc; f.addRow(tr(etykieta),ed)
        return f

    if styl=='plakat':
        karta('Teksty plakatu', [('tytul','Tytuł',False),('slogan','Podtytuł',False),('wynalazca','Autor',False),('notatki','Notatki',True)])
    elif styl=='leonardo':
        karta('Notatki i podpis', [('notatki','Opis modelu',True),('legenda','Tekst legendy',True),('data_leonarda','Data',False),('wynalazca','Podpis autora',False),('slogan','Stopka własna',False)])
    else:
        karta('Nagłówek', [(k,n,False) for k,n in (
            ('model','Model'),('arkusze','Arkusze'),('naglowek','Nazwisko w nagłówku'),('tytul','Tytuł'),('etykieta_nr','Etykieta numeru'),('numer','Numer'),('etykieta_data','Etykieta daty'),('data','Data'),('slogan','Stopka własna'))])
        karta('Podpisy', [(k,n,False) for k,n in (
            ('etykieta_swiadkowie','Etykieta świadków'),('swiadek1','Świadek 1'),('swiadek2','Świadek 2'),('etykieta_wynalazca','Etykieta wynalazcy'),('wynalazca','Wynalazca'),('etykieta_przez','Etykieta przez'),('pelnomocnik','Pełnomocnik'),('etykieta_pelnomocnik','Etykieta pełnomocnika'))])
        karta('Figury', [(f'fig{i}',tr('Figura {i}').format(i=i),False) for i in range(1,wynik.figury+1)])
    litery=None
    if wynik.legenda:
        f=karta('Odnośniki', [])
        for litera, opis in wynik.legenda:
            f.addRow(tr(litera),Q.QLabel(opis))
        if not (styl=='plakat' and opcje.kolor_modelu=='rozstrzelony'):
            litery=Q.QLineEdit(' '.join(a for a,_ in wynik.legenda))
            litery.setToolTip(tr('Po jednym znaku A–Z, a–z lub 0–9 dla każdej cechy, oddzielone spacjami. Puste — automatycznie.'))
            f.addRow(tr('Nowe oznaczenia'),litery)
    przyciski=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel)
    przyciski.button(Q.QDialogButtonBox.Ok).setText(tr('Zastosuj do planszy'))
    przyciski.button(Q.QDialogButtonBox.Cancel).setText(tr('Anuluj'))
    przyciski.accepted.connect(dialog.accept); przyciski.rejected.connect(dialog.reject); u.addWidget(przyciski)
    if not dialog.exec_(): return None
    teksty=dict(opcje.teksty)
    for klucz,(ed,wielowiersz) in pola.items():
        wartosc=ed.toPlainText() if wielowiersz else ed.text()
        if wartosc!=pierwotne[klucz]: teksty[klucz]=wartosc
    nowe=opcje.litery
    if litery is not None and litery.text().strip()!=' '.join(a for a,_ in wynik.legenda): nowe=litery.text().strip()
    return teksty,nowe
