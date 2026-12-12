"""Opcjonalny renderer autorskiego pisma. Bez Qt, sieci i czcionek systemu.
Geometrię zasobów generuje buduj_pioro_epoki.py w czasie budowy dodatku.
"""
from pathlib import Path
import hashlib, json, math, unicodedata
from xml.etree import ElementTree as ET
from rt_typografia_planszy import Wynik, ROLE, dopasuj

ROLE_WEKTOROWE = {
    ('leonardo', r): 'leonardo_pioro' for r in ROLE['leonardo'] if r != 'dane'
}
ROLE_WEKTOROWE.update({('tesla','figura'):'tesla_figura',
                      ('tesla','notatka'):'tesla_podpis',
                      ('tesla','podpis'):'tesla_podpis',
                      ('tesla','odnosnik'):'tesla_odnosnik',
                      ('tesla','etykieta'):'tesla_etykieta'})
# amplituda odchylenia od linii bazowej i obrotu (stopnie)
NATURALNOSC = {'leonardo_pioro':(.19,1.8), 'tesla_figura':(.07,.6),
              'tesla_podpis':(.17,1.6), 'lwow_tusz':(.045,.35), 'lwow_grafit':(.11,.8),
              'tesla_odnosnik':(.035,.3), 'tesla_etykieta':(.02,.2), 'tesla_druk_proba':(0.,0.)}

class PioroEpoki:
    def __init__(self, plik=None):
        p=Path(plik) if plik else Path(__file__).with_name('fonty_historyczne')/'pioro_epoki.json'
        self.dane=json.loads(p.read_text(encoding='utf-8'))
        if self.dane['wersja'] not in (2,3,4,5,6): raise ValueError('Niezgodna wersja geometrii pisma.')
    def renderuj(self, kroj, tekst, x_mm, y_mm, *, rozmiar_mm=5., minimum_mm=3., limit_mm=None,
                 wyrownanie='left', kolor='#382b1e', rola='notatka', naturalnosc=1.):
        tekst=unicodedata.normalize('NFC',tekst)
        if any(unicodedata.category(z).startswith('C') for z in tekst):
            raise ValueError('Oczekiwano jednego wiersza tekstu.')
        if not all(math.isfinite(v) for v in (x_mm,y_mm,naturalnosc)) or not 0<=naturalnosc<=1:
            raise ValueError('Nieprawidłowa pozycja lub naturalność.')
        if wyrownanie not in ('left','center','right'): raise ValueError('Nieprawidłowe wyrównanie.')
        from rt_znaki_planszy import normalizuj, opis_braku
        znaki=self.dane['kroje'][kroj]; tekst=normalizuj(tekst,znaki); brak=set(tekst)-set(znaki)
        if brak: raise ValueError('Nieobsługiwane znaki: '+opis_braku(brak))
        # Stały wynik dla tych samych danych. Bez losowania przy każdym odświeżeniu.
        ziarno=hashlib.sha256((kroj+'\0'+tekst).encode()).digest()
        if kroj=='tesla_druk_proba' and self.dane['wersja']>=6: naturalnosc=0.
        odchylenie,obrot=NATURALNOSC[kroj]; x=0.; lewy=prawy=0.; gora=dol=0.; elementy=[]
        ligatury=self.dane.get('ligatury',{}).get(kroj,{})
        warianty=self.dane.get('warianty',{}).get(kroj,{})
        i=0
        while i<len(tekst):
            z=tekst[i]
            # Najdłuższe dopasowanie, nigdy przez spację ani znak interpunkcyjny.
            token=next((t for t in sorted(ligatury,key=len,reverse=True) if tekst.startswith(t,i)),z)
            h=hashlib.sha256(ziarno+i.to_bytes(4,'little')).digest()
            g=ligatury[token] if token!=z else (warianty[z] if z in warianty and h[4]<128*naturalnosc else znaki[z])
            if g['d']:
                r=lambda j: (h[j]/255*2-1)*naturalnosc
                dy=odchylenie*r(0); kat=obrot*r(1); sx=1+.025*r(2); sy=1+.025*r(3)
                c=math.cos(math.radians(kat)); s=math.sin(math.radians(kat))
                b=g['bbox']; punkty=[(x+c*a*sx-s*y*sy,dy+s*a*sx+c*y*sy) for a in (b[0],b[2]) for y in (b[1],b[3])]
                lewy=min(lewy,*(p[0] for p in punkty)); prawy=max(prawy,*(p[0] for p in punkty))
                gora=min(gora,*(p[1] for p in punkty)); dol=max(dol,*(p[1] for p in punkty))
                elementy.append((token,g['d'],f'matrix({c*sx:.8f} {s*sx:.8f} {-s*sy:.8f} {c*sy:.8f} {x:.8f} {dy:.8f})'))
            x+=g['advance']
            i+=len(token)
        prawy=max(prawy,x); szer=prawy-lewy
        # 10 jednostek osi wersalików = 0,7 em, zgodnie z konwencją dotychczasowych krojów.
        jednostka=.07
        roz=dopasuj(rozmiar_mm,minimum_mm,szer*jednostka,limit_mm); skala=roz*jednostka
        kotwica={'left':lewy,'center':(lewy+prawy)/2,'right':prawy}[wyrownanie]; pocz=x_mm-kotwica*skala
        g=ET.Element('g',{'aria-label':tekst,'fill':kolor,'data-studio-rola':rola,
                          'data-studio-pioro':kroj,'transform':f'translate({pocz:.8f} {y_mm:.8f}) scale({skala:.8f})'})
        ET.SubElement(g,'title').text=tekst
        for token,d,t in elementy: ET.SubElement(g,'path',{'d':d,'transform':t,'fill-rule':'evenodd','data-studio-znak':token})
        return Wynik(ET.tostring(g,encoding='unicode'),roz,szer*skala,
                     (pocz+lewy*skala,y_mm+gora*skala,szer*skala,(dol-gora)*skala),())

