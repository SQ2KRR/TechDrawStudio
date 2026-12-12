"""Odbitka całego rysunku: obraz z rzeczywistego eksportu TechDraw.
Nie zmienia treści dokumentu, nie jest dokumentacją wykonawczą.
"""
from dataclasses import dataclass
from math import cos, sin, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import xml.etree.ElementTree as ET


@dataclass(frozen=True)
class Odbitka:
    nazwa: str
    tusz: tuple
    papier: tuple
    gamma: float
    nalot: float
    negatyw: bool = False


PROFILY = {
    'lwow': Odbitka('Tusz na kalce — inspiracja międzywojenna', (42, 34, 24), (239, 227, 197), .91, .08),
    '1955': Odbitka('Cyjanotypia — jasna kreska na granacie', (244, 241, 215), (22, 57, 91), .84, .12, True),
    '1980': Odbitka('Diazotypia — granatowofioletowa kreska', (52, 48, 96), (246, 245, 231), 1.10, .055),
}
# Kopie kolorystyczne współczesnego arkusza; nie zmieniają źródłowego FCStd.
PROFILY_KOLORU = {
    'kolor_bialy': Odbitka('Biały papier', (0,0,0), (255,255,255), 1., 0.),
    'kolor_cyjan': Odbitka('Cyjanotypia — jasne linie na granacie', (245,250,255), (22,66,106), 1., 0., True),
    'kolor_negatyw': Odbitka('Ciemny negatyw', (246,246,246), (25,29,33), 1., 0., True),
    'kolor_diazo': Odbitka('Diazotypia — niebieska kreska', (31,56,112), (247,247,239), 1., 0.),
    'kolor_kalka': Odbitka('Kalka kreślarska', (40,40,36), (232,233,222), 1., 0.),
}
LIMIT_PIKSELI = 20_000_000


def rozmiar_svg(svg, dpi):
    """Wymiar fizyczny z SVG, nigdy z rozmiaru okna ani z przypuszczeń."""
    if dpi not in (100, 150, 300):
        raise ValueError('Dopuszczalna rozdzielczość: 100, 150 lub 300 DPI.')
    if len(svg) > 20_000_000 or re.search(r'<!ENTITY|<!DOCTYPE[^>]*\[', svg, re.I):
        raise ValueError('Niedozwolony lub za duży SVG.')
    root = ET.fromstring(svg)
    if root.tag != '{http://www.w3.org/2000/svg}svg':
        raise ValueError('Wymagany arkusz SVG.')
    def mm(klucz):
        m = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*mm\s*', root.get(klucz, ''))
        if m is None:
            raise ValueError('Brak fizycznego rozmiaru arkusza w milimetrach.')
        return float(m[1])
    # Nie pobieramy zasobów spoza eksportu. TechDraw osadza własne obrazy.
    for e in root.iter():
        if e.tag.rsplit('}',1)[-1] in ('script','foreignObject','style'):
            raise ValueError('Niedozwolony aktywny element SVG.')
        for k,v in e.attrib.items():
            lokal=k.rsplit('}',1)[-1]
            if lokal.lower().startswith('on') or (lokal=='href' and not (v.startswith('#') or re.fullmatch(r'data:image/(?:png|jpeg);base64,[A-Za-z0-9+/=\s]+',v))):
                raise ValueError('Zewnętrzny lub aktywny zasób SVG.')
            if re.search(r'url\((?!\s*[\"\']?#)',v,re.I) or '@import' in v.lower():
                raise ValueError('Zewnętrzny zasób SVG.')
    a, b = mm('width'), mm('height')
    if not any(abs(min(a,b)-x)<.1 and abs(max(a,b)-y)<.1 for x,y in ((210,297),(297,420))):
        raise ValueError('Odbitki obsługują formaty A4 i A3.')
    w, h = round(a*dpi/25.4), round(b*dpi/25.4)
    if w*h > LIMIT_PIKSELI:
        raise ValueError('Zbyt duży obraz odbitki.')
    return w, h


