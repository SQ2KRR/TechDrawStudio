"""Trwały punkt odniesienia rysunku. Nie jest identyfikatorem topologicznym CAD.
Milimetry modelu; dokładność zapisu współrzędnych 1e-8 mm nie jest tolerancją
wykonawczą. Zgodność projekcji nie dowodzi tożsamości cechy przestrzennej.
"""
from dataclasses import dataclass, asdict
import json
from math import isfinite, dist, atan2, degrees, hypot, isclose
import re

WERSJA_PUNKTU = 1
LIMIT_ZAPISU = 4 * 1024 * 1024


def liczba(v):
    v = float(v)
    if not isfinite(v):
        raise ValueError('Nieprawidłowa liczba w punkcie kontrolnym.')
    return round(v, 8) + 0.0


def punkt(p):
    return [liczba(v) for v in p]


def krawedz(e):
    """Kanonizacja końców prostej/łuku; zachowujemy środek łuku i długość."""
    if e.rodzaj not in ('linia', 'okrag', 'luk'):
        raise ValueError('Nieobsługiwana krawędź.')
    pp = [punkt(p) for p in e.punkty]
    return [e.rodzaj, sorted(pp[:2]) + pp[2:], punkt(e.srodek), liczba(e.promien), liczba(e.dlugosc)]


def katalog(krawedzie, wierzcholki):
    wynik = {}
    for r, g in [(e.ref, krawedz(e)) for e in krawedzie] + [(r, ['punkt', punkt(p)]) for r, p in wierzcholki]:
        if r in wynik:
            raise ValueError('Powtórzona referencja: ' + r)
        wynik[r] = g
    return wynik


def mozliwe(g, kat):
    return sorted(r for r, opis in kat.items() if opis == g) if g is not None else []


def wartosc_referencji(typ, refs):
    """Niezależna wartość na podstawie zapisanej projekcji, nie getRawValue().
    None oznacza niewspierany przypadek, nigdy potwierdzenie pomiaru.
    """
    if not refs or len({r[0] for r in refs})!=1 or any(r[2] is None for r in refs): return None
    geo=[r[2] for r in refs]
    if typ=='Diameter' and len(geo)==1 and geo[0][0]=='okrag': return 2*geo[0][3]
    if typ=='Radius' and len(geo)==1 and geo[0][0] in ('okrag','luk'): return geo[0][3]
    if typ in ('Distance','DistanceX','DistanceY'):
        if len(geo)==1 and geo[0][0]=='linia': a,b=geo[0][1]
        elif len(geo)==2 and all(g[0]=='punkt' for g in geo): a,b=(g[1] for g in geo)
        else: return None
        return dist(a,b) if typ=='Distance' else abs(a[0]-b[0]) if typ=='DistanceX' else abs(a[1]-b[1])
    if typ=='Angle3Pt' and len(geo)==3 and all(g[0]=='punkt' for g in geo):
        a,b,c=(g[1] for g in geo); u=[x-y for x,y in zip(a,b)]; v=[x-y for x,y in zip(c,b)]
        if min(hypot(*u),hypot(*v))<=1e-8: return None
        return degrees(atan2(abs(u[0]*v[1]-u[1]*v[0]),sum(x*y for x,y in zip(u,v))))
    return None


def kontrola_pomiaru(typ, refs, raw):
    w=wartosc_referencji(typ,refs)
    if w is None: return 'niepotwierdzony'
    if raw is None or not isfinite(raw) or w<=0 or not isclose(w,abs(raw),abs_tol=1e-6,rel_tol=0): return 'sprzeczny'
    return 'zgodny'


def zapis(d):
    tekst = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(tekst.encode('utf-8')) > LIMIT_ZAPISU:
        raise ValueError('Przekroczono limit punktu kontrolnego.')
    return tekst


