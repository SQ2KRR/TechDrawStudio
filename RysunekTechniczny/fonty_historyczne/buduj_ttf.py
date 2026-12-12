"""Z tego samego źródła obrysów buduje lokalne kroje TTF do Qt.
Nie wymaga instalacji systemowej. Ścieżki SVG i TTF mają wspólne osie liter.
"""
from pathlib import Path
import argparse,json,math
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
RODZINY={'leonardo_pioro':'STUDIO Codex Pioro','tesla_figura':'STUDIO Patent Figura',
         'tesla_podpis':'STUDIO Patent Pioro','lwow_tusz':'STUDIO Kreslarskie Tusz',
         'lwow_grafit':'STUDIO Kreslarskie Grafit',
         'tesla_odnosnik':'STUDIO Patent Odnosnik', 'tesla_etykieta':'STUDIO Patent Etykieta',
         'tesla_druk_proba':'STUDIO Patent Druk Proba'}

def buduj(plik,katalog):
    katalog=Path(katalog); katalog.mkdir(parents=True,exist_ok=True)
    dane=json.loads(Path(plik).read_text(encoding='utf-8'))
    for kroj,rodzina in RODZINY.items():
        znaki=dane['kroje'][kroj]; nazwy={z:'uni%04X'%ord(z) for z in znaki}
        glify={'.notdef':TTGlyphPen(None).glyph()}; miary={'.notdef':(500,0)}
        ligatury=dane.get('ligatury',{}).get(kroj,{}) if dane['wersja']>=6 else {}
        nazwy_ligatur={t:'liga_'+t for t in ligatury}
        for z,g in [*znaki.items(),*ligatury.items()]:
            pen=TTGlyphPen(None)
            if g['d']: parse_path(g['d'],TransformPen(pen,(70,0,0,-70,0,0)))
            glyf=pen.glyph(); nazwa=nazwy.get(z,nazwy_ligatur.get(z)); glify[nazwa]=glyf
            xmin=min((x for x,y in glyf.coordinates),default=0) if glyf.numberOfContours else 0
            miary[nazwa]=(round(g['advance']*70),round(xmin))
        ps=rodzina.replace(' ',''); fb=FontBuilder(1000,isTTF=True)
        fb.setupGlyphOrder(['.notdef',*nazwy.values(),*nazwy_ligatur.values()]); fb.setupCharacterMap({ord(z):n for z,n in nazwy.items()})
        fb.setupGlyf(glify); fb.setupHorizontalMetrics(miary); fb.setupHorizontalHeader(ascent=1040,descent=-380)
        fb.setupNameTable({'familyName':rodzina,'styleName':'Regular','uniqueFontIdentifier':ps+'-0.'+str(dane['wersja']),
                           'fullName':rodzina,'psName':ps,'version':'Version 0.'+str(dane['wersja']),
                           'copyright':'STUDIO, autorskie osie kresek, 2026'})
        fb.setupOS2(sTypoAscender=1040,sTypoDescender=-380,usWinAscent=1100,usWinDescent=400,
                    sCapHeight=700,sxHeight=round(6.7*70*(1 if kroj.startswith('lwow') else .88)),fsType=0)
        # Pochylenie jest już zawarte w konturze; bez powtórnego synthetic italic.
        fb.setupPost(italicAngle=0); fb.setupMaxp()
        if ligatury:
            # Standardowa funkcja OpenType liga; najdłuższe sekwencje pierwsze.
            zasady='\n'.join('sub '+' '.join(nazwy[z] for z in t)+' by '+nazwy_ligatur[t]+';' for t in sorted(ligatury,key=lambda x:(-len(x),x)))
            addOpenTypeFeaturesFromString(fb.font,'languagesystem DFLT dflt; languagesystem latn dflt; feature liga {\n'+zasady+'\n} liga;')
        cel=katalog/(ps+'.ttf'); fb.save(cel)
        with TTFont(cel) as f:
            assert set(f.getBestCmap())==set(map(ord,znaki)); assert f['head'].unitsPerEm==1000
            assert all(f['glyf'][nazwy[z]].numberOfContours>0 for z in znaki if z!=' ')
            assert all(f['glyf'][n].numberOfContours>0 for n in nazwy_ligatur.values())
            if ligatury: assert 'GSUB' in f
        print(rodzina,len(znaki),'znaków, poprawne tablice TrueType')
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('geometria',type=Path);a.add_argument('katalog',type=Path);p=a.parse_args();buduj(p.geometria,p.katalog)
