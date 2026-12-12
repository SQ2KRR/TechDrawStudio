"""Powiększone szczegóły z natywnych DrawViewDetail; bez zmiany rzutu źródłowego."""
from rt_zgodnosc import arkusz_widoku
import math
import time
import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q=QtGui
from rt_szczegoly_model import proponowana_skala, sprawdz_parametry, wolne_miejsce, symbol
from rt_uklad import opis_skali
from rt_zgodnosc import ustaw_enum
from rt_wymiary import obwiednia_z_geometrii, komunikat
from rt_warsztat import wybor_widoku, geometria_strony, wymiary_widoku, opis_istniejacego
from rt_plan_wymiarow import obszar_napisu
from rt_wskaznik import widok_grafiki, rez


def sugeruj_srodek(v,pod):
    """Natywne współrzędne wyboru są w mm modelu; przy braku wyboru środek widoku."""
    b=obwiednia_z_geometrii(v); s=float(v.getScale())
    if b is None or s<=0: raise ValueError('Poczekaj na gotową geometrię rzutu.')
    r=max(.1,min(b[1]-b[0],b[3]-b[2])/s/6)
    x=y=0.0
    if len(pod)==1:
        n=pod[0]
        if n.startswith('Vertex'):
            p=v.getVertexBySelection(n).Point; x,y=p.x,p.y
        elif n.startswith('Edge'):
            e=v.getEdgeBySelection(n)
            if isinstance(e.Curve,Part.Circle):
                c=e.Curve.Center; x,y=c.x,c.y; r=max(.1,e.Curve.Radius*1.35)
            else:
                c=e.valueAt((e.FirstParameter+e.LastParameter)/2); x,y=c.x,c.y
    return x,y,r


def pozycja_arkusza(v,r,s):
    page=arkusz_widoku(v); b=obwiednia_z_geometrii(v)
    przeszkody,granice=geometria_strony(v)
    if granice is None or b is None: return None
    # Obszary napisów źródła i zapas na groty oraz podpis szczegółu.
    przeszkody=[q for _,q in przeszkody]+[b]
    for o in wymiary_widoku(v): przeszkody.append(obszar_napisu(opis_istniejacego(o),(float(o.X),float(o.Y))))
    przeszkody=[(a-5,c+5,d-5,e+5) for a,c,d,e in przeszkody]
    lokalna=wolne_miejsce(granice,przeszkody,r*s+8,(b[1]+r*s+12,b[3]))
    if lokalna is None: return None
    from rt_dodatkowe_cad import na_arkusz
    return na_arkusz(v,lokalna)


def utworz_szczegol(v,x,y,r,s,xy,limit_s=12,obwiednia_max=None):
    sprawdz_parametry(x,y,r,s)
    if not all(math.isfinite(a) for a in xy): raise ValueError('Nieprawidłowe położenie szczegółu.')
    page=arkusz_widoku(v); doc=v.Document
    if page is None or v.isDerivedFrom('TechDraw::DrawViewDetail'): raise ValueError('Wybierz rzut podstawowy lub przekrój, a nie inny szczegół.')
    n=symbol([str(getattr(o,'Reference','')) for o in page.Views if o.isDerivedFrom('TechDraw::DrawViewDetail')]+[str(getattr(o,'SectionSymbol','')) for o in page.Views if o.isDerivedFrom('TechDraw::DrawViewSection')])
    doc.openTransaction('Szczegół '+n)
    try:
        d=doc.addObject('TechDraw::DrawViewDetail','SzczegolRT'); page.addView(d)
        zrodla=list(v.Source or [])
        if not zrodla:
            rodzic=next((o for o in v.InList if o.TypeId=='TechDraw::DrawProjGroup'),None)
            if rodzic is not None: zrodla=list(rodzic.Source or [])
        if not zrodla: raise ValueError('Nie znaleziono źródłowej geometrii rzutu.')
        d.Source=zrodla; d.BaseView=v; d.AnchorPoint=App.Vector(x,y,0); d.Radius=r; d.Reference=n
        ustaw_enum(d,'ScaleType','Custom'); d.Scale=s; d.X,d.Y=xy; d.Label='Szczegół '+n+' ('+opis_skali(s)+')'
        doc.recompute(); koniec=time.monotonic()+limit_s
        while True:
            b=obwiednia_z_geometrii(d)
            if b is not None and abs(float(d.getScale())-s)<1e-8 and not any(k in d.State for k in (('Invalid','Error','Touched') if obwiednia_max is not None else ('Invalid','Error'))): break
            if time.monotonic()>=koniec: raise RuntimeError('Nie uzyskano gotowej geometrii szczegółu; zmień środek lub promień i ponów. Pozostałe rzuty zachowano.')
            QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents); time.sleep(.025); doc.recompute()
        if obwiednia_max is not None and (any(abs(a)>obwiednia_max for a in b) or abs(float(d.X)-xy[0])>1e-6 or abs(float(d.Y)-xy[1])>1e-6):
            raise ValueError("Geometria szczegółu przekracza przewidzianą obwiednię.")
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return d