class TypografiaDoswiadczalna:
    """Zachowuje kontrakt TypografiaPlanszy; druk Tesli bez zmian.
    Włączyć jawnie, po odbiorze. Brak pliku jest błędem, nie cichym zastępstwem.
    """
    def __init__(self, dotychczasowa, plik=None, *, druk_autorski=False):
        self.dotychczasowa=dotychczasowa
        self.pioro=PioroEpoki(plik)
        self.druk_autorski=druk_autorski
    def renderuj(self, styl, rola, tekst, x_mm, y_mm, *, kolor='#382b1e', wyrownanie='left',
                 limit_mm=None, rozmiar_mm=None, minimum_mm=None):
        kroj=ROLE_WEKTOROWE.get((styl,rola))
        if self.druk_autorski and styl=='tesla' and rola in ('naglowek','metadane'):
            kroj='tesla_druk_proba'
        if kroj is None:
            return self.dotychczasowa.renderuj(styl,rola,tekst,x_mm,y_mm,kolor=kolor,
                    wyrownanie=wyrownanie,limit_mm=limit_mm,rozmiar_mm=rozmiar_mm,minimum_mm=minimum_mm)
        _,dom,mini=('tesla_etykieta',3.4,2.8) if rola=='etykieta' else ROLE[styl][rola]
        return self.pioro.renderuj(kroj,tekst,x_mm,y_mm,kolor=kolor,rola=rola,wyrownanie=wyrownanie,
                    limit_mm=limit_mm,rozmiar_mm=dom if rozmiar_mm is None else rozmiar_mm,
                    minimum_mm=mini if minimum_mm is None else minimum_mm)

    def podpis_figury_patentowej(self,numer,nazwa,x_mm,y_mm,limit_mm,kolor):
        """Rozdziel kaligrafię numeru figury od cienkiego opisu widoku."""
        t=f'fig. {numer}.'
        a=self.renderuj('tesla','figura',t,0,y_mm,kolor=kolor,limit_mm=limit_mm*.40)
        odstep=1.6
        b=self.renderuj('tesla','odnosnik',nazwa,0,y_mm,kolor=kolor,
                        limit_mm=limit_mm-a.szerokosc_mm-odstep)
        lewy=x_mm-(a.szerokosc_mm+odstep+b.szerokosc_mm)/2
        a=self.renderuj('tesla','figura',t,lewy,y_mm,kolor=kolor,limit_mm=limit_mm*.40)
        b=self.renderuj('tesla','odnosnik',nazwa,lewy+a.szerokosc_mm+odstep,y_mm,kolor=kolor,
                        limit_mm=limit_mm-a.szerokosc_mm-odstep)
        return a.svg+b.svg


class TypografiaTesliArchiwalna(TypografiaDoswiadczalna):
    """Autorska redakcja patentowa; wszystkie role Tesli są wektorowe."""
    redakcja_archiwalna = True

    def __init__(self, dotychczasowa=None, plik=None):
        super().__init__(dotychczasowa, plik, druk_autorski=True)

    def renderuj(self, styl, rola, tekst, x_mm, y_mm, *, kolor='#382b1e',
                 wyrownanie='left', limit_mm=None, rozmiar_mm=None, minimum_mm=None):
        if styl=='tesla' and rola=='dane':
            return self.pioro.renderuj('tesla_druk_proba',tekst,x_mm,y_mm,kolor=kolor,
                    rola=rola,wyrownanie=wyrownanie,limit_mm=limit_mm,
                    rozmiar_mm=3.5 if rozmiar_mm is None else rozmiar_mm,
                    minimum_mm=3.0 if minimum_mm is None else minimum_mm)
        return super().renderuj(styl,rola,tekst,x_mm,y_mm,kolor=kolor,
                wyrownanie=wyrownanie,limit_mm=limit_mm,rozmiar_mm=rozmiar_mm,minimum_mm=minimum_mm)
