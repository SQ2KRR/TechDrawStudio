"""Jawny zestaw natywnych rzutów na NOWYM arkuszu. Pierwszy kąt.
Nie zmieniamy istniejących referencji ani wymiarów. Plan można testować bez CAD.
"""
from rt_zgodnosc import arkusz_widoku
from math import isfinite, dist
from rt_geometria import skalarny, wektorowy
from rt_uklad import FORMATY, skale_stylu, STYLE, rozmiar_tabliczki

OSIE = ((0,0,1),(0,0,-1),(1,0,0),(-1,0,0),(0,1,0),(0,-1,0))
ETYKIETY = {'Front':'Przód','Left':'Lewy','Right':'Prawy','Top':'Góra','Bottom':'Dół','Rear':'Tył'}


def minus(v):
    return tuple(-a for a in v)


def os_globalna(v):
    v = tuple(float(a) for a in v)
    if len(v)!=3 or not all(isfinite(a) for a in v):
        raise ValueError('Nieprawidłowy kierunek rzutu.')
    k = next((k for k in OSIE if dist(v,k)<1e-7), None)
    if k is None:
        raise ValueError('Wybierz kierunki globalne ±X, ±Y, ±Z.')
    return k


def rodzaje(kierunki, preferowany=None):
    """Przód jest jedną z wybranych osi, nie dodatkowym siódmym widokiem."""
    k = tuple(dict.fromkeys(os_globalna(v) for v in kierunki))
    if not k:
        raise ValueError('Wybierz co najmniej jeden rzut.')
    try:
        p = os_globalna(preferowany) if preferowany is not None else None
    except ValueError:
        p = None
    n = p if p in k else k[0]
    # Dla pionowego rzutu X na prawo; dla bocznych Z w górę.
    x = (1,0,0) if n[2] else wektorowy((0,0,1),n)
    y = wektorowy(n,x)
    mapa = {'Front':n,'Left':minus(x),'Right':x,'Top':y,'Bottom':minus(y),'Rear':minus(n)}
    return n,x,{r:v for r,v in mapa.items() if v in k}


def planuj(rozmiary, typy, format_arkusza='Auto', pion=False, skala=None, rezerwa=14., odstep=22., styl="iso",metoda='E'):
    """Obwiednie prostokątów w mm arkusza, bez tabliczki i marginesów ISO.
    Tył po prawej stronie rzutu lewego (albo sam po prawej, gdy brak lewego).
    """
    from rt_rzutowanie import znak
    kier=znak(metoda)
    w,h,d=map(float,rozmiary)
    if not all(isfinite(v) and v>0 for v in (w,h,d)):
        raise ValueError('Wymagana niepłaska bryła o dodatnich gabarytach.')
    if not all(isfinite(v) and v>=0 for v in (rezerwa,odstep)):
        raise ValueError('Nieprawidłowe odstępy.')
    typy=set(typy)
    if 'Front' not in typy or typy-set(ETYKIETY):
        raise ValueError('Nieprawidłowy zestaw rzutów.')
    if format_arkusza not in (*FORMATY,'Auto'):
        raise ValueError('Nieznany format arkusza.')
    if skala is not None and (not isfinite(skala) or skala<=0):
        raise ValueError('Nieprawidłowa podziałka.')
    if styl not in ('iso','gost','lwow1931'): raise ValueError('Nieobsługiwany profil wybranych rzutów.')
    l,p,t,b=STYLE[styl]; kand=[]
    for fmt in FORMATY if format_arkusza=='Auto' else (format_arkusza,):
        a,c=FORMATY[fmt]; a,c=(c,a) if pion else (a,c)
        wolna=(l+rezerwa,b+rozmiar_tabliczki(styl)[1]+rezerwa,a-p-rezerwa,c-t-rezerwa)
        for s in skale_stylu(styl) if skala is None else (skala,):
            W,H,D=w*s,h*s,d*s
            xy={'Front':(0.,0.,W,H),'Right':(-(W+D)/2-odstep,0.,D,H),
                'Left':((W+D)/2+odstep,0.,D,H),'Top':(0.,-(H+D)/2-odstep,W,D),
                'Bottom':(0.,(H+D)/2+odstep,W,D),
                'Rear':(W+odstep+(D+odstep if 'Left' in typy else 0.),0.,W,H)}
            xy={k:(kier*v[0],kier*v[1],v[2],v[3]) for k,v in xy.items() if k in typy}
            x0=min(x-wi/2 for x,y,wi,he in xy.values()); x1=max(x+wi/2 for x,y,wi,he in xy.values())
            y0=min(y-he/2 for x,y,wi,he in xy.values()); y1=max(y+he/2 for x,y,wi,he in xy.values())
            if x1-x0>wolna[2]-wolna[0]+1e-8 or y1-y0>wolna[3]-wolna[1]+1e-8:
                continue
            gx=(wolna[0]+wolna[2]-x0-x1)/2; gy=(wolna[1]+wolna[3]-y0-y1)/2
            kand.append(dict(format=fmt,skala=s,x=gx,y=gy,rzuty=xy,granice=wolna)); break
    if not kand:
        raise ValueError('Wybrane rzuty nie mieszczą się na arkuszu. Zwiększ format lub zmniejsz podziałkę.')
    # A4 preferujemy tylko gdy daje co najmniej 1:1, jak w dotychczasowym automacie.
    if format_arkusza=='Auto' and kand[0]['format']=='A4' and kand[0]['skala']>=1:
        return kand[0]
    return max(kand,key=lambda p:p['skala'])


