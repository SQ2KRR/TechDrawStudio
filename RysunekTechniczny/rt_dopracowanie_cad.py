"""Dopracowanie arkusza po automatycznym wymiarowaniu.

Kolejność ma znaczenie: najpierw wymiary (ze szkicu, położenia otworów)
i ewentualne dosunięcie rzutów do ramki, potem osie, na końcu odnośniki —
te ostatnie szukają wolnego miejsca między wszystkim, co już stoi na arkuszu.
"""
import FreeCAD as App


def linie_niewidoczne(strony):
    """Rzut z włączonymi liniami niewidocznymi, który ich nie pokazał, liczymy ponownie.

    TechDraw liczy HLR w tle; zmiana HardHidden w trakcie liczenia potrafi
    zostawić jeden rzut z wynikiem sprzed zmiany. Zwraca uwagi raportu.
    """
    from rt_izometria import pomocnicza
    from rt_proces_cad import gotowy
    from rt_warsztat import widoki_strony
    uwagi = []
    for page in strony:
        do_odswiezenia = [v for v in widoki_strony(page)
                          if getattr(v, 'HardHidden', False) and not pomocnicza(v) and not v.getHiddenEdges()]
        if not do_odswiezenia:
            continue
        for v in do_odswiezenia:
            v.touch()
        page.Document.recompute()
        try:
            gotowy(page)
        except RuntimeError as e:
            uwagi.append(str(e))
            continue
        naprawione = [v.Label for v in do_odswiezenia if v.getHiddenEdges()]
        if naprawione:
            uwagi.append(f'{page.Label}: przeliczono linie niewidoczne — {", ".join(naprawione)}.')
    return uwagi


def dopracuj(strony, obs, rozpoznania, nowe):
    """Wymiary ze szkiców, położenia otworów, osie, odnośniki gwintów, moletowania i faz."""
    from rt_dopasowanie_ramki_cad import dosun_arkusze
    from rt_objasnienia_cad import uzupelnij as objasnij
    from rt_osie_otworow_cad import osie_arkuszy
    from rt_wymiary_szkicu_cad import uzupelnij_wymiary
    uwagi = []
    for krok in (lambda: uzupelnij_wymiary(strony, obs, rozpoznania),
                 lambda: dosun_arkusze(strony),
                 lambda: osie_arkuszy(strony, obs, rozpoznania),
                 lambda: objasnij(strony, obs, rozpoznania, nowe)):
        try:
            uwagi.extend(krok())
        except Exception as e:
            # Jeden krok nie może zablokować pozostałych; arkusz zostaje ważny.
            App.Console.PrintWarning(f'TechDraw Studio: dopracowanie arkusza — {type(e).__name__}: {e}\n')
            uwagi.append(f'Dopracowanie arkusza: {type(e).__name__}: {e}')
        uwagi.extend(przelicz(strony))
    return uwagi


def przelicz(strony):
    """Linie kosmetyczne i nowe wymiary oznaczają rzut jako zmieniony; następny krok
    odczytuje układ arkusza, więc czekamy na zakończenie przeliczenia."""
    from rt_proces_cad import gotowy
    uwagi = []
    for page in strony:
        page.Document.recompute()
        try:
            gotowy(page)
        except RuntimeError as e:
            uwagi.append(str(e))
    return uwagi
