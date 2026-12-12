"""Bezpieczne porządkowanie przekrojów i szczegółów bez zmiany ich podziałki."""
import math
import FreeCAD as App
import FreeCADGui as Gui
from rt_dodatkowe_cad import otworz, na_arkusz
from rt_dodatkowe_widoki import powieksz, miesci
from rt_rozmieszczenie_zlozone import Blok, planuj_bloki
from rt_warsztat import (widoki_strony, wymiary_widoku, opis_istniejacego, Q)
from rt_wymiary import obwiednia_z_geometrii, komunikat
from rt_wskaznik import widok_grafiki, rez
from rt_plan_wymiarow import obszar_napisu
from rt_szablony import rozpoznaj_szablon
from rt_uklad import FORMATY, STYLE, tabliczka_arkusza


def odczytaj(page,zablokowane=()):
    if page.TypeId!='TechDraw::DrawPage': raise ValueError('Wybierz arkusz.')
    if any(not any(o.isDerivedFrom(t) for t in ('TechDraw::DrawProjGroup','TechDraw::DrawViewPart','TechDraw::DrawViewDimension')) for o in page.Views):
        raise ValueError('Nieznane elementy arkusza; nie zmieniono układu.')
    fmt,styl,ori,_=rozpoznaj_szablon(page.Template.Template); W,H=FORMATY[fmt]
    if ori=='P': W,H=H,W
    gv=widok_grafiki(page); r0=rez()
    if gv is None or r0<=0: raise ValueError("Otwórz arkusz przed rozmieszczeniem.")
    from rt_wskaznik import prostokat_arkusza
    prostokat_arkusza(page,gv)
    l,r,t,b=STYLE[styl]; granice=(l+2,W-r-2,b+2,H-t-2)
    tab=tabliczka_arkusza(styl,W,H)
    bloki=[]; wid={}; grupy=[]; podpis={}; odczytane=set()
    for v in widoki_strony(page):
        if abs(float(v.Rotation))>1e-8 or any(k in v.State for k in ('Touched','Invalid','Error')):
            raise ValueError('Widok obrócony lub nieprzeliczony: '+v.Label)
        box=obwiednia_z_geometrii(v)
        if box is None: raise ValueError('Brak obwiedni: '+v.Label)
        x,y=na_arkusz(v,(0,0)); ob=[box]; dims=[]
        for d in wymiary_widoku(v):
            val=float(d.getRawValue())
            if not math.isfinite(val) or any(k in d.State for k in ('Touched','Invalid','Error')):
                raise ValueError('Nieprawidłowy wymiar: '+d.Label)
            ob.append(obszar_napisu(opis_istniejacego(d),(float(d.X),float(d.Y))))
            refs=tuple((o.Name,tuple(rr)) for o,rr in d.References2D)
            if any(n!=v.Name for n,_ in refs): raise ValueError("Wymiar między widokami wymaga ręcznego układu.")
            if not refs: raise ValueError("Wymiar bez referencji wymaga ręcznego układu.")
            dims.append((d.Name,val,str(d.getText()),refs,float(d.X),float(d.Y)))
            odczytane.add(d.Name)
        box=powieksz((min(q[0] for q in ob)+x,max(q[1] for q in ob)+x,min(q[2] for q in ob)+y,max(q[3] for q in ob)+y),8.)
        podpis[v.Name]=(float(v.getScale()),tuple(sorted(dims)))
        from rt_izometria import pomocnicza
        if pomocnicza(v) or v.isDerivedFrom('TechDraw::DrawViewSection') or v.isDerivedFrom('TechDraw::DrawViewDetail'):
            bloki.append(Blok(v.Name,box,v.Name in zablokowane)); wid[v.Name]=v
        else: grupy.append(box)
    if any(o.isDerivedFrom("TechDraw::DrawViewDimension") and o.Name not in odczytane for o in page.Views):
        raise ValueError("Nie potwierdzono przypisania wszystkich wymiarów do widoków.")
    if grupy:
        # Rzuty podstawowe pozostają nieruchome. Każdy zachowuje własną obwiednię;
        # nie wypełniamy sztucznie wolnych przestrzeni między nimi.
        przeszkody=[tab,*grupy]
    else: przeszkody=[tab]
    return granice,bloki,przeszkody,wid,podpis


def wykonaj(page,plan,zablokowane=()):
    g,b,p,w,podpis=odczytaj(page,zablokowane)
    if planuj_bloki(g,b,p)!=plan: raise ValueError('Układ zmienił się; ponów propozycję.')
    if not plan or not any(abs(x)+abs(y)>1e-8 for x,y in plan.values()): return 0
    doc=page.Document; doc.openTransaction('Rozmieść widoki uzupełniające')
    try:
        for n,(x,y) in plan.items():
            v=w[n]; v.X=float(v.X)+x; v.Y=float(v.Y)+y
        doc.recompute(); otworz(page)
        g2,b2,p2,_,podpis2=odczytaj(page,zablokowane)
        if podpis2!=podpis or g2!=g or p2!=p: raise ValueError('Zmiana skali, pomiaru, referencji lub rzutu podstawowego.')
        for a in b2:
            stary=next(q for q in b if q.nazwa==a.nazwa)
            if a.zablokowany and a.obwiednia!=stary.obwiednia: raise ValueError("Przesunięto zablokowany widok.")
            if not miesci(a.obwiednia,g2,p2+[q.obwiednia for q in b2 if q!=a]):
                raise ValueError('Nie potwierdzono bezkolizyjnego położenia: '+a.nazwa)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return sum(abs(x)+abs(y)>1e-8 for x,y in plan.values())


class RozmiescUzupelnienia:
    def GetResources(self):
        return {'MenuText':'Rozmieść przekroje i szczegóły','ToolTip':'Uporządkuj złożony arkusz bez zmiany skali i rzutów podstawowych.'}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1: raise ValueError('Zaznacz jeden arkusz.')
            page=zaz[0]
            if page.TypeId!='TechDraw::DrawPage': raise ValueError('Zaznacz arkusz TechDraw.')
            otworz(page)
            g,b,p,w,_=odczytaj(page)
            plan=planuj_bloki(g,b,p)
            if plan is None: raise ValueError('Brak bezpiecznej propozycji. Zachowano układ; użyj większego arkusza lub rozmieszczenia ręcznego.')
            ile=sum(abs(x)+abs(y)>1e-8 for x,y in plan.values())
            if not ile:
                Q.QMessageBox.information(Gui.getMainWindow(),'Układ','Nie ma potrzeby przesuwania widoków.'); return
            if Q.QMessageBox.question(Gui.getMainWindow(),'Układ',f'Przesunąć {ile} widoków uzupełniających? Rzuty główne, skale i wymiary pozostaną niezmienione.')!=Q.QMessageBox.Yes: return
            wykonaj(page,plan)
        except Exception as e: komunikat('Rozmieszczanie widoków uzupełniających',e)
