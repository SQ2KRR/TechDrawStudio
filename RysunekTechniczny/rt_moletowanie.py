"""Opis walca z danych Surface Studio, bez przypisywania klasy ISO."""
import json
from math import dist, isfinite
from rt_bryla import ten_sam, zrodlo
from rt_surface import kontrola_reliefu, relief, zrodlo_reliefu


def odrzuc_stala(nazwa):
    raise ValueError('Niedozwolona stała JSON '+nazwa)


def unikalne(pary):
    dane = dict(pary)
    if len(dane) != len(pary):
        raise ValueError('Powtórzony klucz opisu powierzchni.')
    return dane


def liczba(v):
    if type(v) not in (int, float) or not isfinite(v) or not 0 < v <= 1e6:
        raise ValueError('Nieprawidłowy parametr moletowania.')
    return format(v, '.9g').replace('.', ',')


def opis(r):
    import Part
    ob = zrodlo_reliefu(r)
    sciany = ob.Shape.Faces
    stan, uwagi = kontrola_reliefu(r, len(sciany))
    if stan != 'uzupelnij':
        raise ValueError(uwagi[0])
    zapis = r.OpisPowierzchniJSON
    if not 0 < len(zapis) <= 2_000_000:
        raise ValueError('Brak poprawnego opisu powierzchni.')
    dane = json.loads(zapis, object_pairs_hook=unikalne, parse_constant=odrzuc_stala)
    mapa = json.loads(r.ScianyJSON, parse_constant=odrzuc_stala)
    if (dane['schemat'] != 1 or dane['jednostki'] != 'mm'
            or dane['wersja_surface'] != r.WersjaSurfaceStudio
            or dane['zrodlo']['nazwa'] != ob.Name
            or dane['trojkaty'] != r.Mesh.CountFacets or not dane['trojkaty']
            or len(mapa) != 1 or len(dane['sciany']) != 1):
        raise ValueError('Wymagany spójny opis jednej ściany i siatki Surface Studio.')
    w = dane['sciany'][0]
    k = w['sciana']
    p = mapa[k]['parametry']
    podpis = mapa[k]['podpis']
    f = sciany[int(k[4:])-1]
    walec = f.Surface
    if (not isinstance(walec, Part.Cylinder) or podpis['typ'] != 'Cylinder'
            or w['geometria']['typ'] != 'Cylinder'
            or w['geometria']['topo'] != podpis['topo']
            or abs(f.Area-podpis['pole']) > 1e-5
            or abs(f.Area-w['geometria']['pole_mm2']) > 1e-5
            or dist(tuple(f.CenterOfMass), podpis['srodek']) > 1e-5
            or dist(tuple(walec.Axis), podpis['geometria']['os']) > 1e-6
            or abs(walec.Radius-podpis['geometria']['promien']) > 1e-6):
        raise ValueError('Ściana nie odpowiada zapisanemu walcowi.')
    zakres = w['zakres']
    if (w['moletowanie'] is not True or w['wzor'] != p['wzor']
            or w['kierunek'] != p['kierunek'] or not p.get('molet_dokladny')
            or zakres['maska'] or zakres['strefy'] or zakres['drugi_wzor']
            or (zakres['pas_od'], zakres['pas_do']) != (0,1)
            or w['zadane']['podzialka_mm'] != p['podzialka']
            or w['zadane']['wysokosc_mm'] != p['amplituda']):
        raise ValueError('Niejednorodny lub niespójny wzór. Wymaga ręcznego opisu.')
    kod = {'molet_rge':'RGE','molet_rgv':'RGV','molet_raa':'RAA',
           'molet_rbl':'RBL','molet_rbr':'RBR','molet_rke':'RKE','molet_rkv':'RKV'}[p['wzor']]
    a = w['zastosowane']
    z = a['liczba_zebow']
    if type(z) is not int or z < 1:
        raise ValueError('Niepoprawna liczba zębów.')
    return [f'Moletowanie {kod} · {k}', f'Walec bazowy Ø{liczba(2*walec.Radius)} mm',
            f'Siatka   z = {liczba(z)}', 'p = '+liczba(a['podzialka_rzeczywista_mm'])+' mm',
            'Głęb. zęba '+liczba(a['glebokosc_zeba_mm'])+' mm', 'Do potwierdzenia']


def sprawdz(o):
    r = o.RTRelief
    if (not relief(r) or not ten_sam(zrodlo(zrodlo_reliefu(r)), o.RTBaza)
            or r.PodpisZrodla != o.RTPodpis or list(o.Text) != opis(r)):
        raise ValueError('Nieaktualna adnotacja moletowania. Opracuj arkusz ponownie.')


def wstaw(page, r, baza, xy):
    doc = page.Document
    doc.openTransaction('Opis moletowania')
    try:
        o = doc.addObject('TechDraw::DrawViewAnnotation','MoletowanieRT')
        o.Label = 'Moletowanie – '+r.Label
        o.Text = opis(r)
        o.TextSize = 3.5
        for nazwa, typ, wartosc in [('RTRelief','Link',r), ('RTBaza','Link',baza),
                                     ('RTPodpis','String',r.PodpisZrodla)]:
            o.addProperty('App::Property'+typ,nazwa,'Rysunek techniczny')
            setattr(o,nazwa,wartosc)
            o.setEditorMode(nazwa,1)
        page.addView(o)
        o.X,o.Y = xy
        o.recompute()
        doc.recompute()
        sprawdz(o)
        if dist((float(o.X),float(o.Y)),xy) > .01 or set(o.State) & {'Invalid','Error'}:
            raise ValueError('FreeCAD nie zachował położenia opisu.')
        doc.commitTransaction()
        return o
    except Exception:
        doc.abortTransaction()
        raise


def uzupelnij(strony, obs):
    from rt_audyt_ukladu_cad import odczytaj
    from rt_audyt_ukladu import obwiednia_wymiaru
    from rt_gwint_operacji_cad import wolne_miejsce
    from rt_wskaznik import widoki_strony
    if len(obs) != 1:
        return []
    baza = obs[0]
    uwagi = []
    for r in baza.Document.Objects:
        if not relief(r) or not getattr(r,'OpisPowierzchniJSON',''):
            continue
        try:
            if not ten_sam(zrodlo(zrodlo_reliefu(r)), baza):
                continue
            tekst = opis(r)
            for page in strony:
                if any(ten_sam(getattr(o,'RTRelief',None),r) for o in page.Views):
                    break
                widok = next((v for v in widoki_strony(page) if len(v.Source)==1
                              and ten_sam(v.Source[0],baza)),None)
                if widok is None:
                    continue
                gr,tab,obrysy,wymiary = odczytaj(page)
                zajete = [*tab,*obrysy.values(),*(obwiednia_wymiaru(d) for d in wymiary)]
                xy = wolne_miejsce(gr,zajete,obrysy[widok.Name],tekst)
                if xy is not None:
                    wstaw(page,r,baza,xy)
                    uwagi.append('Dodano opis siatki. Sprawdź odnośnik i średnicę po obróbce.')
                    break
            else:
                uwagi.append('Brak miejsca na opis. '+' / '.join(tekst))
        except Exception as blad:
            uwagi.append('Pominięto opis moletowania. '+str(blad))
    return uwagi
