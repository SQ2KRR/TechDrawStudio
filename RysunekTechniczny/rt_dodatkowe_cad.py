"""Dodatkowe widoki na otwartym arkuszu. Najpierw propozycja, potem osobne transakcje."""
from rt_zgodnosc import arkusz_widoku
import time
from math import dist
import FreeCAD as App
import FreeCADGui as Gui
from rt_bryla import ten_sam, ksztalt_globalny, obwiednia_rzutu, osie_widoku
from rt_warsztat import (Q, QtCore, geometria_strony, widoki_strony, wymiary_widoku,
                         opis_istniejacego)
from rt_wymiary import obwiednia_z_geometrii, komunikat
from rt_plan_wymiarow import obszar_napisu
from rt_wskaznik import widok_grafiki, rez
from rt_dodatkowe_widoki import (obszar_cechy, planuj_szczegoly, planuj_ciecia, powieksz, miesci)
from rt_szczegoly_model import symbol


def otworz(page):
    Gui.activeDocument().getObject(page.Name).show()
    QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)



def czekaj_na_arkusz(v,limit_s=12):
    """Ograniczone oczekiwanie po utworzeniu arkusza; nie używamy starego HLR."""
    otworz(arkusz_widoku(v)); koniec=time.monotonic()+limit_s
    while True:
        try: return obszar(v)
        except (ValueError,RuntimeError) as e:
            if time.monotonic()>=koniec: raise RuntimeError('Arkusz niegotowy: '+str(e)) from e
        QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
        time.sleep(.025); v.Document.recompute()


def obszar(v):
    """Konserwatywnie uwzględnij wszystkie widoki i napisy. Nieznane elementy
    strony (np. dowolne adnotacje lub obrazy) wymagają ręcznego rozmieszczenia.
    """
    page=arkusz_widoku(v)
    if page is None or abs(float(v.Rotation))>1e-8: raise ValueError('Wymagany nieobrócony rzut na arkuszu.')
    odnosniki = [o for o in page.Views if o.TypeId == 'TechDraw::DrawViewBalloon'
                 and o.SourceView is not None and getattr(o,'RTObjasnienie','')]
    if any(o not in odnosniki and not (o.TypeId=='TechDraw::DrawViewAnnotation' and getattr(o,'RTGwintDane','')) and not any(o.isDerivedFrom(t) for t in ('TechDraw::DrawProjGroup','TechDraw::DrawViewPart','TechDraw::DrawViewDimension')) for o in page.Views):
        raise ValueError('Arkusz zawiera elementy o nieznanej obwiedni. Użyj rozmieszczenia ręcznego.')
    for o in widoki_strony(page):
        if any(k in o.State for k in ('Touched','Invalid','Error')): raise ValueError('Przelicz wszystkie widoki przed rozmieszczeniem.')
    przeszkody,g=geometria_strony(v,rygorystycznie=True); b=obwiednia_z_geometrii(v)
    if g is None or b is None: raise ValueError('Nie potwierdzono granic arkusza lub rzutu.')
    zajete=[q for _,q in przeszkody]+[b]
    zajete.extend(obszar_napisu(opis_istniejacego(o),(float(o.X),float(o.Y))) for o in wymiary_widoku(v))
    if odnosniki:
        from rt_objasnienia_cad import obwiednia_balonu
        x,y = na_arkusz(v,(0.,0.))
        for o in odnosniki:
            a,b,c,d = obwiednia_balonu(o)
            zajete.append((a-x,b-x,c-y,d-y))
    # Zapas obejmuje etykiety, groty i przybliżony zasięg oznaczeń. Nie jest
    # dowodem braku kolizji wszystkich linii wymiarowych.
    return g,[powieksz(q,8.) for q in zajete]


def na_arkusz(v,xy):
    page=arkusz_widoku(v); gv=widok_grafiki(page); r=rez()
    if gv is None or r<=0: raise ValueError('Brak sceny arkusza.')
    from rt_wskaznik import prostokat_arkusza
    sr=prostokat_arkusza(page,gv); el=next((i for i in gv.scene().items() if i.data(0)=='QGIV' and i.data(1)==v.Name),None)
    if el is None: raise ValueError('Nie znaleziono elementu rzutu.')
    p=el.mapToScene(QtCore.QPointF(xy[0]*r,-xy[1]*r))
    return (p.x()-sr.left())/r,(sr.bottom()-p.y())/r