class Szczegol:
    def GetResources(self):
        return {'MenuText':'Szczegół powiększony 2:1 i więcej','ToolTip':'Wybierz rzut, krawędź lub wierzchołek. Ustaw zakres i niezależną podziałkę.'}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            v,pod=wybor_widoku()
            if v.isDerivedFrom('TechDraw::DrawViewDetail'): raise ValueError('Zaznacz rzut podstawowy lub przekrój.')
            page=arkusz_widoku(v)
            if page is None: raise ValueError('Widok nie należy do arkusza.')
            if abs(float(v.Rotation))>1e-8: raise ValueError('Dla obróconego rzutu użyj klasycznego narzędzia szczegółu TechDraw.')
            x,y,r=sugeruj_srodek(v,pod); baza=float(v.getScale())
            ok=Q.QDialog(Gui.getMainWindow()); ok.setWindowTitle('Szczegół powiększony'); f=Q.QFormLayout(ok)
            def liczba(n,v,a,b,cyfry=3,suf=' mm'):
                pole=Q.QDoubleSpinBox(); pole.setDecimals(cyfry); pole.setRange(a,b); pole.setValue(v); pole.setSuffix(suf); f.addRow(n,pole); return pole
            px=liczba('Środek X (lokalny model)',x,-1e6,1e6); py=liczba('Środek Y (lokalny model)',y,-1e6,1e6); pr=liczba('Promień w modelu',r,.001,1e6)
            sk=Q.QComboBox(); sk.setEditable(True); sk.addItems(['2:1','5:1','10:1','20:1','50:1','100:1']); sk.setCurrentText(opis_skali(proponowana_skala(baza))); f.addRow('Skala bezwzględna',sk)
            manual=Q.QCheckBox('Gdy brak miejsca, umieść w środku arkusza do ręcznego przesunięcia'); f.addRow(manual)
            info=Q.QLabel(); info.setWordWrap(True); f.addRow(info)
            guziki=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); guziki.accepted.connect(ok.accept); guziki.rejected.connect(ok.reject); f.addRow(guziki)
            from rt_uklad import skala_z_opisu
            def oblicz(*_):
                try:
                    s=skala_z_opisu(sk.currentText()); sprawdz_parametry(px.value(),py.value(),pr.value(),s)
                    try: xy=pozycja_arkusza(v,pr.value(),s)
                    except Exception: xy=None
                    tekst=f'Powiększenie względem rzutu: {s/baza:.2f}×. Średnica obszaru na papierze: {2*pr.value()*s:.2f} mm.'
                    if s<=baza: tekst+=' Uwaga: skala nie jest większa od rzutu źródłowego.'
                    if xy is None: tekst+=' Brak potwierdzonego wolnego miejsca. Zmniejsz obszar lub wybierz rozmieszczenie ręczne.'
                    info.setText(tekst); guziki.button(Q.QDialogButtonBox.Ok).setEnabled(xy is not None or manual.isChecked()); return s,xy
                except Exception as e: info.setText(str(e)); guziki.button(Q.QDialogButtonBox.Ok).setEnabled(False); return None
            for syg in (px.valueChanged,py.valueChanged,pr.valueChanged,sk.currentTextChanged,manual.toggled): syg.connect(oblicz)
            oblicz()
            if not ok.exec_(): return
            plan=oblicz()
            if not plan: return
            s,xy=plan
            if xy is None:
                if not manual.isChecked(): return
                from rt_szablony import rozpoznaj_szablon
                from rt_uklad import FORMATY
                fmt,_,ori,_=rozpoznaj_szablon(page.Template.Template); a,b=FORMATY[fmt]; a,b=(b,a) if ori=='P' else (a,b); xy=(a/2,b/2)
            d=utworz_szczegol(v,px.value(),py.value(),pr.value(),s,xy)
            Gui.Selection.clearSelection(); Gui.Selection.addSelection(d)
        except Exception as e: komunikat('Szczegół powiększony',e)
