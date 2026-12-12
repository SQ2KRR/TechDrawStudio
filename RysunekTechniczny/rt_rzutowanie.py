"""Konwencja rzutowania; zmiana położenia widoków nie zmienia ich kierunku."""
METODY={'E':'First angle','A':'Third angle'}

def znak(metoda):
    if metoda not in METODY: raise ValueError('Nieznana metoda rzutowania.')
    return 1 if metoda=='E' else -1

def plan_metody(plan, metoda):
    """Plan wejściowy pierwszego kąta. Odbicie położeń, nigdy geometrii.
    Oś odbicia przechodzi przez środek użytecznej części arkusza, bez tabliczki.
    """
    if znak(metoda)==1: return dict(plan)
    from rt_uklad import STYLE, rozmiar_tabliczki
    l,r,t,b=STYLE[plan['styl']]; h=plan['wysokosc']; w=plan['szerokosc']
    xsum=l+w-r; ysum=b+rozmiar_tabliczki(plan['styl'])[1]+h-t
    wynik=dict(plan)
    for k in ('x','sx'): wynik[k]=xsum-plan[k]
    for k in ('y','sy'): wynik[k]=ysum-plan[k]
    return wynik

def z_arkusza(page):
    grupy=[o for o in page.Views if o.isDerivedFrom('TechDraw::DrawProjGroup')]
    opcje={str(o.ProjectionType).capitalize() for o in grupy}
    if not opcje: return 'E'
    if len(opcje)!=1: raise ValueError('Arkusz zawiera grupy różnych metod rzutowania.')
    wartosc=opcje.pop()
    if wartosc not in METODY.values(): raise ValueError('Nierozpoznana metoda rzutowania: '+wartosc)
    return next(k for k,v in METODY.items() if v==wartosc)
