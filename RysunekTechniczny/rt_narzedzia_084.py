"""Jawnie uruchamiane narzędzia diagnostyczne. Nie zmieniają układu automatu."""
from rt_zgodnosc import arkusz_widoku
import json


def _dialog(tytul,dane):
    import FreeCADGui as Gui
    from rt_warsztat import Q
    dlg=Q.QDialog(Gui.getMainWindow()); dlg.setWindowTitle(tytul); dlg.resize(740,520)
    lay=Q.QVBoxLayout(dlg); tekst=Q.QPlainTextEdit(json.dumps(dane,ensure_ascii=False,indent=2)); tekst.setReadOnly(True); lay.addWidget(tekst)
    b=Q.QPushButton('Zapisz JSON'); lay.addWidget(b)
    def zapis():
        from rt_rejestr_dowodow import zapisz
        sciezka,_=Q.QFileDialog.getSaveFileName(dlg,'Zapisz diagnostykę','TechDraw-diagnostyka.json','JSON (*.json)')
        if sciezka:
            try: zapisz(sciezka,dane)
            except Exception as e: Q.QMessageBox.warning(dlg,'Zapis',str(e))
    b.clicked.connect(zapis); zamknij=Q.QDialogButtonBox(Q.QDialogButtonBox.Close); zamknij.rejected.connect(dlg.reject); lay.addWidget(zamknij); dlg.exec_()


def _arkusze(zaz):
    if not 1<=len(zaz)<=9 or any(p.TypeId!='TechDraw::DrawPage' or p.Document.Name!=zaz[0].Document.Name for p in zaz):
        raise ValueError('Zaznacz od 1 do 9 arkuszy jednego dokumentu.')
    return zaz


def _minimum(zaz):
    from rt_plan_dokumentacji_cad import przygotuj
    from rt_proces_cad import gotowy
    from rt_minimum_rzutow import z_planu
    from rt_wybor_rzutow import dodatkowy
    for p in zaz: gotowy(p)
    pl=przygotuj(zaz); wid=pl[0]; zachowaj=set(); zaleznosci={}
    for v in wid.values():
        if dodatkowy(v) or getattr(v,'Perspective',False): zachowaj.add(v.Name)
        baza=getattr(v,'BaseView',None)
        if baza is not None:
            if baza.Name not in wid: raise ValueError('Nieustalona zależność widoku '+v.Name)
            zaleznosci[v.Name]={baza.Name}
    # Wszystkie natywne wymiary użytkownika, nie tylko rozpoznane przez plan.
    for p in zaz:
        for o in p.Views:
            if o.isDerivedFrom('TechDraw::DrawViewDimension'):
                if not o.References2D:
                    zachowaj.update(wid)
                for v,refs in o.References2D:
                    if v is None or v.Name not in wid: raise ValueError('Nieustalona referencja wymiaru '+o.Name)
                    zachowaj.add(v.Name)
            elif not o.isDerivedFrom('TechDraw::DrawViewPart') and o.TypeId!='TechDraw::DrawProjGroup':
                # Inne adnotacje mogą odwoływać się do geometrii. Nie ryzykuj
                # rekomendacji usuwania, jeżeli nie znamy ich powiązań.
                for zalezne in getattr(o,'OutList',()):
                    if zalezne.Name in wid: zachowaj.add(zalezne.Name)
    # Co najmniej jeden widok każdego arkusza, zachowujemy bazę grupy projekcji.
    for p in zaz:
        for o in p.Views:
            if o.TypeId=='TechDraw::DrawProjGroup':
                a=getattr(o,'Anchor',None)
                if a is not None and a.Name in wid: zachowaj.add(a.Name)
        lokalne=[v.Name for v in wid.values() if getattr(arkusz_widoku(v), "Name", None)==p.Name]
        if lokalne and not zachowaj.intersection(lokalne): zachowaj.add(sorted(lokalne)[0])
    d=z_planu(pl,zachowaj,zaleznosci)
    d['stan']='niepelne_pokrycie' if d['brak'] or not d['liczba_wymagan'] else 'propozycja_do_sprawdzenia'
    d['uwaga']='Nie usunięto żadnego rzutu. Inwentarz dotyczy rozpoznanych cech; podobieństwo widoków nie gwarantuje równoważności. Istniejące wymiary, przekroje i izometria zachowane.'
    return d


