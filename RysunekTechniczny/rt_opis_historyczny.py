"""Opis planszy z rzeczywistych danych modelu, bez modyfikacji dokumentu."""
from collections import Counter, defaultdict
import json
from math import isfinite, ceil

NAZWY = {
    'molet_raa': 'moletowanie proste osiowe (RAA)',
    'molet_rbl': 'moletowanie skośne lewe (RBL)',
    'molet_rbr': 'moletowanie skośne prawe (RBR)',
    'molet_rge': 'moletowanie krzyżowe wypukłe (RGE)',
    'molet_rgv': 'moletowanie krzyżowe wklęsłe (RGV)',
    'molet_rke': 'moletowanie kratowe wypukłe (RKE)',
    'molet_rkv': 'moletowanie kratowe wklęsłe (RKV)',
    'molet_zapadka': 'moletowanie asymetryczne',
    'molet_kierunkowe': 'piramidy kierunkowe',
}
TYPY = {'Distance':'odległość','DistanceX':'poziomy','DistanceY':'pionowy',
        'Diameter':'średnica','Radius':'promień','Angle':'kąt','Angle3Pt':'kąt'}


def liczba(v):
    if not isfinite(float(v)) or abs(float(v)) > 1e9:
        raise ValueError('Nieprawidłowa wartość pomiaru.')
    return f'{float(v):.6f}'.rstrip('0').rstrip('.').replace('.', ',')


def tekst(t):
    return ' '.join(str(t).split())


def wymiar(d):
    """Wartość źródłowa z TechDraw, nie pomiar ze stylizowanego SVG."""
    if set(getattr(d,'State',())) & {'Invalid','Error','Touched'}:
        return None
    typ = str(d.Type)
    if typ not in TYPY or bool(getattr(d,'Arbitrary',False)):
        return None
    # Wymiar z izometrii może być długością rzutu. Nie przenosimy go na
    # planszę jako wartość techniczną, nawet jeśli istnieje już w FCStd.
    from rt_izometria import pomocnicza
    if any(pomocnicza(w) for w, _ in (getattr(d,'References2D',()) or ())):
        return None
    val = float(d.getRawValue())
    if not isfinite(val) or val <= 0:
        return None
    jednostka = '°' if typ in ('Angle','Angle3Pt') else ' mm'
    prefiks = {'Diameter':'Ø','Radius':'R'}.get(typ,'')
    return TYPY[typ] + ' ' + prefiks + liczba(val) + jednostka


def powierzchnie(r):
    """ScianyJSON zgodnie z kontraktem Surface Studio 1.0; nie zgadujemy DIN."""
    from rt_surface import opis_powierzchni
    if r.Nieaktualny:
        return ['Surface Studio: relief nieaktualny; wymaga przeliczenia.']
    if not getattr(r,'Aktywny',True):
        return ['Surface Studio: relief wyłączony; parametry nie opisują bieżącego widoku.']
    zapis = r.ScianyJSON
    opis_powierzchni(zapis)  # istniejąca walidacja rozmiaru, kluczy, zakresów
    grupy = defaultdict(list)
    for sciana,w in json.loads(zapis).items():
        p=w['parametry']; kod=p['wzor']
        nazwa=NAZWY.get(kod,'wzór '+kod.replace('_',' '))
        kierunek={'wypukly':'wypukły','wklesly':'wklęsły'}.get(p['kierunek'],p['kierunek'])
        opis=f'{nazwa}, {kierunek}, podziałka {liczba(p["podzialka"])} mm, amplituda zadana {liczba(p["amplituda"])} mm'
        if 'margines' in p: opis+=', margines '+liczba(p['margines'])+' mm'
        if p.get('wzor2') and p['wzor2'] not in ('brak','none'):
            opis+=', drugi wzór '+tekst(p['wzor2']).replace('_',' ')
        if p.get('strefy'):
            kody=[tekst(s.get('wzor','nieznany')).replace('_',' ') for s in p['strefy'] if isinstance(s,dict)]
            opis+=', strefy: '+', '.join(kody)
        grupy[opis].append(sciana)
    wynik=[]
    for opis,sciany in grupy.items():
        sciany.sort(key=lambda s:int(s[4:]))
        # Długie listy pozostają w źródłowym ScianyJSON, liczba jest jawna.
        gdzie=', '.join(sciany) if len(sciany)<=8 else f'{len(sciany)} ścian (pełna lista w ScianyJSON)'
        wynik.append(f'Surface Studio — {gdzie}: {opis}.')
    wynik.append('Parametry zapisane; geometria rzutów przedstawia bryłę bazową, nie relief.')
    return wynik


