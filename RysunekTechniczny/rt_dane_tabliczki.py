"""Neutralne wartości początkowe; żadnych zgadywanych wymagań wykonawczych."""
KLUCZE_PREFERENCJI={'Material':'PoleMaterialV7','Autor':'Autor','Rewizja':'PoleRewizjaV7','Tolerancje':'PoleTolerancjeV7','Technologia':'PoleTechnologiaV7', **{k:'Pole'+k+'V8' for k in ('Masa','Litera','Jednostka','Sprawdzil','Zatwierdzil')}}

def domyslne(nazwa,data):
    return dict(Nazwa=nazwa,Numer='001',Material='Nie ustalono',Autor='Do uzupełnienia',Data=data,Rewizja='A',Tolerancje='Nie ustalono',Technologia='Nie ustalono',Masa='—',Litera='—',Jednostka='Warsztat',Sprawdzil='—',Zatwierdzil='—')


def brak_danych(wartosc):
    return str(wartosc or '').strip().casefold() in ('','—','-','–','nie ustalono','do uzupełnienia','not specified','unspecified','to be completed','iso 2768:2026 — ustal klasę')



def nazwa_modelu(obs):
    """Nazwa dokumentu źródłowego (korzeń drzewa), nie nazwa Body/cechy.
    Brak etykiety: nazwa pliku bez ścieżki, następnie nazwa wewnętrzna.
    """
    obs=tuple(obs)
    if not obs:
        return 'Model'
    doc=getattr(obs[0],'Document',None)
    return nazwa_dokumentu(doc, getattr(obs[0],'Label',''))


def nazwa_dokumentu(doc, awaryjna=''):
    from pathlib import PureWindowsPath
    def tekst(v): return str(v or '').strip()
    etykieta=tekst(getattr(doc,'Label',''))
    if etykieta: return etykieta
    plik=tekst(getattr(doc,'FileName',''))
    if plik:
        # PureWindowsPath obsługuje także ukośniki z Linuksa.
        nazwa=PureWindowsPath(plik).stem
        if nazwa: return nazwa
    return tekst(getattr(doc,'Name','')) or tekst(awaryjna) or 'Model'


def nazwa_rysunku(obs, wpisana=''):
    """Jawny tytuł konstruktora ma zawsze pierwszeństwo przed automatem."""
    return str(wpisana or '').strip() or nazwa_modelu(obs)


def nazwa_nowego_modelu(obs, wpisana, pochodzenie=None):
    """Odróżnia ręczny tytuł bieżącego dokumentu od odczytanego z arkusza.
    Wpis przed otwarciem dokumentu jest traktowany jako jawne żądanie.
    """
    obs=tuple(obs)
    ident=getattr(getattr(obs[0],'Document',None),'Name',None) if obs else None
    if pochodzenie is not None:
        rodzaj, dokument=pochodzenie
        if rodzaj!='reczna' or (dokument is not None and dokument!=ident):
            wpisana=''
    return nazwa_rysunku(obs,wpisana)
