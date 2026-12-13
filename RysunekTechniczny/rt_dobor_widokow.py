"""Deterministyczna propozycja widoków i cięć. Bez modyfikacji dokumentu.
Pokrycie osi jest warunkiem geometrycznym, nie dowodem widoczności HLR.
"""
from dataclasses import dataclass
from math import dist, isfinite
from rt_cechy import jednostkowy, prostopadly, odejmij, zaproponuj_osie
from rt_geometria import skalarny, wektorowy
from rt_otwory import os_kanoniczna
from rt_powiazania import rownolegle, RODZAJE_OTWOROW
from rt_uklad import uklad_zwarty, opis_skali
from rt_dobor_dowodowy import pokrycie_wlotow, ekspozycja_plaszczyzn
from rt_osie_klasyczne import kanal_glowny, ramki_kanalu, ciecie_kanalu, strona_bocznego_kanalu, boczne_osie_w_cieciu


@dataclass(frozen=True)
class Ciecie:
    rodzaj: str
    procent: float
    cechy: tuple


def os_obrotowa(cechy, pojedyncza):
    """Tylko pełne współosiowe walce i płaskie czoła jednej poprawnej bryły.
    Brak rozpoznania choć jednej ściany wyklucza uproszczenie zestawu rzutów.
    """
    if not pojedyncza or not cechy or len({c.zrodlo for c in cechy})!=1: return None
    walce=[c for c in cechy if c.rodzaj=='walcowa']
    if not walce or not any(c.strona=='zewnetrzna' for c in walce): return None
    a=walce[0]
    if not a.os or not a.srodek: return None
    n=os_kanoniczna(a.os)
    for c in cechy:
        if not c.os or not rownolegle(n,c.os): return None
        if c.rodzaj=='plaska': continue
        if c.rodzaj!='walcowa' or not c.pelna or not c.srodek or c.strona not in ('wewnetrzna','zewnetrzna'): return None
        d=odejmij(c.srodek,a.srodek)
        if dist(d,tuple(skalarny(d,n)*v for v in n))>1e-6: return None
    return n


def ciecia(zs,n,x,rozmiary,centrum,kanal=None):
    """Zachowuje alternatywne cięcia; liczy zespoły otworów, nie ściany.
    Preferuje głębokości i pogłębienia, następnie pokrycie innych otworów.
    """
    wewn=[z for z in zs if z.strona=='wewnetrzna' and z.stopnie]
    kl=lambda z:(z.zrodlo,tuple(s.sciana for s in z.stopnie))
    wazne={kl(z) for z in wewn if z.rodzaj!='przelotowy'}
    osiowe={kl(z) for z in wewn if z.rodzaj=='srednica_osiowa'}
    wynik=[]
    for nazwa,kier,zakres in (('Pionowy',x,rozmiary[0]),('Poziomy',wektorowy(n,x),rozmiary[1])):
        if zakres<=1e-6: continue
        pas=[z for z in wewn if abs(skalarny(z.os,kier))<=1e-7]
        for z in pas:
            t=skalarny(odejmij(z.punkt_osi,centrum),kier)
            procent=100*(.5+t/zakres)
            if not 1<=procent<=99: continue
            ks=tuple(sorted({kl(q) for q in pas if abs(skalarny(odejmij(q.punkt_osi,z.punkt_osi),kier))<=1e-6}))
            c=Ciecie(nazwa,procent,ks)
            if not any(o.rodzaj==nazwa and abs(o.procent-procent)*zakres/100<=1e-6 for o in wynik): wynik.append(c)
    # Główny kanał może zawierać stożki i przerwy po bocznym wierceniu.
    # Wybieramy płaszczyznę osi, również kiedy klasyfikacja zespołów jest niepełna.
    if kanal is not None:
        procent=ciecie_kanalu(kanal,n,x,rozmiary,centrum)
        if procent is not None:
            y=wektorowy(n,x)
            pas=tuple(sorted({kl(z) for z in wewn if abs(skalarny(z.os,y))<=1e-7 and
                              abs(skalarny(odejmij(z.punkt_osi,kanal.punkt),y))<=1e-6}))
            c=Ciecie('Poziomy',procent,pas)
            wynik=[o for o in wynik if o.rodzaj!=c.rodzaj or abs(o.procent-c.procent)*rozmiary[1]/100>1e-6]
            return [c]+sorted(wynik,key=lambda o:(-len(osiowe.intersection(o.cechy)),-len(wazne.intersection(o.cechy)),-len(o.cechy),abs(o.procent-50),o.rodzaj,o.procent))
    return sorted(wynik,key=lambda c:(-len(osiowe.intersection(c.cechy)),-len(wazne.intersection(c.cechy)),-len(c.cechy),abs(c.procent-50),c.rodzaj,c.procent))


