"""Ustrukturyzowany odbiór rozpoznanego zakresu, bez certyfikacji produkcji.
Brak danych jest innym stanem niż poprawny wynik. Nie zatwierdza technologii.
"""
from dataclasses import dataclass, asdict
from collections import defaultdict
from math import isfinite
from rt_kontrola_dokumentacji import kontroluj
from rt_tozsamosc import tozsamosc_arkusza
from rt_przekroje import format_pomiaru
from rt_format_wymiaru import zgodny_napis,zgodnosc_formatu


@dataclass(frozen=True)
class Pozycja:
    kod: str
    stan: str
    opis: str
    obiekt: str = ''


def _liczba(v):
    try:
        return type(v) in (int, float) and isfinite(v)
    except OverflowError:
        return False


def ocena_pokrycia(plan):
    if plan is None:
        return [Pozycja('inwentarz','nieustalone','Nie ukończono analizy cech.')]
    wid, inw, kand, wybrane, _, _ = plan
    if not wid or not inw:
        return [Pozycja('inwentarz','nieustalone','Brak potwierdzonego inwentarza lub widoków.')]
    grupy=defaultdict(list)
    for k in kand: grupy[k.klucz].append(k)
    from rt_plan_calego import pokrycie_polozen
    from rt_proces import sprawdzone_wybrane
    bezpieczne=sprawdzone_wybrane(plan)
    pokrycie=pokrycie_polozen(inw,bezpieczne)
    wynik=[]
    for k in sorted(set(inw)|set(grupy)|set(wybrane),key=repr):
        opis=inw.get(k,repr(k)); ks=grupy[k]; w=wybrane.get(k)
        if any(q.stan=='konflikt' or not _liczba(q.wartosc) or q.wartosc<=0 for q in ks): stan='blokada'
        elif not k or k[0]=='kontrola_widoku': stan='nieustalone'
        elif w is not None and w not in ks: stan='nieustalone'
        # Składowe położenia mogą mieć osobne klucze poza inwentarzem cech.
        # Wtedy nie są samodzielnym dowodem kompletności cechy.
        elif ks and max(q.wartosc for q in ks)-min(q.wartosc for q in ks)>1e-6: stan='blokada'
        elif k not in inw: stan='sprawdz'
        elif pokrycie.get(k)=='potwierdzony': stan='sprawdzono'
        elif k in bezpieczne and w.stan=='potwierdzony': stan='sprawdzono'
        else: stan='uzupelnij'
        wynik.append(Pozycja('cecha',stan,opis,repr(k)))
        if sum(q.stan=='potwierdzony' for q in ks)>1:
            wynik.append(Pozycja('powtorzenie','sprawdz',opis,repr(k)))
    return wynik


def kontrola_napisu(w):
    """Sprawdza tylko zwykły, jednoznaczny format. Dodatkowe tolerancje,
    gwinty i tekst użytkownika pozostawia do odrębnej kontroli.
    """
    typ=w['typ']; raw=w['pomiar']; fmt=w['format']; pcd=fmt.endswith(' PCD')
    if (w['arbitrary'] or w['tryb']!='Projected' or not _liczba(raw) or w['uwaga'] or w['blad']
            or not w['refs'] or any(g is None for _,_,g in w['refs'])):
        return None
    if typ not in ('Distance','DistanceX','DistanceY','Diameter','Radius','Angle3Pt'):
        return None
    # Natywny formatter może prezentować tolerancje jako dodatkowy tekst.
    # Nie rozstrzygamy ich poprawności na podstawie formatu podstawowego.
    dod=w['dodatkowe']
    if any(dod.get(k,'') for k in ('RTGwint','RTGwintPomiar')): return None
    for k in ('OverTolerance','UnderTolerance'):
        if k in dod:
            import re
            if not re.fullmatch(r'\s*[+-]?0(?:[.,]0+)?\s*(?:mm|°|deg)?\s*',dod[k]): return None
    if dod.get('ArbitraryTolerances','False')!='False': return None
    if not format_pomiaru(fmt,typ,pcd): return None
    return zgodnosc_formatu(w['tekst'],fmt,abs(raw),lambda t:zgodny_napis(t,typ,abs(raw),pcd),kat=typ=='Angle3Pt',jednostka=dod.get('jednostka_odczytu'))