def jasnosc_papieru(szary, szer, wys):
    """Jasny papier odniesienia; bez zgadywania koloru na ciemnych arkuszach."""
    hist = [0]*256
    for p in szary[::max(1, len(szary)//20000)]:
        hist[p] += 1
    suma = sum(hist); n = 0
    for i, liczba in enumerate(hist):
        n += liczba
        if n >= .95*suma:
            if i < 145:
                raise ValueError('Najpierw wybierz jasny arkusz źródłowy.')
            return i
    raise ValueError('Brak obrazu.')


def tablice(profil, biel, ekspozycja, sila):
    """Monotoniczna krzywa naświetlenia: czarny rysunek i jasny papier."""
    wynik = []
    for tusz, papier in zip(profil.tusz, profil.papier):
        # Nalot zmienia przede wszystkim papier, nie cienkie linie i napisy.
        baza = papier*(1-profil.nalot*sila*ekspozycja)
        wynik.append(bytes(max(0,min(255,round(tusz+(baza-tusz)*(min(1,i/biel)**profil.gamma)))) for i in range(256)))
    return tuple(wynik)


def reprodukuj(szary, szer, wys, styl, faktura=65):
    """Zwraca spakowane RGB888; operacja nie przesuwa żadnego piksela.
    Odcienie naśladują proces kopiowania, a nie uszkodzenia dokumentu.
    """
    if styl not in (PROFILY.keys() | PROFILY_KOLORU.keys()) or not isinstance(faktura,int) or not 0<=faktura<=100:
        raise ValueError('Nieznany profil lub siła faktury.')
    if not isinstance(szary,bytes) or szer<=0 or wys<=0 or szer*wys>LIMIT_PIKSELI or len(szary)!=szer*wys:
        raise ValueError('Nieprawidłowy obraz źródłowy.')
    profil=(PROFILY_KOLORU if styl in PROFILY_KOLORU else PROFILY)[styl]; biel=jasnosc_papieru(szary,szer,wys)
    if profil.nalot==0 or faktura==0:
        out=bytearray(3*len(szary))
        for k,t in enumerate(tablice(profil,biel,0,0)): out[k::3]=szary.translate(t)
        return out
    palety=[tablice(profil,biel,i/31,faktura/100) for i in range(32)]
    out=bytearray(3*len(szary))
    # Niewielkie, łagodne zmiany ekspozycji w dwóch kierunkach; bez plam
    # zasłaniających kreskę. Rozmiar pola zależy od fizycznego arkusza.
    krok=max(8,szer//100)
    pola=[]
    for x in range(0,szer,krok):
        kon=min(szer,x+krok); u=(x+kon)/(2*szer)
        pola.append((x,kon,u,cos(2*pi*u),sin(7*pi*u)))
    for y in range(wys):
        v=(y+.5)/wys; pion=cos(2*pi*v); fala=sin(5*pi*v)
        for x,kon,u,poziom,szum in pola:
            brzeg=max(abs(2*u-1),abs(2*v-1))**4
            poziom_nalotu=max(0,min(31,round(31*(.12+.40*brzeg+.13*(1+poziom*pion)+.09*(1+szum*fala)))))
            a=y*szer+x; b=y*szer+kon; fragment=szary[a:b]
            for k,t in enumerate(palety[poziom_nalotu]):
                out[3*a+k:3*b+k:3]=fragment.translate(t)
    return out


def obraz_qt(svg, styl, dpi=300, faktura=65):
    from PySide import QtCore, QtGui, QtSvg
    w,h=rozmiar_svg(svg,dpi)
    renderer=QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode('utf-8')))
    if not renderer.isValid():
        raise ValueError('Nie można wyrenderować źródłowego SVG.')
    img=QtGui.QImage(w,h,QtGui.QImage.Format_ARGB32_Premultiplied)
    if img.isNull(): raise MemoryError('Brak pamięci dla arkusza.')
    img.fill(QtGui.QColor('white'))
    p=QtGui.QPainter(img)
    try:
        renderer.render(p,QtCore.QRectF(0,0,w,h))
    finally:
        p.end()
    sz=img.convertToFormat(QtGui.QImage.Format_Grayscale8)
    del img
    if sz.isNull(): raise MemoryError('Brak pamięci dla obrazu pośredniego.')
    dane=bytes(sz.constBits())
    stride=sz.bytesPerLine()
    if len(dane)!=stride*h: raise RuntimeError('Niezgodny bufor Qt.')
    szary=b''.join(dane[y*stride:y*stride+w] for y in range(h))
    del sz,dane
    rgb=reprodukuj(szary,w,h,styl,faktura)
    # Kopia jest konieczna: QImage nie może odwoływać się do zwolnionego bufora.
    wynik=QtGui.QImage(bytes(rgb),w,h,3*w,QtGui.QImage.Format_RGB888).copy()
    if wynik.isNull(): raise MemoryError('Brak pamięci dla odbitki.')
    dpm=round(dpi/0.0254)
    wynik.setDotsPerMeterX(dpm); wynik.setDotsPerMeterY(dpm)
    return wynik


def z_arkusza(page):
    """Eksport dokładnej natywnej strony; nie przelicza ani nie usuwa wymiarów."""
    from rt_dodatkowe_cad import otworz
    import TechDrawGui
    if page.TypeId!='TechDraw::DrawPage': raise ValueError('Wybierz arkusz TechDraw.')
    with TemporaryDirectory() as k:
        plik=Path(k)/'arkusz.svg'
        otworz(page)
        TechDrawGui.exportPageAsSvg(page,str(plik))
        if not plik.is_file() or plik.stat().st_size>20_000_000:
            raise ValueError('Brak prawidłowego eksportu TechDraw.')
        svg=plik.read_text(encoding='utf-8')
    # Natywny eksport może zawierać raster kreskowania — tutaj zostaje
    # wyrenderowany razem z pozostałą geometrią i tekstem.
    rozmiar_svg(svg,100)
    return svg


def zapisz_png(img, cel):
    """Wyłączny zapis PNG. Nigdy nie zastępuje wcześniejszej dokumentacji."""
    from PySide import QtCore
    cel=Path(cel)
    if cel.suffix.lower()!='.png': raise ValueError('Wymagany plik PNG.')
    bufor=QtCore.QBuffer()
    if not bufor.open(QtCore.QIODevice.WriteOnly): raise IOError('Brak bufora PNG.')
    if not img.save(bufor,'PNG'): raise IOError('Nie udało się zakodować PNG.')
    dane=bytes(bufor.data()); bufor.close()
    utworzono=False
    try:
        with cel.open('xb') as f:
            utworzono=True; f.write(dane)
    except Exception:
        if utworzono: cel.unlink(missing_ok=True)
        raise
    return str(cel)
