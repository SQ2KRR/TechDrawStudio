"""Jednośladowe liternictwo prezentacyjne plotera — mm arkusza.
Atlas generowany z własnych osi, bez fontów systemowych i bez Qt w rendererze.
Nie jest reprodukcją konkretnego zestawu znaków HP-GL ani normy.
"""
from dataclasses import dataclass
from pathlib import Path
import json, math, unicodedata
from xml.etree import ElementTree as ET

WERSJA = 1
MAX_ZNAKOW = 2048
# Rozróżnienie znaków o podobnym kształcie; płaskie zakończenia i mechaniczny rytm.
OSIE = {
    'I': (3.4, 'M0 10 H3.4 M1.7 10 V0 M0 0 H3.4'),
    'l': (2.1, 'M0 10 V1 Q0 0 2.1 0'),
    '1': (5.4, 'M0 7.4 L2.7 10 V0 M0 0 H5.4'),
    '0': (6.5, 'M1.5 0 L0 1.5 V8.5 L1.5 10 H5 L6.5 8.5 V1.5 L5 0 Z'),
    'O': (7.5, 'M3.75 10 C-1.25 10 -1.25 0 3.75 0 C8.75 0 8.75 10 3.75 10 Z'),
    '4': (6.7, 'M5.2 0 V10 L0 3.3 H6.7'),
    '7': (6.5, 'M0 10 H6.5 L1.1 0 M1.4 5 H5.1'),
    '8': (6.4, 'M3.2 5.2 L0 6.6 V8.7 L1.4 10 H5 L6.4 8.7 V6.6 L3.2 5.2 L0 3.8 V1.4 L1.4 0 H5 L6.4 1.4 V3.8 Z'),
}

@dataclass(frozen=True)
class Wynik:
    svg: str
    rozmiar_mm: float
    szerokosc_mm: float
    obwiednia_mm: tuple
    symbole_zastepcze: tuple = ()


def buduj_atlas(plik):
    """Wyłącznie na etapie budowy; fontTools mierzy dokładne krzywe Béziera."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path
    from kreslarskie_1931_zrodlo import GLIFY, POLSKIE, geometria
    from buduj_pioro_epoki import DODATKOWE
    wszystkie = {**GLIFY, **DODATKOWE, **OSIE}
    znaki = {}
    for z in sorted(set(wszystkie) | set(POLSKIE+'²³')):
        if z in wszystkie:
            w, d = wszystkie[z]; czesci = [(d, 1, 0, 0)] if d else []
        elif z in ('²', '³'):
            w,d = wszystkie['2' if z=='²' else '3']; w *= .58; czesci = [(d,.58,0,4.4)]
        else:
            w,czesci = geometria(z)
        if z=='ł':
            w=2.1; czesci=[(OSIE['l'][1]+' M-1 4.3 L2 7',1,0,0)]
        p=BoundsPen(None)
        for d,s,x,y in czesci:
            parse_path(d,TransformPen(p,(s,0,0,s,x,y)))
        b=p.bounds or (0,0,0,0)
        znaki[z]={'czesci':czesci,'bbox':b,'advance': max(3.3,w) if not czesci else max(0.8,b[2]-b[0])+2.0}
    dane={'wersja':WERSJA,'znaki':znaki}
    Path(plik).write_text(json.dumps(dane,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n',encoding='utf-8')
    return len(znaki)


class Ploter:
    def __init__(self,plik=None):
        p=Path(plik) if plik else Path(__file__).with_name('fonty_historyczne')/'ploter1989.json'
        d=json.loads(p.read_text(encoding='utf-8'))
        if d['wersja']!=WERSJA: raise ValueError('Niezgodna wersja atlasu plotera.')
        self.znaki=d['znaki']

    def renderuj(self,tekst,x_mm,y_mm,*,rozmiar_mm=5.,minimum_mm=3.,limit_mm=None,
                 wyrownanie='left',kolor='#151515',grubosc_mm=.18,rola='notatka'):
        """Rozmiar oznacza em (wersaliki 0,7 em). Grubość jest niezależna od wysokości.
        Gdy napis nie mieści się przy minimum, zwracamy jawny błąd.
        """
        tekst=unicodedata.normalize('NFC',tekst)
        if len(tekst)>MAX_ZNAKOW or any(unicodedata.category(z).startswith('C') for z in tekst):
            raise ValueError('Oczekiwano jednego krótkiego wiersza.')
        if not all(math.isfinite(v) for v in (x_mm,y_mm,rozmiar_mm,minimum_mm,grubosc_mm)) or not 0<minimum_mm<=rozmiar_mm<=100 or not 0<grubosc_mm<=2:
            raise ValueError('Nieprawidłowe rozmiary pisma.')
        if limit_mm is not None and (not math.isfinite(limit_mm) or limit_mm<=0): raise ValueError('Nieprawidłowy limit szerokości.')
        if wyrownanie not in ('left','center','right'): raise ValueError('Nieprawidłowe wyrównanie.')
        brak=set(tekst)-set(self.znaki)
        if brak: raise ValueError('Nieobsługiwane znaki: '+''.join(sorted(brak)))
        x=0.; gora=dol=0.; elementy=[]
        for z in tekst:
            g=self.znaki[z]; b=g['bbox']
            if g['czesci']:
                przes=x+1.-b[0]
                gora=min(gora,-b[3]); dol=max(dol,-b[1]); elementy.append((z,przes,g['czesci']))
            x+=g['advance']
        # Dodajemy zapas na fizyczną szerokość śladu. Spacja zachowuje szerokość.
        szer_os=x*.07; zapas=grubosc_mm if elementy else 0.
        roz=rozmiar_mm
        if limit_mm is not None and szer_os:
            roz=min(roz,(limit_mm-zapas)/szer_os)
            if roz<minimum_mm-1e-8: raise ValueError('Napis nie mieści się przy minimalnej wysokości.')
            roz=max(roz,minimum_mm)
        skala=roz*.07; szer=szer_os*roz+zapas
        lewy=x_mm-{'left':0,'center':szer/2,'right':szer}[wyrownanie]
        start=lewy+zapas/2
        g=ET.Element('g',{'aria-label':tekst,'fill':'none','stroke':kolor,'stroke-linecap':'round','stroke-linejoin':'round','data-studio-ploter':'1989','data-studio-rola':rola})
        ET.SubElement(g,'title').text=tekst
        for z,p,czesci in elementy:
            for d,s,dx,dy in czesci:
                sk=s*skala
                ET.SubElement(g,'path',{'d':d,'transform':f'translate({start+(p+dx)*skala:.9f} {y_mm-dy*skala:.9f}) scale({sk:.9f} {-sk:.9f})','stroke-width':f'{grubosc_mm/sk:.9f}','data-studio-znak':z})
        return Wynik(ET.tostring(g,encoding='unicode'),roz,szer,(lewy,y_mm+gora*skala-zapas/2,szer,(dol-gora)*skala+zapas))

if __name__=='__main__':
    import sys
    print('Znaki:',buduj_atlas(sys.argv[1]))
