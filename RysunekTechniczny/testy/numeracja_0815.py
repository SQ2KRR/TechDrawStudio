"""Regresja numeracji dokumentów bez uruchamiania FreeCAD."""
import ast
import json
from pathlib import Path
import sys
import tempfile
import unittest

KATALOG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KATALOG))
from rt_numeracja import (kolejny, nastepny, numer_do_rysunku, potwierdz,
                          KLUCZ_NASTEPNY, KLUCZ_POPRZEDNI)
from rt_dane_tabliczki import KLUCZE_PREFERENCJI


class Preferencje:
    def __init__(self, plik):
        self.plik = plik
        self.dane = json.loads(plik.read_text()) if plik.exists() else {}

    def GetString(self, klucz, domyslna=''):
        return self.dane.get(klucz, domyslna)

    def SetString(self, klucz, wartosc):
        self.dane[klucz] = wartosc

    def zapisz(self):
        self.plik.write_text(json.dumps(self.dane))


class Numeracja(unittest.TestCase):
    def setUp(self):
        self.katalog = tempfile.TemporaryDirectory()
        self.addCleanup(self.katalog.cleanup)
        self.plik = Path(self.katalog.name) / 'preferencje.json'
        self.pref = Preferencje(self.plik)

    def test_pierwszy(self):
        self.assertEqual(nastepny(self.pref), '001')

    def test_przyrost(self):
        for a,b in [('001','002'), ('009','010'), ('099','100'), ('999','1000'),
                    ('RT-009','RT-010'), ('2026/099','2026/100'), ('0','1'), ('  A-01 ','A-02')]:
            with self.subTest(a=a): self.assertEqual(kolejny(a),b)

    def test_restart(self):
        for i in range(1, 21):
            pref = Preferencje(self.plik)
            self.assertEqual(nastepny(pref), f'{i:03d}')
            potwierdz(pref, nastepny(pref), pref.zapisz)
        self.assertEqual(nastepny(Preferencje(self.plik)), '021')

    def test_anulowanie(self):
        self.assertEqual(numer_do_rysunku(self.pref, 'RT-099'),'RT-099')
        self.assertFalse(self.plik.exists())
        self.assertEqual(nastepny(self.pref),'001')

    def test_reczna_seria(self):
        self.assertEqual(potwierdz(self.pref,'RT-099',self.pref.zapisz),'RT-100')
        self.assertEqual(nastepny(Preferencje(self.plik)),'RT-100')

    def test_reczny_tekst(self):
        potwierdz(self.pref,'RT-099',self.pref.zapisz)
        self.assertEqual(numer_do_rysunku(self.pref,'PROTOTYP'),'PROTOTYP')
        self.assertEqual(potwierdz(self.pref,'PROTOTYP',self.pref.zapisz),'RT-100')

    def test_puste(self):
        self.assertEqual(numer_do_rysunku(self.pref,'   '),'001')

    def test_migracja(self):
        self.pref.SetString(KLUCZ_POPRZEDNI,'023')
        self.assertEqual(nastepny(self.pref),'024')
        potwierdz(self.pref,'024',self.pref.zapisz)
        self.pref.SetString(KLUCZ_POPRZEDNI,'001')
        self.assertEqual(nastepny(self.pref),'025')

    def test_edycja_nie_nadpisuje(self):
        self.assertNotIn('Numer', KLUCZE_PREFERENCJI)
        self.pref.SetString(KLUCZ_NASTEPNY,'042')
        self.assertEqual(nastepny(self.pref),'042')

    def test_blad_zapisu(self):
        def blad(): raise OSError('brak dostępu')
        with self.assertRaises(OSError): potwierdz(self.pref,'001',blad)
        self.assertEqual(nastepny(self.pref),'002')
        self.assertEqual(nastepny(Preferencje(self.plik)),'001')

    def test_integracja_zrodla(self):
        # Kontrola struktury wywołań, nie test rzeczywistej transakcji FreeCAD.
        for nazwa in ('rt_polecenia.py','rt_rzuty_wykonawcze.py'):
            kod = ast.parse((KATALOG/nazwa).read_text())
            f = next(n for n in kod.body if isinstance(n,ast.FunctionDef) and n.name=='utworz')
            zatwierdzenie = next(n.lineno for n in ast.walk(f) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='commitTransaction')
            zapis = next(n.lineno for n in ast.walk(f) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='potwierdz_cad')
            self.assertLess(zatwierdzenie,zapis)
        kod = ast.parse((KATALOG/'rt_kreator_cad.py').read_text())
        wywolania = [n for n in ast.walk(kod) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='utworz']
        self.assertEqual(len(wywolania),2)
        self.assertEqual(sum(any(k.arg=='numeruj' and isinstance(k.value,ast.Constant) and k.value.value is False for k in n.keywords) for n in wywolania),1)


if __name__ == '__main__': unittest.main(verbosity=2)
