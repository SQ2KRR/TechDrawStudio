"""Skalowanie istniejącej grupy i przekrojów. Szczegóły zachowują własną skalę.
Transakcja obejmuje układ i podziałkę, bez odtwarzania obiektów i wymiarów.
"""
import math
import time

from rt_skala_zlozona import WidokSkali, nowe_xy, planuj, sprawdz, weryfikuj_skale
from rt_dodatkowe_cad import otworz, na_arkusz
from rt_warsztat import widoki_strony, wymiary_widoku, opis_istniejacego, QtCore
from rt_wymiary import obwiednia_z_geometrii
from rt_wskaznik import widok_grafiki, rez
from rt_plan_wymiarow import obszar_napisu
from rt_szablony import rozpoznaj_szablon
from rt_uklad import FORMATY, STYLE, tabliczka_arkusza, opis_skali
from rt_zgodnosc import ustaw_enum
from rt_bryla import ten_sam


def struktura(page):
    grupy=[o for o in page.Views if o.isDerivedFrom('TechDraw::DrawProjGroup')]
    if len(grupy)!=1: raise ValueError('Wymagana jedna grupa rzutów.')
    g=grupy[0]
    from rt_rzutowanie import z_arkusza
    z_arkusza(page)
    typy=[str(v.Type) for v in g.Views]
    if typy.count('Front')!=1 or any(t not in ('Front','Left','Top') for t in typy): raise ValueError('Nieobsługiwane rzuty grupy.')
    from rt_izometria import pomocnicza
    sek=[]; det=[]
    for o in page.Views:
        if ten_sam(o,g) or o.isDerivedFrom('TechDraw::DrawViewDimension'): continue
        if o.isDerivedFrom('TechDraw::DrawViewSection') and any(ten_sam(o.BaseView,v) for v in g.Views): sek.append(o)
        elif pomocnicza(o) or o.isDerivedFrom('TechDraw::DrawViewDetail'): det.append(o)
        else: raise ValueError('Nieznany element arkusza: '+o.Label)
    if any(not any(ten_sam(o.BaseView,v) for v in [*g.Views,*sek]) for o in det if not pomocnicza(o)): raise ValueError('Nieobsługiwane źródło szczegółu.')
    if len(g.Views)+len(sek)+len(det)>12: raise ValueError('Limit 12 widoków.')
    return g,sek,det


def odczyt(page,g,sek,det):
    wid=[]; podpis={}; obiekty={}; odczytane=set()
    for v in [*g.Views,*sek,*det]:
        if abs(float(v.Rotation))>1e-8 or any(k in v.State for k in ('Touched','Invalid','Error')): raise ValueError('Nieprzeliczony lub obrócony widok: '+v.Label)
        b=obwiednia_z_geometrii(v)
        if b is None: raise ValueError('Brak obwiedni: '+v.Label)
        dym=[]; szczegol=any(ten_sam(v,d) for d in det)
        for d in wymiary_widoku(v):
            raw=float(d.getRawValue()); refs=tuple((o.Name,tuple(rr)) for o,rr in d.References2D)
            if not math.isfinite(raw) or not refs or any(n!=v.Name for n,_ in refs) or any(k in d.State for k in ('Touched','Invalid','Error')): raise ValueError('Niepotwierdzony wymiar: '+d.Label)
            if d.Name in odczytane: raise ValueError('Powtórzone przypisanie wymiaru.')
            xy=(float(d.X),float(d.Y)); dym.append(obszar_napisu(opis_istniejacego(d),xy)); odczytane.add(d.Name)
            podpis[d.Name]=(raw,str(d.getText()),refs,str(d.Type),str(d.FormatSpec),bool(d.Arbitrary),v.Name,xy)
            obiekty[d.Name]=d
        wid.append(WidokSkali(v.Name,g.Name if any(ten_sam(v,p) for p in g.Views) else v.Name,na_arkusz(v,(0,0)),b,float(v.getScale()),szczegol,tuple(dym)))
    if any(o.isDerivedFrom('TechDraw::DrawViewDimension') and o.Name not in odczytane for o in page.Views): raise ValueError('Nie odczytano wszystkich wymiarów.')
    return wid,podpis,obiekty


def podpis_zgodny(a,b):
    return a.keys()==b.keys() and all(math.isclose(a[k][0],b[k][0],rel_tol=0,abs_tol=1e-6) and a[k][1:7]==b[k][1:7] for k in a)


