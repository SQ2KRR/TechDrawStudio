"""Kontrola liczby widocznej na rysunku, niezależna od wartości pomiaru.
Milimetry dla długości, stopnie dla kątów. To ochrona przed utratą cyfr,
nie tolerancja wykonawcza.
"""
import math
import re

TOL_NAPISU = 1e-6
MIN_WARTOSC = 1e-4
MIEJSCA_DLUGOSCI = 2
MIEJSCA_KATA = 1


def tolerancja_zapisu(liczba_tekst):
    """Dopuszczalna różnica między napisem a pomiarem: połowa ostatniego miejsca."""
    czesci = liczba_tekst.replace(',', '.').split('.')
    miejsca = len(czesci[1]) if len(czesci) == 2 else 0
    return .5 * 10 ** -miejsca + TOL_NAPISU if miejsca <= MIEJSCA_DLUGOSCI else TOL_NAPISU


def format_liczbowy(wartosc, rodzaj, pcd=False):
    """Lokalny zapis dziesiętny o wystarczającej precyzji, bez Arbitrary."""
    if rodzaj not in ('DistanceX', 'DistanceY', 'Distance', 'Diameter', 'Radius', 'Angle3Pt'):
        raise ValueError('Nieobsługiwany rodzaj automatycznego wymiaru 3D.')
    if not math.isfinite(wartosc) or wartosc <= MIN_WARTOSC:
        raise ValueError('Nieprawidłowa wartość automatycznego wymiaru 3D.')
    if pcd and rodzaj!='Distance': raise ValueError('PCD wymaga natywnej odległości osi.')
    prefiks = 'Ø' if pcd else {'Diameter':'Ø','Radius':'R'}.get(rodzaj,'')
    sufiks = ' PCD' if pcd else ''
    kat = rodzaj=='Angle3Pt'
    if kat and wartosc>=180: raise ValueError('Kąt poza zakresem.')
    # Rysunek warsztatowy: najwyżej 2 miejsca po przecinku (kąty 1). Wartość
    # dokładna zostaje dokładna (20, 18,9), resztę zaokrąglamy jak przy ręcznym
    # wymiarowaniu — 9,925278 → 9,93. Pomiar w modelu się nie zmienia.
    miejsca = MIEJSCA_KATA if kat else MIEJSCA_DLUGOSCI
    for i in range(miejsca + 1):
        napis = f'{wartosc:.{i}f}'
        if abs(float(napis) - wartosc) <= TOL_NAPISU or i == miejsca:
            if float(napis) <= 0:
                break
            return prefiks + napis.replace('.', ',') + ('°' if kat else '') + sufiks, prefiks + f'%.{i}f' + sufiks
    raise ValueError('Wymiar zbyt mały do zapisu na rysunku.')


def zgodny_napis(tekst, rodzaj, wartosc, pcd=False):
    """Sprawdź faktyczny napis zwrócony przez natywne getText().

    Nie zgadujemy separatorów grup cyfr ani jednostek innych niż mm. Jeżeli
    FreeCAD zmienił format (np. przez globalną precyzję), wynik ma być widoczny
    w raporcie jako konflikt, zamiast cichej akceptacji surowej wartości.
    """
    if not isinstance(tekst, str) or not math.isfinite(wartosc) or wartosc <= 0:
        return False
    if rodzaj not in ('DistanceX', 'DistanceY', 'Distance', 'Diameter', 'Radius', 'Angle3Pt'):
        return False
    if pcd and rodzaj!='Distance': return False
    prefiks = r'[Ø⌀ø]\s*' if pcd else {'Diameter':r'(?:\d+\s*[×x]\s*)?[Ø⌀ø]\s*','Radius':r'R\s*'}.get(rodzaj,'')
    sufiks = r'\s+PCD' if pcd else ''
    jednostka = r'°' if rodzaj=='Angle3Pt' else r'(?:mm)?'
    if rodzaj=='Angle3Pt' and wartosc>=180: return False
    dop = re.fullmatch(r'\s*' + prefiks + r'([+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?)\s*'+jednostka+sufiks+r'\s*', tekst)
    if dop is None:
        return False
    try:
        liczba = float(dop[1].replace(',', '.'))
    except ValueError:
        return False
    return math.isfinite(liczba) and abs(liczba - wartosc) <= tolerancja_zapisu(dop[1])


def zgodnosc_formatu(tekst, fmt, wartosc, sprawdz, *, kat=False, jednostka=None):
    """Rozdziela odczyt Quantity od jawnego formatu etykiety TechDraw.

    Dla formatu %.nf sprawdzamy *obie* reprezentacje. Inny odczyt liczby
    wolno zaakceptować tylko po niezależnym odczycie jednostki przez API CAD.
    Nie zastępujemy wartości pomiaru ani nie zmieniamy precyzji globalnej.
    Jednostka jest dowodem wejściowym adaptera CAD, nie tekstem od użytkownika.
    """
    if not isinstance(tekst,str) or not isinstance(fmt,str) or not math.isfinite(wartosc) or wartosc<=0:
        return False
    m=re.fullmatch(r'([^%]*)%\.([0-6])f([^%]*)',fmt)
    if m is None:
        # Nie ekstrapolujemy zachowania innych specyfikatorów renderera.
        return sprawdz(tekst)
    prefiks,precyzja,sufiks=m.groups()
    przewidywany=prefiks+f'{wartosc:.{int(precyzja)}f}'+('°' if kat else '')+sufiks
    if not sprawdz(przewidywany): return False
    if sprawdz(tekst): return True
    if not isinstance(jednostka,str) or kat: return False
    # Wyłącznie długości w mm; ani przeliczanie jednostek, ani zgrubny
    # tolerowany przedział liczby z napisu nie stanowią dowodu.
    if not re.fullmatch(r'[+]?(?:[0-9]+(?:[.,][0-9]+)?)\s+mm',jednostka.strip()): return False
    normalizuj=lambda s:' '.join(s.split())
    return normalizuj(tekst)==normalizuj(prefiks+jednostka+sufiks)
