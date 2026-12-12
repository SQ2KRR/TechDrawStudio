"""Próby plakatu z rzeczywistej bryły. Nie wymagają GUI."""
import sys
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import FreeCAD,Part,TechDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_scena_cad import figura
from rt_plakat import plakat
from rt_plansza_epoki import Opcje
from rt_styl_plakatu import LISTY

s=Part.Shape()
with ZipFile(sys.argv[1]) as plik:
    s.importBrepFromString(plik.read('Chamfer.Shape.brp').decode('utf8'))
figury=[figura([s],n,x,t,r) for n,x,t,r in [
    ((1,1,1),(-1,1,0),'Pokrętło','izometria'),
    ((0,0,1),(1,0,0),'Czoło','rzut'),
    ((0,1,0),(-1,0,0),'Bok','rzut')]]
for i in range(14):
    u={k:v[i%len(v)] for k,v in LISTY.items()}
    u.update(tytul1='Parametry',tekst1='Wymiary <A> & B\nPróba 1',kat=i*21)
    o=Opcje(format='A3' if i%3 else 'A4',pion=bool(i%2),podglad=True,
            faktura=0,kolor_modelu='jednolity',stylizacja=u)
    w=plakat(figury,{'Nazwa':'Pokrętło'},o)
    svg=ET.fromstring(w.svg)
    obrazy=[e for e in svg.iter() if e.tag.endswith('}image')]
    assert bool(obrazy)==(u['tryb']!='Wyłączony')
    assert w.figury==3
print('14 wariantów SVG poprawnych')
