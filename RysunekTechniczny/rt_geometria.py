"""Czysta geometria wektorowa i płaska – bez FreeCAD, testowalna zwykłym Pythonem.

Wektory to krotki (x, y, z) lub (x, y). Współrzędne widoku: milimetry arkusza
względem środka widoku, oś Y w górę (tak jak X/Y wymiarów TechDraw).
"""
import math

# Kolejność rozstrzygania remisów: przód, prawo, tył, lewo, góra, dół.
OSIE = ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1))
NAZWY_KIERUNKOW = {(0, -1, 0): 'Przód', (0, 1, 0): 'Tył', (1, 0, 0): 'Prawo',
                   (-1, 0, 0): 'Lewo', (0, 0, 1): 'Góra', (0, 0, -1): 'Dół'}
# Kamera bliżej osi niż 30° traktowana jest jako widok prostopadły.
PROG_PROSTOPADLY = math.cos(math.radians(30))


def skalarny(a, b):
    return sum(p * q for p, q in zip(a, b))


def wektorowy(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def najblizsza(osie, wektor):
    # Zaokrąglenie zamienia prawie-remis w remis, a remis wygrywa oś wcześniejsza w OSIE.
    return max(osie, key=lambda a: round(skalarny(a, wektor), 2))


def orientacja_z_kamery(do_widza, prawo):
    """Kierunek widoku głównego (n) i oś pozioma obrazu (x) z orientacji kamery.

    Kamera prawie prostopadła do osi: najbliższa oś i obrót obrazu jak na ekranie.
    Kamera skośna (np. domyślna izometria): najbliższa oś POZIOMA i pion = Z,
    bo widok główny detalu warsztatowego jest widokiem z boku, a remis izometrii
    ma dawać przód, nie przypadkowy bok.
    """
    n = najblizsza(OSIE, do_widza)
    if skalarny(n, do_widza) < PROG_PROSTOPADLY:
        n = najblizsza([a for a in OSIE if a[2] == 0], do_widza)
        return n, wektorowy((0, 0, 1), n)
    prostopadle = [a for a in OSIE if skalarny(a, n) == 0]
    return n, najblizsza(prostopadle, prawo)


def nazwa_kierunku(n):
    klucz = tuple(int(round(c)) for c in n)
    return NAZWY_KIERUNKOW.get(klucz, 'kierunek nietypowy')


def czy_skosna(do_widza):
    return skalarny(najblizsza(OSIE, do_widza), do_widza) < PROG_PROSTOPADLY


def wybierz_okrag(kandydaci, tolerancja):
    """Najlepszy okrąg/łuk dla wskazania.

    kandydaci: słowniki z kluczami 'odleglosc' (od punktu do krzywej),
    'wewnatrz' (punkt w kole lub wycinku łuku) i 'promien'.
    Najpierw krzywa najbliższa w tolerancji; gdy żadnej nie ma – najmniejszy
    okrąg zawierający punkt (klik w środek otworu wybiera otwór, nie fazę).
    """
    bliskie = [k for k in kandydaci if k['odleglosc'] <= tolerancja]
    if bliskie:
        return min(bliskie, key=lambda k: (k['odleglosc'], k['promien']))
    zawierajace = [k for k in kandydaci if k['wewnatrz']]
    if zawierajace:
        return min(zawierajace, key=lambda k: k['promien'])
    return None


def kat(punkt, srodek):
    return math.degrees(math.atan2(punkt[1] - srodek[1], punkt[0] - srodek[0])) % 360.0


def wycinek(poczatek, posrodku, koniec, srodek):
    """(kąt początkowy, rozpiętość) łuku w stopniach, liczone przeciwnie do wskazówek zegara.

    Punkt ze środka łuku rozstrzyga kierunek, więc wynik nie zależy od orientacji
    krzywej (rzut TechDraw bywa odbity względem osi Y).
    """
    a, m, b = kat(poczatek, srodek), kat(posrodku, srodek), kat(koniec, srodek)
    if (m - a) % 360.0 <= (b - a) % 360.0:
        return a, (b - a) % 360.0
    return b, (a - b) % 360.0


def w_wycinku(punkt, srodek, poczatek_kata, rozpietosc):
    """Czy kierunek punktu od środka leży w wycinku łuku (kąty w stopniach)."""
    return (kat(punkt, srodek) - poczatek_kata) % 360.0 <= rozpietosc + 1e-9


def suma_wycinkow(wycinki):
    """Łączna rozpiętość (stopnie, maks. 360) wycinków (początek, rozpiętość) jednego okręgu.

    TechDraw dzieli okrąg otworu na kilka łuków, gdy przecinają go inne krawędzie;
    o tym, czy to pełny okrąg, decyduje suma, nie pojedynczy łuk.
    """
    odcinki = []
    for a, r in wycinki:
        if r >= 360.0:
            return 360.0
        a %= 360.0
        if a + r > 360.0:
            odcinki += [(a, 360.0), (0.0, a + r - 360.0)]
        else:
            odcinki.append((a, a + r))
    suma, koniec = 0.0, None
    for a, b in sorted(odcinki):
        if koniec is None or a > koniec:
            suma += b - a
            koniec = b
        elif b > koniec:
            suma += b - koniec
            koniec = b
    return min(suma, 360.0)


def odleglosc_od_luku(punkt, srodek, promien, poczatek_kata=0.0, rozpietosc=360.0):
    """Najkrótsza odległość punktu od okręgu lub łuku."""
    d = math.hypot(punkt[0] - srodek[0], punkt[1] - srodek[1])
    if rozpietosc >= 360.0 or w_wycinku(punkt, srodek, poczatek_kata, rozpietosc):
        return abs(d - promien)
    konce = [(srodek[0] + promien * math.cos(math.radians(k)), srodek[1] + promien * math.sin(math.radians(k)))
             for k in (poczatek_kata, poczatek_kata + rozpietosc)]
    return min(math.hypot(punkt[0] - x, punkt[1] - y) for x, y in konce)


def kandydat_okregu(punkt, srodek, promien, poczatek_kata=0.0, rozpietosc=360.0):
    """Opis okręgu/łuku względem wskazanego punktu, wejście dla wybierz_okrag."""
    pelny = rozpietosc >= 360.0
    d = math.hypot(punkt[0] - srodek[0], punkt[1] - srodek[1])
    wewnatrz = d < promien and (pelny or w_wycinku(punkt, srodek, poczatek_kata, rozpietosc))
    return {'odleglosc': odleglosc_od_luku(punkt, srodek, promien, poczatek_kata, rozpietosc),
            'wewnatrz': wewnatrz, 'promien': promien, 'pelny': pelny, 'rozpietosc': rozpietosc}
