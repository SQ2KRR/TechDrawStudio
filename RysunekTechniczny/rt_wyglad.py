"""Ustawienia wyglądu arkusza, niezależne od FreeCAD i od geometrii modelu."""
from dataclasses import dataclass, asdict
import hashlib
import json
import math
from pathlib import Path
import re
from random import Random
from xml.sax.saxutils import escape, quoteattr
from rt_style import PROFILE, PROFILE_WYBORU, kolor_papieru
from rt_szablony import svg, nazwa_szablonu
from rt_uklad import FORMATY

@dataclass(frozen=True)
class Wyglad:
    styl: str
    postarzenie: int
    atrament: str
    pismo: str
    wysokosc: float = 3.5
    kontur: float = .5
    ukryte: float = .25
    wymiar: float = .25
    papier: str = 'epoka'
    faktura: int = 0
    charakter: int = 0
    ramka: str = "auto"
    metoda: str = 'E'
    siatka: str = 'brak'
    siatka_druk: bool = False
    barwy_siatki: str = ""
    kontrola_pn: bool = False
    jezyk_tabliczki: str = 'pl'

    def __post_init__(self):
        if self.jezyk_tabliczki not in ('pl','en') or (self.jezyk_tabliczki=='en' and (self.kontrola_pn or self.styl not in ('iso','warsztat'))):
            raise ValueError('Niedozwolony język tabliczki dla tego profilu.')
        if type(self.kontrola_pn) is not bool:
            raise ValueError('Nieprawidłowa wersja profilu PN-EN.')
        if self.kontrola_pn:
            from rt_pn import zgodny_wyglad
            if not zgodny_wyglad(self):
                raise ValueError('Profil PN-EN ma stałe parametry. Dla siatki utwórz osobny rysunek roboczy.')
        from rt_ramki import RAMKI
        from rt_rzutowanie import METODY
        from rt_podklad import SIATKI
        if not isinstance(self.barwy_siatki,str) or len(self.barwy_siatki)>1024:
            raise ValueError('Nieprawidłowy zapis barw siatki.')
        if self.metoda not in METODY or self.siatka not in SIATKI or type(self.siatka_druk) is not bool: raise ValueError('Nieznane ustawienie rzutowania lub siatki.')
        if self.ramka not in RAMKI: raise ValueError("Nieznana ramka.")
        if self.styl not in PROFILE_WYBORU or self.papier not in ('epoka','bialy','krem','kalka','niebieski'):
            raise ValueError('Nieznany profil wyglądu lub papieru.')
        if not isinstance(self.postarzenie,int) or not 0 <= self.postarzenie <= 100:
            raise ValueError('Postarzenie: 0–100%.')
        if not isinstance(self.faktura,int) or not 0<=self.faktura<=100:
            raise ValueError('Faktura papieru: 0–100%.')
        if not isinstance(self.charakter,int) or not 0<=self.charakter<=100:
            raise ValueError('Charakter epoki: 0–100%.')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', self.atrament):
            raise ValueError('Nieprawidłowy kolor atramentu.')
        if not isinstance(self.pismo,str) or not self.pismo.strip() or len(self.pismo)>120 or any(ord(c)<32 for c in self.pismo):
            raise ValueError('Nieprawidłowa nazwa pisma.')
        for v,a,b in ((self.wysokosc,1.8,7),(self.kontur,.1,1.4),(self.ukryte,.1,1.4),(self.wymiar,.1,1.4)):
            if not math.isfinite(v) or not a<=v<=b: raise ValueError('Parametr pisma lub grubości linii poza zakresem.')

    def zapis(self):
        return json.dumps(asdict(self),ensure_ascii=False,sort_keys=True,separators=(',',':'))

    @classmethod
    def odczytaj(cls, tekst):
        if len(tekst)>4096: raise ValueError('Zbyt długie ustawienia wyglądu.')
        return cls(**json.loads(tekst))


