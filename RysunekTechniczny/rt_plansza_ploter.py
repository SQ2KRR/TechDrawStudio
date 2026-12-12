"""Prezentacja 1989 — wspólny HLR i maski przekrojów, jednośladowe liternictwo.
Nie jest dokumentacją wykonawczą ani emulacją określonego urządzenia HP-GL.
Wszystkie szerokości pisaków są podane w mm arkusza, niezależnie od skali figury.
"""
from xml.sax.saxutils import escape
from rt_ploter1989 import Ploter
from rt_warsztat_epoki import PROFILY, kreska_svg
from rt_kompozycja_epoki import kompozycja_wspolna
from rt_kreskowanie_przekroju import kreskuj
from rt_podpis_figury import podpisy, za_waski
from rt_opis_historyczny import uklad_bloku

PROFIL = PROFILY['1989']
# Rozmiar em: 0,7 em odpowiada fizycznej wysokości wersalików.
ROLE = {'naglowek': (5/.7, 3.5/.7, .25), 'figura': (3.5/.7, 2.5/.7, .18),
        'dane': (3.5/.7, 2.5/.7, .18), 'metadane': (3.5/.7, 2.5/.7, .18),
        'podpis': (3.5/.7, 2.5/.7, .18)}

class TypografiaPlotera:
    def __init__(self):
        self.ploter = Ploter()

    def renderuj(self, styl, rola, tekst, x_mm, y_mm, *, kolor=PROFIL.tusz,
                 wyrownanie='left', limit_mm=None, rozmiar_mm=None, minimum_mm=None):
        if styl != '1989': raise ValueError('Typografia jest przeznaczona wyłącznie dla Plotera 1989.')
        roz, mini, grubosc = ROLE[rola]
        return self.ploter.renderuj(tekst,x_mm,y_mm,rozmiar_mm=roz if rozmiar_mm is None else rozmiar_mm,
            minimum_mm=mini if minimum_mm is None else minimum_mm,limit_mm=limit_mm,
            wyrownanie=wyrownanie,kolor=kolor,grubosc_mm=grubosc,rola=rola)


