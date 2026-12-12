"""Ograniczona, transakcyjna korekta nowych lub jawnie wskazanych wymiarów.
Nie zmieniamy skali, referencji, napisów, widoków ani ręcznie przesuniętych wymiarów.
"""
from rt_korekta_ukladu import podziel, poprawa, symuluj
from rt_audyt_ukladu import audyt

LIMIT_WIDOKOW=4
LIMIT_WYMIAROW=24


def lepsze_polozenia(dane, widok, srodek, wpisy, obecne, propozycja):
    """Sprawdź też pojedyncze zmiany. Przesunięcie całej grupy naraz
    bywa niemożliwe, choć jeden wymiar można przenieść po drugiej stronie.
    """
    from rt_audyt_ukladu import przesun_prostokat
    from rt_plan_wymiarow import kandydaci
    from math import dist
    raport = audyt(*dane)
    if not raport['kolizje']:
        return None
    def koszt(wynik):
        istotne, zwykle = podziel(wynik)
        return len(istotne), len(zwykle)
    najlepsze = dict(obecne)
    ocena = raport
    if propozycja:
        test = symuluj(dane, widok, srodek, wpisy, propozycja)
        if poprawa(ocena, test):
            najlepsze, ocena = dict(propozycja), test
    if len(dane[3]) <= 40:
        obrys = przesun_prostokat(dane[2][widok], (-srodek[0], -srodek[1]))
        for klucz, wymiar in wpisy.items():
            if wymiar.rodzaj not in ('DistanceX', 'DistanceY'):
                continue
            if not any(klucz in para[1:] for para in ocena['kolizje']):
                continue
            najlepszy_koszt = koszt(ocena)
            opcje = sorted(kandydaci(wymiar, obrys, 8., poziomy=6),
                           key=lambda pkt: dist(pkt, obecne[klucz]))
            for pkt in opcje:
                nowe = dict(najlepsze)
                nowe[klucz] = pkt
                test = symuluj(dane, widok, srodek, wpisy, nowe)
                if koszt(test) < najlepszy_koszt and poprawa(ocena, test):
                    najlepsze, ocena = nowe, test
                    najlepszy_koszt = koszt(test)
    return najlepsze if poprawa(raport, ocena) else None


def pola_oznaczen(page, widoki):
    """Przy korekcie zostaw miejsce na groty i litery końców linii cięcia.

    TechDraw generuje je sam, bez odrębnych obiektów na stronie. Dla
    przekrojów osiowych szacujemy ich obszar w milimetrach na papierze.
    """
    from rt_bryla import osie_widoku, przewidywanie_widoku
    from rt_dodatkowe_cad import na_arkusz
    dlugosc, bok, luz = 15., 13., .5
    for przekroj in page.Views:
        if przekroj.TypeId != 'TechDraw::DrawViewSection':
            continue
        baza = przekroj.BaseView
        if not baza or baza.Name not in widoki:
            continue
        przewidywanie = przewidywanie_widoku(baza)
        if przewidywanie is None:
            continue
        ox, oy, _ = osie_widoku(baza.Direction, baza.XDirection)
        dx = przekroj.SectionOrigin - przewidywanie[1]
        x, y = na_arkusz(baza, (0., 0.))
        lewo, prawo, dol, gora = widoki[baza.Name]
        if abs(przekroj.SectionNormal.dot(ox)) > .99:
            x += dx.dot(ox) * baza.getScale()
            yield (x-bok, x+bok, gora+luz, gora+dlugosc)
            yield (x-bok, x+bok, dol-dlugosc, dol-luz)
        elif abs(przekroj.SectionNormal.dot(oy)) > .99:
            y += dx.dot(oy) * baza.getScale()
            yield (lewo-dlugosc, lewo-luz, y-bok, y+bok)
            yield (prawo+luz, prawo+dlugosc, y-bok, y+bok)


