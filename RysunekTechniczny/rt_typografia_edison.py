"""Liternictwo prezentacyjne Edisona, zbudowane lokalnie z atlasów STUDIO.
Rozdzielamy role zgodnie z Warsztatem 0.8; nie odtwarzamy podpisu wynalazcy.
"""
from pathlib import Path
from dataclasses import replace
from xml.etree import ElementTree as ET
from rt_edison1880 import Edison
from rt_pioro_epoki import PioroEpoki

ROLE = {
    'naglowek': ('druk', 6., 3.8), 'metadane': ('metadane', 4.2, 3.2),
    'figura': ('figura', 5.2, 4.5), 'odnosnik': ('figura', 3.8, 3.2),
    'notatka': ('druk', 4.2, 3.2), 'podpis': ('podpis', 5., 3.8),
    'etykieta': ('metadane', 3.8, 3.2), 'dane': ('druk', 3.8, 3.2),
}

class TypografiaEdisona:
    def __init__(self, katalog=None):
        k=Path(katalog) if katalog is not None else Path(__file__).with_name('fonty_historyczne')
        self.edison=Edison(k/'edison1880.json')
        self.pioro=PioroEpoki(k/'pioro_epoki.json')

    def renderuj(self, styl, rola, tekst, x_mm, y_mm, *, kolor='#000000', wyrownanie='left',
                 limit_mm=None, rozmiar_mm=None, minimum_mm=None):
        if styl!='edison' or rola not in ROLE: raise ValueError('Nieznana rola liternictwa Edisona.')
        kroj,dom,mini=ROLE[rola]
        roz=dom if rozmiar_mm is None else rozmiar_mm
        minimum=mini if minimum_mm is None else minimum_mm
        if rola=='naglowek':
            # Zwarta odmiana istniejącego szeryfowego atlasu. Zachowujemy
            # wysokość i tekst, zmieniamy wyłącznie proporcje w osi X.
            q=.88
            wynik=self.pioro.renderuj('tesla_druk_proba',tekst,x_mm,y_mm,kolor=kolor,
                rola=rola,wyrownanie=wyrownanie,limit_mm=None if limit_mm is None else limit_mm/q,
                rozmiar_mm=roz,minimum_mm=minimum)
            g=ET.fromstring(wynik.svg)
            g.set('data-studio-odmiana','edison-druk-zwarty')
            g.set('transform',f'translate({x_mm*(1-q):.8f} 0) scale({q} 1) '+g.get('transform',''))
            x,y,w,h=wynik.obwiednia_mm
            return replace(wynik,svg=ET.tostring(g,encoding='unicode'),
                obwiednia_mm=(x_mm+(x-x_mm)*q,y,w*q,h),szerokosc_mm=wynik.szerokosc_mm*q)
        if kroj in ('figura','metadane'):
            return self.edison.renderuj(tekst,x_mm,y_mm,rozmiar_mm=roz,minimum_mm=minimum,
                limit_mm=limit_mm if limit_mm is not None else 1e6,kolor=kolor,wyrownanie=wyrownanie,rola=kroj)
        return self.pioro.renderuj('tesla_druk_proba' if kroj=='druk' else 'tesla_podpis',
            tekst,x_mm,y_mm,kolor=kolor,rola=rola,wyrownanie=wyrownanie,limit_mm=limit_mm,
            rozmiar_mm=roz,minimum_mm=minimum)

    def podpis_figury_patentowej(self,numer,nazwa,x_mm,y_mm,limit_mm,kolor):
        # Najpierw zmierz liczbę figury, następnie pozostałe miejsce na opis.
        t=f'Fig. {numer}.'; odstep=1.6
        a=self.renderuj('edison','figura',t,0,y_mm,kolor=kolor,limit_mm=limit_mm)
        pozostalo=limit_mm-a.szerokosc_mm-odstep
        if pozostalo<=0: raise ValueError('Napis nie mieści się przy minimum.')
        b=self.renderuj('edison','dane',nazwa,0,y_mm,kolor=kolor,limit_mm=pozostalo)
        lewy=x_mm-(a.szerokosc_mm+odstep+b.szerokosc_mm)/2
        a=self.renderuj('edison','figura',t,lewy,y_mm,kolor=kolor,limit_mm=limit_mm)
        b=self.renderuj('edison','dane',nazwa,lewy+a.szerokosc_mm+odstep,y_mm,kolor=kolor,limit_mm=pozostalo)
        return a.svg+b.svg
