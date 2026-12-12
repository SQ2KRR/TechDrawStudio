"""Oddzielna kopia SVG do prezentacji. Nigdy nie zmienia dokumentu CAD ani pomiarów.
Nie zamienia linii w odręczne krzywe: współrzędne, tekst i grubości pozostają.
"""
from math import isfinite
from hashlib import sha256
import re
import xml.etree.ElementTree as ET
from rt_wyglad import tlo, papier_svg

NS='http://www.w3.org/2000/svg'
TAG='{'+NS+'}'
LIMIT=20_000_000
DOZWOLONE={'svg','g','defs','path','rect','circle','ellipse','line','polyline','polygon','text','tspan','title','desc','clipPath','mask','linearGradient','radialGradient','stop','use','symbol','pattern','image'}


def rgb(tekst):
    tekst=tekst.strip().lower()
    if tekst=='black': return (0,0,0)
    if tekst=='white': return (255,255,255)
    if re.fullmatch(r'#[0-9a-f]{3}',tekst): tekst='#'+''.join(c*2 for c in tekst[1:])
    if re.fullmatch(r'#[0-9a-f]{6}',tekst): return tuple(int(tekst[i:i+2],16) for i in (1,3,5))
    m=re.fullmatch(r'rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)',tekst)
    if m and all(0<=int(x)<=255 for x in m.groups()): return tuple(map(int,m.groups()))
    return None


def kolor_kreski(tekst,w):
    c=rgb(tekst)
    if c is None or max(c)-min(c)>3 or max(c)>120: return tekst
    # Ciemne neutralne linie przybierają odcień atramentu; kolorowe informacje
    # pozostają rozróżnialne, a jasne wypełnienia i maski nie są modyfikowane.
    baz=rgb(w.atrament); udzial=max(c)/255
    return '#'+''.join(f'{round(x+(255-x)*udzial):02x}' for x in baz)


def charakter_kreski(e,w,neutralna,przezroczystosc):
    """Autorska oprawa pióra, bez przesuwania konturów i zmiany grubości.
    Odcienie tylko dla neutralnych linii, nie dla znaczeń kodowanych kolorem.
    """
    if not neutralna or not w.charakter: return
    nazwa=e.tag[len(TAG):]
    if nazwa not in ('path','line','polyline','polygon','circle','ellipse','rect','g'): return
    if w.styl=='leonardo':
        e.set('stroke-linecap','round'); e.set('stroke-linejoin','round')
        # Naturalna różnica nasycenia między kreskami, bez zmiany współrzędnych.
        if nazwa!='g' and not przezroczystosc and not e.get('style'):
            dane='|'.join(e.get(k,'') for k in ('d','points','x','y','x1','y1','x2','y2','cx','cy','r','rx','ry','width','height'))
            los=sha256(dane.encode('utf-8')).digest()[0]/255
            e.set('stroke-opacity',f'{1-.18*w.charakter/100*los:.4f}')
    elif w.styl=='tesla':
        e.set('stroke-linecap','square'); e.set('stroke-linejoin','miter')
    elif w.styl in ('lwow','1955','1980'):
        e.set('stroke-linecap','butt'); e.set('stroke-linejoin','miter')


