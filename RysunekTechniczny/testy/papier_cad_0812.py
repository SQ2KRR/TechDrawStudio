"""Próba wymiany szablonu i zachowania treści tabliczki bez zapisu modelu."""
import json,sys,tempfile
from pathlib import Path
import FreeCAD as App,TechDraw
katalog=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(katalog))
import rt_wyglad_cad as cad
from rt_podklad import ustawienia_papieru

with tempfile.TemporaryDirectory() as tmp:
    stary=cad.katalog_szablonow
    cad.katalog_szablonow=lambda:Path(tmp)
    doc=App.newDocument()
    try:
        page=doc.addObject('TechDraw::DrawPage','Arkusz')
        t=doc.addObject('TechDraw::DrawSVGTemplate','Szablon')
        t.Template=str(katalog/'szablony/A4_iso_L.svg')
        page.Template=t
        doc.recompute()
        pola=dict(t.EditableTexts)
        assert 'Nazwa' in pola
        pola['Nazwa']='Pokrętło'
        t.EditableTexts=pola
        doc.recompute()
        zapis=json.dumps(ustawienia_papieru(dict(posrednia='#5588aa')))
        for typ in ('5','1','brak'):
            cad.zastosuj_ramke(page,'techniczna',siatka=typ,siatka_druk=True,barwy_siatki=zapis)
            assert dict(t.EditableTexts)==pola
            assert cad.profil_arkusza(page).siatka==typ
            assert ('#5588aa' in Path(t.Template).read_text())==(typ!='brak')
        print('Zachowano',len(pola),'pól tabliczki.')
    finally:
        App.closeDocument(doc.Name)
        cad.katalog_szablonow=stary
