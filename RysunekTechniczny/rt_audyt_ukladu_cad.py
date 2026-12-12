"""Odczyt sceny TechDraw w mm papieru; bez zmiany położenia widoków."""
from math import dist
from rt_audyt_ukladu import WymiarArkusza, przesun_prostokat, przesun_wymiar, audyt
from rt_kolizje_linii import przebieg
from rt_plan_wymiarow import obszar_napisu


def odczytaj(page):
    from rt_warsztat import widoki_strony, wymiary_widoku, opis_istniejacego, odczytaj_linie
    from rt_dodatkowe_cad import na_arkusz
    from rt_skala_zlozona_cad import granice
    from rt_wymiary import obwiednia_z_geometrii
    g,tab=granice(page); wid={}; dims=[]; znane=set()
    for v in widoki_strony(page):
        if abs(float(v.Rotation))>1e-8 or any(t in v.State for t in ('Invalid','Touched','Error')):
            raise ValueError('Niepotwierdzony układ widoku: '+v.Name)
        xy=na_arkusz(v,(0,0))
        if any(dist(na_arkusz(v,p),(xy[0]+p[0],xy[1]+p[1]))>1e-6 for p in ((1,0),(0,1))):
            raise ValueError('Niepotwierdzona translacja sceny: '+v.Name)
        b=obwiednia_z_geometrii(v)
        if b is None: raise ValueError('Brak obwiedni: '+v.Name)
        wid[v.Name]=przesun_prostokat(b,xy)
        _,dane,_=odczytaj_linie(v); linie={w.klucz:przebieg(w,p) for w,p in dane}
        for d in wymiary_widoku(v):
            if d.Name in znane: raise ValueError('Wymiar między widokami: '+d.Name)
            znane.add(d.Name)
            dims.append(przesun_wymiar(WymiarArkusza(d.Name,v.Name,obszar_napisu(opis_istniejacego(d),(float(d.X),float(d.Y))),linie.get(d.Name,())),xy))
    ocz={o.Name for o in page.Views if o.isDerivedFrom('TechDraw::DrawViewDimension')}
    if znane!=ocz or not wid: raise ValueError('Nie odczytano wszystkich wymiarów i widoków arkusza.')
    from rt_gwint_operacji_cad import obwiednia_notatki, sprawdz_notatke
    from rt_plan_wymiarow import zawiera, przecina
    notatki=[o for o in page.Views if o.TypeId=='TechDraw::DrawViewAnnotation' and (getattr(o,'RTGwintDane','') or 'RTRelief' in o.PropertiesList)]
    tab=list(tab)
    for o in notatki:
        if 'RTRelief' in o.PropertiesList:
            from rt_moletowanie import sprawdz
            sprawdz(o)
        else:
            sprawdz_notatke(o)
        r=obwiednia_notatki(o)
        if not zawiera(g,r) or any(przecina(r,q) for q in tab):
            raise ValueError('Adnotacja poza wolnym obszarem arkusza: '+o.Name)
        tab.append(r)
    nazwy_notatek={o.Name for o in notatki}
    if any(o.Name not in nazwy_notatek and not any(o.isDerivedFrom(t) for t in ('TechDraw::DrawProjGroup','TechDraw::DrawViewPart','TechDraw::DrawViewDimension')) for o in page.Views):
        raise ValueError('Arkusz zawiera elementy o nieznanej obwiedni.')
    return g,tuple(tab),wid,tuple(dims)


def diagnostyka(page):
    return audyt(*odczytaj(page))
