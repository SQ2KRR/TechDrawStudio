"""Karta epoki w obszarze MDI i miniatura rzeczywistego arkusza wykonawczego."""
from rt_jezyk import tr
from PySide import QtCore, QtGui, QtSvg, QtWidgets as Q
import FreeCAD as App
import FreeCADGui as Gui
from rt_plansza_historyczna import zapisz
from rt_eksport import FORMATY, dialog_zapisu, rozmiar_mm

NAZWA='RTStudioPlanszaHistoryczna'


def obszar():
    mdi=Gui.getMainWindow().findChild(Q.QMdiArea)
    if mdi is None: raise RuntimeError('Brak obszaru kart FreeCAD.')
    return mdi


def svg_renderer(svg,rodzic=None):
    r=QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode('utf-8')),rodzic)
    if not r.isValid() or r.defaultSize().isEmpty():
        r.deleteLater()
        raise ValueError('Nieprawidłowa plansza SVG.')
    return r


class Plotno(Q.QWidget):
    def __init__(self,svg=None,img=None):
        super().__init__()
        self.renderer=svg_renderer(svg,self) if svg else None
        self.img=img
    def paintEvent(self,zdarzenie):
        p=QtGui.QPainter(self)
        try:
            p.fillRect(self.rect(),self.palette().window())
            roz=self.renderer.defaultSize() if self.renderer else self.img.size()
            w,h=max(1,self.width()-16),max(1,self.height()-16)
            s=min(w/max(1,roz.width()),h/max(1,roz.height()))
            a,b=roz.width()*s,roz.height()*s
            cel=QtCore.QRectF((self.width()-a)/2,(self.height()-b)/2,a,b)
            if self.renderer: self.renderer.render(p,cel)
            else:
                p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)
                p.drawImage(cel,self.img)
        finally: p.end()


def strona(doc,nazwa):
    d=App.getDocument(doc)
    p=d.getObject(nazwa) if d else None
    if p is None or p.TypeId!='TechDraw::DrawPage': raise ValueError('Arkusz źródłowy został zamknięty lub usunięty.')
    return p


def pokaz_wykonawczy(doc,nazwa):
    p=strona(doc,nazwa)
    Gui.activeDocument().getObject(p.Name).show() if App.ActiveDocument and App.ActiveDocument.Name==doc else Gui.getDocument(doc).getObject(p.Name).show()
    from rt_wskaznik import widok_grafiki
    gv=widok_grafiki(p)
    if gv is not None:
        for sub in obszar().subWindowList():
            if sub.isAncestorOf(gv):
                obszar().setActiveSubWindow(sub); sub.showMaximized(); return


