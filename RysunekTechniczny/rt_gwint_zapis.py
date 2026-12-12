"""Porównanie operacji Hole z ostatnim zapisem FCStd. Wyłącznie diagnostyka."""
from math import isfinite
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile


def odczytaj(plik):
    wynik = {}
    with ZipFile(plik) as z:
        if z.getinfo('Document.xml').file_size > 32*1024*1024:
            raise ValueError('Document.xml przekracza 32 MiB.')
        xml = z.read('Document.xml')
    if b'<!DOCTYPE' in xml or b'<!ENTITY' in xml or b'\x00' in xml:
        raise ValueError('Niedozwolona deklaracja XML.')
    drzewo = ET.fromstring(xml)
    otwory = {o.get('name') for o in drzewo.findall('./Objects/Object') if o.get('type')=='PartDesign::Hole'}
    for ob in drzewo.findall('./ObjectData/Object'):
        nazwa = ob.get('name')
        if nazwa not in otwory:
            continue
        pola = {p.get('name'):p for p in ob.findall('./Properties/Property')}
        if 'Threaded' not in pola or pola['Threaded'].find('Bool').get('value')!='true':
            continue
        rozmiar = pola['ThreadSize']
        lista = rozmiar.findall('./CustomEnumList/Enum')
        if not lista:
            continue
        indeks = int(rozmiar.find('Integer').get('value'))
        if not 0 <= indeks < len(lista):
            raise ValueError('Brak rozmiaru w zapisanej liście Hole.')
        m = re.fullmatch(r'M(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)', lista[indeks].get('value'))
        if not m or 'ThreadDiameter' not in pola:
            continue
        d,p = map(float,m.groups())
        rdzen = float(pola['Diameter'].find('Float').get('value'))
        nominal = float(pola['ThreadDiameter'].find('Float').get('value'))
        if all(map(isfinite,(p,d,rdzen,nominal))) and 0<p<d<=2000 and 0<rdzen<d and abs(nominal-d)<1e-6:
            wynik[nazwa] = d,p,rdzen
    return wynik


def porownaj(baza):
    from rt_dane_gwintow import metryczny
    from rt_gwint_operacji_cad import walce, dane_osi, zachowane_fragmenty
    from rt_bryla import ksztalt_globalny
    doc = baza.Document
    if not doc.FileName:
        return []
    uwagi = []
    try:
        zapis = odczytaj(doc.FileName)
        for o in getattr(baza,'Group',[]):
            if o.Name not in zapis or o.TypeId!='PartDesign::Hole':
                continue
            d,p,rdzen = zapis[o.Name]
            g = metryczny(o)
            if g and abs(g.srednica-d)<1e-6 and abs(g.skok-p)<1e-6 and abs(float(o.Diameter.Value)-rdzen)<1e-6:
                continue
            napis = f'{o.Name} — w zapisanym FCStd M{d:g} × {p:g}, otwór Ø{rdzen:g} mm'.replace('.',',')
            uwagi.append(napis+f'. Bieżące Hole pokazuje {o.ThreadSize}, Ø{o.Diameter.Value:g} mm. Sprawdź wersję FreeCAD i zmiany przed zapisem.')
            a,n = dane_osi(o)
            if zachowane_fragmenty(*(walce(ksztalt_globalny(ob),a,n,rdzen/2) for ob in (o,baza))):
                uwagi.append('Geometria potwierdza średnicę otworu z pliku. Skok wymaga potwierdzenia w operacji Hole.')
    except (OSError,OverflowError,NotImplementedError,BadZipFile,ET.ParseError,KeyError,AttributeError,RuntimeError,ValueError,TypeError) as blad:
        uwagi.append('Nie porównano gwintu z zapisem FCStd. '+str(blad))
    return uwagi
