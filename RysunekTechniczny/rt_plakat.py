"""Plakat techniczny z modelu 3D — „na bogato”, pismem odręcznym w duchu Leonarda.

Figury rysuje to samo pióro co plansza Leonarda (drżąca kreska, kreskowanie
leworęczne, linie konstrukcyjne), ale układ jest plakatowy: tytuł kursywą,
duży widok przestrzenny, rzuty we wspólnej podziałce z wymiarami
gabarytowymi, karta danych z pomiarów B-Rep, notatki, róża wiatrów,
podziałka liniowa, pieczęć i tabliczka. Wszystkie liczby pochodzą z modelu.

Moduł nie importuje FreeCAD — działa na figurach rt_scena_epoki.Figura.
"""
import re
from dataclasses import replace
from math import cos, hypot, pi, sin
from xml.sax.saxutils import escape

from rt_kompozycja_plansz import Pole
from rt_plansza_epoki import FORMATY, Plansza, Wynik, _droga, _f, _obw, _puste, skroc_wyliczenie

PALETY = {
    # Tusz, papier (plik tekstury), moc winiety. Tusz zawsze ciemny na jasnym papierze.
    'sepia': dict(nazwa='Sepia', tusz='#3a2210', papier='papier_leonardo', winieta=.38),
    'blueprint': dict(nazwa='Atrament niebieski', tusz='#1d3a8c', papier='papier_leonardo', winieta=.30),
    'grafit': dict(nazwa='Grafit', tusz='#2a2a2a', papier='papier_patent', winieta=.18),
}
# Gęstość g/cm³ — masa tylko dla rozpoznanego materiału, inaczej jej nie podajemy.
GESTOSCI = (('stal nierdz', 7.9), ('stal', 7.85), ('żeliw', 7.2), ('alumin', 2.7), ('mosiądz', 8.5),
            ('brąz', 8.8), ('miedź', 8.96), ('tytan', 4.5), ('pla', 1.24), ('petg', 1.27), ('abs', 1.04),
            ('asa', 1.07), ('nylon', 1.14), ('pa12', 1.01), ('drewno', .6), ('dąb', .75))
# Szereg PN-EN ISO 5455 uzupełniony o 1:3, 1:4 i 1:6 — na plakacie liczy się czytelność rzutów.
PODZIALKI = (10, 5, 4, 2.5, 2, 1.5, 1, 1 / 1.5, 1 / 2, 1 / 2.5, 1 / 3, 1 / 4, 1 / 5, 1 / 6, 1 / 8, 1 / 10, 1 / 15,
             1 / 20, 1 / 25, 1 / 30, 1 / 40, 1 / 50, 1 / 75, 1 / 100)
WARSTWY = ('papier', 'ozdoby', 'konstrukcja', 'kolor_modelu', 'przekroj', 'forma', 'ukryte', 'kreski', 'cien', 'wymiary',
           'odnosniki', 'napisy', 'przetarcia')


def liczba(v, miejsca=1):
    """Zapis polski: przecinek dziesiętny, bez zbędnych zer."""
    t = f'{v:.{miejsca}f}'.rstrip('0').rstrip('.') if miejsca else f'{v:.0f}'
    return t.replace('.', ',')


def opis_podzialki(s):
    return f'{liczba(s, 2)} : 1' if s >= 1 else f'1 : {liczba(1 / s, 1)}'


def podzialka_zalecana(s):
    """Największa podziałka z szeregu nie większa od dopasowanej — rzuty mają prawdziwą skalę."""
    return next((p for p in PODZIALKI if p <= s * 1.0001), s)


def gestosc(material):
    # Dopasowanie od początku wyrazu: „nie ustalono” nie może znaczyć „stal”.
    m = (material or '').casefold()
    return next((g for nazwa, g in GESTOSCI if re.search(r'(?<![^\W\d_])' + re.escape(nazwa), m)), None)


def objetosc_cm3(zdania):
    for z in zdania:
        t = re.search(r'Objętość ([\d ,]+) cm³', z)
        if t:
            return float(t.group(1).replace(' ', '').replace(',', '.'))
    return None


