"""Próby BREP, HLR oraz plakatu na pliku pokrętła, bez zapisu modelu."""
import sys
from pathlib import Path
import FreeCAD as App
import Mesh, Part, Sketcher, TechDraw, _PartDesign
sys.modules.setdefault('PartDesign', _PartDesign)
try:
    import PySide
except ImportError:
    import PySide2
    sys.modules['PySide']=PySide2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_kieszenie_cad import odczytaj_kieszenie
from rt_kieszenie import planuj_kieszenie,planuj_glebokosc_przekroju
from rt_plan_calego import Odcinek
from rt_scena_cad import macierz_rzutu
from rt_gwint_zapis import odczytaj
from rt_gwint_operacji_cad import dane_osi,walce,zachowane_fragmenty
from rt_dane_gwintow import metryczny
from types import SimpleNamespace
from rt_styl_plakatu import ustawienia,parametry


def widoczne(bryla,n,x):
    m,_=macierz_rzutu(n,x)
    grupy=TechDraw.projectEx(bryla.transformed(m),App.Vector(0,0,1))
    return [Odcinek(str(i),*((v.Point.x,v.Point.y) for v in e.Vertexes))
            for i,e in enumerate(grupy[0].Edges)
            if isinstance(e.Curve,(Part.Line,Part.LineSegment)) and len(e.Vertexes)==2]


doc=App.openDocument(str(Path(sys.argv[1]).resolve()))
s=doc.Body.Shape.copy()
ks,_=odczytaj_kieszenie(s)
assert len(ks)==1 and ks[0].dno==12
zero=(0,0,0)
n=(0,0,1)
x=(1,0,0)
linie=widoczne(s,n,x)
p=planuj_kieszenie('Body',ks,linie,zero,n,x)
print('Czoło',p)
assert len(p)==2 and all(abs(q.wartosc-v)<1e-6 for q,v in zip(sorted(p,key=lambda q:q.wartosc),(.4934724,9.92527753)))
assert not planuj_kieszenie('Body',ks,linie,zero,(0,0,-1),x)
assert not planuj_kieszenie('Body',ks,[],zero,n,x)
# Widoczne krawędzie odciętej połówki i osobne przecięcie pierwotnej bryły.
n=(0,-1,0)
polowa=s.common(Part.makeBox(60,30,40,App.Vector(-30,0,-10)))
hlr=widoczne(polowa,n,x)
plaszczyzna=Part.makePlane(80,80,App.Vector(-40,0,-40),App.Vector(*n),App.Vector(*x))
slad=[Odcinek(str(i),*((v.Point.x,v.Point.z) for v in e.Vertexes))
      for i,e in enumerate(s.section(plaszczyzna).Edges)
      if isinstance(e.Curve,(Part.Line,Part.LineSegment)) and len(e.Vertexes)==2]
p=planuj_glebokosc_przekroju('Body',ks,hlr,slad,zero,n,x)
print('Przekrój',p)
assert len(p)==1 and abs(p[0].wartosc-.7)<1e-7
assert not planuj_glebokosc_przekroju('Body',ks,hlr,[],zero,n,x)
assert odczytaj(doc.FileName)['Hole']==(3.,.5,2.5)
a,n=dane_osi(doc.Hole)
assert len(zachowane_fragmenty(walce(doc.Hole.Shape,a,n,1.25),walce(s,a,n,1.25)))==2
o=SimpleNamespace(TypeId='PartDesign::Hole',Threaded=True,ThreadType='ISOMetricProfile',State=[],ThreadSize='M3 × 0,5',ThreadClass='6H',ThreadDirection='Right',Name='Hole',Label='Otwór')
assert metryczny(o).skok==.5
o.ThreadSize='M3'
assert metryczny(o) is None
o.ThreadSize='M3x0.5'
o.ThreadDiameter=App.Units.Quantity('4 mm')
assert metryczny(o) is None
assert ustawienia({'kolor':'<xml>'})['kolor']=='#3879a7'
assert parametry({'tryb':'Automatyczny'},'sepia','Stal')['paleta']=='Stal'
App.closeDocument(doc.Name)
print('OK')
