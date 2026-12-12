"""Autorskie szablony warsztatowe. Style historyczne są inspiracjami, nie rekonstrukcjami norm."""
from pathlib import Path
from xml.sax.saxutils import escape
from rt_uklad import FORMATY, STYLE, TAB_H, TAB_W
from rt_style import PROFILE, kolor_papieru
NAZWY={k: p.nazwa for k,p in PROFILE.items()}
POLA={'Nazwa':'Nazwa części','Numer':'Numer rysunku','Material':'Materiał / gatunek','Skala':'Skala','Format':'Format','Autor':'Opracował','Data':'Data','Rewizja':'Rewizja','Arkusz':'Arkusz','Tolerancje':'Tolerancje ogólne','Technologia':'Technologia'}

POLA_EN={'Nazwa':'Part name','Numer':'Drawing number','Material':'Material / grade','Skala':'Scale','Format':'Size','Autor':'Drawn by','Data':'Date','Rewizja':'Revision','Arkusz':'Sheet','Tolerancje':'General tolerances','Technologia':'Process'}

RZUT='rzutowanie'
TABLICZKI={'standard':'Standardowa','prosta':'Uproszczona','rozszerzona':'Rozszerzona'}
from rt_gost_pl import POLA_DODATKOWE


def pola_stylu(styl):
    return {**POLA, **POLA_DODATKOWE} if styl == "gost" else dict(POLA)


def nazwa_szablonu(nazwa, styl, pion, tabliczka='standard'):
    if nazwa not in FORMATY or styl not in STYLE or tabliczka not in TABLICZKI:
        raise ValueError('Nieznany format, styl lub tabliczka.')
    rdzen=f'{nazwa}_{styl}_{"P" if pion else "L"}'
    return rdzen+('' if tabliczka=='standard' else '_'+tabliczka)+'.svg'


def rozpoznaj_szablon(sciezka):
    czesci=Path(sciezka).stem.split('_')
    if len(czesci)==3: czesci.append('standard')
    if len(czesci)!=4 or czesci[0] not in FORMATY or czesci[1] not in STYLE or czesci[2] not in ('L','P') or czesci[3] not in TABLICZKI:
        raise ValueError('Nie rozpoznano szablonu dodatku.')
    return czesci



def symbol_rzutowania(x,y,szer,wys,h=3.0,metoda='E') :
    """Symbol metody pierwszego kąta (PN-EN ISO 5456-2) w komórce tabliczki.

    Stożek ścięty: z lewej rzut z przodu (węższy koniec z lewej), z prawej widok od
    lewej strony – dwa okręgi, bo w metodzie E widok z lewej leży po prawej.
    Proporcje: duży koniec i duży okrąg 2h, mały h; nie jest to wymiarowany wzór normy.
    """
    sx=x+(szer-5*h)/2; sy=y+wys/2
    from rt_rzutowanie import znak
    kx=sx+4*h
    if znak(metoda)<0: kx,sx=sx+h,sx+3*h
    linia='fill="none" stroke="black" stroke-width="0.35"'
    osie='fill="none" stroke="black" stroke-width="0.18" stroke-dasharray="2,0.5,0.3,0.5"'
    return [f'<rect x="{x}" y="{y}" width="{szer}" height="{wys}" fill="none" stroke="black" stroke-width="0.25"/>',
            f'<path d="M{sx:g} {sy-h/2:g} L{sx+2*h:g} {sy-h:g} L{sx+2*h:g} {sy+h:g} L{sx:g} {sy+h/2:g} Z" {linia}/>',
            f'<circle cx="{kx:g}" cy="{sy:g}" r="{h:g}" {linia}/>',
            f'<circle cx="{kx:g}" cy="{sy:g}" r="{h/2:g}" {linia}/>',
            f'<path d="M{sx-0.6:g} {sy:g} H{sx+2*h+0.6:g} M{kx-h-0.6:g} {sy:g} H{kx+h+0.6:g} M{kx:g} {sy-h-0.6:g} V{sy+h+0.6:g}" {osie}/>']


