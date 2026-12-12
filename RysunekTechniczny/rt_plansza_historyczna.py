"""Plansze historyczne SVG: oddzielna prezentacja rzeczywistych rzutów, nie dokument wykonawczy."""
from rt_zgodnosc import krawedzie_rzutu
from dataclasses import dataclass, replace
from math import isfinite
from random import Random
from xml.sax.saxutils import escape
from pathlib import Path
from rt_kreska_historyczna import papier_svg, odcinki_piora, odcinki_cienia_piora
from rt_kompozycja_epoki import kompozycja_wspolna
from rt_kreskowanie_przekroju import kreskuj
from rt_odnosniki_epoki import odnosnik, litery_figur, zrodlo_figury
from rt_podpis_figury import podpisy, za_waski
from rt_tusz_patentowy import TUSZ, GRUBOSCI, ODSTEP_PRZEKROJU_MM, rzadkie_cienie


@dataclass(frozen=True)
class Widok:
    nazwa: str
    kreski: tuple
    izometria: bool = False
    cienie: tuple = ()
    kontury: tuple = ()  # indeksy krawędzi HLR jawnie sklasyfikowanych jako zarys
    przekroj: tuple = ()  # trójkąty rzeczywistego przecięcia, nie cienia
    przekroj_niepotwierdzony: bool = False
    zrodlo: tuple | None = None  # dokładna tożsamość pojedynczego obiektu CAD, nie krawędzi
    ukryte: tuple = ()  # wyłącznie odczytane z natywnego widoku HLR


def _sprawdz(widoki):
    if not 1 <= len(widoki) <= 12:
        raise ValueError('Plansza obsługuje od 1 do 12 widoków.')
    n = 0
    for w in widoki:
        if not w.kreski: raise ValueError('Brak geometrii: '+w.nazwa)
        for k in (*w.kreski,*w.cienie,*w.ukryte):
            if len(k)<2 or any(len(p)!=2 or not all(isfinite(a) for a in p) for p in k):
                raise ValueError('Nieprawidłowa kreska rzutu.')
            n += len(k)
        if any(not isinstance(i,int) or not 0<=i<len(w.kreski) for i in w.kontury):
            raise ValueError('Nieprawidłowy indeks konturu HLR.')
        if len(w.przekroj)>12000 or any(len(t)!=3 or any(len(p)!=2 or not all(isfinite(a) for a in p) for p in t) for t in w.przekroj):
            raise ValueError('Nieprawidłowe pole przekroju.')
        if w.przekroj and w.przekroj_niepotwierdzony: raise ValueError('Sprzeczny stan przekroju.')
        n+=3*len(w.przekroj)
        if n>300000: raise ValueError('Za dużo punktów planszy; wybierz prostszy arkusz.')


def polacz_cienie(cienie):
    """Łączy tylko wspólne końce kolejnych odcinków. Bez wygładzania geometrii."""
    linia=[]
    for k in cienie:
        if linia and linia[-1]==k[0]: linia.extend(k[1:])
        else:
            if linia: yield tuple(linia)
            linia=list(k)
    if linia: yield tuple(linia)


