"""Polska szkoła kreślarska — adaptacja źródeł z 1931 r.
Tabliczka autorska; wymiary pól nie są rekonstrukcją tablicy PN/o-512.
"""
from xml.sax.saxutils import escape

STYL = 'lwow1931'
SZEROKOSC, WYSOKOSC = 180, 40
MARGINESY = (5, 5, 5, 5)
SKALE_1931 = (10, 5, 2, 1, .4, .2, .1, .04, .02, .01, .005, .002)


def tabliczka(x, y):
    """Pola zgodne z dotychczasowym edytorem, bez fikcyjnych danych."""
    a = [f'<rect id="tabliczka-lwow1931" x="{x:g}" y="{y:g}" width="180" height="40" fill="none" stroke="black" stroke-width="0.6"/>']
    def linia(x1, y1, x2, y2, gr=.2):
        a.append(f'<path d="M{x+x1:g} {y+y1:g}L{x+x2:g} {y+y2:g}" fill="none" stroke="black" stroke-width="{gr:g}"/>')
    def pole(k, nazwa, xx, yy, w, h, duze=False):
        a.append(f'<text x="{x+xx+1.5:g}" y="{y+yy+3.1:g}" font-family="STUDIO Kreslarskie 1931" font-style="normal" font-size="2.5">{escape(nazwa)}</text>')
        a.append(f'<text x="{x+xx+1.5:g}" y="{y+yy+h-1.6:g}" font-family="STUDIO Kreslarskie 1931" font-style="normal" font-size="{5 if duze else 3.5}" freecad:editable="{k}"><tspan>—</tspan></text>')
    # Wyróżniona nazwa i numer; rubryki opracowania osobno od danych części.
    linia(0,12,180,12,.4); linia(0,22,180,22); linia(0,31,180,31)
    linia(112,0,112,12); linia(92,12,92,22); linia(128,12,128,22); linia(154,12,154,22)
    linia(90,22,90,31); linia(90,31,90,40); linia(145,31,145,40)
    for args in (
        ('Nazwa','Nazwa przedmiotu',0,0,112,12,True),('Numer','Nr rysunku',112,0,68,12,True),
        ('Material','Materjał',0,12,92,10),('Skala','Podziałka',92,12,36,10),
        ('Format','Format',128,12,26,10),('Arkusz','Arkusz',154,12,26,10),
        ('Tolerancje','Tolerancje ogólne',0,22,90,9),('Technologia','Obróbka',90,22,90,9),
        ('Autor','Kreślił',0,31,90,9),('Data','Data',90,31,55,9),('Rewizja','Zmiana',145,31,35,9)):
        pole(*args)
    return a