def domyslny(styl):
    p=PROFILE_WYBORU[styl]
    # Ustawienia estetyczne; Lwów zachowuje stosunek a:b:d = 4:2:1
    # z PN/o-505 (Rogiński, 1931, s. 17), nie pełną zgodność z normą.
    parametry={
        # Faktura plansz epok: domyślnie papier archiwalny jak na wzorcach; 0% do druku.
        'leonardo':(3.2,.35,.18,.18,75),'plakat':(3.2,.35,.18,.18,70),'edison':(3.2,.39,.14,.16,35),'tesla':(3.2,.35,.18,.18,55),
        'lwow':(3.5,.4,.2,.1,4),'lwow1931':(3.5,.4,.2,.1,0),'1955':(3.5,.5,.25,.25,3),
        'gost':(3.5,.5,.25,.25,0),'1980':(3.5,.5,.25,.25,0),'1989':(3.5,.35,.18,.18,0),'iso':(3.5,.5,.25,.25,0),'warsztat':(4.2,.7,.35,.35,0)}
    h,k,u,d,f=parametry[styl]
    return Wyglad(styl,100 if styl in ('leonardo','plakat','lwow','1955') else 0,'#000000' if styl=='tesla' else p.atrament,p.pismo,h,k,u,d,'epoka',f,100 if styl in ('leonardo','tesla','lwow','1955','1980') else 0)


def tlo(w):
    if w.papier=='epoka': return kolor_papieru(w.styl,w.postarzenie)
    kolor={'bialy':'#ffffff','krem':'#f1e4c9','kalka':'#e9ebdf','niebieski':'#dae5ed'}[w.papier]
    return '#' + ''.join(f'{round(255+(int(kolor[i:i+2],16)-255)*w.postarzenie/100):02x}' for i in (1,3,5))


def kontrast(w):
    """Najniższy orientacyjny kontrast atramentu do papieru i faktury.
    Wskaźnik czytelności podglądu, nie kryterium zgodności z normą rysunku.
    """
    def luminancja(rgb):
        def liniowy(x):
            x=x/255
            return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
        return sum(a*liniowy(b) for a,b in zip((.2126,.7152,.0722),rgb))
    def rgb(s): return tuple(int(s[i:i+2],16) for i in (1,3,5))
    a=luminancja(rgb(w.atrament)); jasne=rgb(tlo(w))
    b=luminancja(jasne); c=luminancja(tuple(round(x*(1-.11*w.faktura/100)) for x in jasne))
    if c<=a<=b: return 1.0
    return min((max(a,x)+.05)/(min(a,x)+.05) for x in (b,c))


def kolor_rgb(w):
    return tuple(int(w.atrament[i:i+2],16)/255 for i in (1,3,5))


def papier_svg(w,a,b):
    """Deterministyczna, delikatna faktura pod geometrią. Wyłącznie proste figury SVG."""
    kolor=tlo(w); wynik=[f'<rect x="0" y="0" width="{a}" height="{b}" fill="{kolor}" stroke="none"/>']
    if not w.faktura: return ''.join(wynik)
    rgb=tuple(int(kolor[i:i+2],16) for i in (1,3,5)); sila=w.faktura/100
    def cien(m): return '#' + ''.join(f'{max(0,round(c*(1-m*sila))):02x}' for c in rgb)
    # Wąskie obszary brzegowe są delikatniejsze od linii wymiarowych.
    for i in range(3):
        grubosc=min(a,b)*(.012-i*.003)
        wynik.append(f'<rect x="{grubosc/2:.3f}" y="{grubosc/2:.3f}" width="{a-grubosc:.3f}" height="{b-grubosc:.3f}" fill="none" stroke="{cien(.025+.025*i)}" stroke-width="{grubosc:.3f}"/>')
    los=Random(1500); liczba=round(300*sila); m=min(a,b)
    for _ in range(liczba):
        x,y=los.uniform(0,a),los.uniform(0,b); r=los.uniform(.0005,.0018)*m
        wynik.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r:.3f}" fill="{cien(los.uniform(.025,.11))}" stroke="none"/>')
    # Papier czerpany: delikatne włókna, nie linie rysunku. Zawsze pod ramką.
    # Górne ograniczenie zaciemnienia odpowiada modelowi kontrastu.
    if w.styl=='leonardo':
        for _ in range(round(160*sila)):
            x,y=los.uniform(0,a),los.uniform(0,b)
            dx,dy=los.uniform(.002,.008)*m,los.uniform(-.001,.001)*m
            wynik.append(f'<path d="M{x:.3f} {y:.3f}L{min(a,x+dx):.3f} {max(0,min(b,y+dy)):.3f}" stroke="{cien(.045)}" stroke-width="{m*.0004:.3f}" fill="none"/>')
    return ''.join(wynik)