def szczegoly(v,prog=8.,limit=6):
    from rt_plan_calego_cad import przygotuj_arkusz
    page=arkusz_widoku(v); g,z=obszar(v)
    limit=min(limit,max(0,12-len(widoki_strony(page))))
    _,_,kand,_,wpisy,_=przygotuj_arkusz(page,v)
    # Tylko potwierdzona geometria i niesprzeczne propozycje tego widoku.
    from rt_plan_calego import wybierz
    wybrane,_=wybierz(kand)
    cechy=[]
    for k in kand:
        if k.widok!=v.Name or k.klucz not in wybrane: continue
        c=obszar_cechy(k.klucz,wpisy[k][0],float(v.getScale()))
        if c is not None: cechy.append(c)
    stare=[]
    for d in page.Views:
        if d.isDerivedFrom('TechDraw::DrawViewDetail') and ten_sam(d.BaseView,v):
            stare.append(((d.AnchorPoint.x,d.AnchorPoint.y),float(d.Radius),float(d.getScale())))
    return planuj_szczegoly(cechy,float(v.getScale()),g,z,stare,prog,limit)


def sprawdz_miejsce(v,r):
    g,z=obszar(v)
    if not miesci(r,g,z): raise ValueError('Układ arkusza zmienił się lub brakuje miejsca. Ponów plan.')


def wykonaj_szczegoly(v,plany):
    from rt_szczegoly import utworz_szczegol
    wynik=[]
    for p in plany:
        try:
            sprawdz_miejsce(v,p.obwiednia)
            xy=na_arkusz(v,p.xy)
            d=utworz_szczegol(v,*p.srodek,p.promien,p.skala,xy,obwiednia_max=p.promien*p.skala+2)
            wynik.append(d.Label)
        except Exception as e: wynik.append('Pominięto szczegół: '+str(e))
    return wynik


def przekroje(v,limit=6,tylko_kieszenie=None):
    """Cięcia niepokrytych zespołów, w istniejącej podziałce rzutu.
    Rezerwa obejmuje pełną obwiednię źródła, nie tylko fragment cięcia.
    """
    from rt_cechy_cad import analizuj, analizuj_zespoly
    from rt_dobor_widokow import ciecia
    if v.isDerivedFrom('TechDraw::DrawViewSection') or v.isDerivedFrom('TechDraw::DrawViewDetail') or getattr(v,'Perspective',False):
        raise ValueError('Wybierz zwykły rzut ortogonalny.')
    obs=list(v.Source); page=arkusz_widoku(v)
    limit=min(limit,max(0,12-len(widoki_strony(page))))
    if len(obs)!=1 or getattr(v,'XSource',[]): raise ValueError('Wymagane jedno źródło rzutu.')
    g,z=obszar(v); shape=ksztalt_globalny(obs[0])
    ox,oy,on=osie_widoku(v.Direction,v.XDirection)
    roz,c=obwiednia_rzutu([shape],v.Direction,v.XDirection); s=float(v.getScale())
    cechy,_=analizuj(obs); zs=analizuj_zespoly(obs,cechy)
    cs=ciecia(zs,tuple(on),tuple(ox),roz,tuple(c))
    wymagane={(q.zrodlo,tuple(t.sciana for t in q.stopnie)) for q in zs if q.strona=='wewnetrzna' and q.rodzaj!='przelotowy'}
    istniejace=[q for q in page.Views if q.isDerivedFrom('TechDraw::DrawViewSection') and ten_sam(q.BaseView,v)]
    # Kieszenie już rozpoznane objętościowo; nie wnioskujemy o nich z obwiedni.
    from rt_kieszenie_cad import odczytaj_kieszenie
    from rt_przekroje_kieszeni import planuj as planuj_kieszenie
    ks,_=odczytaj_kieszenie(shape) if shape.isValid() and len(shape.Solids)==1 else ([],[])
    cs,cele_kieszeni=planuj_kieszenie(obs[0].Name,ks,cs,tuple(on),tuple(ox),roz,tuple(c))
    wymagane.update(cele_kieszeni)
    if cele_kieszeni and istniejace:
        from rt_plan_calego_cad import przygotuj_arkusz
        from rt_kieszenie import klucz
        _,_,_,wybrane,_,_=przygotuj_arkusz(page)
        for k in ks:
            cel=(obs[0].Name,(k.dno,))
            if cel in cele_kieszeni and klucz(obs[0].Name,k,k.os) in wybrane:
                wymagane.discard(cel)
    if tylko_kieszenie is not None:
        wymagane.intersection_update(cele_kieszeni & set(tylko_kieszenie))
        cs=[q for q in cs if wymagane.intersection(getattr(q,'kieszenie',()))]
    def param(ciecie):
        pion=ciecie.rodzaj=='Pionowy'; normalna=ox if pion else oy; poziom=-on if pion else ox
        origin=c+normalna*((ciecie.procent/100-.5)*roz[0 if pion else 1]); w,h=(roz[2],roz[1]) if pion else (roz[0],roz[2])
        return normalna,poziom,origin,w*s,h*s
    nowe=[]
    for cut in cs:
        normalna,_,origin,_,_=param(cut)
        if any(abs(q.SectionNormal.dot(normalna))>.999999 and abs((q.SectionOrigin-origin).dot(normalna))<1e-6 for q in istniejace):
            # Istniejąca płaszczyzna nie jest sama w sobie dowodem głębokości kieszeni.
            wymagane.difference_update(set(cut.cechy)-cele_kieszeni)
        else: nowe.append(cut)
    return planuj_ciecia([(cut,*param(cut)[3:]) for cut in nowe],wymagane,g,z,limit)