def stylizuj(tekst,w):
    if not isinstance(tekst,str) or len(tekst)>LIMIT or re.search(r'<!ENTITY|<!DOCTYPE[^>]*\[',tekst,re.I): raise ValueError('Niedozwolony lub za duży SVG.')
    korzen=ET.fromstring(tekst)
    if korzen.tag!=TAG+'svg': raise ValueError('Wymagany dokument SVG.')
    vb=korzen.get('viewBox','').replace(',',' ').split()
    if len(vb)!=4: raise ValueError('Brak jednoznacznego obszaru SVG.')
    x,y,a,b=map(float,vb)
    if not all(isfinite(q) for q in (x,y,a,b)) or min(a,b)<=0: raise ValueError('Nieprawidłowy obszar SVG.')
    # Weryfikacja całego dokumentu przed zmianą. Zasoby jedynie wewnętrzne
    # lub osadzone PNG/JPEG. Nie interpretujemy skryptów i zewnętrznych stylów.
    for e in korzen.iter():
        if e.tag not in {TAG+n for n in DOZWOLONE}: raise ValueError('Nieobsługiwany element SVG: '+e.tag)
        for k,v in e.attrib.items():
            lokal=k.rsplit('}',1)[-1]
            if lokal.lower().startswith('on') or (lokal=='href' and not (v.startswith('#') or re.fullmatch(r'data:image/(?:png|jpeg);base64,[A-Za-z0-9+/=\s]+',v))): raise ValueError('Zewnętrzny lub aktywny zasób SVG.')
            if re.search(r'url\((?!\s*[\"\']?#)',v,re.I) or '@import' in v.lower(): raise ValueError('Zewnętrzny zasób SVG.')
    def zmien(e,chroniony=False,neutralna=False,przezroczystosc=False):
        nazwa=e.tag[len(TAG):]; chroniony=chroniony or nazwa in ('defs','clipPath','mask','pattern','linearGradient','radialGradient')
        # Wyłącznie jawne neutralne pociągnięcia lub odziedziczony kolor.
        # Przy deklaracji CSS nie wnioskujemy o kolorze ani przezroczystości.
        if 'stroke' in e.attrib:
            c=rgb(e.get('stroke'))
            neutralna=c is not None and max(c)-min(c)<=3 and max(c)<=120
        if 'style' in e.attrib: neutralna=False
        przezroczystosc=przezroczystosc or any(k in e.attrib for k in ('opacity','stroke-opacity')) or 'style' in e.attrib
        if not chroniony:
            for k in ('stroke','fill'):
                if k in e.attrib: e.set(k,kolor_kreski(e.get(k),w))
            if 'style' in e.attrib:
                # Zmieniamy wyłącznie jawne stroke/fill, bez dotykania transformacji.
                e.set('style',re.sub(r'(^|;)(\s*(?:stroke|fill)\s*:\s*)([^;]+)',lambda m:m[1]+m[2]+kolor_kreski(m[3],w),e.get('style')))
            charakter_kreski(e,w,neutralna,przezroczystosc)
        for d in e: zmien(d,chroniony,neutralna,przezroczystosc)
    zmien(korzen)
    # Papier pod oryginalnym rysunkiem. Jeżeli eksporter zapisał pełne białe
    # tło, zmieniamy tylko prostokąt o dokładnie zgodnych granicach bez transformacji.
    papier=tlo(w); indeks=0
    for i,e in enumerate(korzen):
        if e.tag!=TAG+'rect' or 'transform' in e.attrib or rgb(e.get('fill',''))!=(255,255,255): continue
        try: q=tuple(float(e.get(k,'0')) for k in ('x','y','width','height'))
        except ValueError: continue
        if q==(x,y,a,b): e.set('fill',papier); indeks=i+1; break
    else:
        korzen.insert(0,ET.Element(TAG+'rect',dict(x=str(x),y=str(y),width=str(a),height=str(b),fill=papier,stroke='none'))); indeks=1
    if w.faktura:
        faktura=ET.fromstring(f'<g xmlns="{NS}" id="rt_faktura_papieru" transform="translate({x} {y})">'+papier_svg(w,a,b)+'</g>')
        # Tło już istnieje; dodajemy wyłącznie warstwę faktury.
        faktura.remove(faktura[0]); korzen.insert(indeks,faktura)
    # Metadane, nie dodatkowy napis na arkuszu. Kopia nie jest wydaniem wykonawczym.
    korzen.insert(0,ET.Element(TAG+'desc')); korzen[0].text='Kopia prezentacyjna Rysunek Techniczny — nie zastępuje dokumentacji wykonawczej.'
    ET.register_namespace('',NS)
    return ET.tostring(korzen,encoding='unicode',xml_declaration=True)