def plansza(widoki, tytul, autor='', pion=False, format_arkusza='A3', opis_techniczny=()):
    # Walidacja wspólnego modelu widoku; import wewnętrzny zapobiega cyklowi.
    from rt_plansza_historyczna import _sprawdz
    _sprawdz(widoki)
    if format_arkusza not in ('A4','A3'): raise ValueError('Wymagany format A4 lub A3.')
    a,b=(420,297) if format_arkusza=='A3' else (297,210)
    if pion: a,b=b,a
    t=TypografiaPlotera(); out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{a}mm" height="{b}mm" viewBox="0 0 {a} {b}" data-studio-profil="1989">',
        f'<rect id="papier-planszy" width="{a}" height="{b}" fill="{PROFIL.papier}"/>']
    # Ramka prezentacyjna i tabliczka, nie deklaracja zgodności normowej.
    m=7.; gap=4.; g=10.; szer=a-2*g; top=18.; dol=32.
    def kreska(p, rola='pomocnicza'):
        out.append(kreska_svg(p,PROFIL,rola))
    def tekst(rola,s,x,y,limit,anchor='left',**kw):
        w=t.renderuj('1989',rola,str(s),x,y,limit_mm=limit,wyrownanie=anchor,**kw)
        out.append(w.svg); return w
    def pole(rola,s,x,y,limit,anchor='left'):
        """Zachowuje pełny tekst również przy skróconej etykiecie."""
        s=str(s).strip() or 'Nie podano'
        try: return tekst(rola,s,x,y,limit,anchor)
        except ValueError as e:
            if not za_waski(e): raise
        slowa=s.split()
        for i in range(len(slowa)-1,0,-1):
            try:
                w=t.renderuj('1989',rola,' '.join(slowa[:i])+'...',x,y,limit_mm=limit,wyrownanie=anchor)
            except ValueError as e:
                if not za_waski(e): raise
                continue
            out.append(f'<g data-rola="podpis-skrocony"><title>{escape(s)}</title>{w.svg}</g>'); return w
        w=t.renderuj('1989',rola,'...',x,y,limit_mm=limit,wyrownanie=anchor)
        out.append(f'<g data-rola="podpis-skrocony"><title>{escape(s)}</title>{w.svg}</g>'); return w
    kreska(((m,m),(a-m,m),(a-m,b-m),(m,b-m),(m,m)),'kontur')
    tekst('metadane','PLOTER 1989',g,14,szer*.50)
    tekst('metadane',format_arkusza,a-g,14,szer*.20,'right')
    linie,rezerwa,kol=uklad_bloku(opis_techniczny,'1989',t,szer,gap)
    if rezerwa>(b-top-dol)*.42: raise ValueError('Opis nie mieści się na planszy; wybierz A3 lub podziel arkusz.')
    wys=b-top-dol-rezerwa
    granice=[]
    for w in widoki:
        xs,ys=zip(*(p for k in w.kreski for p in k)); granice.append((min(xs),max(xs),min(ys),max(ys)))
    komorki,s=kompozycja_wspolna([(max(x1-x0,1e-9),max(y1-y0,1e-9)) for x0,x1,y0,y1 in granice],(g,top,szer,wys),gap,3.,8.,'1989')
    for i,(w,(x,y,cw,ch),(x0,x1,y0,y1)) in enumerate(zip(widoki,komorki,granice,strict=True),1):
        cx=x+cw/2; cy=y+(ch-8)/2
        def papier(k): return tuple((cx+(u-(x0+x1)/2)*s,cy-(v-(y0+y1)/2)*s) for u,v in k)
        out.append(f'<g id="figura-{i}" data-studio-skala="{s:.12g}"><title>{escape(w.nazwa)}</title>')
        if not w.izometria and not (w.przekroj or w.przekroj_niepotwierdzony):
            for k in w.ukryte:
                if all(x0-1e-6<=u<=x1+1e-6 and y0-1e-6<=v<=y1+1e-6 for u,v in k): kreska(papier(k),'niewidoczna')
        if w.przekroj:
            for k in kreskuj(w.przekroj,PROFIL.kreskowanie_mm/s,.16/s): kreska(papier(k),'przekroj')
        elif w.przekroj_niepotwierdzony:
            out.append('<desc>Nie potwierdzono pola przekroju — pominięto kreskowanie.</desc>')
        kontury=set(w.kontury)
        for j,k in enumerate(w.kreski): kreska(papier(k),'kontur' if j in kontury else 'widoczna')
        out.append('</g>')
        def miesci(napis):
            try: tekst('figura',napis,cx,y+ch-1.6,cw-6,'center')
            except ValueError as e:
                if za_waski(e): return False
                raise
            return True
        p=len(out); pelny,skrot=podpisy('Rzut',i,w.nazwa,miesci)
        if pelny!=skrot:
            out.insert(p,f'<g data-rola="podpis-skrocony"><title>{escape(pelny)}</title>');out.append('</g>')
    if linie:
        poczatek=b-dol-rezerwa
        kreska(((g,poczatek+1),(a-g,poczatek+1)))
        tekst('metadane','Opis techniczny',g,poczatek+5,szer)
        for k,r,w in linie: tekst('dane',w,g+k*(kol+gap),poczatek+5+(r+1)*3.8*1.35,kol,rozmiar_mm=3.8,minimum_mm=3.8)
    # Tabliczka zawiera wyłącznie dane przekazane z arkusza. Nie tworzy podpisu
    # zatwierdzającego, materiału, skali, normy ani daty historycznej.
    y=b-27.; podzial=a*.66
    kreska(((m,y),(a-m,y)),'kontur'); kreska(((podzial,y),(podzial,b-m)))
    kreska(((m,y+10),(a-m,y+10)))
    pole('naglowek',tytul or 'Studium modelu',g,y+7,podzial-g-3)
    tekst('metadane','Prezentacja CAD',podzial+3,y+7,a-g-podzial-3)
    pole('podpis',autor or 'Autor: nie podano',g,b-10,podzial-g-3)
    tekst('metadane','Bez skali',podzial+3,b-10,a-g-podzial-3)
    out.append('</svg>'); return '\n'.join(out)
