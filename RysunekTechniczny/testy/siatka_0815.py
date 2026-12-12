"""Regresje budżetu i planszy bez siatki. Dane syntetyczne, bez FreeCAD/OCCT."""
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_budzet_siatki import siatka_adaptacyjna
from rt_scena_epoki import Figura
from rt_plansza_epoki import plansza, Opcje

PUNKTY = [SimpleNamespace(x=0,y=0,z=0), SimpleNamespace(x=1,y=0,z=0), SimpleNamespace(x=0,y=1,z=0)]

class Siatka(unittest.TestCase):
    def test_pierwsza_proba(self):
        siatka,tol=siatka_adaptacyjna([1,2],.1,10,lambda f,t:(PUNKTY,[(0,1,2)]*f))
        self.assertEqual([len(x) for x in siatka],[1,2]); self.assertEqual(tol,.1)

    def test_odzysk(self):
        proby=[]
        def teseluj(f,t):
            proby.append(t)
            return PUNKTY,[(0,1,2)]*(8 if t<.2 else 3)
        siatka,tol=siatka_adaptacyjna([1,2],.1,10,teseluj)
        self.assertEqual(proby,[.1,.1,.25,.25]); self.assertEqual(tol,.25)
        self.assertEqual(sum(map(len,siatka)),6)

    def test_brak_czesciowej_siatki(self):
        def teseluj(f,t): return PUNKTY,[(0,1,2)]*(1 if f==1 else 60001)
        self.assertEqual(siatka_adaptacyjna([1,2],.1,60000,teseluj),(None,None))

    def test_blad_teselacji(self):
        def teseluj(f,t): raise RuntimeError('Błąd siatki')
        self.assertEqual(siatka_adaptacyjna([1],.1,10,teseluj),(None,None))

    def test_anulowanie(self):
        def przerwij(*_): raise InterruptedError()
        with self.assertRaises(InterruptedError):
            siatka_adaptacyjna([1],.1,10,lambda f,t:(PUNKTY,[(0,1,2)]),przerwij)

    def test_plansza_tesli_z_konturami_bez_siatki(self):
        f=Figura('Przód','rzut',(((0,0),(20,0),(20,10),(0,10),(0,0)),),('zarys',),
                 uwagi=('Przód: pominięto światłocień; zachowano rzeczywiste krawędzie HLR.',))
        f2=Figura('Izometria','izometria',(((0,0),(12,4),(20,16),(8,12),(0,0)),),('zarys',),
                  uwagi=('Izometria: pominięto światłocień.',))
        w=plansza([f,f2],'tesla',{'Nazwa':'Próba'},Opcje(format='A4',pion=True,faktura=0,podglad=True,swiatlocien=True))
        ET.fromstring(w.svg)
        self.assertEqual(w.figury,2)
        self.assertTrue(all(u in w.uwagi for u in f.uwagi+f2.uwagi))
        self.assertIn('<path',w.svg)

if __name__=='__main__': unittest.main(verbosity=2)
