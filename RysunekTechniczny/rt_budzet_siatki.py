"""Ograniczona teselacja ilustracji; nie zmienia źródłowej geometrii B-Rep."""

MNOZNIKI = (1., 2.5, 6.)


def siatka_adaptacyjna(sciany, odchylka, limit, teseluj, postep=None):
    """Zwróć pełną siatkę albo None. Nie używaj niepełnego bufora zasłaniania.

    Każda próba ma osobny budżet. Funkcja teseluj otrzymuje ścianę i odchyłkę.
    Wyjątek przerwania operacji z funkcji postępu jest propagowany.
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
                licznik += len(trojkaty)
                if licznik > limit or not trojkaty:
                    break
                p = [(float(q.x), float(q.y), float(q.z)) for q in punkty]
                wynik.append(tuple(tuple(p[j] for j in t) for t in trojkaty))
            except InterruptedError:
                raise
            except Exception:
                break
        else:
            return wynik, tolerancja
    return None, None
