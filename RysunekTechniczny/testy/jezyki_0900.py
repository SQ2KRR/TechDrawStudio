"""Regresje lokalizacji bez Qt i FreeCAD; wartości danych nie są tłumaczone."""
from pathlib import Path
import sys, unittest, json, itertools, string
from dataclasses import replace
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_jezyk import jezyk, ustaw, katalog, tr, KLUCZ
from rt_wyglad import Wyglad, domyslny, szablon_wlasny
from rt_szablony import TABLICZKI, POLA, POLA_EN
from rt_dane_tabliczki import brak_danych
from rt_styl_plakatu import parametry

class Pref:
    def __init__(self,dane=None): self.dane=dict(dane or {})
    def GetString(self,k,d): return self.dane.get(k,d)
    def SetString(self,k,v): self.dane[k]=v

class Jezyki(unittest.TestCase):
    def test_auto(self):
        for locale,kod in [('pl_PL','pl'),('pl-PL','pl'),('en_US','en'),('de_DE','en'),('fr_FR','en')]:
            self.assertEqual(jezyk(Pref(),locale),kod)
    def test_zapis_i_restart(self):
        p=Pref(); zapis=[]
        for kod in ('pl','en','auto')*10:
            ustaw(p,kod,lambda:zapis.append(True))
            self.assertEqual(jezyk(Pref(p.dane),'en_US'),'en' if kod=='auto' else kod)
        self.assertEqual(len(zapis),30)
        with self.assertRaises(ValueError): ustaw(p,'xx',lambda:None)
        self.assertEqual(p.dane[KLUCZ],'auto')
    def test_tlumaczenia(self):
        self.assertEqual(tr('Rysunek techniczny','en'),'Technical drawing')
        self.assertEqual(tr('Rysunek techniczny','pl'),'Rysunek techniczny')
        self.assertEqual(tr('RT-007 / stal 42CrMo4','en'),'RT-007 / stal 42CrMo4')
        self.assertEqual(tr('Nieznane, własne dane','en'),'Nieznane, własne dane')
        self.assertEqual(tr(None,'en'),None)
    def test_katalog(self):
        dane=katalog('en'); self.assertGreaterEqual(len(dane),600)
        f=string.Formatter()
        for a,b in dane.items():
            self.assertIsInstance(b,str); self.assertTrue(a.strip() and b.strip())
            try:
                x=sorted(k for _,k,_,_ in f.parse(a) if k is not None)
                y=sorted(k for _,k,_,_ in f.parse(b) if k is not None)
            except ValueError:
                continue # literał z nieparzystym nawiasem nie jest formatowany
            self.assertEqual(x,y,a)
    def test_kompatybilnosc_profilu(self):
        w=domyslny('iso'); d=json.loads(w.zapis()); d.pop('jezyk_tabliczki')
        self.assertEqual(Wyglad.odczytaj(json.dumps(d)),w)
        en=replace(w,jezyk_tabliczki='en'); self.assertEqual(Wyglad.odczytaj(en.zapis()),en)
        with self.assertRaises(ValueError): replace(w,jezyk_tabliczki='xx')
        with self.assertRaises(ValueError): replace(domyslny('gost'),jezyk_tabliczki='en')
        with self.assertRaises(ValueError): replace(w,jezyk_tabliczki='en',kontrola_pn=True)
    def test_tabliczki_24_warianty(self):
        ns='{http://www.freecadweb.org/wiki/index.php?title=Svg_Namespace}editable'
        self.assertEqual(POLA.keys(),POLA_EN.keys())
        for styl,fmt,pion,tab in itertools.product(('iso','warsztat'),('A4','A3'),(False,True),TABLICZKI):
            w=domyslny(styl); a=ET.fromstring(szablon_wlasny(fmt,pion,tab,w)); b=ET.fromstring(szablon_wlasny(fmt,pion,tab,replace(w,jezyk_tabliczki='en')))
            self.assertEqual(a.attrib,b.attrib)
            self.assertEqual([(e.tag,e.attrib) for e in a.iter()],[(e.tag,e.attrib) for e in b.iter()])
            self.assertEqual({e.get(ns) for e in a.iter() if e.get(ns)},set(POLA))
            self.assertIn('Drawing number',''.join(b.itertext()))
            self.assertIn('Numer rysunku',''.join(a.itertext()))
    def test_material(self):
        for a,b in [('stal','steel'),('miedź','copper'),('mosiądz','brass'),('aluminium','aluminum')]:
            self.assertEqual(parametry({},'sepia',a),parametry({},'sepia',b))
        for s in ('Nie ustalono','Not specified','To be completed','Do uzupełnienia'):
            self.assertTrue(brak_danych(s))

if __name__=='__main__': unittest.main()
