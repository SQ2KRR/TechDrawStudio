"""Plansze epok i podglądy z dokumentu FreeCAD. Nie zmienia dokumentu.

Dwa źródła figur:
* arkusz wykonawczy — te same kierunki i przekroje co rzuty TechDraw,
* zaznaczona bryła — podgląd w panelu jeszcze przed utworzeniem arkusza.
"""
from math import isfinite

import FreeCAD as App

from rt_plansza_epoki import Liternictwo, Opcje, plansza
from rt_dane_tabliczki import nazwa_dokumentu, nazwa_rysunku

STYLE_PLANSZ = ('leonardo', 'tesla', 'edison', 'plakat')
_LITERNICTWO = None
_PAMIEC_FIGUR = None  # jedna migawka geometrii, bez uchwytów dokumentu


def liternictwo():
    """Jedna instancja na sesję: krój TTF ładowany przez Qt tylko raz."""
    global _LITERNICTWO
    if _LITERNICTWO is None:
        ttf = None
        try:
            from rt_typografia_planszy import TypografiaPlanszy, qt
            q, _ = qt()
            if q.QGuiApplication.instance() is not None:
                ttf = TypografiaPlanszy()
        except Exception as e:  # brak Qt GUI — atlasy wektorowe wystarczą
            App.Console.PrintLog('Plansza: kroje TTF niedostępne: ' + str(e) + '\n')
        _LITERNICTWO = Liternictwo(ttf)
    return _LITERNICTWO


def dane_arkusza(page):
    dane = {}
    try:
        dane = {k: str(v) for k, v in dict(page.Template.EditableTexts).items()}
    except Exception:
        pass
    if not dane.get('Nazwa','').strip() or dane['Nazwa'].strip()=='—':
        dane['Nazwa']=nazwa_dokumentu(getattr(page,'Document',None),getattr(page,'Label',''))
    return dane


def _opis(ksztalty, page=None, styl='leonardo'):
    from rt_scena_cad import opis_modelu
    zdania = list(opis_modelu(ksztalty))
    if page is not None and styl == 'leonardo':
        try:
            from rt_opis_historyczny import z_arkusza
            zdania.extend(w for w in z_arkusza(page, styl) if w.startswith('Wymiary arkusza'))
        except Exception as e:
            App.Console.PrintLog('Plansza: bez wymiarów arkusza w notatce: ' + str(e) + '\n')
    return tuple(zdania)


def _nazwy_czesci(widok):
    """Nazwy obiektów źródłowych widoku, po jednej na bryłę (jak numeracja części w figurach)."""
    from rt_cechy_planszy import czytelne_nazwy
    try:
        return czytelne_nazwy([o.Label for o in widok.Source for _ in o.Shape.Solids])
    except Exception:
        return ()


def z_arkusza(page, styl, opcje=None, wybor=None, postep=None, *, dane_nadpisane=None):
    """Plansza z arkusza wykonawczego; `wybor` z okna miniatur (kierunki, izo, przekroje)."""
    from rt_scena_cad import figury_arkusza, figury_z_wyboru, ksztalty_widoku
    from rt_wskaznik import widoki_strony
    if styl not in STYLE_PLANSZ:
        raise ValueError('Plansza epoki: wybierz Leonarda, Teslę, Edisona lub plakat.')
    for v in widoki_strony(page):
        if any(s in v.State for s in ('Touched', 'Invalid', 'Error')):
            raise ValueError('Przelicz najpierw widok ' + v.Label)
    if postep: postep("Wyznaczanie rzeczywistych rzutów i przekrojów", 0, 0)
    if wybor:
        kierunki, izo, przekroje = wybor
        figury = figury_z_wyboru(page, kierunki, izo, przekroje)
    else:
        figury = figury_arkusza(page, izometria=True, ukryte=True)
    baza = next((v for v in widoki_strony(page) if getattr(v, 'Source', None)), None)
    dane = dane_arkusza(page)
    dane.update(dane_nadpisane or {})
    if baza is not None:
        dane['_opis'] = _opis(ksztalty_widoku(baza), page, styl)
        dane['_czesci'] = _nazwy_czesci(baza)
        from rt_cechy_planszy import opisy_i_sciany, oznacz_figury
        from rt_odnosniki_epoki import zrodlo_figury
        opisy, powiazania=opisy_i_sciany(list(baza.Source))
        dane['_technologia']=opisy
        if len(baza.Source)==1 and zrodlo_figury(baza) is not None:
            figury=oznacz_figury(figury,powiazania,zrodlo=zrodlo_figury(baza))
    if opcje is None:
        from rt_szablony import rozpoznaj_szablon
        try:
            fmt, _, orient, _ = rozpoznaj_szablon(page.Template.Template)
        except Exception:
            fmt, orient = 'A4', 'P'
        opcje = Opcje(format=fmt, pion=orient == 'P' or styl in ('tesla', 'edison'))
    return plansza(figury, styl, dane, opcje, liternictwo(), postep)