def wykonaj_przekroje(v,plany,wykonane=None):
    from rt_polecenia import sekcja
    obs=list(v.Source); page=arkusz_widoku(v); doc=v.Document; s=float(v.getScale())
    from rt_przekroje_kieszeni import CiecieKieszeni
    from rt_kieszenie_cad import odczytaj_kieszenie
    from rt_kieszenie import klucz, planuj_glebokosc_przekroju
    from rt_przekroje_cad import kontekst_przekroju
    from rt_proces_cad import gotowy
    roz,c=obwiednia_rzutu([ksztalt_globalny(o) for o in obs],v.Direction,v.XDirection)
    ox,oy,on=osie_widoku(v.Direction,v.XDirection); wynik=[]
    for cut,xy,b in plany:
        try:
            sprawdz_miejsce(v,b); x,y=na_arkusz(v,xy)
            pion=cut.rodzaj=='Pionowy'; normalna=ox if pion else oy; poziom=-on if pion else ox
            origin=c+normalna*((cut.procent/100-.5)*roz[0 if pion else 1]); nazwa=symbol([str(getattr(q,'SectionSymbol','')) for q in page.Views]+[str(getattr(q,'Reference','')) for q in page.Views])
            doc.openTransaction('Przekrój uzupełniający '+nazwa)
            try:
                d=sekcja(doc,page,v,obs,normalna,poziom,origin,nazwa,x,y,s); doc.recompute(); koniec=time.monotonic()+12
                while True:
                    r=obwiednia_z_geometrii(d)
                    if r is not None and not any(k in d.State for k in ('Invalid','Error','Touched')) and abs(float(d.getScale())-s)<1e-8: break
                    if time.monotonic()>=koniec: raise RuntimeError('Brak gotowego przekroju.')
                    QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents); time.sleep(.025); doc.recompute()
                if isinstance(cut,CiecieKieszeni):
                    # Nowa płaszczyzna ma dawać rzeczywistą propozycję głębokości,
                    # a nie tylko geometrycznie przechodzić przez obszar kieszeni.
                    ks,_=odczytaj_kieszenie(ksztalt_globalny(obs[0]))
                    wybrane=[k for k in ks if (obs[0].Name,(k.dno,)) in cut.kieszenie]
                    ocz={klucz(obs[0].Name,k,k.os) for k in wybrane}
                    if len(ocz)!=len(cut.kieszenie): raise ValueError('Zmieniono cechy kieszeni; ponów propozycje.')
                    def potwierdz():
                        geo={}
                        try:
                            kontekst_przekroju(d,{},geo)
                            p=planuj_glebokosc_przekroju(obs[0].Name,wybrane,geo['widoczne'],geo['przeciecie'],geo['centrum'],geo['n'],geo['x'])
                            return ocz.issubset({q.klucz for q in p})
                        except (ValueError,RuntimeError,KeyError): return False
                    gotowy(page,warunek=potwierdz)
                    r=obwiednia_z_geometrii(d)
                    if r is None: raise ValueError('Utracono obwiednię potwierdzonego przekroju.')
                if abs(float(d.X)-x)>1e-6 or abs(float(d.Y)-y)>1e-6: raise ValueError("Położenie przekroju uległo zmianie.")
                if not miesci(powieksz((xy[0]+r[0],xy[0]+r[1],xy[1]+r[2],xy[1]+r[3]),8.),b,[]): raise ValueError('Rzeczywista geometria przekroczyła rezerwę miejsca.')
                from rt_kontrola_rzutow_cad import dopasuj_przekroj
                dopasuj_przekroj(d,transakcja=False)
                doc.commitTransaction(); wynik.append(d.Label)
                if wykonane is not None: wykonane.append(cut)
            except Exception: doc.abortTransaction(); raise
        except Exception as e: wynik.append('Pominięto przekrój: '+str(e))
    return wynik


