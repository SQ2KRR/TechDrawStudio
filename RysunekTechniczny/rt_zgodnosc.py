"""Dobór rzeczywistych wartości wyliczeniowych TechDraw i opis środowiska; bez zależności od GUI."""
import traceback

WERSJA = '1.0.10'


def klucz(wartosc):
    return ''.join(znak for znak in str(wartosc).casefold() if znak.isalnum())


def ustaw_enum(obiekt, pole, wartosc):
    """Nie zgadujemy indeksu: stosujemy dokładny zapis z bieżącego API."""
    opcje = list(obiekt.getEnumerationsOfProperty(pole))
    pasujace = [opcja for opcja in opcje if klucz(opcja) == klucz(wartosc)]
    if len(pasujace) != 1:
        raise ValueError(f'{pole}: nie można wybrać {wartosc!r}. Dostępne wartości: {opcje!r}')
    setattr(obiekt, pole, pasujace[0])
    if klucz(getattr(obiekt, pole)) != klucz(wartosc):
        raise ValueError(f'{pole}: FreeCAD nie zachował wybranej wartości.')
    return pasujace[0]


def opis_srodowiska(wersja_freecad):
    """Jedna linijka do raportu błędu, np. z App.Version()."""
    numer = '.'.join(str(v) for v in wersja_freecad[:3])
    rewizja = wersja_freecad[3] if len(wersja_freecad) > 3 else ''
    return f'Rysunek techniczny {WERSJA} / FreeCAD {numer} {rewizja}'.strip()


def raport_bledu(operacja, wyjatek, wersja_freecad):
    """Pełny raport do widoku raportu: operacja, środowisko, przyczyna i stos wywołań."""
    stos = ''.join(traceback.format_exception(type(wyjatek), wyjatek, wyjatek.__traceback__))
    return f'{operacja}: {wyjatek}\n{opis_srodowiska(wersja_freecad)}\n{stos}'


def krawedzie_rzutu(metoda):
    """FreeCAD 1.0 zwraca krawędzie w skali papieru bez argumentu."""
    try:
        return metoda(True)
    except TypeError:
        import FreeCAD as App
        if tuple(App.Version()[:2]) != ('1','0'):
            raise
        # Stary interfejs oddaje Y w dół, a indeksy wyboru używają Y w górę.
        # Obracamy wyłącznie kopie płaskich krawędzi w układzie rzutu.
        wynik = []
        for e in metoda():
            k = e.copy()
            k.rotate(App.Vector(),App.Vector(1,0,0),180)
            wynik.append(k)
        return wynik


def arkusz_widoku(widok):
    """Odszukaj stronę również w FreeCAD 1.0, gdzie brakuje findParentPage."""
    metoda = getattr(widok, 'findParentPage', None)
    if callable(metoda):
        return metoda()
    dokument = getattr(widok, 'Document', None)
    if dokument is None:
        return None

    # Sekcja może wskazywać rzut bazowy, a wymiar może wskazywać kilka
    # krawędzi. Tylko członkostwo w Views rozstrzyga o przynależności.
    def zawiera(strona):
        for element in strona.Views:
            if element.Name == widok.Name:
                return True
            if element.TypeId == 'TechDraw::DrawProjGroup':
                if any(rzut.Name == widok.Name for rzut in element.Views):
                    return True
        return False

    strony = [s for s in dokument.Objects if s.TypeId == 'TechDraw::DrawPage' and zawiera(s)]
    if len(strony) > 1:
        raise ValueError('Widok należy do kilku arkuszy. Wybierz arkusz bezpośrednio.')
    return strony[0] if strony else None
