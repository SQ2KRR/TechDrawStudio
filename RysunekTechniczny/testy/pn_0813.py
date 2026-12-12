"""Sprawdzenie zapisu profilu i tabliczki na natywnych stronach TechDraw."""
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
import sys
import FreeCAD as App,TechDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rt_wyglad_cad as cad
import rt_pn as pn
from rt_kreator import Ustawienia
from rt_tabliczka import zapisz_dane, EDYTOWALNE
from rt_wyglad import Wyglad,szablon_wlasny

w=pn.profil()
assert len(set(EDYTOWALNE))==len(EDYTOWALNE)
assert Wyglad.odczytaj(w.zapis())==w
assert pn.braki(dict(Autor='Do uzupełnienia'))
for zmiana in [dict(siatka='5'),dict(siatka_druk=True),dict(metoda='A'),dict(atrament='#0000ff'),dict(ramka='zebra')]:
    try: replace(w,**zmiana)
    except ValueError: pass
    else: raise AssertionError(zmiana)
for fmt in ('Auto','A3','A4'):
    for kier in (True,False):
        u=pn.ustawienia(Ustawienia(format=fmt,pion=kier,tryb_skali='reczna'))
        assert u.tryb_skali=='zalecana' and u.pion==(fmt=='A4' and kier)
try: szablon_wlasny('A3',True,'standard',w)
except ValueError: pass
else: raise AssertionError('A3 w pionie')
with TemporaryDirectory() as tmp:
    cad.katalog_szablonow=lambda:Path(tmp)
    for fmt,kier in [('A4','P'),('A4','L'),('A3','L')]:
        doc=App.newDocument()
        try:
            page=doc.addObject('TechDraw::DrawPage','Arkusz')
            t=doc.addObject('TechDraw::DrawSVGTemplate','T')
            t.Template=str(Path(__file__).resolve().parents[1]/'szablony'/f'{fmt}_iso_{kier}.svg')
            page.Template=t
            doc.recompute()
            t.EditableTexts=dict(t.EditableTexts,Skala='1:1',Format=fmt,Arkusz='1/1')
            doc.recompute()
            cad.zastosuj_wyglad(page,w)
            assert pn.czy_pn(page) and len(t.EditableTexts)==14
            assert len(pn.braki(t.EditableTexts))==7
            zapisz_dane(page,dict(Nazwa='Płytka',Numer='PT-02',Autor='TEST',Zatwierdzil='TEST',
                Wlasciciel='TEST',RodzajDokumentu='Rysunek części',Data='2026-12-12'))
            assert pn.sprawdz(page)==['Brak grupy rzutów.','Brak natywnych wymiarów do kontroli.'],pn.sprawdz(page)
            assert len(pn.braki(dict(t.EditableTexts,Data='2026-02-29',Arkusz='4/3',Autor='Do uzupełnienia')))==3
            try: cad.zastosuj_ramke(page,'techniczna',siatka='1',siatka_druk=True)
            except ValueError: pass
            else: raise AssertionError('Zmieniono podkład.')
            assert cad.profil_arkusza(page)==w
            Path(t.Template).write_text(Path(t.Template).read_text()+'\n')
            assert any('wzorca' in x for x in pn.sprawdz(page))
            print(fmt,kier,'OK')
        finally: App.closeDocument(doc.Name)
