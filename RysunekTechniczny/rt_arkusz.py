"""Zmiana skali i rozmieszczenia istniejącego arkusza, bez odtwarzania wymiarów."""
import os
import math
import time
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q=QtGui
from rt_uklad import FORMATY, STYLE, SKALE, skale_stylu, opis_skali, skala_z_opisu, uklad_zwarty
from rt_szablony import NAZWY, nazwa_szablonu, rozpoznaj_szablon
from rt_zgodnosc import ustaw_enum
from rt_bryla import ten_sam, ksztalt_globalny, obwiednia_rzutu, osie_widoku
from rt_wymiary import grupa_z_wyboru, obwiednia_z_geometrii, nieprzesuniety, postaw, komunikat
from rt_warsztat import wymiary_widoku

KATALOG=os.path.dirname(__file__)


def dane_arkusza(page):
    """Tylko znane układy: nie przesuwamy nieznanych widoków ani tabliczek."""
    nazwa=rozpoznaj_szablon(page.Template.Template)
    g=grupa_z_wyboru(page); front=g.Anchor
    from rt_rzutowanie import z_arkusza
    z_arkusza(page)
    typy=[str(v.Type) for v in g.Views]
    if any(t not in ('Front','Left','Top') for t in typy) or typy.count('Front')!=1:
        raise ValueError('Obsługiwane są rzuty przód, lewy i góra.')
    sekcje=[v for v in page.Views if v.isDerivedFrom('TechDraw::DrawViewSection')]
    if len(sekcje)>1: raise ValueError('Automatyczny układ obsługuje jeden przekrój.')
    s=sekcje[0] if sekcje else None
    from rt_izometria import pomocnicza
    if any(not ten_sam(v,g) and not ten_sam(v,s) and not pomocnicza(v) and not v.isDerivedFrom('TechDraw::DrawViewDimension') for v in page.Views):
        raise ValueError('Arkusz zawiera dodatkowe elementy. Aby ich nie zasłonić, zmień układ ręcznie.')
    if any(abs(float(v.Rotation))>1e-8 for v in list(g.Views)+sekcje):
        raise ValueError('Obrócone rzuty wymagają rozmieszczenia ręcznego.')
    przekroj=None
    if s:
        if not ten_sam(s.BaseView,front): raise ValueError('Przekrój nie pochodzi z rzutu głównego.')
        ox,oy,_=osie_widoku(front.Direction,front.XDirection)
        n=App.Vector(s.SectionNormal).normalize()
        if abs(n.dot(ox))>.999: przekroj='Pionowy'
        elif abs(n.dot(oy))>.999: przekroj='Poziomy'
        else: raise ValueError('Przekrój skośny wymaga ręcznego układu.')
    rozmiary,_=obwiednia_rzutu([ksztalt_globalny(o) for o in g.Source],front.Direction,front.XDirection)
    return g,s,rozmiary,('Left' in typy),('Top' in typy),przekroj,nazwa


def polozenie_po_skali(x, a, b, mnoznik):
    """Wewnątrz obrysu proporcjonalnie, poza nim zachowaj odstęp w mm arkusza."""
    if x<a: return a*mnoznik+(x-a)
    if x>b: return b*mnoznik+(x-b)
    return x*mnoznik


def sprawdz_wartosc(wartosc):
    wartosc=float(wartosc)
    if not math.isfinite(wartosc): raise ValueError('Nieprawidłowa wartość wymiaru.')
    return wartosc


