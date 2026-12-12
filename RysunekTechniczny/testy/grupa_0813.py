"""Próba natywnych wymiarów FreeCAD 1.0 / PySide2. Argumentem jest FCStd pokrętła."""
import FreeCAD as App,Part,TechDraw,sys
from pathlib import Path
from zipfile import ZipFile
katalog=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(katalog))
from PySide2.QtCore import QCoreApplication
app=QCoreApplication.instance() or QCoreApplication([])
doc=App.newDocument()
obj=doc.addObject('Part::Feature','Baza')
with ZipFile(sys.argv[1]) as plik:
    model=Part.Shape()
    model.importBrepFromString(plik.read('Chamfer.Shape.brp').decode('utf8'))
    obj.Shape=model
page=doc.addObject('TechDraw::DrawPage','Page')
t=doc.addObject('TechDraw::DrawSVGTemplate','T')
t.Template=str(katalog/'szablony/A4_iso_P.svg')
page.Template=t
import rt_pn as pn, rt_wyglad_cad as cad, tempfile
tmp=tempfile.TemporaryDirectory()
cad.katalog_szablonow=lambda:Path(tmp.name)
doc.recompute()
page.Scale=2
pola=dict(t.EditableTexts,Nazwa="Pokrętło",Numer="TEST",Data="2026-12-12",Wlasciciel="TEST",Autor="TEST",Zatwierdzil="TEST",RodzajDokumentu="Rysunek części",Arkusz="1/1",Skala="2:1",Format="A4")
g=doc.addObject('TechDraw::DrawProjGroup','RzutyRT')
page.addView(g)
g.Source=[obj]
g.ProjectionType='First Angle'
g.ScaleType='Custom'
g.Scale=2
v=doc.getObject(g.addProjection('Front').Name)
v.Direction=(0,0,1)
v.XDirection=(0,1,0)
for widok in ['Left','Top']:
    g.addProjection(widok)
import time
for i in range(70):
 doc.recompute();app.processEvents();time.sleep(.02)
from rt_rzutowanie import z_arkusza
assert z_arkusza(page)=='E'
cad.zastosuj_wyglad(page,pn.profil())
t.EditableTexts=pola
doc.recompute()
import PySide2
sys.modules['PySide']=PySide2
from rt_warsztat import proste_widoczne
from rt_kieszenie_cad import odczytaj_kieszenie
from rt_kieszenie import planuj_kieszenie
from rt_plan_calego import Odcinek
from rt_bryla import obwiednia_rzutu
from rt_plan_calego_cad import sprawdz_natywny
def wymiary(v,p):
 for q in p:
    assert sprawdz_natywny(v,q)
    d=doc.addObject('TechDraw::DrawViewDimension','D')
    d.Type=q.rodzaj
    d.References2D=[(v,list(q.refs))]
    page.addView(d)
    doc.recompute();app.processEvents()
    print(q.rodzaj,q.refs,d.State,d.getRawValue())
    assert not set(d.State).intersection(('Invalid','Error','Touched'))
    assert abs(d.getRawValue()-q.wartosc)<1e-6
ks,_=odczytaj_kieszenie(obj.Shape)
_,c=obwiednia_rzutu([obj.Shape],v.Direction,v.XDirection)
odc=[Odcinek(*r) for r in proste_widoczne(v)]

p=planuj_kieszenie('Baza',ks,odc,tuple(c),tuple(v.Direction),tuple(v.XDirection))
assert len(p)==2
wymiary(v,p)
from rt_przekroje_cad import kontekst_przekroju
from rt_kieszenie import planuj_glebokosc_przekroju
sek=doc.addObject('TechDraw::DrawViewSection','Przekroj')
page.addView(sek)
sek.Source=[obj];sek.BaseView=v
sek.SectionNormal=(0,1,0);sek.XDirection=(0,0,-1);sek.SectionOrigin=c
print(sek.getEnumerationsOfProperty('SectionDirection'))
if 'Aligned' in sek.getEnumerationsOfProperty('SectionDirection'): sek.SectionDirection='Aligned'
sek.ScaleType='Custom';sek.Scale=2
for i in range(90):
 doc.recompute();app.processEvents();time.sleep(.02)
print(sek.State,sek.Direction,sek.SectionNormal)
geo={}
kontekst_przekroju(sek,{},geo)
p=planuj_glebokosc_przekroju('Baza',ks,geo['widoczne'],geo['przeciecie'],geo['centrum'],geo['n'],geo['x'])
assert len(p)==1
wymiary(sek,p)
print(pn.raport(page))
assert pn.sprawdz(page)==['Brak widoku graficznego do kontroli grubości linii.'],pn.sprawdz(page)
t.EditableTexts=dict(t.EditableTexts,Skala="1:5")
assert any("Rozbieżność" in x for x in pn.sprawdz(page))
g.ProjectionType="Third Angle"
assert z_arkusza(page)=='A'
assert any("symbolowi" in x for x in pn.sprawdz(page))
App.closeDocument(doc.Name)
tmp.cleanup()
