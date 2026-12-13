"""Adapter końcowej automatyki. Pracuje tylko na jawnie przekazanych arkuszach."""
import FreeCAD as App
from rt_jezyk import tr
from rt_proces import zakoncz, podsumuj, utracone_dane, wybor_z_danych
from rt_punkt_kontrolny_cad import podpis_stron
from rt_plan_dokumentacji_cad import przygotuj, wykonaj
from rt_plan_calego_cad import podpis_plan, raport_plan
from rt_dodatkowe_cad import otworz
from rt_warsztat import widoki_strony
from rt_wymiary import obwiednia_z_geometrii
import time
from rt_warsztat import raport_strony, Q, QtCore


def gotowy(page, limit=12., *, warunek=None):
    """Nie interpretuj niegotowej geometrii jako braku cech."""
    otworz(page); koniec=time.monotonic()+limit
    while True:
        wid=widoki_strony(page)
        # Stan obiektu nie gwarantuje zakończenia asynchronicznego HLR.
        # Po jawnej zmianie geometrii wywołujący może wymagać dodatkowego dowodu.
        if wid and all(not any(k in v.State for k in ('Touched','Invalid','Error')) and obwiednia_z_geometrii(v) is not None for v in wid) and (warunek is None or warunek()): return
        if time.monotonic()>=koniec: raise RuntimeError(page.Label+': widoki niegotowe do kontroli.')
        QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
        time.sleep(.025); page.Document.recompute()


def ponow_puste_rzuty(page):
    """Jedna ponowna próba HLR, zanim gabaryty odczytają krawędzie."""
    try:
        gotowy(page, limit=2.)
    except RuntimeError:
        puste = [v for v in widoki_strony(page) if obwiednia_z_geometrii(v) is None]
        for v in puste:
            v.touch()
        page.Document.recompute()
        try:
            gotowy(page)
        except RuntimeError as blad:
            nazwy = ', '.join(v.Label for v in widoki_strony(page) if obwiednia_z_geometrii(v) is None)
            if nazwy:
                raise RuntimeError(f'{page.Label}: brak geometrii HLR w widokach: {nazwy}.') from blad
            raise


def czekaj_na_wymiarowalne_rzuty(page):
    """Po ograniczonym oczekiwaniu dopuść analizę gotowych rzutów."""
    try:
        gotowy(page, limit=2.)
    except RuntimeError:
        if not any(obwiednia_z_geometrii(v) is not None
                   and not any(k in v.State for k in ('Touched', 'Invalid', 'Error'))
                   for v in widoki_strony(page)):
            raise


def opracuj_bez_dialogu(strony, postep=None, wybor=None, wybor_danych=None, *, zwarte=False):
    """Wspólny silnik końcowy dla paneli. Callback wyboru otrzymuje plan i propozycje.
    Brak callbacku oznacza automat. Nie tworzy dialogu; wymaga głównego wątku CAD.
    """
    strony=tuple(strony)
    if wybor is not None and wybor_danych is not None: raise ValueError('Wybierz jeden sposób zatwierdzania.')
    if wybor_danych is not None: wybor=lambda pl,propo:wybor_z_danych(pl,propo,wybor_danych)
    from rt_pamiec_brep import PamiecPrzebiegu
    pamiec=PamiecPrzebiegu()
    migawka=None
    def podpis_modelu():
        nonlocal migawka
        sprawdz(); p=podpis_stron(strony)
        if migawka is None: migawka=p
        return p
    def zglos(opis):
        if postep is not None and not postep(opis): return False
        sprawdz()
        if migawka is not None and podpis_modelu()!=migawka: raise ValueError("Model zmienił się w trakcie automatyki.")
        return True
    def sprawdz():
        if not strony or App.ActiveDocument is None or any(p.Document.Name!=App.ActiveDocument.Name for p in strony):
            raise ValueError('Zmieniono aktywny dokument.')
    def odczytaj():
        sprawdz()
        for i,p in enumerate(strony,1):
            if not zglos(tr('Przeliczanie arkusza')+f' {i}/{len(strony)}'): raise InterruptedError('Anulowano kontrolę.')
            czekaj_na_wymiarowalne_rzuty(p)
        return przygotuj(strony,zglos,zwarte=zwarte,pamiec=pamiec)
    def zapis(wid, wybrane, wpisy):
        sprawdz(); return wykonaj(strony,wid,wybrane,wpisy,zglos)
    def raport(pl):
        return raport_plan(pl[1],pl[3],pl[5],pl[2])
    from dataclasses import replace
    wynik=zakoncz(odczytaj,zapis,podpis_plan,raport,wybor,podpis_modelu)
    return replace(wynik,raport=wynik.raport+"\n\n"+pamiec.raport())