def kontrola_zwartych(nazwa,m,plan):
    """Sam prawidłowy pomiar pary osi nie dowodzi aktualności opisu całej grupy."""
    from rt_oznaczenia_dowod import czy_zwarty, sprawdz_zwarty
    mapa=defaultdict(set)
    if plan is not None:
        for k in plan[2]:
            wpis=plan[4].get(k)
            if k.stan!='potwierdzony' or not wpis: continue
            for d in getattr(wpis[0],'dowody_rozstawu',()):
                mapa[(k.widok,tuple(sorted(d.refs)))].add(d)
    wynik=[]
    for n,w in m['wymiary'].items():
        srednica=w.get('dodatkowe',{}).get('RTSrednicaPrzekroju')=='True'
        if not czy_zwarty(w['format']) and not srednica: continue
        refs=w['refs']; widoki={v for v,_,_ in refs}; rr=tuple(r for _,r,_ in refs)
        ds=mapa.get((next(iter(widoki)),tuple(sorted(rr))),()) if len(widoki)==1 and len(rr)==2 else ()
        ok=(not w['blad'] and not w['uwaga'] and _liczba(w['pomiar']) and w['tryb']=='Projected'
            and len(ds)==1 and (not srednica or next(iter(ds)).rodzaj=='srednica_przekroju') and zgodnosc_formatu(w['tekst'],w['format'],abs(w['pomiar']),lambda t:sprawdz_zwarty(next(iter(ds)),w['typ'],rr,abs(w['pomiar']),w['format'],t,arbitrary=w['arbitrary']),jednostka=w.get('dodatkowe',{}).get('jednostka_odczytu')))
        faza=w['format'].strip().endswith('× 45°')
        wynik.append(Pozycja('srednica_przekroju' if srednica else 'zwarta_faza' if faza else 'zwarty_rozstaw','sprawdzono' if ok else 'blokada',
            ('Potwierdzono przekrój osiowy i natywny napis.' if srednica else 'Potwierdzono obie składowe fazy i natywny napis.' if faza else 'Potwierdzono aktualną grupę otworów i natywny napis.') if ok else 'Brak aktualnego dowodu zwartego oznaczenia.',nazwa+'/'+n))
    return wynik


def kontrola_migawki(nazwa, m):
    wynik=[]; grupy=defaultdict(list)
    if not m['wymiary']:
        wynik.append(Pozycja('bez_wymiarow','sprawdz','Arkusz bez wymiarów; może być celowo pomocniczy.',nazwa))
    for n,w in sorted(m['wymiary'].items()):
        ob=f'{nazwa}/{n}'
        if w['blad']: wynik.append(Pozycja('pomiar','blokada',w['uwaga'] or 'Błąd pomiaru.',ob))
        elif w['uwaga'] or not _liczba(w['pomiar']) or w['arbitrary'] or w['tryb']!='Projected' or not w['refs'] or any(g is None for _,_,g in w['refs']):
            wynik.append(Pozycja('pomiar','nieustalone',w['uwaga'] or 'Brak potwierdzonej wartości lub referencji.',ob))
        else: wynik.append(Pozycja('pomiar','sprawdzono','Niezależna lokalna wartość geometryczna.',ob))
        napis=kontrola_napisu(w)
        wynik.append(Pozycja('napis','sprawdzono' if napis is True else 'blokada' if napis is False else 'sprawdz',
                             'Potwierdzono podstawowy napis.' if napis is True else 'Napis nie odpowiada wartości.' if napis is False else 'Napis lub tolerancje wymagają odrębnej kontroli.',ob))
        if not w['uwaga'] and not w['arbitrary'] and w['tryb']=='Projected' and w['refs'] and all(g is not None for _,_,g in w['refs']):
            rr=tuple((v,r) for v,r,_ in w['refs'])
            if w['typ']=='Angle3Pt' and len(rr)==3: rr=(rr[1],*sorted((rr[0],rr[2])))
            else: rr=tuple(sorted(rr))
            grupy[(w['typ'],rr)].append(n)
    for ns in grupy.values():
        if len(ns)>1: wynik.append(Pozycja('powtorzenie_lokalne','sprawdz','Wiele wymiarów o tym samym typie i referencjach: '+', '.join(ns),nazwa))
    return wynik


def istotna_kolizja(kod, obszar):
    """Rozróżnia zajęcie tabliczki od dozwolonych przecięć pomocniczych."""
    return (kod in ('widok_poza_ramka','widok_tabliczka','widok_widok','napis_poza_ramka','linia_poza_ramka','napis_napis','linia_napis','nakladanie')
            or kod in ('napis_obszar','linia_obszar') and obszar.startswith('tabliczka '))


