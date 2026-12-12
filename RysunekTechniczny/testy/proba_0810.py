"""Próba konsolowa w osobnym procesie Pythona z modułami FreeCAD."""
import json
import sys
from pathlib import Path
import FreeCAD as App
import Mesh, Part, Sketcher, TechDraw, _PartDesign
sys.modules.setdefault('PartDesign', _PartDesign)
katalog = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(katalog))
from rt_analiza_brep import analizuj
from rt_kreator import Ustawienia
from rt_analiza_procesowa import zapis_planu, odczyt_planu
from rt_moletowanie import opis, wstaw, sprawdz
from rt_naciecia import naciecia, przeciwlegly
from rt_gwint_operacji_cad import wolne_miejsce


def odrzuca(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError('Zaakceptowano nieaktualne lub błędne dane.')


doc = App.openDocument(str(Path(sys.argv[1]).resolve()))
r = doc.SurfaceStudioRelief
s = doc.Body.Shape.copy()
assert s.isValid() and len(s.Faces)==84
k, nr, a, d, g = naciecia(s)[0]
assert nr == 5 and abs(a-.4934724)<1e-6 and abs(d-9.92527753)<1e-6 and abs(g-.7)<1e-6
assert not naciecia(Part.makeBox(20,20,5))
assert not naciecia(Part.makeBox(20,20,5).cut(Part.makeBox(10,1,7,App.Vector(2,2,-1))))
for styl, kat in [('iso',0),('warsztat',37)]:
    bryla = s.copy()
    bryla.rotate(App.Vector(),App.Vector(1,0,0),kat)
    obrot = App.Rotation(App.Vector(1,0,0),kat)
    u = Ustawienia(styl=styl,auto_papier=True)
    p,raport = analizuj({'Body':bryla},u,True)
    n,x = map(App.Vector,p['osie'])
    assert App.Vector(*przeciwlegly(n,p)).dot(x) > .99999
    assert App.Vector(*przeciwlegly(n)).dot(n) < -.99999
    assert n.dot(obrot.multVec(App.Vector(0,1,0))) > .99999
    assert (-x).dot(obrot.multVec(App.Vector(0,0,1))) > .99999
    assert p['ciecia'][0].rodzaj=='Poziomy' and abs(p['ciecia'][0].procent-50)<.01
    assert '0,70000' in raport
    dane = json.loads(json.dumps(zapis_planu(p)))
    for wersja in (dane,{k:v for k,v in dane.items() if k!='kanal_osiowy'}):
        odczyt_planu(wersja,u,automat=True)
    for zle in (dict(dane,kanal_osiowy=1),dict(dane,obce=True)):
        odrzuca(lambda: odczyt_planu(zle,u,automat=True))
    print(styl,kat,p['osie'],p['brak'])
tekst = opis(r)
assert '0,9984' in tekst[3] and '0,4992' in tekst[4]
assert wolne_miejsce((0,100,0,100),[(0,100,0,100)],(20,80,20,80),tekst) is None
page = doc.addObject('TechDraw::DrawPage','Page')
t = doc.addObject('TechDraw::DrawSVGTemplate','Template')
t.Template = str(katalog/'szablony/A4_iso_P.svg')
page.Template = t
o = wstaw(page,r,doc.Body,(65,85))
sprawdz(o)
r.Nieaktualny = True
odrzuca(lambda: sprawdz(o))
r.Nieaktualny = False
r.Aktywny = False
odrzuca(lambda: opis(r))
r.Aktywny = True
zapis = r.OpisPowierzchniJSON
for nazwa,wartosc in [('schemat',2),('jednostki','cm'),('trojkaty',1)]:
    r.OpisPowierzchniJSON = json.dumps(dict(json.loads(zapis),**{nazwa:wartosc}))
    odrzuca(lambda: opis(r))
r.OpisPowierzchniJSON = zapis
sprawdz(o)
o.Text = ['Inny opis']
odrzuca(lambda: sprawdz(o))
App.closeDocument(doc.Name)
print('OK')
