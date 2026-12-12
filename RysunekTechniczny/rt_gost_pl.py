"""Polskojęzyczna adaptacja formy 1 ESKD. Geometria tabliczki w mm papieru.
Nie jest deklaracją zgodności z GOST. Dodatkowe pola Studio mają własne miejsca.
"""
from xml.sax.saxutils import escape

SZEROKOSC = 185
WYSOKOSC = 55
MARGINESY = (20, 5, 5, 5)
POLA_DODATKOWE = {'Masa':'Masa [kg]', 'Litera':'Litera', 'Jednostka':'Jednostka projektowa',
                  'Sprawdzil':'Sprawdził', 'Zatwierdzil':'Zatwierdził'}


KROJ = "STUDIO Kreslarskie 1931"  # QtSvg nie obsługuje listy krojów; brak kroju → domyślny Qt
GRUBA = .7  # linia gruba ramki i głównych podziałów (ESKD: S = 0,5–1,4 mm)
CIENKA = .25


def tabliczka(x, y):
    """Forma 1 (185 × 55) po polsku: stałe rubryki, bez fikcyjnych danych i podpisów.

    Lewa część: rejestr zmian (u nas: tolerancje i technologia w dwóch
    pierwszych rubrykach — jedyne odstępstwo od formy), nagłówek Zm./Ark./
    Nr dokum./Podp./Data i sześć wierszy podpisów z pustym czwartym, jak
    w oryginale. Prawa część: oznaczenie, nazwa, Lit./Masa/Skala, arkusz,
    materiał i jednostka. Format — pod ramką, jak w ESKD.
    """
    a = []
    def linia(x1, y1, x2, y2, gr=CIENKA):
        a.append(f'<path d="M{x+x1:g} {y+y1:g}L{x+x2:g} {y+y2:g}" fill="none" stroke="black" stroke-width="{gr:g}"/>')
    def tekst(xx, yy, s, h=2.5, klucz=None, center=False):
        ed = f' freecad:editable="{klucz}"' if klucz else ''
        kotwica = ' text-anchor="middle"' if center else ''
        a.append(f'<text x="{x+xx:g}" y="{y+yy:g}" font-family="{KROJ}" font-style="normal" font-size="{h:g}"{ed}{kotwica}><tspan>{escape(s)}</tspan></text>')
    def wartosc(k, xx, yy, w, h, rozmiar):
        tekst(xx + w / 2, yy + h / 2 + rozmiar * .36, '—', rozmiar, k, True)
    a.append(f'<rect id="tabliczka-gost" x="{x:g}" y="{y:g}" width="185" height="55" fill="none" stroke="black" stroke-width="{GRUBA:g}"/>')
    # Lewa część 65 mm: kolumny 7 / 10 / 23 / 15 / 10, wiersze po 5 mm.
    linia(65, 0, 65, 55, GRUBA)
    linia(0, 10, 65, 10); linia(0, 15, 65, 15); linia(0, 20, 65, 20, GRUBA); linia(0, 25, 65, 25, GRUBA)
    for yy in (30, 35, 40, 45, 50): linia(0, yy, 65, yy)
    linia(7, 15, 7, 25, GRUBA)
    for xx in (17, 40, 55): linia(xx, 15, xx, 55, GRUBA)
    # Dwie górne rubryki rejestru zmian wykorzystane na dane warsztatowe Studio.
    tekst(1, 3.2, 'Tolerancje ogólne', 1.8); wartosc('Tolerancje', 0, 2, 65, 8, 2.5)
    tekst(1, 13.4, 'Technologia', 1.6); wartosc('Technologia', 18, 10, 47, 5, 2.3)
    wartosc('Rewizja', 0, 15, 7, 5, 2.5)
    for xx, w, s in ((0, 7, 'Zm.'), (7, 10, 'Ark.'), (17, 23, 'Nr dokum.'), (40, 15, 'Podp.'), (55, 10, 'Data')):
        tekst(xx + w / 2, 23.7, s, 2.2, center=True)
    for i, (k, s) in enumerate((('Autor', 'Oprac.'), ('Sprawdzil', 'Spraw.'), (None, 'Kontr. techn.'), (None, ''),
                                (None, 'Kontr. norm.'), ('Zatwierdzil', 'Zatw.'))):
        yy = 25 + 5 * i
        if s: tekst(1, yy + 3.7, s, 2.1)
        if k: wartosc(k, 17, yy, 23, 5, 2.5)
    wartosc('Data', 55, 25, 10, 5, 1.9)
    # Prawa część 120 mm.
    linia(65, 15, 185, 15, GRUBA); linia(135, 15, 135, 55, GRUBA); linia(65, 40, 185, 40, GRUBA)
    tekst(67, 3.2, 'Oznaczenie dokumentu', 1.8); wartosc('Numer', 65, 2, 120, 13, 5)
    tekst(67, 18.2, 'Nazwa', 1.8); wartosc('Nazwa', 65, 17, 70, 23, 4.5)
    tekst(67, 43.2, 'Materiał', 1.8); wartosc('Material', 65, 42, 70, 13, 3.5)
    # Lit. (3 × 5 mm) | Masa 17 | Skala 18; wiersz nagłówków 5 mm, wartości 15 mm.
    linia(135, 20, 185, 20, GRUBA); linia(150, 15, 150, 35, GRUBA); linia(167, 15, 167, 35, GRUBA)
    linia(140, 20, 140, 35); linia(145, 20, 145, 35)
    linia(135, 35, 185, 35, GRUBA); linia(155, 35, 155, 40)
    for xx, w, s in ((135, 15, 'Lit.'), (150, 17, 'Masa'), (167, 18, 'Skala')):
        tekst(xx + w / 2, 18.6, s, 2.2, center=True)
    wartosc('Litera', 135, 20, 15, 15, 3.5); wartosc('Masa', 150, 20, 17, 15, 3.5); wartosc('Skala', 167, 20, 18, 15, 3.5)
    tekst(136, 38.6, 'Arkusz / arkuszy', 1.9); wartosc('Arkusz', 155, 35, 30, 5, 2.5)
    tekst(137, 43.2, 'Jednostka', 1.8); wartosc('Jednostka', 135, 42, 50, 13, 3)
    return a


