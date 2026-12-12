"""Odczyt kontraktu Surface Studio bez importowania dodatku i bez przebudowy siatki.
Źródło: freecad/SurfaceStudio/obiekt.py, właściwości obiektu reliefu.
Nie interpretujemy wzoru jako normatywnego oznaczenia moletowania.
"""
def relief(o):
    return kandydat_reliefu(o) and getattr(o,'Zrodlo',None) is not None


def zrodlo_reliefu(o):
    if not relief(o): return o
    z=o.Zrodlo
    if z.Document.Name!=o.Document.Name or z.Name==o.Name:
        raise ValueError('Relief Surface Studio ma obce lub nieprawidłowe źródło.')
    return z


def uwagi_surface(doc,obs):
    zrodla={(o.Document.Name,o.Name) for o in obs}; wynik=[]
    for r in doc.Objects:
        if not kandydat_reliefu(r): continue
        if not relief(r):
            wynik.append('Surface Studio: '+r.Label+' — brak źródła reliefu; nie ustalono powiązania.')
            continue
        z=zrodlo_reliefu(r)
        # Także powiązanie z końcową operacją PartDesign.
        from rt_bryla import zrodlo
        z=zrodlo(z)
        if (z.Document.Name,z.Name) not in zrodla: continue
        stan='nieaktualny' if r.Nieaktualny else 'wyłączony' if not getattr(r,'Aktywny',True) else 'stan zapisany: aktualny (podpis niezweryfikowany)'
        wynik.append(f'Surface Studio: {r.Label} ({stan}). Rysunek i izometria pokazują bryłę bazową, nie relief. Obszar, typ oraz parametry moletowania potwierdź i opisz oddzielnie.')
        try:
            if r.Nieaktualny or not getattr(r,'Aktywny',True): continue
            wynik.extend('Zapisane parametry (do potwierdzenia, nie oznaczenie normatywne): '+w for w in opis_powierzchni(r.ScianyJSON))
        except (ValueError,AttributeError,TypeError,OverflowError) as e:
            wynik.append('Nie odczytano parametrów reliefu: '+str(e))
    return wynik


def opis_powierzchni(tekst):
    """Zapisane nastawy Surface, nie wynik pomiaru siatki ani norma moletowania.
    Brak znanej wersji parametru nie upoważnia do zgadywania wartości.
    """
    import json,re
    from math import isfinite
    if not isinstance(tekst,str) or not 0<len(tekst)<=2_000_000: raise ValueError('Nieprawidłowy rozmiar danych reliefu.')
    def unikalne(pary):
        d={}
        for k,v in pary:
            if k in d: raise ValueError('Powtórzony klucz metadanych reliefu.')
            d[k]=v
        return d
    try: dane=json.loads(tekst,object_pairs_hook=unikalne)
    except (ValueError,TypeError,RecursionError) as e: raise ValueError('Nieprawidłowe metadane reliefu.') from e
    if not isinstance(dane,dict) or not 1<=len(dane)<=2000: raise ValueError('Brak prawidłowej listy ścian reliefu.')
    def mm(v,dodatnia=False):
        if type(v) not in (int,float) or not 0<=v<=1e6 or not isfinite(v) or (dodatnia and not v>0): raise ValueError('Nieprawidłowy parametr reliefu.')
        return f'{v:g}'.replace('.',',')+' mm'
    wynik=[]
    for k,w in sorted(dane.items()):
        if not re.fullmatch(r'Face[1-9][0-9]{0,5}',k) or not isinstance(w,dict) or not isinstance(w.get('parametry'),dict): raise ValueError('Nieprawidłowa ściana reliefu.')
        p=w['parametry']; wzor=p.get('wzor'); kierunek=p.get('kierunek')
        if not isinstance(wzor,str) or not re.fullmatch(r'[a-zA-Z0-9_]{1,64}',wzor) or not isinstance(kierunek,str) or not re.fullmatch(r'[a-zA-Z0-9_]{1,32}',kierunek): raise ValueError('Nieznany zapis wzoru lub kierunku reliefu.')
        opis=f'{k}: wzór {wzor}, kierunek {kierunek}, podziałka {mm(p.get("podzialka"),True)}, amplituda {mm(p.get("amplituda"))}'
        if 'margines' in p: opis+=', margines '+mm(p['margines'])
        wynik.append(opis+'.')
    return wynik


