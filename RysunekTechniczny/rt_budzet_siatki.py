"""Ograniczona teselacja ilustracji; nie zmienia źródłowej geometrii B-Rep."""

import math

MNOZNIKI = (1., 2.5, 6.)
# OCCT BRepMesh potrafi zwrócić pustą siatkę dla poprawnej, płaskiej ściany
# złożonej z samych łuków (np. ogniwo łyżki w przykładzie AssemblyExample).
# Dlatego próbujemy kolejno drobniejszej odchyłki, potem MeshPart.
DROBNIEJ = (4., 16.)
NAJMNIEJSZA_ODCHYLKA = .005


def _topologia(siatka):
    punkty, trojkaty = siatka.Topology
    return list(punkty), [tuple(t) for t in trojkaty]


def _meshpart(sciana, tolerancja):
    try:
        import MeshPart
    except ImportError:
        return [], []
    proby = (
        dict(LinearDeflection=tolerancja, AngularDeflection=.5, Relative=False),
        dict(MaxLength=max(math.sqrt(max(sciana.Area, 1e-12)) / 8., tolerancja)),
    )
    for parametry in proby:
        try:
            punkty, trojkaty = _topologia(MeshPart.meshFromShape(Shape=sciana, **parametry))
        except Exception:
            continue
        if trojkaty:
            return punkty, trojkaty
    return [], []


def teseluj_sciane(sciana, tolerancja):
    """Zwróć (punkty, trójkąty) ściany; pusta lista tylko gdy żadna metoda nie zadziałała."""
    kopia = sciana.cleaned() if hasattr(sciana, 'cleaned') else sciana.copy()
    for dzielnik in (1.,) + DROBNIEJ:
        odchylka = max(NAJMNIEJSZA_ODCHYLKA, tolerancja / dzielnik)
        try:
            punkty, trojkaty = kopia.tessellate(odchylka)
        except Exception:
            punkty, trojkaty = [], []
        if trojkaty:
            return punkty, trojkaty
        if odchylka == NAJMNIEJSZA_ODCHYLKA:
            break
    return _meshpart(kopia, tolerancja)


def _pomijalna(sciana, tolerancja):
    # Ściana węższa niż odchyłka i tak nie zostawi śladu na rastrze cieniowania.
    try:
        return sciana.Area <= 4 * tolerancja * tolerancja
    except Exception:
        return False


def siatka_adaptacyjna(sciany, odchylka, limit, teseluj=teseluj_sciane, postep=None):
    """Zwróć pełną siatkę albo None. Nie używaj niepełnego bufora zasłaniania.

    Każda próba ma osobny budżet. Funkcja teseluj otrzymuje ścianę i odchyłkę.
    Wyjątek przerwania operacji z funkcji postępu jest propagowany.
    Pomijalnie mała ściana bez triangulacji daje pustą krotkę zamiast porażki.
    """
    for mnoznik in MNOZNIKI:
        tolerancja = odchylka * mnoznik
        wynik = []
        licznik = 0
        for i, sciana in enumerate(sciany):
            if postep and i % 32 == 0:
                postep(i, len(sciany), tolerancja)
            try:
                punkty, trojkaty = teseluj(sciana, tolerancja)
            except InterruptedError:
                raise
            except Exception:
                punkty, trojkaty = [], []
            if not trojkaty and not _pomijalna(sciana, tolerancja):
                break
            licznik += len(trojkaty)
            if licznik > limit:
                break
            p = [(float(q.x), float(q.y), float(q.z)) for q in punkty]
            wynik.append(tuple(tuple(p[j] for j in t) for t in trojkaty))
        else:
            return wynik, tolerancja
    return None, None
