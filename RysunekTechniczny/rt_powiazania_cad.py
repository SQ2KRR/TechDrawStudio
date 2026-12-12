"""Adapter 3D–2D dla zwykłego rzutu ortogonalnego TechDraw.
Bez modyfikacji dokumentu podczas analizy. Nie obsługuje przekrojów/szczegółów.
"""
import FreeCAD as App
import Part
from math import isfinite, dist
from rt_bryla import ksztalt_globalny, obwiednia_rzutu, osie_widoku
from rt_cechy_cad import analizuj_ksztalty, analizuj_zespoly_ksztaltow, xyz
from rt_powiazania import Obrzeze, OkragRzutu, przypisz, TOL_POZ
from rt_warsztat import widoczne_luki, plan, utworz_wymiary
from rt_wymiary import obwiednia_z_geometrii, parametry_pisma, tekst_wartosci, luki_widoku
from rt_wskaznik import istniejacy_wymiar
from rt_plan_wymiarow import Wymiar


def kontekst(v, pamiec=None):
    if not v.isDerivedFrom('TechDraw::DrawViewPart') or any(v.isDerivedFrom(t) for t in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail')):
        raise ValueError('Wybierz zwykły rzut ortogonalny, nie przekrój ani szczegół.')
    if getattr(v,'Perspective',False) or abs(float(v.Rotation))>1e-8:
        raise ValueError('Perspektywa i obrót rzutu na arkuszu nie są jeszcze obsługiwane.')
    obs=list(v.Source)
    if len(obs)!=1 or getattr(v,'XSource',[]): raise ValueError('Na razie obsługiwany jest rzut pojedynczego źródła bez dodatkowych obiektów.')
    if v.XDirection.Length<1e-9: raise ValueError('Brak ustalonej osi poziomej rzutu.')
    s=float(v.getScale())
    if not isfinite(s) or s<=0: raise ValueError('Nieprawidłowa skala rzutu.')
    shape=ksztalt_globalny(obs[0]); (w,h,_),centrum=obwiednia_rzutu([shape],v.Direction,v.XDirection)
    obw=obwiednia_z_geometrii(v); ocz=(-w*s/2,w*s/2,-h*s/2,h*s/2)
    if obw is None or any(abs(a-b)>max(TOL_POZ*s,1e-5) for a,b in zip(obw,ocz)):
        raise ValueError('Nie potwierdzono układu współrzędnych rzutu. Przelicz model i arkusz; nie tworzymy wymiarów.')
    # Geometria źródłowa może zmienić się od ostatniego recompute; odrzucamy
    # obiekty wymagające przeliczenia, zamiast pracować na nieaktualnym HLR.
    if any('Touched' in list(o.State) or 'Invalid' in list(o.State) or 'Error' in list(o.State) for o in [v,*obs]):
        raise ValueError('Model lub rzut wymaga przeliczenia albo zawiera błąd.')
    from rt_pamiec_brep import odczytaj
    def analiza():
        ksztalty={obs[0].Name:shape}
        cechy,uwagi=analizuj_ksztalty(ksztalty.items()); return analizuj_zespoly_ksztaltow(ksztalty,cechy),uwagi
    zs,uwagi=odczytaj(pamiec,obs[0].Name,shape,analiza)
    obrz=[]
    for e in shape.Edges:
        c=e.Curve
        if isinstance(c,Part.Circle): obrz.append(Obrzeze(xyz(c.Center),xyz(c.Axis),float(c.Radius),bool(e.isClosed())))
    luki=widoczne_luki(v)
    kola=[OkragRzutu(f'Edge{o["indeks"]}',o['srodek'],o['promien'],o['rozpietosc']>=359.999,o['poczatek'],o['rozpietosc']) for o in luki]
    ox,oy,on=osie_widoku(v.Direction,v.XDirection)
    pas,kom=przypisz(zs,obrz,kola,xyz(centrum),xyz(on),xyz(ox)); uwagi.extend(kom)
    return shape,zs,obrz,pas,uwagi,xyz(centrum),xyz(on),xyz(ox),luki


def przygotuj(v):
    shape,zs,obrz,pas,uwagi,centrum,on,ox,luki=kontekst(v)
    s=float(v.getScale())
    wszystkie=luki_widoku(v); wpisy=[]; istniejace=0
    for p in pas:
        o=next(o for o in luki if p.ref==f'Edge{o["indeks"]}')
        # Sprawdzenie nazwy wybieranej przez natywne References2D, a nie tylko indeksu HLR.
        e=v.getEdgeBySelection(p.ref); c=e.Curve
        from rt_wymiary import wycinek_krawedzi
        if not isinstance(c,Part.Circle) or wycinek_krawedzi(e,(c.Center.x,c.Center.y))[1]<180-1e-6 or dist((c.Center.x,c.Center.y),p.srodek)>TOL_POZ or abs(float(c.Radius)-p.srednica/2)>TOL_POZ:
            uwagi.append(p.ref+': nie potwierdzono natywnej referencji okręgu.'); continue
        if istniejacy_wymiar(v,o,wszystkie):
            istniejace+=1; continue
        from rt_format_wymiaru import format_liczbowy
        try:
            napis,format_spec=format_liczbowy(p.srednica,'Diameter')
        except ValueError as e:
            uwagi.append(p.ref+': '+str(e)); continue
        x,y=p.srodek; r=p.srednica/2
        wpisy.append((Wymiar('3D:'+p.ref,'Diameter',(x*s,y*s),((x+r)*s,y*s),p.srednica,parametry_pisma()[0],napis,format_spec=format_spec),(p.ref,),napis+' — '+p.klucz[0]+' / '+','.join('Face'+str(i) for i in p.klucz[1])))
    return wpisy,uwagi,istniejace


def podpis(wpisy):
    # Porównujemy pełną propozycję, także środek i pozycję odniesienia,
    # nie tylko średnicę (dwa identyczne otwory nie są zamienne).
    return tuple((w.klucz,w.rodzaj,w.a,w.b,w.wartosc,w.format_spec,refs,opis) for w,refs,opis in wpisy)


def zastosuj(v,wpisy,wybrane):
    nowe,_,_=przygotuj(v)
    if podpis(nowe)!=podpis(wpisy): raise ValueError('Geometria lub istniejące wymiary uległy zmianie. Ponów analizę.')
    zatw=[w for w in nowe if w[0].klucz in wybrane]
    if not zatw: return [],[]
    xy,brak=plan(v,[w for w,_,_ in zatw])
    return utworz_wymiary(v,zatw,xy),brak


class Wymiary3D:
    def GetResources(self):
        import os
        return {'MenuText':'Wymiaruj z modelu 3D',
                'ToolTip':'Powiąż zweryfikowane średnice 3D z widocznymi okręgami rzutu',
                'Pixmap':os.path.join(os.path.dirname(__file__),'ikona_cechy.svg')}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import FreeCADGui as Gui
        from rt_warsztat import wybor_widoku, Q, QtCore
        from rt_wymiary import komunikat
        try:
            v,_=wybor_widoku()
            wpisy,uwagi,istniejace=przygotuj(v)
            dialog=Q.QDialog(Gui.getMainWindow()); dialog.setWindowTitle('Średnice z modelu 3D'); dialog.resize(640,480)
            layout=Q.QVBoxLayout(dialog)
            info=Q.QLabel(f'{v.Label}: {len(wpisy)} nowych propozycji, {istniejace} pominiętych z istniejącym Ø/R. Dopasowanie geometryczne, nie oznaczenie gwintu.'); info.setWordWrap(True); layout.addWidget(info)
            lista=Q.QListWidget(); layout.addWidget(lista)
            for w,refs,opis in wpisy:
                item=Q.QListWidgetItem(opis+' ['+', '.join(refs)+']'); item.setFlags(item.flags()|QtCore.Qt.ItemIsUserCheckable); item.setCheckState(QtCore.Qt.Checked); lista.addItem(item)
            if uwagi:
                ed=Q.QPlainTextEdit('\n'.join(uwagi)); ed.setReadOnly(True); layout.addWidget(ed)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.button(Q.QDialogButtonBox.Ok).setEnabled(bool(wpisy)); b.accepted.connect(dialog.accept); b.rejected.connect(dialog.reject); layout.addWidget(b)
            if not dialog.exec_(): return
            if App.ActiveDocument is None or App.ActiveDocument.Name!=v.Document.Name: raise ValueError('Zmieniono dokument.')
            wybrane={w.klucz for i,(w,_,_) in enumerate(wpisy) if lista.item(i).checkState()==QtCore.Qt.Checked}
            dodano,brak=zastosuj(v,wpisy,wybrane)
            Q.QMessageBox.information(Gui.getMainWindow(),'Wymiarowanie z modelu 3D',f'Dodano: {len(dodano)}. Bez miejsca: {len(brak)}.\n'+ '\n'.join(opis for w,_,opis in wpisy if w.klucz in brak))
        except Exception as e: komunikat('Wymiarowanie z modelu 3D',e)
