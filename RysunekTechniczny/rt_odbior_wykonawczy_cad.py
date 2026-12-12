"""Odbiór rzeczywistych arkuszy bez modyfikowania dokumentu."""
from rt_odbior_wykonawczy import ocen, raport


def diagnostyka(strony):
    from rt_punkt_kontrolny_cad import migawka, podpis_stron, POLE
    from rt_punkt_kontrolny import odczyt, porownaj
    from rt_kontrola_dokumentacji_cad import odczytaj
    from rt_plan_dokumentacji_cad import przygotuj
    from rt_proces_cad import gotowy
    from rt_audyt_ukladu_cad import odczytaj as odczytaj_uklad
    from rt_audyt_ukladu import audyt
    from rt_wymagania_cad import podpis as podpis_wymagan
    from rt_wymagania import POLE as POLE_WYMAGAN
    strony=tuple(strony)
    if not 1<=len(strony)<=9 or len({p.Name for p in strony})!=len(strony) or any(p.TypeId!='TechDraw::DrawPage' or p.Document.Name!=strony[0].Document.Name for p in strony):
        raise ValueError('Wybierz 1–9 różnych arkuszy jednego dokumentu.')
    ark=[]; dane_ark={}; mig={}; rew={}; punkty={}; uklady={}; dane_ukladu={}; problemy=[]; plan=None; podpis=None; wymagania={}
    from rt_surface import migawka_surface, audyt_surface
    from rt_audyt_rzutow_cad import audyt as audyt_rzutow
    dodatkowe=[]; surface_przed=None
    try: surface_przed=migawka_surface(strony[0].Document)
    except Exception as e: problemy.append("Surface Studio: "+str(e))
    try: podpis=podpis_stron(strony)
    except Exception as e: problemy.append('Źródła: '+str(e))
    from rt_bezpieczny_wymiar import audyt_izometrii
    for p in strony:
        from rt_pn import sprawdz, czy_pn
        if czy_pn(p):
            problemy.extend(p.Name+' / PN-EN — '+opis for opis in sprawdz(p))
        try: dodatkowe.extend(audyt_izometrii(p))
        except Exception as e: problemy.append(p.Name+' / izometria: '+str(e))
        try:
            gotowy(p); dane_ark[p.Name]=odczytaj(p); ark.append(dane_ark[p.Name]); m,kat=migawka(p); mig[p.Name]=m
            t=getattr(p,POLE,''); punkty[p.Name]=t; rew[p.Name]=porownaj(odczyt(t),m,kat) if t else None
            wymagania[p.Name]=(getattr(p,POLE_WYMAGAN,''),podpis_wymagan(m))
        except Exception as e: problemy.append(p.Name+': '+str(e))
        try:
            dane_ukladu[p.Name]=odczytaj_uklad(p); uklady[p.Name]=audyt(*dane_ukladu[p.Name])
        except Exception as e: uklady[p.Name]=None; problemy.append(p.Name+' / układ: '+str(e))
    if len(mig)==len(strony) and len(punkty)==len(strony) and podpis is not None:
        try: plan=przygotuj(strony)
        except Exception as e: problemy.append('Plan dokumentacji: '+str(e))
        try:
            dodatkowe.extend(audyt_surface(strony[0].Document,strony))
            dodatkowe.extend(audyt_rzutow(strony))
        except Exception as e: problemy.append("Audyt reliefu lub rzutów: "+str(e))
        try:
            if (surface_przed is not None and migawka_surface(strony[0].Document)!=surface_przed):
                raise ValueError("Metadane reliefu zmieniły się podczas odbioru.")
            if (podpis_stron(strony)!=podpis or any(getattr(p,POLE,'')!=punkty[p.Name] or migawka(p)[0]!=mig[p.Name] for p in strony)
                    or any(getattr(p,POLE_WYMAGAN,'')!=wymagania[p.Name][0] for p in strony)
                    or any(odczytaj(p)!=dane_ark[p.Name] for p in strony)
                    or any(odczytaj_uklad(p)!=dane_ukladu[p.Name] for p in strony if p.Name in dane_ukladu)):
                raise ValueError('Dokumentacja zmieniła się podczas odbioru.')
        except Exception as e:
            # Stare dane nie mogą dawać pozornie pozytywnych wyników.
            return ocen(None,{}, {},None,[*problemy,str(e)])
    wynik=ocen(ark if len(ark)==len(strony) and len(mig)==len(strony) else None,mig,rew,plan,problemy,uklady,wymagania,dodatkowe)
    # Rejestr wyłącznie po pomyślnej kontroli spójności aktualnego odczytu.
    if plan is not None:
        from rt_rejestr_dowodow import rejestr_planu
        try:
            wynik['rejestr_dowodow']=rejestr_planu(plan)
            wynik['rejestr_dowodow']['podpis_zrodel']=dict((n,m['zrodla']) for n,m in mig.items())
        except Exception as e:
            wynik['rejestr_dowodow']=dict(wersja_schematu=1,stan='nieustalone',powod=str(e))
    return wynik