def plansza(widoki, styl, tytul, autor='', pion=False, format_arkusza='A3', faktura=None, typografia=None, opis_techniczny=()):
    """Współrzędne wejściowe w mm modelu, Y w górę.
    Wszystkie figury mają wspólną skalę graficzną. Nie jest to podziałka wykonawcza.
    """
    if styl=='1989':
        from rt_plansza_ploter import plansza as plansza_ploter
        return plansza_ploter(widoki,tytul,autor,pion,format_arkusza,opis_techniczny)
    edison=styl=='edison'
    if edison:
        from rt_typografia_edison import TypografiaEdisona
        typografia=typografia if isinstance(typografia,TypografiaEdisona) else TypografiaEdisona()
    _sprawdz(widoki)
    if faktura is None: faktura=75 if styl=='leonardo' else 0
    if styl not in ('leonardo','edison','tesla') or format_arkusza not in ('A4','A3') or not 0<=faktura<=100:
        raise ValueError('Nieznane ustawienia planszy.')
    leo=styl=='leonardo'; a,b=(420,297) if format_arkusza=='A3' else (297,210)
    if pion: a,b=b,a
    tusz='#5b3820' if leo else TUSZ
    grubosci=GRUBOSCI
    odstep_przekroju=ODSTEP_PRZEKROJU_MM
    if edison:
        from rt_warsztat_epoki import PROFILY, ROLE
        p=PROFILY['edison']; g=dict(zip(ROLE,p.szerokosci_mm,strict=True))
        grubosci=dict(GRUBOSCI,zarys=g['kontur'],krawedz=g['widoczna'],przekroj=g['przekroj'],ukryta=g['niewidoczna'],odnosnik=g['odnosnik'])
        odstep_przekroju=p.kreskowanie_mm
    skala=min(a,b)/297; los=Random(1500 if leo else 1894)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{a}mm" height="{b}mm" viewBox="0 0 {a} {b}">',
         '<g id="papier-planszy" data-tryb="'+('archiwalny' if leo or faktura else 'czysty')+'">',
         *papier_svg(a,b,styl,faktura), '</g>']
    def tekst(x,y,s,roz=4,kurs=False,anchor='start',rola='notatka',limit=None):
        # Panel zawsze przekazuje typografię. Stara ścieżka pozostaje wyłącznie
        # dla zgodności z wcześniejszymi narzędziami i próbami bez Qt.
        if typografia is not None:
            wynik=typografia.renderuj(styl,rola,str(s),x,y,kolor=tusz,
                wyrownanie={'start':'left','middle':'center','end':'right'}[anchor],
                limit_mm=limit, **({'rozmiar_mm': max(6.0,roz*skala*1.35)} if rola=='naglowek' else {}))
            out.append(wynik.svg)
            return
        font='Segoe Print, URW Chancery L, cursive' if leo else 'serif'
        out.append(f'<text x="{x:.3f}" y="{y:.3f}" font-family="{font}" font-size="{roz*skala:.3f}" font-style="{"italic" if kurs else "normal"}" text-anchor="{anchor}" fill="{tusz}">{escape(str(s)[:60])}</text>')
    m=12*skala; top=32*skala; dol=20*skala
    if leo:
        tekst(m,13*skala,tytul or 'Studium konstrukcji',7,True,rola='naglowek',limit=a-2*m)
        tekst(m,21*skala,'Studium formy i budowy',3.7,True,rola='metadane',limit=a-2*m)
    else:
        tekst(a/2,11*skala,'PLANSZA KONSTRUKCYJNA',4.4,False,'middle',rola='metadane',limit=(a-2*m)*.56)
        tekst(a/2,21*skala,tytul or 'Studium konstrukcji',6.6,False,'middle',rola='naglowek',limit=a-2*m)
        tekst(a-m,11*skala,'Arkusz 1',3.2,False,'end',rola='metadane',limit=(a-2*m)*.20)
        if not edison:
            out.append(f'<path d="M{m} {25*skala}H{a-m}" stroke="{tusz}" stroke-width="{grubosci["podzial"]:.3f}"/>')
    # Kompozycja wykorzystuje faktyczne proporcje każdej figury, nie siatkę
    # równych pól. Kolejność rzutów ręcznych i numeracja pozostają zachowane.
    widoki=list(widoki)
    if leo: widoki.sort(key=lambda w:not w.izometria)
    szer=a-2*m; gap=(6 if leo else 8)*skala
    from rt_opis_historyczny import uklad_bloku
    linie, rezerwa, szer_kol = uklad_bloku(opis_techniczny, styl, typografia, szer, gap)
    if rezerwa > (b-top-dol)*.46:
        raise ValueError('Opis techniczny nie mieści się czytelnie; wybierz A3 lub mniej złożony arkusz.')
    wys=b-top-dol-rezerwa
    granice=[]
    for w in widoki:
        pts=[p for k in w.kreski for p in k]
        granice.append((min(p[0] for p in pts),max(p[0] for p in pts),min(p[1] for p in pts),max(p[1] for p in pts)))
    marg=(5 if leo else 8)*skala; opis=(10 if leo else 15)*skala
    komorki,s=kompozycja_wspolna([(max(x1-x0,1e-9),max(y1-y0,1e-9)) for x0,x1,y0,y1 in granice],(m,top,szer,wys),gap,marg,opis,styl,widoki[0].izometria)
    for i,(w,(x,y,cw,ch),(x0,x1,y0,y1),(litera,wspolne_zrodlo)) in enumerate(zip(widoki,komorki,granice,litery_figur(widoki),strict=True),1):
        if min(cw-2*marg,ch-opis-2*marg)<=0: raise ValueError('Za mało miejsca na figury.')
        cx=x+cw/2; cy=y+(ch-opis)/2
        def na_papier(k):
            return tuple((cx+(u-(x0+x1)/2)*s,cy-(v-(y0+y1)/2)*s) for u,v in k)
        def droga(k):
            return 'M'+' L'.join(f'{u:.3f},{v:.3f}' for u,v in na_papier(k))
        laczenie='round' if leo else 'miter'; koniec='round' if leo else 'butt'
        out.append(f'<g id="figura-{i}" data-studio-skala="{s:.12g}" fill="none" stroke="{tusz}" stroke-linejoin="{laczenie}" stroke-linecap="{koniec}">')
        # Cień jest ilustracją powierzchni. Kreskowanie przekroju to osobna
        # warstwa z przecięcia B-Rep, również wtedy, gdy figury mają różne skale.
        if not leo and not edison and not w.izometria and not (w.przekroj or w.przekroj_niepotwierdzony) and w.ukryte:
            # Kreski niewidoczne zachowujemy wyłącznie w granicach widocznego rzutu.
            # Nie wyprowadzamy ich z samej siatki ani nie modyfikujemy źródła.
            ukryte=[k for k in w.ukryte if all(x0-1e-6<=u<=x1+1e-6 and y0-1e-6<=v<=y1+1e-6 for u,v in k)]
            if ukryte:
                out.append(f'<g data-rola="ukryte" stroke-width="{grubosci["ukryta"]:.3f}" stroke-dasharray="2.0 1.0">')
                for k in ukryte: out.append(f'<path d="{droga(k)}"/>')
                out.append('</g>')
        if w.przekroj:
            grub=.16*skala if leo else grubosci["przekroj"]
            odstep=.85*skala if leo else odstep_przekroju
            odsuniecie=.10*skala if leo else .16
            alfa=' opacity=".83"' if leo else ''
            out.append(f'<g data-rola="przekroj" stroke-width="{grub:.3f}"{alfa}>')
            for k in kreskuj(w.przekroj,odstep/s,odsuniecie/s):
                out.append(f'<path d="{droga(k)}"/>')
            out.append('</g>')
        elif w.przekroj_niepotwierdzony:
            out.append('<desc>Nie potwierdzono pola przekroju. Kreskowanie pominięto; sprawdź arkusz wykonawczy.</desc>')
        # Patent nie łączy ilustracyjnego cienia z polem przekroju.
        cienie=tuple(polacz_cienie(w.cienie)) if leo else (
            rzadkie_cienie(w.cienie,s) if not edison and w.izometria and not (w.przekroj or w.przekroj_niepotwierdzony) else ())
        if cienie:
            grub=.15*skala if leo else grubosci["cien"]
            alfa=' opacity=".72"' if leo else ''
            out.append(f'<g data-rola="cien" stroke-width="{grub:.3f}"{alfa}>')
            for k in cienie:
                if leo:
                    for fragment,grub in odcinki_cienia_piora(k,s,skala):
                        out.append(f'<path d="{droga(fragment)}" stroke-width="{grub:.3f}"/>')
                else:
                    out.append(f'<path d="{droga(k)}"/>')
            out.append('</g>')
        kontury=set(w.kontury)
        for j,k in enumerate(w.kreski):
            zarys=j in kontury
            if leo:
                # Zmienny nacisk bez przemieszczenia osi kreski. Zarys HLR
                # można wzmocnić tylko wtedy, gdy CAD rzeczywiście go wyróżnił.
                for fragment,grub in odcinki_piora(k,s,skala,los):
                    out.append(f'<path d="{droga(fragment)}" stroke-width="{grub*(1.30 if zarys else 1):.3f}" opacity=".92"/>')
            else:
                out.append(f'<path d="{droga(k)}" stroke-width="{grubosci["zarys" if zarys else "krawedz"]:.3f}"/>')
        out.append('</g>')
        ref=None if leo or cw-2*marg<20 else odnosnik(tuple(na_papier(k) for k in w.kreski),w.kontury,(x,y,cw,ch-opis),skala,litera)
        if ref is not None:
            u,v=ref.punkt; a1,b1=ref.koniec
            poczatek_ref=len(out)
            try:
                out.append(f'<g data-rola="odnosnik-patentowy" data-krawedz="{ref.indeks}" data-zakres="{"obiekt-zrodlowy" if wspolne_zrodlo else "krawedz-figury"}"><title>{ref.litera}: {"obiekt źródłowy, zakotwiczony w widocznej krawędzi" if wspolne_zrodlo else escape(ref.rodzaj)}</title><path d="M{u:.3f},{v:.3f} L{a1:.3f},{b1:.3f}" fill="none" stroke="{tusz}" stroke-width="{grubosci["odnosnik"]:.3f}"/>')
                tekst(*ref.podpis,ref.litera,3.8,True,'middle',rola='odnosnik',limit=4.2*skala)
                out.append('</g>')
                tekst(cx,y+ch-2*skala,ref.litera+' — '+('model' if wspolne_zrodlo else ('zarys' if ref.rodzaj=='zarys HLR' else 'krawędź')),3.2,False,'middle',rola='dane',limit=cw-2*marg)
            except ValueError as blad:
                if not za_waski(blad): raise
                # Odnośnik jest opcjonalny. Nie zostawiamy osamotnionej linii
                # ani nie zaniżamy minimum pisma, gdy podpis się nie mieści.
                del out[poczatek_ref:]
        # Długie nazwy HLR nie mogą uniemożliwiać otwarcia całej planszy.
        # Zachowujemy pełną nazwę w tytule SVG; przy niedoborze miejsca
        # używamy krótkiej etykiety, nigdy zbyt małego pisma.
        def miesci_podpis(napis):
            try:
                prefiks=f'Fig. {i} — '
                if not leo and napis.startswith(prefiks) and hasattr(typografia,'podpis_figury_patentowej'):
                    # Renderer obu ról zwraca gotowy wynik albo zgłasza błąd.
                    # Nie pozostawiamy połowy podpisu przy kolejnym kandydacie.
                    try:
                        wynik=typografia.podpis_figury_patentowej(i,napis[len(prefiks):],cx,y+ch-8*skala,cw-2*marg,tusz)
                    except ValueError as blad:
                        if za_waski(blad) or str(blad)=='Nieprawidłowa szerokość pola.': return False
                        raise
                    out.append(f'<g data-rola="podpis-dwukrojowy"><title>{escape(napis)}</title>{wynik}</g>')
                else:
                    tekst(cx,y+ch-(3 if leo else 8)*skala,napis,3.8,True,'middle',rola='figura',limit=cw-2*marg)
            except ValueError as blad:
                if za_waski(blad): return False
                raise
            return True
        poczatek=len(out)
        pelny,skrot=podpisy('Studium' if leo else 'Fig.',i,w.nazwa,miesci_podpis)
        if pelny!=skrot:
            out.insert(poczatek,f'<g data-rola="podpis-skrocony"><title>{escape(pelny)}</title>')
            out.append('</g>')
    if linie:
        poczatek=b-dol-rezerwa
        out.append(f'<g id="opis-techniczny"><path d="M{m} {poczatek+1}H{a-m}" stroke="{tusz}" stroke-width=".22"/>')
        tekst(m,poczatek+5,'Opis techniczny' if leo else 'Wykończenie powierzchni',4.2,True,rola='metadane',limit=szer)
        roz=4.2 if leo else 3.8; krok=roz*1.35
        for kol,rz,wiersz in linie:
            x=m+kol*(szer_kol+gap); y=poczatek+5+(rz+1)*krok
            if typografia is None:
                out.append(f'<text x="{x}" y="{y}" font-size="{roz}" fill="{tusz}">{escape(wiersz)}</text>')
            else:
                out.append(typografia.renderuj(styl,'notatka' if leo else 'dane',wiersz,x,y,kolor=tusz,limit_mm=szer_kol,rozmiar_mm=roz,minimum_mm=roz).svg)
        out.append('</g>')
    if not leo and hasattr(typografia,'podpis_figury_patentowej'):
        tekst(m,b-16*skala,'OPRACOWANIE',3.4,rola='etykieta',limit=(a-2*m)*.45)
    tekst(m,b-11*skala,(autor.strip() if typografia is not None else autor.strip()[:70]) or 'Studium modelu',3.5,leo,rola='podpis',limit=(a-2*m)*.45)
    out.append('</svg>')
    return '\n'.join(out)