def svg(nazwa,styl,pion=False,postarzenie=100,tabliczka="standard",ramka="auto",metoda='E',*,kontrola_pn=False,jezyk_tabliczki='pl'):
    if jezyk_tabliczki not in ('pl','en') or (jezyk_tabliczki=='en' and (kontrola_pn or styl not in ('iso','warsztat'))):
        raise ValueError('Niedozwolony język tabliczki dla tego profilu.')
    if kontrola_pn and (styl!='iso' or ramka!='techniczna' or metoda!='E' or tabliczka!='standard' or (nazwa=='A3' and pion)):
        raise ValueError('Niedozwolony układ kontrolowanego arkusza PN-EN.')
    from rt_ramki import oprawa, rodzaj
    w,h=FORMATY[nazwa]; w,h=(h,w) if pion else (w,h)
    l,r,t,b=STYLE[styl]; x=w-r-TAB_W; y=h-b-TAB_H
    profil=PROFILE[styl]; czcionka=profil.pismo; kursywa='italic' if profil.kursywa else 'normal'
    # Zachowanie wyglądu istniejących pięciu szablonów; nowa estetyka tylko dla nowych stylów.
    papier=kolor_papieru(styl,postarzenie) if styl in ('leonardo','tesla') else 'none'
    etykiety=dict(POLA_EN if jezyk_tabliczki=='en' else POLA)
    if styl=='lwow': etykiety.update(Material='Materjał',Skala='Podziałka',Autor='Kreślił')
    if styl=='1955': etykiety.update(Autor='Kreślił')
    if styl=='1980': etykiety.update(Autor='Rysował')
    elementy=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:freecad="http://www.freecadweb.org/wiki/index.php?title=Svg_Namespace" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">',
        f'<rect x="{l}" y="{t}" width="{w-l-r}" height="{h-t-b}" fill="{papier}" stroke="black" stroke-width="0.5"/>']
    if styl == "lwow1931":
        from rt_lwow_1931 import tabliczka as lwow_tabliczka, SZEROKOSC, WYSOKOSC
        elementy[1] = elementy[1].replace('stroke-width="0.5"', 'stroke-width="0.7"')  # gruba ramka tuszem, jak w podręczniku 1931
        return "\n".join([*elementy, *lwow_tabliczka(w-r-SZEROKOSC,h-b-WYSOKOSC), "</svg>"]) + "\n"
    if styl == "gost":
        from rt_gost_pl import tabliczka as gost_tabliczka, dodatki, SZEROKOSC, WYSOKOSC, GRUBA
        elementy[1] = elementy[1].replace('stroke-width="0.5"', f'stroke-width="{GRUBA:g}"')
        return "\n".join([*elementy, *gost_tabliczka(w-r-SZEROKOSC,h-b-WYSOKOSC), *dodatki(w,h,nazwa), "</svg>"]) + "\n"
    if styl in ("iso","warsztat"):
        grubosc=.7 if rodzaj(styl,ramka) in ("gruba","techniczna") else .5
        elementy[1]=elementy[1].replace('stroke-width="0.5"',f'stroke-width="{grubosc:g}"')
        elementy.append(oprawa(w,h,(l,r,t,b),styl,ramka,kontrola_pn=kontrola_pn))
    def pole(k,xx,yy,szer,wys,duze=False):
        et=2.3 if styl in ("iso","warsztat") else 2.1
        wartosc=(4.0 if duze and wys>=10 else 3.2) if styl in ("iso","warsztat") else (3.5 if duze else 2.8)
        elementy.append(f'<rect x="{xx}" y="{yy}" width="{szer}" height="{wys}" fill="none" stroke="black" stroke-width="0.25"/>')
        elementy.append(f'<text x="{xx+1.5}" y="{yy+2.7}" font-family="{czcionka}" font-size="{et:g}">{escape(etykiety[k])}</text>')
        elementy.append(f'<text x="{xx+1.5}" y="{yy+wys-1.6}" font-family="{czcionka}" font-style="{kursywa}" font-size="{wartosc:g}" freecad:editable="{k}"><tspan>—</tspan></text>')
    uklady={
        'standard': [(10,[('Nazwa',110),('Numer',70)]),(8,[('Material',90),(RZUT,20),('Skala',28),('Format',18),('Arkusz',24)]),(8,[('Tolerancje',110),('Technologia',70)]),(8,[('Autor',90),('Data',55),('Rewizja',35)])],
        'prosta': [(10,[('Nazwa',120),('Numer',60)]),(8,[('Material',80),('Skala',28),('Format',20),('Arkusz',32),(RZUT,20)]),(8,[('Autor',75),('Data',65),('Rewizja',40)]),(8,[('Tolerancje',90),('Technologia',90)])],
        'rozszerzona': [(8,[('Nazwa',100),('Numer',55),('Rewizja',25)]),(8,[('Material',110),('Skala',30),('Format',20),('Arkusz',20)]),(10,[('Tolerancje',65),('Technologia',115)]),(8,[('Autor',90),('Data',70),(RZUT,20)])]
    }
    if kontrola_pn:
        from rt_pn import POLA_PN
        etykiety.update(POLA_PN)
        uklady['standard']=[
            (9,[('Nazwa',98),('Numer',57),('Rewizja',25)]),
            (8,[('Material',60),(RZUT,20),('Skala',25),('Format',17),('Arkusz',20),('Data',38)]),
            (8,[('Tolerancje',60),('Technologia',55),('RodzajDokumentu',65)]),
            (9,[('Wlasciciel',70),('Autor',55),('Zatwierdzil',55)])]
    yy=y
    for wys,kol in uklady[tabliczka]:
        xx=x
        for k,szer in kol:
            if k==RZUT: elementy.extend(symbol_rzutowania(xx,yy,szer,wys,metoda=metoda))
            else: pole(k,xx,yy,szer,wys,k in ('Nazwa','Numer'))
            xx+=szer
        yy+=wys
    elementy.append('</svg>')
    wynik='\n'.join(elementy)+'\n'
    if styl in ('leonardo','tesla'):
        wynik=wynik.replace('stroke="black"',f'stroke="{profil.atrament}"').replace('<text ',f'<text fill="{profil.atrament}" ')
    return wynik

def generuj(katalog):
    katalog=Path(katalog); katalog.mkdir(exist_ok=True)
    for nazwa in FORMATY:
        for styl in STYLE:
            for pion in (False,True):
                for tabliczka in TABLICZKI:
                    (katalog/nazwa_szablonu(nazwa,styl,pion,tabliczka)).write_text(svg(nazwa,styl,pion,tabliczka=tabliczka),encoding='utf-8')

if __name__=='__main__': generuj(Path(__file__).parent/'szablony')
