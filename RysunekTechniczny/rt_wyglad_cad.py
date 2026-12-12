"""Most wyglądu do natywnych obiektów TechDraw; bez zmian globalnych preferencji."""
from pathlib import Path
import math
import FreeCAD as App
from rt_szablony import rozpoznaj_szablon
from rt_wyglad import Wyglad, plik_szablonu, kolor_rgb


def katalog_szablonow():
    return Path(App.getUserAppDataDir())/'RysunekTechniczny'/'szablony_wlasne'


def obiekty_strony(page):
    wynik={}
    for v in page.Views:
        if v.isDerivedFrom('TechDraw::DrawProjGroup'):
            for r in v.Views: wynik[r.Name]=r
        else: wynik[v.Name]=v
    return list(wynik.values())


def profil_arkusza(page):
    """Własny profil przechowywany na stronie; brak profilu zachowuje preferencje."""
    tekst=getattr(page,'RTWyglad','')
    return Wyglad.odczytaj(tekst) if isinstance(tekst,str) and tekst else None


def wyglad_nowego_wymiaru(d,w):
    """Zastosuj pismo przed przeliczeniem; rozmiar musi odpowiadać planowi.
    Brak właściwości czcionki nie może prowadzić do zaniżonej rezerwy miejsca.
    """
    vo=d.ViewObject
    for k,v in {'Font':w.pismo,'Fontsize':w.wysokosc,'LineWidth':w.wymiar,'Color':kolor_rgb(w)}.items():
        if k not in vo.PropertiesList:
            if k=='Fontsize': raise ValueError('FreeCAD nie udostępnia wysokości pisma wymiaru.')
            continue
        setattr(vo,k,v)
    if not math.isclose(float(vo.Fontsize),w.wysokosc,abs_tol=1e-6):
        raise ValueError('Nie zachowano zadanej wysokości pisma wymiaru.')


def zastosuj_wyglad(page,w):
    """Wyłącznie zmiany grafiki. Zachowuje tabliczkę, wymiary i ich referencje."""
    fmt,styl,orient,tab=rozpoznaj_szablon(page.Template.Template)
    if 'Wlasciciel' in page.Template.EditableTexts and not w.kontrola_pn:
        raise ValueError('Arkusz PN-EN zachowuje własną tabliczkę i wygląd.')
    if styl!=w.styl:
        raise ValueError('Najpierw wybierz profil arkusza w sekcji Skala i układ.')
    from dataclasses import replace
    from rt_rzutowanie import z_arkusza
    w=replace(w,metoda=z_arkusza(page))
    t=page.Template; doc=page.Document
    pola=dict(t.EditableTexts); sciezka=plik_szablonu(katalog_szablonow(),fmt,orient=='P',tab,w)
    operacje=[]; wymiary=[]; pominiete=[]
    for v in obiekty_strony(page):
        if v.isDerivedFrom('TechDraw::DrawViewDimension'):
            pomiar=float(v.getRawValue())
            if not math.isfinite(pomiar): raise ValueError('Nieprawidłowy wymiar: '+v.Label)
            wymiary.append((v,pomiar))
            zmiany={'Font':w.pismo,'Fontsize':w.wysokosc,'LineWidth':w.wymiar,'Color':kolor_rgb(w)}
        elif v.isDerivedFrom('TechDraw::DrawViewPart'):
            zmiany={'LineWidth':w.kontur,'HiddenWidth':w.ukryte}
        else: continue
        vo=v.ViewObject
        if vo is None:
            pominiete.append(v.Name+'.ViewObject')
            continue
        for k,wartosc in zmiany.items():
            if k not in vo.PropertiesList:
                pominiete.append(v.Name+'.'+k); continue
            operacje.append((vo,k,getattr(vo,k),wartosc))
    doc.openTransaction('Wygląd arkusza')
    wykonane=[]
    try:
        t.Template=sciezka; doc.recompute()
        nowe=dict(t.EditableTexts)
        if not set(pola)<=set(nowe): raise RuntimeError('Szablon utracił pola tabliczki.')
        t.EditableTexts={**nowe,**pola}
        for vo,k,stara,nowa in operacje:
            wykonane.append((vo,k,stara)); setattr(vo,k,nowa)
        if 'RTWyglad' not in page.PropertiesList:
            page.addProperty('App::PropertyString','RTWyglad','Rysunek techniczny','Ustawienia wyglądu arkusza')
        page.RTWyglad=w.zapis(); doc.recompute()
        for v,pomiar in wymiary:
            if not math.isclose(float(v.getRawValue()),pomiar,rel_tol=1e-8,abs_tol=1e-6):
                raise RuntimeError('Zmiana wyglądu zmieniła pomiar: '+v.Label)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        # Właściwości ViewObject mogą być poza historią App w niektórych wersjach.
        for vo,k,stara in reversed(wykonane): setattr(vo,k,stara)
        raise
    return len(operacje),pominiete


def szablon_z_zapisem(page,plan,domyslny):
    """Po zmianie formatu/układu odtwarzamy własne tło i typografię tej samej epoki."""
    tekst=getattr(page,'RTWyglad','')
    if not isinstance(tekst,str) or not tekst: return domyslny
    from dataclasses import replace
    from rt_rzutowanie import z_arkusza
    w=replace(Wyglad.odczytaj(tekst),metoda=z_arkusza(page))
    if w.kontrola_pn and plan['styl']!='iso':
        raise ValueError('Zmiana stylu usunęłaby pola PN-EN. Utwórz osobny arkusz.')
    if w.styl!=plan['styl']: return domyslny
    return plik_szablonu(katalog_szablonow(),plan['format'],plan['pion'],plan.get('tabliczka',rozpoznaj_szablon(page.Template.Template)[3]),w)


def zastosuj_ramke(page,ramka,*,siatka=None,siatka_druk=None,barwy_siatki=None):
    """Wymienia wyłącznie SVG, bez zmiany wyglądu natywnych wymiarów."""
    from dataclasses import replace
    from rt_wyglad import domyslny
    fmt,styl,orient,tab=rozpoznaj_szablon(page.Template.Template)
    if styl not in ('iso','warsztat'): raise ValueError('Ramki do wyboru dotyczą arkuszy współczesnych.')
    from rt_rzutowanie import z_arkusza
    if 'Wlasciciel' in page.Template.EditableTexts:
        raise ValueError('Dla zmiany papieru utwórz osobny arkusz roboczy.')
    w=replace(profil_arkusza(page) or domyslny(styl),ramka=ramka,metoda=z_arkusza(page))
    if barwy_siatki is not None: w=replace(w,barwy_siatki=barwy_siatki)
    if siatka is not None: w=replace(w,siatka=siatka)
    if siatka_druk is not None: w=replace(w,siatka_druk=siatka_druk)
    t=page.Template; doc=page.Document; pola=dict(t.EditableTexts)
    sciezka=plik_szablonu(katalog_szablonow(),fmt,orient=='P',tab,w)
    doc.openTransaction('Zmiana ramki')
    try:
        t.Template=sciezka; doc.recompute()
        if set(t.EditableTexts)!=set(pola): raise RuntimeError('Nowa ramka nie zachowuje pól tabliczki.')
        t.EditableTexts=pola
        if 'RTWyglad' not in page.PropertiesList:
            page.addProperty('App::PropertyString','RTWyglad','Rysunek techniczny','Ustawienia wyglądu arkusza')
        page.RTWyglad=w.zapis(); doc.recompute()
        if dict(t.EditableTexts)!=pola: raise RuntimeError('Nie potwierdzono zachowania tabliczki.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
