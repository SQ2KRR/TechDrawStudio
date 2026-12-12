"""Tożsamość obiektów CAD, niezależna od liczby odwołań i opakowań Pythona."""


def unikalne(obiekty):
    """InList może powtarzać ten sam obiekt dla kilku powiązań.

    Zachowujemy kolejność pierwszego wystąpienia. Nie utożsamiamy odrębnych
    wymiarów o tej samej wartości, etykiecie ani referencjach geometrycznych.
    """
    widziane = set()
    for o in obiekty:
        klucz = (o.Document.Name, o.Name)
        if klucz not in widziane:
            widziane.add(klucz)
            yield o


def tozsamosc_arkusza(a):
    """Identyfikator modelu dokumentacji, nie etykieta widoczna w GUI."""
    return getattr(a,'identyfikator','') or getattr(a,'nazwa',a)
