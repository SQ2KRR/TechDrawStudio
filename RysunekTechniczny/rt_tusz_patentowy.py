"""Profil patentowy: wartości fizyczne w mm papieru, nie w pikselach.
Inspiracja regułami z 1869 r. i 37 CFR 1.84. Wartości liczbowe są
ustaleniami projektowymi, a nie nakazami historycznego urzędu patentowego.
"""
from math import sqrt, isfinite

TUSZ='#000000'
GRUBOSCI={'zarys':.43,'krawedz':.29,'przekroj':.16,'ukryta':.16,
          'cien':.12,'odnosnik':.12,'podzial':.22}
ODSTEP_PRZEKROJU_MM=.85
ODSTEP_CIENIA_MM=.75
TOL_PASMA_MM=.002


def rzadkie_cienie(kreski, skala_rzutu):
    """Wybiera istniejące pasma 45° tak, by odstęp w druku nie zanikał.
    Pozostawia wszystkie odcinki wybranego pasma, także rozdzielone otworem.
    Nie przesuwa punktów ani nie rekonstruuje brakujących linii. Odcinki
    niezgodne z kontraktem prostych kresek są pomijane, nie prostowane.
    """
    if not isfinite(skala_rzutu) or skala_rzutu<=0:
        raise ValueError('Nieprawidłowa skala kreskowania patentowego.')
    q=skala_rzutu/sqrt(2); pasma={}
    for k in kreski:
        if len(k)<2: continue
        odleglosci=[(y-x)*q for x,y in k]
        if not all(isfinite(d) for d in odleglosci): continue
        if max(odleglosci)-min(odleglosci)>TOL_PASMA_MM: continue
        numer=round(odleglosci[0]/TOL_PASMA_MM)
        pasma.setdefault(numer,[]).append(tuple(k))
    ostatni=float('-inf'); wynik=[]
    for n,fragmenty in sorted(pasma.items()):
        polozenie=n*TOL_PASMA_MM
        if polozenie-ostatni >= ODSTEP_CIENIA_MM+2*TOL_PASMA_MM:
            wynik.extend(fragmenty); ostatni=polozenie
    return tuple(wynik)


def cienie_formy(kreski, skala_rzutu, odstep_mm=.65):
    """Wybiera całe, istniejące ścieżki cienia, również krzywoliniowe.

    Próbki służą wyłącznie do odrzucania zbyt gęstych linii. Nie są
    eksportowane. Konserwatywny margines uwzględnia odstęp próbek.
    Brak przycinania lub łączenia kresek nad niewidoczną powierzchnią.
    """
    from math import ceil, floor, hypot
    if not all(isfinite(x) and x > 0 for x in (skala_rzutu, odstep_mm)):
        raise ValueError('Nieprawidłowa skala lub odstęp cienia.')
    krok = odstep_mm / 4
    prog = odstep_mm + krok
    siatka = {}; wynik = []; limit = 180000; zuzyte = 0
    for k in kreski:
        if len(k) < 2: continue
        punkty = tuple((x*skala_rzutu, y*skala_rzutu) for x,y in k)
        if not all(isfinite(q) for xy in punkty for q in xy): continue
        probki = []; dl = 0.
        for (x,y),(u,v) in zip(punkty,punkty[1:]):
            d = hypot(u-x,v-y); dl += d
            n = max(1,ceil(d/krok))
            if n + zuzyte + len(probki) > limit: return tuple(wynik)
            probki.extend((x+(u-x)*i/n,y+(v-y)*i/n) for i in range(n))
        probki.append(punkty[-1]); zuzyte += len(probki)
        if dl < max(1.6,2*odstep_mm): continue
        def klucz(x,y): return floor(x/prog),floor(y/prog)
        def blisko(x,y):
            a,b = klucz(x,y)
            return any((u-x)**2+(v-y)**2 < prog**2
                       for i in range(a-1,a+2) for j in range(b-1,b+2)
                       for u,v in siatka.get((i,j),()))
        if any(blisko(x,y) for x,y in probki): continue
        wynik.append(tuple(k))
        for x,y in probki: siatka.setdefault(klucz(x,y),[]).append((x,y))
    return tuple(wynik)
