"""Deterministyczna warstwa papieru i pióra. Nie zmienia geometrii CAD."""
from math import hypot, ceil
from random import Random


def papier_svg(szer, wys, styl, faktura):
    """Wektorowe gradienty i delikatne ziarno, bez filtrów i obrazów zewnętrznych."""
    leo = styl == 'leonardo'
    kolor = '#e8d6b1' if leo else '#f8f6ee' if faktura else '#ffffff'
    out = [f'<rect width="{szer}" height="{wys}" fill="{kolor}"/>']
    if not faktura:
        return out
    moc = faktura / 100
    skala = min(szer, wys) / 297
    los = Random(1500 if leo else 1894)
    out.extend(['<defs>',
        '<radialGradient id="papier-brzegi" cx="49%" cy="47%" r="72%">',
        '<stop offset="0%" stop-color="#fff5da" stop-opacity=".36"/>',
        '<stop offset="55%" stop-color="#fff5da" stop-opacity="0"/>',
        '<stop offset="100%" stop-color="#896032" stop-opacity=".64"/>',
        '</radialGradient>',
        '<radialGradient id="papier-plama">',
        '<stop offset="0%" stop-color="#83592e" stop-opacity=".22"/>',
        '<stop offset="100%" stop-color="#83592e" stop-opacity="0"/>',
        '</radialGradient>', '</defs>',
        f'<g opacity="{moc*(.74 if leo else .12):.3f}">',
        f'<rect width="{szer}" height="{wys}" fill="url(#papier-brzegi)"/>'])
    for _ in range(24 if leo else 14):
        x,y = los.uniform(0,szer),los.uniform(0,wys)
        rx,ry = los.uniform(18,70)*skala,los.uniform(12,48)*skala
        out.append(f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" fill="url(#papier-plama)" opacity="{los.uniform(.12,.40):.3f}"/>')
    out.append('</g>')
    for _ in range(round(2300*moc)):
        x,y=los.uniform(0,szer),los.uniform(0,wys)
        r=los.uniform(.035,.18)*skala
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.3f}" fill="#795736" opacity="{los.uniform(.025,.15):.3f}"/>')
    return out


def odcinki_piora(punkty, skala_rzutu, skala_papieru, los):
    """Dzieli dłuższą kreskę na części o zmiennej szerokości.
    Oś każdego fragmentu pozostaje na oryginalnej polilinii. Jednostki wejścia
    dowolne, skala_rzutu przelicza je na mm arkusza. Bez przesuwania konturów.
    """
    dlugosc=sum(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(punkty,punkty[1:]))
    if dlugosc <= 1e-12:
        return ()
    mm=dlugosc*skala_rzutu/skala_papieru
    bazowa=(.18+.15*min(1,mm/35))*skala_papieru
    liczba=max(1,min(16,ceil(mm/12)))
    krok=dlugosc/liczba
    wynik=[]; fragment=[punkty[0]]; przebyto=0.; granica=krok
    for a,b in zip(punkty,punkty[1:]):
        d=hypot(b[0]-a[0],b[1]-a[1])
        if d<=1e-12: continue
        while len(wynik)<liczba-1 and granica<przebyto+d:
            t=(granica-przebyto)/d
            q=(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))
            fragment.append(q)
            if len(fragment)>=2:
                wynik.append((tuple(fragment),bazowa*los.uniform(.76,1.30)))
            fragment=[q]; granica+=krok
        fragment.append(b); przebyto+=d
    if len(fragment)>=2: wynik.append((tuple(fragment),bazowa*los.uniform(.76,1.30)))
    return tuple(wynik)


def odcinki_cienia_piora(punkty, skala_rzutu, skala_papieru):
    """Kreska cienia z łagodnym wejściem/wyjściem pióra.
    Dzielimy tylko istniejącą polilinię, bez wygładzania lub przesuwania osi.
    Zakończenia słabsze niż środek. Brak dodatkowych punktów poza geometrią.
    """
    dl=sum(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(punkty,punkty[1:]))
    if dl<=1e-12: return ()
    if dl*skala_rzutu<3*skala_papieru:
        return ((tuple(punkty),.105*skala_papieru),)
    granice=(.14,.32,.68,.86,1.)
    grubosci=(.065,.115,.155,.115,.065)
    wynik=[]; fragment=[punkty[0]]; przebyto=0.; indeks=0
    for a,b in zip(punkty,punkty[1:]):
        d=hypot(b[0]-a[0],b[1]-a[1])
        if d<=1e-12: continue
        while indeks<len(granice)-1 and granice[indeks]*dl<=przebyto+d:
            t=max(0.,min(1.,(granice[indeks]*dl-przebyto)/d))
            q=(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))
            if q!=fragment[-1]: fragment.append(q)
            if len(fragment)>1: wynik.append((tuple(fragment),grubosci[indeks]*skala_papieru))
            fragment=[q]; indeks+=1
        if b!=fragment[-1]: fragment.append(b)
        przebyto+=d
    if len(fragment)>1: wynik.append((tuple(fragment),grubosci[indeks]*skala_papieru))
    return tuple(wynik)
