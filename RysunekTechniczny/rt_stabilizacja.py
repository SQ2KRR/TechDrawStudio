"""Ograniczone oczekiwanie na przeliczenie natywnego obiektu.
Nie kasuje flag stanu i nie wymusza pozytywnego wyniku.
"""
from time import monotonic


def poczekaj(stan, przelicz, obsluz_zdarzenia, *, limit_s=2., maks_prob=16, zegar=monotonic):
    """Dwie kolejne czyste obserwacje po obsłużeniu zdarzeń GUI.

    Limit dotyczy pętli oczekiwania, nie przerwania blokującego wywołania CAD.
    Błąd/Invalid jest natychmiastową blokadą. Touched wymaga przeliczenia.
    """
    if not 0 < limit_s <= 30 or not 1 <= maks_prob <= 100:
        raise ValueError('Nieprawidłowy limit stabilizacji wymiaru.')
    koniec = zegar() + limit_s
    czyste = 0
    for _ in range(maks_prob):
        s = tuple(stan())
        if 'Invalid' in s or 'Error' in s:
            raise RuntimeError(f'Błędny stan wymiaru: {s!r}.')
        if zegar() >= koniec:
            break
        if 'Touched' in s:
            czyste = 0
            przelicz()
        else:
            czyste += 1
            if czyste == 2:
                return
        obsluz_zdarzenia()
    raise RuntimeError(f'Nie ustabilizowano wymiaru w limicie: {tuple(stan())!r}.')
