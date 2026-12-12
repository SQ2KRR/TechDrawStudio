"""Oznaczenia gwintów na natywnych wymiarach; dane operacji modelu są podpowiedziami."""
import math
import os
import re
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui
try:
    from PySide import QtWidgets as Q
except ImportError:
    Q=QtGui
from rt_wymiary import komunikat

KATALOG=os.path.dirname(__file__)


def dane_gwintow(zrodla):
    """Przegląd historii źródeł; bez automatycznego kojarzenia operacji z rzutem."""
    kolejka=list(zrodla); odwiedzone=set(); wynik=[]
    while kolejka and len(odwiedzone)<2000:
        o=kolejka.pop(0)
        if o.Name in odwiedzone: continue
        odwiedzone.add(o.Name)
        kolejka.extend(getattr(o,'Group',[])); kolejka.extend(getattr(o,'OutList',[]))
        if o.TypeId=='PartDesign::Hole' and getattr(o,'Threaded',False):
            pola=['ThreadType','ThreadSize','ThreadDiameter','ThreadPitch','ThreadClass','ThreadDirection','ThreadDepthType','ThreadDepth']
            dane='; '.join(f'{k}: {getattr(o,k)}' for k in pola if k in o.PropertiesList)
            wynik.append(f'{o.Label} – {dane}')
        elif o.TypeId in ('PartDesign::SubtractiveHelix','PartDesign::AdditiveHelix'):
            dane='; '.join(f'{k}: {getattr(o,k)}' for k in ('Pitch','Height','Turns','LeftHanded','Mode') if k in o.PropertiesList)
            wynik.append(f'{o.Label} – helisa (nie potwierdza rodzaju gwintu): {dane}')
    return wynik


def oznaczenie_m(d,p=None,klasa='',lewy=False):
    if not math.isfinite(d) or d<=0: raise ValueError('Średnica nominalna musi być dodatnia.')
    if p is not None and (not math.isfinite(p) or p<=0 or p>=d): raise ValueError('Skok musi być dodatni i mniejszy od średnicy.')
    if klasa and not re.fullmatch(r'[0-9][A-Za-z](?:[0-9][A-Za-z])?',klasa): raise ValueError('Nieprawidłowy zapis klasy, np. 6H lub 6g.')
    zapis=lambda x:f'{x:g}'.replace('.',',')
    return 'M'+zapis(d)+((' × '+zapis(p)) if p is not None else '')+((' - '+klasa) if klasa else '')+(' LH' if lewy else '')


def ustaw_oznaczenie(wym,tekst):
    """Natywny wymiar zachowuje odniesienia; nadpisywany jest wyłącznie jego tekst."""
    if not tekst.strip() or len(tekst)>80 or any(c in tekst for c in '\n\r%'):
        raise ValueError('Podaj jednoznaczne oznaczenie gwintu (maks. 80 znaków, bez znaczników formatu).')
    if wym.Type not in ('Diameter','Distance','DistanceX','DistanceY'):
        raise ValueError('Wybierz średnicę lub odległość odpowiadającą średnicy gwintu.')
    if not math.isfinite(float(wym.getRawValue())) or float(wym.getRawValue())<=0:
        raise ValueError('Nieprawidłowa wartość wybranego wymiaru.')
    doc=wym.Document; doc.openTransaction('Oznaczenie gwintu')
    try:
        if not getattr(wym,'RTGwint','') and wym.Arbitrary:
            raise ValueError('Wymiar ma już własny tekst. Najpierw przywróć pomiar w edytorze TechDraw.')
        if 'RTGwint' not in wym.PropertiesList:
            for k,typ in [('RTGwint','String'),('RTGwintFormat','String'),('RTGwintPomiar','Float')]:
                wym.addProperty('App::Property'+typ,k,'Rysunek techniczny'); wym.setEditorMode(k,2)
        if not getattr(wym,'RTGwint',''): wym.RTGwintFormat=wym.FormatSpec
        wym.RTGwint=tekst; wym.RTGwintPomiar=float(wym.getRawValue()); wym.FormatSpec=tekst; wym.Arbitrary=True
        doc.recompute(); doc.commitTransaction()
    except Exception: doc.abortTransaction(); raise


def przywroc_oznaczenie(wym):
    if not getattr(wym,'RTGwint',''): return
    doc=wym.Document; doc.openTransaction('Przywrócenie wymiaru liczbowego')
    try:
        wym.FormatSpec=wym.RTGwintFormat; wym.Arbitrary=False; wym.RTGwint=''
        doc.recompute(); doc.commitTransaction()
    except Exception: doc.abortTransaction(); raise