def zastosuj(page, dane, plan, przenies_reczne=True, limit_s=12, reczne_rzuty=False):
    poprzedni=rozpoznaj_szablon(page.Template.Template)[1]
    if poprzedni!=plan['styl'] and {'gost','lwow1931'}.intersection((poprzedni,plan['styl'])):
        raise ValueError('Ten profil ma inną tabliczkę. Utwórz nowy arkusz, aby zachować dane źródłowe.')
    g,s,*_=dane; doc=page.Document
    from rt_rzutowanie import plan_metody,z_arkusza
    metoda=z_arkusza(page); plan=plan_metody(plan,metoda)
    if metoda=='A' and plan['styl'] not in ('iso','warsztat'): raise ValueError('Zachowaj współczesny profil dla trzeciego kąta.')
    widoki=list(g.Views)+([s] if s else [])
    przed=[]; obwiednie=[]
    for v in widoki:
        b=obwiednia_z_geometrii(v); stara=float(v.getScale())
        if b is None or stara<=0: raise ValueError('Poczekaj na przeliczenie geometrii przed zmianą skali.')
        m=plan['skala']/stara; obwiednie.append((v,b,m))
        for d in wymiary_widoku(v):
            wartosc=sprawdz_wartosc(d.getRawValue())
            if any(k in d.State for k in ('Invalid','Error')): raise ValueError('Najpierw popraw błędny wymiar: '+d.Label)
            auto=nieprzesuniety(d); x,y=float(d.X),float(d.Y)
            xy=(polozenie_po_skali(x,b[0],b[1],m),polozenie_po_skali(y,b[2],b[3],m)) if auto or przenies_reczne else (x,y)
            przed.append((d,wartosc,auto,xy))
    doc.openTransaction('Skala i rozmieszczenie arkusza')
    try:
        page.Scale=plan['skala']; ustaw_enum(g,'ScaleType','Custom'); g.Scale=plan['skala']
        from rt_uklad import polozenia_rzutow
        g.AutoDistribute=False; g.spacingX=plan['odstep_x']; g.spacingY=plan['odstep_y']; g.X=plan['x']; g.Y=plan['y']
        xy_rzutow=polozenia_rzutow(plan,dane[2],metoda)
        for v in g.Views:
            if str(v.Type)!='Front': v.X,v.Y=xy_rzutow[str(v.Type)]
        if s:
            ustaw_enum(s,'ScaleType','Custom'); s.Scale=plan['skala']; s.X=plan['sx']; s.Y=plan['sy']
        t=page.Template; pola=dict(t.EditableTexts)
        doc.recompute()
        nowy=os.path.join(KATALOG,'szablony',nazwa_szablonu(plan['format'],plan['styl'],plan['pion'],plan.get('tabliczka',rozpoznaj_szablon(t.Template)[3])))
        zapis=getattr(page,'RTWyglad','')
        if isinstance(zapis,str) and zapis:
            from rt_wyglad_cad import szablon_z_zapisem
            from rt_wyglad import Wyglad
            nowy=szablon_z_zapisem(page,plan,nowy)
            if Wyglad.odczytaj(zapis).styl!=plan['styl']: page.RTWyglad=''
        if metoda=='A' and (not zapis or Wyglad.odczytaj(zapis).styl!=plan['styl']):
            from dataclasses import replace
            from rt_wyglad import domyslny,plik_szablonu
            from rt_wyglad_cad import katalog_szablonow
            w=replace(domyslny(plan['styl']),metoda=metoda)
            nowy=plik_szablonu(katalog_szablonow(),plan['format'],plan['pion'],plan.get('tabliczka','standard'),w)
            if 'RTWyglad' not in page.PropertiesList: page.addProperty('App::PropertyString','RTWyglad','Rysunek techniczny')
            page.RTWyglad=w.zapis()
        if t.Template!=nowy: t.Template=nowy; doc.recompute()
        pola.update(Skala=opis_skali(plan['skala']),Format=plan['format'])
        t.EditableTexts={k:pola.get(k,wartosc) for k,wartosc in dict(t.EditableTexts).items()}
        doc.recompute()
        # HLR działa asynchronicznie. Nie zatwierdzamy zmiany na podstawie starej geometrii.
        koniec=time.monotonic()+limit_s
        while True:
            gotowe=True
            for v,b,m in obwiednie:
                aktualna=obwiednia_z_geometrii(v)
                if (aktualna is None or abs(float(v.getScale())-plan['skala'])>1e-8 or
                    any(abs((aktualna[j+1]-aktualna[j])-(b[j+1]-b[j])*m)>max(.02,abs(b[j+1]-b[j])*m*1e-4) for j in (0,2))):
                    gotowe=False; break
            if gotowe:
                gotowe=all(math.isclose(sprawdz_wartosc(d.getRawValue()),w,rel_tol=1e-5,abs_tol=1e-5) and not any(k in d.State for k in ('Invalid','Error')) for d,w,_,_ in przed)
            if gotowe: break
            if time.monotonic()>=koniec: raise RuntimeError('Nie potwierdzono poprawnej geometrii lub wartości wymiarów po zmianie skali. Cofnięto zmianę.')
            QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
            time.sleep(.025)
            doc.recompute()
        for d,w,auto,xy in przed:
            if auto: postaw(d,xy)
            else: d.X,d.Y=xy
        doc.recompute()
        from rt_izometria import pomocnicza
        if any(pomocnicza(v) for v in page.Views):
            from rt_izometria_cad import dopasuj_izometrie
            dopasuj_izometrie(page)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return len(przed)


