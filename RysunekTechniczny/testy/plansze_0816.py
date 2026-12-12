"""Regresje tekstu i przypisań technologicznych (bez FreeCAD/OCCT)."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_pioro_epoki import PioroEpoki
from rt_typografia_edison import TypografiaEdisona
from rt_scena_epoki import Figura,Sciana,Cecha
from rt_cechy_planszy import oznacz_figury
from rt_plansza_epoki import plansza,Opcje,Plansza,Liternictwo
from rt_opis_historyczny import powierzchnie
from rt_dane_gwintow import metryczny,napis_operacji
from types import SimpleNamespace
import json


def figura():
    return Figura('Przód','rzut',(((0,0),(20,0),(20,10),(0,10),(0,0)),),('zarys',),
                  sciany={0:Sciana(0,'walec',cecha=0),1:Sciana(1,'walec',cecha=0)},
                  cechy={0:Cecha(0,'czop Ø40',10)},sciany_zrodla={0:(0,3),1:(0,7)})

class Plansze(unittest.TestCase):
    def test_znaki_wszystkie_kroje(self):
        p=PioroEpoki()
        for k in p.dane['kroje']:
            with self.subTest(k=k):
                w=p.renderuj(k,'‘Próba’ “M3” `´\u00a0Ø2,5\u202fmm',0,0)
                ET.fromstring(w.svg)
                self.assertIn('Ø2,5',w.svg)
    def test_edison_wszystkie_role(self):
        p=TypografiaEdisona()
        from rt_typografia_edison import ROLE
        for k in ROLE:
            with self.subTest(k=k):
                ET.fromstring(p.renderuj('edison',k,'‘M3’ “Ø2,5”\u00a0mm',0,0).svg)
    def test_znak_nieznany_diagnostyka(self):
        with self.assertRaisesRegex(ValueError,'U\\+2603'):
            PioroEpoki().renderuj('tesla_druk_proba','☃',0,0)
    def test_zmiana_stylu(self):
        f=figura(); f.sciany={}; f.cechy={}
        d={'Nazwa':'Pokrętło ‘A’ — 40\u00a0mm', 'Autor':'Jan Kowalski', '_technologia':('Gwint M3 × 0,5 – 6H.', 'Moletowanie RGE Face4, p=0,8 mm.')}
        for styl in ('leonardo','edison','tesla'):
            with self.subTest(styl=styl):
                w=plansza([f],styl,d,Opcje(format='A3',pion=styl!='leonardo',faktura=0,podglad=True,swiatlocien=False,lustro=False))
                root=ET.fromstring(w.svg); self.assertIn('Gwint M3',root.find('{http://www.w3.org/2000/svg}desc').text)
                self.assertIn('Moletowanie RGE',w.svg)
                self.assertTrue(any('Gwint M3' in u for u in w.uwagi))
                # Nie tylko desc: widoczne napisy wektorowe zawierają dane.
                etykiety=[e.get('aria-label','') for e in root.iter()]
                self.assertTrue(any('Gwint M3' in x for x in etykiety),etykiety)
    def test_przypisanie_konkretnej_sciany(self):
        f=figura(); w=oznacz_figury([f],{(0,3):'Moletowanie RGE Face4'})[0]
        self.assertNotEqual(w.sciany[0].cecha,w.sciany[1].cecha)
        self.assertEqual(w.cechy[w.sciany[0].cecha].opis,'Moletowanie RGE Face4')
        self.assertEqual(f.sciany[0].cecha,0)
        self.assertEqual(w.cechy[w.sciany[1].cecha].opis,'czop Ø40')
    def test_przekroj_i_niezgodne_zrodlo(self):
        f=figura(); f.rola='przekroj'; self.assertIs(oznacz_figury([f],{(0,3):'Gwint M3'})[0],f)
        f.rola='rzut'; f.zrodlo=('D','A'); self.assertIs(oznacz_figury([f],{(0,3):'Gwint M3'},zrodlo=('D','B'))[0],f)
    def test_metadane_surface(self):
        r=SimpleNamespace(Nieaktualny=False,Aktywny=True,ScianyJSON=json.dumps({'Face4':{'parametry':{'wzor':'molet_rge','kierunek':'wypukly','podzialka':.8,'amplituda':.2}}}))
        t=' '.join(powierzchnie(r)); self.assertIn('Face4',t); self.assertIn('RGE',t); self.assertIn('0,8 mm',t); self.assertIn('0,2 mm',t)
    def test_nominalny_gwint(self):
        o=SimpleNamespace(TypeId='PartDesign::Hole',Threaded=True,ThreadType='ISOMetricProfile',State=[],ThreadSize='M3 x 0.5',ThreadDirection='Right',ThreadClass='6H',Name='Hole',Label='Otwór')
        self.assertEqual(napis_operacji(metryczny(o))[0],'M3 × 0,5 – 6H'); o.Threaded=False; self.assertIsNone(metryczny(o))
    def test_odczyt_metadanych_modelu_bez_arkusza(self):
        from unittest.mock import patch
        from rt_cechy_planszy import opisy_i_sciany
        doc=SimpleNamespace(Name='D',Label='Pokrętło moletowane')
        src=SimpleNamespace(Name='Body',Label='Pokrętło',Document=doc,Group=[],OutList=[],Shape=SimpleNamespace(Faces=[None]*4))
        o=SimpleNamespace(TypeId='PartDesign::Hole',Threaded=True,ThreadType='ISOMetricProfile',State=[],ThreadSize='M3 x 0.5',ThreadDirection='Right',ThreadClass='6H',Name='Hole',Label='Otwór',Document=doc,Group=[],OutList=[])
        src.Group=[o]
        r=SimpleNamespace(Name='Relief',Label='Surface',Document=doc,TypeId='Mesh::FeaturePython',Zrodlo=src,Nieaktualny=False,Aktywny=True,WersjaSurfaceStudio='1.0',PodpisZrodla='test',ScianyJSON=json.dumps({'Face4':{'parametry':{'wzor':'molet_rge','kierunek':'wypukly','podzialka':.8,'amplituda':.2}}}))
        r.PropertiesList=['Zrodlo','ScianyJSON','WersjaSurfaceStudio','PodpisZrodla','Nieaktualny']
        doc.Objects=[src,o,r]; doc.getObject=lambda n:o if n=='Hole' else None
        b=SimpleNamespace(zrodlo=lambda x:x,ksztalt_globalny=lambda x:x.Shape,ten_sam=lambda x,y:x is y)
        with patch.dict(sys.modules,{'rt_bryla':b}):
            tekst, mapa=opisy_i_sciany([src],tylko_opisy=True)
            self.assertIn('Gwint M3',' '.join(tekst)); self.assertIn('Face4',' '.join(tekst)); self.assertEqual(mapa,{})
            doc.Objects=[src,o]; tekst,_=opisy_i_sciany([src],tylko_opisy=True)
            self.assertIn('Brak powiązanych metadanych',' '.join(tekst))
    def test_priorytet_cech(self):
        f=oznacz_figury([figura()],{(0,3):'Gwint M3 × 0,5'})[0]
        p=Plansza([f],'leonardo',{},Opcje(),Liternictwo());p.przygotuj_litery();self.assertEqual(p.legenda_liter[0][1],'Gwint M3 × 0,5')

if __name__=='__main__': unittest.main(verbosity=2)