def zapisz(cel, svg):
    cel=Path(cel)
    if cel.suffix.lower()!='.svg': raise ValueError('Wymagany plik SVG.')
    # Bez nadpisywania i bez pozostawienia częściowego pliku.
    f=None
    try:
        f=cel.open('x',encoding='utf-8'); f.write(svg); f.close()
    except Exception:
        if f is not None:
            f.close(); cel.unlink(missing_ok=True)
        raise
    return str(cel)


def w_jednostkach_modelu(widok, skala):
    """Natywny HLR i jego maski są w skali widoku; dodatkowy HLR już w mm modelu.
    Dzielimy tylko raz, po potwierdzeniu maski przekroju i cieniowania.
    """
    if not isfinite(skala) or skala<=0: raise ValueError('Nieprawidłowa skala natywnego widoku.')
    if skala==1: return widok
    def przelicz(linie): return tuple(tuple((x/skala,y/skala) for x,y in l) for l in linie)
    return replace(widok,kreski=przelicz(widok.kreski),cienie=przelicz(widok.cienie),
                   przekroj=przelicz(widok.przekroj),ukryte=przelicz(widok.ukryte))


def z_arkusza(page, styl='leonardo'):
    """Używa gotowych natywnych rzutów HLR; bez modyfikacji dokumentu.
    Kreskowanie materiału i wymiary pozostają na źródłowym arkuszu.
    """
    from rt_wskaznik import widoki_strony
    wynik=[]; liczba=0
    for v in widoki_strony(page):
        if any(s in v.State for s in ('Touched','Invalid','Error')):
            raise ValueError('Przelicz najpierw widok '+v.Label)
        kreski=[]
        for e in krawedzie_rzutu(v.getVisibleEdges):
            # Próbkowanie wyłącznie do prezentacji. Nigdy nie służy do pomiaru.
            if e.Length<=1e-9: continue
            punkty=tuple((float(p.x),float(p.y)) for p in e.discretize(Deflection=.025))
            if len(punkty)<2: raise ValueError('Nie odczytano krawędzi '+v.Label)
            liczba+=len(punkty)
            if liczba>300000: raise ValueError('Za dużo punktów planszy.')
            kreski.append(punkty)
        izometria=bool(getattr(v,'RTIzometria',False))
        cienie=()
        if izometria and styl not in ('edison','1989'):
            from rt_cieniowanie_historyczne import z_widoku
            try: cienie=z_widoku(v,kreski,styl=styl)
            except Exception as blad:
                import FreeCAD as App
                App.Console.PrintWarning('Plansza: pominięto cieniowanie '+str(v.Label)+': '+str(blad)+'\n')
        przekroj=(); niepotwierdzony=False
        if getattr(v,'TypeId','')=='TechDraw::DrawViewSection':
            from rt_kreskowanie_przekroju import z_przekroju
            try: przekroj=z_przekroju(v,kreski)
            except Exception as blad:
                import FreeCAD as App
                App.Console.PrintWarning('Plansza: brak potwierdzonego kreskowania '+str(v.Label)+': '+str(blad)+'\n')
                niepotwierdzony=True
        ukryte=()
        if styl in ('tesla','1989') and not izometria and not (przekroj or niepotwierdzony) and getattr(v,'HardHidden',False):
            odczytaj=getattr(v,'getHiddenEdges',None)
            if odczytaj is not None:
                try:
                    u=[]; n=0
                    for e in odczytaj(True):
                        if e.Length<=1e-9: continue
                        k=tuple((float(p.x),float(p.y)) for p in e.discretize(Deflection=.025))
                        if len(k)<2 or any(not isfinite(q) for p in k for q in p):
                            raise ValueError('Nieprawidłowa ukryta krawędź.')
                        n+=len(k)
                        if liczba+n>300000: raise ValueError('Przekroczono budżet ukrytych krawędzi.')
                        u.append(k)
                    ukryte=tuple(u); liczba+=n
                except (ValueError,RuntimeError,TypeError,AttributeError) as blad:
                    import FreeCAD as App
                    App.Console.PrintWarning('Plansza: pominięto ukryte krawędzie '+str(v.Label)+': '+str(blad)+'\n')
        widok=Widok(str(v.Label),tuple(kreski),izometria,cienie,przekroj=przekroj,przekroj_niepotwierdzony=niepotwierdzony,zrodlo=zrodlo_figury(v),ukryte=ukryte)
        wynik.append(w_jednostkach_modelu(widok,float(v.getScale())))
    _sprawdz(wynik)
    return wynik


def miniatura(styl, typografia=None, *, faktura=None):
    """Przykład syntetyczny, tylko do podglądu układu i stylu."""
    from math import cos,sin,pi
    def okrag(r): return tuple((r*cos(i*pi/32),r*sin(i*pi/32)) for i in range(65))
    widoki=[Widok('Przód',(okrag(20),okrag(10),okrag(4))),
            Widok('Bok',(((0,0),(40,0),(40,18),(0,18),(0,0)),)),
            Widok('Studium',(((0,0),(20,9),(38,0),(18,-9),(0,0),(0,18),(20,27),(38,18),(38,0)),((0,18),(18,9),(38,18),(20,27)),((18,-9),(18,9))),True)]
    return plansza(widoki,styl,'Detal wzorcowy',pion=True,format_arkusza='A4',faktura=(65 if styl=='leonardo' else 0) if faktura is None else faktura,typografia=typografia)
