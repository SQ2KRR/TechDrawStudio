"""Wybór kontekstu planszy i nakładanie zmian tekstowych, niezależne od FreeCAD."""


def wybierz_arkusz(arkusze, jawny, ostatni, zrodla, zrodla_arkusza):
    """Nie zgadujemy innego modelu. Jawny arkusz, potem zgodny ostatni, potem jedyny zgodny."""
    arkusze=tuple(arkusze)
    if jawny in arkusze:
        return jawny
    zgodne=[p for p in arkusze if not zrodla or zrodla_arkusza(p)==zrodla]
    if ostatni in zgodne:
        return ostatni
    return zgodne[0] if len(zgodne)==1 else None


def dane_po_zmianie(wartosci, pola, zmienione):
    """Nie nadpisuj danych obcego arkusza polami, których użytkownik nie ruszał."""
    return {**wartosci, **{k:str(pola[k]).strip() for k in zmienione if k in pola}}


def opis_przyczyny(operacja, etap, wyjatek):
    tresc=str(wyjatek).strip() or type(wyjatek).__name__
    return f'{operacja}: {etap}. {type(wyjatek).__name__}: {tresc}'