def dno_poza_cieciem(dna,n,x,y,c,roz,ciecie):
    """Czy któreś dno kieszeni widziane w rzucie głównym leży poza płaszczyzną przekroju."""
    wlasne=[w for m,w in dna if abs(abs(skalarny(m,n))-1)<=1e-7]
    if not wlasne: return False
    if ciecie is None: return True
    kier,zakres=(x,roz[0]) if ciecie.rodzaj=='Pionowy' else (y,roz[1])
    t=(ciecie.procent/100-.5)*zakres
    for w in wlasne:
        rz=[skalarny(odejmij(p,c),kier) for p in w]
        if not min(rz)+1e-6<t<max(rz)-1e-6: return True
    return False


def widoczne_stopnie(zs,kierunek):
    """Dla potwierdzonej osi obrotowej wybierz czoło od którego kolejne
    zewnętrzne promienie się odsłaniają. Wynik jest oceną profilu, nie HLR.
    """
    odcinki=[]
    for z in zs:
        if z.rodzaj!='profil_zewnetrzny' or not rownolegle(z.os,kierunek): continue
        for s in z.stopnie:
            t=skalarny(z.punkt_osi,kierunek)+skalarny(z.os,kierunek)*(s.poczatek+s.koniec)/2
            odcinki.append((t,s.promien))
    maks=0.; ile=0
    for _,r in sorted(odcinki,reverse=True):
        if r>maks+1e-6: maks=r; ile+=1
    return ile