def ocen(arkusze, migawki, rewizje, plan, problemy=(), uklady=None, wymagania=None, dodatkowe=()):
    """Dane wejściowe są wynikami rzeczywistego odczytu, nie deklaracją użytkownika.
    Stan pozytywny dotyczy pojedynczej kontroli, nigdy całego dopuszczenia.
    """
    arkusze=tuple(arkusze or ())
    wynik=[Pozycja('odczyt','nieustalone',str(p)) for p in problemy]+list(dodatkowe)
    if not arkusze:
        wynik.append(Pozycja('tabliczki','nieustalone','Nie potwierdzono pełnego zestawu arkuszy.'))
    else:
        uw=kontroluj(arkusze)
        wynik.extend([Pozycja('tabliczki','uzupelnij',u) for u in uw] or [Pozycja('tabliczki','sprawdzono','Spójność wymaganych pól i powiązań w sprawdzonym zakresie.')])
    # Brak odczytu nie jest poprawnym wynikiem, nawet przy pustych słownikach.
    nazwy=[tozsamosc_arkusza(a) for a in arkusze]
    if (not arkusze or len(migawki)!=len(arkusze)
            or not all(isinstance(n,str) and n for n in nazwy)
            or set(nazwy)!=set(migawki) or set(migawki)!=set(rewizje)):
        wynik.append(Pozycja('zakres','nieustalone','Nie odczytano kompletu migawek i rewizji arkuszy.'))
    if uklady is None or not migawki or set(uklady)!=set(migawki):
        wynik.append(Pozycja('zakres_ukladu','nieustalone','Nie skontrolowano układu wszystkich arkuszy.'))
    if wymagania is not None:
        from rt_wymagania import kontroluj as kontroluj_wymagania
        if set(wymagania)!=set(migawki):
            wynik.append(Pozycja('zakres_wymagan','nieustalone','Nie odczytano wymagań wszystkich arkuszy.'))
        wynik.extend(Pozycja(*p) for p in kontroluj_wymagania(wymagania))
    wynik.extend(ocena_pokrycia(plan))
    for n,m in sorted(migawki.items()):
        wynik.extend(kontrola_migawki(n,m)); wynik.extend(kontrola_zwartych(n,m,plan))
    for n,r in sorted(rewizje.items()):
        if r is None: wynik.append(Pozycja('rewizja','sprawdz','Nie zapisano punktu odniesienia.',n)); continue
        for u in r: wynik.append(Pozycja(u.kod,'blokada' if u.blokuje else 'sprawdz',u.opis,n+'/'+u.obiekt))
        if not r: wynik.append(Pozycja('rewizja','sprawdzono','Brak wykrytych zmian względem zapisanego punktu.',n))
    if uklady is not None:
        for n,u in sorted(uklady.items()):
            if u is None:
                wynik.append(Pozycja('uklad','nieustalone','Nie potwierdzono obwiedni całego arkusza.',n)); continue
            for k,a,b in u['kolizje']:
                # Oszacowanie nie jest dowodem błędu renderera, ale nie powinno
                # pozwolić przejść do zatwierdzenia przy istotnym ryzyku.
                istotna=istotna_kolizja(k,b)
                wynik.append(Pozycja(k,'uzupelnij' if istotna else 'sprawdz',f'Szacowana kolizja: {a} / {b}',n+'/'+a))
            for k in u['bez_linii']:
                wynik.append(Pozycja('brak_linii','sprawdz','Nie oszacowano przebiegu linii.',n+'/'+k))
            if not u['kolizje'] and not u['bez_linii']:
                wynik.append(Pozycja('uklad','sprawdzono','Brak kolizji w sprawdzonych obwiedniach i oszacowanych liniach.',n))
    wynik.extend(Pozycja(k,'sprawdz',opis) for k,opis in (
        ('bazy','Bazy funkcjonalne i orientacja grup otworów.'),
        ('technologia','Materiał, pasowania, tolerancje, chropowatość, gwinty i wymagania obróbki.'),
        ('render','Rzeczywiste linie, groty, kreskowanie i czytelność wydruku/eksportu.')))
    liczniki={s:sum(p.stan==s for p in wynik) for s in ('blokada','nieustalone','uzupelnij','sprawdz','sprawdzono')}
    stan=next((s for s in ('blokada','nieustalone','uzupelnij') if liczniki[s]),'do_zatwierdzenia')
    return dict(wersja=1,stan=stan,liczniki=liczniki,pozycje=[asdict(p) for p in wynik])


def raport(d):
    return '\n'.join(['ODBIÓR WYKONAWCZY — pomoc dla konstruktora, nie dopuszczenie do produkcji.',
                      'Stan: '+d['stan'], ', '.join(f'{k}: {v}' for k,v in d['liczniki'].items()), '',
                      *(f"{p['stan'].upper()}: {p['obiekt']} {p['opis']}" for p in d['pozycje'])])