def cel_raportu(obiekt, dozwolone):
    """Rozpoznaje wyłącznie nazwy odczytane z wybranych arkuszy.
    Opisy cech i dowolny tekst nie są interpretowane jako kod lub identyfikator.
    """
    if not isinstance(obiekt,str): return None
    if obiekt in dozwolone: return obiekt,obiekt
    if obiekt.count('/')!=1: return None
    a,b=obiekt.split('/')
    if a in dozwolone and b in dozwolone[a]: return a,b
    return None


class OdbiorWykonawczy:
    def GetResources(self):
        return {'MenuText':'Odbiór dokumentacji','ToolTip':'Sprawdź zestaw arkuszy, pokrycie cech, pomiary, napisy i rewizje bez zmian dokumentu.'}
    def IsActive(self):
        import FreeCAD as App
        return App.ActiveDocument is not None
    def Activated(self):
        import FreeCADGui as Gui
        from rt_warsztat import Q
        from rt_wymiary import komunikat
        try:
            from rt_warsztat import widoki_strony
            from PySide import QtCore
            from rt_bryla import ten_sam
            import FreeCAD as App
            strony=tuple(Gui.Selection.getSelection()); d=diagnostyka(strony); tekst=raport(d)
            dozwolone={p.Name:{o.Name:o for o in (*p.Views,*widoki_strony(p))} for p in strony}
            arkusze={p.Name:p for p in strony}
            dlg=Q.QDialog(Gui.getMainWindow()); dlg.setWindowTitle('Odbiór dokumentacji'); dlg.resize(950,650)
            lay=Q.QVBoxLayout(dlg)
            opis=Q.QLabel('Stan: '+d['stan']+' — kontrola wspomaga konstruktora, nie zastępuje zatwierdzenia.'); opis.setWordWrap(True); lay.addWidget(opis)
            filtr=Q.QComboBox()
            for k,t in (('otwarte','Niezamknięte pozycje'),('blokada','Blokady'),('nieustalone','Nieustalone'),('uzupelnij','Do uzupełnienia'),('sprawdz','Do sprawdzenia'),('wszystkie','Wszystkie pozycje')): filtr.addItem(t,k)
            lay.addWidget(filtr)
            karty=Q.QTabWidget(); lay.addWidget(karty,1)
            tabela=Q.QTableWidget(0,3); tabela.setHorizontalHeaderLabels(['Stan','Obiekt','Opis']); tabela.setEditTriggers(Q.QAbstractItemView.NoEditTriggers); tabela.setSelectionBehavior(Q.QAbstractItemView.SelectRows); tabela.setSelectionMode(Q.QAbstractItemView.SingleSelection)
            tabela.horizontalHeader().setStretchLastSection(True); tabela.setColumnWidth(0,125); tabela.setColumnWidth(1,180)
            karty.addTab(tabela,'Pozycje'); ed=Q.QPlainTextEdit(tekst); ed.setReadOnly(True); karty.addTab(ed,'Raport tekstowy')
            szczegol=Q.QLabel(); szczegol.setTextFormat(QtCore.Qt.PlainText); szczegol.setWordWrap(True); lay.addWidget(szczegol)
            wybierz=Q.QPushButton('Zaznacz obiekt i zamknij raport'); wybierz.setEnabled(False); lay.addWidget(wybierz)
            widoczne=[]
            def aktualny():
                i=tabela.currentRow()
                return widoczne[i] if 0<=i<len(widoczne) else None
            def zaznaczenie(*_):
                p=aktualny(); szczegol.setText(p['opis'] if p else '')
                wybierz.setEnabled(p is not None and cel_raportu(p['obiekt'],dozwolone) is not None)
            def odswiez(*_):
                tryb=filtr.currentData(); widoczne[:]=[p for p in d['pozycje'] if tryb=='wszystkie' or (tryb=='otwarte' and p['stan']!='sprawdzono') or p['stan']==tryb]
                tabela.setRowCount(len(widoczne))
                for i,p in enumerate(widoczne):
                    for j,k in enumerate(('stan','obiekt','opis')): tabela.setItem(i,j,Q.QTableWidgetItem(p[k]))
                if widoczne: tabela.selectRow(0)
                zaznaczenie()
            def przejdz(*_):
                p=aktualny(); cel=cel_raportu(p['obiekt'],dozwolone) if p else None
                if cel is None: return
                a,b=cel; page=arkusze[a]; o=page if a==b else dozwolone[a][b]
                try:
                    if App.ActiveDocument is None or not ten_sam(App.ActiveDocument.getObject(a),page) or not ten_sam(App.ActiveDocument.getObject(b),o): raise ValueError('Dokument zmienił się po odczycie raportu.')
                    Gui.Selection.clearSelection(); Gui.Selection.addSelection(o); dlg.accept()
                except Exception as e: komunikat('Wybór pozycji raportu',e)
            filtr.currentIndexChanged.connect(odswiez); tabela.itemSelectionChanged.connect(zaznaczenie); tabela.cellDoubleClicked.connect(przejdz); wybierz.clicked.connect(przejdz); odswiez()
            b=Q.QPushButton('Kopiuj raport'); b.clicked.connect(lambda:Q.QApplication.clipboard().setText(tekst)); lay.addWidget(b)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Close); b.rejected.connect(dlg.reject); lay.addWidget(b); dlg.exec_()
        except Exception as e: komunikat('Odbiór dokumentacji',e)