class RozmiescArkusz:
    def GetResources(self):
        return {'MenuText':'Skala i rozmieszczenie arkusza','ToolTip':'Zmień skalę i profil arkusza bez tworzenia rysunku od nowa','Pixmap':os.path.join(KATALOG,'ikona_arkusz.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1: raise ValueError('Zaznacz arkusz w drzewie modelu.')
            page=zaz[0]
            if page.TypeId!='TechDraw::DrawPage': raise ValueError('Zaznacz arkusz w drzewie modelu.')
            dane=dane_arkusza(page); g,s,rozmiary,lewy,gora,przekroj,nazwa=dane
            ok=Q.QDialog(Gui.getMainWindow()); ok.setWindowTitle('Skala i rozmieszczenie arkusza'); ok.setMinimumWidth(500)
            f=Q.QFormLayout(ok); format=Q.QComboBox(); format.addItems(['A4','A3','Auto']); format.setCurrentText(nazwa[0]); f.addRow('Format',format)
            styl=Q.QComboBox()
            for k,n in NAZWY.items():
                if k==nazwa[1] or (k not in ('lwow','1955','1980','gost','lwow1931') and nazwa[1] not in ('gost','lwow1931')): styl.addItem(n,k)
            styl.setCurrentIndex(styl.findData(nazwa[1])); f.addRow('Profil arkusza',styl)
            pion=Q.QCheckBox('Arkusz pionowy'); pion.setChecked(nazwa[2]=='P'); f.addRow(pion)
            skala=Q.QComboBox(); skala.addItems(['Auto','Auto – wypełnij arkusz']+[opis_skali(s) for s in skale_stylu(nazwa[1])]); skala.setEditable(True); f.addRow('Podziałka',skala)
            r=Q.QSpinBox(); r.setRange(14,40); r.setValue(14); r.setSuffix(' mm'); f.addRow('Rezerwa wokół rzutów',r)
            o=Q.QSpinBox(); o.setRange(22,70); o.setValue(22); o.setSuffix(' mm'); f.addRow('Minimalny odstęp rzutów',o)
            reczne=Q.QCheckBox('Dostosuj położenia ręcznych wymiarów do nowej skali'); reczne.setChecked(True); f.addRow(reczne)
            info=Q.QLabel(); info.setWordWrap(True); f.addRow(info)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.accepted.connect(ok.accept); b.rejected.connect(ok.reject); f.addRow(b)
            def planuj(*_):
                try:
                    tekst=skala.currentText().strip(); swobodna=tekst=='Auto – wypełnij arkusz'
                    manual=None if tekst in ('Auto','Auto – wypełnij arkusz') else skala_z_opisu(tekst)
                    plan=uklad_zwarty(*rozmiary,lewy,gora,przekroj,format.currentText(),styl.currentData(),pion.isChecked(),manual,swobodna,r.value(),o.value(),not swobodna)
                    nietypowa=not any(math.isclose(plan['skala'],x,rel_tol=1e-8) for x in skale_stylu(plan['styl']))
                    info.setText(f"Proponowany arkusz {plan['format']}, skala {opis_skali(plan['skala'])}. Obwiednia zespołu zajmie {100*plan['wypelnienie']:.0f}% obszaru roboczego.\n"+('Podziałka spoza zalecanej serii. ' if nietypowa else '')+'Sprawdź położenia wszystkich napisów po zmianie.'); b.button(Q.QDialogButtonBox.Ok).setEnabled(True); return plan
                except Exception as e: info.setText(str(e)); b.button(Q.QDialogButtonBox.Ok).setEnabled(False); return None
            for sygnal in (format.currentTextChanged,styl.currentIndexChanged,pion.toggled,skala.currentTextChanged,r.valueChanged,o.valueChanged): sygnal.connect(planuj)
            planuj()
            if not ok.exec_(): return
            plan=planuj()
            if plan is None: return
            zastosuj(page,dane,plan,reczne.isChecked())
            if 'TechDraw_RedrawPage' in Gui.listCommands(): Gui.runCommand('TechDraw_RedrawPage')
        except Exception as e: komunikat('Skala i rozmieszczenie arkusza',e)
