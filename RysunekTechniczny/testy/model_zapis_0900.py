"""Odczyt zapisanych metadanych pokrętła, nie test geometrii OCCT.
Użycie: python testy/model_zapis_0900.py ścieżka.FCStd
Model użytkownika nie jest dystrybuowany z dodatkiem.
"""
from pathlib import Path
import sys,json,math
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_gwint_zapis import odczytaj
from rt_opis_historyczny import powierzchnie

def sprawdz(plik):
    gwinty=odczytaj(plik)
    assert (3.0,.5,2.5) in gwinty.values(),gwinty
    with ZipFile(plik) as z:
        assert z.getinfo('Document.xml').file_size<=32*1024*1024
        xml=z.read('Document.xml')
    assert b'<!DOCTYPE' not in xml and b'<!ENTITY' not in xml and b'\x00' not in xml
    for ob in ET.fromstring(xml).findall('./ObjectData/Object'):
        pola={p.get('name'):p for p in ob.findall('./Properties/Property')}
        if 'ScianyJSON' not in pola or 'OpisPowierzchniJSON' not in pola: continue
        surowe=pola['ScianyJSON'].find('String').get('value')
        d=json.loads(pola['OpisPowierzchniJSON'].find('String').get('value'))
        for w in d['sciany']:
            if w['wzor']!='molet_rge': continue
            assert d['schemat']==1 and d['jednostki']=='mm'
            p=json.loads(surowe)[w['sciana']]['parametry']
            assert p['wzor']==w['wzor'] and p['podzialka']==w['zadane']['podzialka_mm']==1.0
            assert p['amplituda']==w['zadane']['wysokosc_mm']==1.1
            a=w['zastosowane']
            assert math.isclose(a['podzialka_rzeczywista_mm'],.9984,abs_tol=1e-7)
            assert math.isclose(a['glebokosc_zeba_mm'],.4992,abs_tol=1e-7)
            assert a['liczba_zebow']==109
            o=powierzchnie(SimpleNamespace(Nieaktualny=False,Aktywny=True,ScianyJSON=surowe))
            assert any('RGE' in t for t in o),o
            print('OK: zapis Hole M3×0,5, rdzeń Ø2,5; RGE, podziałka 1 mm, zapisane parametry 0,9984 / 0,4992 mm.')
            return
    raise AssertionError('Nie znaleziono zapisanej powierzchni RGE.')

if __name__=='__main__': sprawdz(sys.argv[1])