# ---------------------------------------------------------------- podgląd z zaznaczenia

def osie_rzutow(n, x):
    """Kierunki rzutów zgodnie z metodą pierwszego kąta (jak grupa rzutów TechDraw)."""
    from rt_bryla import osie_widoku
    ox, oy, on = osie_widoku(App.Vector(*n), App.Vector(*x))
    def t(v): return (v.x, v.y, v.z)
    return {
        'przod': (t(on), t(ox)),
        'gora': (t(oy), t(ox)),
        'lewy': (t(-ox), t(on)),
        'przeciwlegly': (t(-on), t(-ox)),
    }


def figury_podgladu(obs, n, x, *, gora=True, lewy=True, przeciwlegly=False, izometria=True,
                    przekroj='Brak', ciecie=50, ukryte=False, uwagi=None, postep=None, ksztalty=None):
    """Figury z zaznaczonej bryły dla ustawień panelu (bez tworzenia arkusza)."""
    from rt_bryla import ksztalt_globalny
    from rt_izometria import osie_izometrii
    from rt_scena_cad import figura
    ks = [ksztalt_globalny(o) for o in obs] if ksztalty is None else ksztalty
    if not ks:
        raise ValueError('Zaznacz bryłę modelu.')
    o = osie_rzutow(n, x); wynik = []
    def dodaj(kierunek, poziom, nazwa, rola, **opcje):
        if postep: postep('Rzut: '+nazwa, 0, 0)
        try: wynik.append(figura(ks, kierunek, poziom, nazwa, rola, postep=postep, **opcje))
        except (ValueError, RuntimeError) as e:
            if uwagi is None and rola!='przekroj': raise
            opis=f'{nazwa}: {type(e).__name__}: {e}'
            if uwagi is not None: uwagi.append(opis)
            else: App.Console.PrintLog('Podgląd: '+opis+'\n')
    dodaj(*o['przod'], 'Przód', 'rzut', ukryte=ukryte)
    if gora: dodaj(*o['gora'], 'Góra', 'rzut', ukryte=ukryte)
    if lewy: dodaj(*o['lewy'], 'Lewy', 'rzut', ukryte=ukryte)
    if przeciwlegly: dodaj(*o['przeciwlegly'], 'Widok od przeciwnej strony', 'rzut', ukryte=ukryte)
    if przekroj and przekroj != 'Brak':
        # Te same osie cięcia i położenie co w natywnym rt_polecenia.utworz.
        from rt_bryla import osie_widoku, obwiednia_rzutu
        ox, oy, on = osie_widoku(App.Vector(*n), App.Vector(*x))
        (w,h,_), centrum=obwiednia_rzutu(ks,on,ox)
        nv, xv, wymiar=(ox,-on,w) if przekroj=='Pionowy' else (oy,ox,h)
        punkt=centrum+nv*((ciecie/100-.5)*wymiar)
        dodaj(tuple(nv),tuple(xv),'Przekrój A–A','przekroj',przekroj=punkt)
    if izometria:
        from rt_czolo import osie_izometrii_czola
        # Widok ogólny od strony czoła, niezależnie od tego, czy kamera patrzyła z tyłu.
        try: ni, xi = osie_izometrii_czola(ks, tuple(n), tuple(x))
        except Exception: ni, xi = osie_izometrii(tuple(n), tuple(x))
        dodaj(ni, xi, 'Izometria', 'izometria')
    if not wynik:
        raise ValueError('Nie powstał żaden rzut. '+(' / '.join(uwagi or ()) or 'Sprawdź geometrię modelu.'))
    return wynik, ks


