"""Jawny rejestr decyzji w FCStd, niezależny od wyglądu arkusza."""
from hashlib import sha256
import json
from rt_wymagania import POLE, POLA, STANY, POCHODZENIA, OBOWIAZKOWE, Decyzja, puste, odczyt, zapis, tekst_do_rysunku


def podpis(m):
    # Skala, układ i dodatkowe wymiary nie zmieniają wymagań części.
    if not m.get('zrodla'): raise ValueError('Brak potwierdzonego źródła.')
    pola=m['pola']
    dane=[m['zrodla'],{k:pola.get(k,'') for k in ('Nazwa','Numer','Material','Tolerancje','Technologia','Rewizja')}]
    return sha256(json.dumps(dane,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()


def migawka(page):
    from rt_punkt_kontrolny_cad import migawka as odczytaj
    return podpis(odczytaj(page)[0]),getattr(page,POLE,'')


def sprawdz_zestaw(strony):
    strony=tuple(strony)
    if not 1<=len(strony)<=9 or len({p.Name for p in strony})!=len(strony) or any(p.TypeId!='TechDraw::DrawPage' or p.Document.Name!=strony[0].Document.Name for p in strony):
        raise ValueError('Wybierz 1–9 różnych arkuszy jednego dokumentu.')
    return strony


def odczytaj_zestaw(strony):
    strony=sprawdz_zestaw(strony)
    oczekiwane=tuple(migawka(p) for p in strony)
    if len({s for s,_ in oczekiwane})!=1:
        raise ValueError('Arkusze nie mają identycznego źródła i pól technologicznych. Najpierw uzgodnij tabliczki.')
    zapisy={t for _,t in oczekiwane if t}
    if len(zapisy)>1:
        raise ValueError('Arkusze mają różne zapisy decyzji. Najpierw sprawdź każdy z osobna.')
    return oczekiwane


def tekst_zestawu(strony):
    """Nie kopiuj nieaktualnych, częściowych ani różnych decyzji arkuszy."""
    dane=odczytaj_zestaw(strony)
    podpis,tekst=dane[0]
    if not tekst or any((s,t)!=(podpis,tekst) for s,t in dane):
        raise ValueError('Najpierw zapisz spójne decyzje na wszystkich wskazanych arkuszach.')
    return tekst_do_rysunku(tekst,podpis)


def utrwal_zestaw(strony,oczekiwane,decyzje):
    strony=sprawdz_zestaw(strony)
    if odczytaj_zestaw(strony)!=oczekiwane: raise ValueError('Arkusz lub wymagania zmieniły się podczas edycji.')
    tekst=zapis(oczekiwane[0][0],decyzje); doc=strony[0].Document
    doc.openTransaction('Zapis decyzji technologicznych')
    try:
        for page in strony:
            if POLE not in page.PropertiesList:
                page.addProperty('App::PropertyString',POLE,'Rysunek techniczny','Jawne wymagania konstruktora (JSON)')
            setattr(page,POLE,tekst)
        doc.recompute()
        if any(migawka(page)!=(oczekiwane[0][0],tekst) for page in strony): raise ValueError('Nie potwierdzono zapisu wymagań.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise


def utrwal(page,oczekiwane,decyzje):
    return utrwal_zestaw((page,),(oczekiwane,),decyzje)


class DecyzjeTechnologiczne:
    def GetResources(self):
        return {'MenuText':'Decyzje technologiczne','ToolTip':'Zapisz jawne wymagania części i uzasadnij pozycje, które nie dotyczą rysunku.'}
    def IsActive(self):
        import FreeCAD as App
        return App.ActiveDocument is not None
    def Activated(self):
        import FreeCAD as App
        import FreeCADGui as Gui
        from rt_warsztat import Q
        from rt_bryla import ten_sam
        from rt_wymiary import komunikat
        try:
            strony=sprawdz_zestaw(Gui.Selection.getSelection()); przed=odczytaj_zestaw(strony)
            decyzje=puste(); opis='Wprowadź decyzje konstruktora. Rejestr dotyczy całej części, nie pojedynczych ścian. Nie importuje PMI automatycznie. Propozycje i konflikty nie trafiają do adnotacji.'
            tekst=next((t for _,t in przed if t),'')
            if tekst:
                try:
                    stary,decyzje=odczyt(tekst)
                    if stary!=przed[0][0]: opis='Zmieniono część lub tabliczkę. Przejrzyj i ponownie potwierdź wszystkie decyzje.'
                except ValueError as e:
                    if Q.QMessageBox.question(Gui.getMainWindow(),'Uszkodzony zapis',str(e)+'\nRozpocząć edycję pustego rejestru? Dotychczasowy zapis zostanie zastąpiony dopiero po zapisaniu.',Q.QMessageBox.Yes|Q.QMessageBox.No,Q.QMessageBox.No)!=Q.QMessageBox.Yes: return
            opis+=f' Zapis obejmie {len(strony)} ark. Zmiany wymagają jawnego zatwierdzenia.'
            dlg=Q.QDialog(Gui.getMainWindow()); dlg.setWindowTitle('Decyzje technologiczne'); dlg.resize(760,590)
            lay=Q.QVBoxLayout(dlg); info=Q.QLabel(opis); info.setWordWrap(True); lay.addWidget(info)
            scroll=Q.QScrollArea(); scroll.setWidgetResizable(True); zaw=Q.QWidget(); f=Q.QFormLayout(zaw); scroll.setWidget(zaw); lay.addWidget(scroll)
            ed={}
            for k,n in POLA:
                w=Q.QWidget(); h=Q.QVBoxLayout(w); h.setContentsMargins(0,0,0,0)
                stan=Q.QComboBox()
                for s,t in zip(STANY,('Nieustalone','Określono','Nie dotyczy','Propozycja','Konflikt')):
                    if s!='nie_dotyczy' or k not in OBOWIAZKOWE: stan.addItem(t,s)
                stan.setCurrentIndex(max(0,stan.findData(decyzje[k].stan)))
                pole=Q.QLineEdit(decyzje[k].tresc); pole.setMaxLength(1000); pole.setPlaceholderText('Treść wymagania lub uzasadnienie')
                pochodzenie=Q.QComboBox()
                for klucz,etykieta in zip(POCHODZENIA,('Konstruktor','PMI (jawny odczyt)','Profil zatwierdzany','Heurystyka','Sprzeczne źródła')):
                    pochodzenie.addItem(etykieta,klucz)
                pochodzenie.setCurrentIndex(pochodzenie.findData(decyzje[k].pochodzenie))
                ref=Q.QLineEdit(decyzje[k].odniesienie); ref.setMaxLength(500); ref.setPlaceholderText('Identyfikator źródła / wersja profilu / konflikt')
                norma=Q.QLineEdit(decyzje[k].norma); norma.setMaxLength(160); norma.setPlaceholderText('Wydanie normy (jeśli właściwe)')
                h.addWidget(stan); h.addWidget(pole)
                # Podstawowa decyzja pozostaje na wierzchu; źródła i normy
                # ujawniamy na żądanie albo gdy już zapisano takie dane.
                szczegoly=Q.QWidget(); kol=Q.QFormLayout(szczegoly); kol.setContentsMargins(0,0,0,0)
                kol.addRow('Pochodzenie',pochodzenie); kol.addRow('Odniesienie',ref); kol.addRow('Norma',norma)
                przycisk=Q.QToolButton(); przycisk.setText('Źródło i norma'); przycisk.setCheckable(True)
                otwarte=(decyzje[k].pochodzenie!='konstruktor' or bool(decyzje[k].odniesienie or decyzje[k].norma) or decyzje[k].stan in ('propozycja','konflikt'))
                przycisk.setChecked(otwarte); szczegoly.setVisible(otwarte)
                przycisk.toggled.connect(szczegoly.setVisible)
                stan.currentIndexChanged.connect(lambda _,s=stan,b=przycisk: b.setChecked(True) if s.currentData() in ('propozycja','konflikt') else None)
                h.addWidget(przycisk); h.addWidget(szczegoly)
                for nazwa, widget in zip(('stan','tresc','pochodzenie','odniesienie','norma'), (stan,pole,pochodzenie,ref,norma)):
                    widget.setObjectName('RTDecyzja_'+k+'_'+nazwa)
                f.addRow(n,w); ed[k]=(stan,pole,pochodzenie,ref,norma)
            from rt_profile_technologiczne import dodaj_przyciski, sprawdz_zmiany_zrodla
            def odczyt_zapisanych_profili():
                if App.ActiveDocument is None or any(not ten_sam(App.ActiveDocument.getObject(p.Name),p) for p in strony):
                    raise ValueError('Zmieniono dokument.')
                if odczytaj_zestaw(strony)!=przed:
                    raise ValueError('Zapis zmienił się podczas edycji.')
                tekst_zestawu(strony)
                return odczyt(przed[0][1])[1]
            sprawdz_profile=dodaj_przyciski(Q, dlg, lay, ed, odczyt_zapisanych_profili, komunikat)
            kopiuj=Q.QPushButton('Kopiuj zapisane wymagania do adnotacji')
            kopiuj.setToolTip('Kopiuje tekst aktualnego, kompletnego zapisu, nie niezapisane zmiany. Wstaw i sprawdź adnotację samodzielnie.')
            lay.addWidget(kopiuj)
            def kopiuj_zapisane():
                try:
                    if App.ActiveDocument is None or any(not ten_sam(App.ActiveDocument.getObject(p.Name),p) for p in strony): raise ValueError('Zmieniono dokument.')
                    if odczytaj_zestaw(strony)!=przed: raise ValueError('Zapis zmienił się podczas edycji. Otwórz rejestr ponownie.')
                    Q.QApplication.clipboard().setText(tekst_zestawu(strony))
                    info.setText('Skopiowano zapisane wymagania. Wstaw i zweryfikuj adnotację na rysunku; rejestr nie potwierdza jej obecności.')
                except Exception as e: komunikat('Kopiowanie wymagań',e)
            kopiuj.clicked.connect(kopiuj_zapisane)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Save|Q.QDialogButtonBox.Cancel); b.rejected.connect(dlg.reject); lay.addWidget(b)
            def zapisz():
                try:
                    if App.ActiveDocument is None or any(not ten_sam(App.ActiveDocument.getObject(p.Name),p) for p in strony): raise ValueError('Zmieniono dokument.')
                    nowe={k:Decyzja(s.currentData(),p.text(),z.currentData(),r.text(),n.text()) for k,(s,p,z,r,n) in ed.items()}
                    sprawdz_profile(nowe); sprawdz_zmiany_zrodla(decyzje,nowe)
                    utrwal_zestaw(strony,przed,nowe); dlg.accept()
                except Exception as e: komunikat('Decyzje technologiczne',e)
            b.accepted.connect(zapisz); dlg.exec_()
        except Exception as e: komunikat('Decyzje technologiczne',e)