def kandydat_reliefu(o):
    """Rozpoznaje także uszkodzony Link, którego dotychczas nie wykrywano."""
    return (getattr(o,'TypeId','') in ('Mesh::Feature','Mesh::FeaturePython') and
            all(k in getattr(o,'PropertiesList',()) for k in ('Zrodlo','ScianyJSON','WersjaSurfaceStudio','PodpisZrodla','Nieaktualny')))


def kontrola_reliefu(r, liczba_scian=None):
    """Stan metadanych, nie kontrola wykonanej powierzchni ani podpisu Surface."""
    import json
    if r.Nieaktualny: return 'blokada', ['Relief nieaktualny; przelicz i potwierdź powierzchnię.']
    if not getattr(r,'Aktywny',True): return 'sprawdz', ['Relief wyłączony; zapisane nastawy nie opisują bieżącego widoku.']
    try:
        opisy=opis_powierzchni(r.ScianyJSON)
        sciany=json.loads(r.ScianyJSON)
        if liczba_scian is not None and any(int(k[4:])>liczba_scian for k in sciany):
            return 'blokada',['Co najmniej jedna zapisana ściana nie istnieje w źródle reliefu.']
        if not isinstance(r.WersjaSurfaceStudio,str) or not r.WersjaSurfaceStudio.strip():
            return 'nieustalone',['Brak wersji Surface Studio.']
        if not isinstance(r.PodpisZrodla,str) or not r.PodpisZrodla.strip():
            return 'nieustalone',['Brak zapisanego podpisu źródła.']
    except (ValueError,RuntimeError,AttributeError,TypeError,OverflowError) as e:
        return 'nieustalone',['Nie odczytano metadanych reliefu: '+str(e)]
    # Nie obiecujemy niezależnej weryfikacji podpisu, bo jego algorytm nie
    # należy do przekazanego kontraktu. Parametry wymagają jawnej decyzji.
    return 'uzupelnij',['Relief nie jest odwzorowany w rzutach bryły bazowej; dodaj potwierdzony opis i odnośnik. Stan zapisany, podpis niezweryfikowany niezależnie.',*opisy]


def migawka_surface(doc):
    """Lekka migawka metadanych bez siatki, przydatna do wykrycia zmiany w odbiorze."""
    from hashlib import sha256
    wynik=[]
    for r in doc.Objects:
        if not kandydat_reliefu(r): continue
        z=getattr(r,'Zrodlo',None)
        link=(z.Document.Name,z.Name) if z is not None else None
        tekst=getattr(r,'ScianyJSON','')
        if not isinstance(tekst,str): raise ValueError('Nieprawidłowy typ ScianyJSON.')
        wynik.append((r.Name,link,sha256(tekst.encode('utf-8')).hexdigest(),str(r.WersjaSurfaceStudio),str(r.PodpisZrodla),bool(r.Nieaktualny),bool(getattr(r,'Aktywny',True))))
    return tuple(sorted(wynik))


def audyt_surface(doc, strony):
    from rt_odbior_wykonawczy import Pozycja
    from rt_bryla import zrodlo
    from rt_wskaznik import widoki_strony
    zrodla={}
    for p in strony:
        for v in widoki_strony(p):
            for o in getattr(v,'Source',()):
                if o is not None: zrodla.setdefault((o.Document.Name,o.Name),p.Name)
    wynik=[]
    for r in doc.Objects:
        if not kandydat_reliefu(r): continue
        try:
            if not relief(r): raise ValueError('Brak źródła reliefu; nie można ustalić jego związku z arkuszem.')
            z=zrodlo_reliefu(r); cel=zrodlo(z)
            strona=zrodla.get((cel.Document.Name,cel.Name))
            if strona is None: continue
            liczba_scian=len(z.Shape.Faces)
            stan,opisy=kontrola_reliefu(r,liczba_scian)
            # Jedna pozycja na obiekt, bez tysięcy wpisów w tabeli odbioru.
            opis=' '.join(opisy[:9])
            if len(opisy)>9: opis+=f' Pozostałe {len(opisy)-9} wpisów w ScianyJSON.'
            wynik.append(Pozycja('surface',stan,r.Label+': '+opis,strona))
        except (ValueError,RuntimeError,AttributeError,TypeError,OverflowError) as e:
            wynik.append(Pozycja('surface','nieustalone',r.Label+': '+str(e)))
    return wynik