class Plakat(Plansza):
    styl_pisma = 'plakat'

    def __init__(self, figury, dane, opcje, liternictwo, postep=None):
        # Pismo na plakacie zawsze czytelne wprost; pióro i kreskowanie jak u Leonarda.
        super().__init__(figury, 'leonardo', dane, replace(opcje, lustro=False), liternictwo, postep)
        from rt_styl_plakatu import parametry
        self.stylizacja=parametry(opcje.stylizacja,opcje.paleta,self.dane.get('Material',''))
        self.paleta = PALETY.get(opcje.paleta, PALETY['sepia'])
        self.tusz = self.paleta['tusz'] if opcje.kolor_modelu == 'pioro' else '#202020'
        self.warstwy = {n: [] for n in WARSTWY}
        from rt_plansza_epoki import teksty_epoki
        self.teksty = teksty_epoki('plakat', self.dane, opcje.teksty, 'pl')
        self.wymiary_rzutow = opcje.wymiary
        self.skala_rzutow = None
        self.siatka_rzutow = (1, 1)
        self.kolor_modelu = opcje.kolor_modelu
        if self.kolor_modelu not in ('pioro', 'jednolity', 'czesci','akwarela','przekroj','rozstrzelony','minimal'):
            raise ValueError('Nieznany sposób kolorowania plakatu.')
        if opcje.kompozycja_plakatu not in ('auto', 'klasyczna', 'centralna'):
            raise ValueError('Nieznana kompozycja plakatu.')

    # ------------------------------------------------ całość
    def rysuj(self):
        self.zglos('Papier, rama i kompozycja plakatu')
        self.papier_plakatu()
        strefy = self.strefy()
        from rt_styl_plakatu import rama,pola
        u=self.stylizacja
        from rt_podklad import papier_plakatu
        strefowa=papier_plakatu(self,strefy)
        if strefowa:
            pass
        elif u['tryb']=='Dotychczasowy' and u['rama']=='Podwójna' and u['motyw']=='Klasyczny' and u['grubosc']==100 and u['tusz']=='#293f51':
            self.rama()
        elif self.kolor_modelu!='minimal' or u['tryb']!='Dotychczasowy':
            rama(self)
        self.naglowek(strefy['naglowek'])
        self.figury_plakatu(strefy)
        if u['pola']=='Własne pola':
            pola(self,strefy['dane'])
        elif u['pola']=='Dane i notatki':
            self.pasmo_danych(strefy['dane'])
        self.uwagi.extend(self.technologia)
        self.zglos('Składanie końcowego SVG')
        svg = self.svg().replace('data-studio-styl="leonardo"', 'data-studio-styl="plakat"', 1)
        legenda = tuple((a, self.nazwa_cechy(b)) for a, b in self.legenda_liter)
        return Wynik(svg, legenda, len(self.figury), self.uwagi, dict(self.teksty))

    def strefy(self):
        """Prostokąty (x, y, w, h): nagłówek, widok główny, rzuty, pasmo danych."""
        W, H, k = self.W, self.H, self.k
        x0, y0 = 22 * k, 20 * k
        if self.stylizacja['podklad'].get('strefy'):
            x0=max(x0,23)
            y0=max(y0,13)
        w, h = W - 2 * x0, H - 2 * y0
        nag = (x0, y0, w, 34 * k)
        dol_h = (14*k if self.kolor_modelu=='minimal' else h * (.215 if self.opcje.pion else .30))
        if self.stylizacja['pola']=='Bez dolnego pasa': dol_h=0
        if self.stylizacja['pola']=='Własne pola': dol_h=h*(.215 if self.opcje.pion else .30)
        dane = (x0, y0 + h - dol_h, w, dol_h)
        srodek_y = nag[1] + nag[3] + 4 * k
        srodek = (x0, srodek_y, w, dane[1] - srodek_y - 6 * k)
        return dict(naglowek=nag, srodek=srodek, dane=dane)

    # ------------------------------------------------ papier i rama
    def papier_plakatu(self):
        from rt_plansza_epoki import obraz_base64
        W, H = self.W, self.H; f = 0 if self.kolor_modelu=='minimal' else self.opcje.faktura / 100
        self.warstwy['papier'].append(f'<rect width="{_f(W)}" height="{_f(H)}" fill="#ffffff"/>')
        if f <= 0:
            return
        o = 'P' if H > W else 'L'
        dane = obraz_base64(f"{self.paleta['papier']}_{o}.jpg")
        if dane is None:
            self.warstwy['papier'].append(f'<rect width="{_f(W)}" height="{_f(H)}" fill="#e9d8b4" opacity="{_f(f)}"/>')
        else:
            self.warstwy['papier'].append(
                f'<image x="0" y="0" width="{_f(W)}" height="{_f(H)}" preserveAspectRatio="none" '
                f'opacity="{_f(min(1., f))}" xlink:href="{dane}"/>')
        if self.stylizacja["winieta"]: self.winieta(f)
        if self.stylizacja["plamy"]: self.plamy(f)

    def winieta(self, f):
        """Ciemniejsze brzegi jak na starym arkuszu — gradient, bez zmiany tuszu."""
        moc = self.paleta['winieta'] * f
        self.warstwy['papier'].append(
            '<defs><radialGradient id="plakat_winieta" cx="50%" cy="48%" r="72%">'
            '<stop offset="62%" stop-color="#5a3a14" stop-opacity="0"/>'
            f'<stop offset="100%" stop-color="#5a3a14" stop-opacity="{_f(moc)}"/></radialGradient></defs>'
            f'<rect width="{_f(self.W)}" height="{_f(self.H)}" fill="url(#plakat_winieta)"/>')

    def plamy(self, f):
        """Kilka zażółceń papieru — stałe dla nazwy modelu (ten sam plakat przy każdym generowaniu)."""
        if f < .35:
            return
        for _ in range(int(6 + 10 * f)):
            x, y = self.los.u(0, self.W), self.los.u(0, self.H)
            r = self.los.u(1.2, 6.5) * self.k
            self.warstwy['papier'].append(
                f'<circle cx="{_f(x)}" cy="{_f(y)}" r="{_f(r)}" fill="#7a5320" fill-opacity="{_f(self.los.u(.03, .08) * f)}"/>')

    def linia(self, a, b, szer=.16, warstwa='ozdoby', drzenie=.05, jasnosc=.9):
        self.kreska_piora([a, b], szer * self.k, warstwa=warstwa, drzenie=drzenie, jasnosc=jasnosc)

    def rama(self):
        """Podwójna rama z narożnikami i znacznikami środka boków."""
        W, H, k = self.W, self.H, self.k
        if self.kolor_modelu=='minimal': return
        for d, szer in ((9 * k, .42), (11.2 * k, .14)):
            a, b, c, e = (d, d), (W - d, d), (W - d, H - d), (d, H - d)
            for p, q in ((a, b), (b, c), (c, e), (e, a)):
                self.linia(p, q, szer, drzenie=.03)
        for x, y, sx, sy in ((9, 9, 1, 1), (W / k - 9, 9, -1, 1), (W / k - 9, H / k - 9, -1, -1), (9, H / k - 9, 1, -1)):
            self.naroznik(x * k, y * k, sx, sy)
        for x, y in ((W / 2, 9 * k), (W / 2, H - 9 * k), (9 * k, H / 2), (W - 9 * k, H / 2)):
            self.romb(x, y, 1.6 * k)

    def naroznik(self, x, y, sx, sy):
        k = self.k; r = 7 * k
        self.warstwy['ozdoby'].append(
            f'<path d="M{_f(x)},{_f(y + sy * r)} A{_f(r)},{_f(r)} 0 0 {1 if sx * sy > 0 else 0} {_f(x + sx * r)},{_f(y)}" '
            f'fill="none" stroke="{self.tusz}" stroke-width="{_f(.16 * k)}" stroke-opacity=".8"/>')
        self.romb(x + sx * 4.2 * k, y + sy * 4.2 * k, 1.2 * k)

    def romb(self, x, y, r, pelny=True):
        self.warstwy['ozdoby'].append(
            f'<path d="M{_f(x)},{_f(y - r)} L{_f(x + r)},{_f(y)} L{_f(x)},{_f(y + r)} L{_f(x - r)},{_f(y)} Z" '
            f'fill="{self.tusz if pelny else "none"}" stroke="{self.tusz}" stroke-width="{_f(.12 * self.k)}" fill-opacity=".85"/>')

    # ------------------------------------------------ pismo
    def _tekst_svg(self, tekst, x, y, rozmiar, rola, wyrownanie, limit, obrot):
        """Tekst zastępczy tylko dla plakatu. Zachowuje Unicode i pełną treść."""
        rozmiar = min(rozmiar, limit / max(1., (.64 if self.kolor_modelu == 'minimal' else .85) * len(tekst))) if limit is not None else rozmiar
        kotwica = {'left': 'start', 'center': 'middle', 'right': 'end'}[wyrownanie]
        transform = f' transform="rotate({_f(obrot)} {_f(x)} {_f(y)})"' if obrot is not None else ''
        waga = '600' if rola == 'tytul' else '400'
        self.warstwy['napisy'].append(f'<text x="{_f(x)}" y="{_f(y)}" font-family="sans-serif" font-size="{_f(rozmiar)}" font-weight="{waga}" text-anchor="{kotwica}" fill="{self.tusz}"{transform}>{escape(tekst)}</text>')

    @staticmethod
    def _tekst_jednowierszowy(tekst):
        import unicodedata
        # Tabliczka może zawierać tekst wklejony z kilku wierszy. Znaki sterujące
        # nie powinny zatrzymywać tworzenia całej ilustracji.
        return ' '.join(''.join(' ' if unicodedata.category(z).startswith('C') else z
                                for z in str(tekst)).split())

    @staticmethod
    def _brak_glifu(blad):
        return str(blad).startswith(('Nieobsługiwany znak:', 'Nieobsługiwane znaki:'))

    def _dopasuj_napis(self, renderuj, rozmiar, minimum, limit, tekst):
        try:
            return renderuj(rozmiar, minimum, limit)
        except ValueError as e:
            if str(e) != 'Opis nie mieści się w polu bez utraty czytelności.' or limit is None:
                raise
        # Zmniejsz tylko napis, który rzeczywiście nie mieści się w polu.
        # Nie zmieniaj globalnych zasad typografii ani wymiarów modelu.
        pomiar = renderuj(rozmiar, rozmiar, None)
        docelowy = min(rozmiar, rozmiar * limit / max(pomiar.szerokosc_mm, 1e-12))
        if docelowy < .1:
            return None
        wynik = renderuj(docelowy, min(docelowy, .1), limit)
        self.uwagi.append('Dopasowano mniejszy napis do pola plakatu: ' + tekst)
        return wynik

    def pisz(self, tekst, x, y, rozmiar, rola='notatka', wyrownanie='left', limit=None, obrot=None, krycie=.9, wlasne_pismo=True):
        """Dopasowanie tekstu w wąskich polach bez przerywania generowania plakatu."""
        tekst = self._tekst_jednowierszowy(tekst)
        if not tekst:
            return None
        if rozmiar <= 0 or (limit is not None and limit <= 0):
            self.uwagi.append('Brak miejsca na napis na plakacie: ' + tekst)
            return None
        w = (self.lit.wlasny('plakat', rola, tekst, x, y, rozmiar, self.tusz, wyrownanie, limit)
             if wlasne_pismo else None)
        if w is None and self.kolor_modelu == 'minimal':
            self._tekst_svg(tekst, x, y, rozmiar, rola, wyrownanie, limit, obrot)
            return None
        # W szablonie tytuł jest kaligraficzny, reszta zgodna z wybranym pismem.
        if w is None and self.lit.ttf is not None and (rola == 'tytul' or getattr(self.lit, 'tryb', 'pioro') == 'druk'):
            def ttf(r, m, l):
                return self.lit.ttf.renderuj('plakat', rola, tekst, x, y, kolor=self.tusz,
                                              wyrownanie=wyrownanie, limit_mm=l, rozmiar_mm=r, minimum_mm=m)
            try:
                w = self._dopasuj_napis(ttf, rozmiar, rozmiar * .55, limit, tekst)
            except (RuntimeError, OSError):
                pass
            except ValueError as e:
                if not self._brak_glifu(e):
                    raise
        if w is None:
            def atlas(r, m, l):
                return self.lit.pioro.renderuj('leonardo_pioro', tekst, x, y, kolor=self.tusz, rola='notatka',
                                              wyrownanie=wyrownanie, limit_mm=l, rozmiar_mm=r, minimum_mm=m)
            try:
                w = self._dopasuj_napis(atlas, rozmiar * .8, rozmiar * .45, limit, tekst)
            except ValueError as e:
                if not self._brak_glifu(e):
                    raise
        if w is None:
            self.uwagi.append('Zastosowano zwykły tekst SVG dla napisu: ' + tekst)
            self._tekst_svg(tekst, x, y, rozmiar, rola, wyrownanie, limit, obrot)
            return None
        svg = w.svg if obrot is None else f'<g transform="rotate({_f(obrot)} {_f(x)} {_f(y)})">{w.svg}</g>'
        self.warstwy['napisy'].append(f'<g fill-opacity="{_f(krycie)}">{svg}</g>')
        if obrot is None:
            self.zajete.append(_obw(w))
        return w

    def zawin(self, tekst, szer, rozmiar, rola='notatka'):
        linie, biezaca = [], ''
        for slowo in tekst.split():
            proba = (biezaca + ' ' + slowo).strip()
            if biezaca and self.szerokosc(proba, rozmiar, rola) > szer:
                linie.append(biezaca); biezaca = slowo
            else:
                biezaca = proba
        return linie + ([biezaca] if biezaca else [])

    def szerokosc(self, tekst, rozmiar, rola):
        tekst = self._tekst_jednowierszowy(tekst)
        w = self.lit.wlasny('plakat', rola, tekst, 0, 0, rozmiar, self.tusz)
        if w is not None:
            return w.szerokosc_mm
        if self.kolor_modelu=='minimal': return len(tekst)*.64*rozmiar
        if self.lit.ttf is not None and (rola == 'tytul' or getattr(self.lit, 'tryb', 'pioro') == 'druk'):
            try:
                return self.lit.ttf.renderuj('plakat', rola, tekst, 0, 0, rozmiar_mm=rozmiar, minimum_mm=rozmiar).szerokosc_mm
            except (RuntimeError, OSError):
                pass
            except ValueError as e:
                if not self._brak_glifu(e): raise
        try:
            return self.lit.pioro.renderuj('leonardo_pioro', tekst, 0, 0, rozmiar_mm=rozmiar * .8,
                                           minimum_mm=rozmiar * .8).szerokosc_mm
        except ValueError as e:
            if not self._brak_glifu(e): raise
            return len(tekst)*.85*rozmiar

    # ------------------------------------------------ nagłówek
    def naglowek(self, strefa):
        x, y, w, h = strefa; k = self.k
        tytul = self.teksty.get('tytul')
        if not tytul and not _puste(self.opcje.teksty.get('tytul')): tytul = self.dane.get('Nazwa') or 'Studium'
        elif not tytul and not self.opcje.teksty.get('tytul'): tytul = self.dane.get('Nazwa') or 'Studium'
        srodek = x + w / 2
        if tytul: self.pisz(tytul, srodek, y + 17 * k, 17 * k, 'tytul', 'center', limit=w * .78)
        if self.kolor_modelu!='minimal' and self.stylizacja['ornament'] and self.stylizacja['motyw']!='Bez ozdób': self.ozdobnik(srodek, y + 23.5 * k, min(w * .62, 150 * k))
        podtytul = self.teksty.get('slogan')
        if podtytul:
            self.pisz(podtytul, srodek, y + 31 * k, 5.4 * k, 'naglowek', 'center', limit=w * .7)
        nr = self.dane.get('Numer')
        if not _puste(nr):
            self.pisz('Nr ' + str(nr).strip(), x + w, y + 6 * k, 4.2 * k, 'metadane', 'right')

    def ozdobnik(self, cx, cy, szer):
        """Linia pod tytułem: zwężające się pociągnięcia i romb pośrodku."""
        k = self.k; pol = szer / 2
        for kier in (-1, 1):
            a = (cx + kier * 4 * k, cy); c = (cx + kier * pol * .55, cy - 1.6 * k); b = (cx + kier * pol, cy)
            self.kreska_piora([a, c, b], .34 * k, warstwa='ozdoby', drzenie=.03, zakrzywiona=True)
            self.romb(cx + kier * pol * 1.03, cy, .8 * k)
        self.romb(cx, cy, 1.9 * k)
        self.romb(cx, cy, 3.2 * k, pelny=False)

    # ------------------------------------------------ figury
    def podziel_srodek(self, srodek, glowna, rzuty):
        """Widok główny dostaje tyle, ile potrzebuje przy pełnej szerokości; resztę — rzuty."""
        x, y, w, h = srodek; k = self.k
        if not rzuty:
            return srodek, None
        fx0, fx1, fy0, fy1 = self.figury[glowna].granice()
        if self.opcje.pion:
            s = w * .96 / max(fx1 - fx0, 1e-6)
            gh = min(h * .54, (fy1 - fy0) * s / .96 + 12 * k)
            return (x, y, w, gh), (x, y + gh + 2 * k, w, h - gh - 2 * k)
        s = h * .9 / max(fy1 - fy0, 1e-6)
        gw = min(w * (.66 if self.kolor_modelu in ('minimal','rozstrzelony') else .58), (fx1 - fx0) * s / .96 + 8 * k)
        return (x, y, gw, h), (x + gw + 6 * k, y, w - gw - 6 * k, h)

    def figury_plakatu(self, strefy):
        if self.kolor_modelu not in ('minimal','rozstrzelony'): self.przygotuj_litery()
        glowna, rzuty = self.podzial_figur()
        if self.kolor_modelu=='minimal': self.legenda_liter=(); self.litery={}
        if self.kolor_modelu=='rozstrzelony':
            czesci=sorted({sc.bryla for sc in self.figury[glowna].sciany.values()})
            self.legenda_liter=tuple((str(i+1),'część '+str(i+1)) for i in czesci)
            self.litery={}
        strefy['glowny'], strefy['rzuty'] = self.podziel_srodek(strefy['srodek'], glowna, rzuty)
        pola = [None] * len(self.figury)
        gx, gy, gw, gh = strefy['glowny']
        pola[glowna] = self.pole_w_strefie(glowna, (gx, gy, gw, gh - 8 * self.k), 1.)
        skala = self.wspolna_skala(rzuty, strefy['rzuty'])
        for i, pole in zip(rzuty, self.rozloz_rzuty(rzuty, strefy['rzuty'], skala)):
            pola[i] = pole
        centralna = self.opcje.kompozycja_plakatu == 'centralna' or (
            self.opcje.kompozycja_plakatu == 'auto' and self.kolor_modelu not in ('pioro','minimal','rozstrzelony') and not self.opcje.pion)
        if centralna and rzuty:
            alternatywa = self.uklad_centralny(strefy['srodek'], glowna, rzuty)
            if alternatywa is not None:
                pola, skala = alternatywa
            else:
                self.uwagi.append('Układ centralny nie mieści rzutów; zastosowano układ klasyczny.')
        if self.kolor_modelu == 'pioro':
            self.przygotuj_bufory(pola)
            mapy = [self.figura(f, p, i) for i, (f, p) in enumerate(zip(self.figury, pola), 1)]
            if self.opcje.konstrukcja:
                self.konstrukcje(pola, mapy)
        else:
            self.zglos('Kolorowanie widocznych powierzchni modelu')
            mapy = []
            self.przygotuj_bufory(pola,3.2 if self.opcje.podglad else 10.,[i==glowna or self.opcje.odnosniki and f.rola=='przekroj' for i,f in enumerate(self.figury)])
            for i, (f, pole) in enumerate(zip(self.figury, pola)):
                self.zglos('Widoczność i kolorowanie figur',i,len(self.figury))
                mapa, bufor, uwaga = self.bufory.pop(i+1)
                if uwaga: self.uwagi.append(uwaga)
                if i == glowna:
                    if self.stylizacja['tryb']=='Wyłączony': pass
                    elif bufor is not None:
                        from rt_kolor_plakatu import obraz_svg
                        self.warstwy['kolor_modelu'].append(obraz_svg(f, bufor, self.kolor_modelu, self.opcje.swiatlocien,self.stylizacja))
                    else:
                        self.uwagi.append('Brak siatki powierzchni głównego widoku; zachowano jego kontur.')
                szer=self.stylizacja['kontur']/100 if i==glowna and bufor is not None else 1
                self.rysuj_kontury(f,mapa,self.kolor_modelu=='akwarela' and i==glowna and self.stylizacja['tryb']!='Wyłączony',szer)
                mapy.append((mapa, bufor))
        self.opisz_figury(pola, mapy, rzuty, skala)

    def rysuj_kontury(self, f, mapa, akwarela=False, mnoznik=1):
        # W nowoczesnym plakacie rzuty otaczające model są czarno-białe i wektorowe.
        for kr, klasa in zip(f.kreski, f.klasy):
            if klasa == 'gladka': continue
            szer = (.30 if klasa == 'zarys' else .18)*mnoznik
            if not szer: continue
            if akwarela:
                self.kreska_piora(mapa.linia(kr),szer*self.k,warstwa='kreski',drzenie=.055,jasnosc=.78)
                continue
            self.warstwy['kreski'].append(f'<path d="{_droga(mapa.linia(kr))}" fill="none" stroke="#202020" stroke-width="{_f(szer*self.k)}" stroke-linejoin="round"/>')
        if self.opcje.ukryte and f.rola == 'rzut':
            for kr in f.ukryte:
                self.warstwy['ukryte'].append(f'<path d="{_droga(mapa.linia(kr))}" fill="none" stroke="#404040" stroke-width="{_f(.12*self.k)}" stroke-dasharray="{_f(1.5*self.k)} {_f(.8*self.k)}"/>')
        if f.przekroj:
            from rt_kreskowanie_przekroju import kreskuj
            for nr, b in enumerate(sorted(set(f.przekroj_bryly or (0,)))):
                tr = [tuple((x,-y) for x,y in mapa.linia(t)) for t, bb in zip(f.przekroj, f.przekroj_bryly or [0]*len(f.przekroj)) if bb == b]
                try:
                    kreski = kreskuj(tr, (1.1 + .25*(nr%2))*self.k, .05)
                except ValueError as e:
                    self.uwagi.append(f'{f.nazwa}: kreskowanie przekroju pominięto ({e}).'); continue
                for a,c in kreski:
                    self.warstwy['przekroj'].append(f'<path d="{_droga(((a[0],-a[1]),(c[0],-c[1])))}" fill="none" stroke="#202020" stroke-width="{_f(.12*self.k)}"/>')

    # Szerokości kolumn bocznych (część strefy) sprawdzane przy układzie centralnym.
    UDZIALY_BOCZNE = (.18, .21, .24, .27, .30, .33, .36)
    PRZEWAGA_GLOWNEJ = 1.5  # widok ogólny ma pozostać wyraźnie największy

    def _zapasy(self):
        """Miejsce na wymiar z boku (x) oraz wymiar i podpis pod rzutem (y)."""
        k = self.k
        return ((11 if self.wymiary_rzutow else 5) * k, (16 if self.wymiary_rzutow else 9) * k)

    def _podkolumny(self, grupa, n):
        """Rozdziel rzuty na n podkolumn o możliwie równej wysokości, w pierwotnej kolejności."""
        kolumny = [[] for _ in range(n)]; wys = [0.] * n
        for i in sorted(grupa, key=self._wys, reverse=True):
            j = min(range(n), key=lambda j: wys[j])
            kolumny[j].append(i); wys[j] += self._wys(i)
        kolumny = [[i for i in grupa if i in kol] for kol in kolumny if kol]
        return sorted(kolumny, key=lambda kol: grupa.index(kol[0]))  # czytamy od lewej jak na arkuszu

    def _skala_kolumny(self, kolumny, szer, wys):
        zx, zy = self._zapasy()
        sz = szer / len(kolumny)
        if sz < 30 * self.k:  # podpisy sąsiednich rzutów nie mogą na siebie wchodzić
            return 0.
        return min(min((wys - len(kol) * zy) / sum(map(self._wys, kol)),
                       min((sz - zx) / self._szer(i) for i in kol)) for kol in kolumny)

    def _bok(self, grupa, szer, wys):
        """Najlepsze ułożenie jednej strony: jedna albo dwie podkolumny."""
        if not grupa:
            return float('inf'), []
        warianty = [self._podkolumny(grupa, n) for n in (1, 2) if n <= len(grupa)]
        return max(((self._skala_kolumny(k, szer, wys), k) for k in warianty), key=lambda t: t[0])

    def uklad_centralny(self, strefa, glowna, rzuty):
        """Widok ogólny w środku, rzuty po obu stronach w jednej podziałce.

        Szukamy podziału rzutów na strony, liczby podkolumn i szerokości kolumn
        bocznych, który daje największą podziałkę rzutów z szeregu, przy
        zachowaniu przewagi widoku ogólnego. Stała kolumna 27 % i jeden stos
        rzutów dawały przy pięciu rzutach podziałkę 1:4 dla pokrętła Ø40.
        """
        x, y, w, h = strefa; k = self.k; przerwa = 3 * k
        fx0, fx1, fy0, fy1 = self.figury[glowna].granice()
        gw_m, gh_m = max(fx1 - fx0, 1e-6), max(fy1 - fy0, 1e-6)
        najwiekszy = max(max(self._szer(i), self._wys(i)) for i in rzuty)
        podzialy = []
        n = len(rzuty)
        for maska in range(1, 2 ** n) if n > 1 else (0,):
            lewa = [i for b, i in enumerate(rzuty) if maska >> b & 1]
            prawa = [i for i in rzuty if i not in lewa]
            if n > 1 and (not prawa or (maska & 1) == 0):
                continue  # pierwszy rzut zawsze po lewej: bez lustrzanych duplikatów
            podzialy.append((lewa, prawa))
        najlepszy = None
        for udzial in self.UDZIALY_BOCZNE:
            boczna = udzial * w
            gl = (x + boczna + przerwa, y, w - 2 * (boczna + przerwa), h - 8 * k)
            if gl[2] <= .3 * w:
                continue
            m = min(gl[2] * .96 / gw_m, gl[3] * .96 / gh_m)
            for lewa, prawa in podzialy:
                sl, kl = self._bok(lewa, boczna, h)
                sp, kp = self._bok(prawa, boczna, h)
                surowa = min(sl, sp)
                if not 0 < surowa < float('inf'):
                    continue
                s = podzialka_zalecana(surowa)
                if max(gw_m, gh_m) * m < self.PRZEWAGA_GLOWNEJ * najwiekszy * s:
                    continue
                klucz = (s, m)
                if najlepszy is None or klucz > najlepszy[0]:
                    najlepszy = (klucz, boczna, gl, kl, kp)
        if najlepszy is None:
            return None
        (s, _), boczna, gl, kl, kp = najlepszy
        pola = [None] * len(self.figury)
        pola[glowna] = self.pole_w_strefie(glowna, gl, 1.)
        _, zy = self._zapasy()
        dx = 3 * k if self.wymiary_rzutow else 0
        dy = zy / 2  # środek rysunku nad rezerwą na wymiar i podpis
        for x_boku, kolumny in ((x, kl), (x + w - boczna, kp)):
            for c, kol in enumerate(kolumny):
                cx = x_boku + boczna * (c + .5) / len(kolumny)
                zajete = sum(self._wys(i) * s + zy for i in kol)
                odstep = max(0., h - zajete) / len(kol)
                kursor = y
                for i in kol:
                    komorka = self._wys(i) * s + zy + odstep
                    cy = kursor + komorka / 2
                    pola[i] = Pole(i, cx + dx, cy - dy, s, self._szer(i) * s, self._wys(i) * s)
                    kursor += komorka
        return pola, s

    def podzial_figur(self):
        glowna = next((i for i, f in enumerate(self.figury) if f.rola == 'izometria'), 0)
        return glowna, [i for i in range(len(self.figury)) if i != glowna]

    def pole_w_strefie(self, i, strefa, wypelnienie):
        x0, x1, y0, y1 = self.figury[i].granice()
        x, y, w, h = strefa
        s = min(w * .96 / max(x1 - x0, 1e-6), h * .96 / max(y1 - y0, 1e-6)) * wypelnienie
        return Pole(i, x + w / 2, y + h / 2, s, (x1 - x0) * s, (y1 - y0) * s)

    def wspolna_skala(self, rzuty, strefa):
        """Jedna podziałka z szeregu dla wszystkich rzutów — jak na prawdziwym arkuszu."""
        if not rzuty:
            return None
        self.siatka_rzutow = max(self.siatki(len(rzuty)), key=lambda rk: self.skala_siatki(rzuty, strefa, *rk))
        limit = self.skala_siatki(rzuty, strefa, *self.siatka_rzutow)
        if limit <= 0:
            # Przy wielu figurach najpierw zmniejsz rezerwę, nie skalę poniżej zera.
            self.uwagi.append('Mało miejsca na rzuty; wybierz większy format lub mniej figur.')
        return podzialka_zalecana(max(limit, 1e-6))

    @staticmethod
    def siatki(n):
        """Możliwe układy (rzędy, kolumny) dla n rzutów: 4 rzuty — także 2 × 2."""
        return [(r, -(-n // r)) for r in (1, 2, 3) if r <= n and (r - 1) * -(-n // r) < n]

    def skala_siatki(self, rzuty, strefa, rzedy, kolumny):
        x, y, w, h = strefa; k = self.k
        zapas_x = 12 * k if self.wymiary_rzutow else 5 * k
        zapas_y = (17 if self.wymiary_rzutow else 10) * k
        kom_w, kom_h = w / kolumny - zapas_x, h / rzedy - zapas_y
        return min(min(kom_w / self._szer(i), kom_h / self._wys(i)) for i in rzuty)

    def _szer(self, i):
        x0, x1, _, _ = self.figury[i].granice(); return max(x1 - x0, 1e-6)

    def _wys(self, i):
        _, _, y0, y1 = self.figury[i].granice(); return max(y1 - y0, 1e-6)

    def rozloz_rzuty(self, rzuty, strefa, s):
        """Środki komórek siatki; figura przesunięta w prawo i w górę o miejsce na wymiary."""
        if not rzuty: return []
        x, y, w, h = strefa; k = self.k
        rzedy, kolumny = self.siatka_rzutow
        przes_x, przes_y = (4 * k, -5 * k) if self.wymiary_rzutow else (0, -3 * k)
        pola = []
        for n, i in enumerate(rzuty):
            r, c = divmod(n, kolumny)
            w_rzedzie = min(kolumny, len(rzuty) - r * kolumny)
            kom_w = w / w_rzedzie
            cx = x + kom_w * (c + .5) + przes_x
            cy = y + h / rzedy * (r + .5) + przes_y
            pola.append(Pole(i, cx, cy, s, self._szer(i) * s, self._wys(i) * s))
        return pola

    def opisz_figury(self, pola, mapy, rzuty, skala):
        k = self.k
        prostokaty = [(p.cx - p.w / 2, p.cy - p.h / 2, p.cx + p.w / 2, p.cy + p.h / 2) for p in pola]
        # Wymiary rysujemy po literach, więc ich pasy (z lewej i pod rzutem) zastrzegamy z góry.
        pasy = []
        if self.wymiary_rzutow:
            for i in rzuty:
                x0, y0, x1, y1 = prostokaty[i]
                pasy += [(x0 - 11 * k, y0, x0, y1), (x0, y1, x1, y1 + 9 * k)]
        for i, (f, (mapa, bufor)) in enumerate(zip(self.figury, mapy)):
            self.zglos('Odnośniki i wymiary', i, len(self.figury))
            if self.kolor_modelu=='rozstrzelony' and i not in rzuty:
                self.numery_czesci(f,bufor)
            elif self.kolor_modelu not in ('minimal','rozstrzelony') and (i not in rzuty or f.rola=='przekroj'):
                self.odnosniki(f, mapa, bufor, [r for j, r in enumerate(prostokaty) if j != i] + pasy)
            if i in rzuty and self.wymiary_rzutow:
                self.wymiary(f, mapa)
            self.podpis_figury(f, pola[i], i in rzuty)
        self.skala_rzutow = skala

    def numery_czesci(self,f,bufor):
        if bufor is None:
            self.uwagi.append('Nie wyznaczono widocznych powierzchni do numeracji części.'); return
        from rt_scena_epoki import np
        for i in sorted({s.bryla for s in f.sciany.values()}):
            ids={s.id for s in f.sciany.values() if s.bryla==i}
            if np is not None:
                yy,xx=np.nonzero(np.isin(bufor.ident,list(ids)))
                if not len(xx): continue
                k=int(np.argmin((xx-xx.mean())**2+(yy-yy.mean())**2)); j,l=int(yy[k]),int(xx[k])
            else:
                pp=[(j,l) for j,r in enumerate(bufor.ident) for l,v in enumerate(r) if v in ids]
                if not pp: continue
                j,l=pp[len(pp)//2]
            x,y=bufor.z_piksela(l,j); r=2.7*self.k
            self.warstwy['odnosniki'].append(f'<circle cx="{_f(x)}" cy="{_f(y)}" r="{_f(r)}" fill="white" stroke="#202020" stroke-width="{_f(.18*self.k)}"/>')
            self.warstwy['napisy'].append(f'<text x="{_f(x)}" y="{_f(y+1.1*self.k)}" font-family="sans-serif" text-anchor="middle" font-size="{_f(3.2*self.k)}" fill="#202020">{i+1}</text>')

    @staticmethod
    def _czysta_nazwa(f):
        import re
        return re.sub(r'\s*\(\d+(?:[.,]\d+)?:\d+(?:[.,]\d+)?\)$', '', re.sub(r'\d{3}$', '', f.nazwa.strip()))

    def _nazwa_wzgledna(self, f):
        """„Widok od +Z” z arkusza → „tył”/„dół”/„prawy” względem rzutów, które znamy."""
        przeciwne = {'przód': 'tył', 'góra': 'dół', 'lewy': 'prawy', 'prawy': 'lewy'}
        for g in self.figury:
            nazwa = self._czysta_nazwa(g).casefold()
            if g is f or nazwa not in przeciwne or not g.kierunek:
                continue
            iloczyn = sum(a * b for a, b in zip(f.kierunek, g.kierunek))
            if iloczyn < -1 + 1e-6:
                return przeciwne[nazwa]
        return None

    def podpis_figury(self, f, pole, rzut):
        k = self.k
        nazwy = {'przód': 'widok z przodu', 'góra': 'widok z góry', 'lewy': 'widok z boku', 'prawy': 'widok z boku',
                 'dół': 'widok z dołu', 'tył': 'widok z tyłu', 'izometria': 'widok ogólny',
                 'widok od przeciwnej strony': 'widok z tyłu'}
        # Etykiety rzutów z arkusza mają przyrostki FreeCAD („Przód001”, „Izometria (2:1)”).
        czysta = self._czysta_nazwa(f)
        if czysta.casefold().startswith('widok od ') and f.kierunek:
            czysta = self._nazwa_wzgledna(f) or czysta
        nazwa = nazwy.get(czysta.casefold(), czysta.lower() if f.rola != 'przekroj' else czysta)
        y = pole.cy + pole.h / 2 + (14 if rzut and self.wymiary_rzutow else 7) * k
        self.pisz(nazwa, pole.cx, y, 4.6 * k, 'figura', 'center',
                  limit=max(pole.w, 34*k) if 'figura' in self.lit.typografia else None)

    # ------------------------------------------------ wymiary
    def wymiary(self, f, mapa):
        """Wymiary gabarytowe rzutu z rzeczywistych granic figury (mm modelu)."""
        x0, x1, y0, y1 = f.granice(); k = self.k
        lg, pd = mapa((x0, y0)), mapa((x1, y1))
        dol, gora, lewa, prawa = lg[1], pd[1], lg[0], pd[0]
        self.wymiar_poziomy(lewa, prawa, dol, dol + 7 * k, x1 - x0)
        self.wymiar_pionowy(dol, gora, lewa, lewa - 7 * k, y1 - y0)

    def grot(self, x, y, kat):
        k = self.k; d = 2.6 * k; s = .75 * k
        a = (x - d * cos(kat) + s * sin(kat), y - d * sin(kat) - s * cos(kat))
        b = (x - d * cos(kat) - s * sin(kat), y - d * sin(kat) + s * cos(kat))
        self.warstwy['wymiary'].append(f'<path d="{_droga((a, (x, y), b), True)}" fill="{self.tusz}" fill-opacity=".85"/>')

    def _ciasny(self, a, b):
        # Groty zachodzą na siebie: jak na arkuszu, przenosimy je na zewnątrz.
        return abs(b - a) < 7 * self.k

    def wymiar_poziomy(self, xa, xb, y_od, y, wartosc):
        k = self.k
        for x in (xa, xb):
            self.linia((x, y_od + 1.2 * k), (x, y + 1.6 * k), .1, 'wymiary')
        if self._ciasny(xa, xb):
            self.linia((xa - 4 * k, y), (xb + 4 * k, y), .12, 'wymiary')
            self.grot(xa, y, 0); self.grot(xb, y, pi)
        else:
            self.linia((xa, y), (xb, y), .12, 'wymiary')
            self.grot(xa, y, pi); self.grot(xb, y, 0)
        self.pisz(liczba(wartosc), (xa + xb) / 2, y - 1.1 * k, 4.2 * k, 'wymiar', 'center')

    def wymiar_pionowy(self, ya, yb, x_od, x, wartosc):
        k = self.k
        for y in (ya, yb):
            self.linia((x_od - 1.2 * k, y), (x - 1.6 * k, y), .1, 'wymiary')
        if self._ciasny(ya, yb):
            self.linia((x, ya + 4 * k), (x, yb - 4 * k), .12, 'wymiary')
            self.grot(x, ya, -pi / 2); self.grot(x, yb, pi / 2)
        else:
            self.linia((x, ya), (x, yb), .12, 'wymiary')
            self.grot(x, ya, pi / 2); self.grot(x, yb, -pi / 2)
        sy = (ya + yb) / 2
        self.pisz(liczba(wartosc), x - 1.1 * k, sy, 4.2 * k, 'wymiar', 'center', obrot=-90)

    # ------------------------------------------------ pasmo danych
    def pasmo_danych(self, strefa):
        x, y, w, h = strefa; k = self.k
        self.linia((x, y - 2 * k), (x + w, y - 2 * k), .18)
        if self.kolor_modelu=='minimal':
            tekst='  ·  '.join(str(v) for v in (self.dane.get('Numer'),self.teksty.get('wynalazca'),self.dane.get('Data')) if not _puste(v))
            if tekst: self.pisz(tekst,x,y+5*k,4*k,limit=w)
            notatka=self.opcje.teksty.get('notatki')
            if not _puste(notatka): self.pisz(notatka,x,y+11*k,3.2*k,limit=w)
            return
        if self.kolor_modelu=='rozstrzelony':
            # Pełny pas przeznaczony na spis części. Numery odnoszą się do kopii brył.
            self.pisz('Części zespołu',x,y+5*k,5*k,'naglowek')
            liczba=max(1,len(self.legenda_liter)); kolumny=min(4,max(2,(liczba+4)//5))
            rzedy=(liczba+kolumny-1)//kolumny; krok=min(5*k,(h-10*k)/max(1,rzedy))
            for i,(a,b) in enumerate(self.legenda_liter):
                kol,r=divmod(i,rzedy)
                self.pisz(a+' — '+self.nazwa_cechy(b),x+kol*w/kolumny,y+10*k+r*krok,min(3.6*k,krok*.74),limit=w/kolumny-2*k)
            return
        # Dane techniczne mają najdłuższe wiersze — szersza karta.
        s1, s2 = (w - 8 * k) * .38, (w - 8 * k) * .29
        s3 = w - 8 * k - s1 - s2
        self.karta_danych((x, y + 2 * k, s1, h - 2 * k))
        self.karta_notatek((x + s1 + 4 * k, y + 2 * k, s2, h - 2 * k))
        self.karta_tabliczki((x + s1 + s2 + 8 * k, y + 2 * k, s3, h - 2 * k))

    def tytul_karty(self, tekst, x, y, w):
        k = self.k
        self.pisz(tekst, x, y + 6 * k, 6.2 * k, 'naglowek',
                  limit=w if 'naglowek' in self.lit.typografia else None)
        self.linia((x, y + 8.4 * k), (x + w * .62, y + 8.4 * k), .14)
        return y + 13 * k

    def lista(self, pozycje, x, y, w, dol, rozmiar):
        """Wypunktowanie pismem odręcznym; to, co się nie mieści, trafia do uwag."""
        k = self.k
        rozmiar_pola = rozmiar
        # Gdy szerszy krój doda wiersz, dopasuj tę kartę przed pominięciem danych.
        # Ograniczony zakres zachowuje czytelność także dla długich zestawień.
        proby = (1., .95, .90, .85, .80) if 'opis' in self.lit.typografia else (1.,)
        for wsp in proby:
            rozmiar = rozmiar_pola * wsp
            krok = rozmiar * 1.22 * self.lit.interlinia()
            bloki = [(poz, self.zawin(poz, w - 5 * k, rozmiar)) for poz in pozycje]
            potrzeba = krok * sum(len(linie) for _, linie in bloki) + .45*k*max(0, len(bloki)-1)
            if y + potrzeba <= dol:
                break
        for poz, linie in bloki:
            if y + krok * len(linie) > dol:
                self.uwagi.append('Część danych nie zmieściła się na plakacie: ' + poz)
                continue
            self.romb(x + 1.2 * k, y - rozmiar * .32, .55 * k)
            for i, l in enumerate(linie):
                self.pisz(l, x + 4 * k, y + i * krok, rozmiar, limit=w - 5 * k)
            y += krok * len(linie) + .45 * k
        return y

    def dane_techniczne(self):
        """Pozycje karty danych w kolejności ważności — brakujące miejsce zjada koniec listy."""
        krotko = (('Powierzchnie walcowe zewnętrzne:', 'Czopy:'), ('Gabaryt', 'Gabaryt'))
        opis = []
        for z in self.dane.get('_opis', ()):
            for dlugie, krotkie in krotko:
                z = z.replace(dlugie, krotkie)
            opis.append(skroc_wyliczenie(z.rstrip('.')))
        def wybierz(poczatek):
            return [z for z in opis if z.startswith(poczatek)]
        zespol = len(set(self.dane.get('_czesci') or ())) > 1 or bool(wybierz('Zespół'))
        ogolne = wybierz('Zespół') + wybierz('Gabaryt')
        material = self.dane.get('Material')
        from rt_dane_tabliczki import brak_danych
        if not brak_danych(material):
            ogolne.append('Materiał: ' + str(material).strip())
            v, g = objetosc_cm3(self.dane.get('_opis', ())), gestosc(str(material))
            if v is not None and g is not None:
                m = v * g
                tekst = f'{liczba(m / 1000, 2)} kg' if m >= 1000 else f'{liczba(m, 0)} g'
                calosc = ' (całość, jeden materiał)' if zespol else ''
                ogolne.append(f'Masa ok. {tekst}{calosc}')
        cechy = [z.rstrip('.') for z in self.technologia]
        # Pojedyncze otwory są już w cechach; podsumowanie powtarzałoby je (z wiertłem pod gwint).
        otwory = wybierz('Otwory') if zespol or not cechy else []
        reszta = [z for z in opis if z not in ogolne and not z.startswith(('Otwory', 'Czopy'))]
        if zespol:
            return ogolne + cechy + otwory + wybierz('Czopy') + reszta
        return cechy + ogolne + otwory + wybierz('Czopy') + reszta

    def karta_danych(self, r):
        x, y, w, h = r
        y = self.tytul_karty('Dane techniczne', x, y, w)
        rozmiar = (3.7 if self.opcje.pion else 3.5) * self.k  # niższe pasmo w układzie poziomym
        self.lista(self.dane_techniczne(), x, y, w, r[1] + h - 2 * self.k, rozmiar)

    def karta_notatek(self, r):
        x, y, w, h = r; k = self.k
        y = self.tytul_karty('Notatki', x, y, w)
        wlasne = str(self.opcje.teksty.get('notatki') or '').strip()
        if wlasne and not _puste(wlasne):
            y = self.lista([wlasne], x, y, w, r[1] + h - 18 * k, 3.7 * k)
        self.legenda(x, y, w, r[1] + h - 15 * k)
        self.podzialka_liniowa(x, r[1] + h - 8 * k, w * .9)

    def nazwa_cechy(self, opis):
        """„część 2” → nazwa obiektu z drzewa modelu, gdy ją znamy."""
        t = re.fullmatch(r'część (\d+)', opis)
        czesci = self.dane.get('_czesci') or ()
        return czesci[int(t.group(1)) - 1] if t and 1 <= int(t.group(1)) <= len(czesci) else opis

    def legenda(self, x, y, w, dol):
        """Litery odnośników w kolumnach; najpierw mniejsze pismo i więcej kolumn, potem pominięcie."""
        k = self.k
        litery = self.legenda_liter
        if self.uzyte_litery:
            # Legenda objaśnia litery widoczne na plakacie, a nie wszystkie cechy modelu.
            litery = tuple((a, b) for a, b in litery if b in self.uzyte_litery)
        wpisy = [f'{a} — {self.nazwa_cechy(b)}' for a, b in litery]
        if not wpisy:
            return
        for rozmiar in (3.6 * k, 3.3 * k, 3.0 * k):
            krok = rozmiar * 1.3 * self.lit.interlinia()
            najdluzszy = max(self.szerokosc(t, rozmiar, 'notatka') for t in wpisy) + 3 * k
            kolumny = max(1, min(4, int(w // najdluzszy)))
            na_kolumne = max(1, int((dol - y) // krok))
            if kolumny * na_kolumne >= len(wpisy):
                break
        # Kolumny równej długości: przy 13 wpisach i 3 kolumnach 5 + 5 + 3, nie 4 + 4 + 4 + 1.
        na_kolumne = min(na_kolumne, -(-len(wpisy) // kolumny))
        for n, wpis in enumerate(wpisy[:kolumny * na_kolumne]):
            c, r = divmod(n, na_kolumne)
            self.pisz(wpis, x + c * w / kolumny, y + r * krok, rozmiar, limit=w / kolumny - 2 * k)
        if len(wpisy) > kolumny * na_kolumne:
            self.uwagi.append('Legenda odnośników nie zmieściła się w całości na plakacie.')

    def podzialka_liniowa(self, x, y, szer):
        """Podziałka liniowa w milimetrach modelu przy podziałce rzutów."""
        s = self.skala_rzutow; k = self.k
        if not s:
            return
        kandydaci = [c for c in (.01,.02,.05,.1,.2,.5,1,2,5,10,20,50,100,200,500,1000,2000,5000) if c*s*5 <= szer*.85]
        if not kandydaci: return
        krok=max(kandydaci)
        for i in range(5):
            a = x + i * krok * s
            self.warstwy['ozdoby'].append(
                f'<rect x="{_f(a)}" y="{_f(y)}" width="{_f(krok * s)}" height="{_f(1.6 * k)}" '
                f'fill="{self.tusz if i % 2 == 0 else "none"}" fill-opacity=".8" stroke="{self.tusz}" stroke-width="{_f(.12 * k)}"/>')
            if i in (0, 2):
                self.pisz(liczba(i * krok, 3), a, y + 5.8 * k, 3.3 * k, 'metadane', 'center')
        self.pisz(liczba(5 * krok, 3) + ' mm', x + 5 * krok * s, y + 5.8 * k, 3.3 * k, 'metadane', 'center')

    def karta_tabliczki(self, r):
        """Róża wiatrów i pieczęć w jednym rzędzie, pod nimi tabliczka."""
        x, y, w, h = r; k = self.k
        rr = min(10 * k, h * .14)
        if self.stylizacja["roza"]: self.roza_wiatrow(x + rr + 2 * k, y + rr + 4 * k, rr * .85)
        if self.stylizacja["pieczec"]: self.pieczec(x + w - rr - 2 * k, y + rr + 3 * k, rr)
        gora = 2 * rr + 8 * k
        self.tabliczka((x, y + gora, w, h - gora - 1 * k))

    def tabliczka(self, r):
        x, y, w, h = r; k = self.k
        wiersze = [('Rysunek', self.dane.get('Nazwa') or ''), ('Rysował', self.teksty.get('wynalazca') or ''),
                   ('Data', self.dane.get('Data') or ''), ('Podziałka', opis_podzialki(self.skala_rzutow) if self.skala_rzutow else '—')]
        wys = min(h / len(wiersze), 8.5 * k)
        rozmiar_e = min(3.6 * k, wys * .55)
        kol = min(w * .55, max(self.szerokosc(e, rozmiar_e, 'metadane') for e, _ in wiersze) + 3 * k)
        for i, (etykieta, wartosc) in enumerate(wiersze):
            yy = y + i * wys
            self.linia((x, yy), (x + w, yy), .12)
            self.pisz(etykieta, x + 1.2 * k, yy + wys * .68, rozmiar_e, 'metadane', limit=kol - 2 * k)
            if not _puste(wartosc):
                self.pisz(str(wartosc), x + kol + 1.5 * k, yy + wys * .72, min(4.2 * k, wys * .62), 'notatka',
                          limit=w - kol - 3 * k, wlasne_pismo=i<2)
        self.linia((x, y + len(wiersze) * wys), (x + w, y + len(wiersze) * wys), .12)
        self.linia((x + kol, y), (x + kol, y + len(wiersze) * wys), .1)

    def roza_wiatrow(self, cx, cy, r):
        """Ośmioramienna róża: ramiona główne półcieniowane jak na mapach portolanowych."""
        k = self.k
        for i in range(8):
            a = i * pi / 4 - pi / 2; dl = r if i % 2 == 0 else r * .55
            p = (cx + dl * cos(a), cy + dl * sin(a))
            for strona, wyp in ((-1, self.tusz), (1, 'none')):
                q = (cx + r * .16 * cos(a + strona * pi / 2), cy + r * .16 * sin(a + strona * pi / 2))
                self.warstwy['ozdoby'].append(
                    f'<path d="{_droga(((cx, cy), q, p), True)}" fill="{wyp}" fill-opacity=".8" '
                    f'stroke="{self.tusz}" stroke-width="{_f(.1 * k)}"/>')
        self.warstwy['ozdoby'].append(
            f'<circle cx="{_f(cx)}" cy="{_f(cy)}" r="{_f(r * .72)}" fill="none" stroke="{self.tusz}" stroke-width="{_f(.1 * k)}"/>')
        self.pisz('N', cx, cy - r - 1.4 * k, 3.6 * k, 'metadane', 'center')

    def pieczec(self, cx, cy, r):
        """Pieczęć z inicjałami nazwy modelu — własny znak, nie logo żadnej firmy."""
        k = self.k
        for rr, w in ((r, .3), (r * .86, .12), (r * .62, .1)):
            self.warstwy['ozdoby'].append(
                f'<circle cx="{_f(cx)}" cy="{_f(cy)}" r="{_f(rr)}" fill="none" stroke="{self.tusz}" '
                f'stroke-width="{_f(w * k)}" stroke-opacity=".8"/>')
        for i in range(24):
            a = i * pi / 12
            self.romb(cx + r * .93 * cos(a), cy + r * .93 * sin(a), .32 * k)
        nazwa = (self.teksty.get('tytul') or self.dane.get('Nazwa') or 'S').split()
        inicjaly = ''.join(s[0] for s in nazwa[:2]).upper() or 'S'
        self.pisz(inicjaly, cx, cy + r * .1, r * .5, 'tytul', 'center',
                  limit=r*1.55 if 'tytul' in self.lit.typografia else None)
        rok = re.search(r'(\d{4})', str(self.dane.get('Data') or ''))
        if rok:
            self.pisz(rok.group(1), cx, cy + r * .48, min(2.6 * k, r * .2), 'metadane', 'center')


def plakat(figury, dane=None, opcje=None, liternictwo=None, postep=None):
    from rt_plansza_epoki import Liternictwo, Opcje, bez_powtorzen
    opcje = opcje or Opcje(format='A3', pion=True)
    if opcje.format not in FORMATY:
        raise ValueError('Plakat: nieznany format ' + str(opcje.format))
    figury, pominiete = bez_powtorzen(figury)
    figury.sort(key=lambda f: f.rola != 'izometria')
    p = Plakat(figury, dane, opcje, liternictwo or Liternictwo(), postep)
    if pominiete:
        p.uwagi.append('Pominięto powtarzające się rzuty: ' + ', '.join(pominiete) + '.')
    return p.rysuj()