class Plansza(Q.QWidget):
    def __init__(self,doc,nazwa,styl,svg,img,mini,raport=None,svg_zrodla=None,wynik=None,*,arkusz=True):
        super().__init__()
        self.doc,self.nazwa,self.styl=doc,nazwa,styl
        self.ma_arkusz=arkusz
        self.svg,self.img=svg,img
        self.wynik=wynik
        self.svg_zrodla=svg_zrodla; self.faktura=65
        u=Q.QVBoxLayout(self); u.setContentsMargins(5,5,5,5)
        g=Q.QHBoxLayout(); g.addWidget(Q.QLabel(tr('Plansza epoki')),1)
        przyciski_zapisu(g, self.eksportuj)
        if raport is not None:
            b=Q.QPushButton(tr('Raport')); b.clicked.connect(lambda:raport.show()); g.addWidget(b)
        u.addLayout(g)
        tresc=Q.QHBoxLayout(); u.addLayout(tresc,1)
        self.plotno=Plotno(svg,img); tresc.addWidget(self.plotno,1)
        prawa=Q.QWidget(); prawa.setMaximumWidth(200); v=Q.QVBoxLayout(prawa); v.setContentsMargins(4,4,4,4)
        if wynik is not None and (wynik.legenda or wynik.uwagi):
            # Legenda odnośników: na planszy są tylko litery, opis — tutaj i w metadanych SVG.
            tekst=''.join(f'<b>{a}</b> — {b}<br>' for a,b in wynik.legenda)
            if wynik.uwagi: tekst+='<br><i>'+'<br>'.join(wynik.uwagi)+'</i>'
            l=Q.QLabel(tekst); l.setWordWrap(True); l.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse); v.addWidget(l)
        v.addStretch(1)
        if self.svg_zrodla:
            v.addWidget(Q.QLabel(tr('Naturalność papieru')))
            suwak=Q.QSlider(QtCore.Qt.Horizontal); suwak.setRange(0,100); suwak.setValue(65)
            self.timer=QtCore.QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(180)
            self.timer.timeout.connect(self.odswiez_odbitke)
            suwak.valueChanged.connect(self.zmien_fakture); v.addWidget(suwak)
        b=Q.QToolButton(); b.setText(tr('Rysunek wykonawczy\n(powiększ)')); b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        if mini is not None and not mini.isNull():
            b.setIcon(QtGui.QIcon(mini)); b.setIconSize(QtCore.QSize(164,120))
        b.clicked.connect(self.wykonawczy); v.addWidget(b)
        self.przycisk_wykonawczy=b
        b.setVisible(self.ma_arkusz)
        tresc.addWidget(prawa,0)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
    def zmien_fakture(self,v):
        self.faktura=v; self.timer.start()
    def odswiez_odbitke(self):
        try:
            from rt_odbitka_epoki import obraz_qt
            self.img=obraz_qt(self.svg_zrodla,self.styl,100,self.faktura)
            self.plotno.img=self.img; self.plotno.update()
        except Exception as e: App.Console.PrintWarning('Odbitka: '+str(e)+'\n')
    def wykonawczy(self):
        if not self.ma_arkusz: return
        try: pokaz_wykonawczy(self.doc,self.nazwa)
        except Exception as e: Q.QMessageBox.warning(self,tr('Rysunek wykonawczy'),tr(str(e)))
    def eksportuj(self, format_pliku):
        def wykonaj(plik):
            if self.svg:
                if format_pliku == 'svg':
                    zapisz(plik, self.svg)
                elif format_pliku == 'pdf':
                    zapisz_pdf(self.svg, plik)
                else:
                    zapisz_png(self.svg, plik, 300)
            else:
                from rt_odbitka_epoki import obraz_qt
                img = obraz_qt(self.svg_zrodla,self.styl,300,self.faktura) if self.svg_zrodla else self.img
                zapisz_odbitke(img, self.svg_zrodla, plik, format_pliku)
        try:
            return dialog_zapisu(self, self.nazwa+'_'+self.styl, format_pliku, wykonaj)
        except Exception as blad:
            Q.QMessageBox.warning(self, tr('Nie zapisano planszy'), tr(str(blad)))

    def zapis_pdf(self):
        return self.eksportuj('pdf')

    def zapis_png(self):
        return self.eksportuj('png')

    def zapis(self):
        return self.eksportuj('svg' if self.svg else 'png')


def przyciski_zapisu(uklad, akcja):
    for klucz, tekst in FORMATY:
        b = Q.QPushButton(tr(tekst))
        b.setObjectName('RTZapis_'+klucz)
        b.clicked.connect(lambda _=False, k=klucz: akcja(k))
        uklad.addWidget(b)


def zapisz_odbitke(img, zrodlo, cel, format_pliku):
    """Zachowaj ziarno i barwę odbitki również w PDF i samodzielnym SVG."""
    from rt_odbitka_epoki import zapisz_png as zapisz_obraz
    if format_pliku == 'png':
        return zapisz_obraz(img, cel)
    if zrodlo:
        w, h = rozmiar_mm(zrodlo)
    else:
        w = img.width()*1000/max(1,img.dotsPerMeterX())
        h = img.height()*1000/max(1,img.dotsPerMeterY())
    if format_pliku == 'pdf':
        return drukuj_pdf(cel, w, h, lambda p, pole: p.drawImage(pole, img))
    bufor = QtCore.QBuffer()
    if not bufor.open(QtCore.QIODevice.WriteOnly) or not img.save(bufor,'PNG'):
        raise OSError(tr('Nie udało się zakodować PNG.'))
    obraz = bytes(bufor.data().toBase64()).decode('ascii')
    bufor.close()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'width="{w:g}mm" height="{h:g}mm" viewBox="0 0 {w:g} {h:g}">'
           f'<image width="{w:g}" height="{h:g}" xlink:href="data:image/png;base64,{obraz}"/></svg>')
    return zapisz(cel, svg)