def planuj(cechy,zs,rozmiary,ustawienia,pojedyncza=False):
    """rozmiary(n,x) -> dokładna obwiednia oraz środek. Rozważa do 36 ramek.
    Typowe części obrotowe: bok + czoło; pozostałe: trzy rzuty. Nie zmienia
    ręcznie wybranej podziałki, formatu ani orientacji papieru. Braki raportuje.
    """
    ustawienia = dict(ustawienia)
    naciecia = ustawienia.pop('kierunki_naciec', ())
    wyciagniecie = ustawienia.pop('kierunek_wyciagniecia', None)
    dna = ustawienia.pop('dna_wnek', ())
    os=os_obrotowa(cechy,pojedyncza)
    if os: wyciagniecie = None  # walec to też wyciągnięcie, ale ma własną regułę bok + czoło
    kanal=kanal_glowny(cechy) if pojedyncza and ustawienia.get("styl") in ("iso","warsztat") else None
    ramki=[]
    def dodaj(n,x):
        n=jednostkowy(n); x=prostopadly(n,x)
        if len(ramki)<36 and not any(dist(n,a)<1e-7 and dist(x,b)<1e-7 for a,b in ramki): ramki.append((n,x))
    if kanal is not None:
        for n,x in ramki_kanalu(kanal,cechy): dodaj(n,x)
    elif os:
        for znak in (1,-1):
            x=tuple(znak*v for v in os)
            baza=min(((1,0,0),(0,1,0),(0,0,1)),key=lambda a:abs(skalarny(a,os)))
            dodaj(prostopadly(os,baza),x)
    else:
        n0,x0=zaproponuj_osie(cechy); y0=wektorowy(n0,x0)
        for n,x in ((n0,x0),(y0,x0),(x0,y0)):
            for znak in (1,-1):
                dodaj(tuple(znak*v for v in n),x)
                dodaj(tuple(znak*v for v in n),tuple(-v for v in x))
        # Dla obróconej płyty poziom rzutu wyznaczamy z prawdziwej
        # płaszczyzny bocznej, a nie z przypadkowej globalnej osi.
        for f in sorted(cechy,key=lambda c:(-c.pole,c.zrodlo,c.sciana)):
            if f.rodzaj!='plaska' or not f.os or abs(skalarny(f.os,n0))>1e-7: continue
            for znak in (1,-1):
                dodaj(n0,tuple(znak*v for v in f.os))
                dodaj(tuple(-v for v in n0),tuple(znak*v for v in f.os))
    if wyciagniecie:
        # Płyta z wyciągnięcia: rzut główny patrzy wzdłuż wyciągnięcia, bo tylko tam widać
        # cały kształt; reszta bryły to jedna grubość.
        wzdluz=[(n,x) for n,x in ramki if abs(abs(skalarny(n,wyciagniecie))-1)<=1e-7]
        if wzdluz: ramki[:]=wzdluz
    otwory=[z for z in zs if z.rodzaj in RODZAJE_OTWOROW]
    kl=lambda z:(z.zrodlo,tuple(s.sciana for s in z.stopnie))
    wymagane={kl(z) for z in otwory}
    wazne={kl(z) for z in zs if z.strona=='wewnetrzna' and z.rodzaj!='przelotowy'}
    osiowe={kl(z) for z in zs if z.strona=='wewnetrzna' and z.rodzaj=='srednica_osiowa'}
    kand=[]; bledy=[]
    for i,(n,x) in enumerate(ramki):
        try:
            roz,c=rozmiary(n,x)
            if len(roz)!=3 or len(c)!=3 or not all(isfinite(v) for v in (*roz,*c)) or min(roz)<=0: raise ValueError('Nieprawidłowa obwiednia bryły.')
            y=wektorowy(n,x); lewy=True; gora=not bool(os) or (ustawienia.get("zachowaj_trzy_rzuty",False) and bool(ustawienia.get("gora")))
            # Lewy rzut patrzy z -X; górny z +Y. Przy ślepym otworze
            # oś równoległa bez właściwego znaku nie wystarcza do obejrzenia wlotu.
            kierunki=(n,tuple(-v for v in x),y) if gora else (n,tuple(-v for v in x))
            czolo=pokrycie_wlotow(otwory,kierunki)
            # Wlot widoczny od właściwej strony na widoku głównym jest
            # preferowany dopiero przy takim samym pokryciu całego arkusza.
            glowny=pokrycie_wlotow(otwory,(n,))
            cs=ciecia(zs,n,x,roz,c,kanal)
            pierwszy=cs[0] if cs else None
            przekroj=pierwszy.rodzaj if pierwszy else ustawienia['przekroj']
            p=dict(ustawienia,lewy=lewy,gora=gora,przekroj=przekroj)
            p.pop('zachowaj_trzy_rzuty',None)
            if pierwszy: p['procent']=pierwszy.procent
            dno_poza_przekrojem = dno_poza_cieciem(dna,n,x,y,c,roz,pierwszy)
            if not p.get('ukryte') and ((not przekroj and otwory) or dno_poza_przekrojem):
                # Głębokość otworu albo kieszeni, której nie pokazuje żaden przekrój,
                # widać tylko liniami niewidocznymi w rzutach bocznych. Rzut główny
                # zostaje bez nich: ukryte dno pokrywa się z widocznym obrysem wlotu.
                p['ukryte_boczne']=True
            if wyciagniecie and abs(abs(skalarny(n,wyciagniecie))-1)<=1e-7:
                # Grubość pokazuje przekrój przez otwór; bez przekroju wystarczy jeden rzut boczny.
                lewy=False; gora=pierwszy is None or dno_poza_przekrojem
                p.update(lewy=lewy,gora=gora)
                kierunki=(n,y) if gora else (n,)
                czolo=pokrycie_wlotow(otwory,kierunki)
            u=uklad_zwarty(*roz,lewy,gora,przekroj,p['format_arkusza'],p['styl'],p['pion'],p['skala'],p['wypelnij'],p['rezerwa'],p['odstep_min'],p.get('preferuj_mniejszy',True) and not p['wypelnij'])
            pok=set(pierwszy.cechy if pierwszy else ())
            brak=tuple(sorted(wymagane-czolo)); brak_ciec=tuple(sorted(wazne-pok))
            stopnie=widoczne_stopnie(zs,tuple(-v for v in x)) if os else 0
            wynik=dict(parametry=p,osie=(n,x),rozmiary=roz,uklad=u,ciecia=tuple(cs),czolo=tuple(sorted(czolo)),brak=brak,brak_ciec=brak_ciec,wymagane_ciecia=tuple(sorted(wazne)),obrotowa=bool(os),kanal_osiowy=kanal is not None)
            # Najpierw dostęp do wlotów i cięć, potem większa skala i stabilny remis.
            # Nie poświęcaj wlotów bez przekroju. Jeżeli przekrój przechodzi
            # przez oś otworu, preferuj czoło z dodatkowym nacięciem.
            rowki = sum(skalarny(k,x) < -1+1e-7 for k in naciecia) if kanal else 0
            niezastapione = len(czolo-pok) if kanal and naciecia else 0
            # Przy równym pokryciu cech większe wypełnienie arkusza nie
            # uzasadnia obrócenia płyty względem jej obrysu.
            obwiednia_plyty = -round(roz[0] * roz[1], 6) if wyciagniecie else 0
            szerokosc_plyty = round(roz[0], 6) if wyciagniecie else 0
            kand.append(((boczne_osie_w_cieciu(kanal,n,x,cechy) if kanal is not None else 0,len(pok) if kanal is not None else 0,len(pok & osiowe),niezastapione,rowki,len(czolo),len(pok & wazne),len(pok),stopnie,strona_bocznego_kanalu(kanal,n,cechy) if kanal is not None else 0,obwiednia_plyty,szerokosc_plyty,u['skala'],len(glowny),u.get('wypelnienie',0.),round(ekspozycja_plaszczyzn(n,cechy),10),-i),wynik))
        except (ValueError,RuntimeError) as e: bledy.append(str(e))
    if not kand: raise ValueError('Nie znaleziono układu: '+('; '.join(dict.fromkeys(bledy)) or 'brak kandydatów'))
    return max(kand,key=lambda q:q[0])[1]


