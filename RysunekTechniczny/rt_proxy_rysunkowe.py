"""Jawna uproszczona reprezentacja tylko do ilustracji, nie do wymiarowania.
Bez dodawania obiektów CAD i bez automatycznego usuwania drobnych cech.
"""
from hashlib import sha256
from math import isfinite
from html import escape
import re

LIMIT_WYBRANYCH_SCIAN=128
TOL_OBWIEDNI_MM=1e-5


def _podpis(s):
    dane=s.exportBrepToString()
    return sha256(dane.encode('utf8') if isinstance(dane,str) else dane).hexdigest()


def _obwiednia(s):
    b=s.optimalBoundingBox(False,False)
    v=tuple(float(getattr(b,a+k)) for a in 'XYZ' for k in ('Min','Max'))
    if not all(isfinite(x) for x in v) or any(v[i+1]<=v[i] for i in (0,2,4)):
        raise ValueError('Niepotwierdzona obwiednia modelu.')
    return v


def uprosc(ksztalt, nazwy):
    """Próbuj usunąć tylko jawnie wskazane ściany. Nie modyfikuj wejścia.
    Brak redukcji lub nieprawidłowa bryła => nie generuj fałszywego proxy.
    Wymagamy także zgodnej dokładnej obwiedni. Nie upoważnia ona do pomiarów z proxy.
    """
    nazwy=tuple(dict.fromkeys(nazwy))
    if not nazwy or len(nazwy)>LIMIT_WYBRANYCH_SCIAN: raise ValueError('Wskaż 1–128 ścian przeznaczonych do pominięcia w ilustracji.')
    if any(not re.fullmatch(r'Face[1-9][0-9]*',n) for n in nazwy): raise ValueError('Wybierz wyłącznie ściany modelu.')
    przed=_podpis(ksztalt); baza=ksztalt.copy(False); sciany=baza.Faces
    if not baza.isValid() or len(baza.Solids)!=1 or any(int(n[4:])>len(sciany) for n in nazwy): raise ValueError('Nieprawidłowa bryła lub referencja ściany.')
    wynik=baza.defeaturing([sciany[int(n[4:])-1] for n in nazwy])
    if _podpis(ksztalt)!=przed: raise RuntimeError('Kształt źródłowy uległ zmianie.')
    if wynik.isNull() or not wynik.isValid() or len(wynik.Solids)!=1 or len(wynik.Faces)>=len(sciany): raise ValueError('OCCT nie utworzył poprawnej uproszczonej bryły. Wybierz inny zakres.')
    v0,v1=float(baza.Volume),float(wynik.Volume)
    if not all(isfinite(v) and v>0 for v in (v0,v1)): raise ValueError('Niepotwierdzona objętość.')
    b0,b1=_obwiednia(baza),_obwiednia(wynik)
    if max(abs(x-y) for x,y in zip(b0,b1))>TOL_OBWIEDNI_MM:
        raise ValueError('Uproszczenie zmieniło obwiednię modelu; nie utworzono ilustracji.')
    return wynik,dict(obwiednia_przed_mm=b0,obwiednia_po_mm=b1,sciany_przed=len(sciany),sciany_po=len(wynik.Faces),objetosc_przed_mm3=v0,objetosc_po_mm3=v1,usuniete_wskazania=nazwy,podpis_zrodla=przed)


def svg(figury, tytul):
    """Jedna plansza poglądowa, 3 rzuty we wspólnej skali graficznej.
    Nie udaje arkusza normowego; nie ma podziałki ani wymiarów wykonawczych.
    """
    figury=tuple(figury)
    if not 1<=len(figury)<=3: raise ValueError('Wymagane 1–3 rzuty.')
    dane=[]
    for nazwa,linie in figury:
        linie=tuple(tuple(tuple(p) for p in l) for l in linie)
        punkty=[p for l in linie for p in l]
        if not punkty or len(punkty)>50000 or any(len(p)!=2 or not all(isfinite(v) for v in p) for p in punkty): raise ValueError('Nieprawidłowy rzut uproszczony.')
        x,y=zip(*punkty); dane.append((nazwa,linie,min(x),max(x),min(y),max(y)))
    szer=275/len(dane); s=min(min((szer-8)/max(x1-x0,1e-9),125/max(y1-y0,1e-9)) for _,_,x0,x1,y0,y1 in dane)
    w=['<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210">','<rect width="297" height="210" fill="white"/>',f'<text x="12" y="16" font-size="6" fill="#222">{escape(str(tytul)[:120])}</text>','<text x="12" y="27" font-size="4" fill="#9b251e">UPROSZCZONA ILUSTRACJA — NIE DO WYMIAROWANIA ANI PRODUKCJI</text>']
    for i,(n,linie,x0,x1,y0,y1) in enumerate(dane):
        cx=11+szer*(i+.5); cy=107
        w.append(f'<g stroke="#263b4c" stroke-width="0.25" fill="none">')
        for l in linie:
            if len(l)<2: continue
            pts=' '.join(f'{cx+(x-(x0+x1)/2)*s:.4f},{cy-(y-(y0+y1)/2)*s:.4f}' for x,y in l)
            w.append(f'<polyline points="{pts}"/>')
        w.append('</g>'); w.append(f'<text x="{cx:.4f}" y="180" font-size="4" text-anchor="middle">{escape(n)}</text>')
    w.append('<text x="12" y="198" font-size="3.5">Zachowano oryginalny model. Pominięte cechy i gabaryty wymagają osobnej kontroli.</text></svg>')
    return '\n'.join(w)


def z_wyboru(zaz):
    from rt_bryla import ksztalt_globalny
    from rt_surface import kandydat_reliefu,kontrola_reliefu,zrodlo_reliefu
    from rt_rzuty_epoki import projektuj,linie
    if len(zaz)!=1: raise ValueError('Zaznacz jeden relief Surface Studio lub ściany jednej bryły.')
    o=zaz[0].Object
    if kandydat_reliefu(o):
        z=zrodlo_reliefu(o)
        if z is o: raise ValueError('Brak źródła reliefu.')
        stan,uwagi=kontrola_reliefu(o,len(z.Shape.Faces))
        if stan in ('blokada','nieustalone') or not getattr(o,'Aktywny',True): raise ValueError('Relief wymaga kontroli: '+' '.join(uwagi))
        s=ksztalt_globalny(z); raport=dict(reprezentacja='bryła bazowa reliefu',uwagi=uwagi)
    else:
        s,raport=uprosc(ksztalt_globalny(o),zaz[0].SubElementNames)
    figury=[(n,linie(projektuj(s,k))) for n,k in (('Od +Z',(0,0,1)),('Od +X',(1,0,0)),('Od +Y',(0,1,0)))]
    from rt_dane_tabliczki import nazwa_modelu
    return svg(figury,nazwa_modelu([o])),raport