def szablon_wlasny(format_arkusza,pion,tabliczka,w,*,podglad=False):
    """Prosty SVG (bez filtrów); tło i typografia nie zmieniają obszaru roboczego."""
    if w.styl not in PROFILE: raise ValueError('Profil jest przeznaczony wyłącznie do prezentacji.')
    tekst=svg(format_arkusza,w.styl,pion,tabliczka=tabliczka,ramka=w.ramka,metoda=w.metoda,kontrola_pn=w.kontrola_pn,jezyk_tabliczki=w.jezyk_tabliczki)
    a,b=FORMATY[format_arkusza]; a,b=(b,a) if pion else (a,b)
    pierwszy,pozostale=tekst.split('\n',1)
    # Pierwszy prostokąt jest ramką. Pozostawiamy go przejrzystym, pod nim pełny papier.
    pozostale=re.sub(r'fill="[^"]*"', 'fill="none"',pozostale,count=1)
    pozostale=re.sub(r'stroke="(?:black|#[0-9a-fA-F]{6})"',f'stroke="{w.atrament}"',pozostale)
    pozostale=re.sub(r'font-family="[^"]*"',lambda _: 'font-family='+quoteattr(w.pismo),pozostale)
    pozostale=re.sub(r'<text(?: fill="[^"]*")? ',f'<text fill="{w.atrament}" ',pozostale)
    if w.styl in ('gost','lwow1931') and w.pismo=='STUDIO Kreslarskie 1931':
        # Ten krój ma pochylenie w samych glifach. Nie pochylamy go drugi raz.
        pozostale=pozostale.replace('font-style="italic"','font-style="normal"')
    # Wysokości napisów tabliczki pozostają bez zmian, żeby nie przepełnić komórek.
    from rt_epoki import oprawa
    from rt_uklad import STYLE
    from rt_podklad import svg_siatki
    from rt_uklad import rozmiar_tabliczki
    from rt_podklad import ustawienia_papieru
    u=ustawienia_papieru(w.barwy_siatki) if w.barwy_siatki else None
    siatka=svg_siatki(a,b,w.siatka,STYLE[w.styl],rozmiar_tabliczki(w.styl),u) if (podglad or w.siatka_druk) else ''
    papier=papier_svg(w,a,b)
    if u and u['czysty'] and w.siatka!='brak' and (podglad or w.siatka_druk):
        papier=f'<rect width="{a}" height="{b}" fill="{u["kartka"]}"/>' 
    return pierwszy+'\n'+papier+'\n'+siatka+'\n'+oprawa(a,b,STYLE[w.styl],w.styl,w.atrament,w.charakter)+'\n'+pozostale


def plik_szablonu(katalog,format_arkusza,pion,tabliczka,w):
    """Pliki niezmienne, adresowane treścią; ten sam basename dla zgodności z 0.4.1."""
    tekst=szablon_wlasny(format_arkusza,pion,tabliczka,w)
    ident=hashlib.sha256(tekst.encode('utf-8')).hexdigest()
    katalog=Path(katalog)/ident; katalog.mkdir(parents=True,exist_ok=True)
    plik=katalog/nazwa_szablonu(format_arkusza,w.styl,pion,tabliczka)
    if not plik.exists() or plik.read_text(encoding='utf-8')!=tekst:
        plik.write_text(tekst,encoding='utf-8')
    return str(plik)


