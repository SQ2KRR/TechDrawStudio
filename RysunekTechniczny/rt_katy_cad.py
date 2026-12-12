"""Półautomatyczne natywne kąty: wybór dwóch krawędzi lub trzech punktów,
albo propozycje kąta stożka na przekroju. Bez zmiany istniejących wymiarów.
"""
import FreeCAD as App
import FreeCADGui as Gui
import Part
from math import isfinite
from rt_katy import z_punktow,z_krawedzi,stozki,klucz,dwusieczna
from rt_plan_calego import Odcinek,zgodny_odcinek
from rt_warsztat import (wybor_widoku,proste_widoczne,punkty_widoku,wymiary_widoku,plan,utworz_wymiary,Q,QtCore)
from rt_bryla import ten_sam
from rt_format_wymiaru import format_liczbowy
from rt_tekst_natywny_cad import zwykly
from rt_plan_wymiarow import Wymiar
from rt_wymiary import parametry_pisma,komunikat


def odczyt(v):
    if getattr(v,'Perspective',False) or abs(float(v.Rotation))>1e-8 or any(t in v.State for t in ('Touched','Invalid','Error')):
        raise ValueError('Wymagany przeliczony, nieobrócony widok ortogonalny.')
    s=float(v.getScale())
    if not isfinite(s) or s<=0: raise ValueError('Nieprawidłowa skala widoku.')
    odc=[]
    for ref,a,b in proste_widoczne(v):
        e=v.getEdgeBySelection(ref)
        if isinstance(e.Curve,(Part.Line,Part.LineSegment)) and len(e.Vertexes)==2:
            p,q=((u.Point.x,u.Point.y) for u in e.Vertexes)
            if zgodny_odcinek(Odcinek(ref,p,q),a,b): odc.append(Odcinek(ref,a,b))
    return punkty_widoku(v),odc


def przygotuj(v,pod):
    punkty,odc=odczyt(v)
    if len(pod)==3 and all(r.startswith('Vertex') for r in pod): return [z_punktow(pod,punkty,odc)]
    if len(pod)==2 and all(r.startswith('Edge') for r in pod): return [z_krawedzi(pod,punkty,odc)]
    if not pod and v.TypeId=='TechDraw::DrawViewSection':
        from rt_przekroje_cad import kontekst_przekroju
        from rt_profile_cad import odczytaj
        from rt_profile_obrotowe import rozpoznaj
        geo={}; kontekst_przekroju(v,{},geo); sc=odczytaj(geo['shape']); pr,_=rozpoznaj(sc)
        return stozki(pr,sc,odc,punkty,geo['przeciecie'],geo['centrum'],geo['n'],geo['x'])
    raise ValueError('Wskaż dwie stykające się proste, trzy punkty (ramię, wierzchołek, ramię) albo cały przekrój osiowy.')


def stan(v,k):
    """Kolejność środkowego punktu ma znaczenie; odwrócenie ramion nie.
    Istniejący kąt dwu-krawędziowy może być równoważny, ale wymaga kontroli.
    """
    pas=[]
    for d in wymiary_widoku(v):
        if str(d.Type) not in ('Angle','Angle3Pt'): continue
        rr=tuple(r for ob,refs in d.References2D if ten_sam(ob,v) for r in refs)
        if str(d.Type)=='Angle' and len(rr)==2 and set(rr)==set(k.krawedzie): return 'konflikt'
        if len(rr)!=3 or set(rr)!=set(k.refs): continue
        if not all(ten_sam(ob,v) for ob,_ in d.References2D) or klucz(rr)!=klucz(k.refs): return 'konflikt'
        pas.append(d)
    for d in pas:
        try:
            if d.Arbitrary or getattr(d,'ShowSupplementary',False) or d.Inverted or str(d.MeasureType)!='Projected' or any(t in d.State for t in ('Touched','Invalid','Error')): return 'konflikt'
            val=float(d.getRawValue())
            if not isfinite(val) or abs(val-k.wartosc)>1e-6 or not zwykly(d,'Angle3Pt',k.wartosc): return 'konflikt'
        except Exception: return 'konflikt'
    return 'potwierdzony' if pas else 'propozycja'


def wpis(v,k):
    a,b=dwusieczna(k.punkty); s=float(v.getScale()); napis,fmt=format_liczbowy(k.wartosc,'Angle3Pt')
    w=Wymiar('Kat:'+repr(klucz(k.refs)),'Angle3Pt',tuple(x*s for x in a),tuple(x*s for x in b),k.wartosc,parametry_pisma()[0],napis,format_spec=fmt,ramiona=tuple(tuple(x*s for x in p) for p in k.punkty))
    return w,k.refs,k.opis+': '+napis


def wykonaj(v,pod,oczekiwane):
    # Sprawdzamy ponownie faktyczne ramiona i tekst istniejącego wymiaru.
    nowe=przygotuj(v,pod)
    if nowe!=oczekiwane: raise ValueError('Zmieniono geometrię kąta; ponów propozycje.')
    gotowe=[wpis(v,k) for k in nowe if stan(v,k)=='propozycja']
    if not gotowe: return [],[]
    xy,brak=plan(v,[w for w,_,_ in gotowe],rygorystycznie=True)
    return utworz_wymiary(v,gotowe,xy),brak


class Katy:
    def GetResources(self):
        return {'MenuText':'Wymiaruj kąty', 'ToolTip':'Dwie stykające się proste, trzy wierzchołki (środkowy jest wierzchołkiem kąta) lub przekrój osiowy stożka.'}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            v,pod=wybor_widoku(); pp=przygotuj(v,pod)
            if not pp: raise ValueError('Nie znaleziono potwierdzonego kąta stożka w przekroju.')
            linie=[f'{k.opis}: {k.wartosc:.8g}° — {stan(v,k)}' for k in pp]
            # Oddzielne polecenie: nie dublujemy automatycznie wymiarów składowych faz.
            if Q.QMessageBox.question(Gui.getMainWindow(),'Wymiaruj kąty','\n'.join(linie)+'\nSprawdź, czy kąty nie powtarzają już podanych składowych liniowych. Utworzyć nowe propozycje?',Q.QMessageBox.Yes|Q.QMessageBox.No,Q.QMessageBox.No)!=Q.QMessageBox.Yes: return
            if App.ActiveDocument is None or App.ActiveDocument.Name!=v.Document.Name: raise ValueError('Zmieniono dokument.')
            ds,brak=wykonaj(v,pod,pp)
            Q.QMessageBox.information(Gui.getMainWindow(),'Wymiaruj kąty',f'Dodano: {len(ds)}. Bez miejsca: {len(brak)}. Pozostałe propozycje wymagają ręcznej kontroli.')
        except Exception as e: komunikat('Wymiaruj kąty',e)