def opracuj(strony, rodzic=None, zatwierdz=False, *, zwarte=False, etap=(0, 0)):
    n, razem = etap
    strony=tuple(strony)
    dialog_postepu=None
    if rodzic is not None:
        dialog_postepu=Q.QProgressDialog(tr('Przygotowanie dokumentacji…'),tr('Anuluj'),0,razem,rodzic)
        dialog_postepu.setWindowTitle(tr('Opracowanie dokumentacji'))
        if razem: dialog_postepu.setValue(n)
        dialog_postepu.setWindowModality(QtCore.Qt.ApplicationModal)
        dialog_postepu.setAutoClose(False); dialog_postepu.setAutoReset(False)
        dialog_postepu.setMinimumDuration(0); dialog_postepu.show()
    def postep(opis):
        if dialog_postepu is None: return True
        if dialog_postepu.wasCanceled(): return False
        if hasattr(rodzic,'postep'): rodzic.postep(opis, n, razem)
        stan = f'  {n}/{razem}  ·  {100*n//razem}%' if razem else ''
        dialog_postepu.setLabelText(tr(opis)+stan+'\n'+tr('Można przerwać między etapami obliczeń.'))
        # Dialog modalny chroni przed zwykłą edycją dokumentu w trakcie przebiegu.
        QtCore.QCoreApplication.processEvents()
        if dialog_postepu.wasCanceled(): return False
        return True
    def wybor(pl, propo):
        if not propo: return set()
        if dialog_postepu is not None: dialog_postepu.hide()
        d=Q.QDialog(rodzic); d.setWindowTitle('Zatwierdź wymiary dokumentacji'); d.resize(740,540)
        u=Q.QVBoxLayout(d); lista=Q.QListWidget(); u.addWidget(lista)
        for k in propo:
            it=Q.QListWidgetItem(pl[0][k.widok].Label+' — '+pl[4][k][2]); it.setFlags(it.flags()|QtCore.Qt.ItemIsUserCheckable); it.setCheckState(QtCore.Qt.Checked); lista.addItem(it)
        ed=Q.QPlainTextEdit(raport_plan(pl[1],pl[3],pl[5],pl[2])); ed.setReadOnly(True); u.addWidget(ed)
        b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.accepted.connect(d.accept); b.rejected.connect(d.reject); u.addWidget(b)
        if not d.exec_(): return None
        if dialog_postepu is not None: dialog_postepu.show()
        return {k.klucz for i,k in enumerate(propo) if lista.item(i).checkState()==QtCore.Qt.Checked}
    try:
        return opracuj_bez_dialogu(strony,postep,wybor if zatwierdz else None,zwarte=zwarte)
    finally:
        if dialog_postepu is not None:
            dialog_postepu.close(); dialog_postepu.deleteLater()


def kontrola_po_wygladzie(strony, wynik):
    """Stylizacja może zmienić czytelność lub sformatowany tekst, więc weryfikujemy ponownie."""
    from dataclasses import replace
    try:
        for p in strony: gotowy(p)
        plan=przygotuj(strony); pozostale,pokryte=podsumuj(plan)
        if any(utracone_dane(wynik.inwentarz,wynik.widoki,plan)): raise ValueError("Po zmianie wyglądu utracono pozycje inwentarza lub widoki.")
        return replace(wynik,potwierdzone_nowe=len(set(wynik.klucze)&pokryte),pozostale=pozostale,
                       raport=wynik.raport+'\n\nPO ZMIANIE WYGLĄDU:\n'+raport_plan(plan[1],plan[3],plan[5],plan[2]))
    except Exception as e:
        return replace(wynik,potwierdzone_nowe=0,pozostale=None,przerwano=True,
                       raport=wynik.raport+'\nNie potwierdzono kontroli po zmianie wyglądu: '+str(e))


