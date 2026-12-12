"""Numer dokumentu niezależny od numeru arkusza. Bez zależności od FreeCAD i Qt."""
import re

KLUCZ_NASTEPNY = 'NastepnyNumerRysunkuV1'
KLUCZ_POPRZEDNI = 'PoleNumerV7'
PIERWSZY = '001'


def kolejny(numer):
    """Zwiększ końcowy ciąg cyfr ASCII, zachowując prefiks i minimalną szerokość."""
    m = re.fullmatch(r'(.*?)([0-9]+)', str(numer).strip())
    if m is None:
        return None
    prefiks, cyfry = m.groups()
    return prefiks + str(int(cyfry) + 1).zfill(len(cyfry))


def nastepny(pref):
    zapisany = pref.GetString(KLUCZ_NASTEPNY, '').strip()
    if zapisany and kolejny(zapisany) is not None:
        return zapisany
    # Starsze wydania zapamiętywały numer bez rozróżnienia edycji i utworzenia.
    return kolejny(pref.GetString(KLUCZ_POPRZEDNI, '')) or PIERWSZY


def numer_do_rysunku(pref, wpisany=''):
    return str(wpisany or '').strip() or nastepny(pref)


def potwierdz(pref, numer, zapisz):
    """Wywołać po zatwierdzeniu transakcji tworzącej nowy dokument rysunkowy.

    Ręczny identyfikator bez końcowych cyfr nie zmienia automatycznej serii.
    Zapis na dysk wykonywany przez przekazaną funkcję FreeCAD.
    """
    nowy = kolejny(numer) or nastepny(pref)
    pref.SetString(KLUCZ_NASTEPNY, nowy)
    zapisz()
    return nowy


def potwierdz_cad(app, pref, numer):
    """Arkusz już istnieje; błędu zapisu preferencji nie wolno ukryć ani usuwać arkusza."""
    try:
        potwierdz(pref, numer, app.saveParameter)
    except Exception as blad:
        app.Console.PrintError('TechDraw Studio: arkusz utworzono, ale nie potwierdzono trwałego zapisu numeracji: ' + str(blad) + '\n')
        # Błąd ma być również widoczny w panelu; nie przerywamy tworzenia arkuszy uzupełniających.
        from PySide import QtWidgets as Q
        Q.QMessageBox.warning(None, 'Numeracja rysunków', 'Arkusz zachowano, ale nie potwierdzono zapisu następnego numeru na dysku. Sprawdź preferencje FreeCAD.\n' + str(blad))
