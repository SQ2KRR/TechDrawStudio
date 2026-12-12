"""Profil dokumentacyjny. Kontrola techniczna nie zastępuje odbioru konstruktora."""
from dataclasses import replace
from datetime import date
import math
from pathlib import Path
import re

POLA_PN = dict(Nazwa='Tytuł', Numer='Numer dokumentu', Wlasciciel='Właściciel prawny',
               Data='Data wydania', Arkusz='Arkusz', Autor='Opracował',
               Zatwierdzil='Zatwierdził', RodzajDokumentu='Rodzaj dokumentu')
RECZNIE = ('Do weryfikacji przez konstruktora pozostają m.in. kompletność wymiarów, '
           'bazy, tolerancje, gwinty, nacięcia, przekroje, linie, czytelność i wydruk 100%.')
STATUS = 'PN-EN • do weryfikacji'


def wzorzec():
    from rt_wyglad import domyslny
    return replace(domyslny('iso'), papier='bialy', ramka='techniczna')


def profil():
    return replace(wzorzec(), kontrola_pn=True)


def zgodny_wyglad(w):
    return replace(w, kontrola_pn=False) == wzorzec()


def ustawienia(u):
    # Auto porównuje obydwa formaty w poziomie. A4 można też wybrać w pionie.
    return replace(u, styl='iso', pion=u.format=='A4' and u.pion, auto_papier=False,
                   tabliczka='standard', tryb_skali='zalecana', gabaryty=True)


def czy_pn(page):
    return ('Wlasciciel' in getattr(getattr(page,'Template',None),'EditableTexts',{})
            or bool(re.search(r'"kontrola_pn"\s*:\s*true', getattr(page,'RTWyglad','') or '')))


def braki(pola):
    from rt_dane_tabliczki import brak_danych
    uwagi=[]
    for k,nazwa in POLA_PN.items():
        if brak_danych(pola.get(k)) or not str(pola.get(k) or '').strip(' .–—-?'):
            uwagi.append('Uzupełnij pole „'+nazwa+'”.')
    data=pola.get('Data','')
    if data not in ('','—'):
        try:
            if date.fromisoformat(data).isoformat()!=data:
                raise ValueError
        except ValueError:
            uwagi.append('Sprawdź datę wydania w formacie RRRR-MM-DD.')
    nr=re.fullmatch(r'([1-9]\d*)(?:/([1-9]\d*))?',pola.get('Arkusz',''))
    if not nr or (nr[2] and int(nr[1])>int(nr[2])):
        uwagi.append('Sprawdź numerację arkuszy.')
    return uwagi


def sprawdz(page):
    """Czytaj bieżącą stronę, nawet jeśli od utworzenia zmieniono szablon lub skalę."""
    from rt_wyglad import szablon_wlasny
    from rt_wyglad_cad import profil_arkusza, obiekty_strony
    from rt_szablony import rozpoznaj_szablon
    from rt_uklad import SKALE, opis_skali
    uwagi=[]
    try:
        if profil_arkusza(page)!=profil():
            uwagi.append('Nie potwierdzono profilu PN-EN na stronie.')
        t=page.Template
        pola=dict(t.EditableTexts)
        uwagi.extend(braki(pola))
        fmt,styl,kier,tab=rozpoznaj_szablon(t.Template)
        if styl!='iso' or pola.get('Format')!=fmt:
            uwagi.append('Niezgodny format lub styl tabliczki.')
        tekst=szablon_wlasny(fmt,kier=='P',tab,profil())
        if Path(t.Template).read_text(encoding='utf-8')!=tekst:
            uwagi.append('Plik szablonu różni się od wzorca PN-EN.')
        grupy=[g for g in page.Views if g.isDerivedFrom('TechDraw::DrawProjGroup')]
        if not grupy:
            uwagi.append('Brak grupy rzutów.')
        for g in grupy:
            if not g.Anchor or not g.Views:
                uwagi.append('Brak rzutu bazowego.')
            if str(g.ProjectionType).casefold()!='first angle':
                uwagi.append('Metoda rzutowania nie odpowiada symbolowi E.')
            s=float(g.Scale)
            if not any(math.isclose(s,x,rel_tol=1e-7) for x in SKALE):
                uwagi.append('Podziałka poza szeregiem profilu.')
            elif opis_skali(s)!=pola.get('Skala') or not math.isclose(s,float(page.Scale),rel_tol=1e-7):
                uwagi.append('Rozbieżność podziałki grupy, strony lub tabliczki.')
        liczba=0
        for v in obiekty_strony(page):
            if set(v.State).intersection(('Invalid','Error','Touched')):
                uwagi.append('Błąd obiektu '+v.Name+'.')
            if v.ViewObject is None:
                if 'Brak widoku graficznego do kontroli grubości linii.' not in uwagi:
                    uwagi.append('Brak widoku graficznego do kontroli grubości linii.')
            if v.isDerivedFrom('TechDraw::DrawViewDimension'):
                liczba+=1
                if v.ViewObject is not None:
                    for klucz,cel in [('LineWidth',.25),('Fontsize',3.5)]:
                        wartosc=getattr(v.ViewObject,klucz,None)
                        if wartosc is None or not math.isclose(float(wartosc),cel,abs_tol=.001):
                            uwagi.append('Sprawdź wygląd wymiaru '+v.Name+' / '+klucz+'.')
                if not math.isfinite(float(v.getRawValue())) or getattr(v,'Arbitrary',False):
                    uwagi.append('Sprawdź wartość lub nadpisanie wymiaru '+v.Name+'.')
            elif v.isDerivedFrom('TechDraw::DrawViewPart') and v.ViewObject is not None:
                for klucz,cel in [('LineWidth',.5),('HiddenWidth',.25)]:
                    wartosc=getattr(v.ViewObject,klucz,None)
                    if wartosc is None or not math.isclose(float(wartosc),cel,abs_tol=.001):
                        uwagi.append('Sprawdź grubość linii '+v.Name+' / '+klucz+'.')
        if not liczba:
            uwagi.append('Brak natywnych wymiarów do kontroli.')
    except Exception as blad:
        uwagi.append('Kontrola niepełna. '+str(blad))
    return uwagi


def raport(page):
    uwagi=sprawdz(page)
    return '\n'.join([STATUS, page.Label, *(uwagi or ['Brak wykrytych odchyleń w sprawdzonym zakresie.']), RECZNIE])