def kontrola_po_dopracowaniu(strony, wynik, *, zwarte=False):
    """Zastąp migawkę pokrycia odczytem faktycznie zapisanych wymiarów."""
    from dataclasses import replace
    naglowek = 'Pokrycie rozpoznanych cech, profili i rozstawów'
    etap_zapisu = wynik.raport.partition(naglowek)[0].rstrip()
    try:
        for page in strony:
            czekaj_na_wymiarowalne_rzuty(page)
        plan = przygotuj(strony, zwarte=zwarte)
        if any(utracone_dane(wynik.inwentarz, wynik.widoki, plan)):
            raise ValueError('Po dopracowaniu zmienił się inwentarz cech lub widoków.')
        pozostale, pokryte = podsumuj(plan)
        raport = raport_plan(plan[1], plan[3], plan[5], plan[2])
        return replace(wynik, potwierdzone_nowe=len(set(wynik.klucze)&pokryte),
                       pozostale=pozostale, raport='\n\n'.join(filter(None, (etap_zapisu, raport))))
    except Exception as e:
        return replace(wynik, pozostale=None, raport=etap_zapisu+
                       '\nNie ukończono kontroli po dopracowaniu: '+str(e))


def zbierz_raport(strony, wynik, uwagi=(), *, odbior=False):
    tekst=['WYNIK OPRACOWANIA — dokumentacja wymaga zatwierdzenia konstruktora.',
           f'Arkusze: {len(strony)}. Wybrane nowe wymiary: {wynik.zaplanowane}. Potwierdzone po zapisie: {wynik.potwierdzone_nowe}.',
           ('Klucze bez potwierdzenia w rozpoznanym inwentarzu: '+str(wynik.pozostale)+' (nie liczba wszystkich braków wykonawczych).' if wynik.pozostale is not None else 'Nie ustalono liczby pozostałych kluczy; kontrola nieukończona.'),
           'Bazy funkcjonalne, tolerancje, materiał, pasowania i technologia nie są zgadywane.', *uwagi, '', wynik.raport]
    for p in strony:
        try: otworz(p); tekst.extend(['',p.Label,raport_strony(p)])
        except Exception as e: tekst.append(p.Label+': kontrola nieukończona — '+str(e))
    from rt_kontrola_dokumentacji_cad import raport_zestawu
    try: tekst.extend(['',raport_zestawu(strony)])
    except Exception as e: tekst.append('Kontrola zestawu nieukończona: '+str(e))
    if odbior:
        try:
            from rt_odbior_wykonawczy_cad import diagnostyka
            from rt_odbior_wykonawczy import raport
            tekst.extend(['',raport(diagnostyka(strony))])
        except Exception as e: tekst.append('Odbiór wykonawczy nieukończony: '+str(e))
    return '\n'.join(tekst)