def miniatura(page,svg=None):
    """Rzeczywista miniatura ze źródłowego SVG. Awaria nie blokuje planszy."""
    try:
        if svg is None:
            from rt_odbitka_epoki import z_arkusza
            svg=z_arkusza(page)
        r=svg_renderer(svg)
        roz=r.defaultSize(); s=min(164/roz.width(),120/roz.height())
        pix=QtGui.QPixmap(max(1,round(roz.width()*s)),max(1,round(roz.height()*s))); pix.fill(QtCore.Qt.white)
        p=QtGui.QPainter(pix)
        try: r.render(p)
        finally: p.end()
        return pix
    except Exception as e:
        App.Console.PrintWarning('Miniatura arkusza: '+str(e)+'\n')
        return None


def aktywuj(sub):
    mdi=obszar()
    if sub not in mdi.subWindowList(): return
    if App.ActiveDocument is not None and App.ActiveDocument.Name!=sub.widget().doc: return
    sub.showMaximized(); mdi.setActiveSubWindow(sub); sub.widget().setFocus(QtCore.Qt.OtherFocusReason)


def zapisz_pdf(svg,cel,*,papier_mm=None):
    """Wektorowy wydruk. Tylko własne plansze mają viewBox bezpośrednio w mm."""
    r=svg_renderer(svg); vb=r.viewBoxF()
    w, h = papier_mm or (vb.width(), vb.height())
    return drukuj_pdf(cel, w, h, lambda p, pole: r.render(p, pole))


def drukuj_pdf(cel, w, h, rysuj):
    if not str(cel).lower().endswith('.pdf'): raise ValueError('Wymagany plik PDF.')
    pisarz=QtGui.QPdfWriter(str(cel)); pisarz.setResolution(300)
    # W PySide2 setPageSize przyjmuje tylko stare wyliczenie formatów.
    # QPageLayout działa dla obu generacji Qt i zachowuje kierunek papieru.
    rozmiar = QtGui.QPageSize(QtCore.QSizeF(min(w, h), max(w, h)), QtGui.QPageSize.Millimeter)
    kierunek = QtGui.QPageLayout.Landscape if w > h else QtGui.QPageLayout.Portrait
    uklad = QtGui.QPageLayout(rozmiar, kierunek, QtCore.QMarginsF(0, 0, 0, 0), QtGui.QPageLayout.Millimeter)
    if not pisarz.setPageLayout(uklad):
        raise ValueError('Nie można ustawić rozmiaru strony PDF.')
    p = QtGui.QPainter(pisarz)
    if not p.isActive():
        raise OSError('Nie można otworzyć pliku PDF do zapisu.')
    try: rysuj(p,QtCore.QRectF(0,0,pisarz.width(),pisarz.height()))
    finally: p.end()
    return str(cel)


def zapisz_png(svg,cel,dpi=300,*,papier_mm=None):
    r=svg_renderer(svg); vb=r.viewBoxF()
    szer, wys = papier_mm or (vb.width(), vb.height())
    w=round(szer/25.4*dpi); h=round(wys/25.4*dpi)
    if min(w,h) <= 0 or w*h > 100_000_000:
        raise ValueError(tr('Nieprawidłowy lub zbyt duży rozmiar PNG.'))
    img=QtGui.QImage(w,h,QtGui.QImage.Format_RGB32)
    if img.isNull():
        raise MemoryError(tr('Brak pamięci na obraz PNG.'))
    img.fill(QtCore.Qt.white)
    img.setDotsPerMeterX(round(dpi/0.0254)); img.setDotsPerMeterY(round(dpi/0.0254))
    p=QtGui.QPainter(img); p.setRenderHint(QtGui.QPainter.Antialiasing); p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)
    try: r.render(p)
    finally: p.end()
    if not img.save(str(cel)): raise OSError('Nie zapisano pliku PNG.')
    return str(cel)


