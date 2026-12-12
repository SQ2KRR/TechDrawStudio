"""Regresje czystej geometrii papieru. Bez FreeCAD i bez imitowania HLR."""
from pathlib import Path
import sys
from itertools import product, combinations
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rt_uklad import uklad_zwarty, polozenia_rzutow, FORMATY, STYLE, rozmiar_tabliczki
from rt_rzutowanie import plan_metody
from rt_dodatkowe_widoki import obrys, miesci, miejsce
from rt_panel_model import planuj, podglad
from rt_kreator import Ustawienia
from rt_automatyka_beta8 import analizuj_z_odzyskiem
from rt_wyglad import domyslny, szablon_wlasny

ile=0
for roz,fmt,pion,metoda,lewy,gora,przekroj in product(
        [(20,40,40),(40,20,40),(100,70,30),(10,100,20),(70,10,120)],
        ('Auto','A4','A3'),(False,True),('E','A'),(False,True),(False,True),(None,'Pionowy','Poziomy')):
    w,h,d=roz
    p=uklad_zwarty(w,h,d,lewy,gora,przekroj,fmt,'iso',pion,rezerwa=22,preferuj_mniejszy=False)
    W,H=FORMATY[p['format']]; W,H=(H,W) if pion else (W,H)
    assert p['pion']==pion and (p['szerokosc'],p['wysokosc'])==(W,H)
    if fmt!='Auto': assert p['format']==fmt
    q=plan_metody(p,metoda); xy=polozenia_rzutow(q,roz,metoda); s=q['skala']; x,y=q['x'],q['y']
    r=[obrys((x,y),w*s,h*s)]
    if lewy:r.append(obrys((x+xy['Left'][0],y+xy['Left'][1]),d*s,h*s))
    if gora:r.append(obrys((x+xy['Top'][0],y+xy['Top'][1]),w*s,d*s))
    if przekroj:r.append(obrys((q['sx'],q['sy']),(d if przekroj=='Pionowy' else w)*s,(h if przekroj=='Pionowy' else d)*s))
    l,pr,t,b=STYLE['iso']; tw,th=rozmiar_tabliczki('iso')
    g=(l,W-pr,b+th,H-t)
    for i,rr in enumerate(r): assert miesci(rr,g,r[:i]),(roz,fmt,pion,metoda,lewy,gora,przekroj,r)
    ile+=1
print(ile,'wariantów obwiedni bez nakładania i poza tabliczką.')
for fmt,pion in product(('Auto','A4','A3'),(False,True)):
    u=Ustawienia(format=fmt,pion=pion); p=u.parametry_automatu(); plan=planuj((20,40,40),p)
    W,H=FORMATY[plan['format']]; W,H=(H,W) if pion else (W,H)
    xml=ET.fromstring(podglad((20,40,40),p,plan)); assert xml.get('width')==f'{W}mm' and xml.get('height')==f'{H}mm'
    for siatka in ('brak','5','1'):
        from dataclasses import replace
        wyglad=replace(domyslny('iso'),siatka=siatka,siatka_druk=True)
        xml=ET.fromstring(szablon_wlasny(plan['format'],pion,'standard',wyglad))
        assert (xml.get('width'),xml.get('height'))==(f'{W}mm',f'{H}mm')
print('6 wyborów formatu i orientacji, 18 wariantów szablonu.')
u=Ustawienia(format='Auto',pion=False,tryb_skali='reczna',skala_procent=500)
proby=[]
def odmowa(u):
    proby.append(u); raise ValueError('Nie znaleziono układu: nie mieści się')
try: analizuj_z_odzyskiem(odmowa,u)
except ValueError: pass
else: raise AssertionError('Nie zgłoszono braku miejsca')
assert proby==[u]
# Duży arkusz poziomy: wolny pas przy głównej grupie.
p=uklad_zwarty(20,40,40,True,True,'Poziomy','A3','iso',False,2,rezerwa=22)
assert p['x']>=20 and p['pion'] is False
print('Ręczna podziałka niezmieniona; regresja pokrętła — obliczeniowa.')