def miniatura_stylu(w):
    """Rysunek demonstracyjny z tymi samymi parametrami wyglądu; nie jest rzutem CAD."""
    if w.styl == 'plakat':
        from base64 import b64encode
        dane=b64encode((Path(__file__).with_name('zasoby_epoki')/'miniatury'/'plakat.png').read_bytes()).decode('ascii')
        return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="150" height="190"><image width="150" height="190" preserveAspectRatio="xMidYMid meet" xlink:href="data:image/png;base64,{dane}"/></svg>'
    if w.styl in ('edison','1989'):
        from rt_plansza_historyczna import miniatura
        return miniatura(w.styl)
    if w.styl in ('iso','warsztat'):
        t=szablon_wlasny('A4',False,'standard',w)
        return t.replace('</svg>',f'<g fill="none" stroke="{w.atrament}" stroke-width="{w.kontur:g}"><circle cx="100" cy="65" r="27"/><circle cx="100" cy="65" r="12"/><path d="M73 115H127V143H73Z M88 115V143 M112 115V143"/></g><g stroke="{w.atrament}" fill="none" stroke-width="{w.wymiar:g}"><path d="M100 31V99 M65 65H135" stroke-dasharray="5 1 1 1"/><path d="M73 109V100 M127 109V100 M73 104H127"/></g><text x="100" y="102" font-family="sans-serif" font-size="{w.wysokosc:g}" text-anchor="middle">54</text></svg>')
    if w.styl in ('gost','lwow1931'):
        # Miniatura korzysta z prawdziwej ramki i tabliczki, nie z filtra ISO.
        t=szablon_wlasny('A4',True,'standard',w)
        # W miniaturze kreski mają te same grubości co w wybranym profilu.
        font=quoteattr(w.pismo); kursywa='normal' if w.pismo=='STUDIO Kreslarskie 1931' else 'italic'
        return t.replace('</svg>', f'<g fill="none" stroke="{w.atrament}" stroke-width="{w.kontur:g}"><circle cx="112" cy="75" r="32"/><circle cx="112" cy="75" r="13"/><path d="M80 139H144V170H80Z M93 139V170 M131 139V170"/></g><g stroke="{w.atrament}" fill="none" stroke-width="{w.wymiar:g}"><path d="M112 35V115 M72 75H152" stroke-dasharray="5 1 1 1"/><path d="M80 133V123 M144 133V123 M80 126H144"/></g><text x="112" y="124" font-family={font} font-style="{kursywa}" font-size="{w.wysokosc:g}" text-anchor="middle">64</text></svg>')
    kolor=w.atrament; font=quoteattr(w.pismo); t=w.kontur; d=w.wymiar
    kursywa='italic' if PROFILE[w.styl].kursywa else 'normal'
    # W tabliczce stała typografia jak w szablonie, niezależna od suwaka wymiarów.
    epoka={'leonardo':'Leonardo','tesla':'Tesla','lwow':'Lwów 1935','1955':'Polska 1955','1980':'PN 1980','iso':'ISO','warsztat':'Warsztatowy'}[w.styl]
    from rt_epoki import oprawa
    ozdoby=oprawa(100,126,(4,4,4,4),w.styl,w.atrament,w.charakter)
    # Geometria wzorcowa ma stałe wymiary, tylko sposób rysowania się zmienia.
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="150" height="190" viewBox="0 0 100 126">
{papier_svg(w,100,126)}{ozdoby}<rect x="4" y="4" width="92" height="118" fill="none" stroke="{kolor}" stroke-width=".35"/>
<g stroke="{kolor}" fill="none" stroke-width="{t}"><path d="M22 30H78V45H65V56H35V45H22Z"/><circle cx="50" cy="82" r="17"/><circle cx="50" cy="82" r="6"/></g>
<g stroke="{kolor}" fill="none" stroke-width="{d}"><path d="M22 20V28M78 20V28M22 23H78M22 23l3 -1v2zM78 23l-3 -1v2zM12 30H20M12 56H33M15 30V56M15 30l-1 3h2zM15 56l-1 -3h2zM54 78L68 62H86"/><path d="M50 61V103M29 82H71" stroke-dasharray="3 1 .5 1"/><path d="M24 33l9 9M30 33l9 9M36 33l9 9M42 33l9 9" stroke-width="{w.ukryte}"/><rect x="43" y="108" width="53" height="14"/><path d="M43 115H96M78 108V122"/></g>
<g fill="{kolor}" font-family={font} font-size="{w.wysokosc}" font-style="{kursywa}"><text id="wymiar1" x="50" y="20" text-anchor="middle">56</text><text id="wymiar2" x="12" y="43" text-anchor="middle" transform="rotate(-90 12 43)">26</text><text id="wymiar3" x="70" y="59">Ø12</text></g>
<g fill="{kolor}" font-family={font} font-size="3.2" font-style="{kursywa}"><text id="tab_nazwa" x="45" y="113">Detal 01</text><text id="tab_skala" x="80" y="113">1:1</text><text id="tab_styl" x="45" y="120" font-size="2.7">{escape(epoka)}</text></g></svg>'''