def pokaz(page,styl,svg=None,img=None,mini=None,raport=None,svg_zrodla=None,wynik=None):
    return _pokaz(page.Document.Name,page.Name,page.Label,styl,svg,img,mini,raport,svg_zrodla,wynik,True)


def pokaz_model(doc,nazwa,etykieta,styl,wynik):
    """Plansza bez wymogu sprawnego arkusza TechDraw."""
    return _pokaz(doc,nazwa,etykieta,styl,wynik.svg,None,None,None,None,wynik,False)


def _pokaz(doc,nazwa,etykieta,styl,svg,img,mini,raport,svg_zrodla,wynik,arkusz):
    mdi=obszar(); klucz=doc+'/'+nazwa
    w=Plansza(doc,nazwa,styl,svg,img,mini,raport,svg_zrodla,wynik,arkusz=arkusz)
    sub=next((s for s in mdi.subWindowList() if s.objectName()==NAZWA and s.property('rt_arkusz')==klucz),None)
    if sub is None:
        sub=mdi.addSubWindow(w); sub.setObjectName(NAZWA); sub.setProperty('rt_arkusz',klucz)
        sub.setAttribute(QtCore.Qt.WA_DeleteOnClose,True)
    else:
        stary=sub.widget(); stary.setParent(None); sub.setWidget(w); stary.deleteLater()
    from rt_style import PROFILE_WYBORU as PROFILE
    sub.setWindowTitle(tr(PROFILE[styl].nazwa+' — '+etykieta))
    aktywuj(sub)
    return sub


def powrot():
    sub=obszar().activeSubWindow()
    if sub is not None and sub.objectName()==NAZWA: sub.widget().wykonawczy()


class Rysowanie(Q.QWidget):
    """Nakładka centralnego obszaru podczas obliczeń CAD, nie osobny wątek."""
    def __init__(self,styl,typografia):
        mdi=obszar(); super().__init__(mdi.viewport())
        self.setGeometry(mdi.viewport().rect()); self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents,True)
        from rt_style import PROFILE_WYBORU as PROFILE
        profil=PROFILE[styl]; papier=profil.papier; tusz=profil.atrament
        u=Q.QVBoxLayout(self); self.setStyleSheet('background:'+papier+'; color:'+tusz+';')
        tekst='Leonardo ostrzy pióro…' if styl=='leonardo' else 'Tesla porządkuje przewody…' if styl=='tesla' else 'Kreślarz przygotowuje arkusz…'
        if styl in ('leonardo','edison','tesla'):
            try:
                if styl=='edison':
                    from rt_typografia_edison import TypografiaEdisona
                    typografia=TypografiaEdisona()
                    tekst='Edison przygotowuje kolejną próbę…'
                # Znak wielokropka nie jest wymagany we wszystkich krojach.
                napis=typografia.renderuj(styl,'naglowek',tekst.replace('…','...'),100,45,wyrownanie='center',limit_mm=180).svg
                svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="80mm" viewBox="0 0 200 80"><rect width="200" height="80" fill="{papier}"/>{napis}</svg>'
                u.addWidget(Plotno(svg),1)
            except Exception: u.addWidget(self.etykieta(tekst,profil.pismo),1)
        else: u.addWidget(self.etykieta(tekst,profil.pismo),1)
        l=Q.QLabel(tr('Trwa opracowanie geometrii i wymiarów.')); l.setAlignment(QtCore.Qt.AlignCenter); u.addWidget(l)
        self.show(); self.raise_(); self.repaint()
        QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
    @staticmethod
    def etykieta(tekst,rodzina):
        l=Q.QLabel(tekst); l.setAlignment(QtCore.Qt.AlignCenter); l.setWordWrap(True)
        f=QtGui.QFont(rodzina); f.setPointSize(24); l.setFont(f); return l
