"""Jawne wymagania konstruktora; brak danych nie jest brakiem wymagań.
Rejestr decyzji nie zastępuje symboli i adnotacji rysunku ani kontroli norm.
"""
from dataclasses import dataclass, asdict
import json
import re

POLE = 'RTWymaganiaWykonawcze'
POLA = (
    ('material', 'Materiał / gatunek'),
    ('polfabrykat', 'Stan półfabrykatu'),
    ('obrobka', 'Obróbka cieplna i powłoki'),
    ('tolerancje', 'Tolerancje wymiarowe ogólne'),
    ('pasowania', 'Pasowania i tolerancje indywidualne'),
    ('geometria', 'Tolerancje geometryczne i bazy funkcjonalne'),
    ('powierzchnia', 'Struktura powierzchni / chropowatość'),
    ('krawedzie', 'Wymagania dotyczące krawędzi'),
    ('gwinty', 'Gwinty'),
    ('specjalne', 'Wymagania specjalne'),
)
KLUCZE = tuple(k for k, _ in POLA)
STANY = ('nieustalone', 'okreslono', 'nie_dotyczy', 'propozycja', 'konflikt')
ZAMKNIETE = ('okreslono', 'nie_dotyczy')
POCHODZENIA = ('konstruktor', 'pmi', 'profil', 'heurystyka', 'wiele')
OBOWIAZKOWE = ('material', 'tolerancje')
LIMIT = 32768


@dataclass(frozen=True)
class Decyzja:
    stan: str = 'nieustalone'
    tresc: str = ''
    pochodzenie: str = 'konstruktor'
    odniesienie: str = ''
    norma: str = ''
    def __post_init__(self):
        if self.stan not in STANY or not isinstance(self.tresc, str) or len(self.tresc)>1000:
            raise ValueError('Nieprawidłowa decyzja technologiczna.')
        if self.stan != 'nieustalone' and self.tresc.strip() in ('','-','—','–'):
            raise ValueError('Podaj wymaganie albo uzasadnienie, dlaczego nie dotyczy.')
        if self.pochodzenie not in POCHODZENIA:
            raise ValueError('Nieznane pochodzenie wymagania.')
        for wartosc, limit in ((self.tresc,1000),(self.odniesienie,500),(self.norma,160)):
            if not isinstance(wartosc,str) or len(wartosc)>limit or any(ord(c)<32 for c in wartosc):
                raise ValueError('Nieprawidłowa treść, odniesienie lub wydanie normy.')
        if self.pochodzenie in ('pmi','profil','wiele') and not self.odniesienie.strip():
            raise ValueError('Podaj identyfikator źródła, wersję profilu lub opis sprzecznych źródeł.')
        if self.pochodzenie in ('heurystyka','wiele') and self.stan in ZAMKNIETE:
            raise ValueError('Rozstrzygnij źródło i potwierdź decyzję; heurystyka lub konflikt nie są wymaganiem.')
        if self.stan=='konflikt' and not self.odniesienie.strip():
            raise ValueError('Opisz źródła konfliktu.')


def puste():
    return {k: Decyzja() for k in KLUCZE}


def zapis(podpis, decyzje):
    if not isinstance(podpis, str) or not re.fullmatch('[a-f0-9]{64}', podpis):
        raise ValueError('Nieprawidłowy podpis źródła wymagań.')
    if set(decyzje)!=set(KLUCZE) or not all(isinstance(d,Decyzja) for d in decyzje.values()):
        raise ValueError('Niepełny zestaw decyzji.')
    if any(decyzje[k].stan=='nie_dotyczy' for k in OBOWIAZKOWE):
        raise ValueError('Materiał i tolerancje ogólne wymagają jawnego określenia; podaj np. odwołanie do indywidualnych wymagań.')
    # Zachowanie dokładnego formatu v1 dla dawnych ręcznych decyzji.
    # Nowe pola są utrwalane wyłącznie w jawnie wersjonowanym formacie v2.
    stary=all(d.stan in STANY[:3] and d.pochodzenie=='konstruktor' and not d.odniesienie and not d.norma for d in decyzje.values())
    tekst=json.dumps(dict(wersja=1 if stary else 2,podpis=podpis,
                          decyzje={k:[v.stan,v.tresc] if stary else asdict(v) for k,v in decyzje.items()}),ensure_ascii=False,sort_keys=True,separators=(',',':'))
    if len(tekst.encode('utf-8'))>LIMIT: raise ValueError('Przekroczono limit zapisu wymagań.')
    return tekst