class Gwint:
    def GetResources(self):
        return {'MenuText':'Oznacz gwint','ToolTip':'Nadaj wymiarowi oznaczenie gwintu na podstawie danych modelu lub specyfikacji','Pixmap':os.path.join(KATALOG,'ikona_gwint.svg')}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1 or not zaz[0].isDerivedFrom('TechDraw::DrawViewDimension'):
                raise ValueError('Najpierw utwórz i zaznacz wymiar średnicy gwintu (Ø lub odległość między punktami w widoku bocznym).')
            wym=zaz[0]
            if wym.Type not in ('Diameter','Distance','DistanceX','DistanceY'):
                raise ValueError('Zaznacz wymiar średnicy lub odległość odpowiadającą średnicy.')
            zrodla=[]
            for v,_ in wym.References2D or []: zrodla.extend(getattr(v,'Source',[]))
            ok=Q.QDialog(Gui.getMainWindow()); ok.setWindowTitle('Oznaczenie gwintu'); ok.setMinimumWidth(570); f=Q.QFormLayout(ok)
            info=Q.QLabel(f'Zmierzona geometria: {float(wym.getRawValue()):g} mm. To nie musi być średnica nominalna gwintu.\nWybierz właściwe dane ze specyfikacji lub historii modelu.'); info.setWordWrap(True); f.addRow(info)
            historia=Q.QPlainTextEdit('\n'.join(dane_gwintow(zrodla)) or 'Brak rozpoznanych operacji gwintowanych.'); historia.setReadOnly(True); historia.setMaximumHeight(110); f.addRow('Dane modelu',historia)
            d=Q.QDoubleSpinBox(); d.setRange(.01,2000); d.setDecimals(6); d.setValue(min(2000,max(.01,float(wym.getRawValue())))); d.setSuffix(' mm'); f.addRow('Średnica nominalna M',d)
            p=Q.QLineEdit(); p.setPlaceholderText('np. 1,5 – wpisz ze specyfikacji'); f.addRow('Skok [mm]',p)
            bez=Q.QCheckBox('Pomiń skok (tylko gdy dopuszczalny w oznaczeniu)'); bez.toggled.connect(p.setDisabled); f.addRow(bez)
            klasa=Q.QLineEdit(); f.addRow('Klasa tolerancji (opcjonalnie)',klasa)
            lewy=Q.QCheckBox('Gwint lewy'); f.addRow(lewy)
            tekst=Q.QLineEdit(getattr(wym,'RTGwint','')); f.addRow('Oznaczenie wykonawcze',tekst)
            from rt_dane_gwintow import historia as historia_metryczna
            dane=historia_metryczna(zrodla)
            if dane:
                wybor=Q.QComboBox(); wybor.addItem('Wybierz właściwą operację z historii')
                for g in dane: wybor.addItem(f'{g.etykieta} [{g.operacja}] — '+oznaczenie_m(g.srednica,g.skok,g.klasa,g.lewy))
                f.addRow('Dane jawnego gwintu ISO',wybor)
                info_danych=Q.QLabel('Dane z historii nie dowodzą powiązania z zaznaczoną krawędzią. Wybierz właściwą operację i potwierdź oznaczenie.'); info_danych.setWordWrap(True); f.addRow(info_danych)
                def wczytaj(i):
                    if i<=0: return
                    g=dane[i-1]; d.setValue(g.srednica); p.setText(f'{g.skok:g}'); bez.setChecked(False); klasa.setText(g.klasa); lewy.setChecked(g.lewy)
                    tekst.setText(oznaczenie_m(g.srednica,g.skok,g.klasa,g.lewy)); potw.setChecked(False)
                wybor.currentIndexChanged.connect(wczytaj)

            generuj=Q.QPushButton('Ułóż oznaczenie metryczne z powyższych danych'); f.addRow(generuj)
            def generuj_tekst():
                try: tekst.setText(oznaczenie_m(d.value(),None if bez.isChecked() else float(p.text().strip().replace(',','.')),klasa.text().strip(),lewy.isChecked()))
                except Exception as e: komunikat('Oznaczenie gwintu',e)
            generuj.clicked.connect(generuj_tekst)
            potw=Q.QCheckBox('Potwierdzam powiązanie z wybraną cechą, rodzaj, średnicę nominalną i skok gwintu.'); f.addRow(potw)
            tekst.textChanged.connect(lambda _:potw.setChecked(False))
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.button(Q.QDialogButtonBox.Ok).setEnabled(False); potw.toggled.connect(b.button(Q.QDialogButtonBox.Ok).setEnabled); b.accepted.connect(ok.accept); b.rejected.connect(ok.reject); f.addRow(b)
            if getattr(wym,'RTGwint',''):
                przywroc=Q.QPushButton('Przywróć pierwotny wymiar liczbowy'); f.addRow(przywroc)
                def cofaj():
                    przywroc_oznaczenie(wym); ok.reject()
                przywroc.clicked.connect(cofaj)
            if ok.exec_(): ustaw_oznaczenie(wym,tekst.text().strip())
        except Exception as e: komunikat('Oznaczenie gwintu',e)
