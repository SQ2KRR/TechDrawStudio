"""Przesunięcie rzutów, gdy wymiary dodane po rozmieszczeniu wychodzą poza ramkę.

Układ arkusza rezerwuje jeden pas wymiarów wokół rzutów. Wymiary ze szkicu
i położenia otworów potrafią dołożyć drugi pas po jednej stronie, a po drugiej
zostaje wolne miejsce. Przesuwamy wtedy rzuty (z wymiarami i odnośnikami, które
są do nich przypięte) w stronę wolnego miejsca. Izometria i tabliczka stoją.
"""
MARGINES_MM = 2.0


def _suma(prostokaty):
    return (min(r[0] for r in prostokaty), max(r[1] for r in prostokaty),
            min(r[2] for r in prostokaty), max(r[3] for r in prostokaty))


def _przesun(r, dx, dy):
    return r[0] + dx, r[1] + dx, r[2] + dy, r[3] + dy


def przesuniecie(ramka, tresc, zakazane, margines=MARGINES_MM):
    """(dx, dy) mieszczące treść w ramce albo None, gdy się nie da bez kolizji."""
    from rt_plan_wymiarow import przecina
    c = _suma(tresc)
    przes = []
    for lo, hi, r_lo, r_hi in ((c[0], c[1], ramka[0], ramka[1]), (c[2], c[3], ramka[2], ramka[3])):
        brak_lo = (r_lo + margines) - lo
        brak_hi = hi - (r_hi - margines)
        if brak_lo > 0 and brak_hi > 0:
            return None  # za szeroko w obie strony — przesunięcie nie pomoże
        przes.append(brak_lo if brak_lo > 0 else -brak_hi if brak_hi > 0 else 0.)
    dx, dy = przes
    if dx == 0 and dy == 0:
        return 0., 0.
    if any(przecina(_przesun(r, dx, dy), z) for r in tresc for z in zakazane):
        return None
    return dx, dy


def dosun_do_ramki(page):
    """Zwraca opis przesunięcia albo pusty tekst."""
    from rt_audyt_ukladu import obwiednia_wymiaru
    from rt_audyt_ukladu_cad import odczytaj
    from rt_izometria import pomocnicza
    from rt_objasnienia_cad import obwiednia_balonu
    from rt_skala_zlozona_cad import granice
    from rt_warsztat import widoki_strony
    ramka, _, wid, dims = odczytaj(page)
    _, tabliczka = granice(page)
    widoki = widoki_strony(page)
    ruchome = {v.Name for v in widoki if not pomocnicza(v)}
    tresc = [wid[n] for n in ruchome if n in wid]
    tresc += [obwiednia_wymiaru(d) for d in dims if d.widok in ruchome]
    tresc += [obwiednia_balonu(b) for b in page.Views
              if b.TypeId == 'TechDraw::DrawViewBalloon' and getattr(b.SourceView, 'Name', '') in ruchome]
    if not tresc:
        return ''
    zakazane = list(tabliczka) + [wid[v.Name] for v in widoki if pomocnicza(v) and v.Name in wid]
    p = przesuniecie(ramka, tresc, zakazane)
    if p is None or p == (0., 0.):
        return ''
    dx, dy = p
    for o in page.Views:
        # Rzuty grupy stoją względem grupy; przekroje i szczegóły — względem arkusza.
        if o.TypeId == 'TechDraw::DrawProjGroup' or (o.isDerivedFrom('TechDraw::DrawViewPart')
                                                     and o.TypeId != 'TechDraw::DrawProjGroupItem'
                                                     and o.Name in ruchome):
            o.X = float(o.X) + dx
            o.Y = float(o.Y) + dy
    page.Document.recompute()
    return f'{page.Label}: rzuty przesunięte o {dx:+.0f}/{dy:+.0f} mm, aby wymiary zmieściły się w ramce.'


def dosun_arkusze(strony):
    uwagi = []
    for page in strony:
        try:
            opis = dosun_do_ramki(page)
        except (ValueError, RuntimeError) as e:
            uwagi.append(f'{page.Label}: nie sprawdzono wymiarów przy ramce ({e}).')
            continue
        if opis:
            uwagi.append(opis)
    return uwagi


def wycentruj_kompozycje(page):
    """Przesuń zestaw nowych rzutów razem z wymiarami i przekrojami."""
    from math import dist
    from rt_audyt_ukladu import obwiednia_wymiaru
    from rt_audyt_ukladu_cad import odczytaj
    from rt_dodatkowe_cad import na_arkusz, otworz
    from rt_dodatkowe_widoki import miejsce, powieksz
    from rt_skala_zlozona_cad import granice
    from rt_warsztat import widoki_strony

    # Samodzielnych notatek użytkownika nie przesuwamy względem rzutów.
    if any(o.TypeId == 'TechDraw::DrawViewAnnotation' for o in page.Views):
        return False
    ramka, podpisy, widoki, wymiary = odczytaj(page)
    _, tabliczka = granice(page)
    tresc = [*widoki.values(), *(obwiednia_wymiaru(w) for w in wymiary),
             *podpisy[len(tabliczka):]]
    a, b, c, d = _suma(tresc)
    srodek = ((a+b)/2, (c+d)/2)
    cel = ((ramka[0]+ramka[1])/2, (max(t[3] for t in tabliczka)+ramka[3])/2)
    xy = miejsce(ramka, [powieksz(t, MARGINES_MM) for t in tabliczka],
                 b-a+2*MARGINES_MM, d-c+2*MARGINES_MM, cel)
    if xy is None or dist(xy, srodek) < .5:
        return False
    dx, dy = xy[0]-srodek[0], xy[1]-srodek[1]
    rzuty = widoki_strony(page)
    przed = {v.Name: na_arkusz(v, (0, 0)) for v in rzuty}
    doc = page.Document
    doc.openTransaction('Wycentruj rzuty na arkuszu')
    try:
        for o in page.Views:
            if o.TypeId == 'TechDraw::DrawProjGroup' or (o.Name in przed and o.TypeId != 'TechDraw::DrawProjGroupItem'):
                o.X = float(o.X) + dx
                o.Y = float(o.Y) + dy
        doc.recompute()
        otworz(page)
        if any(dist(na_arkusz(v, (0, 0)), (przed[v.Name][0]+dx, przed[v.Name][1]+dy)) > .05 for v in rzuty):
            raise ValueError('Scena TechDraw nie potwierdziła położeń po przesunięciu.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise
    return True