def podglad_epoki(obs, n, x, styl, ustawienia, dane, opcje, postep=None, *, toleruj_braki=False):
    if postep: postep("Wyznaczanie rzutów podglądu", 0, 0)
    global _PAMIEC_FIGUR
    from hashlib import sha256
    from rt_bryla import ksztalt_globalny
    ks=[ksztalt_globalny(o) for o in obs]
    specjalny=opcje.kolor_modelu if styl=='plakat' and opcje.kolor_modelu in ('przekroj','rozstrzelony') else ''
    ustawienia=dict(ustawienia)
    podpis=None
    if not opcje.podglad:
        podpisy=[]
        for o,k in zip(obs,ks):
            b=k.exportBrepToString(); b=b.encode('utf-8') if isinstance(b,str) else b
            podpisy.append((o.Document.Name,o.Name,str(o.Label),sha256(b).hexdigest()))
        podpis=(tuple(podpisy),tuple(n),tuple(x),tuple(sorted(ustawienia.items())),specjalny)
    if podpis is not None and _PAMIEC_FIGUR is not None and _PAMIEC_FIGUR[0]==podpis:
        if postep: postep('Wykorzystanie gotowych rzutów modelu',0,0)
        _,figury,opisy,czesci=_PAMIEC_FIGUR; uwagi=[]
    else:
        uwagi=[] if toleruj_braki else None
        from rt_cechy_planszy import czytelne_nazwy
        czesci=czytelne_nazwy([o.Label for o,k in zip(obs,ks) for _ in k.Solids])
        if specjalny:
            from rt_plakat_geometria_cad import rozloz_bryly, przekroj_przestrzenny, rozstrzelony
            ks,czesci=rozloz_bryly(obs,ks)
            ustawienia['izometria']=False  # jedna figura główna, oryginalne rzuty wokół
            if specjalny=='przekroj':
                glowna=przekroj_przestrzenny(ks,n,x,ustawienia.get('przekroj'),ustawienia.get('ciecie',50),postep)
                ustawienia['przekroj']='Brak'  # nie liczymy drugi raz tego samego cięcia
            else: glowna=rozstrzelony(ks,n,x,postep)
        figury,_=figury_podgladu(obs,n,x,**ustawienia,uwagi=uwagi,postep=postep,ksztalty=ks)
        if specjalny: figury=[glowna,*figury]
        if postep: postep('Opis geometrii modelu',0,0)
        opisy=_opis(ks,None,styl)
        liczba_oczekiwana=1+sum(bool(ustawienia.get(k,d)) for k,d in (('gora',True),('lewy',True),('przeciwlegly',False),('izometria',True)))+bool(ustawienia.get('przekroj') not in (None,'','Brak'))+bool(specjalny)
        if podpis is not None and not uwagi and len(figury)==liczba_oczekiwana:
            _PAMIEC_FIGUR=(podpis,tuple(figury),opisy,czesci)
    dane = dict(dane); dane['Nazwa']=nazwa_rysunku(obs,dane.get('Nazwa')); dane['_opis'] = opisy; dane['_czesci'] = czesci
    # Metadane czytamy także przy trafieniu w pamięć HLR (mogły się zmienić).
    from rt_cechy_planszy import opisy_i_sciany, oznacz_figury
    opisy_tech, powiazania=opisy_i_sciany(obs,tylko_opisy=opcje.podglad)
    dane['_technologia']=opisy_tech
    if not specjalny:
        figury=oznacz_figury(figury,powiazania)
    wynik=plansza(figury, styl, dane, opcje, liternictwo(), postep)
    if uwagi:
        from dataclasses import replace
        wynik=replace(wynik,uwagi=list(wynik.uwagi)+uwagi)
    return wynik


