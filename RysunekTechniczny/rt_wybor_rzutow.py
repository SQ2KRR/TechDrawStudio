"""Jawny wybór rzutów planszy prezentacyjnej. Bez zapisu zmian w modelu."""
from rt_cechy import jednostkowy
from rt_geometria import skalarny

KIERUNKI = (
    ('Od +Z', (0,0,1)), ('Od -Z', (0,0,-1)),
    ('Od +X', (1,0,0)), ('Od -X', (-1,0,0)),
    ('Od +Y', (0,1,0)), ('Od -Y', (0,-1,0)),
)

def unikalne(kierunki):
    wynik=[]
    for k in kierunki:
        k=jednostkowy(k)
        if not any(skalarny(k,d)>1-1e-7 for d in wynik): wynik.append(k)
    if len(wynik)>12: raise ValueError('Maksymalnie 12 figur na planszy.')
    return tuple(wynik)


def nazwa(k):
    return next(('Widok od '+n[3:] for n,d in KIERUNKI if skalarny(k,d)>1-1e-7),'Widok wskazanej ściany')


def dodatkowy(v):
    return bool(getattr(v,'RTIzometria',False) or any(v.isDerivedFrom(t) for t in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail')))


def rzuty(page,kierunki):
    """Wszystkie jawnie wybrane kierunki, bez heurystyki podobieństwa."""
    from rt_rzuty_epoki import przygotuj_projekcje, projektuj, linie
    from rt_plansza_historyczna import Widok, _sprawdz
    from rt_odnosniki_epoki import zrodlo_figury
    s,zwykle=przygotuj_projekcje(page)
    wynik=[]
    for k in unikalne(kierunki):
        e=projektuj(s,k)
        wynik.append(Widok(nazwa(k),linie(e),kontury=tuple(getattr(e,'kontury',())),zrodlo=zrodlo_figury(zwykle[0]) if zwykle else None))
    _sprawdz(wynik)
    return wynik


def wybierz(page,styl,kierunki,izo,przekroje):
    from rt_wskaznik import widoki_strony
    from rt_plansza_historyczna import z_arkusza, _sprawdz
    wynik=rzuty(page,kierunki)
    for v,w in zip(widoki_strony(page),z_arkusza(page,styl),strict=True):
        if getattr(v,'RTIzometria',False):
            if izo: wynik.append(w)
        elif dodatkowy(v) and przekroje: wynik.append(w)
    if izo:
        from rt_rzuty_epoki import zapewnij_izometrie
        wynik=zapewnij_izometrie(page,wynik)
    _sprawdz(wynik)
    return wynik


def miniatura(widok):
    from PySide import QtCore, QtGui
    obraz=QtGui.QPixmap(138,100); obraz.fill(QtGui.QColor('#f6f5f0'))
    punkty=[p for l in widok.kreski for p in l]
    xs,ys=zip(*punkty); x0,x1=min(xs),max(xs); y0,y1=min(ys),max(ys)
    skala=min(120/max(x1-x0,1e-9),82/max(y1-y0,1e-9))
    p=QtGui.QPainter(obraz)
    try:
        p.setRenderHint(QtGui.QPainter.Antialiasing); p.setPen(QtGui.QPen(QtGui.QColor('#303030'),1))
        for l in widok.kreski:
            sc=QtGui.QPainterPath()
            for i,(x,y) in enumerate(l):
                punkt=QtCore.QPointF(69+(x-(x0+x1)/2)*skala,50-(y-(y0+y1)/2)*skala)
                (sc.lineTo if i else sc.moveTo)(punkt)
            p.drawPath(sc)
    finally: p.end()
    return obraz


def zalecane_przeciwlegle(aktywne, osie, podglady):
    """Zwraca kierunki zalecane i nieustalone, bez zmiany ręcznego wyboru.

    Podobieństwo próbek nie oznacza równoważności cech przestrzennych.
    Brak danych nie jest podstawą do automatycznego zaznaczenia.
    """
    from rt_dowod_rzutow import zgodne_probki
    osie=tuple(osie); podglady=tuple(podglady); aktywne=unikalne(aktywne)
    if len(osie)!=len(podglady):
        raise ValueError('Niezgodny zestaw miniatur.')
    zalecane=[]; nieustalone=[]
    for i,k in enumerate(osie):
        if any(skalarny(k,a)>1-1e-7 for a in aktywne):
            continue
        j=next((j for j,d in enumerate(osie) if skalarny(k,d)<-1+1e-7),None)
        if j is None or not any(skalarny(osie[j],a)>1-1e-7 for a in aktywne):
            continue
        try:
            if not zgodne_probki(podglady[i].kreski,podglady[j].kreski):
                zalecane.append(k)
        except (ValueError,TypeError,AttributeError,OverflowError):
            nieustalone.append(k)
    return tuple(zalecane),tuple(nieustalone)



def dialog(rodzic,page,ustawienia=None,*,wykonawczy=False,uzupelnienie=False):
    """Zwraca (zatwierdzono, ustawienia); None oznacza automat."""
    from PySide import QtCore, QtGui, QtWidgets as Q
    from rt_wskaznik import widoki_strony
    d=Q.QDialog(rodzic); d.setObjectName('RTWyborRzutow'); d.setWindowTitle('Dodaj brakujące rzuty' if uzupelnienie else 'Wybór rzutów wykonawczych' if wykonawczy else 'Wybór rzutów planszy'); u=Q.QVBoxLayout(d)
    u.addWidget(Q.QLabel('Zaznacz strony modelu. Miniatury przedstawiają rzeczywistą bryłę bazową.'))
    osie=tuple(k for _,k in KIERUNKI)
    aktywne,izo,przekroje=ustawienia if ustawienia is not None else (unikalne(tuple(v.Direction) for v in widoki_strony(page) if not dodatkowy(v)),True,True)
    obecne=unikalne(tuple(v.Direction) for v in widoki_strony(page) if not dodatkowy(v))
    if uzupelnienie:
        wykonawczy=True
        u.addWidget(Q.QLabel('Obecne rzuty są zablokowane. Wybierz brakującą stronę, np. +Z.'))
    Q.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
    try:
        podglady=rzuty(page,osie)
    finally:
        Q.QApplication.restoreOverrideCursor()
    zalecane,nieustalone=(),()
    if wykonawczy:
        zalecane,nieustalone=zalecane_przeciwlegle(obecne if uzupelnienie else aktywne,osie,podglady)
        if ustawienia is None:
            aktywne=unikalne((*aktywne,*zalecane))
        if zalecane:
            napis=Q.QLabel('Zalecane dodatkowe rzuty: '+', '.join(nazwa(k) for k in zalecane)+'. Różnią się od stron przeciwległych; możesz zmienić wybór.')
            napis.setWordWrap(True); u.addWidget(napis)
        if nieustalone:
            napis=Q.QLabel('Nie ustalono podobieństwa: '+', '.join(nazwa(k) for k in nieustalone)+'. Sprawdź ręcznie.')
            napis.setWordWrap(True); u.addWidget(napis)
    siatka=Q.QGridLayout(); u.addLayout(siatka); przyciski=[]
    for i,((etykieta,k),widok) in enumerate(zip(KIERUNKI,podglady,strict=True)):
        b=Q.QToolButton(); b.setObjectName("RTRzut"+str(i)); b.setText(etykieta); b.setCheckable(True); b.setChecked(any(skalarny(k,a)>1-1e-7 for a in aktywne))
        if uzupelnienie and any(skalarny(k,a)>1-1e-7 for a in obecne):
            b.setChecked(False); b.setEnabled(False); b.setToolTip('Ten kierunek jest już na arkuszu.')
            b.setText(etykieta+' — jest')
        elif k in zalecane:
            b.setText(etykieta+' — zalecany'); b.setToolTip('Przeciwległe rzuty różnią się w próbkach HLR. Sprawdź cechy i ewentualny przekrój.')
        elif uzupelnienie: b.setToolTip('Dodaj ten rzut do obecnego arkusza.')
        b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon); b.setIcon(QtGui.QIcon(miniatura(widok))); b.setIconSize(QtCore.QSize(138,100)); b.setMinimumSize(150,132)
        siatka.addWidget(b,i//3,i%3); przyciski.append(b)
    # Wcześniej wskazany kierunek skośny pozostaje tylko w trybie prezentacyjnym.
    inne=tuple(k for k in aktywne if not any(skalarny(k,a)>1-1e-7 for a in osie))
    if wykonawczy: inne=()
    zachowaj=Q.QCheckBox('Zachowaj inne kierunki (%d)'%len(inne)); zachowaj.setChecked(True); zachowaj.setVisible(bool(inne)); u.addWidget(zachowaj)
    cb_izo=Q.QCheckBox('Pokaż izometrię (także gdy nie ma jej na arkuszu)'); cb_izo.setObjectName('RTZachowajIzo'); cb_izo.setChecked(izo if not wykonawczy else False); u.addWidget(cb_izo)
    cb_przek=Q.QCheckBox('Zachowaj przekroje i szczegóły'); cb_przek.setObjectName('RTZachowajPrzekroje'); cb_przek.setChecked(przekroje); u.addWidget(cb_przek)
    pasek=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel)
    auto=pasek.addButton('Automatyczny dobór',Q.QDialogButtonBox.ResetRole)
    if wykonawczy:
        auto.hide(); cb_przek.setChecked(False); cb_przek.hide()
        if uzupelnienie:
            cb_izo.setChecked(False); cb_izo.hide()
            u.addWidget(Q.QLabel('Zachowamy dotychczasowe rzuty i wymiary. Brak miejsca nie spowoduje ich usunięcia.'))
        else: u.addWidget(Q.QLabel('Powstanie nowy arkusz ISO. Przekroje i wymiary nie są kopiowane.'))
    licznik=Q.QLabel(); u.addWidget(licznik); u.addWidget(pasek)
    def aktualizuj(*_):
        n=sum(b.isChecked() for b in przyciski)+(len(inne) if zachowaj.isChecked() else 0)
        licznik.setText('Wybrane rzuty podstawowe: %d'%n); pasek.button(Q.QDialogButtonBox.Ok).setEnabled(n>0)
    for b in przyciski: b.toggled.connect(aktualizuj)
    zachowaj.toggled.connect(aktualizuj); aktualizuj()
    pasek.accepted.connect(d.accept); pasek.rejected.connect(d.reject); auto.clicked.connect(lambda:d.done(2))
    wynik=d.exec_()
    if wynik==2: return True,None
    if wynik!=Q.QDialog.Accepted: return False,None
    k=tuple(k for (_,k),b in zip(KIERUNKI,przyciski) if b.isChecked())+(inne if zachowaj.isChecked() else ())
    return True,(unikalne(k),cb_izo.isChecked(),cb_przek.isChecked())
