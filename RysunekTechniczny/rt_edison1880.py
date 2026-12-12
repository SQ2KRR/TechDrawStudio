"""Autorska odmiana figur inspirowana US223898 (1880).
Budowa z istniejących osi STUDIO i nowych form F, i, g oraz połączenia Fig.
Bez czcionek systemowych w rendererze. Nie jest rekonstrukcją podpisu Edisona.
"""
import json, math, unicodedata
from pathlib import Path
from dataclasses import dataclass
from xml.etree import ElementTree as ET

OSIE={
 'F':(7.0,'M-1 -1 C1.5 -2 4.3 7 3.1 9.8 C1.8 12.6 -1.3 9.8 1.1 8.5 Q4.2 7.5 7.5 10.1 M0.2 5.2 Q3.2 6.4 6.4 5.5 M-0.8 -1 Q0 -2.3 2 -1.0'),
 'i':(2.0,'M0 5.8 Q1.8 6.9 1.6 5.3 Q-.5 0 1.6 .1 L2.8 1.3 M1.5 8.2 l.22 .20'),
 'g':(5.1,'M4.6 5.1 C2.5 7.4 -.2 5.2 .1 2.0 C.4 -1 3.6 .1 4.4 3.4 M4.8 6 C4.2 2.6 3.4 -4.5 .4 -4.0 C-1.6 -3.4 -.4 -1.8 2 -1.2 L5.6 1.1'),
}
LIGATURA=(14.8,'M-1 -1 C1.5 -2 4.3 7 3.1 9.8 C1.8 12.6 -1.3 9.8 1.1 8.5 Q4.2 7.5 7.5 10.1 M0.2 5.2 Q3.2 6.4 6.4 5.5 Q5.0 .2 6.9 .1 L8.6 1.8 M7.3 8.2 l.22 .2 M13.5 5.1 C11.5 7.4 8.6 5.2 8.9 2.0 C9.2 -1 12.4 .1 13.2 3.4 M13.7 6 C13.1 2.6 12.3 -4.5 9.4 -4 C7.4 -3.4 8.5 -1.8 10.9 -1.2 L14.9 1.1')

def buduj(cel):
    from buduj_pioro_epoki import REKOPIS, GLIFY, POLSKIE, DODATKOWE, glif
    profil=(.92,24,.87,.40,30,.90,{**REKOPIS,**OSIE})
    znaki=sorted(set(GLIFY)|set(POLSKIE+'²³')|set(DODATKOWE))
    dane={'wersja':2,'znaki':{z:glif(z,profil) for z in znaki},'metadane':{z:glif(z,(1.28,0,.92,.92,0,.95,{})) for z in znaki},'Fig':glif('Fig',(*profil[:-1],{**profil[-1],'Fig':LIGATURA}))}
    Path(cel).write_text(json.dumps(dane,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    return len(znaki)

@dataclass(frozen=True)
class Wynik:
    svg:str
    obwiednia_mm:tuple
    szerokosc_mm:float

class Edison:
    def __init__(self,plik):
        d=json.loads(Path(plik).read_text(encoding='utf-8'))
        if d['wersja']!=2:raise ValueError('Niezgodny atlas Edison.')
        self.znaki=d['znaki'];self.metadane=d['metadane'];self.fig=d['Fig']
    def renderuj(self,tekst,x,y,*,rozmiar_mm=5.,minimum_mm=3.6,limit_mm=100.,kolor='#161616',wyrownanie='center',rola='figura'):
        tekst=unicodedata.normalize('NFC',tekst)
        if rola not in ('figura','metadane'):raise ValueError('Nieznana rola Edisona.')
        znaki=self.znaki if rola=='figura' else self.metadane
        from rt_znaki_planszy import normalizuj, opis_braku
        tekst=normalizuj(tekst,znaki)
        if len(tekst)>250: raise ValueError('Tekst Edisona przekracza 250 znaków.')
        if set(tekst)-set(znaki): raise ValueError('Nieobsługiwane znaki: '+opis_braku(set(tekst)-set(znaki)))
        if not all(math.isfinite(a) for a in (x,y,rozmiar_mm,minimum_mm,limit_mm)) or not 0<minimum_mm<=rozmiar_mm or limit_mm<=0:raise ValueError('Nieprawidłowy rozmiar.')
        if wyrownanie not in ('left','center','right'):raise ValueError('Nieprawidłowe wyrównanie.')
        i=0;pozycja=0.;lewy=prawy=gora=dol=0.;elementy=[]
        while i<len(tekst):
            token='Fig' if rola=='figura' and tekst.startswith('Fig',i) else tekst[i];g=self.fig if token=='Fig' else znaki[token]
            if g['d']:
                a,b,c,d=g['bbox'];lewy=min(lewy,pozycja+a);prawy=max(prawy,pozycja+c);gora=min(gora,b);dol=max(dol,d)
                elementy.append((token,g['d'],pozycja))
            pozycja+=g['advance'];i+=len(token)
        prawy=max(prawy,pozycja);szer=prawy-lewy
        roz=min(rozmiar_mm,limit_mm/(.07*szer)) if szer else rozmiar_mm
        if roz<minimum_mm:raise ValueError('Napis nie mieści się przy minimum.')
        s=roz*.07;start=x-{'left':lewy,'center':(lewy+prawy)/2,'right':prawy}[wyrownanie]*s
        e=ET.Element('g',{'aria-label':tekst,'fill':kolor,'data-studio-edison':'1880','data-studio-rola':rola,'transform':f'translate({start:.8f} {y:.8f}) scale({s:.8f})'})
        ET.SubElement(e,'title').text=tekst
        for token,d,p in elementy:ET.SubElement(e,'path',{'d':d,'transform':f'translate({p:.8f} 0)','fill-rule':'evenodd','data-studio-znak':token})
        return Wynik(ET.tostring(e,encoding='unicode'),(start+lewy*s,y+gora*s,szer*s,(dol-gora)*s),szer*s)
if __name__=='__main__':
    import sys
    print('Znaki Edison:',buduj(sys.argv[1]))
