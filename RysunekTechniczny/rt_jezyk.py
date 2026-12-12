"""Lokalizacja prezentacji, niezależna od danych i identyfikatorów CAD."""
import json
from functools import lru_cache
from pathlib import Path

JEZYKI = {'pl': 'Polski', 'en': 'English'}
KLUCZ = 'JezykInterfejsuV1'
PREF = 'User parameter:BaseApp/Preferences/Mod/RysunekTechniczny'

def jezyk(pref=None, system=None):
    if pref is None:
        try:
            import FreeCAD as App
            pref = App.ParamGet(PREF)
        except ImportError:
            pass
    zapis = pref.GetString(KLUCZ, 'auto') if pref is not None else 'auto'
    if zapis in JEZYKI:
        return zapis
    if system is None:
        try:
            from PySide import QtCore
            system = QtCore.QLocale().name()
        except ImportError:
            system = 'pl'
    return 'pl' if str(system).lower().split('_')[0].split('-')[0] == 'pl' else 'en'

@lru_cache(maxsize=1)
def jezyk_sesji():
    return jezyk()

@lru_cache(maxsize=2)
def katalog(kod):
    if kod == 'pl':
        return {}
    if kod not in JEZYKI:
        return {}
    try:
        with Path(__file__).with_name('jezyki').joinpath(kod + '.json').open(encoding='utf-8') as plik:
            dane = json.load(plik)
        return dane if isinstance(dane, dict) else {}
    except (OSError, ValueError):
        return {}  # Brak katalogu nie blokuje dodatku; pozostaje język źródłowy.

def tr(tekst, kod=None):
    """Tłumacz wyłącznie jawnie przekazaną etykietę; nie zmieniaj danych użytkownika."""
    if not isinstance(tekst, str):
        return tekst
    kod = kod or jezyk_sesji()
    return katalog(kod).get(tekst, tekst)

def ustaw(pref, kod, zapisz):
    if kod not in ('auto', *JEZYKI):
        raise ValueError('Nieobsługiwany język interfejsu.')
    pref.SetString(KLUCZ, kod)
    zapisz()