def _cechy(zaz):
    from rt_rozpoznanie_cad import szesciokaty,analiza_siatki
    from rt_bryla import ksztalt_globalny
    from rt_surface import kandydat_reliefu,kontrola_reliefu,zrodlo_reliefu
    if not 1<=len(zaz)<=4: raise ValueError('Zaznacz 1–4 bryły lub siatki.')
    wynik=[]
    for o in zaz:
        try:
            if kandydat_reliefu(o):
                z=zrodlo_reliefu(o); stan,opisy=kontrola_reliefu(o,len(z.Shape.Faces))
                dane=dict(stan=stan,typ='relief Surface Studio',zrodlo=z.Name,uwagi=opisy,
                    reprezentacja='Istniejąca bryła bazowa; rysunek nie zawiera rzeczywistego reliefu. Wymiary powierzchni wymagają zatwierdzenia.')
            elif o.TypeId.startswith('Mesh::'):
                dane=dict(typ='siatka',stan='diagnostyka',kandydaci=analiza_siatki(o))
            else:
                cechy,uwagi=szesciokaty(ksztalt_globalny(o)); dane=dict(typ='BREP',stan='diagnostyka',kandydaci=cechy,uwagi=uwagi)
            wynik.append(dict(obiekt=o.Name,**dane))
        except Exception as e: wynik.append(dict(obiekt=o.Name,stan='nieustalone',uwaga=str(e)))
    return dict(obiekty=wynik,zastrzezenie='Nie dopisano wymiarów ani nie zmieniono modelu. Brak kandydata nie dowodzi braku cechy.')


class Narzedzie:
    def __init__(self,tryb): self.tryb=tryb
    def GetResources(self):
        t={'minimum':('Minimalny zestaw rzutów (audyt)','Porównuje pokrycie rozpoznanych wymagań na istniejących rzutach, niczego nie usuwa.'),
           'cechy':('Rozpoznanie dodatkowych cech','Diagnostyka sześciokątów BREP, obrysów siatki oraz metadanych reliefu.'),
           'zapis':('Sprawdź zapis FCStd na kopii','Otwiera tymczasową kopię ostatnio zapisanego dokumentu i porównuje migawki.'),
           'proxy':('Uproszczona ilustracja SVG','Wyłącznie prezentacja: bryła bazowa reliefu lub jawnie wskazane ściany do pominięcia.')}
        a,b=t[self.tryb]; return dict(MenuText=a,ToolTip=b)
    def IsActive(self):
        import FreeCAD as App
        return App.ActiveDocument is not None
    def Activated(self):
        import FreeCAD as App
        import FreeCADGui as Gui
        from rt_wymiary import komunikat
        t=self.GetResources()['MenuText']
        try:
            zaz=tuple(Gui.Selection.getSelection())
            if self.tryb=='cechy': d=_cechy(zaz)
            elif self.tryb=='minimum': d=_minimum(_arkusze(zaz))
            elif self.tryb=='proxy':
                from rt_warsztat import Q
                from rt_proxy_rysunkowe import z_wyboru
                from pathlib import Path
                if Q.QMessageBox.question(Gui.getMainWindow(),t,'Ilustracja celowo pomija wybrane cechy. Nie używaj jej do produkcji. Operacje OCCT mogą chwilowo blokować interfejs. Kontynuować?',Q.QMessageBox.Yes|Q.QMessageBox.No,Q.QMessageBox.No)!=Q.QMessageBox.Yes: return
                svg,d=z_wyboru(Gui.Selection.getSelectionEx())
                from rt_eksport import dialog_zapisu
                sciezka=dialog_zapisu(Gui.getMainWindow(),'Uproszczona-ilustracja','svg',
                                      lambda plik: Path(plik).write_text(svg,encoding='utf-8'))
                if not sciezka: return
                d['zapisano']=sciezka
            else:
                from rt_warsztat import Q
                from rt_audyt_zapisu import sprawdz_kopie
                p=_arkusze(zaz)
                if Q.QMessageBox.question(Gui.getMainWindow(),t,'Czy otworzyć kopię zapisanego, zaufanego dokumentu? Oryginał nie będzie zapisywany. Sprawdzenie może potrwać.',Q.QMessageBox.Yes|Q.QMessageBox.No,Q.QMessageBox.No)!=Q.QMessageBox.Yes: return
                d=sprawdz_kopie(p[0].Document,[o.Name for o in p])
            _dialog(t,d)
        except Exception as e: komunikat(t,e)