def dodatki(szer, wys, format_arkusza):
    """Elementy arkusza ESKD poza tabliczką: rubryka 26, kolumny lewego marginesu, Kopiował/Format.

    Wyłącznie puste rubryki i stałe etykiety — nie wpisujemy danych, których
    użytkownik nie podał (numery inwentarzowe, podpisy).
    """
    l, r, t, b = MARGINESY
    a = []
    def ramka(x, y, w, h, gr=GRUBA):
        a.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="none" stroke="black" stroke-width="{gr:g}"/>')
    def tekst(x, y, s, h=2.2, obrot=None, kotwica='start', klucz=None):
        tr = f' transform="rotate({obrot:g} {x:g} {y:g})"' if obrot is not None else ''
        ed = f' freecad:editable="{klucz}"' if klucz else ''
        a.append(f'<text x="{x:g}" y="{y:g}" font-family="{KROJ}" font-style="normal" font-size="{h:g}" text-anchor="{kotwica}"{tr}{ed}><tspan>{escape(s)}</tspan></text>')
    # Rubryka 26: oznaczenie dokumentu obrócone o 180°, w lewym górnym rogu ramki (pusta).
    ramka(l, t, 70, 14)
    # Kolumny lewego marginesu (od dołu): 25, 35, 25, 25, 35 mm; etykieta w pasie 5 mm.
    x0 = 8; y = wys - b
    for h, s in ((25, 'Nr inw. oryg.'), (35, 'Podpis i data'), (25, 'Zam. nr inw.'), (25, 'Nr inw. dubl.'), (35, 'Podpis i data')):
        if y - h < t + 16: break
        ramka(x0, y - h, l - x0, h); a.append(f'<path d="M{x0+5:g} {y-h:g}V{y:g}" stroke="black" stroke-width="{CIENKA:g}" fill="none"/>')
        tekst(x0 + 3.6, y - h / 2, s, 2.0, -90, 'middle')
        y -= h
    tekst(szer - r - 120, wys - 1.4, 'Kopiował', 2.2)
    tekst(szer - r - 40, wys - 1.4, 'Format', 2.2)
    tekst(szer - r - 28, wys - 1.4, '—', 2.2, klucz='Format')
    return a