class DodatkoweWidoki:
    def __init__(self,rodzaj): self.rodzaj=rodzaj
    def GetResources(self):
        return {'MenuText':'Zaproponuj szczegóły' if self.rodzaj=='szczegoly' else 'Zaproponuj dodatkowe przekroje', 'ToolTip':'Wybierz rzut na otwartym arkuszu. Zatwierdź propozycje; istniejące widoki pozostaną bez zmian.'}
    def IsActive(self): return App.ActiveDocument is not None
    def Activated(self):
        try:
            from rt_warsztat import wybor_widoku
            v,_=wybor_widoku(); page=arkusz_widoku(v); otworz(page)
            if v.isDerivedFrom('TechDraw::DrawViewDetail'): raise ValueError('Wybierz rzut podstawowy.')
            szczegol=self.rodzaj=='szczegoly'; fn=szczegoly if szczegol else przekroje
            pl,brak=fn(v)
            if not pl: Q.QMessageBox.information(Gui.getMainWindow(),'Widoki uzupełniające',f'Brak nowych propozycji. Nierozmieszczone informacje: {len(brak)}. Sprawdź raport planu; w razie potrzeby użyj dodatkowego arkusza.'); return
            tekst=[f'Środek {p.srodek[0]:g}, {p.srodek[1]:g}; R{p.promien:g}; {p.skala:g}:1' for p in pl] if szczegol else [f'{p[0].rodzaj} {p[0].procent:.4f}% — {len(p[0].cechy)} cech geometrycznych' for p in pl]
            dlg=Q.QDialog(Gui.getMainWindow()); dlg.setWindowTitle('Widoki uzupełniające'); lay=Q.QVBoxLayout(dlg)
            info=Q.QLabel(f'Propozycje: {len(pl)}, pozostałe bez miejsca lub poza zakresem: {len(brak)}. Położenia istniejących widoków pozostają bez zmian.'); info.setWordWrap(True); lay.addWidget(info)
            lista=Q.QListWidget(); lay.addWidget(lista)
            for t in tekst:
                it=Q.QListWidgetItem(t); it.setFlags(it.flags()|QtCore.Qt.ItemIsUserCheckable); it.setCheckState(QtCore.Qt.Checked); lista.addItem(it)
            b=Q.QDialogButtonBox(Q.QDialogButtonBox.Ok|Q.QDialogButtonBox.Cancel); b.accepted.connect(dlg.accept); b.rejected.connect(dlg.reject); lay.addWidget(b)
            if not dlg.exec_(): return
            if App.ActiveDocument is None or v.Document.Name!=App.ActiveDocument.Name: raise ValueError('Zmieniono dokument.')
            now,_=fn(v)
            if now!=pl: raise ValueError('Zmieniono geometrię lub układ; ponów propozycje.')
            wybrane=[p for i,p in enumerate(pl) if lista.item(i).checkState()==QtCore.Qt.Checked]
            wynik=(wykonaj_szczegoly if szczegol else wykonaj_przekroje)(v,wybrane)
            Q.QMessageBox.information(Gui.getMainWindow(),'Widoki uzupełniające','\n'.join(wynik) or 'Nie wybrano widoków.')
        except Exception as e: komunikat('Widoki uzupełniające',e)
