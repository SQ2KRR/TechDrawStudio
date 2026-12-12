"""Wielostronicowy plan wymiarów wyłącznie jawnie wskazanych arkuszy."""
from rt_zgodnosc import arkusz_widoku
import FreeCAD as App
from rt_jezyk import tr
import FreeCADGui as Gui
from rt_plan_dokumentacji import scal
from rt_plan_calego_cad import przygotuj_arkusz, raport_plan, podpis_plan, zastosuj_grupy
from rt_warsztat import Q, QtCore
from rt_wymiary import komunikat


def przygotuj(strony,postep=None,*,zwarte=False,fazy=False,pamiec=None):
    if not 1<=len(strony)<=9 or len({p.Name for p in strony})!=len(strony): raise ValueError('Wybierz od 1 do 9 różnych arkuszy.')
    if any(p.TypeId!='TechDraw::DrawPage' or p.Document.Name!=strony[0].Document.Name for p in strony): raise ValueError('Wybierz arkusze jednego dokumentu.')
    # Wywołujący może współdzielić czyste dane BREP między kontrolami
    # tego samego przebiegu. Natywne referencje są zawsze czytane na nowo.
    if pamiec is None: pamiec={}
    plany=[]
    for i,p in enumerate(strony,1):
        if postep is not None and not postep(tr('Analiza arkusza')+f' {i}/{len(strony)}: {p.Label}'):
            raise InterruptedError('Anulowano analizę dokumentacji.')
        plany.append((p.Label,przygotuj_arkusz(p,pamiec=pamiec,zwarte=zwarte,fazy=fazy) if fazy else (przygotuj_arkusz(p,pamiec=pamiec,zwarte=True) if zwarte else przygotuj_arkusz(p,pamiec=pamiec))))
    return scal(plany)


def wykonaj(strony,widoki,wybrane,wpisy,postep=None):
    from rt_dodatkowe_cad import otworz
    grupy={p.Name:[] for p in strony}; wynik=[]
    for k in wybrane:
        page=arkusz_widoku(widoki[k.widok])
        if page is None or page.Name not in grupy: raise ValueError('Widok zmienił arkusz.')
        grupy[page.Name].append(k)
    for i,p in enumerate(strony,1):
        if not grupy[p.Name]: continue
        if postep is not None and not postep(tr('Wymiarowanie arkusza')+f' {i}/{len(strony)}: {p.Label}'):
            wynik.append('Anulowano przed kolejnym arkuszem; zachowano udane transakcje.'); break
        try:
            otworz(p)
            wynik.extend(p.Label+': '+s for s in zastosuj_grupy(widoki,grupy[p.Name],wpisy))
        except Exception as e: wynik.append(p.Label+': nie wykonano — '+str(e))
    return wynik


class PlanDokumentacji:
    def __init__(self,zwarte=False,fazy=False):
        self.zwarte=zwarte; self.fazy=fazy
    def GetResources(self):
        if self.fazy:
            return {'MenuText':'Zwarte fazy 45°','ToolTip':'Dodaj natywny wymiar symetrycznej fazy z potwierdzonymi dwiema składowymi.'}
        if self.zwarte:
            return {'MenuText':'Zwarte rozstawy otworów','ToolTip':'Proponuj nowe natywne oznaczenia potwierdzonych grup kołowych; istniejących wymiarów nie zmieniamy.'}
        return {'MenuText':'Plan wymiarów kilku arkuszy','ToolTip':'Zaznacz arkusze tej samej dokumentacji. Jeden wspólny plan i kontrola powtórzeń rozpoznanych cech.'}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            strony=list(Gui.Selection.getSelection()); wid,inw,kand,wyb,wpisy,uw=przygotuj(strony,zwarte=self.zwarte,fazy=self.fazy)
            propo=[p for p in wyb.values() if p.stan=='propozycja' and (not (self.zwarte or self.fazy) or (wpisy[p][0].dowod_oznaczenia is not None and wpisy[p][0].dowod_oznaczenia.rodzaj==('faza45' if self.fazy else 'rozstaw')))]
            dlg=Q.QDialog(Gui.getMainWindow()); dlg.setWindowTitle('Plan wymiarów dokumentacji'); dlg.resize(840,650); lay=Q.QVBoxLayout(dlg)
            inf=Q.QLabel('Arkusze: '+', '.join(p.Label for p in strony)+'. Istniejące wymiary pozostają bez zmian. Bazy funkcjonalne i wymiary nierozpoznanych cech wymagają kontroli.'); inf.setWordWrap(True); lay.addWidget(inf)
            lista=Q.QListWidget(); lay.addWidget(lista)
            for k in propo:
                v=wid[k.widok]; it=Q.QListWidgetItem(arkusz_widoku(v).Label+' / '+v.Label+' — '+wpisy[k][2]); it.setFlags(it.flags()|QtCore.Qt.ItemIsUserCheckable); it.setCheckState(QtCore.Qt.Checked); lista.addItem(it)
            ed=Q.QPlainTextEdit(raport_plan(inw,wyb,uw,kand)); ed.setReadOnly(True); lay.addWidget(ed)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.button(Q.QDialogButtonBox.Ok).setEnabled(bool(propo)); b.accepted.connect(dlg.accept); b.rejected.connect(dlg.reject); lay.addWidget(b)
            if not dlg.exec_(): return
            if App.ActiveDocument is None or App.ActiveDocument.Name!=strony[0].Document.Name: raise ValueError('Zmieniono dokument.')
            wid2,_,_,wyb2,wpisy2,_=przygotuj(strony,zwarte=self.zwarte,fazy=self.fazy)
            if podpis_plan(wyb,wpisy)!=podpis_plan(wyb2,wpisy2): raise ValueError('Zmieniono geometrię lub wymiary. Ponów plan.')
            wybrane=[wyb2[k.klucz] for i,k in enumerate(propo) if lista.item(i).checkState()==QtCore.Qt.Checked]
            wynik=wykonaj(strony,wid2,wybrane,wpisy2)
            Q.QMessageBox.information(Gui.getMainWindow(),'Plan dokumentacji','\n'.join(wynik) or 'Nie wybrano wymiarów.')
        except Exception as e: komunikat('Plan dokumentacji',e)