def odczyt(tekst):
    if not isinstance(tekst,str) or len(tekst.encode('utf-8'))>LIMIT: raise ValueError('Nieprawidłowy zapis wymagań.')
    def unikalne(pary):
        d=dict(pary)
        if len(d)!=len(pary): raise ValueError('Powtórzony klucz wymagań.')
        return d
    try:
        d=json.loads(tekst,object_pairs_hook=unikalne)
        if not isinstance(d,dict) or set(d)!= {'wersja','podpis','decyzje'} or type(d['wersja']) is not int or d['wersja'] not in (1,2) or not isinstance(d['decyzje'],dict):
            raise ValueError('Nieobsługiwana struktura wymagań.')
        if d['wersja']==1:
            if any(not isinstance(v,list) or len(v)!=2 or v[0] not in STANY[:3] for v in d['decyzje'].values()): raise ValueError('Nieprawidłowa decyzja v1.')
            decyzje={k:Decyzja(*v) for k,v in d['decyzje'].items()}
        else:
            if any(not isinstance(v,dict) or set(v)!=set(Decyzja.__dataclass_fields__) for v in d['decyzje'].values()): raise ValueError('Nieprawidłowa decyzja v2.')
            decyzje={k:Decyzja(**v) for k,v in d['decyzje'].items()}
        zapis(d['podpis'],decyzje)
        return d['podpis'],decyzje
    except (TypeError,RecursionError,OverflowError) as e: raise ValueError('Nieprawidłowy zapis wymagań.') from e


def tekst_do_rysunku(tekst, podpis):
    """Tekst do świadomego naniesienia; nie jest zweryfikowaną adnotacją CAD.
    Uzasadnienia pozycji niedotyczących pozostają tylko w rejestrze.
    """
    zapisany, decyzje=odczyt(tekst)
    if zapisany!=podpis or any(d.stan not in ZAMKNIETE for d in decyzje.values()):
        raise ValueError('Najpierw potwierdź wszystkie wymagania dla aktualnej części.')
    return '\n'.join(etykieta+': '+decyzje[k].tresc+(' [norma: '+decyzje[k].norma+']' if decyzje[k].norma else '') for k,etykieta in POLA if decyzje[k].stan=='okreslono')


def kontroluj(zapisy):
    """(kod, stan, opis, arkusz); wszystkie arkusze jednej części mają spójne decyzje."""
    wynik=[]; aktualne={}
    for nazwa,(tekst,podpis) in sorted(zapisy.items()):
        if not tekst:
            wynik.append(('wymagania','uzupelnij','Nie zapisano jawnych decyzji technologicznych.',nazwa)); continue
        try: stary,d=odczyt(tekst)
        except ValueError as e:
            wynik.append(('wymagania','nieustalone',str(e),nazwa)); continue
        if not podpis or stary!=podpis:
            wynik.append(('wymagania_rewizja','uzupelnij','Wymagania wymagają ponownego potwierdzenia dla aktualnej części i rewizji.',nazwa)); continue
        aktualne[nazwa]=d
        for k,etykieta in POLA:
            decyzja=d[k]
            if decyzja.stan=='nieustalone': wynik.append(('wymagania_'+k,'uzupelnij',etykieta+': brak decyzji.',nazwa))
            elif decyzja.stan=='propozycja': wynik.append(('wymagania_'+k,'uzupelnij',etykieta+': propozycja wymaga zatwierdzenia.',nazwa))
            elif decyzja.stan=='konflikt': wynik.append(('wymagania_'+k,'blokada',etykieta+': nierozstrzygnięte źródła wymagań.',nazwa))
        if all(v.stan in ZAMKNIETE for v in d.values()):
            wynik.append(('wymagania','sprawdzono','Zapisano jawne decyzje; nie zweryfikowano ich zgodności z normami ani naniesienia na rysunek.',nazwa))
    if aktualne:
        for k,etykieta in POLA:
            if len({d[k] for d in aktualne.values()})>1:
                wynik.append(('wymagania_spojnosc','blokada','Niespójna decyzja: '+etykieta,'Zestaw arkuszy'))
    return wynik