def utworz(strona,kierunki,*,numer='',format_arkusza='Auto',pion=False,skala=None,rezerwa=14.,odstep=22.,ukryte=False,styl="iso"):
    """Nowy DrawPage + DrawProjGroup. Oryginał pozostaje bez zmian.
    Bez automatycznego kopiowania wymiarów, przekrojów i danych technologicznych.
    """
    import FreeCAD as App
    import FreeCADGui as Gui
    from pathlib import Path
    from rt_rzuty_epoki import przygotuj_projekcje
    from rt_bryla import ksztalt_globalny, obwiednia_rzutu
    from rt_zgodnosc import ustaw_enum
    from rt_szablony import nazwa_szablonu
    from rt_polecenia import wypelnij_tabliczke, USTAWIENIA
    from rt_numeracja import numer_do_rysunku, potwierdz_cad
    pref=App.ParamGet(USTAWIENIA)
    numer=numer_do_rysunku(pref,numer)
    _,zwykle=przygotuj_projekcje(strona)
    doc=strona.Document
    if App.ActiveDocument is None or App.ActiveDocument.Name!=doc.Name:
        raise ValueError('Zmień aktywny dokument na dokument źródłowy.')
    obs=list(zwykle[0].Source)
    n,x,typy=rodzaje(kierunki,tuple(zwykle[0].Direction))
    roz,_=obwiednia_rzutu([ksztalt_globalny(o) for o in obs],App.Vector(*n),App.Vector(*x))
    from rt_rzutowanie import z_arkusza,METODY
    metoda=z_arkusza(strona) if styl=='iso' else 'E'
    plan=planuj(roz,typy,format_arkusza,pion,skala,rezerwa,odstep,styl,metoda)
    doc.openTransaction('Nowy arkusz z wybranych rzutów')
    try:
        page=doc.addObject('TechDraw::DrawPage','ArkuszWybraneRT'); page.Label='Wybrane rzuty – '+obs[0].Label
        t=doc.addObject('TechDraw::DrawSVGTemplate','SzablonRT')
        if metoda=='A':
            from dataclasses import replace
            from rt_wyglad import domyslny,plik_szablonu
            from rt_wyglad_cad import katalog_szablonow
            w=replace(domyslny(styl),metoda=metoda)
            t.Template=plik_szablonu(katalog_szablonow(),plan['format'],pion,'standard',w)
            page.addProperty('App::PropertyString','RTWyglad','Rysunek techniczny'); page.RTWyglad=w.zapis()
        else: t.Template=str(Path(__file__).with_name('szablony')/nazwa_szablonu(plan['format'],styl,pion))
        page.Template=t
        page.Scale=plan['skala']
        if 'ProjectionType' in page.PropertiesList: ustaw_enum(page,'ProjectionType',METODY[metoda])
        wypelnij_tabliczke(t,plan,obs,{'Numer':numer})
        g=doc.addObject('TechDraw::DrawProjGroup','RzutyRT'); page.addView(g); g.Source=obs
        ustaw_enum(g,'ProjectionType',METODY[metoda]); ustaw_enum(g,'ScaleType','Custom'); g.Scale=plan['skala']
        g.AutoDistribute=False
        front=doc.getObject(g.addProjection('Front').Name); front.Direction=App.Vector(*n); front.XDirection=App.Vector(*x); front.Label=ETYKIETY['Front']
        doc.recompute()
        for typ in typy:
            if typ=='Front': continue
            v=doc.getObject(g.addProjection(typ).Name); v.Label=ETYKIETY[typ]
        g.AutoDistribute=False; g.X=plan['x']; g.Y=plan['y']
        for v in g.Views:
            typ=str(v.Type)
            if typ!='Front': v.X,v.Y=plan['rzuty'][typ][:2]
            if 'HardHidden' in v.PropertiesList: v.HardHidden=ukryte
        doc.recompute()
        if len(g.Views)!=len(typy) or any(str(v.Type) not in typy or dist(tuple(v.Direction),typy[str(v.Type)])>1e-6 for v in g.Views):
            raise RuntimeError('FreeCAD nie potwierdził żądanego zestawu kierunków.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    potwierdz_cad(App,pref,numer)
    Gui.activeDocument().getObject(page.Name).show()
    return page


def brakujace(kierunki, istniejace):
    """Kierunki przeciwległe są różne, nie tworzymy powtórzeń."""
    stare=tuple(tuple(float(a) for a in v) for v in istniejace)
    return tuple(k for k in dict.fromkeys(os_globalna(v) for v in kierunki)
                 if not any(dist(k,s)<1e-7 for s in stare))


def dodaj_do_arkusza(strona, kierunki, *, ukryte=False):
    """Dodatkowe natywne rzuty na tym samym arkuszu, bez przebudowy grupy.
    Brak miejsca lub niepotwierdzony HLR powoduje wycofanie całej operacji.
    """
    import FreeCAD as App
    from rt_rzuty_epoki import przygotuj_projekcje
    from rt_bryla import ksztalt_globalny, obwiednia_rzutu, ten_sam
    from rt_dodatkowe_cad import czekaj_na_arkusz, na_arkusz, otworz
    from rt_dodatkowe_widoki import miejsce
    from rt_izometria_cad import _sprawdz
    from rt_zgodnosc import ustaw_enum
    _, zwykle=przygotuj_projekcje(strona)
    doc=strona.Document
    if App.ActiveDocument is None or App.ActiveDocument.Name!=doc.Name:
        raise ValueError('Wybierz arkusz aktywnego dokumentu.')
    k=brakujace(kierunki,(v.Direction for v in zwykle))
    if not k: return ()
    front=zwykle[0]; obs=list(front.Source); s=float(front.getScale())
    ksztalty=[ksztalt_globalny(o) for o in obs]; nowe=[]
    doc.openTransaction('Dodaj brakujące rzuty wykonawcze')
    try:
        for n in k:
            _,x,_=rodzaje((n,))
            nv,xv=App.Vector(*n),App.Vector(*x)
            roz,_=obwiednia_rzutu(ksztalty,nv,xv)
            granice,przeszkody=czekaj_na_arkusz(front)
            xy=miejsce(granice,przeszkody,roz[0]*s+16,roz[1]*s+16,(0.,0.))
            if xy is None:
                raise ValueError('Brak wolnego miejsca przy tej podziałce. Wybierz większy arkusz lub „3. Rzuty i przekroje → Nowy arkusz z wybranych rzutów”.')
            xy=na_arkusz(front,xy)
            v=doc.addObject('TechDraw::DrawViewPart','RzutUzupelniajacyRT'); strona.addView(v)
            v.Source=obs; v.Direction=nv; v.XDirection=xv
            ustaw_enum(v,'ScaleType','Custom'); v.Scale=s; v.X,v.Y=xy
            v.Label='Widok od '+('+' if max(n)>0 else '-')+'XYZ'[next(i for i,a in enumerate(n) if a)]
            if 'HardHidden' in v.PropertiesList: v.HardHidden=ukryte
            # Używamy grubości kreski istniejącego arkusza, nie zmieniamy stylu.
            for pole in ('LineWidth','HiddenWidth'):
                if pole in v.ViewObject.PropertiesList and pole in front.ViewObject.PropertiesList:
                    setattr(v.ViewObject,pole,getattr(front.ViewObject,pole))
            doc.recompute(); otworz(strona)
            _sprawdz(v,(roz[0]*s,roz[1]*s),nazwa='rzutu uzupełniającego')
            if (not ten_sam(arkusz_widoku(v),strona) or len(v.Source)!=len(obs)
                    or not all(ten_sam(a,b) for a,b in zip(v.Source,obs)) or dist(tuple(v.Direction),n)>1e-7
                    or dist(tuple(v.XDirection),x)>1e-7 or abs(float(v.getScale())-s)>1e-8):
                raise RuntimeError('Nie potwierdzono źródła, kierunku lub skali nowego rzutu.')
            nowe.append(v)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return tuple(nowe)
