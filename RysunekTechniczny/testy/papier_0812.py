"""Testy podkładu w jednostkach SVG równych milimetrom papieru."""
from pathlib import Path
import sys,json,re
from xml.etree import ElementTree as ET
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_podklad import SIATKI,svg_siatki,ustawienia_papieru,ramka_strefowa
from rt_wyglad import domyslny,szablon_wlasny,Wyglad
from rt_uklad import FORMATY,STYLE,rozmiar_tabliczki


def linie(grupa):
    for e in grupa:
        if e.tag.endswith('path'):
            yield tuple(map(float,re.findall(r'-?\d+(?:\.\d+)?',e.get('d'))))


def proba():
    ile=0
    for fmt in ('A4','A3'):
        for pion in (True,False):
            a,b=FORMATY[fmt]
            if pion: a,b=b,a
            ramka=ET.fromstring(ramka_strefowa(a,b,'#223344'))
            assert len([e for e in ramka.iter('rect') if e.get('fill')=='#223344'])==8
            for typ in SIATKI:
                u=ustawienia_papieru(dict(typ=typ,posrednia='#5588aa',kartka='#ffeecc'))
                if typ!='brak':
                    g=ET.fromstring(svg_siatki(a,b,typ,(0,0,0,0),(0,0),u))
                    if typ in ('1','5','10'):
                        xs=[x for x,y,z,t in linie(g) if x==z]
                        ys=[y for x,y,z,t in linie(g) if y==t]
                        assert xs==list(range(0,a+1,int(typ)))
                        assert ys==list(range(0,b+1,int(typ)))
                        if typ=='5': assert all(e.get('stroke')=='#5588aa' for e in g)
                        if typ=='1': assert len({e.get('stroke') for e in g})==3
                for styl in ('iso','warsztat'):
                    w=replace(domyslny(styl),siatka=typ,barwy_siatki=json.dumps(u))
                    assert Wyglad.odczytaj(w.zapis())==w
                    for druk,podglad in ((False,False),(False,True),(True,False)):
                        svg=szablon_wlasny(fmt,pion,'standard',replace(w,siatka_druk=druk),podglad=podglad)
                        xml=ET.fromstring(svg)
                        grupa=xml.find(".//*[@id='rt_siatka']")
                        assert (grupa is not None)==(typ!='brak' and (druk or podglad))
                        if grupa is not None:
                            l,r,t,d=STYLE[styl]
                            tw,th=rozmiar_tabliczki(styl)
                            for x,y,z,v in linie(grupa):
                                assert l-.001<=min(x,z)<=max(x,z)<=a-r+.001
                                assert t-.001<=min(y,v)<=max(y,v)<=b-d+.001
                                assert max(x,z)<=a-r-tw+.001 or max(y,v)<=b-d-th+.001
                        ile+=1
    assert ustawienia_papieru({'sila':500,'kartka':'<xml>'})['sila']==100
    assert ustawienia_papieru({'kartka':'<xml>'})['kartka']=='#ffffff'
    print(ile,'wariantów arkusza. OK')


if __name__=='__main__':
    proba()
