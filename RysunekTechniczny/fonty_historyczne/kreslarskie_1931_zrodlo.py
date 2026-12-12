"""STUDIO Kreślarskie 1931. Autorskie osie kreski, inspiracja PN/o-503.
Budowa TTF: fontTools + Shapely. W czasie pracy dodatku potrzebne tylko Qt.
Współrzędne: oś Y w górę, wysokość wersalików 10 jednostek.
Nie jest reprodukcją normy ani jej certyfikowanym cyfrowym odpowiednikiem.
"""
from pathlib import Path
import math
import unicodedata

RODZINA = 'STUDIO Kreslarskie 1931'
RODZINA_PROSTA = 'STUDIO Kreslarskie Proste'
POCHYLENIE = math.tan(math.radians(15))
GRUBOSC = 0.96
SKALA = 70
# Szerokość osi znaku, krzywe SVG w lokalnych współrzędnych.
GLIFY = {
'A':(7,'M0 0 L3.5 10 7 0 M1.3 3.6 H5.7'),
'B':(6.6,'M0 0 V10 H3.7 C7.1 10 7.1 5.3 3.6 5.3 H0 M3.6 5.3 C7.6 5.3 7.5 0 3.6 0 H0'),
'C':(6.7,'M6.7 8.3 C5.5 11 0 10.7 0 5 C0 -0.5 5.1 -0.9 6.7 1.8'),
'D':(7,'M0 0 V10 H2.8 C8.5 10 8.5 0 2.8 0 Z'),
'E':(6.1,'M6.1 10 H0 V0 H6.1 M0 5.3 H4.6'),
'F':(6.1,'M0 0 V10 H6.1 M0 5.3 H4.6'),
'G':(7,'M6.8 8.3 C5.6 11 0 10.7 0 5 C0 -0.5 5.5 -1 7 2 V5 H4'),
'H':(7,'M0 0 V10 M7 0 V10 M0 5 H7'),
'I':(0,'M0 0 V10'),
'J':(5.5,'M2.3 10 H5.5 V2.4 C5.5 -0.8 1 -0.9 0 1.4'),
'K':(6.5,'M0 0 V10 M0 4.7 L6.5 10 M2.2 6.4 L6.5 0'),
'L':(5.7,'M0 10 V0 H5.7'),
'M':(9,'M0 0 V10 L4.5 4.8 9 10 V0'),
'N':(7,'M0 0 V10 L7 0 V10'),
'O':(7.5,'M3.75 10 C-1.25 10 -1.25 0 3.75 0 C8.75 0 8.75 10 3.75 10 Z'),
'P':(6.4,'M0 0 V10 H3.7 C7.5 10 7.4 5.2 3.7 5.2 H0'),
'Q':(7.5,'M3.75 10 C-1.25 10 -1.25 0 3.75 0 C8.75 0 8.75 10 3.75 10 Z M4.2 2.0 L7.8 -1.0'),
'R':(6.6,'M0 0 V10 H3.7 C7.5 10 7.4 5.2 3.7 5.2 H0 M3.1 5.2 L6.6 0'),
'S':(6.5,'M6.5 8.4 C5 11.1 0 10.4 0 7.7 C0 5.4 6.5 5 6.5 2.5 C6.5 -0.4 1 -1 0 1.7'),
'T':(7,'M0 10 H7 M3.5 10 V0'),
'U':(7,'M0 10 V3 C0 -1 7 -1 7 3 V10'),
'V':(7,'M0 10 L3.5 0 7 10'),
'W':(10,'M0 10 L2.3 0 5 5.7 7.7 0 10 10'),
'X':(7,'M0 10 L7 0 M0 0 L7 10'),
'Y':(7,'M0 10 L3.5 5.1 7 10 M3.5 5.1 V0'),
'Z':(6.8,'M0 10 H6.8 L0 0 H6.8'),
'a':(5.2,'M5.2 6.7 V0 M5.2 4.9 C3.8 8.1 0 7 0 3.2 C0 -0.9 3.7 -0.8 5.2 1.8'),
'b':(5.2,'M0 10 V0 M0 4.8 C1.6 8.0 5.2 7 5.2 3.2 C5.2 -0.8 1.6 -0.8 0 1.7'),
'c':(5,'M5 5.4 C3.8 7.8 0 7 0 3.3 C0 -0.5 3.8 -1 5 1.2'),
'd':(5.2,'M5.2 10 V0 M5.2 4.8 C3.6 8 0 7 0 3.2 C0 -0.8 3.6 -0.8 5.2 1.7'),
'e':(5.2,'M0 3.5 H5.2 C5.2 7.9 0 7.9 0 3.4 C0 -0.9 3.9 -0.8 5.1 1.2'),
'f':(3.6,'M3.6 9.7 C0.6 11 1.2 8.3 1.2 6.8 V-1.8 M-0.2 6.2 H3.3'),
'g':(5.2,'M5.2 6.7 V-1.4 C5.2 -4.1 1.5 -4.1 0.4 -2.6 M5.2 4.8 C3.8 8 0 7 0 3.2 C0 -0.8 3.7 -0.8 5.2 1.8'),
'h':(5.2,'M0 0 V10 M0 4.9 C1.3 7.9 5.2 7.3 5.2 4.4 V0'),
'i':(0.2,'M0 0 V6.7 M0 9.2 L0 9.28'),
'j':(1.5,'M1.5 6.7 V-1.5 C1.5 -3.2 0.8 -3.5 -0.8 -3.3 M1.5 9.2 L1.5 9.28'),
'k':(5,'M0 0 V10 M0 2.9 L5 6.7 M2 4.4 L5 0'),
'l':(0,'M0 0 V10'),
'm':(8.8,'M0 0 V6.7 M0 4.9 C1.2 7.7 4.4 7.1 4.4 4.4 V0 M4.4 4.9 C5.6 7.7 8.8 7.1 8.8 4.4 V0'),
'n':(5.2,'M0 0 V6.7 M0 4.9 C1.3 7.9 5.2 7.3 5.2 4.4 V0'),
'o':(5.2,'M2.6 6.7 C-0.9 6.7 -0.9 0 2.6 0 C6.1 0 6.1 6.7 2.6 6.7 Z'),
'p':(5.2,'M0 -3.3 V6.7 M0 4.8 C1.6 8 5.2 7 5.2 3.2 C5.2 -0.8 1.6 -0.8 0 1.7'),
'q':(5.2,'M5.2 -3.3 V6.7 M5.2 4.8 C3.6 8 0 7 0 3.2 C0 -0.8 3.6 -0.8 5.2 1.7'),
'r':(3.7,'M0 0 V6.7 M0 4.7 Q1.5 7.7 3.7 6.2'),
's':(4.8,'M4.8 5.5 C3.5 7.8 0 7 0 5.1 C0 3.4 4.8 3.4 4.8 1.7 C4.8 -0.5 1 -0.9 0 1.2'),
't':(3.5,'M1.2 9 V2 C1.2 0 2 0 3.5 0 M0 6.7 H3.4'),
'u':(5.2,'M0 6.7 V2.2 C0 -1 4 -0.7 5.2 2 M5.2 0 V6.7'),
'v':(5.2,'M0 6.7 L2.6 0 5.2 6.7'),
'w':(8,'M0 6.7 L1.8 0 4 4.3 6.2 0 8 6.7'),
'x':(5.2,'M0 6.7 L5.2 0 M0 0 L5.2 6.7'),
'y':(5.2,'M0 6.7 V2.2 C0 -0.9 4.0 -0.7 5.2 2 M5.2 6.7 V-1.4 C5.2 -4.1 1.5 -4.1 0.4 -2.6'),
'z':(5.2,'M0 6.7 H5.2 L0 0 H5.2'),
'0':(6.5,'M3.25 10 C-1.1 10 -1.1 0 3.25 0 C7.6 0 7.6 10 3.25 10 Z'),
'1':(0,'M0 0 V10'),
'2':(6.4,'M0 7.7 C0 11.1 6.4 10.8 6.4 7.8 C6.4 5.1 0 1.8 0 0 H6.4'),
'3':(6.4,'M0 8.5 C1.5 11.1 6.4 10.4 6.4 7.4 Q6.4 5.5 3.2 5.2 Q6.8 5 6.4 2.3 C6.4 -0.6 1 -1.0 0 1.7'),
'4':(6.7,'M5.2 0 V10 L0 3.3 H6.7'),
'5':(6.4,'M6.4 10 H0.9 L0.3 5.7 C2.5 7.7 6.4 6.1 6.4 3 C6.4 -0.8 1 -0.8 0 1.4'),
'6':(6.4,'M6.2 8.6 C4.6 11.7 0 9.4 0 4.4 C0 -1.8 6.4 -1 6.4 3.4 C6.4 7.2 1 7.2 0 4.4'),
'7':(6.5,'M0 10 H6.5 L1.1 0'),
'8':(6.4,'M3.2 10 C-1 10 -0.7 5.3 3.2 5.3 C7.1 5.3 7.4 10 3.2 10 Z M3.2 5.3 C-1.4 5.3 -1.2 0 3.2 0 C7.6 0 7.8 5.3 3.2 5.3 Z'),
'9':(6.4,'M6.4 5.6 C6.4 11.7 0 11 0 6.6 C0 2.8 5.4 2.8 6.4 5.6 C6.4 0.6 2 -1.7 0.3 1.3'),
' ':(3.3,''),
'.':(0,'M0 0 L0 0.08'),
',':(1,'M0.7 0.2 L0 -1.5'),
':':(0,'M0 0 L0 0.08 M0 5.4 L0 5.48'),
';':(1,'M0.7 0.2 L0 -1.5 M0.7 5.4 L0.7 5.48'),
'!':(0,'M0 2.4 V10 M0 0 L0 0.08'),
'?':(5.4,'M0 8 C1 11 5.4 10.5 5.4 7.6 Q5.4 6 2.7 4 V2.4 M2.7 0 L2.7 .08'),
'-':(4.4,'M0 4.2 H4.4'),
'–':(6,'M0 4.2 H6'),
'—':(9,'M0 4.2 H9'),
'−':(5.5,'M0 4.2 H5.5'),
'+':(6,'M0 4.2 H6 M3 1.2 V7.2'),
'±':(6,'M0 5.8 H6 M3 2.8 V8.8 M0 0 H6'),
'=':(6,'M0 2.5 H6 M0 5.7 H6'),
'×':(5.5,'M0 1.5 L5.5 7 M0 7 L5.5 1.5'),
'/':(4,'M0 -1 L4 10'),
'\\':(4,'M0 10 L4 -1'),
'(':(2.7,'M2.7 11 Q-2 5 2.7 -1'),
')':(2.7,'M0 11 Q4.7 5 0 -1'),
'[':(2.7,'M2.7 11 H0 V-1 H2.7'),
']':(2.7,'M0 11 H2.7 V-1 H0'),
'°':(3.1,'M1.55 10 C-0.52 10 -0.52 6.9 1.55 6.9 C3.62 6.9 3.62 10 1.55 10 Z'),
'Ø':(7.5,'M3.75 10 C-1.25 10 -1.25 0 3.75 0 C8.75 0 8.75 10 3.75 10 Z M0 -0.5 L7.5 10.5'),
'⌀':(6.7,'M3.35 8.7 C-1.1 8.7 -1.1 0 3.35 0 C7.8 0 7.8 8.7 3.35 8.7 Z M0 -0.5 L6.7 9.2'),
'µ':(5.2,'M0 -3.3 V6.7 M0 2.2 C0 -1 4 -0.7 5.2 2 M5.2 0 V6.7'),
'Ω':(7.6,'M0 0 H2.3 V1.1 C-2.4 5 0.6 10 3.8 10 C7 10 10 5 5.3 1.1 V0 H7.6'),
'≤':(6,'M6 8 L0 4.8 6 1.6 M0 -0.4 H6'),
'≥':(6,'M0 8 L6 4.8 0 1.6 M0 -0.4 H6'),
'′':(1,'M0 7.4 L1 10'),
'″':(3,'M0 7.4 L1 10 M2 7.4 L3 10'),
"'":(1,'M0 7.4 L1 10'),
'"':(3,'M0 7.4 L1 10 M2 7.4 L3 10'),
'&':(7,'M7 0 L1.4 6.6 C-1 10.6 5.4 11 5.4 8.1 C5.4 5.4 0 4.8 0 2.4 C0 -1.2 5.5 -1.1 6.6 4.3'),
'%':(8,'M0 0 L8 10 M1.5 10 C-.5 10 -.5 6.5 1.5 6.5 C3.5 6.5 3.5 10 1.5 10 Z M6.5 3.5 C4.5 3.5 4.5 0 6.5 0 C8.5 0 8.5 3.5 6.5 3.5 Z'),
'·':(0,'M0 4.2 L0 4.28'),
'_' :(5.5,'M0 -1.3 H5.5'),
}
GLIFY['μ']=GLIFY['µ']
# Odmienna szerokość Ł, dodatkowa kreska; ogonek wynika z budowy znaku,
# a nie z przypadkowej zamiany litery na jej odpowiednik bez akcentu.
GLIFY['Ł']=(5.7,GLIFY['L'][1]+' M-1 4.3 L2.2 7')
GLIFY['ł']=(2,GLIFY['l'][1]+' M-1 4.3 L2 7')
POLSKIE='ĄĆĘŁŃÓŚŹŻąćęłńóśźż'