def odczyt(tekst):
    if not isinstance(tekst, str) or len(tekst.encode('utf-8')) > LIMIT_ZAPISU:
        raise ValueError('Nieprawidłowy rozmiar punktu kontrolnego.')
    def bez_powtorzen(pary):
        d = dict(pary)
        if len(d) != len(pary): raise ValueError('Powtórzony klucz punktu kontrolnego.')
        return d
    def nieprawidlowa(s): raise ValueError('Nieprawidłowa liczba: ' + s)
    def liczba_json(s):
        v=float(s)
        if not isfinite(v): raise ValueError('Nieskończona liczba JSON.')
        return v
    d = json.loads(tekst, object_pairs_hook=bez_powtorzen, parse_constant=nieprawidlowa, parse_float=liczba_json)
    if not isinstance(d, dict) or set(d) != {'wersja','zrodla','widoki','wymiary','pola'} or type(d['wersja']) is not int or d['wersja'] != WERSJA_PUNKTU:
        raise ValueError('Nieobsługiwana wersja punktu kontrolnego.')
    if any(not isinstance(d[k], dict) for k in ('zrodla','widoki','wymiary','pola')):
        raise ValueError('Nieprawidłowa struktura punktu kontrolnego.')
    if not d['widoki'] or not d['zrodla'] or any(not isinstance(h,str) or not re.fullmatch('[0-9a-f]{64}', h) for h in d['zrodla'].values()):
        raise ValueError('Brak potwierdzonych źródeł lub widoków.')
    if any(not isinstance(v,dict) or not isinstance(v.get('zrodla'),list) or not v['zrodla'] or any(n not in d['zrodla'] for n in v['zrodla']) for v in d['widoki'].values()):
        raise ValueError('Nieprawidłowe źródła widoku.')
    if any(not isinstance(v,str) for v in d['pola'].values()): raise ValueError('Nieprawidłowe pole tabliczki.')
    def poprawna_liczba(x): return type(x) in (float,int) and isfinite(x)
    def poprawny_punkt(p,n): return isinstance(p,list) and len(p)==n and all(poprawna_liczba(x) for x in p)
    def geometria(g):
        if g is None: return True
        if not isinstance(g,list) or not g: return False
        if g[0]=='punkt': return len(g)==2 and poprawny_punkt(g[1],2)
        if len(g)!=5 or g[0] not in ('linia','luk','okrag'): return False
        ile={'linia':2,'luk':3,'okrag':0}[g[0]]
        return (isinstance(g[1],list) and len(g[1])==ile and all(poprawny_punkt(p,2) for p in g[1])
                and poprawny_punkt(g[2],0 if g[0]=='linia' else 2) and poprawna_liczba(g[3])
                and (g[3]==0 if g[0]=='linia' else g[3]>0) and poprawna_liczba(g[4]) and g[4]>0)
    for w in d['wymiary'].values():
        if not isinstance(w,dict) or set(w) != {'typ','pomiar','tekst','format','tryb','arbitrary','dodatkowe','refs','uwaga','blad'} or not isinstance(w['refs'],list) or not isinstance(w['uwaga'],str) or type(w['blad']) is not bool or not isinstance(w['dodatkowe'],dict):
            raise ValueError('Nieprawidłowy zapis wymiaru.')
        if (any(not isinstance(w[k],str) for k in ('typ','tekst','format','tryb')) or type(w['arbitrary']) is not bool
                or (w['pomiar'] is not None and not poprawna_liczba(w['pomiar'])) or (w['blad'] and not w['uwaga'])
                or (w['pomiar'] is None and not w['blad']) or any(not isinstance(v,str) for v in w['dodatkowe'].values())):
            raise ValueError('Nieprawidłowe dane pomiaru.')
        if any(not isinstance(r,list) or len(r)!=3 or not isinstance(r[0],str) or not isinstance(r[1],str) or not geometria(r[2]) for r in w['refs']):
            raise ValueError('Nieprawidłowa referencja wymiaru.')
    return d