def podglad_arkusza(obs, n, x, parametry, plan, wyglad=None, ustawienia=None):
    """Szablon arkusza i rzeczywiste rzuty HLR w miejscach planu (bez wymiarów)."""
    from rt_szablony import svg as szablon_svg
    from rt_uklad import FORMATY
    p = parametry
    ustawienia = dict(ustawienia or {})
    ustawienia.update(gora=p['gora'], lewy=p['lewy'], izometria=False, przeciwlegly=False,
                      przekroj=p.get('przekroj') or 'Brak')
    figury, _ = figury_podgladu(obs, n, x, **ustawienia)
    W, H = FORMATY[plan['format']]; W, H = (H, W) if p['pion'] else (W, H)
    from rt_rzutowanie import plan_metody,znak
    metoda=wyglad.metoda if wyglad else 'E'; kier=znak(metoda); plan=plan_metody(plan,metoda)
    s = plan['skala']; cx, cy = plan['x'], plan['y']
    if wyglad is not None:
        from rt_wyglad import szablon_wlasny
        tekst = szablon_wlasny(plan['format'], p['pion'], p.get('tabliczka', 'standard'), wyglad,podglad=True)
    else:
        tekst = szablon_svg(plan['format'], p['styl'], p['pion'], tabliczka=p.get('tabliczka', 'standard'))
    def obw(f):
        x0, x1, y0, y1 = f.granice(); return (x1 - x0), (y1 - y0), (x0 + x1) / 2, (y0 + y1) / 2
    przod = figury[0]; wf, hf, _, _ = obw(przod)
    pozycje = {'Przód': (cx, cy)}
    for f in figury[1:]:
        w, h, _, _ = obw(f)
        if f.nazwa == 'Lewy':
            pozycje[f.nazwa] = (cx + kier*((wf + w) * s / 2 + plan['odstep_x']), cy)
        elif f.nazwa == 'Góra':
            pozycje[f.nazwa] = (cx, cy - kier*((hf + h) * s / 2 + plan['odstep_y']))
        elif f.rola == 'przekroj':
            pozycje[f.nazwa] = (plan.get('sx', cx), plan.get('sy', cy))
    elementy = []
    grub = {'zarys': .5, 'krawedz': .5, 'gladka': .25}
    for f in figury:
        if f.nazwa not in pozycje:
            continue
        X, Y = pozycje[f.nazwa]; _, _, mx, my = obw(f)
        def pkt(q):
            return (X + (q[0] - mx) * s, H - (Y + (q[1] - my) * s))
        if f.przekroj:
            from rt_kreskowanie_przekroju import kreskuj
            tr = [tuple((X + (a - mx) * s, Y + (b - my) * s) for a, b in t) for t in f.przekroj]
            try:
                for a, b in kreskuj(tr, 2.5, .1):
                    elementy.append(f'<path d="M{a[0]:.2f},{H - a[1]:.2f} L{b[0]:.2f},{H - b[1]:.2f}" stroke="#222" stroke-width="0.18" fill="none"/>')
            except ValueError:
                pass
        for k, klasa in zip(f.kreski, f.klasy):
            if klasa == 'gladka':
                continue
            d = 'M' + ' L'.join(f'{a:.2f},{b:.2f}' for a, b in map(pkt, k))
            elementy.append(f'<path d="{d}" stroke="#111" stroke-width="{grub[klasa]}" fill="none" stroke-linecap="round"/>')
        for k in f.ukryte if p.get('ukryte') else ():
            d = 'M' + ' L'.join(f'{a:.2f},{b:.2f}' for a, b in map(pkt, k))
            elementy.append(f'<path d="{d}" stroke="#111" stroke-width="0.25" stroke-dasharray="2 1" fill="none"/>')
    return tekst.replace('</svg>', '\n'.join(elementy) + '\n</svg>')