def geometria(znak):
    if znak in ('²','³'):
        w,p=GLIFY['2' if znak=='²' else '3']
        return w*.58,[(p,.58,0,4.4)]
    if znak in GLIFY:
        w,p=GLIFY[znak]
        return w,[(p,1,0,0)] if p else []
    baz,akcent=unicodedata.normalize('NFD',znak)
    w,p=GLIFY[baz]
    duza=baz.isupper()
    h=10 if duza else 6.7
    cx=w*.52
    if akcent=='\u0301':
        d='M0 0 L1.4 1.5'; x=cx-.5; y=h+1.5
    elif akcent=='\u0307':
        d='M0 0 L0 .08'; x=cx; y=h+1.65
    elif akcent=='\u0328':
        d='M0 0 C-1.9 -2.4 -0.3 -3.2 1.1 -2.2'; x=w*.83; y=0
    else:
        raise ValueError('Nieznany akcent '+znak)
    return w,[(p,1,0,0),(d,1,x,y)]

def buduj(katalog,pochyle=True):
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.pens.basePen import BasePen
    from fontTools.svgLib.path import parse_path
    from shapely.geometry import LineString
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    from shapely.affinity import affine_transform

    class Os(BasePen):
        def __init__(self):
            super().__init__(None); self.linie=[]; self.punkty=[]
        def _moveTo(self,p):
            self._endPath(); self.punkty=[p]
        def _lineTo(self,p): self.punkty.append(p)
        def _curveToOne(self,a,b,c):
            p=self.punkty[-1]
            for i in range(1,17):
                t=i/16; u=1-t
                self.punkty.append(tuple(u**3*p[j]+3*u*u*t*a[j]+3*u*t*t*b[j]+t**3*c[j] for j in (0,1)))
        def _qCurveToOne(self,a,b):
            p=self.punkty[-1]
            for i in range(1,13):
                t=i/12; u=1-t
                self.punkty.append(tuple(u*u*p[j]+2*u*t*a[j]+t*t*b[j] for j in (0,1)))
        def _closePath(self):
            if self.punkty: self.punkty.append(self.punkty[0])
            self._endPath()
        def _endPath(self):
            if len(self.punkty)>1: self.linie.append(self.punkty)
            self.punkty=[]

    znaki=sorted(set(GLIFY)|set(POLSKIE+'²³'))
    nazwy={z:'uni%04X'%ord(z) for z in znaki}
    glify={'.notdef':TTGlyphPen(None).glyph()}
    miary={'.notdef':(500,0)}
    skos=POCHYLENIE if pochyle else 0
    for z in znaki:
        w,czesci=geometria(z)
        obrysy=[]
        for d,s,x,y in czesci:
            os=Os(); parse_path(d,os); os._endPath()
            for linia in os.linie:
                linia=LineString([(a*s+x,b*s+y) for a,b in linia])
                obrysy.append(linia.buffer(GRUBOSC*s/2,quad_segs=8,cap_style=1,join_style=1))
        pen=TTGlyphPen(None)
        if obrysy:
            obrys=unary_union(obrysy)
            if not obrys.is_valid: raise ValueError('Nieprawidłowy glif '+z)
            obrys=affine_transform(obrys,[1,skos,0,1,0,0])
            xmin,_,xmax,_=obrys.bounds
            # Zachowujemy dodatni odstęp optyczny bez kolizji końców pochylenia.
            przesun=.8-xmin
            for wielokat in (obrys.geoms if obrys.geom_type=='MultiPolygon' else [obrys]):
                wielokat=orient(wielokat,sign=-1.)
                for pierscien in [wielokat.exterior,*wielokat.interiors]:
                    punkty=[]
                    for x,y in list(pierscien.coords)[:-1]:
                        p=(round((x+przesun)*SKALA),round(y*SKALA))
                        if not punkty or punkty[-1]!=p: punkty.append(p)
                    if len(set(punkty))<3: raise ValueError('Zdegenerowany kontur '+z)
                    pen.moveTo(punkty[0])
                    for p in punkty[1:]: pen.lineTo(p)
                    pen.closePath()
            advance=round((xmax-xmin+1.6)*SKALA)
            lsb=round(.8*SKALA)
        else:
            advance=round(w*SKALA); lsb=0
        glify[nazwy[z]]=pen.glyph()
        miary[nazwy[z]]=(advance,lsb)
    rodzina=RODZINA if pochyle else RODZINA_PROSTA
    ps=rodzina.replace(' ','')
    fb=FontBuilder(1000,isTTF=True)
    fb.setupGlyphOrder(['.notdef',*nazwy.values()])
    fb.setupCharacterMap({ord(z):n for z,n in nazwy.items()})
    fb.setupGlyf(glify)
    fb.setupHorizontalMetrics(miary)
    fb.setupHorizontalHeader(ascent=930,descent=-320)
    # Pochylenie jest już w konturze, a rodzina ma tylko odmianę Regular.
    # Qt nie może dodawać drugi raz syntetycznej kursywy.
    fb.setupNameTable({'familyName':rodzina,'styleName':'Regular',
        'uniqueFontIdentifier':ps+'-0.1','fullName':rodzina,
        'psName':ps,'version':'Version 0.1','copyright':'STUDIO — autorskie osie kreski, 2026'})
    fb.setupOS2(sTypoAscender=930,sTypoDescender=-320,usWinAscent=1000,usWinDescent=350,
        sCapHeight=700,sxHeight=469,fsType=0)
    fb.setupPost(italicAngle=0)
    fb.setupMaxp()
    katalog=Path(katalog); katalog.mkdir(parents=True,exist_ok=True)
    cel=katalog/(ps+'.ttf'); fb.save(cel)
    return cel

if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('katalog',type=Path)
    p=a.parse_args()
    for pochyle in (True,False): print(buduj(p.katalog,pochyle))