def raport_koncowy(strony, wynik, uwagi=(), rodzic=None, *, odlozony=False):
    from rt_odbior_wykonawczy_cad import diagnostyka
    from rt_odbior_wykonawczy import ocen, raport
    from rt_podsumowanie import opis, pozycje, NAZWY
    try: dane=diagnostyka(strony)
    except Exception as e: dane=ocen(None,{}, {},None,[str(e)])
    tresc=zbierz_raport(strony,wynik,uwagi,odbior=False)+'\n\n'+raport(dane)
    d=Q.QDialog(rodzic); d.setWindowTitle('Wynik opracowania dokumentacji'); d.resize(820,600)
    u=Q.QVBoxLayout(d)
    info=Q.QLabel(opis(dane,wynik)); info.setWordWrap(True); info.setTextFormat(QtCore.Qt.PlainText); u.addWidget(info)
    if uwagi:
        k=Q.QLabel(('\n'.join(str(t)[:240] for t in uwagi[1:4])+'\n' if len(uwagi)>1 else '')+'Operacje i ostrzeżenia: '+str(len(uwagi))+' pozycji. Szczegóły w karcie Pełna diagnostyka.'); k.setTextFormat(QtCore.Qt.PlainText); k.setWordWrap(True); u.addWidget(k)
    filtr=Q.QComboBox()
    for kod,nazwa in [('otwarte','Niezamknięte pozycje'),*NAZWY.items(),('wszystkie','Wszystkie pozycje')]: filtr.addItem(nazwa,kod)
    u.addWidget(filtr); karty=Q.QTabWidget(); u.addWidget(karty,1)
    tabela=Q.QTableWidget(0,3); tabela.setHorizontalHeaderLabels(['Stan','Obiekt','Opis']); tabela.setEditTriggers(Q.QAbstractItemView.NoEditTriggers)
    tabela.setSelectionBehavior(Q.QAbstractItemView.SelectRows); tabela.setColumnWidth(0,120); tabela.setColumnWidth(1,150); tabela.horizontalHeader().setStretchLastSection(True)
    karty.addTab(tabela,'Co wymaga poprawy'); ed=Q.QPlainTextEdit(tresc); ed.setReadOnly(True); karty.addTab(ed,'Pełna diagnostyka')
    detal=Q.QLabel(); detal.setTextFormat(QtCore.Qt.PlainText); detal.setWordWrap(True); u.addWidget(detal)
    wpisy=[]
    def wybrany(*_):
        i=tabela.currentRow(); detal.setText(wpisy[i]['opis'] if 0<=i<len(wpisy) else '')
    def odswiez(*_):
        wpisy[:]=pozycje(dane,filtr.currentData()); tabela.setRowCount(len(wpisy))
        for i,p in enumerate(wpisy):
            for j,v in enumerate((NAZWY[p['stan']],p['obiekt'],p['opis'])): tabela.setItem(i,j,Q.QTableWidgetItem(v))
        if wpisy: tabela.selectRow(0)
        wybrany()
    filtr.currentIndexChanged.connect(odswiez); tabela.itemSelectionChanged.connect(wybrany); odswiez()
    b=Q.QPushButton('Kopiuj raport'); b.clicked.connect(lambda:Q.QApplication.clipboard().setText(tresc)); u.addWidget(b)
    def eksportuj_raport():
        from rt_rejestr_dowodow import zapisz
        from rt_zgodnosc import WERSJA
        sciezka,_=Q.QFileDialog.getSaveFileName(d,'Zapisz rejestr dowodów','TechDraw_rejestr.json','JSON (*.json)')
        if not sciezka: return
        if not sciezka.lower().endswith('.json'): sciezka+='.json'
        try: zapisz(sciezka,dict(wersja_techdraw=WERSJA,odbior=dane,raport=tresc))
        except (OSError,ValueError,TypeError) as e: Q.QMessageBox.warning(d,'Zapis raportu',str(e))
    b=Q.QPushButton('Zapisz raport i rejestr JSON'); b.setToolTip('Zapis bieżącego odczytu, wymagań, kandydatów i referencji; nie jest zatwierdzeniem do produkcji.'); b.clicked.connect(eksportuj_raport); u.addWidget(b)
    b=Q.QDialogButtonBox(Q.QDialogButtonBox.Close); b.rejected.connect(d.reject); u.addWidget(b)
    if odlozony and rodzic is not None:
        rodzic._raport_epoki=d
    else: d.exec_()
    return tresc


class OpracujArkusze:
    def GetResources(self):
        return {'MenuText':'Opracuj istniejące arkusze','ToolTip':'Uzupełnij wybrane arkusze bez ich tworzenia od nowa, z ponowną kontrolą dokumentacji.'}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        import FreeCADGui as Gui
        from rt_wymiary import komunikat
        from rt_bryla import ten_sam
        try:
            strony=tuple(Gui.Selection.getSelection()); doc=App.ActiveDocument
            if not 1<=len(strony)<=9 or len({p.Name for p in strony})!=len(strony) or any(p.TypeId!='TechDraw::DrawPage' or not ten_sam(doc.getObject(p.Name),p) for p in strony):
                raise ValueError('Zaznacz od 1 do 9 różnych arkuszy aktywnego dokumentu.')
            rodzic=Gui.getMainWindow()
            opcje=['Półautomatyczny — wybór wymiarów','Automatyczny — zwykłe wymiary','Automatyczny — zwarte rozstawy']
            wybor,ok=Q.QInputDialog.getItem(rodzic,'Opracuj istniejące arkusze','Uzupełnij tylko brakujące, potwierdzone geometrycznie wymiary. Nie zmieniamy ręcznych wymiarów.',opcje,0,False)
            if not ok: return
            if App.ActiveDocument is None or App.ActiveDocument.Name!=doc.Name or any(not ten_sam(doc.getObject(p.Name),p) for p in strony): raise ValueError('Zmieniono dokument.')
            wynik=opracuj(strony,rodzic,zatwierdz=wybor==opcje[0],zwarte=wybor==opcje[2])
            raport_koncowy(strony,wynik,rodzic=rodzic)
        except Exception as e: komunikat('Opracowanie istniejących arkuszy',e)