def opis(pl):
    p=pl['parametry']; u=pl['uklad']
    if pl['obrotowa']: pierwsza='Bryła obrotowa: trzy rzuty.' if p['gora'] else 'Bryła obrotowa: bok i czoło.'
    elif not p['lewy']: pierwsza='Płyta z wyciągnięcia: rzut główny i '+('rzut boczny (grubość).' if p['gora'] else 'przekrój (grubość i otwory).')
    else: pierwsza='Trzy rzuty: zachowano pełny zestaw dla geometrii ogólnej.'
    linie=[pierwsza,
        f"Arkusz {u['format']} ({'pionowy' if u['pion'] else 'poziomy'}), podziałka {opis_skali(u['skala'])}. Potencjalnie dostępne wloty: {len(pl['czolo'])}."]
    if pl.get("kanal_osiowy"): linie.append("Dominujący kanał: klasyczna ramka i przekrój wzdłuż jego osi.")
    if pl['ciecia']:
        a=pl['ciecia'][0]; linie.append(f'Przekrój {a.rodzaj}, {a.procent:.4f}%: {len(a.cechy)} zespołów osiowych.')
    if pl['brak']: linie.append(f'Wloty bez proponowanego rzutu: {len(pl["brak"])} — dodatkowy widok do sprawdzenia.')
    if pl['brak_ciec']: linie.append(f'Zespoły poza pierwszym przekrojem: {len(pl["brak_ciec"])} — dodatkowe przekroje do sprawdzenia.')
    linie.extend(f'Alternatywa: {c.rodzaj} {c.procent:.4f}% ({len(c.cechy)} zespołów)' for c in pl['ciecia'][1:9])
    linie.append('To propozycja osi i układu. Widoczność, referencje oraz kompletność sprawdza się na rzeczywistym arkuszu.')
    return '\n'.join(linie)


def uzupelnienia(pl, pierwsze, limit=8, pokryte=()):
    """Dodatkowe arkusze dla niepokrytych głębokości; każdy ma rzut odniesienia.
    Dobiera cięcia według nowo pokrytych cech, po sprawdzeniu miejsca. Nie
    powiela rzutów pomocniczych ani gabarytów. Nie zmienia wybranej skali.
    """
    if not isinstance(limit,int) or not 0<=limit<=8: raise ValueError('Limit arkuszy uzupełniających: 0–8.')
    # Tylko skutecznie wykonane cięcia z arkusza głównego mogą zwolnić
    # potrzebę utworzenia arkusza uzupełniającego.
    brak=set(pl['wymagane_ciecia'])-set(pierwsze.cechy if pierwsze else ())-set(pokryte)
    p=pl['parametry']; kand=[]
    for c in pl['ciecia']:
        if c==pierwsze or not brak.intersection(c.cechy): continue
        q=dict(p,lewy=False,gora=False,auto_wymiary=False,przekroj=c.rodzaj,procent=c.procent)
        try:
            u=uklad_zwarty(*pl['rozmiary'],False,False,c.rodzaj,q['format_arkusza'],q['styl'],q['pion'],q['skala'],q['wypelnij'],q['rezerwa'],q['odstep_min'],q.get('preferuj_mniejszy',True) and not q['wypelnij'])
        except ValueError: continue
        kand.append((c,q,u))
    wynik=[]
    while brak and kand and len(wynik)<limit:
        c,q,u=max(kand,key=lambda k:(len(brak.intersection(k[0].cechy)),k[2]['skala'],-abs(k[0].procent-50)))
        nowe=brak.intersection(c.cechy)
        if not nowe: break
        wynik.append((c,q,u)); brak-=nowe; kand.remove((c,q,u))
    return wynik,tuple(sorted(brak))