def granice(page):
    fmt,styl,ori,_=rozpoznaj_szablon(page.Template.Template); W,H=FORMATY[fmt]
    if ori=='P': W,H=H,W
    gv=widok_grafiki(page); r0=rez()
    if gv is None or r0<=0: raise ValueError('Brak sceny arkusza.')
    from rt_wskaznik import prostokat_arkusza
    prostokat_arkusza(page,gv)
    l,r,t,b=STYLE[styl]
    return (l+2,W-r-2,b+2,H-t-2),[tabliczka_arkusza(styl,W,H)]


def czekaj(page,g,sek,det,przed,skala,limit=12.,oczekiwane=None):
    koniec=time.monotonic()+limit
    while True:
        try:
            od=odczyt(page,g,sek,det); weryfikuj_skale(przed,od[0],skala)
            if oczekiwane is not None and any(math.dist(v.xy,oczekiwane[v.nazwa])>.02 for v in od[0]): raise ValueError('Scena nie potwierdziła położeń widoków.')
            return od
        except (ValueError,RuntimeError) as e:
            if time.monotonic()>=koniec: raise RuntimeError('Nie potwierdzono przeliczenia: '+str(e)) from e
        QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents); time.sleep(.025); page.Document.recompute()


def zastosuj(page,skala,odstep=22.):
    if not math.isfinite(skala) or not .1<=skala<=5 or not math.isfinite(odstep) or not 22<=odstep<=70: raise ValueError('Nieprawidłowa skala lub odstęp.')
    g,sek,det=struktura(page); otworz(page); gr,przeszkody=granice(page); przed,podpis,ob=odczyt(page,g,sek,det)
    # Nie zmniejszamy szczegółu ani nie zmieniamy relacji powiększenia po cichu.
    from rt_izometria import pomocnicza
    if any(float(d.getScale())<=skala for d in det if not pomocnicza(d)): raise ValueError('Skala główna musi pozostać mniejsza od niezależnych skal szczegółów.')
    stare_pola=dict(page.Template.EditableTexts)
    doc=page.Document; doc.openTransaction('Skaluj złożony arkusz')
    try:
        page.Scale=skala; ustaw_enum(g,'ScaleType','Custom'); g.Scale=skala
        g.AutoDistribute=True; g.spacingX=odstep; g.spacingY=odstep
        for s in sek: ustaw_enum(s,'ScaleType','Custom'); s.Scale=skala
        for d in det:
            ustaw_enum(d,'ScaleType','Custom'); d.Scale=next(v.skala for v in przed if v.nazwa==d.Name)
        doc.recompute(); otworz(page)
        po,nowy,_=czekaj(page,g,sek,det,przed,skala)
        if not podpis_zgodny(podpis,nowy): raise ValueError('Zmienił się pomiar, tekst lub referencja.')
        mapa={v.nazwa:v for v in przed}
        xy_wymiarow={}
        for n,d in ob.items():
            v=mapa[podpis[n][6]]; m=1 if v.szczegol else skala/v.skala
            xy_wymiarow[n]=nowe_xy(podpis[n][7],v.obrys,m); d.X,d.Y=xy_wymiarow[n]
        pola=dict(page.Template.EditableTexts); pola['Skala']=opis_skali(skala); page.Template.EditableTexts=pola
        doc.recompute(); po,nowy,_=czekaj(page,g,sek,det,przed,skala)
        gr,przeszkody=granice(page); pl=planuj(gr,po,przeszkody)
        if pl is None: raise ValueError('Brak miejsca w zadanej skali. Użyj większego arkusza lub mniejszej skali.')
        oczekiwane={v.nazwa:tuple(a+b for a,b in zip(v.xy,pl[v.grupa])) for v in po}
        ruch={o.Name:o for o in [g,*sek,*det]}
        for n,(x,y) in pl.items():
            o=ruch[n]; o.X=float(o.X)+x; o.Y=float(o.Y)+y
        doc.recompute(); otworz(page); po,nowy,_=czekaj(page,g,sek,det,przed,skala,oczekiwane=oczekiwane)
        if not podpis_zgodny(podpis,nowy): raise ValueError('Zmienił się pomiar, tekst lub referencja po rozmieszczeniu.')
        if any(math.dist(nowy[n][7],xy)>.02 for n,xy in xy_wymiarow.items()): raise ValueError('Nie zachowano położenia tekstu wymiarowego.')
        if dict(page.Template.EditableTexts)!={**stare_pola,'Skala':opis_skali(skala)}: raise ValueError('Nie zachowano pól tabliczki.')
        sprawdz(gr,po,przeszkody)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return len(przed)