def z_arkusza(page, styl):
    from rt_wskaznik import widoki_strony
    from rt_bryla import ksztalt_globalny, zrodlo
    from rt_surface import relief, zrodlo_reliefu
    widoki=widoki_strony(page); obs={}
    for v in widoki:
        for o in getattr(v,'Source',()) or ():
            o=zrodlo(zrodlo_reliefu(o)); obs[(o.Document.Name,o.Name)]=o
    wynik=[]
    if styl=='leonardo':
        for o in obs.values():
            try:
                bb=ksztalt_globalny(o).optimalBoundingBox(False,False)
                if not bb.isValid(): raise ValueError('Nieprawidłowa obwiednia.')
                roz=' × '.join(liczba(x) for x in (bb.XLength,bb.YLength,bb.ZLength))
                wynik.append(f'{tekst(o.Label)} — gabaryt XYZ: {roz} mm (bryła bazowa).')
            except (ValueError,AttributeError,RuntimeError,TypeError):
                wynik.append(f'{tekst(o.Label)} — nie odczytano gabarytu.')
        wymiary=Counter(); pominiete=0; widziane=set()
        for d in page.Views:
            if not d.isDerivedFrom('TechDraw::DrawViewDimension') or d.Name in widziane: continue
            widziane.add(d.Name)
            try: w=wymiar(d)
            except (ValueError,RuntimeError,AttributeError,TypeError): w=None
            if w is None: pominiete+=1
            else: wymiary[w]+=1
        if wymiary:
            wynik.append('Wymiary arkusza: '+ '; '.join(w+(f' ({n} zapisów)' if n>1 else '') for w,n in wymiary.items())+'.')
        if pominiete: wynik.append(f'Pozostałe wymiary lub oznaczenia: {pominiete}; sprawdź arkusz wykonawczy.')
        if not wymiary: wynik.append('Brak odczytanych wymiarów arkusza; podano tylko gabaryty modelu.')
        pola=dict(getattr(page.Template,'EditableTexts',{}))
        for k,etykieta in [('Material','Materiał'),('Technologia','Technologia')]:
            v=tekst(pola.get(k,''))
            if v not in ('','—','-'): wynik.append(etykieta+': '+v+'.')
    for r in page.Document.Objects:
        if not relief(r): continue
        try:
            o=zrodlo(zrodlo_reliefu(r))
            if (o.Document.Name,o.Name) not in obs: continue
            if getattr(r,'OpisPowierzchniJSON','') and r.Aktywny and not r.Nieaktualny:
                from rt_moletowanie import opis
                try:
                    wynik.append('Dane siatki — '+', '.join(opis(r)[:-1])+'.')
                except (KeyError,IndexError,ValueError,TypeError,AttributeError,RuntimeError,OverflowError):
                    wynik.append('Parametry zastosowane wymagają sprawdzenia.')
            wynik.extend(powierzchnie(r))
        except (ValueError,RuntimeError,AttributeError,TypeError,OverflowError):
            wynik.append('Surface Studio: nie odczytano metadanych reliefu; sprawdź model.')
    return tuple(wynik)


def uklad_bloku(wiersze, styl, typografia, szer, gap):
    """Zawijanie po rzeczywistym pomiarze kroju. Bez obcinania opisów."""
    if not wiersze: return (), 0., 0.
    if len(wiersze)>60 or sum(len(w) for w in wiersze)>6000:
        raise ValueError('Opis techniczny zbyt obszerny na pojedynczą planszę; podziel arkusz.')
    roz=4.2 if styl=='leonardo' else 3.8
    krok=roz*1.35
    rola='notatka' if styl=='leonardo' else 'dane'
    kol=2 if szer>=260 else 1
    cw=(szer-gap*(kol-1))/kol
    linie=[]
    def miesci(s):
        if typografia is None: return len(s)*roz*.58<=cw
        try:
            typografia.renderuj(styl,rola,s,0,0,rozmiar_mm=roz,minimum_mm=roz,limit_mm=cw)
            return True
        except ValueError as e:
            if 'nie mieści się' not in str(e): raise
            return False
    for w in wiersze:
        linia=''
        for slowo in tekst(w).split():
            nowa=(linia+' '+slowo).strip()
            if miesci(nowa): linia=nowa; continue
            if linia: linie.append(linia)
            if not miesci(slowo): raise ValueError('Zbyt długie pojedyncze słowo opisu planszy.')
            linia=slowo
        if linia: linie.append(linia)
    n=ceil(len(linie)/kol)
    return tuple((i//n,i%n,l) for i,l in enumerate(linie)), (n+1)*krok+4, cw