def korekta(page,dozwolone):
    from rt_audyt_ukladu_cad import odczytaj as odczytaj_arkusz
    from rt_punkt_kontrolny_cad import migawka, podpis_stron
    from rt_warsztat import widoki_strony, wymiary_widoku, geometria_wymiaru, plan
    from rt_wymiary import nieprzesuniety,postaw
    from rt_dodatkowe_cad import na_arkusz
    from rt_proces_cad import gotowy
    from rt_oznaczenia_dowod import bez_tolerancji
    from rt_przekroje import format_pomiaru
    from math import dist
    doc=page.Document; dozwolone=set(dozwolone); zmienione=0
    if not dozwolone: return 0
    gotowy(page)
    def odczytaj(strona):
        ramka, pola, widoki, wymiary = odczytaj_arkusz(strona)
        return ramka, pola + tuple(pola_oznaczen(strona, widoki)), widoki, wymiary
    def pozycje():
        return {d.Name:(float(d.X),float(d.Y)) for v in widoki_strony(page) for d in wymiary_widoku(v)}
    poczatek=odczytaj(page); a0,b0=podziel(audyt(*poczatek))
    problemy0=[n for _,a,b in a0|b0 for n in (a,b)]
    widok_dim={d.nazwa:d.widok for d in poczatek[3]}
    licz={}
    for n in problemy0:
        if n in dozwolone and n in widok_dim: licz[widok_dim[n]]=licz.get(widok_dim[n],0)+1
    for v in sorted(widoki_strony(page),key=lambda v:(-licz.get(v.Name,0),v.Name))[:LIMIT_WIDOKOW]:
        dane=odczytaj(page); raport=audyt(*dane); a,b=podziel(raport)
        if not a and not b: break
        problemy={n for _,a1,b1 in a|b for n in (a1,b1)}
        ruchome={}; wpisy={}
        for d in wymiary_widoku(v):
            if d.Name not in problemy or d.Name not in dozwolone or not nieprzesuniety(d): continue
            # Gabaryty mają własny kontrakt, a pozostałe specjalne oznaczenia
            # i wymiary tolerowane wymagają odrębnej kontroli, nie przesuwamy ich.
            if not bez_tolerancji(d): continue
            w=geometria_wymiaru(v,d)
            if w is None or w.rodzaj not in ('DistanceX','DistanceY','Distance'): continue
            # Rzut wzdłużny zapisuje średnicę jako odległość z prefiksem Ø.
            # Zmieniamy wyłącznie pozycję już potwierdzonego pomiaru.
            fmt = str(d.FormatSpec)
            if w.rodzaj in ('DistanceX', 'DistanceY') and fmt.startswith('Ø'):
                fmt = fmt[1:]
            if not format_pomiaru(fmt, w.rodzaj): continue
            ruchome[d.Name]=d; wpisy[d.Name]=w
        if not wpisy or len(wpisy)>LIMIT_WYMIAROW: continue
        xy,brak=plan(v,list(wpisy.values()),set(wpisy),rygorystycznie=True)
        obecne = {k: (float(d.X), float(d.Y)) for k, d in ruchome.items()}
        propozycja = xy if not brak and set(xy) == set(wpisy) else None
        xy = lepsze_polozenia(dane, v.Name, na_arkusz(v, (0,0)), wpisy, obecne, propozycja)
        if not xy: continue
        xy = {k: p for k, p in xy.items() if dist(p, obecne[k]) > 1e-6}
        if not xy: continue
        przed=pozycje(); mig,_=migawka(page); podpis=podpis_stron((page,))
        if any(not nieprzesuniety(d) for d in ruchome.values()): continue
        doc.openTransaction('Korekta kolizji wymiarów')
        try:
            for k,p in xy.items(): postaw(ruchome[k],p)
            doc.recompute(); gotowy(page)
            po=odczytaj(page); po_mig,_=migawka(page); aktualne=pozycje()
            if (po[:3]!=dane[:3] or podpis_stron((page,))!=podpis or po_mig!=mig
                    or set(aktualne)!=set(przed) or any(dist(aktualne[k],xy.get(k,p))>1e-6 for k,p in przed.items())
                    or not poprawa(raport,audyt(*po))):
                raise ValueError('Nie potwierdzono poprawy bez zmiany wartości, referencji i pozostałych położeń.')
            doc.commitTransaction()
            zmienione+=sum(dist(przed[k],p)>1e-6 for k,p in xy.items())
        except Exception:
            doc.abortTransaction(); doc.recompute(); raise
    return zmienione


class KorektaKolizji:
    def GetResources(self):
        return {'MenuText':'Korekta kolizji arkusza','ToolTip':'Przeplanuj tylko nieprzesunięte automatyczne wymiary liniowe, z kontrolą całego arkusza.'}
    def IsActive(self):
        import FreeCAD as App
        return App.ActiveDocument is not None
    def Activated(self):
        import FreeCAD as App
        import FreeCADGui as Gui
        from rt_warsztat import Q, widoki_strony, wymiary_widoku
        from rt_wymiary import komunikat
        from rt_bryla import ten_sam
        try:
            zaz=Gui.Selection.getSelection()
            if len(zaz)!=1 or zaz[0].TypeId!='TechDraw::DrawPage': raise ValueError('Zaznacz jeden arkusz TechDraw.')
            page=zaz[0]; doc=page.Document
            if Q.QMessageBox.question(Gui.getMainWindow(),'Korekta kolizji','Spróbować poprawić położenie automatycznych wymiarów liniowych? Ręczne wymiary i widoki pozostaną nieruchome.')!=Q.QMessageBox.Yes: return
            if App.ActiveDocument is None or not ten_sam(App.ActiveDocument.getObject(page.Name),page): raise ValueError('Zmieniono dokument.')
            n=korekta(page,{d.Name for v in widoki_strony(page) for d in wymiary_widoku(v)})
            Q.QMessageBox.information(Gui.getMainWindow(),'Korekta kolizji',f'Przesunięto {n} wymiarów. Pozostałe problemy sprawdź w raporcie odbioru.')
        except Exception as e: komunikat('Korekta kolizji',e)