@dataclass(frozen=True)
class Uwaga:
    kod: str
    obiekt: str
    opis: str
    blokuje: bool = True
    propozycje: tuple = ()

    def dane(self):
        return asdict(self)


def porownaj(stary, nowy, katalogi):
    """Ocenia zmiany względem jawnie zapisanej rewizji, niczego nie przepina.
    Propozycja indeksu to wyłącznie zgodność lokalnej projekcji. Nawet przy
    identycznym pomiarze zmieniony BREP wymaga sprawdzenia przez konstruktora.
    """
    uw = []
    for n in sorted(set(stary['zrodla']) | set(nowy['zrodla'])):
        if stary['zrodla'].get(n) != nowy['zrodla'].get(n):
            uw.append(Uwaga('zrodlo_zmienione', n, 'Zmienił się podpis BREP lub zestaw źródeł.'))
    for n in sorted(set(stary['widoki']) | set(nowy['widoki'])):
        if stary['widoki'].get(n) != nowy['widoki'].get(n):
            uw.append(Uwaga('widok_zmieniony', n, 'Zmieniło się źródło, orientacja lub obszar widoku.'))
    for n,w in sorted(stary['wymiary'].items()):
        v = nowy['wymiary'].get(n)
        if v is None:
            uw.append(Uwaga('wymiar_usuniety', n, 'Brak wymiaru zapisanego w punkcie kontrolnym.')); continue
        if w['refs'] != v['refs']:
            propo = []
            for wid,ref,g in w['refs']:
                # Zmieniona rama projekcji unieważnia porównanie współrzędnych.
                if stary['widoki'].get(wid) != nowy['widoki'].get(wid): continue
                pas = mozliwe(g, katalogi.get(wid, {}))
                if len(pas)==1 and pas[0]!=ref: propo.append((wid,ref,pas[0]))
            uw.append(Uwaga('referencje_zmienione', n, 'Zmienił się indeks lub geometria odniesienia; sprawdź cechę, także gdy wartość jest identyczna.', propozycje=tuple(propo)))
        if any(w[k]!=v[k] for k in w if k not in ('refs','uwaga','blad')):
            uw.append(Uwaga('wymiar_zmieniony', n, 'Zmienił się pomiar, tekst, typ, format lub ustawienia wymiaru.'))
        if v['uwaga'] or w['uwaga']:
            uw.append(Uwaga('niepotwierdzony', n, v['uwaga'] or w['uwaga'], v['blad']))
            if w['uwaga'] != v['uwaga'] or w['blad']!=v['blad']:
                uw.append(Uwaga('dowod_zmieniony', n, 'Zmieniła się dostępność dowodu geometrycznego.'))
    for n in sorted(set(nowy['wymiary'])-set(stary['wymiary'])):
        uw.append(Uwaga('nowy_wymiar', n, 'Wymiar dodany po zapisaniu punktu kontrolnego.', False))
        if nowy['wymiary'][n]['uwaga']:
            uw.append(Uwaga('niepotwierdzony', n, nowy['wymiary'][n]['uwaga'], nowy['wymiary'][n]['blad']))
    for k in sorted(set(stary['pola']) | set(nowy['pola'])):
        if stary['pola'].get(k) != nowy['pola'].get(k):
            uw.append(Uwaga('tabliczka_zmieniona', k, 'Zmieniono treść pola tabliczki.', False))
    return uw


def raport(uwagi):
    if not uwagi:
        return 'Nie wykryto zmian w zapisanym zakresie. Nie jest to zatwierdzenie wykonawcze.'
    linie = []
    for u in uwagi:
        linie.append(('BLOKADA: ' if u.blokuje else 'SPRAWDŹ: ')+u.obiekt+' — '+u.opis)
        linie.extend(f'  {wid}: {a} → {b} (zgodna projekcja, nie automatyczna naprawa)' for wid,a,b in u.propozycje)
    return '\n'.join(linie)
